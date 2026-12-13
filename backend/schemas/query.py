"""Intent, entity-resolution, and controlled-information contracts."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from schemas.common import StrictModel


IntentName = Literal["information", "directions", "map", "map_only"]
IntentMethod = Literal["deterministic_rules", "groq_fallback"]
EntityType = Literal["artifact", "hall", "facility", "museum_item"]
ResolutionScope = Literal["information", "directions", "any"]
ResolutionStatus = Literal["resolved", "clarification"]
PreviewStatus = Literal["resolved", "clarification"]
GroundingStatus = Literal["grounded", "not_in_document", "grounding_validation_failed"]
ClarificationType = Literal["intent", "entity", "transcript"]


class IntentResult(StrictModel):
    name: IntentName
    confidence: float = Field(ge=0.0, le=1.0)
    method: IntentMethod = "deterministic_rules"
    matched_signals: list[str] = Field(default_factory=list, max_length=12)


class ResolvedEntity(StrictModel):
    entity_type: EntityType
    item_id: str | None = Field(default=None, pattern=r"^[a-z0-9_]+$")
    node_key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_]+$")
    label: str = Field(min_length=1, max_length=200)
    resolution_method: str = Field(min_length=1, max_length=100)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    matched_text: str | None = Field(default=None, max_length=240)
    matched_source: str | None = Field(default=None, max_length=80)


class EntityCandidate(StrictModel):
    entity_type: EntityType
    item_id: str | None = Field(default=None, pattern=r"^[a-z0-9_]+$")
    node_key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_]+$")
    label: str = Field(min_length=1, max_length=200)
    confidence: float = Field(ge=0.0, le=1.0)
    matched_text: str | None = Field(default=None, max_length=240)
    matched_source: str | None = Field(default=None, max_length=80)


class EntityResolutionRequest(StrictModel):
    session_id: UUID | None = None
    request_id: UUID | None = None
    transcript: str = Field(min_length=1, max_length=1000)
    scope: ResolutionScope = "any"
    current_node_key: str | None = Field(
        default=None,
        pattern=r"^[A-Za-z0-9_]+$",
    )
    current_item_id: str | None = Field(
        default=None,
        pattern=r"^[a-z0-9_]+$",
    )

    @field_validator("transcript")
    @classmethod
    def normalize_transcript(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("Transcript must contain spoken text.")
        return normalized


class EntityResolutionResponse(StrictModel):
    request_id: UUID | None = None
    interaction_id: int | None = Field(default=None, ge=1)
    status: ResolutionStatus
    entity: ResolvedEntity | None = None
    candidates: list[EntityCandidate] = Field(default_factory=list, max_length=5)
    needs_clarification: bool
    clarification_message: str | None = None
    normalized_query: str = Field(min_length=1, max_length=1000)


class QueryPreviewRequest(StrictModel):
    session_id: UUID
    request_id: UUID | None = None
    transcript: str = Field(min_length=1, max_length=1000)
    current_node_key: str | None = Field(
        default=None,
        pattern=r"^[A-Za-z0-9_]+$",
    )
    current_item_id: str | None = Field(
        default=None,
        pattern=r"^[a-z0-9_]+$",
    )

    @field_validator("transcript")
    @classmethod
    def normalize_transcript(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("Transcript must contain spoken text.")
        return normalized


class TranscriptReliability(StrictModel):
    level: Literal["usable", "uncertain", "unusable"]
    score: float = Field(ge=0.0, le=1.0)
    reason: str = Field(min_length=1, max_length=120)
    retry_recommended: bool = False


class QueryPreviewResponse(StrictModel):
    request_id: UUID | None = None
    interaction_id: int | None = Field(default=None, ge=1)
    status: PreviewStatus
    intent: IntentResult
    intent_candidates: list[IntentResult] = Field(default_factory=list, max_length=2)
    entity: ResolvedEntity | None = None
    entity_candidates: list[EntityCandidate] = Field(default_factory=list, max_length=5)
    needs_clarification: bool = False
    clarification_type: ClarificationType | None = None
    clarification_message: str | None = None
    transcript_reliability: TranscriptReliability | None = None
    normalized_query: str = Field(min_length=1, max_length=1000)


class InformationRequest(StrictModel):
    session_id: UUID
    request_id: UUID | None = None
    transcript: str = Field(min_length=1, max_length=1000)
    item_id: str = Field(pattern=r"^[a-z0-9_]+$")
    resolution_method: str | None = Field(default=None, max_length=120)

    @field_validator("transcript")
    @classmethod
    def normalize_question(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("Question must contain spoken text.")
        return normalized


class InformationResponse(StrictModel):
    request_id: UUID | None = None
    interaction_id: int | None = Field(default=None, ge=1)
    question: str = Field(min_length=1, max_length=1000)
    answer: str = Field(min_length=1, max_length=4000)
    grounded: bool
    source_label: str = Field(min_length=1, max_length=200)
    is_mock: bool = False
    item_id: str = Field(pattern=r"^[a-z0-9_]+$")
    item_name: str = Field(min_length=1, max_length=200)
    grounding_status: GroundingStatus
    model_used: str = Field(min_length=1, max_length=200)
    response_latency_ms: int = Field(ge=0)
