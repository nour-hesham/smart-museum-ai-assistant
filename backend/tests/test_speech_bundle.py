from __future__ import annotations

import json
from pathlib import Path

from services.speech.bundle import validate_model_bundle


def write(path: Path, content: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def build_bundle(root: Path, approved: bool = True) -> None:
    manifest = {
        "schema_version": "1.0",
        "bundle_version": "test-bundle",
        "created_at": "2026-06-24T00:00:00Z",
        "sample_rate": 16000,
        "language": "english",
        "task": "transcribe",
        "other_label": "other",
        "all_labels": ["arabic_english", "indian_english", "chinese_english", "other"],
        "routable_accents": {
            label: {
                "display_name": label,
                "adapter_dir": f"asr/adapters/{label}",
                "asr_config_name": f"whisper-small-lora-{label}",
            }
            for label in ("arabic_english", "indian_english", "chinese_english")
        },
        "accent_classifier": {
            "model_dir": "accent_classifier/model",
            "feature_extractor_dir": "accent_classifier/feature_extractor",
            "labels_dir": "accent_classifier/labels",
            "model_name": "test-classifier",
            "model_revision": None,
            "calibration_file": "accent_classifier/calibration.json",
        },
        "asr": {
            "adapter_base_model_id": "openai/whisper-small",
            "adapter_base_model_revision": None,
            "general_model_id": "openai/whisper-small",
            "general_model_revision": None,
            "processor_id": "openai/whisper-small",
            "processor_revision": None,
        },
        "routing_evaluation": {
            "production_approved": approved,
            "classifier_test_macro_f1": 0.8,
            "routed_accuracy": 0.85,
            "wrong_adapter_rate": 0.15,
            "notes": "test",
        },
        "requirements_lock_file": "requirements-lock.txt",
        "checksums_file": "SHA256SUMS.txt",
    }
    write(root / "manifest.json", json.dumps(manifest))
    write(root / "accent_classifier/model/config.json", "{}")
    write(root / "accent_classifier/model/model.safetensors")
    write(root / "accent_classifier/feature_extractor/preprocessor_config.json", "{}")
    write(root / "accent_classifier/labels/id2label.json", "{}")
    write(root / "accent_classifier/labels/label2id.json", "{}")
    write(root / "accent_classifier/calibration.json", "{}")
    for label in manifest["routable_accents"]:
        write(root / f"asr/adapters/{label}/adapter_config.json", "{}")
        write(root / f"asr/adapters/{label}/adapter_model.safetensors")
    write(root / "requirements-lock.txt")
    write(root / "SHA256SUMS.txt", "")
    write(root / "MODEL_CARD.md")
    write(root / "LICENSES.md")


def test_complete_approved_bundle_passes(tmp_path):
    build_bundle(tmp_path, approved=True)
    status = validate_model_bundle(tmp_path)
    assert status.valid is True
    assert status.production_approved is True
    assert status.available_adapters == {
        "arabic_english",
        "indian_english",
        "chinese_english",
    }


def test_structurally_valid_unapproved_bundle_stays_gated(tmp_path):
    build_bundle(tmp_path, approved=False)
    status = validate_model_bundle(tmp_path)
    assert status.valid is True
    assert status.production_approved is False


def test_missing_feature_extractor_fails(tmp_path):
    build_bundle(tmp_path)
    (tmp_path / "accent_classifier/feature_extractor/preprocessor_config.json").unlink()
    status = validate_model_bundle(tmp_path)
    assert status.valid is False
    assert any("preprocessor_config" in issue for issue in status.issues)
