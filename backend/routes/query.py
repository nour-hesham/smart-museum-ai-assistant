"""Query-preview, entity-resolution, and controlled-information endpoints."""

import time

from fastapi import APIRouter, HTTPException

from core.errors import ApplicationServiceError
from schemas.common import ErrorResponse
from schemas.query import (
    EntityResolutionRequest,
    EntityResolutionResponse,
    InformationRequest,
    InformationResponse,
    QueryPreviewRequest,
    QueryPreviewResponse,
)
from services import (
    entity_resolver,
    information_service,
    interaction_service,
    query_service,
)

router = APIRouter(prefix="/api/query", tags=["Query"])


@router.post(
    "/resolve-entity",
    response_model=EntityResolutionResponse,
    summary="Resolve a Museum Entity",
)
def resolve_entity(request: EntityResolutionRequest):
    """Resolve explicit names, aliases, context, and safe fuzzy matches."""

    response = entity_resolver.resolve_entity(request)
    if request.session_id is None:
        return response

    trace_id = interaction_service.ensure_request_id(request.request_id)
    interaction_id = interaction_service.record_entity_resolution(
        request=request,
        request_id=trace_id,
        response=response,
    )
    return response.model_copy(
        update={"request_id": trace_id, "interaction_id": interaction_id}
    )


@router.post(
    "/preview",
    response_model=QueryPreviewResponse,
    responses={503: {"model": ErrorResponse}},
)
def preview_query(request: QueryPreviewRequest):
    """Detect intent, resolve context, and automatically log the decision."""

    trace_id = interaction_service.ensure_request_id(request.request_id)
    started = time.perf_counter()
    try:
        response = query_service.preview_query(request)
    except ApplicationServiceError as exc:
        interaction_service.record_error(
            session_id=request.session_id,
            request_id=trace_id,
            current_item_id=request.current_item_id,
            current_node_key=request.current_node_key,
            error_code=exc.code,
        )
        raise
    except Exception:
        interaction_service.record_error(
            session_id=request.session_id,
            request_id=trace_id,
            current_item_id=request.current_item_id,
            current_node_key=request.current_node_key,
            error_code="query_preview_unhandled_error",
        )
        raise

    elapsed_ms = max(1, round((time.perf_counter() - started) * 1000))
    interaction_id = interaction_service.record_preview(
        request=request,
        request_id=trace_id,
        response=response,
        elapsed_ms=elapsed_ms,
    )
    return response.model_copy(
        update={"request_id": trace_id, "interaction_id": interaction_id}
    )


@router.post(
    "/information",
    response_model=InformationResponse,
    responses={
        404: {"description": "Museum item not found"},
        409: {"description": "Museum document unavailable or invalid"},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        504: {"model": ErrorResponse},
    },
)
def information_answer(request: InformationRequest):
    """Generate and automatically log one document-grounded answer."""

    trace_id = interaction_service.ensure_request_id(request.request_id)
    started = time.perf_counter()
    try:
        response = information_service.generate_information_answer(request)
    except HTTPException as exc:
        interaction_service.record_error(
            session_id=request.session_id,
            request_id=trace_id,
            current_item_id=request.item_id,
            error_code=f"information_http_{exc.status_code}",
        )
        raise
    except ApplicationServiceError as exc:
        interaction_service.record_error(
            session_id=request.session_id,
            request_id=trace_id,
            current_item_id=request.item_id,
            error_code=exc.code,
        )
        raise
    except Exception:
        interaction_service.record_error(
            session_id=request.session_id,
            request_id=trace_id,
            current_item_id=request.item_id,
            error_code="information_unhandled_error",
        )
        raise

    total_latency_ms = max(1, round((time.perf_counter() - started) * 1000))
    interaction_id = interaction_service.record_information(
        request=request,
        request_id=trace_id,
        response=response,
        total_latency_ms=total_latency_ms,
    )
    return response.model_copy(
        update={"request_id": trace_id, "interaction_id": interaction_id}
    )
