"""Best-effort persistent interaction logging and final lifecycle services."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

from config import settings
from core.errors import ApplicationServiceError, FeatureNotReadyError
from repositories import interactions_repository
from schemas.interactions import (
    EvaluationSummaryResponse,
    InteractionCreate,
    InteractionFinalizeRequest,
    InteractionFinalizeResponse,
    InteractionResponse,
    SessionStateResponse,
    SessionStateUpdate,
)

logger = logging.getLogger(__name__)
TERMINAL_STATUSES = {"clarification", "completed", "cancelled", "failed", "timed_out"}


def logging_enabled() -> bool:
    return settings.INTERACTION_LOGGING_MODE == "live" and bool(settings.DATABASE_URL)


def ensure_request_id(request_id: UUID | None = None) -> UUID:
    return request_id or uuid4()


def _privacy_filter(payload: dict[str, Any]) -> dict[str, Any]:
    filtered = dict(payload)
    if not settings.LOG_TRANSCRIPTS:
        filtered["transcript"] = None
    if not settings.LOG_RESPONSE_TEXT:
        filtered["response_text"] = None
    filtered.pop("audio_bytes", None)
    filtered.pop("audio_path", None)
    filtered.pop("local_path", None)
    return filtered


def _safe_repository_call(operation: str, function, *args, **kwargs):
    if not logging_enabled():
        return None
    try:
        return function(*args, **kwargs)
    except Exception:
        # Logging must never interrupt speech, RAG, map, or navigation flows.
        logger.exception("Interaction logging failed during %s.", operation)
        return None


def safe_upsert_session(
    *,
    session_id: UUID,
    current_item_id: str | None = None,
    current_node_key: str | None = None,
    last_intent: str | None = None,
    last_destination_node_key: str | None = None,
    status: str = "active",
):
    return _safe_repository_call(
        "session_upsert",
        interactions_repository.upsert_session,
        session_id=session_id,
        current_item_id=current_item_id,
        current_node_key=current_node_key,
        last_intent=last_intent,
        last_destination_node_key=last_destination_node_key,
        status=status,
    )


def safe_upsert_interaction(payload: dict[str, Any]):
    return _safe_repository_call(
        "interaction_upsert",
        interactions_repository.upsert_interaction,
        _privacy_filter(payload),
    )


def _link(row: dict | None) -> int | None:
    return int(row["log_id"]) if row and row.get("log_id") is not None else None


def _terminal_timestamp(status: str) -> datetime | None:
    return datetime.now(timezone.utc) if status in TERMINAL_STATUSES else None


def _require_logging() -> None:
    if settings.INTERACTION_LOGGING_MODE != "live":
        raise FeatureNotReadyError(
            code="interaction_logging_not_ready",
            message=(
                "Persistent interaction logging is disabled. Apply the logging "
                "migrations, set INTERACTION_LOGGING_MODE=live, and restart the backend."
            ),
            target_mission="3.8/3.9 configuration",
        )
    if not settings.DATABASE_URL:
        raise FeatureNotReadyError(
            code="interaction_database_not_configured",
            message="DATABASE_URL is required before persistent interaction logging can run.",
            target_mission="3.8/3.9 configuration",
        )


def record_interaction(interaction: InteractionCreate) -> InteractionResponse:
    _require_logging()
    request_id = ensure_request_id(interaction.request_id)
    safe_upsert_session(
        session_id=interaction.session_id,
        current_item_id=interaction.current_item_id,
        current_node_key=interaction.current_node_key,
        last_intent=interaction.intent,
        last_destination_node_key=interaction.destination_node_key,
    )
    payload = {**interaction.model_dump(), "request_id": request_id}
    if interaction.processing_status in TERMINAL_STATUSES:
        payload["completed_at"] = datetime.now(timezone.utc)
    try:
        row = interactions_repository.upsert_interaction(_privacy_filter(payload))
    except Exception as exc:
        raise ApplicationServiceError(
            status_code=503,
            code="interaction_persistence_failed",
            message="The interaction could not be stored. Check the logging migrations and database connection.",
            retryable=True,
        ) from exc
    return InteractionResponse(
        accepted=True,
        session_id=interaction.session_id,
        request_id=request_id,
        log_id=_link(row),
        status=interaction.processing_status,
        logging_mode=settings.INTERACTION_LOGGING_MODE,
    )


def finalize_interaction(
    request_id: UUID,
    finalization: InteractionFinalizeRequest,
) -> InteractionFinalizeResponse:
    _require_logging()
    try:
        row = interactions_repository.finalize_interaction(
            request_id=request_id,
            session_id=finalization.session_id,
            status=finalization.status,
            error_code=finalization.error_code,
            fallback_type=finalization.fallback_type,
            metadata=finalization.metadata,
        )
    except Exception as exc:
        raise ApplicationServiceError(
            status_code=503,
            code="interaction_finalization_failed",
            message="The interaction lifecycle could not be finalized.",
            retryable=True,
        ) from exc
    if not row:
        existing = interactions_repository.get_interaction_by_request_id(request_id)
        if not existing or str(existing.get("session_id")) != str(finalization.session_id):
            raise ApplicationServiceError(
                status_code=404,
                code="interaction_not_found",
                message="The interaction could not be found for this anonymous session.",
                retryable=False,
            )
        existing_status = str(existing.get("processing_status") or "completed")
        normalized_status = "failed" if existing_status == "error" else existing_status
        if normalized_status not in TERMINAL_STATUSES:
            normalized_status = finalization.status
        return InteractionFinalizeResponse(
            accepted=True,
            request_id=request_id,
            session_id=finalization.session_id,
            status=normalized_status,
            log_id=_link(existing),
            logging_mode=settings.INTERACTION_LOGGING_MODE,
        )
    return InteractionFinalizeResponse(
        accepted=True,
        request_id=request_id,
        session_id=finalization.session_id,
        status=finalization.status,
        log_id=_link(row),
        logging_mode=settings.INTERACTION_LOGGING_MODE,
    )


def update_session(session_id: UUID, update: SessionStateUpdate) -> SessionStateResponse:
    _require_logging()
    try:
        interactions_repository.upsert_session(
            session_id=session_id,
            current_item_id=update.current_item_id,
            current_node_key=update.current_node_key,
            last_intent=update.last_intent,
            last_destination_node_key=update.last_destination_node_key,
            status=update.status,
        )
    except Exception as exc:
        raise ApplicationServiceError(
            status_code=503,
            code="session_persistence_failed",
            message="The anonymous session state could not be stored.",
            retryable=True,
        ) from exc
    return SessionStateResponse(
        accepted=True,
        session_id=session_id,
        status=update.status,
        logging_mode=settings.INTERACTION_LOGGING_MODE,
    )


def record_transcription(
    *,
    session_id: UUID,
    request_id: UUID,
    current_item_id: str | None,
    current_node_key: str | None,
    result,
) -> int | None:
    safe_upsert_session(
        session_id=session_id,
        current_item_id=current_item_id,
        current_node_key=current_node_key,
    )
    row = safe_upsert_interaction(
        {
            "session_id": session_id,
            "request_id": request_id,
            "current_item_id": current_item_id,
            "current_node_key": current_node_key,
            "audio_duration_seconds": result.audio_duration_seconds,
            "transcript": result.transcript,
            "transcript_quality": result.quality_ok,
            "accent_label": result.accent_label,
            "accent_confidence": result.accent_confidence,
            "classifier_model_used": result.classifier_model_used,
            "asr_model_used": result.model_used,
            "routing_decision": result.routing_decision,
            "routing_reason": result.routing_reason,
            "speech_latency_ms": result.processing_latency_ms,
            "fallback_type": (
                "general_asr_fallback"
                if result.routing_decision == "general_asr"
                else "none"
            ),
            "processing_status": "transcribed",
        }
    )
    return _link(row)


def _fallback_for_preview(response) -> str:
    if not response.needs_clarification:
        return "none"
    return {
        "transcript": "transcript_retry",
        "entity": "entity_clarification",
        "intent": "intent_clarification",
    }.get(response.clarification_type, "clarification")


def record_preview(
    *,
    request,
    request_id: UUID,
    response,
    elapsed_ms: int,
) -> int | None:
    entity = response.entity
    reliability = response.transcript_reliability
    status = "clarification" if response.needs_clarification else "preview_resolved"
    response_type = "clarification" if response.needs_clarification else None
    if response.intent.name in {"map", "map_only"} and not response.needs_clarification:
        status = "completed"
        response_type = "map"

    safe_upsert_session(
        session_id=request.session_id,
        current_item_id=request.current_item_id,
        current_node_key=request.current_node_key,
        last_intent=response.intent.name,
        last_destination_node_key=entity.node_key if entity else None,
    )
    row = safe_upsert_interaction(
        {
            "session_id": request.session_id,
            "request_id": request_id,
            "current_item_id": request.current_item_id,
            "current_node_key": request.current_node_key,
            "transcript": request.transcript,
            "transcript_quality": (
                reliability.level == "usable" if reliability is not None else None
            ),
            "transcript_reliability_level": reliability.level if reliability else None,
            "transcript_reliability_score": reliability.score if reliability else None,
            "transcript_reliability_reason": reliability.reason if reliability else None,
            "intent": response.intent.name,
            "intent_confidence": response.intent.confidence,
            "resolved_item_id": entity.item_id if entity else None,
            "resolved_node_key": entity.node_key if entity else None,
            "destination_node_key": (
                entity.node_key if response.intent.name == "directions" and entity else None
            ),
            "entity_name": entity.label if entity else None,
            "entity_type": entity.entity_type if entity else None,
            "resolution_method": entity.resolution_method if entity else None,
            "response_type": response_type,
            "preview_latency_ms": elapsed_ms,
            "fallback_type": _fallback_for_preview(response),
            "processing_status": status,
            "completed_at": _terminal_timestamp(status),
        }
    )
    return _link(row)


def record_entity_resolution(*, request, request_id: UUID, response) -> int | None:
    entity = response.entity
    status = "clarification" if response.needs_clarification else "preview_resolved"
    row = safe_upsert_interaction(
        {
            "session_id": request.session_id,
            "request_id": request_id,
            "transcript": request.transcript,
            "intent": request.scope if request.scope in {"information", "directions"} else "unknown",
            "resolved_item_id": entity.item_id if entity else None,
            "resolved_node_key": entity.node_key if entity else None,
            "entity_name": entity.label if entity else None,
            "entity_type": entity.entity_type if entity else None,
            "resolution_method": entity.resolution_method if entity else None,
            "response_type": "clarification" if response.needs_clarification else None,
            "fallback_type": "entity_clarification" if response.needs_clarification else "none",
            "processing_status": status,
            "completed_at": _terminal_timestamp(status),
        }
    )
    return _link(row)


def record_information(
    *,
    request,
    request_id: UUID,
    response,
    total_latency_ms: int,
) -> int | None:
    fallback = "rag_not_in_document" if not response.grounded else "none"
    safe_upsert_session(
        session_id=request.session_id,
        current_item_id=request.item_id,
        last_intent="information",
    )
    row = safe_upsert_interaction(
        {
            "session_id": request.session_id,
            "request_id": request_id,
            "transcript": request.transcript,
            "intent": "information",
            "resolved_item_id": request.item_id,
            "entity_name": response.item_name,
            "entity_type": "museum_item",
            "resolution_method": request.resolution_method,
            "response_type": "rag",
            "response_text": response.answer,
            "grounding_status": response.grounding_status,
            "response_latency_ms": response.response_latency_ms,
            "total_latency_ms": total_latency_ms,
            "fallback_type": fallback,
            "processing_status": "completed",
            "completed_at": datetime.now(timezone.utc),
        }
    )
    return _link(row)


def record_navigation(
    *,
    session_id: UUID,
    request_id: UUID,
    current_item_id: str | None,
    current_node_key: str | None,
    destination_node_key: str,
    destination_label: str | None,
    response_text: str | None,
    elapsed_ms: int,
) -> int | None:
    safe_upsert_session(
        session_id=session_id,
        current_item_id=current_item_id,
        current_node_key=current_node_key,
        last_intent="directions",
        last_destination_node_key=destination_node_key,
    )
    row = safe_upsert_interaction(
        {
            "session_id": session_id,
            "request_id": request_id,
            "current_item_id": current_item_id,
            "current_node_key": current_node_key,
            "destination_node_key": destination_node_key,
            "intent": "directions",
            "resolved_node_key": destination_node_key,
            "entity_name": destination_label,
            "entity_type": "destination",
            "response_type": "navigation",
            "response_text": response_text,
            "response_latency_ms": elapsed_ms,
            "total_latency_ms": elapsed_ms,
            "fallback_type": "none",
            "processing_status": "completed",
            "completed_at": datetime.now(timezone.utc),
        }
    )
    return _link(row)


def record_error(
    *,
    session_id: UUID,
    request_id: UUID,
    error_code: str,
    current_item_id: str | None = None,
    current_node_key: str | None = None,
    fallback_type: str | None = None,
) -> int | None:
    safe_upsert_session(
        session_id=session_id,
        current_item_id=current_item_id,
        current_node_key=current_node_key,
    )
    row = safe_upsert_interaction(
        {
            "session_id": session_id,
            "request_id": request_id,
            "current_item_id": current_item_id,
            "current_node_key": current_node_key,
            "response_type": "error",
            "fallback_type": fallback_type or "provider_error",
            "error_code": error_code,
            "processing_status": "failed",
            "completed_at": datetime.now(timezone.utc),
        }
    )
    return _link(row)


def finalize_stale_records() -> dict[str, int]:
    """Best-effort close abandoned interactions and expired anonymous sessions."""

    if not logging_enabled():
        return {"interactions": 0, "sessions": 0}
    now = datetime.now(timezone.utc)
    interactions = _safe_repository_call(
        "stale_interaction_finalization",
        interactions_repository.finalize_stale_interactions,
        cutoff=now - timedelta(minutes=settings.STALE_INTERACTION_MINUTES),
    ) or []
    sessions = _safe_repository_call(
        "stale_session_expiry",
        interactions_repository.expire_stale_sessions,
        cutoff=now - timedelta(minutes=settings.SESSION_EXPIRY_MINUTES),
    ) or []
    return {"interactions": len(interactions), "sessions": len(sessions)}


def evaluation_summary(
    *,
    start: datetime | None = None,
    end: datetime | None = None,
) -> EvaluationSummaryResponse:
    if not settings.EVALUATION_SUMMARY_ENABLED:
        raise FeatureNotReadyError(
            code="evaluation_summary_disabled",
            message="The evaluation summary endpoint is disabled by configuration.",
            target_mission="3.8/3.9 configuration",
        )
    if not logging_enabled():
        raise FeatureNotReadyError(
            code="interaction_logging_not_ready",
            message="Evaluation data is unavailable until persistent logging is enabled.",
            target_mission="3.8/3.9 configuration",
        )
    if start is not None and end is not None and start >= end:
        raise ApplicationServiceError(
            status_code=422,
            code="invalid_evaluation_window",
            message="The evaluation start time must be earlier than the end time.",
            retryable=False,
        )

    try:
        summary = interactions_repository.get_summary(start, end) or {}

        def distribution(column: str) -> dict[str, int]:
            rows = interactions_repository.get_distribution(column, start, end)
            return {str(row["label"]): int(row["count"]) for row in rows}

        distributions = {
            "intent": distribution("intent"),
            "fallback": distribution("fallback_type"),
            "resolution_method": distribution("resolution_method"),
            "grounding_status": distribution("grounding_status"),
            "error_code": distribution("error_code"),
        }
    except ApplicationServiceError:
        raise
    except Exception as exc:
        raise ApplicationServiceError(
            status_code=503,
            code="evaluation_query_failed",
            message=(
                "Evaluation data could not be read. Check the database connection "
                "and apply the final logging migrations."
            ),
            retryable=True,
        ) from exc

    total = int(summary.get("total_interactions") or 0)
    completed = int(summary.get("completed_interactions") or 0)
    terminal = int(summary.get("terminal_interactions") or 0)
    task_success_rate = completed / terminal if terminal else None
    return EvaluationSummaryResponse(
        generated_at=datetime.now(timezone.utc),
        window_start=start,
        window_end=end,
        total_interactions=total,
        completed_interactions=completed,
        error_interactions=int(summary.get("error_interactions") or 0),
        clarification_interactions=int(summary.get("clarification_interactions") or 0),
        transcript_retry_interactions=int(summary.get("transcript_retry_interactions") or 0),
        general_asr_interactions=int(summary.get("general_asr_interactions") or 0),
        accent_adapter_interactions=int(summary.get("accent_adapter_interactions") or 0),
        grounded_rag_interactions=int(summary.get("grounded_rag_interactions") or 0),
        unavailable_rag_interactions=int(summary.get("unavailable_rag_interactions") or 0),
        average_latency_ms=(
            float(summary["average_latency_ms"])
            if summary.get("average_latency_ms") is not None
            else None
        ),
        median_latency_ms=(
            float(summary["median_latency_ms"])
            if summary.get("median_latency_ms") is not None
            else None
        ),
        p95_latency_ms=(
            float(summary["p95_latency_ms"])
            if summary.get("p95_latency_ms") is not None
            else None
        ),
        terminal_interactions=terminal,
        stale_interactions=int(summary.get("stale_interactions") or 0),
        cancelled_interactions=int(summary.get("cancelled_interactions") or 0),
        timed_out_interactions=int(summary.get("timed_out_interactions") or 0),
        task_success_rate=task_success_rate,
        intent_distribution=distributions["intent"],
        fallback_distribution=distributions["fallback"],
        resolution_method_distribution=distributions["resolution_method"],
        grounding_status_distribution=distributions["grounding_status"],
        error_code_distribution=distributions["error_code"],
    )
