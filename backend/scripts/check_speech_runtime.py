"""Mission 2.7 installation preflight with optional model loading."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import settings
from services.speech.bundle import validate_model_bundle
from services.speech.provider import TransformersSpeechBackend, speech_ml_dependencies_available


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--load-models", action="store_true", help="Download/cache and warm the general ASR and load the classifier.")
    args = parser.parse_args()
    dependencies_ready, missing = speech_ml_dependencies_available()
    bundle = validate_model_bundle(settings.speech_model_bundle_path)
    report = {
        "app_version": settings.APP_VERSION,
        "api_contract_version": settings.API_CONTRACT_VERSION,
        "speech_mode": settings.SPEECH_PIPELINE_MODE,
        "general_model": settings.GENERAL_ASR_MODEL_ID,
        "general_model_source": settings.SPEECH_GENERAL_MODEL_SOURCE,
        "classification_enabled": settings.ACCENT_CLASSIFICATION_ENABLED,
        "routing_enabled": settings.ACCENT_ROUTING_ENABLED,
        "dependencies_ready": dependencies_ready,
        "missing_dependencies": list(missing),
        "bundle_found": bundle.found,
        "bundle_valid": bundle.valid,
        "classifier_available": bundle.classifier_available,
        "routing_production_approved": bundle.production_approved,
        "available_adapters": sorted(bundle.available_adapters),
        "bundle_issues": list(bundle.issues),
    }
    if args.load_models and dependencies_ready:
        report["warmup"] = TransformersSpeechBackend().warm_up_general()
    print(json.dumps(report, indent=2))
    required_ok = dependencies_ready and bundle.valid
    if not required_ok:
        return 1
    if settings.ACCENT_ROUTING_ENABLED and not bundle.production_approved:
        print("ERROR: routing is enabled although the human gate did not approve it.")
        return 2
    print("MISSION 2.7 PREFLIGHT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
