from __future__ import annotations

from io import BytesIO
from uuid import uuid4

from fastapi.testclient import TestClient

from config import settings
from main import create_app


client = TestClient(create_app())


def test_health_contract_is_backward_compatible():
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["version"] == settings.APP_VERSION
    assert "database_configured" in payload


def test_capabilities_reflect_explicit_pipeline_modes(monkeypatch):
    monkeypatch.setattr(settings, "SPEECH_PIPELINE_MODE", "disabled")
    monkeypatch.setattr(settings, "QUERY_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "disabled")

    response = client.get("/api/capabilities")
    assert response.status_code == 200
    features = response.json()["features"]

    assert features["items"]["ready"] is True
    assert features["navigation"]["ready"] is True
    assert features["entity_resolution"]["ready"] is True
    assert features["speech"]["ready"] is False
    assert features["query_preview"]["ready"] is True
    assert features["query_preview"]["mode"] == "live"
    assert features["controlled_rag"]["ready"] is True
    assert features["controlled_rag"]["mode"] == "live"
    assert features["interaction_logging"]["ready"] is False


def test_capabilities_do_not_mark_rag_ready_without_key(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "GROQ_API_KEY", "")

    response = client.get("/api/capabilities")
    assert response.status_code == 200
    controlled_rag = response.json()["features"]["controlled_rag"]
    assert controlled_rag["mode"] == "live"
    assert controlled_rag["ready"] is False


def test_transcribe_returns_structured_not_ready_when_disabled(monkeypatch):
    # Keep the endpoint contract independent of the developer machine. When
    # live speech is enabled, fake WebM bytes correctly fail decoding with
    # HTTP 422; this test specifically verifies the disabled-pipeline contract.
    monkeypatch.setattr(settings, "SPEECH_PIPELINE_MODE", "disabled")

    response = client.post(
        "/api/transcribe",
        data={
            "duration_seconds": "1.5",
            "session_id": str(uuid4()),
        },
        files={"audio": ("query.webm", BytesIO(b"placeholder"), "audio/webm")},
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "speech_backend_not_ready"


def test_query_preview_returns_live_map_decision(monkeypatch):
    monkeypatch.setattr(settings, "QUERY_PIPELINE_MODE", "live")
    response = client.post(
        "/api/query/preview",
        json={
            "session_id": str(uuid4()),
            "transcript": "Show me the museum map.",
            "current_node_key": None,
            "current_item_id": None,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "resolved"
    assert payload["intent"]["name"] == "map"
    assert payload["intent"]["confidence"] >= 0.75
    assert payload["entity"] is None
    assert payload["needs_clarification"] is False


def test_interactions_returns_structured_not_ready_when_disabled(monkeypatch):
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "disabled")

    response = client.post(
        "/api/interactions",
        json={
            "session_id": str(uuid4()),
            "intent": "map",
            "response_type": "map",
        },
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "interaction_logging_not_ready"

def test_favicon_request_is_intentionally_empty():
    response = client.get("/favicon.ico")
    assert response.status_code == 204
