"""Mission 3.7 real browser-audio transcription endpoints."""

from uuid import UUID

from fastapi import APIRouter, File, Form, UploadFile

from schemas.common import ErrorResponse
from schemas.speech import SpeechStatusResponse, TranscriptionResponse
from services import speech_service

router = APIRouter(prefix="/api", tags=["Speech"])


@router.get("/speech/status", response_model=SpeechStatusResponse)
def speech_status():
    """Report general-ASR and accent-routing readiness without loading models."""

    return speech_service.get_speech_status()


@router.post(
    "/transcribe",
    response_model=TranscriptionResponse,
    responses={
        400: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
        415: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        504: {"model": ErrorResponse},
    },
)
async def transcribe_audio(
    audio: UploadFile = File(...),
    duration_seconds: float = Form(...),
    session_id: UUID = Form(...),
    request_id: UUID | None = Form(default=None),
    current_item_id: str | None = Form(default=None),
    current_node_key: str | None = Form(default=None),
):
    """Normalize audio, apply confidence-gated routing, and transcribe it."""

    return await speech_service.transcribe_audio_upload(
        audio=audio,
        duration_seconds=duration_seconds,
        session_id=session_id,
        request_id=request_id,
        current_item_id=current_item_id,
        current_node_key=current_node_key,
    )
