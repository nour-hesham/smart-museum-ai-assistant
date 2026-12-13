"""Validate final logging migrations without changing stored visitor data."""

from __future__ import annotations

from db.database import fetch_all, fetch_one


REQUIRED_INTERACTION_COLUMNS = {
    "request_id",
    "audio_duration_seconds",
    "classifier_model_used",
    "asr_model_used",
    "routing_decision",
    "routing_reason",
    "transcript_reliability_level",
    "transcript_reliability_score",
    "intent_confidence",
    "resolved_item_id",
    "resolved_node_key",
    "resolution_method",
    "grounding_status",
    "error_code",
    "processing_status",
    "started_at",
    "completed_at",
    "metadata",
    "fallback_events",
    "updated_at",
}


def main() -> int:
    columns = fetch_all(
        """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'interaction_logs';
        """
    )
    found = {row["column_name"] for row in columns}
    missing = sorted(REQUIRED_INTERACTION_COLUMNS - found)

    view = fetch_one(
        """
        SELECT table_name
        FROM information_schema.views
        WHERE table_schema = 'public'
          AND table_name = 'v_interaction_evaluation';
        """
    )
    integrity = fetch_one(
        """
        SELECT
          COUNT(*) FILTER (WHERE request_id IS NULL)::int AS null_request_ids,
          (COUNT(*) - COUNT(DISTINCT request_id))::int AS duplicate_request_ids,
          COUNT(*) FILTER (
            WHERE processing_status IN ('clarification','completed','cancelled','failed','timed_out','error')
              AND completed_at IS NULL
          )::int AS terminal_without_completed_at,
          COUNT(*) FILTER (WHERE user_rating IS NOT NULL)::int AS legacy_non_null_rating_rows
        FROM interaction_logs;
        """
    ) or {}

    print("Mission 3.9 interaction logging validation")
    print("==========================================")
    print(f"missing_columns: {missing}")
    print(f"evaluation_view_present: {bool(view)}")
    for key, value in integrity.items():
        print(f"{key}: {value}")

    failed = bool(
        missing
        or not view
        or integrity.get("duplicate_request_ids")
        or integrity.get("null_request_ids")
        or integrity.get("terminal_without_completed_at")
    )
    if failed:
        print("FAILED: apply migrations 07, 08, and 09, then rerun this validator.")
        return 1

    print("PASSED: final interaction logging schema is ready.")
    print(
        "Note: ratings remain outside product scope. The legacy database column is "
        "nullable and is not exposed, displayed, written, or evaluated."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
