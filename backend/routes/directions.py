"""Precomputed museum directions endpoints with Mission 3.8 tracing."""

import time
from uuid import UUID

from fastapi import APIRouter, Query

from services import interaction_service, navigation_service

router = APIRouter(prefix="/api/directions", tags=["Directions"])


def _logged_route(
    *,
    route_factory,
    session_id: UUID | None,
    request_id: UUID | None,
    current_item_id: str | None,
    current_node_key: str | None,
    destination_node_key: str,
):
    normalized_session_id = session_id if isinstance(session_id, UUID) else None
    normalized_request_id = request_id if isinstance(request_id, UUID) else None
    trace_id = interaction_service.ensure_request_id(normalized_request_id)
    started = time.perf_counter()
    try:
        result = route_factory()
    except Exception as exc:
        if normalized_session_id is not None:
            interaction_service.record_error(
                session_id=normalized_session_id,
                request_id=trace_id,
                current_item_id=current_item_id,
                current_node_key=current_node_key,
                error_code=(
                    f"directions_http_{getattr(exc, 'status_code', 500)}"
                ),
                fallback_type="route_error",
            )
        raise

    elapsed_ms = max(1, round((time.perf_counter() - started) * 1000))
    if normalized_session_id is None and normalized_request_id is None:
        return result

    interaction_id = None
    if normalized_session_id is not None:
        interaction_id = interaction_service.record_navigation(
            session_id=normalized_session_id,
            request_id=trace_id,
            current_item_id=current_item_id,
            current_node_key=result.get("from_node_key") or current_node_key,
            destination_node_key=destination_node_key,
            destination_label=result.get("to_label"),
            response_text=result.get("instructions_text"),
            elapsed_ms=elapsed_ms,
        )

    return {
        **result,
        "request_id": str(trace_id),
        "interaction_id": interaction_id,
    }


@router.get("")
def get_directions(
    from_node_key: str = Query(..., description="Current scanned node key"),
    to_node_key: str = Query(..., description="Destination node key"),
    session_id: UUID | None = Query(default=None),
    request_id: UUID | None = Query(default=None),
):
    """Return a stored route and update the same interaction trace when supplied."""

    return _logged_route(
        route_factory=lambda: navigation_service.get_route(from_node_key, to_node_key),
        session_id=session_id,
        request_id=request_id,
        current_item_id=None,
        current_node_key=from_node_key,
        destination_node_key=to_node_key,
    )


@router.get("/by-item")
def get_directions_by_item(
    from_item_id: str = Query(..., description="Current scanned item_id"),
    to_node_key: str = Query(..., description="Destination node key"),
    session_id: UUID | None = Query(default=None),
    request_id: UUID | None = Query(default=None),
):
    """Resolve an item QR to its start node and return the stored route."""

    return _logged_route(
        route_factory=lambda: navigation_service.get_route_from_item(
            from_item_id,
            to_node_key,
        ),
        session_id=session_id,
        request_id=request_id,
        current_item_id=from_item_id,
        current_node_key=None,
        destination_node_key=to_node_key,
    )
