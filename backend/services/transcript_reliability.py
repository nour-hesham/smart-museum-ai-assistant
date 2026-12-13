"""Query-level transcript reliability gate.

Acoustic quality checks run inside the speech pipeline.  This module performs a
second, domain-aware check after intent and entity analysis so corrupted ASR is
not converted into unrelated museum choices.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Literal

from schemas.query import EntityResolutionResponse
from services import entity_resolver, intent_detector


ReliabilityLevel = Literal["usable", "uncertain", "unusable"]
_ALPHA_RE = re.compile(r"[a-z]")


@dataclass(frozen=True)
class TranscriptAssessment:
    level: ReliabilityLevel
    score: float
    reason: str
    message: str | None = None
    retry_recommended: bool = False


def assess_query_transcript(
    *,
    transcript: str,
    detection: intent_detector.IntentDetection,
    entity_result: EntityResolutionResponse,
) -> TranscriptAssessment:
    query = detection.normalized_query
    alpha_count = len(_ALPHA_RE.findall(query))

    if not query or alpha_count < 3:
        return TranscriptAssessment(
            level="unusable",
            score=0.05,
            reason="insufficient_language_content",
            message="We could not understand a complete museum request. Please speak again.",
            retry_recommended=True,
        )

    # A recognized map request or museum entity is strong domain evidence.
    if detection.intent.name == "map" and not detection.needs_clarification:
        return TranscriptAssessment("usable", 0.96, "explicit_map_request")
    if entity_result.entity is not None:
        return TranscriptAssessment("usable", 0.94, "museum_entity_resolved")
    if entity_result.candidates:
        return TranscriptAssessment("usable", 0.78, "museum_candidates_found")

    # Multi-intent speech can be linguistically valid even though the visitor
    # must choose one action.
    if detection.clarification_reason == "multiple_intents":
        return TranscriptAssessment("usable", 0.82, "multiple_valid_actions")

    if entity_resolver.has_implicit_reference(query):
        return TranscriptAssessment(
            level="uncertain",
            score=0.58,
            reason="context_reference_without_context",
            message=(
                "The request refers to an item, but no previous museum item is available. "
                "Please say the artifact or hall name."
            ),
            retry_recommended=True,
        )

    entity_phrases = entity_resolver.extract_entity_phrases(query)

    # No intent and no museum evidence is usually damaged or unsupported ASR,
    # not an entity clarification that should show random candidates.
    if detection.clarification_reason == "no_intent_evidence":
        return TranscriptAssessment(
            level="unusable",
            score=0.20,
            reason="no_museum_request_evidence",
            message=(
                "The transcript did not contain a clear information, directions, or map "
                "request. Please speak again."
            ),
            retry_recommended=True,
        )

    # A valid action frame with an unknown or corrupted entity should preserve
    # the known intent but ask for the name again.  It should not suggest weak,
    # unrelated fuzzy matches.
    if detection.intent.name in {"information", "directions"}:
        heard = entity_phrases[0] if entity_phrases else None
        if heard:
            return TranscriptAssessment(
                level="uncertain",
                score=0.52,
                reason="unrecognized_museum_entity",
                message=(
                    f'We heard “{heard},” but could not identify a museum item or '
                    "destination. Please say the name again."
                ),
                retry_recommended=True,
            )
        return TranscriptAssessment(
            level="uncertain",
            score=0.48,
            reason="missing_museum_entity",
            message="Please say the museum item, hall, or destination name again.",
            retry_recommended=True,
        )

    return TranscriptAssessment(
        level="unusable",
        score=0.20,
        reason="unreliable_transcript",
        message="We may have misunderstood the recording. Please speak again.",
        retry_recommended=True,
    )
