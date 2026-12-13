"""Final deployment readiness checks for Version 2.9.0.

Checks are read-only and intentionally separate process liveness from optional
accent-routing availability. A disabled experimental classifier never blocks the
core visitor experience.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from config import settings
from db.database import fetch_all, fetch_one
from schemas.system import ReadinessComponent, ReadinessResponse
from services import speech_service


REQUIRED_LOG_COLUMNS = {
    "request_id",
    "processing_status",
    "started_at",
    "completed_at",
    "fallback_events",
    "updated_at",
}


def _component(
    *,
    state: str,
    required: bool,
    message: str,
    details: dict[str, object] | None = None,
) -> ReadinessComponent:
    return ReadinessComponent(
        state=state,
        required=required,
        ready=state == "ready" or (state == "disabled" and not required),
        message=message,
        details=details or {},
    )


def _database_checks() -> tuple[ReadinessComponent, ReadinessComponent, list[str]]:
    if not settings.DATABASE_URL:
        message = "DATABASE_URL is not configured."
        return (
            _component(state="error", required=True, message=message),
            _component(
                state="disabled",
                required=False,
                message="Persistent logging is unavailable without a database.",
            ),
            [message],
        )

    try:
        counts = fetch_one(
            """
            SELECT
              (SELECT COUNT(*)::int FROM museum_items) AS museum_items,
              (SELECT COUNT(*)::int FROM map_nodes) AS map_nodes,
              (SELECT COUNT(*)::int FROM map_edges) AS map_edges,
              (SELECT COUNT(*)::int FROM precomputed_paths) AS precomputed_paths,
              (SELECT COUNT(*)::int FROM map_nodes WHERE can_be_current_location = TRUE)
                AS current_locations,
              (SELECT COUNT(*)::int FROM map_nodes WHERE can_be_destination = TRUE)
                AS destinations,
              (SELECT COUNT(*)::int FROM precomputed_paths
                 WHERE from_node_key = to_node_key) AS self_routes;
            """
        ) or {}
        columns = fetch_all(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'interaction_logs';
            """
        )
        evaluation_view = fetch_one(
            """
            SELECT table_name
            FROM information_schema.views
            WHERE table_schema = 'public'
              AND table_name = 'v_interaction_evaluation';
            """
        )
    except Exception:
        message = "PostgreSQL could not be reached or the required schema is unavailable."
        return (
            _component(state="error", required=True, message=message),
            _component(state="error", required=False, message=message),
            [message],
        )

    expected = {
        "museum_items": settings.READINESS_EXPECTED_MUSEUM_ITEMS,
        "map_nodes": settings.READINESS_EXPECTED_MAP_NODES,
        "map_edges": settings.READINESS_EXPECTED_MAP_EDGES,
        "precomputed_paths": settings.READINESS_EXPECTED_PRECOMPUTED_PATHS,
        "current_locations": settings.READINESS_EXPECTED_CURRENT_LOCATIONS,
        "destinations": settings.READINESS_EXPECTED_DESTINATIONS,
        "self_routes": 0,
    }
    actual = {key: int(counts.get(key) or 0) for key in expected}
    mismatches = {
        key: {"expected": expected[key], "actual": actual[key]}
        for key in expected
        if expected[key] != actual[key]
    }
    database_ready = not mismatches
    database_message = (
        "Museum content and navigation counts are valid."
        if database_ready
        else "Museum content or navigation counts do not match the approved release."
    )

    found_columns = {str(row["column_name"]) for row in columns}
    missing_columns = sorted(REQUIRED_LOG_COLUMNS - found_columns)
    logging_requested = settings.INTERACTION_LOGGING_MODE == "live"
    logging_ready = logging_requested and not missing_columns and bool(evaluation_view)
    if not logging_requested:
        logging_component = _component(
            state="disabled",
            required=False,
            message="Persistent interaction logging is disabled by configuration.",
        )
    else:
        logging_component = _component(
            state="ready" if logging_ready else "error",
            required=False,
            message=(
                "Persistent logging and evaluation view are ready."
                if logging_ready
                else "Apply the interaction logging migrations before enabling logging."
            ),
            details={
                "missing_columns": missing_columns,
                "evaluation_view_present": bool(evaluation_view),
            },
        )

    issues: list[str] = []
    if mismatches:
        issues.append("Database count mismatch: " + ", ".join(sorted(mismatches)))
    if logging_requested and not logging_ready:
        issues.append("Interaction logging schema is incomplete.")

    return (
        _component(
            state="ready" if database_ready else "error",
            required=True,
            message=database_message,
            details={"counts": actual, "mismatches": mismatches},
        ),
        logging_component,
        issues,
    )


def get_readiness() -> ReadinessResponse:
    components: dict[str, ReadinessComponent] = {}
    issues: list[str] = []

    database, logging, database_issues = _database_checks()
    components["database_navigation"] = database
    components["interaction_logging"] = logging
    issues.extend(database_issues)

    rag_enabled = settings.RAG_PIPELINE_MODE == "live"
    rag_ready = rag_enabled and bool(settings.GROQ_API_KEY.strip())
    if not rag_enabled:
        components["controlled_rag"] = _component(
            state="disabled",
            required=True,
            message="Controlled RAG is disabled by configuration.",
        )
        issues.append("Controlled RAG is disabled.")
    else:
        components["controlled_rag"] = _component(
            state="ready" if rag_ready else "error",
            required=True,
            message=(
                "Groq controlled RAG is configured."
                if rag_ready
                else "GROQ_API_KEY is missing."
            ),
            details={"provider": settings.RAG_PROVIDER, "model": settings.RAG_MODEL},
        )
        if not rag_ready:
            issues.append("Controlled RAG key is missing.")

    speech = speech_service.get_speech_status()
    warmup = speech_service.get_warmup_status()
    core_speech_ready = speech.ready
    if settings.SPEECH_WARMUP_ENABLED:
        core_speech_ready = core_speech_ready and warmup["state"] == "ready"
    components["general_asr"] = _component(
        state="ready" if core_speech_ready else "error",
        required=True,
        message=(
            "General ASR is ready for visitor requests."
            if core_speech_ready
            else "General ASR is unavailable or still warming up."
        ),
        details={
            "mode": speech.mode,
            "model": settings.GENERAL_ASR_MODEL_ID,
            "warmup": warmup,
            "issues": speech.issues,
        },
    )
    if not core_speech_ready:
        issues.append("General ASR is not ready.")

    if not settings.ACCENT_ROUTING_ENABLED:
        components["accent_routing"] = _component(
            state="disabled",
            required=False,
            message="Accent routing is safely disabled; general ASR remains available.",
            details={"fallback": "general_asr"},
        )
    else:
        components["accent_routing"] = _component(
            state="ready" if speech.accent_routing_ready else "degraded",
            required=False,
            message=(
                "Approved accent adapters are ready."
                if speech.accent_routing_ready
                else "Accent routing is enabled but the approved bundle is not ready; general ASR will be used."
            ),
            details={
                "available_adapters": speech.available_adapters,
                "bundle_valid": speech.bundle_valid,
                "production_approved": speech.bundle_production_approved,
            },
        )
        if not speech.accent_routing_ready:
            issues.append("Accent routing is degraded; general ASR fallback remains active.")

    required_ready = all(
        component.ready for component in components.values() if component.required
    )
    degraded = any(
        component.state in {"degraded", "error"}
        for component in components.values()
        if not component.required
    )
    return ReadinessResponse(
        ready=required_ready,
        degraded=degraded,
        application=settings.APP_NAME,
        version=settings.APP_VERSION,
        contract_version=settings.API_CONTRACT_VERSION,
        checked_at=datetime.now(timezone.utc),
        components=components,
        issues=issues,
    )
