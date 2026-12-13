"""Validate the Mission 2.7 bundle and its safe production policy."""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import settings
from services.speech.bundle import validate_model_bundle


def main() -> int:
    status = validate_model_bundle(settings.speech_model_bundle_path)
    print("Mission 2.7 speech model-bundle validation")
    print("=" * 48)
    print(f"bundle_path: {settings.speech_model_bundle_path}")
    print(f"found: {status.found}")
    print(f"valid: {status.valid}")
    print(f"bundle_version: {status.bundle_version or 'not available'}")
    print(f"classifier_available: {status.classifier_available}")
    print(f"production_routing_approved: {status.production_approved}")
    print(f"configured_routing_enabled: {settings.ACCENT_ROUTING_ENABLED}")
    print(f"general_model: {settings.GENERAL_ASR_MODEL_ID}")
    print(
        "available_adapters: "
        + (", ".join(sorted(status.available_adapters)) or "none")
    )
    if status.manifest:
        print(f"production_mode: {status.manifest.routing_evaluation.production_mode}")
        for label, spec in status.manifest.routable_accents.items():
            print(f"adapter[{label}]: enabled={spec.enabled}, status={spec.status}")
    if status.issues:
        print("\nIssues:")
        for issue in status.issues:
            print(f"- {issue}")
    if not status.valid:
        print("\nFAILED: the bundle is incomplete or corrupted.")
        return 1
    if not status.production_approved:
        print(
            "\nPASS — SAFE BASE MODE: bundle is valid; automatic routing "
            "remains disabled by human evidence."
        )
        return 0
    print(
        "\nPASS: bundle is valid and eligible for confidence-gated routing "
        "when explicitly enabled."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
