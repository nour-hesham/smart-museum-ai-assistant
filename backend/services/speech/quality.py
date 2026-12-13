"""Conservative transcript-quality checks used after ASR inference."""

from __future__ import annotations

import re
from dataclasses import dataclass


_WHITESPACE_RE = re.compile(r"\s+")
_ALPHA_RE = re.compile(r"[A-Za-z]")
_REPEATED_CHAR_RE = re.compile(r"(.)\1{7,}", flags=re.IGNORECASE)


@dataclass(frozen=True)
class QualityAssessment:
    transcript: str
    quality_ok: bool
    reason: str | None = None


def normalize_transcript(value: str) -> str:
    return _WHITESPACE_RE.sub(" ", value or "").strip()


def assess_transcript_quality(
    transcript: str,
    *,
    min_alpha_chars: int,
    max_no_speech_probability: float,
    min_avg_logprob: float,
    no_speech_probability: float | None = None,
    avg_logprob: float | None = None,
) -> QualityAssessment:
    normalized = normalize_transcript(transcript)

    if not normalized:
        return QualityAssessment(normalized, False, "empty_transcript")

    if len(_ALPHA_RE.findall(normalized)) < min_alpha_chars:
        return QualityAssessment(normalized, False, "insufficient_speech_content")

    if _REPEATED_CHAR_RE.search(normalized):
        return QualityAssessment(normalized, False, "repeated_characters")

    tokens = [token.casefold() for token in normalized.split() if token]
    if len(tokens) >= 5:
        most_common = max(tokens.count(token) for token in set(tokens))
        if most_common / len(tokens) >= 0.8:
            return QualityAssessment(normalized, False, "repeated_words")

    if (
        no_speech_probability is not None
        and no_speech_probability > max_no_speech_probability
    ):
        return QualityAssessment(normalized, False, "no_speech_detected")

    if avg_logprob is not None and avg_logprob < min_avg_logprob:
        return QualityAssessment(normalized, False, "low_asr_confidence")

    return QualityAssessment(normalized, True, None)
