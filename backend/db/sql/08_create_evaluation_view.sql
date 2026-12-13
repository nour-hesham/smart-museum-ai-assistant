-- =============================================================================
-- Smart Museum Assistant Kiosk
-- Mission 3.8: Read-only evaluation view
-- Safe: replaces only a view and does not modify stored interactions.
-- =============================================================================

CREATE OR REPLACE VIEW v_interaction_evaluation AS
SELECT
    il.log_id,
    il.request_id,
    il.session_id,
    il.timestamp,
    il.processing_status,
    il.current_node_key,
    il.destination_node_key,
    il.accent_label,
    il.accent_confidence,
    il.classifier_model_used,
    il.asr_model_used,
    il.routing_decision,
    il.routing_reason,
    il.transcript,
    il.transcript_quality,
    il.transcript_reliability_level,
    il.transcript_reliability_score,
    il.intent,
    il.intent_confidence,
    il.resolved_item_id,
    il.resolved_node_key,
    il.entity_name,
    il.entity_type,
    il.resolution_method,
    il.response_type,
    il.grounding_status,
    il.fallback_type,
    il.fallback_events,
    il.error_code,
    il.speech_latency_ms,
    il.preview_latency_ms,
    il.response_latency_ms,
    il.total_latency_ms,
    il.started_at,
    il.completed_at,
    il.updated_at,
    s.started_at AS session_started_at,
    s.ended_at AS session_ended_at,
    s.status AS session_status
FROM interaction_logs il
LEFT JOIN app_sessions s ON s.session_id = il.session_id;
