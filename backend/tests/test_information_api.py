from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from config import settings
from main import create_app
from schemas.query import InformationResponse
from services import information_service


client = TestClient(create_app())


def test_information_endpoint_returns_grounded_contract(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(
        information_service,
        "generate_information_answer",
        lambda request: InformationResponse(
            question=request.transcript,
            answer="A grounded museum answer.",
            grounded=True,
            source_label="Grounded in the museum item document",
            is_mock=False,
            item_id=request.item_id,
            item_name="Golden Throne",
            grounding_status="grounded",
            model_used="test-model",
            response_latency_ms=15,
        ),
    )

    response = client.post(
        "/api/query/information",
        json={
            "session_id": str(uuid4()),
            "transcript": "Why is the Golden Throne important?",
            "item_id": "golden_throne",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["grounded"] is True
    assert payload["item_id"] == "golden_throne"
    assert payload["grounding_status"] == "grounded"
    assert payload["is_mock"] is False


def test_capabilities_require_live_mode_and_private_key(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "GROQ_API_KEY", "")
    response = client.get("/api/capabilities")
    assert response.json()["features"]["controlled_rag"]["ready"] is False

    monkeypatch.setattr(settings, "GROQ_API_KEY", "private-test-key")
    response = client.get("/api/capabilities")
    feature = response.json()["features"]["controlled_rag"]
    assert feature["mode"] == "live"
    assert feature["ready"] is True
    assert feature["target_mission"] is None
