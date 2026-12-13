from __future__ import annotations

from pathlib import Path

from config import settings
from services.speech.bundle import BundleStatus
from services.speech.contracts import AccentPrediction, ASRTranscript, PreparedAudio
from services.speech.runtime import SpeechRuntime


class FakeBackend:
    def __init__(self, confidence: float = 0.9, adapter_fails: bool = False):
        self.confidence = confidence
        self.adapter_fails = adapter_fails
        self.general_calls = 0
        self.adapter_calls = 0
        self._status = BundleStatus(
            found=True,
            valid=True,
            production_approved=True,
            bundle_version="test",
            manifest=None,
            issues=(),
            available_adapters=frozenset({"indian_english"}),
            classifier_available=True,
        )

    @property
    def bundle_status(self):
        return self._status

    @property
    def available_adapters(self):
        return {"indian_english"}

    def classify(self, _audio):
        return AccentPrediction(
            label="indian_english",
            confidence=self.confidence,
            model_used="fake-classifier",
        )

    def transcribe_general(self, _audio):
        self.general_calls += 1
        return ASRTranscript("Show me the map", "general-whisper")

    def transcribe_adapter(self, _audio, _accent):
        self.adapter_calls += 1
        if self.adapter_fails:
            raise RuntimeError("adapter failed")
        return ASRTranscript("Show me the map", "indian-adapter")


def audio() -> PreparedAudio:
    return PreparedAudio(
        path=Path("unused.wav"),
        duration_seconds=1.0,
        sample_rate=16000,
        channels=1,
        source_suffix=".wav",
        source_content_type="audio/wav",
    )


def test_runtime_routes_low_confidence_to_general(monkeypatch):
    monkeypatch.setattr(settings, "ACCENT_CLASSIFICATION_ENABLED", True)
    monkeypatch.setattr(settings, "ACCENT_ROUTING_ENABLED", True)
    monkeypatch.setattr(settings, "ACCENT_CONFIDENCE_THRESHOLD", 0.7)
    backend = FakeBackend(confidence=0.69)
    result = SpeechRuntime(backend).transcribe(audio())
    assert result.routing_decision == "general_asr"
    assert result.routing_reason == "low_confidence"
    assert backend.general_calls == 1
    assert backend.adapter_calls == 0


def test_runtime_routes_high_confidence_to_adapter(monkeypatch):
    monkeypatch.setattr(settings, "ACCENT_CLASSIFICATION_ENABLED", True)
    monkeypatch.setattr(settings, "ACCENT_ROUTING_ENABLED", True)
    monkeypatch.setattr(settings, "ACCENT_CONFIDENCE_THRESHOLD", 0.7)
    backend = FakeBackend(confidence=0.9)
    result = SpeechRuntime(backend).transcribe(audio())
    assert result.routing_decision == "accent_adapter"
    assert result.model_used == "indian-adapter"
    assert backend.adapter_calls == 1


def test_runtime_adapter_failure_falls_back_to_clean_general(monkeypatch):
    monkeypatch.setattr(settings, "ACCENT_CLASSIFICATION_ENABLED", True)
    monkeypatch.setattr(settings, "ACCENT_ROUTING_ENABLED", True)
    backend = FakeBackend(confidence=0.95, adapter_fails=True)
    result = SpeechRuntime(backend).transcribe(audio())
    assert result.routing_decision == "general_asr"
    assert result.routing_reason == "adapter_failed"
    assert backend.adapter_calls == 1
    assert backend.general_calls == 1


def test_classification_remains_visible_when_routing_is_disabled(monkeypatch):
    monkeypatch.setattr(settings, "ACCENT_CLASSIFICATION_ENABLED", True)
    monkeypatch.setattr(settings, "ACCENT_ROUTING_ENABLED", False)
    backend = FakeBackend(confidence=0.93)
    result = SpeechRuntime(backend).transcribe(audio())
    assert result.accent_label == "indian_english"
    assert result.accent_confidence == 0.93
    assert result.routing_decision == "general_asr"
    assert result.routing_reason == "routing_disabled"
    assert result.model_used == "general-whisper"
    assert backend.general_calls == 1
    assert backend.adapter_calls == 0
