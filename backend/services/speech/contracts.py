"""Internal contracts shared by the speech runtime and model backends."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal


RoutingTarget = Literal["accent_adapter", "general_asr"]


@dataclass(frozen=True)
class PreparedAudio:
    path: Path
    duration_seconds: float
    sample_rate: int
    channels: int
    source_suffix: str
    source_content_type: str


@dataclass(frozen=True)
class AccentPrediction:
    label: str
    confidence: float
    model_used: str
    available: bool = True


@dataclass(frozen=True)
class RoutingDecision:
    target: RoutingTarget
    reason: str
    accent_label: str
    accent_confidence: float
    adapter_key: str | None = None


@dataclass(frozen=True)
class ASRTranscript:
    transcript: str
    model_used: str
    no_speech_probability: float | None = None
    avg_logprob: float | None = None


@dataclass(frozen=True)
class SpeechInferenceResult:
    transcript: str
    raw_transcript: str
    transcript_normalized: bool
    normalization_corrections: tuple[dict[str, str], ...]
    accent_label: str
    accent_confidence: float
    classifier_model_used: str
    routing_decision: RoutingTarget
    routing_reason: str
    model_used: str
    quality_ok: bool
    quality_reason: str | None
    audio_duration_seconds: float
    processing_latency_ms: int
