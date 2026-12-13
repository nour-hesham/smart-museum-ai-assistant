from __future__ import annotations

from services.speech.contracts import AccentPrediction
from services.speech.routing import decide_asr_route


BASE = {
    "threshold": 0.70,
    "routing_enabled": True,
    "bundle_approved": True,
    "other_label": "other",
    "routable_labels": {"arabic_english", "indian_english", "chinese_english"},
    "available_adapters": {"arabic_english", "indian_english", "chinese_english"},
}


def test_low_confidence_always_uses_general_asr():
    decision = decide_asr_route(
        prediction=AccentPrediction(
            label="indian_english",
            confidence=0.69,
            model_used="classifier",
        ),
        **BASE,
    )
    assert decision.target == "general_asr"
    assert decision.reason == "low_confidence"


def test_high_confidence_supported_accent_uses_adapter():
    decision = decide_asr_route(
        prediction=AccentPrediction(
            label="chinese_english",
            confidence=0.91,
            model_used="classifier",
        ),
        **BASE,
    )
    assert decision.target == "accent_adapter"
    assert decision.adapter_key == "chinese_english"


def test_other_class_always_uses_general_asr():
    decision = decide_asr_route(
        prediction=AccentPrediction(
            label="other",
            confidence=0.99,
            model_used="classifier",
        ),
        **BASE,
    )
    assert decision.target == "general_asr"
    assert decision.reason == "other_class"


def test_unapproved_bundle_disables_automatic_routing():
    decision = decide_asr_route(
        prediction=AccentPrediction(
            label="arabic_english",
            confidence=0.99,
            model_used="classifier",
        ),
        **{**BASE, "bundle_approved": False},
    )
    assert decision.target == "general_asr"
    assert decision.reason == "bundle_not_approved"


def test_missing_adapter_uses_general_asr():
    decision = decide_asr_route(
        prediction=AccentPrediction(
            label="indian_english",
            confidence=0.95,
            model_used="classifier",
        ),
        **{**BASE, "available_adapters": {"arabic_english"}},
    )
    assert decision.target == "general_asr"
    assert decision.reason == "adapter_unavailable"
