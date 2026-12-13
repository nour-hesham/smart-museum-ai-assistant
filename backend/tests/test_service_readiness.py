from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from config import settings
from core.errors import RequestIdMiddleware, register_error_handlers
from main import create_app
from repositories import interactions_repository
from schemas.interactions import InteractionFinalizeRequest
from schemas.query import IntentResult, QueryPreviewResponse, TranscriptReliability
from schemas.speech import SpeechStatusResponse
from services import (
    interaction_service,
    readiness_service,
    speech_service,
    startup_service,
)


def _speech_ready() -> SpeechStatusResponse:
    return SpeechStatusResponse(
        mode="live",
        ready=True,
        provider="museum_asr_bundle",
        general_asr_ready=True,
        accent_routing_enabled=False,
        accent_routing_ready=False,
        confidence_threshold=0.7,
        bundle_found=False,
        bundle_valid=False,
        bundle_production_approved=False,
        bundle_version=None,
        routable_accents=["arabic_english", "indian_english", "chinese_english"],
        available_adapters=[],
        issues=[],
    )


def _mock_ready_database(monkeypatch, *, bad_count=False):
    counts = {
        "museum_items": 30 if bad_count else 31,
        "map_nodes": 80,
        "map_edges": 85,
        "precomputed_paths": 1271,
        "current_locations": 31,
        "destinations": 42,
        "self_routes": 0,
    }

    def fake_fetch_one(query, *_args, **_kwargs):
        if "COUNT(*)::int FROM museum_items" in query:
            return counts
        if "information_schema.views" in query:
            return {"table_name": "v_interaction_evaluation"}
        raise AssertionError(query)

    monkeypatch.setattr(readiness_service, "fetch_one", fake_fetch_one)
    monkeypatch.setattr(
        readiness_service,
        "fetch_all",
        lambda *_args, **_kwargs: [
            {"column_name": name}
            for name in readiness_service.REQUIRED_LOG_COLUMNS
        ],
    )


def test_readiness_passes_with_general_asr_and_disabled_optional_routing(monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://configured")
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "live")
    monkeypatch.setattr(settings, "ACCENT_ROUTING_ENABLED", False)
    monkeypatch.setattr(settings, "SPEECH_WARMUP_ENABLED", False)
    _mock_ready_database(monkeypatch)
    monkeypatch.setattr(speech_service, "get_speech_status", _speech_ready)
    monkeypatch.setattr(
        speech_service,
        "get_warmup_status",
        lambda: {"state": "disabled"},
    )

    response = readiness_service.get_readiness()
    assert response.ready is True
    assert response.components["database_navigation"].state == "ready"
    assert response.components["accent_routing"].state == "disabled"


def test_readiness_fails_on_navigation_count_mismatch(monkeypatch):
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://configured")
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "live")
    monkeypatch.setattr(settings, "SPEECH_WARMUP_ENABLED", False)
    _mock_ready_database(monkeypatch, bad_count=True)
    monkeypatch.setattr(speech_service, "get_speech_status", _speech_ready)
    monkeypatch.setattr(speech_service, "get_warmup_status", lambda: {"state": "disabled"})

    response = readiness_service.get_readiness()
    assert response.ready is False
    assert "museum_items" in response.components["database_navigation"].details["mismatches"]


def test_validation_errors_use_safe_envelope_and_request_id():
    client = TestClient(create_app())
    response = client.post("/api/query/preview", json={"session_id": str(uuid4())})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "request_validation_failed"
    assert response.json()["error"]["request_id"]
    assert response.headers["x-request-id"]


def test_unhandled_errors_do_not_expose_tracebacks():
    app = FastAPI()
    app.add_middleware(RequestIdMiddleware)
    register_error_handlers(app)

    @app.get("/boom")
    def boom():
        raise RuntimeError("private database path C:/secret")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/boom")
    payload = response.json()
    assert response.status_code == 500
    assert payload["error"]["code"] == "internal_server_error"
    assert "secret" not in payload["error"]["message"]


def test_preview_clarification_is_terminal_and_has_completed_at(monkeypatch):
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "live")
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://configured")
    monkeypatch.setattr(interactions_repository, "upsert_session", lambda **_: {})
    captured = {}
    monkeypatch.setattr(
        interactions_repository,
        "upsert_interaction",
        lambda payload: captured.update(payload) or {"log_id": 1},
    )
    request = SimpleNamespace(
        session_id=uuid4(), current_item_id=None, current_node_key=None, transcript="unclear"
    )
    response = QueryPreviewResponse(
        status="clarification",
        intent=IntentResult(name="information", confidence=0.7, method="deterministic_rules"),
        needs_clarification=True,
        clarification_type="transcript",
        clarification_message="Please say it again.",
        transcript_reliability=TranscriptReliability(
            level="uncertain", score=0.3, reason="unrecognized", retry_recommended=True
        ),
        normalized_query="unclear",
    )
    interaction_service.record_preview(
        request=request, request_id=uuid4(), response=response, elapsed_ms=5
    )
    assert captured["processing_status"] == "clarification"
    assert captured["completed_at"] is not None


def test_record_error_uses_failed_terminal_state(monkeypatch):
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "live")
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://configured")
    monkeypatch.setattr(interactions_repository, "upsert_session", lambda **_: {})
    captured = {}
    monkeypatch.setattr(
        interactions_repository,
        "upsert_interaction",
        lambda payload: captured.update(payload) or {"log_id": 3},
    )
    interaction_service.record_error(
        session_id=uuid4(), request_id=uuid4(), error_code="database_unavailable"
    )
    assert captured["processing_status"] == "failed"
    assert captured["completed_at"] is not None


def test_finalize_interaction_returns_existing_terminal_without_downgrade(monkeypatch):
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "live")
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://configured")
    session_id = uuid4()
    request_id = uuid4()
    monkeypatch.setattr(interactions_repository, "finalize_interaction", lambda **_: None)
    monkeypatch.setattr(
        interactions_repository,
        "get_interaction_by_request_id",
        lambda _request_id: {
            "log_id": 8,
            "request_id": request_id,
            "session_id": session_id,
            "processing_status": "completed",
        },
    )
    result = interaction_service.finalize_interaction(
        request_id,
        InteractionFinalizeRequest(session_id=session_id, status="cancelled"),
    )
    assert result.status == "completed"
    assert result.log_id == 8


def test_stale_finalization_uses_configured_cutoffs(monkeypatch):
    monkeypatch.setattr(settings, "INTERACTION_LOGGING_MODE", "live")
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://configured")
    captured = {}

    def interactions(*, cutoff):
        captured["interaction_cutoff"] = cutoff
        return [{"request_id": "x"}]

    def sessions(*, cutoff):
        captured["session_cutoff"] = cutoff
        return [{"session_id": "y"}]

    monkeypatch.setattr(interactions_repository, "finalize_stale_interactions", interactions)
    monkeypatch.setattr(interactions_repository, "expire_stale_sessions", sessions)
    result = interaction_service.finalize_stale_records()
    assert result == {"interactions": 1, "sessions": 1}
    assert captured["interaction_cutoff"] < datetime.now(timezone.utc)


def test_warmup_disabled_is_non_loading(monkeypatch):
    monkeypatch.setattr(settings, "SPEECH_WARMUP_ENABLED", False)
    state = speech_service.warm_up_general_model()
    assert state["state"] == "disabled"


def test_warmup_success_records_model_details(monkeypatch):
    monkeypatch.setattr(settings, "SPEECH_WARMUP_ENABLED", True)
    fake_backend = SimpleNamespace(
        warm_up_general=lambda: {"loaded": True, "device": "cpu", "model": "test"}
    )
    monkeypatch.setattr(
        speech_service,
        "get_runtime",
        lambda: SimpleNamespace(backend=fake_backend),
    )
    state = speech_service.warm_up_general_model()
    assert state["state"] == "ready"
    assert state["details"]["model"] == "test"


def test_startup_cleanup_only_removes_old_entries(tmp_path, monkeypatch):
    old_dir = tmp_path / "old"
    old_dir.mkdir()
    (old_dir / "audio.wav").write_bytes(b"x")
    new_dir = tmp_path / "new"
    new_dir.mkdir()
    old_time = time.time() - 7200
    os.utime(old_dir, (old_time, old_time))
    monkeypatch.setattr(settings, "SPEECH_TEMP_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "CLEAN_TEMP_AUDIO_ON_STARTUP", True)
    monkeypatch.setattr(settings, "TEMP_AUDIO_MAX_AGE_MINUTES", 60)

    removed = startup_service.cleanup_stale_audio()
    assert removed == 1
    assert not old_dir.exists()
    assert new_dir.exists()


def test_frozen_acceptance_dataset_is_large_unique_and_rating_free():
    path = Path(__file__).resolve().parents[1] / "data" / "evaluation" / "query_acceptance_cases.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    cases = payload["cases"]
    assert payload["case_count"] == len(cases)
    assert len(cases) >= 400
    assert len({case["id"] for case in cases}) == len(cases)
    assert len({case["expected_item_id"] for case in cases if case["expected_item_id"]}) >= 31
    assert "rating" not in json.dumps(payload).lower()
