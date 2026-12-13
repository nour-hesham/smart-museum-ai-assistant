from __future__ import annotations

from io import BytesIO
from uuid import uuid4

from fastapi.testclient import TestClient

from config import settings
from main import create_app
from schemas.speech import SpeechStatusResponse, TranscriptionResponse
from services import speech_service


client = TestClient(create_app())


def ready_status() -> SpeechStatusResponse:
    return SpeechStatusResponse(
        mode="live",
        ready=True,
        provider="museum_asr_bundle",
        general_asr_ready=True,
        accent_routing_enabled=True,
        accent_routing_ready=True,
        confidence_threshold=0.7,
        bundle_found=True,
        bundle_valid=True,
        bundle_production_approved=True,
        bundle_version="test",
        routable_accents=["arabic_english", "indian_english", "chinese_english"],
        available_adapters=["arabic_english", "indian_english", "chinese_english"],
        issues=[],
    )


def test_live_transcription_contract(monkeypatch):
    monkeypatch.setattr(settings, "SPEECH_PIPELINE_MODE", "live")
    monkeypatch.setattr(speech_service, "get_speech_status", ready_status)
    monkeypatch.setattr(
        speech_service,
        "_transcribe_sync",
        lambda **_kwargs: TranscriptionResponse(
            transcript="Show me the museum map.",
            accent_label="indian_english",
            accent_confidence=0.62,
            classifier_model_used="test-classifier",
            routing_decision="general_asr",
            routing_reason="low_confidence",
            model_used="general · openai/whisper-small",
            quality_ok=True,
            quality_reason=None,
            audio_duration_seconds=1.2,
            processing_latency_ms=120,
            is_mock=False,
        ),
    )

    response = client.post(
        "/api/transcribe",
        data={"duration_seconds": "1.2", "session_id": str(uuid4())},
        files={"audio": ("query.wav", BytesIO(b"wav-placeholder"), "audio/wav")},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["transcript"] == "Show me the museum map."
    assert payload["routing_decision"] == "general_asr"
    assert payload["routing_reason"] == "low_confidence"


def test_speech_status_contract(monkeypatch):
    monkeypatch.setattr(speech_service, "get_speech_status", ready_status)
    response = client.get("/api/speech/status")
    assert response.status_code == 200
    assert response.json()["low_confidence_fallback"] == "general_asr"
