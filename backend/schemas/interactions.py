"""Mission 3.8 interaction logging, session, and evaluation contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from schemas.common import StrictModel


InteractionIntent = Literal[
    "information",
    "directions",
    "map",
    "map_only",
    "exhibit_info",
    "facility_info",
    "unknown",
]
ResponseType = Literal[
    "rag",
    "deterministic",
    "navigation",
    "map",
    "clarification",
    "error",
]
ProcessingStatus = Literal[
    "started",
    "transcribed",
    "preview_resolved",
    "clarification",
    "completed",
    "cancelled",
    "failed",
    "timed_out",
    "error",
]

TerminalProcessingStatus = Literal[
    "clarification",
    "completed",
    "cancelled",
    "failed",
    "timed_out",
]


class InteractionCreate(StrictModel):
    """Explicit write contract retained for development and integration tests.

    Normal visitor flows are logged automatically by the backend. The frontend
    does not need to reconstruct technical metadata and no rating field is
    exposed in this contract.
    """

    session_id: UUID
    request_id: UUID | None = None
    timestamp: datetime | None = None
    current_item_id: str | None = Field(default=None, pattern=r"^[a-z0-9_]+$")
    current_node_key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_]+$")
    destination_node_key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_]+$")
    audio_duration_seconds: float | None = Field(default=None, ge=0.0, le=120.0)
    transcript: str | None = Field(default=None, max_length=4000)
    transcript_quality: bool | None = None
    transcript_reliability_level: Literal["usable", "uncertain", "unusable"] | None = None
    transcript_reliability_score: float | None = Field(default=None, ge=0.0, le=1.0)
    transcript_reliability_reason: str | None = Field(default=None, max_length=160)
    accent_label: str | None = Field(default=None, max_length=120)
    accent_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    classifier_model_used: str | None = Field(default=None, max_length=255)
    asr_model_used: str | None = Field(default=None, max_length=255)
    routing_decision: str | None = Field(default=None, max_length=120)
    routing_reason: str | None = Field(default=None, max_length=160)
    intent: InteractionIntent = "unknown"
    intent_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    resolved_item_id: str | None = Field(default=None, pattern=r"^[a-z0-9_]+$")
    resolved_node_key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_]+$")
    entity_name: str | None = Field(default=None, max_length=240)
    entity_type: str | None = Field(default=None, max_length=80)
    resolution_method: str | None = Field(default=None, max_length=120)
    response_type: ResponseType | None = None
    response_text: str | None = Field(default=None, max_length=12000)
    grounding_status: str | None = Field(default=None, max_length=120)
    speech_latency_ms: int | None = Field(default=None, ge=0)
    preview_latency_ms: int | None = Field(default=None, ge=0)
    response_latency_ms: int | None = Field(default=None, ge=0)
    total_latency_ms: int | None = Field(default=None, ge=0)
    fallback_type: str | None = Field(default=None, max_length=120)
    error_code: str | None = Field(default=None, max_length=160)
    processing_status: ProcessingStatus = "started"


class InteractionResponse(StrictModel):
    accepted: bool
    session_id: UUID
    request_id: UUID
    log_id: int | None = None
    status: ProcessingStatus
    logging_mode: str


class InteractionFinalizeRequest(StrictModel):
    session_id: UUID
    status: TerminalProcessingStatus
    error_code: str | None = Field(default=None, max_length=160)
    fallback_type: str | None = Field(default=None, max_length=120)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class InteractionFinalizeResponse(StrictModel):
    accepted: bool
    request_id: UUID
    session_id: UUID
    status: TerminalProcessingStatus
    log_id: int | None = None
    logging_mode: str


class SessionStateUpdate(StrictModel):
    current_item_id: str | None = Field(default=None, pattern=r"^[a-z0-9_]+$")
    current_node_key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_]+$")
    last_intent: str | None = Field(default=None, max_length=80)
    last_destination_node_key: str | None = Field(
        default=None,
        pattern=r"^[A-Za-z0-9_]+$",
    )
    status: Literal["active", "completed", "abandoned", "expired"] = "active"


class SessionStateResponse(StrictModel):
    accepted: bool
    session_id: UUID
    status: str
    logging_mode: str


class EvaluationSummaryResponse(StrictModel):
    generated_at: datetime
    window_start: datetime | None = None
    window_end: datetime | None = None
    total_interactions: int = Field(ge=0)
    completed_interactions: int = Field(ge=0)
    error_interactions: int = Field(ge=0)
    clarification_interactions: int = Field(ge=0)
    transcript_retry_interactions: int = Field(ge=0)
    general_asr_interactions: int = Field(ge=0)
    accent_adapter_interactions: int = Field(ge=0)
    grounded_rag_interactions: int = Field(ge=0)
    unavailable_rag_interactions: int = Field(ge=0)
    average_latency_ms: float | None = Field(default=None, ge=0)
    median_latency_ms: float | None = Field(default=None, ge=0)
    p95_latency_ms: float | None = Field(default=None, ge=0)
    terminal_interactions: int = Field(default=0, ge=0)
    stale_interactions: int = Field(default=0, ge=0)
    cancelled_interactions: int = Field(default=0, ge=0)
    timed_out_interactions: int = Field(default=0, ge=0)
    task_success_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    intent_distribution: dict[str, int] = Field(default_factory=dict)
    fallback_distribution: dict[str, int] = Field(default_factory=dict)
    resolution_method_distribution: dict[str, int] = Field(default_factory=dict)
    grounding_status_distribution: dict[str, int] = Field(default_factory=dict)
    error_code_distribution: dict[str, int] = Field(default_factory=dict)
