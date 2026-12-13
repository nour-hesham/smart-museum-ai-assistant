"""Mission 3.7 browser-audio validation and speech-runtime orchestration."""

from __future__ import annotations

import asyncio
import shutil
import threading
import time
from functools import lru_cache
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, UploadFile

from config import settings
from core.errors import ApplicationServiceError, FeatureNotReadyError
from schemas.speech import SpeechStatusResponse, TranscriptionResponse
from services.speech.audio import AudioPreprocessor
from services.speech.provider import (
    TransformersSpeechBackend,
    speech_ml_dependencies_available,
)
from services.speech.runtime import SpeechRuntime
from services import interaction_service


_WARMUP_LOCK = threading.RLock()
_WARMUP_STATE: dict[str, object] = {
    "state": "disabled",
    "started_at": None,
    "finished_at": None,
    "error": None,
    "details": {},
}


def get_warmup_status() -> dict[str, object]:
    with _WARMUP_LOCK:
        return dict(_WARMUP_STATE)


def _set_warmup_state(**updates) -> None:
    with _WARMUP_LOCK:
        _WARMUP_STATE.update(updates)


def warm_up_general_model() -> dict[str, object]:
    """Synchronously load and warm the clean general Whisper model."""

    if not settings.SPEECH_WARMUP_ENABLED:
        _set_warmup_state(state="disabled", error=None)
        return get_warmup_status()
    _set_warmup_state(
        state="loading",
        started_at=time.time(),
        finished_at=None,
        error=None,
        details={},
    )
    try:
        details = get_runtime().backend.warm_up_general()
    except Exception as exc:
        _set_warmup_state(
            state="failed",
            finished_at=time.time(),
            error=type(exc).__name__,
            details={},
        )
        return get_warmup_status()
    _set_warmup_state(
        state="ready",
        finished_at=time.time(),
        error=None,
        details=details,
    )
    return get_warmup_status()


def start_warmup_background() -> None:
    """Start one daemon warm-up thread; repeated calls are harmless."""

    if not settings.SPEECH_WARMUP_ENABLED:
        _set_warmup_state(state="disabled", error=None)
        return
    with _WARMUP_LOCK:
        if _WARMUP_STATE.get("state") in {"loading", "ready"}:
            return
        _WARMUP_STATE.update({"state": "not_started", "error": None})
    thread = threading.Thread(
        target=warm_up_general_model,
        name="museum-asr-warmup",
        daemon=True,
    )
    thread.start()


@lru_cache(maxsize=1)
def get_runtime() -> SpeechRuntime:
    return SpeechRuntime(TransformersSpeechBackend())


def clear_runtime_cache() -> None:
    get_runtime.cache_clear()


def _ffmpeg_available() -> bool:
    return bool(
        shutil.which(settings.SPEECH_FFMPEG_PATH)
        or Path(settings.SPEECH_FFMPEG_PATH).is_file()
    )


def get_speech_status() -> SpeechStatusResponse:
    dependencies_ready, missing_dependencies = speech_ml_dependencies_available()
    ffmpeg_ready = _ffmpeg_available()
    issues: list[str] = []

    if not dependencies_ready:
        issues.append(
            "Missing ML dependencies: " + ", ".join(missing_dependencies)
        )
    if not ffmpeg_ready:
        issues.append("FFmpeg is not available on PATH.")

    runtime = get_runtime()
    bundle = runtime.backend.bundle_status
    issues.extend(bundle.issues)
    sample_rate_matches = True
    if bundle.manifest and bundle.manifest.sample_rate != settings.AUDIO_SAMPLE_RATE:
        sample_rate_matches = False
        issues.append(
            "Model bundle sample_rate does not match AUDIO_SAMPLE_RATE: "
            f"{bundle.manifest.sample_rate} != {settings.AUDIO_SAMPLE_RATE}."
        )

    general_ready = dependencies_ready and ffmpeg_ready
    classification_ready = (
        general_ready
        and settings.ACCENT_CLASSIFICATION_ENABLED
        and bundle.valid
        and bundle.classifier_available
        and sample_rate_matches
    )
    accent_ready = (
        classification_ready
        and settings.ACCENT_ROUTING_ENABLED
        and bundle.valid
        and bundle.production_approved
        and sample_rate_matches
        and bool(bundle.available_adapters)
    )
    ready = settings.SPEECH_PIPELINE_MODE == "live" and general_ready

    return SpeechStatusResponse(
        mode=settings.SPEECH_PIPELINE_MODE,
        ready=ready,
        provider=settings.SPEECH_PROVIDER,
        general_asr_ready=general_ready,
        accent_classification_enabled=settings.ACCENT_CLASSIFICATION_ENABLED,
        accent_classification_ready=classification_ready,
        accent_routing_enabled=settings.ACCENT_ROUTING_ENABLED,
        accent_routing_ready=accent_ready,
        confidence_threshold=settings.ACCENT_CONFIDENCE_THRESHOLD,
        bundle_found=bundle.found,
        bundle_valid=bundle.valid,
        bundle_production_approved=bundle.production_approved,
        bundle_version=bundle.bundle_version,
        routable_accents=list(settings.accent_routable_labels),
        available_adapters=sorted(bundle.available_adapters),
        issues=issues,
        warmup_enabled=settings.SPEECH_WARMUP_ENABLED,
        warmup_state=str(get_warmup_status().get("state") or "disabled"),
        model_loaded=bool(getattr(runtime.backend, "general_model_loaded", False)),
    )


def _validate_declared_audio(
    *,
    audio: UploadFile,
    duration_seconds: float,
    session_id: UUID,
) -> tuple[str, str]:
    del session_id  # UUID validation is performed by FastAPI/Pydantic.

    if duration_seconds <= 0:
        raise HTTPException(status_code=400, detail="Audio duration must be positive.")
    if duration_seconds < settings.MIN_AUDIO_LENGTH_SECONDS:
        raise HTTPException(
            status_code=400,
            detail=(
                "Audio duration is too short. Speak for at least "
                f"{settings.MIN_AUDIO_LENGTH_SECONDS:g} seconds."
            ),
        )
    if duration_seconds > settings.MAX_AUDIO_LENGTH_SECONDS:
        raise HTTPException(
            status_code=400,
            detail=(
                "Audio duration exceeds the maximum of "
                f"{settings.MAX_AUDIO_LENGTH_SECONDS} seconds."
            ),
        )

    filename = audio.filename or ""
    suffix = Path(filename).suffix.lower()
    content_type = (audio.content_type or "").split(";", 1)[0].strip().lower()
    if suffix not in settings.allowed_audio_extensions:
        raise HTTPException(
            status_code=415,
            detail="Unsupported audio extension. Use WebM, M4A/MP4, WAV, or OGG.",
        )
    if content_type not in settings.allowed_audio_content_types:
        raise HTTPException(
            status_code=415,
            detail="Unsupported audio content type. Use WebM, M4A/MP4, WAV, or OGG.",
        )
    return suffix, content_type


async def _read_upload(audio: UploadFile) -> bytes:
    max_bytes = settings.MAX_AUDIO_SIZE_MB * 1024 * 1024
    payload = await audio.read(max_bytes + 1)
    await audio.seek(0)
    if not payload:
        raise HTTPException(status_code=400, detail="The uploaded audio file is empty.")
    if len(payload) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Audio file exceeds the {settings.MAX_AUDIO_SIZE_MB} MB limit.",
        )
    return payload


def _transcribe_sync(
    *,
    payload: bytes,
    suffix: str,
    content_type: str,
) -> TranscriptionResponse:
    preprocessor = AudioPreprocessor(
        sample_rate=settings.AUDIO_SAMPLE_RATE,
        min_duration_seconds=settings.MIN_AUDIO_LENGTH_SECONDS,
        max_duration_seconds=settings.MAX_AUDIO_LENGTH_SECONDS,
        ffmpeg_path=settings.SPEECH_FFMPEG_PATH,
        conversion_timeout_seconds=settings.AUDIO_CONVERSION_TIMEOUT_SECONDS,
        temp_root=settings.speech_temp_path,
    )
    with preprocessor.prepare(
        payload=payload,
        suffix=suffix,
        content_type=content_type,
    ) as prepared:
        result = get_runtime().transcribe(prepared)

    return TranscriptionResponse(
        transcript=result.transcript,
        raw_transcript=result.raw_transcript,
        transcript_normalized=result.transcript_normalized,
        normalization_corrections=list(result.normalization_corrections),
        accent_label=result.accent_label or "unknown",
        accent_confidence=result.accent_confidence,
        classifier_model_used=result.classifier_model_used or "not_run",
        routing_decision=result.routing_decision,
        routing_reason=result.routing_reason,
        model_used=result.model_used,
        quality_ok=result.quality_ok,
        quality_reason=result.quality_reason,
        audio_duration_seconds=round(result.audio_duration_seconds, 3),
        processing_latency_ms=result.processing_latency_ms,
        is_mock=False,
    )


async def transcribe_audio_upload(
    *,
    audio: UploadFile,
    duration_seconds: float,
    session_id: UUID,
    request_id: UUID | None = None,
    current_item_id: str | None = None,
    current_node_key: str | None = None,
) -> TranscriptionResponse:
    trace_id = interaction_service.ensure_request_id(request_id)

    if settings.SPEECH_PIPELINE_MODE != "live":
        raise FeatureNotReadyError(
            code="speech_backend_not_ready",
            message=(
                "The live speech pipeline is disabled. Keep VITE_SPEECH_MODE=mock "
                "or enable and configure Mission 3.7."
            ),
            target_mission="3.7 configuration",
        )

    status = get_speech_status()
    warmup_state = str(get_warmup_status().get("state") or "disabled")
    if settings.SPEECH_WARMUP_ENABLED and warmup_state in {"not_started", "loading"}:
        interaction_service.record_error(
            session_id=session_id,
            request_id=trace_id,
            current_item_id=current_item_id,
            current_node_key=current_node_key,
            error_code="speech_model_warming_up",
        )
        raise ApplicationServiceError(
            status_code=503,
            code="speech_model_warming_up",
            message="The speech model is still preparing. Please try again in a moment.",
            retryable=True,
            details={"request_id": str(trace_id)},
        )
    if not status.general_asr_ready:
        interaction_service.record_error(
            session_id=session_id,
            request_id=trace_id,
            current_item_id=current_item_id,
            current_node_key=current_node_key,
            error_code="speech_runtime_not_ready",
        )
        raise ApplicationServiceError(
            status_code=503,
            code="speech_runtime_not_ready",
            message=(
                "The speech runtime is not ready. Install requirements_ml.txt and "
                "FFmpeg, then restart the backend."
            ),
            retryable=False,
            details={"issues": status.issues, "request_id": str(trace_id)},
        )

    try:
        suffix, content_type = _validate_declared_audio(
            audio=audio,
            duration_seconds=duration_seconds,
            session_id=session_id,
        )
        payload = await _read_upload(audio)
        response = await asyncio.wait_for(
            asyncio.to_thread(
                _transcribe_sync,
                payload=payload,
                suffix=suffix,
                content_type=content_type,
            ),
            timeout=settings.SPEECH_INFERENCE_TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError as exc:
        interaction_service.record_error(
            session_id=session_id,
            request_id=trace_id,
            current_item_id=current_item_id,
            current_node_key=current_node_key,
            error_code="speech_inference_timeout",
        )
        raise ApplicationServiceError(
            status_code=504,
            code="speech_inference_timeout",
            message="Speech processing took too long. Please try again.",
            retryable=True,
            details={"request_id": str(trace_id)},
        ) from exc
    except HTTPException as exc:
        interaction_service.record_error(
            session_id=session_id,
            request_id=trace_id,
            current_item_id=current_item_id,
            current_node_key=current_node_key,
            error_code=f"speech_http_{exc.status_code}",
            fallback_type="audio_validation_error",
        )
        raise
    except ApplicationServiceError as exc:
        interaction_service.record_error(
            session_id=session_id,
            request_id=trace_id,
            current_item_id=current_item_id,
            current_node_key=current_node_key,
            error_code=exc.code,
        )
        raise
    except Exception as exc:
        interaction_service.record_error(
            session_id=session_id,
            request_id=trace_id,
            current_item_id=current_item_id,
            current_node_key=current_node_key,
            error_code="speech_model_unavailable",
        )
        raise ApplicationServiceError(
            status_code=503,
            code="speech_model_unavailable",
            message=(
                "Speech recognition is temporarily unavailable. Check the model cache "
                "and network connection, then try again."
            ),
            retryable=True,
            details={"request_id": str(trace_id)},
        ) from exc

    interaction_id = interaction_service.record_transcription(
        session_id=session_id,
        request_id=trace_id,
        current_item_id=current_item_id,
        current_node_key=current_node_key,
        result=response,
    )
    return response.model_copy(
        update={"request_id": trace_id, "interaction_id": interaction_id}
    )
