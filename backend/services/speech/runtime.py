"""Accent-aware runtime orchestration with fail-safe general-ASR fallback."""

from __future__ import annotations

import logging
import time

from config import settings

from .contracts import AccentPrediction, PreparedAudio, SpeechInferenceResult
from .provider import SpeechModelBackend
from .quality import assess_transcript_quality
from .routing import decide_asr_route
from .transcript_normalizer import normalize_museum_transcript


logger = logging.getLogger(__name__)


class SpeechRuntime:
    def __init__(self, backend: SpeechModelBackend) -> None:
        self.backend = backend

    def _predict_accent(self, audio: PreparedAudio) -> AccentPrediction:
        status = self.backend.bundle_status
        if not settings.ACCENT_CLASSIFICATION_ENABLED:
            return AccentPrediction(label="unknown", confidence=0.0, model_used="not_run", available=False)
        if not status.valid or not status.classifier_available:
            return AccentPrediction(
                label="unknown",
                confidence=0.0,
                model_used="not_run",
                available=False,
            )
        if status.manifest and status.manifest.sample_rate != audio.sample_rate:
            logger.error(
                "Accent bundle sample rate %s does not match prepared audio %s.",
                status.manifest.sample_rate,
                audio.sample_rate,
            )
            return AccentPrediction(
                label="unknown",
                confidence=0.0,
                model_used="sample_rate_mismatch",
                available=False,
            )
        try:
            return self.backend.classify(audio)
        except Exception as exc:  # noqa: BLE001 - intentional fail-safe boundary.
            logger.exception("Accent classification failed; using general ASR.")
            return AccentPrediction(
                label="unknown",
                confidence=0.0,
                model_used="classifier_failed",
                available=False,
            )

    def transcribe(self, audio: PreparedAudio) -> SpeechInferenceResult:
        started = time.perf_counter()
        prediction = self._predict_accent(audio)
        status = self.backend.bundle_status
        routable = set(settings.accent_routable_labels)
        if status.manifest:
            routable &= set(status.manifest.routable_accents)

        decision = decide_asr_route(
            prediction=prediction,
            threshold=settings.ACCENT_CONFIDENCE_THRESHOLD,
            routing_enabled=settings.ACCENT_ROUTING_ENABLED,
            bundle_approved=status.production_approved,
            other_label=settings.ACCENT_OTHER_LABEL,
            routable_labels=routable,
            available_adapters=self.backend.available_adapters,
        )

        if decision.target == "accent_adapter" and decision.adapter_key:
            try:
                transcript_result = self.backend.transcribe_adapter(
                    audio,
                    decision.adapter_key,
                )
            except Exception:  # noqa: BLE001 - adapter failure must not break visitor flow.
                logger.exception("Accent adapter failed; retrying with clean general ASR.")
                decision = decision.__class__(
                    target="general_asr",
                    reason="adapter_failed",
                    accent_label=decision.accent_label,
                    accent_confidence=decision.accent_confidence,
                )
                transcript_result = self.backend.transcribe_general(audio)
        else:
            transcript_result = self.backend.transcribe_general(audio)

        normalized = normalize_museum_transcript(transcript_result.transcript)
        quality = assess_transcript_quality(
            normalized.transcript,
            min_alpha_chars=settings.TRANSCRIPT_MIN_ALPHA_CHARS,
            max_no_speech_probability=settings.TRANSCRIPT_MAX_NO_SPEECH_PROBABILITY,
            min_avg_logprob=settings.TRANSCRIPT_MIN_AVG_LOGPROB,
            no_speech_probability=transcript_result.no_speech_probability,
            avg_logprob=transcript_result.avg_logprob,
        )

        latency_ms = int(round((time.perf_counter() - started) * 1000))
        return SpeechInferenceResult(
            transcript=quality.transcript,
            raw_transcript=transcript_result.transcript.strip(),
            transcript_normalized=bool(normalized.corrections),
            normalization_corrections=normalized.corrections,
            accent_label=prediction.label,
            accent_confidence=prediction.confidence,
            classifier_model_used=prediction.model_used,
            routing_decision=decision.target,
            routing_reason=decision.reason,
            model_used=transcript_result.model_used,
            quality_ok=quality.quality_ok,
            quality_reason=quality.reason,
            audio_duration_seconds=audio.duration_seconds,
            processing_latency_ms=latency_ms,
        )
