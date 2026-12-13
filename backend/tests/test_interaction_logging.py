from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from config import settings
from main import create_app
from repositories import interactions_repository
from schemas.interactions import InteractionCreate, SessionStateUpdate
from schemas.query import (
    IntentResult,
    QueryPreviewResponse,
    TranscriptReliability,
)
from services import interaction_service, query_service


client = TestClient(create_app())


def test_rating_is_not_part_of_public_interaction_contract():
    with pytest.raises(ValidationError):
        InteractionCreate(
            session_id=uuid4(),
            response_type="map",
            user_rating=5,
        )


def test_manual_interaction_write_is_idempotent_and_returns_trace(monkeypatch):
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "live")
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://configured")
    monkeypatch.setattr(
        interactions_repository,
        "upsert_session",
        lambda **_kwargs: {"session_id": "x", "status": "active"},
    )
    captured = {}

    def fake_upsert(payload):
        captured.update(payload)
        return {
            "log_id": 17,
            "request_id": payload["request_id"],
            "session_id": payload["session_id"],
            "processing_status": payload["processing_status"],
        }

    monkeypatch.setattr(interactions_repository, "upsert_interaction", fake_upsert)
    session_id = uuid4()
    request_id = uuid4()

    response = interaction_service.record_interaction(
        InteractionCreate(
            session_id=session_id,
            request_id=request_id,
            intent="map",
            response_type="map",
            processing_status="completed",
        )
    )

    assert response.accepted is True
    assert response.request_id == request_id
    assert response.log_id == 17
    assert captured["session_id"] == session_id
    assert "user_rating" not in captured


def test_best_effort_logging_never_breaks_visitor_flow(monkeypatch):
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "live")
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://configured")

    def fail(_payload):
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(interactions_repository, "upsert_interaction", fail)
    result = interaction_service.safe_upsert_interaction(
        {
            "session_id": uuid4(),
            "request_id": uuid4(),
            "processing_status": "started",
        }
    )
    assert result is None


def test_transcript_and_response_text_privacy_switches(monkeypatch):
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "live")
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://configured")
    monkeypatch.setattr(settings, "LOG_TRANSCRIPTS", False)
    monkeypatch.setattr(settings, "LOG_RESPONSE_TEXT", False)
    captured = {}

    def fake_upsert(payload):
        captured.update(payload)
        return {"log_id": 1}

    monkeypatch.setattr(interactions_repository, "upsert_interaction", fake_upsert)
    interaction_service.safe_upsert_interaction(
        {
            "session_id": uuid4(),
            "request_id": uuid4(),
            "transcript": "private transcript",
            "response_text": "private response",
            "processing_status": "completed",
        }
    )
    assert captured["transcript"] is None
    assert captured["response_text"] is None


def test_preview_logging_classifies_transcript_retry(monkeypatch):
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "live")
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://configured")
    monkeypatch.setattr(interactions_repository, "upsert_session", lambda **_: {})
    captured = {}
    monkeypatch.setattr(
        interactions_repository,
        "upsert_interaction",
        lambda payload: captured.update(payload) or {"log_id": 9},
    )

    request = SimpleNamespace(
        session_id=uuid4(),
        current_item_id=None,
        current_node_key=None,
        transcript="toad dugger",
    )
    response = QueryPreviewResponse(
        status="clarification",
        intent=IntentResult(
            name="information",
            confidence=0.91,
            method="deterministic_rules",
        ),
        needs_clarification=True,
        clarification_type="transcript",
        clarification_message="Please say it again.",
        transcript_reliability=TranscriptReliability(
            level="uncertain",
            score=0.42,
            reason="unrecognized_museum_entity",
            retry_recommended=True,
        ),
        normalized_query="toad dugger",
    )

    interaction_service.record_preview(
        request=request,
        request_id=uuid4(),
        response=response,
        elapsed_ms=12,
    )
    assert captured["fallback_type"] == "transcript_retry"
    assert captured["processing_status"] == "clarification"
    assert captured["intent"] == "information"


def test_evaluation_summary_has_no_rating_metrics(monkeypatch):
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "live")
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://configured")
    monkeypatch.setattr(settings, "EVALUATION_SUMMARY_ENABLED", True)
    monkeypatch.setattr(
        interactions_repository,
        "get_summary",
        lambda *_: {
            "total_interactions": 10,
            "completed_interactions": 7,
            "error_interactions": 1,
            "clarification_interactions": 2,
            "transcript_retry_interactions": 1,
            "general_asr_interactions": 8,
            "accent_adapter_interactions": 2,
            "grounded_rag_interactions": 4,
            "unavailable_rag_interactions": 1,
            "average_latency_ms": 123.4,
            "p95_latency_ms": 300.0,
        },
    )
    monkeypatch.setattr(
        interactions_repository,
        "get_distribution",
        lambda column, *_: [{"label": f"{column}_value", "count": 3}],
    )

    summary = interaction_service.evaluation_summary()
    payload = summary.model_dump()
    assert payload["total_interactions"] == 10
    assert payload["intent_distribution"] == {"intent_value": 3}
    assert all("rating" not in key for key in payload)


def test_session_endpoint_updates_anonymous_context(monkeypatch):
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "live")
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://configured")
    monkeypatch.setattr(interactions_repository, "upsert_session", lambda **_: {})
    session_id = uuid4()

    response = client.put(
        f"/api/sessions/{session_id}",
        json={
            "current_item_id": "golden_throne",
            "current_node_key": "node_golden_throne",
            "status": "active",
        },
    )
    assert response.status_code == 200
    assert response.json()["session_id"] == str(session_id)


def test_query_preview_endpoint_returns_request_id_when_logging_is_disabled(monkeypatch):
    monkeypatch.setattr(settings, "QUERY_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "disabled")
    request_id = uuid4()

    response = client.post(
        "/api/query/preview",
        json={
            "session_id": str(uuid4()),
            "request_id": str(request_id),
            "transcript": "Show me the museum map.",
            "current_node_key": None,
            "current_item_id": None,
        },
    )
    assert response.status_code == 200
    assert response.json()["request_id"] == str(request_id)
    assert response.json()["interaction_id"] is None


def test_capabilities_report_logging_ready_only_with_database(monkeypatch):
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "live")
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://configured")
    response = client.get("/api/capabilities")
    assert response.status_code == 200
    feature = response.json()["features"]["interaction_logging"]
    assert feature["ready"] is True
    assert feature["target_mission"] is None


def test_session_update_schema_has_no_identity_or_rating_fields():
    fields = SessionStateUpdate.model_fields
    assert "user_rating" not in fields
    assert "user_id" not in fields
    assert "email" not in fields
