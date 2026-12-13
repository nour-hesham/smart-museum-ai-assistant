"""Intent-aware query preview orchestration for Mission 3.7.2."""

from __future__ import annotations

import re

from config import settings
from core.errors import FeatureNotReadyError
from schemas.query import (
    EntityResolutionRequest,
    EntityResolutionResponse,
    IntentResult,
    QueryPreviewRequest,
    QueryPreviewResponse,
    TranscriptReliability,
)
from services import (
    entity_resolver,
    intent_detector,
    intent_fallback,
    transcript_reliability,
)


_ACTION_LANGUAGE_RE = re.compile(
    r"\b(?:tell|give|provide|show|explain|describe|what|who|when|why|how|"
    r"where|take|guide|direct|navigate|open|view|display|find|locate|need|want)\b"
)


def _intent_schema(score: intent_detector.ScoredIntent) -> IntentResult:
    return IntentResult(
        name=score.name,
        confidence=score.confidence,
        method=score.method,
        matched_signals=list(score.signals),
    )


def _reliability_schema(
    assessment: transcript_reliability.TranscriptAssessment,
) -> TranscriptReliability:
    return TranscriptReliability(
        level=assessment.level,
        score=assessment.score,
        reason=assessment.reason,
        retry_recommended=assessment.retry_recommended,
    )


def _resolve_for_scope(
    request: QueryPreviewRequest,
    scope: str,
) -> EntityResolutionResponse:
    return entity_resolver.resolve_entity(
        EntityResolutionRequest(
            transcript=request.transcript,
            scope=scope,
            current_node_key=request.current_node_key,
            current_item_id=request.current_item_id,
        )
    )


def _is_bare_entity_request(
    detection: intent_detector.IntentDetection,
    entity_result: EntityResolutionResponse,
) -> bool:
    if entity_result.entity is None:
        return False
    return not bool(_ACTION_LANGUAGE_RE.search(detection.normalized_query))


def _try_intent_fallback(
    *,
    request: QueryPreviewRequest,
    detection: intent_detector.IntentDetection,
    entity_result: EntityResolutionResponse,
    assessment: transcript_reliability.TranscriptAssessment,
) -> intent_detector.IntentDetection:
    if not detection.needs_clarification:
        return detection
    if detection.clarification_reason in {"multiple_intents", "no_intent_evidence"}:
        # A bare entity genuinely needs the visitor to choose info vs directions;
        # a transcript with no museum evidence should be repeated, not guessed.
        if _is_bare_entity_request(detection, entity_result) or assessment.level != "usable":
            return detection
    if assessment.level != "usable":
        return detection

    decision = intent_fallback.classify_ambiguous_intent(request.transcript)
    if (
        decision is None
        or decision.intent == "unclear"
        or decision.confidence < settings.INTENT_LLM_MIN_CONFIDENCE
    ):
        return detection

    return intent_detector.override_detection(
        detection,
        intent=decision.intent,
        confidence=decision.confidence,
        signal="structured_groq_fallback",
        method="groq_fallback",
    )


def _transcript_retry_response(
    *,
    detection: intent_detector.IntentDetection,
    assessment: transcript_reliability.TranscriptAssessment,
) -> QueryPreviewResponse:
    return QueryPreviewResponse(
        status="clarification",
        intent=_intent_schema(detection.intent),
        intent_candidates=[],
        entity=None,
        entity_candidates=[],
        needs_clarification=True,
        clarification_type="transcript",
        clarification_message=assessment.message,
        transcript_reliability=_reliability_schema(assessment),
        normalized_query=detection.normalized_query,
    )


def preview_query(request: QueryPreviewRequest) -> QueryPreviewResponse:
    """Detect intent, gate unreliable transcripts, and resolve one entity.

    The preview endpoint performs no answer generation and no path retrieval.
    It preserves every known decision: entity ambiguity never erases a known
    intent, and transcript corruption never produces unrelated candidate lists.
    """

    if settings.QUERY_PIPELINE_MODE != "live":
        raise FeatureNotReadyError(
            code="query_pipeline_disabled",
            message=(
                "The query-preview engine is installed but disabled. Set "
                "QUERY_PIPELINE_MODE=live in backend/.env and restart the backend."
            ),
            target_mission="3.4",
            details={"current_mode": settings.QUERY_PIPELINE_MODE},
        )

    detection = intent_detector.classify_intent(request.transcript)

    # Explicit map-only requests need no database or entity resolution.
    if detection.intent.name == "map" and not detection.needs_clarification:
        assessment = transcript_reliability.TranscriptAssessment(
            level="usable",
            score=0.96,
            reason="explicit_map_request",
            message=None,
            retry_recommended=False,
        )
        return QueryPreviewResponse(
            status="resolved",
            intent=_intent_schema(detection.intent),
            intent_candidates=[
                _intent_schema(candidate)
                for candidate in detection.alternatives
                if candidate.raw_score > 0
            ][:2],
            entity=None,
            entity_candidates=[],
            needs_clarification=False,
            clarification_type=None,
            clarification_message=None,
            transcript_reliability=_reliability_schema(assessment),
            normalized_query=detection.normalized_query,
        )

    # Resolve broadly once for reliability evidence and intent clarification.
    any_entity = _resolve_for_scope(request, "any")
    preliminary_assessment = transcript_reliability.assess_query_transcript(
        transcript=request.transcript,
        detection=detection,
        entity_result=any_entity,
    )

    detection = _try_intent_fallback(
        request=request,
        detection=detection,
        entity_result=any_entity,
        assessment=preliminary_assessment,
    )

    # Re-evaluate when the fallback changed the action decision.
    assessment = transcript_reliability.assess_query_transcript(
        transcript=request.transcript,
        detection=detection,
        entity_result=any_entity,
    )

    if settings.TRANSCRIPT_RELIABILITY_ENABLED and assessment.level in {
        "uncertain",
        "unusable",
    }:
        # Relevant candidates are allowed to reach focused entity clarification;
        # no-candidate speech should be repeated instead of weakly guessed.
        if not any_entity.candidates and any_entity.entity is None:
            return _transcript_retry_response(
                detection=detection,
                assessment=assessment,
            )

    primary_intent = _intent_schema(detection.intent)
    alternatives = [
        _intent_schema(candidate)
        for candidate in detection.alternatives
        if candidate.raw_score > 0
    ][:2]

    if detection.needs_clarification:
        return QueryPreviewResponse(
            status="clarification",
            intent=primary_intent,
            intent_candidates=alternatives,
            entity=any_entity.entity,
            entity_candidates=any_entity.candidates,
            needs_clarification=True,
            clarification_type="intent",
            clarification_message=detection.clarification_message,
            transcript_reliability=_reliability_schema(assessment),
            normalized_query=detection.normalized_query,
        )

    if detection.intent.name == "map":
        return QueryPreviewResponse(
            status="resolved",
            intent=primary_intent,
            intent_candidates=alternatives,
            entity=None,
            entity_candidates=[],
            needs_clarification=False,
            clarification_type=None,
            clarification_message=None,
            transcript_reliability=_reliability_schema(assessment),
            normalized_query=detection.normalized_query,
        )

    scope = "information" if detection.intent.name == "information" else "directions"
    entity_result = _resolve_for_scope(request, scope)
    scoped_assessment = transcript_reliability.assess_query_transcript(
        transcript=request.transcript,
        detection=detection,
        entity_result=entity_result,
    )

    if (
        settings.TRANSCRIPT_RELIABILITY_ENABLED
        and scoped_assessment.level in {"uncertain", "unusable"}
        and entity_result.entity is None
        and not entity_result.candidates
    ):
        return _transcript_retry_response(
            detection=detection,
            assessment=scoped_assessment,
        )

    if entity_result.needs_clarification:
        return QueryPreviewResponse(
            status="clarification",
            intent=primary_intent,
            intent_candidates=alternatives,
            entity=None,
            entity_candidates=entity_result.candidates,
            needs_clarification=True,
            clarification_type="entity",
            clarification_message=entity_result.clarification_message,
            transcript_reliability=_reliability_schema(scoped_assessment),
            normalized_query=detection.normalized_query,
        )

    return QueryPreviewResponse(
        status="resolved",
        intent=primary_intent,
        intent_candidates=alternatives,
        entity=entity_result.entity,
        entity_candidates=[],
        needs_clarification=False,
        clarification_type=None,
        clarification_message=None,
        transcript_reliability=_reliability_schema(scoped_assessment),
        normalized_query=detection.normalized_query,
    )
