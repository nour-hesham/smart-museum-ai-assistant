"""Validation for the Mission 2.7 Museum ASR integration bundle."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class StrictBundleModel(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())


class AccentAdapterSpec(StrictBundleModel):
    display_name: str = Field(min_length=1)
    adapter_dir: str = Field(min_length=1)
    asr_config_name: str = Field(min_length=1)
    enabled: bool = True
    status: str = "approved"


class AccentClassifierSpec(StrictBundleModel):
    model_dir: str = Field(min_length=1)
    feature_extractor_dir: str = Field(min_length=1)
    labels_dir: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    model_revision: str | None = None
    calibration_file: str | None = None
    runtime_dir: str | None = None
    runtime_class: str | None = None


class ASRModelSpec(StrictBundleModel):
    adapter_base_model_id: str = Field(min_length=1)
    adapter_base_model_revision: str | None = None
    general_model_id: str = Field(min_length=1)
    general_model_revision: str | None = None
    # Legacy processor fields remain supported for Version 2.9 bundles.
    processor_id: str = Field(min_length=1)
    processor_revision: str | None = None
    general_processor_id: str | None = None
    general_processor_revision: str | None = None
    adapter_processor_id: str | None = None
    adapter_processor_revision: str | None = None
    adapter_english_only: bool = False


class RoutingEvaluationSpec(StrictBundleModel):
    production_approved: bool = False
    production_mode: str = "safe_base_only"
    classifier_test_macro_f1: float | None = Field(default=None, ge=0.0, le=1.0)
    routed_accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    wrong_adapter_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    notes: str | None = None


class ModelBundleManifest(StrictBundleModel):
    schema_version: str = Field(pattern=r"^1\.\d+$")
    bundle_version: str = Field(min_length=1)
    created_at: str = Field(min_length=1)
    sample_rate: int = Field(ge=8000, le=48000)
    language: str = Field(min_length=1)
    task: str = Field(min_length=1)
    other_label: str = Field(min_length=1)
    all_labels: list[str] = Field(min_length=2)
    routable_accents: dict[str, AccentAdapterSpec]
    accent_classifier: AccentClassifierSpec
    asr: ASRModelSpec
    routing_evaluation: RoutingEvaluationSpec
    requirements_lock_file: str = "requirements-lock.txt"
    checksums_file: str = "SHA256SUMS.txt"


@dataclass(frozen=True)
class BundleStatus:
    found: bool
    valid: bool
    production_approved: bool
    bundle_version: str | None
    manifest: ModelBundleManifest | None
    issues: tuple[str, ...]
    available_adapters: frozenset[str]
    classifier_available: bool = False


def _safe_child(root: Path, relative: str | None, issues: list[str], label: str) -> Path | None:
    if not relative:
        return None
    try:
        candidate = (root / relative).resolve()
        candidate.relative_to(root.resolve())
    except (OSError, RuntimeError, ValueError):
        issues.append(f"{label} escapes or cannot be resolved: {relative}")
        return None
    return candidate


def _require_file(path: Path | None, issues: list[str], label: str) -> None:
    if path is None or not path.is_file():
        issues.append(f"Missing {label}: {path}")


def _require_dir(path: Path | None, issues: list[str], label: str) -> None:
    if path is None or not path.is_dir():
        issues.append(f"Missing {label}: {path}")


def _weights_exist(directory: Path, names: tuple[str, ...]) -> bool:
    return any((directory / name).is_file() for name in names)


def _verify_checksums(root: Path, checksum_path: Path, issues: list[str]) -> None:
    try:
        lines = checksum_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        issues.append(f"Could not read checksums file: {exc}")
        return
    for line in lines:
        if not line.strip():
            continue
        try:
            digest, relative = line.split(None, 1)
        except ValueError:
            issues.append(f"Malformed checksum line: {line}")
            continue
        relative = relative.strip().lstrip("*")
        candidate = _safe_child(root, relative, issues, "checksum target")
        if candidate is None or not candidate.is_file():
            issues.append(f"Checksum target is missing: {relative}")
            continue
        actual = hashlib.sha256(candidate.read_bytes()).hexdigest()
        if actual.lower() != digest.lower():
            issues.append(f"Checksum mismatch: {relative}")


def validate_model_bundle(bundle_dir: Path) -> BundleStatus:
    root = bundle_dir.expanduser().resolve()
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        return BundleStatus(root.exists(), False, False, None, None,
                            (f"Missing model-bundle manifest: {manifest_path}",), frozenset())
    issues: list[str] = []
    try:
        raw: dict[str, Any] = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest = ModelBundleManifest.model_validate(raw)
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        return BundleStatus(True, False, False, None, None,
                            (f"Invalid manifest.json: {exc}",), frozenset())

    if manifest.other_label not in manifest.all_labels:
        issues.append("other_label must be present in all_labels.")
    if set(manifest.routable_accents) - set(manifest.all_labels):
        issues.append("Every routable accent must be present in all_labels.")

    classifier_model = _safe_child(root, manifest.accent_classifier.model_dir, issues, "classifier model")
    classifier_features = _safe_child(root, manifest.accent_classifier.feature_extractor_dir, issues, "classifier feature extractor")
    labels = _safe_child(root, manifest.accent_classifier.labels_dir, issues, "classifier labels")
    _require_dir(classifier_model, issues, "classifier model directory")
    _require_dir(classifier_features, issues, "classifier feature-extractor directory")
    _require_dir(labels, issues, "classifier labels directory")
    if classifier_model and classifier_model.is_dir():
        _require_file(classifier_model / "config.json", issues, "classifier config.json")
        if not _weights_exist(classifier_model, ("model.safetensors", "pytorch_model.bin")):
            issues.append("Classifier weights are missing.")
    if classifier_features and classifier_features.is_dir():
        _require_file(classifier_features / "preprocessor_config.json", issues, "classifier preprocessor_config.json")
    if labels and labels.is_dir():
        _require_file(labels / "id2label.json", issues, "id2label.json")
        _require_file(labels / "label2id.json", issues, "label2id.json")
    if manifest.accent_classifier.calibration_file:
        _require_file(_safe_child(root, manifest.accent_classifier.calibration_file, issues, "calibration file"), issues, "calibration file")
    if manifest.accent_classifier.runtime_dir:
        runtime_dir = _safe_child(root, manifest.accent_classifier.runtime_dir, issues, "classifier runtime")
        _require_dir(runtime_dir, issues, "classifier runtime directory")

    available: set[str] = set()
    for label, spec in manifest.routable_accents.items():
        adapter_dir = _safe_child(root, spec.adapter_dir, issues, f"{label} adapter")
        if adapter_dir is None or not adapter_dir.is_dir():
            issues.append(f"Missing adapter directory for {label}: {adapter_dir}")
            continue
        _require_file(adapter_dir / "adapter_config.json", issues, f"{label} adapter_config.json")
        if not _weights_exist(adapter_dir, ("adapter_model.safetensors", "adapter_model.bin")):
            issues.append(f"Adapter weights are missing for {label}.")
            continue
        if spec.enabled:
            available.add(label)

    requirements = _safe_child(root, manifest.requirements_lock_file, issues, "requirements lock")
    checksums = _safe_child(root, manifest.checksums_file, issues, "checksums")
    _require_file(requirements, issues, "requirements lock file")
    _require_file(checksums, issues, "checksums file")
    _require_file(root / "MODEL_CARD.md", issues, "MODEL_CARD.md")
    _require_file(root / "LICENSES.md", issues, "LICENSES.md")
    if checksums and checksums.is_file():
        _verify_checksums(root, checksums, issues)

    classifier_available = bool(
        classifier_model and classifier_model.is_dir()
        and classifier_features and classifier_features.is_dir()
        and labels and labels.is_dir()
    )
    return BundleStatus(
        found=True,
        valid=not issues,
        production_approved=not issues and manifest.routing_evaluation.production_approved,
        bundle_version=manifest.bundle_version,
        manifest=manifest,
        issues=tuple(issues),
        available_adapters=frozenset(available),
        classifier_available=classifier_available,
    )
