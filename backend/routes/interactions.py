"""Mission 3.8 persistent session, interaction, and evaluation endpoints."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Query

from schemas.common import ErrorResponse
from schemas.interactions import (
    EvaluationSummaryResponse,
    InteractionCreate,
    InteractionFinalizeRequest,
    InteractionFinalizeResponse,
    InteractionResponse,
    SessionStateResponse,
    SessionStateUpdate,
)
from services import interaction_service

router = APIRouter(prefix="/api", tags=["Interactions"])


@router.post(
    "/interactions",
    response_model=InteractionResponse,
    responses={503: {"model": ErrorResponse}},
)
def create_interaction(interaction: InteractionCreate):
    """Persist a development/integration event.

    Normal visitor requests are logged automatically by speech, query, RAG,
    map, and directions endpoints. No user-rating field is accepted.
    """

    return interaction_service.record_interaction(interaction)


@router.patch(
    "/interactions/{request_id}/finalize",
    response_model=InteractionFinalizeResponse,
    responses={404: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
def finalize_interaction(request_id: UUID, finalization: InteractionFinalizeRequest):
    """Finalize one request as completed, clarification, cancelled, failed, or timed out."""

    return interaction_service.finalize_interaction(request_id, finalization)


@router.put(
    "/sessions/{session_id}",
    response_model=SessionStateResponse,
    responses={503: {"model": ErrorResponse}},
)
def update_session(session_id: UUID, update: SessionStateUpdate):
    """Synchronize anonymous tab-scoped visitor context."""

    return interaction_service.update_session(session_id, update)


@router.get(
    "/evaluation/summary",
    response_model=EvaluationSummaryResponse,
    responses={503: {"model": ErrorResponse}},
)
def evaluation_summary(
    start: datetime | None = Query(default=None),
    end: datetime | None = Query(default=None),
):
    """Return aggregate operational metrics without exposing visitor transcripts."""

    return interaction_service.evaluation_summary(start=start, end=end)
