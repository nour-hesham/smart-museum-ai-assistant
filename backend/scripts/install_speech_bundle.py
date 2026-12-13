"""Safely install the separate Mission 2.7 model ZIP into backend/adapters."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import settings
from services.speech.bundle import validate_model_bundle


def _safe_members(archive: zipfile.ZipFile) -> None:
    for member in archive.infolist():
        candidate = Path(member.filename)
        if candidate.is_absolute() or ".." in candidate.parts:
            raise ValueError(f"Unsafe ZIP member: {member.filename}")


def _find_bundle_root(extracted: Path) -> Path:
    direct = extracted / "museum_asr"
    if (direct / "manifest.json").is_file():
        return direct
    if (extracted / "manifest.json").is_file():
        return extracted
    matches = list(extracted.rglob("manifest.json"))
    candidates = [path.parent for path in matches if path.parent.name == "museum_asr"]
    if len(candidates) != 1:
        raise FileNotFoundError("ZIP must contain exactly one museum_asr/manifest.json bundle.")
    return candidates[0]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle_zip", type=Path)
    parser.add_argument("--destination", type=Path, default=settings.speech_model_bundle_path)
    parser.add_argument("--keep-backup", action="store_true")
    args = parser.parse_args()
    source = args.bundle_zip.expanduser().resolve()
    destination = args.destination.expanduser().resolve()
    if not source.is_file():
        raise SystemExit(f"Bundle ZIP not found: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="museum_asr_m27_", dir=str(destination.parent)) as temp_name:
        extracted = Path(temp_name) / "extracted"
        extracted.mkdir()
        with zipfile.ZipFile(source) as archive:
            _safe_members(archive)
            bad = archive.testzip()
            if bad:
                raise SystemExit(f"ZIP integrity failed at: {bad}")
            archive.extractall(extracted)
        candidate = _find_bundle_root(extracted)
        status = validate_model_bundle(candidate)
        if not status.valid:
            print("Candidate bundle is invalid:")
            for issue in status.issues:
                print(f"- {issue}")
            return 1
        staged = destination.parent / f".{destination.name}.installing"
        if staged.exists():
            shutil.rmtree(staged)
        shutil.copytree(candidate, staged)
        staged_status = validate_model_bundle(staged)
        if not staged_status.valid:
            shutil.rmtree(staged, ignore_errors=True)
            raise SystemExit("Staged bundle failed validation after copy.")
        backup = None
        if destination.exists():
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            backup = destination.parent / f"{destination.name}.backup-{stamp}"
            destination.rename(backup)
        try:
            staged.rename(destination)
            installed = validate_model_bundle(destination)
            if not installed.valid:
                raise RuntimeError("Installed bundle failed final validation.")
        except Exception:
            if destination.exists():
                shutil.rmtree(destination, ignore_errors=True)
            if backup and backup.exists():
                backup.rename(destination)
            raise
        if backup and backup.exists() and not args.keep_backup:
            shutil.rmtree(backup)
    final = validate_model_bundle(destination)
    print(f"Installed: {destination}")
    print(f"Bundle version: {final.bundle_version}")
    print(f"Classifier available: {final.classifier_available}")
    print(f"Routing approved: {final.production_approved}")
    print("Mode: confidence-gated routing" if final.production_approved else "Mode: safe multilingual general Whisper")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
