"""Speech-transcription API contracts."""

from __future__ import annotations

from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field

from schemas.common import StrictModel


class TranscriptionResponse(StrictModel):
    request_id: UUID = Field(default_factory=uuid4)
    interaction_id: int | None = Field(default=None, ge=1)
    transcript: str
    raw_transcript: str | None = None
    transcript_normalized: bool = False
    normalization_corrections: list[dict[str, str]] = Field(default_factory=list)
    accent_label: str = Field(min_length=1)
    accent_confidence: float = Field(ge=0.0, le=1.0)
    classifier_model_used: str = Field(min_length=1)
    routing_decision: Literal["accent_adapter", "general_asr"]
    routing_reason: str = Field(min_length=1)
    model_used: str = Field(min_length=1)
    quality_ok: bool
    quality_reason: str | None = None
    audio_duration_seconds: float = Field(ge=0.0)
    processing_latency_ms: int = Field(ge=0)
    is_mock: bool = False


class SpeechStatusResponse(StrictModel):
    mode: Literal["disabled", "mock", "live"]
    ready: bool
    provider: str
    general_asr_ready: bool
    accent_classification_enabled: bool = False
    accent_classification_ready: bool = False
    accent_routing_enabled: bool
    accent_routing_ready: bool
    low_confidence_fallback: Literal["general_asr"] = "general_asr"
    confidence_threshold: float = Field(ge=0.0, le=1.0)
    bundle_found: bool
    bundle_valid: bool
    bundle_production_approved: bool
    bundle_version: str | None = None
    routable_accents: list[str]
    available_adapters: list[str]
    issues: list[str]
    warmup_enabled: bool = False
    warmup_state: Literal["disabled", "not_started", "loading", "ready", "failed"] = "disabled"
    model_loaded: bool = False
