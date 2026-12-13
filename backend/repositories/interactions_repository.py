"""PostgreSQL persistence for Mission 3.8 sessions and interaction traces."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg2.extras import Json

from db.database import execute_returning, fetch_all, fetch_one


UPSERT_SESSION_SQL = """
INSERT INTO app_sessions (
    session_id,
    current_item_id,
    current_node_key,
    last_intent,
    last_destination_node_key,
    status,
    updated_at,
    last_interaction_at
)
VALUES (%s, %s, %s, %s, %s, %s, NOW(), NOW())
ON CONFLICT (session_id) DO UPDATE SET
    current_item_id = COALESCE(EXCLUDED.current_item_id, app_sessions.current_item_id),
    current_node_key = COALESCE(EXCLUDED.current_node_key, app_sessions.current_node_key),
    last_intent = COALESCE(EXCLUDED.last_intent, app_sessions.last_intent),
    last_destination_node_key = COALESCE(
        EXCLUDED.last_destination_node_key,
        app_sessions.last_destination_node_key
    ),
    status = COALESCE(EXCLUDED.status, app_sessions.status),
    updated_at = NOW(),
    last_interaction_at = NOW(),
    ended_at = CASE
        WHEN EXCLUDED.status IN ('completed', 'abandoned', 'expired') THEN COALESCE(app_sessions.ended_at, NOW())
        ELSE NULL
    END
RETURNING session_id, status;
"""


UPSERT_INTERACTION_SQL = """
INSERT INTO interaction_logs (
    request_id,
    session_id,
    timestamp,
    scanned_item_id,
    current_node_key,
    destination_node_key,
    accent_label,
    accent_confidence,
    transcript,
    transcript_quality,
    entity_name,
    entity_type,
    response_type,
    response_text,
    response_latency_ms,
    fallback_type,
    fallback_events,
    audio_duration_seconds,
    classifier_model_used,
    asr_model_used,
    routing_decision,
    routing_reason,
    transcript_reliability_level,
    transcript_reliability_score,
    transcript_reliability_reason,
    intent,
    intent_confidence,
    resolved_item_id,
    resolved_node_key,
    resolution_method,
    grounding_status,
    speech_latency_ms,
    preview_latency_ms,
    total_latency_ms,
    error_code,
    processing_status,
    started_at,
    completed_at,
    metadata,
    updated_at
)
VALUES (
    %(request_id)s,
    %(session_id)s,
    COALESCE(%(timestamp)s, NOW()),
    %(current_item_id)s,
    %(current_node_key)s,
    %(destination_node_key)s,
    %(accent_label)s,
    %(accent_confidence)s,
    %(transcript)s,
    %(transcript_quality)s,
    %(entity_name)s,
    %(entity_type)s,
    %(response_type)s,
    %(response_text)s,
    %(response_latency_ms)s,
    %(fallback_type)s,
    %(fallback_events)s,
    %(audio_duration_seconds)s,
    %(classifier_model_used)s,
    %(asr_model_used)s,
    %(routing_decision)s,
    %(routing_reason)s,
    %(transcript_reliability_level)s,
    %(transcript_reliability_score)s,
    %(transcript_reliability_reason)s,
    %(intent)s,
    %(intent_confidence)s,
    %(resolved_item_id)s,
    %(resolved_node_key)s,
    %(resolution_method)s,
    %(grounding_status)s,
    %(speech_latency_ms)s,
    %(preview_latency_ms)s,
    %(total_latency_ms)s,
    %(error_code)s,
    %(processing_status)s,
    COALESCE(%(started_at)s, NOW()),
    %(completed_at)s,
    %(metadata)s,
    NOW()
)
ON CONFLICT (request_id) DO UPDATE SET
    session_id = COALESCE(EXCLUDED.session_id, interaction_logs.session_id),
    scanned_item_id = COALESCE(EXCLUDED.scanned_item_id, interaction_logs.scanned_item_id),
    current_node_key = COALESCE(EXCLUDED.current_node_key, interaction_logs.current_node_key),
    destination_node_key = COALESCE(EXCLUDED.destination_node_key, interaction_logs.destination_node_key),
    accent_label = COALESCE(EXCLUDED.accent_label, interaction_logs.accent_label),
    accent_confidence = COALESCE(EXCLUDED.accent_confidence, interaction_logs.accent_confidence),
    transcript = COALESCE(EXCLUDED.transcript, interaction_logs.transcript),
    transcript_quality = COALESCE(EXCLUDED.transcript_quality, interaction_logs.transcript_quality),
    entity_name = COALESCE(EXCLUDED.entity_name, interaction_logs.entity_name),
    entity_type = COALESCE(EXCLUDED.entity_type, interaction_logs.entity_type),
    response_type = COALESCE(EXCLUDED.response_type, interaction_logs.response_type),
    response_text = COALESCE(EXCLUDED.response_text, interaction_logs.response_text),
    response_latency_ms = COALESCE(EXCLUDED.response_latency_ms, interaction_logs.response_latency_ms),
    fallback_type = CASE
        WHEN EXCLUDED.fallback_type IS NULL OR EXCLUDED.fallback_type = 'none'
            THEN interaction_logs.fallback_type
        ELSE EXCLUDED.fallback_type
    END,
    fallback_events = (
        SELECT COALESCE(jsonb_agg(to_jsonb(event_name) ORDER BY event_name), '[]'::jsonb)
        FROM (
            SELECT DISTINCT event_name
            FROM jsonb_array_elements_text(
                COALESCE(interaction_logs.fallback_events, '[]'::jsonb)
                || COALESCE(EXCLUDED.fallback_events, '[]'::jsonb)
            ) AS fallback_event(event_name)
        ) unique_events
    ),
    audio_duration_seconds = COALESCE(EXCLUDED.audio_duration_seconds, interaction_logs.audio_duration_seconds),
    classifier_model_used = COALESCE(EXCLUDED.classifier_model_used, interaction_logs.classifier_model_used),
    asr_model_used = COALESCE(EXCLUDED.asr_model_used, interaction_logs.asr_model_used),
    routing_decision = COALESCE(EXCLUDED.routing_decision, interaction_logs.routing_decision),
    routing_reason = COALESCE(EXCLUDED.routing_reason, interaction_logs.routing_reason),
    transcript_reliability_level = COALESCE(
        EXCLUDED.transcript_reliability_level,
        interaction_logs.transcript_reliability_level
    ),
    transcript_reliability_score = COALESCE(
        EXCLUDED.transcript_reliability_score,
        interaction_logs.transcript_reliability_score
    ),
    transcript_reliability_reason = COALESCE(
        EXCLUDED.transcript_reliability_reason,
        interaction_logs.transcript_reliability_reason
    ),
    intent = COALESCE(EXCLUDED.intent, interaction_logs.intent),
    intent_confidence = COALESCE(EXCLUDED.intent_confidence, interaction_logs.intent_confidence),
    resolved_item_id = COALESCE(EXCLUDED.resolved_item_id, interaction_logs.resolved_item_id),
    resolved_node_key = COALESCE(EXCLUDED.resolved_node_key, interaction_logs.resolved_node_key),
    resolution_method = COALESCE(EXCLUDED.resolution_method, interaction_logs.resolution_method),
    grounding_status = COALESCE(EXCLUDED.grounding_status, interaction_logs.grounding_status),
    speech_latency_ms = COALESCE(EXCLUDED.speech_latency_ms, interaction_logs.speech_latency_ms),
    preview_latency_ms = COALESCE(EXCLUDED.preview_latency_ms, interaction_logs.preview_latency_ms),
    total_latency_ms = COALESCE(EXCLUDED.total_latency_ms, interaction_logs.total_latency_ms),
    error_code = COALESCE(EXCLUDED.error_code, interaction_logs.error_code),
    processing_status = EXCLUDED.processing_status,
    completed_at = COALESCE(EXCLUDED.completed_at, interaction_logs.completed_at),
    metadata = COALESCE(interaction_logs.metadata, '{}'::jsonb) || EXCLUDED.metadata,
    updated_at = NOW()
RETURNING log_id, request_id, session_id, processing_status;
"""


SUMMARY_SQL = """
SELECT
    COUNT(*)::int AS total_interactions,
    COUNT(*) FILTER (WHERE processing_status = 'completed')::int AS completed_interactions,
    COUNT(*) FILTER (WHERE processing_status IN ('failed', 'timed_out', 'error'))::int AS error_interactions,
    COUNT(*) FILTER (WHERE processing_status IN ('clarification', 'completed', 'cancelled', 'failed', 'timed_out', 'error'))::int AS terminal_interactions,
    COUNT(*) FILTER (WHERE processing_status IN ('started', 'transcribed', 'preview_resolved'))::int AS stale_interactions,
    COUNT(*) FILTER (WHERE processing_status = 'cancelled')::int AS cancelled_interactions,
    COUNT(*) FILTER (WHERE processing_status = 'timed_out')::int AS timed_out_interactions,
    COUNT(*) FILTER (WHERE response_type = 'clarification')::int AS clarification_interactions,
    COUNT(*) FILTER (WHERE fallback_type = 'transcript_retry' OR fallback_events ? 'transcript_retry')::int AS transcript_retry_interactions,
    COUNT(*) FILTER (WHERE routing_decision = 'general_asr')::int AS general_asr_interactions,
    COUNT(*) FILTER (WHERE routing_decision = 'accent_adapter')::int AS accent_adapter_interactions,
    COUNT(*) FILTER (WHERE grounding_status = 'grounded')::int AS grounded_rag_interactions,
    COUNT(*) FILTER (WHERE grounding_status = 'not_in_document')::int AS unavailable_rag_interactions,
    AVG(COALESCE(total_latency_ms, response_latency_ms, preview_latency_ms, speech_latency_ms))::float
        AS average_latency_ms,
    percentile_cont(0.50) WITHIN GROUP (
        ORDER BY COALESCE(total_latency_ms, response_latency_ms, preview_latency_ms, speech_latency_ms)
    )::float AS median_latency_ms,
    percentile_cont(0.95) WITHIN GROUP (
        ORDER BY COALESCE(total_latency_ms, response_latency_ms, preview_latency_ms, speech_latency_ms)
    )::float AS p95_latency_ms
FROM interaction_logs
WHERE (%s IS NULL OR timestamp >= %s)
  AND (%s IS NULL OR timestamp < %s);
"""


def _distribution_query(column: str) -> str:
    allowed = {
        "intent",
        "fallback_type",
        "resolution_method",
        "grounding_status",
        "error_code",
    }
    if column not in allowed:
        raise ValueError(f"Unsupported distribution column: {column}")
    return f"""
        SELECT COALESCE({column}, 'none') AS label, COUNT(*)::int AS count
        FROM interaction_logs
        WHERE (%s IS NULL OR timestamp >= %s)
          AND (%s IS NULL OR timestamp < %s)
        GROUP BY COALESCE({column}, 'none')
        ORDER BY count DESC, label;
    """


def upsert_session(
    *,
    session_id: UUID,
    current_item_id: str | None = None,
    current_node_key: str | None = None,
    last_intent: str | None = None,
    last_destination_node_key: str | None = None,
    status: str = "active",
):
    return execute_returning(
        UPSERT_SESSION_SQL,
        (
            str(session_id),
            current_item_id,
            current_node_key,
            last_intent,
            last_destination_node_key,
            status,
        ),
    )


def upsert_interaction(payload: dict[str, Any]):
    parameters = {
        "request_id": str(payload["request_id"]),
        "session_id": str(payload["session_id"]),
        "timestamp": payload.get("timestamp"),
        "current_item_id": payload.get("current_item_id"),
        "current_node_key": payload.get("current_node_key"),
        "destination_node_key": payload.get("destination_node_key"),
        "accent_label": payload.get("accent_label"),
        "accent_confidence": payload.get("accent_confidence"),
        "transcript": payload.get("transcript"),
        "transcript_quality": payload.get("transcript_quality"),
        "entity_name": payload.get("entity_name"),
        "entity_type": payload.get("entity_type"),
        "response_type": payload.get("response_type"),
        "response_text": payload.get("response_text"),
        "response_latency_ms": payload.get("response_latency_ms"),
        "fallback_type": payload.get("fallback_type"),
        "fallback_events": Json(
            [payload["fallback_type"]]
            if payload.get("fallback_type") not in {None, "none"}
            else []
        ),
        "audio_duration_seconds": payload.get("audio_duration_seconds"),
        "classifier_model_used": payload.get("classifier_model_used"),
        "asr_model_used": payload.get("asr_model_used"),
        "routing_decision": payload.get("routing_decision"),
        "routing_reason": payload.get("routing_reason"),
        "transcript_reliability_level": payload.get("transcript_reliability_level"),
        "transcript_reliability_score": payload.get("transcript_reliability_score"),
        "transcript_reliability_reason": payload.get("transcript_reliability_reason"),
        "intent": payload.get("intent"),
        "intent_confidence": payload.get("intent_confidence"),
        "resolved_item_id": payload.get("resolved_item_id"),
        "resolved_node_key": payload.get("resolved_node_key"),
        "resolution_method": payload.get("resolution_method"),
        "grounding_status": payload.get("grounding_status"),
        "speech_latency_ms": payload.get("speech_latency_ms"),
        "preview_latency_ms": payload.get("preview_latency_ms"),
        "total_latency_ms": payload.get("total_latency_ms"),
        "error_code": payload.get("error_code"),
        "processing_status": payload.get("processing_status") or "started",
        "started_at": payload.get("started_at"),
        "completed_at": payload.get("completed_at"),
        "metadata": Json(payload.get("metadata") or {}),
    }
    return execute_returning(UPSERT_INTERACTION_SQL, parameters)


def get_interaction_by_request_id(request_id: UUID):
    return fetch_one(
        """
        SELECT * FROM interaction_logs WHERE request_id = %s;
        """,
        (str(request_id),),
    )


def get_summary(start: datetime | None, end: datetime | None):
    params = (start, start, end, end)
    return fetch_one(SUMMARY_SQL, params)


def get_distribution(column: str, start: datetime | None, end: datetime | None):
    params = (start, start, end, end)
    if column == "fallback_type":
        return fetch_all(
            """
            SELECT event_name AS label, COUNT(*)::int AS count
            FROM interaction_logs il
            CROSS JOIN LATERAL jsonb_array_elements_text(
                CASE
                    WHEN COALESCE(il.fallback_events, '[]'::jsonb) = '[]'::jsonb
                         AND il.fallback_type IS NOT NULL
                         AND il.fallback_type <> 'none'
                    THEN jsonb_build_array(il.fallback_type)
                    ELSE COALESCE(il.fallback_events, '[]'::jsonb)
                END
            ) AS event(event_name)
            WHERE (%s IS NULL OR il.timestamp >= %s)
              AND (%s IS NULL OR il.timestamp < %s)
            GROUP BY event_name
            ORDER BY count DESC, event_name;
            """,
            params,
        )
    return fetch_all(_distribution_query(column), params)


def export_rows(start: datetime | None = None, end: datetime | None = None):
    return fetch_all(
        """
        SELECT
            request_id,
            session_id,
            timestamp,
            current_node_key,
            destination_node_key,
            accent_label,
            accent_confidence,
            classifier_model_used,
            asr_model_used,
            routing_decision,
            routing_reason,
            transcript,
            transcript_quality,
            transcript_reliability_level,
            transcript_reliability_score,
            intent,
            intent_confidence,
            resolved_item_id,
            resolved_node_key,
            entity_name,
            entity_type,
            resolution_method,
            response_type,
            grounding_status,
            fallback_type,
            fallback_events,
            error_code,
            processing_status,
            speech_latency_ms,
            preview_latency_ms,
            response_latency_ms,
            total_latency_ms,
            started_at,
            completed_at
        FROM interaction_logs
        WHERE (%s IS NULL OR timestamp >= %s)
          AND (%s IS NULL OR timestamp < %s)
        ORDER BY timestamp, log_id;
        """,
        (start, start, end, end),
    )

TERMINAL_STATUSES = {"clarification", "completed", "cancelled", "failed", "timed_out", "error"}
INTERMEDIATE_STATUSES = {"started", "transcribed", "preview_resolved"}


def finalize_interaction(
    *,
    request_id: UUID,
    session_id: UUID,
    status: str,
    error_code: str | None = None,
    fallback_type: str | None = None,
    metadata: dict[str, Any] | None = None,
):
    if status not in TERMINAL_STATUSES - {"error"}:
        raise ValueError(f"Unsupported terminal status: {status}")
    return execute_returning(
        """
        UPDATE interaction_logs
        SET processing_status = %s,
            error_code = COALESCE(%s, error_code),
            fallback_type = CASE
                WHEN %s IS NULL OR %s = 'none' THEN fallback_type
                ELSE %s
            END,
            fallback_events = CASE
                WHEN %s IS NULL OR %s = 'none' THEN fallback_events
                ELSE (
                    SELECT COALESCE(jsonb_agg(to_jsonb(event_name) ORDER BY event_name), '[]'::jsonb)
                    FROM (
                        SELECT DISTINCT event_name
                        FROM jsonb_array_elements_text(
                            COALESCE(fallback_events, '[]'::jsonb) || jsonb_build_array(%s)
                        ) AS event(event_name)
                    ) unique_events
                )
            END,
            metadata = COALESCE(metadata, '{}'::jsonb) || %s,
            completed_at = COALESCE(completed_at, NOW()),
            updated_at = NOW()
        WHERE request_id = %s AND session_id = %s
          AND processing_status IN ('started', 'transcribed', 'preview_resolved')
        RETURNING log_id, request_id, session_id, processing_status;
        """,
        (
            status,
            error_code,
            fallback_type,
            fallback_type,
            fallback_type,
            fallback_type,
            fallback_type,
            fallback_type,
            Json(metadata or {}),
            str(request_id),
            str(session_id),
        ),
    )


def finalize_stale_interactions(*, cutoff: datetime):
    return fetch_all(
        """
        UPDATE interaction_logs
        SET processing_status = 'timed_out',
            error_code = COALESCE(error_code, 'request_abandoned'),
            fallback_type = CASE
                WHEN fallback_type IS NULL OR fallback_type = 'none'
                THEN 'request_abandoned'
                ELSE fallback_type
            END,
            fallback_events = (
                SELECT COALESCE(jsonb_agg(to_jsonb(event_name) ORDER BY event_name), '[]'::jsonb)
                FROM (
                    SELECT DISTINCT event_name
                    FROM jsonb_array_elements_text(
                        COALESCE(interaction_logs.fallback_events, '[]'::jsonb)
                        || jsonb_build_array('request_abandoned')
                    ) AS event(event_name)
                ) unique_events
            ),
            completed_at = COALESCE(completed_at, NOW()),
            updated_at = NOW()
        WHERE processing_status IN ('started', 'transcribed', 'preview_resolved')
          AND updated_at < %s
        RETURNING request_id, session_id, processing_status;
        """,
        (cutoff,),
    )


def expire_stale_sessions(*, cutoff: datetime):
    return fetch_all(
        """
        UPDATE app_sessions
        SET status = 'expired',
            ended_at = COALESCE(ended_at, NOW()),
            updated_at = NOW()
        WHERE status = 'active'
          AND COALESCE(last_interaction_at, updated_at, started_at) < %s
        RETURNING session_id, status;
        """,
        (cutoff,),
    )


def get_integrity_metrics():
    return fetch_one(
        """
        SELECT
          COUNT(*)::int AS total_rows,
          COUNT(DISTINCT request_id)::int AS unique_request_ids,
          COUNT(*) FILTER (WHERE request_id IS NULL)::int AS null_request_ids,
          COUNT(*) FILTER (WHERE processing_status IN ('started','transcribed','preview_resolved'))::int AS intermediate_rows,
          COUNT(*) FILTER (WHERE processing_status IN ('clarification','completed','cancelled','failed','timed_out','error') AND completed_at IS NULL)::int AS terminal_without_completed_at,
          COUNT(*) FILTER (WHERE processing_status IN ('failed','timed_out','error') AND error_code IS NULL)::int AS failed_without_error_code,
          COUNT(*) FILTER (WHERE user_rating IS NOT NULL)::int AS non_null_rating_rows
        FROM interaction_logs;
        """
    )
