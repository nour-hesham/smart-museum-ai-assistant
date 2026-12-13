"""Controlled document-grounded museum information service."""

from __future__ import annotations

import re
import time
import unicodedata
from functools import lru_cache
from typing import Literal

from fastapi import HTTPException

from config import settings
from core.errors import ApplicationServiceError, FeatureNotReadyError
from repositories import items_repository
from schemas.query import InformationRequest, InformationResponse
from services.rag_provider import GroqChatRAGProvider, RAGGeneration, RAGProvider


GROUNDING_LIMIT_MESSAGE = "I don't have that detail available for this item."
GROUNDED_SOURCE_LABEL = "Grounded in the museum item document"
NOT_AVAILABLE_SOURCE_LABEL = "Requested detail not found in the museum item document"
QuestionMode = Literal["overview", "specific"]

_CONTENT_REFERENCE_RE = re.compile(r":contentReference\[[^\]]+\]\{[^}]+\}")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
_EVIDENCE_TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z0-9]+)?")
_SPECIFIC_DETAIL_RE = re.compile(
    r"\b(?:exact|made|material|when|date|year|where|discover(?:ed|y)?|found|"
    r"height|weight|length|size|dimension|meaning|symbol|purpose|used?|why|how|"
    r"cost|price|dynasty|period|reign|origin|provenance)\b"
)
_OVERVIEW_PATTERNS = (
    re.compile(r"\btell\s+(?:me|us)\s+(?:(?:some|more|additional)\s+)?(?:information\s+)?about\b"),
    re.compile(r"\bwhat can you tell (?:me|us) about\b"),
    re.compile(r"\b(?:what|who)\s+(?:is|was)\s+.+"),
    re.compile(r"\b(?:give|provide|show)\s+(?:me|us)\s+(?:(?:some|more|additional)\s+)?(?:information|details|background)\s+about\b"),
    re.compile(r"\b(?:give|provide)\s+(?:me|us)\s+(?:an?\s+)?(?:overview|introduction|summary)\b"),
    re.compile(r"\b(?:describe|introduce|explain)\s+(?:this|it|that|the item|the artifact|the exhibit|the hall)\b"),
    re.compile(r"\b(?:some|more|additional)\s+(?:information|details|background)(?:\s+about)?\b"),
    re.compile(r"\b(?:information|details|background|overview|summary)\s+about\b"),
)
_TRANSLATION_TABLE = str.maketrans(
    {
        "’": "'",
        "‘": "'",
        "`": "'",
        "“": '"',
        "”": '"',
        "–": "-",
        "—": "-",
        "−": "-",
        "\u00a0": " ",
    }
)


@lru_cache(maxsize=1)
def _get_live_provider() -> GroqChatRAGProvider:
    """Create one reusable provider client after configuration is validated."""

    return GroqChatRAGProvider()


def _normalize_unicode(value: str) -> str:
    return unicodedata.normalize("NFKC", value).translate(_TRANSLATION_TABLE)


def _normalize_for_matching(value: str) -> str:
    """Normalize harmless formatting differences while preserving word order."""

    normalized = _normalize_unicode(value).casefold()
    return " ".join(_EVIDENCE_TOKEN_RE.findall(normalized))


def _classify_question_mode(question: str) -> QuestionMode:
    """Identify broad overview requests without bypassing the LLM."""

    normalized = _normalize_for_matching(question)
    if _SPECIFIC_DETAIL_RE.search(normalized):
        return "specific"
    if any(pattern.search(normalized) for pattern in _OVERVIEW_PATTERNS):
        return "overview"
    if re.search(r"\b(?:information|details|background|overview|summary|introduction)\b", normalized):
        return "overview"
    return "specific"


def _prepare_document(raw_document: str) -> str:
    """Remove non-factual helper markup without altering museum facts."""

    document = raw_document.replace("\x00", " ")
    document = _CONTENT_REFERENCE_RE.sub("", document)

    # The stored documents end with an instruction for the future RAG system.
    # That line is operational metadata, not exhibit evidence, so exclude it
    # from the factual context and enforce the fallback in application code.
    marker = "GROUNDING LIMITATION:"
    if marker in document:
        document = document.split(marker, 1)[0]

    return "\n".join(line.rstrip() for line in document.splitlines()).strip()


def _evidence_is_supported(document: str, excerpts: tuple[str, ...]) -> bool:
    """Verify verbatim evidence while tolerating punctuation/Unicode formatting."""

    if not excerpts:
        return False

    normalized_document = _normalize_for_matching(document)
    for excerpt in excerpts:
        normalized_excerpt = _normalize_for_matching(excerpt)
        token_count = len(normalized_excerpt.split())
        if token_count < 3 or len(normalized_excerpt) < 12:
            return False
        if normalized_excerpt not in normalized_document:
            return False
    return True


def _limit_answer_words(answer: str) -> str:
    """Keep the visitor answer concise without adding or changing facts."""

    compact = " ".join(answer.split())
    words = compact.split()
    if len(words) <= settings.RAG_MAX_ANSWER_WORDS:
        return compact

    allowed = " ".join(words[: settings.RAG_MAX_ANSWER_WORDS])
    sentences = _SENTENCE_RE.split(allowed)
    if len(sentences) > 1:
        complete = " ".join(sentences[:-1]).strip()
        if complete:
            return complete
    return allowed.rstrip(" ,;:") + "."


def _safe_fallback_response(
    *,
    request: InformationRequest,
    item: dict,
    status: str,
    model_used: str,
    elapsed_ms: int,
) -> InformationResponse:
    return InformationResponse(
        question=request.transcript,
        answer=GROUNDING_LIMIT_MESSAGE,
        grounded=False,
        source_label=NOT_AVAILABLE_SOURCE_LABEL,
        is_mock=False,
        item_id=item["item_id"],
        item_name=item["name"],
        grounding_status=status,
        model_used=model_used,
        response_latency_ms=elapsed_ms,
    )


def _retry_instruction(reason: str, question_mode: QuestionMode) -> str:
    if reason == "false_overview_unsupported":
        return (
            "The visitor asked for a broad overview. The supplied museum document is "
            "non-empty and contains museum facts. Do not reject the request merely "
            "because it is broad. The answer must summarize useful facts from the "
            "document. Produce a concise overview and copy one to three short evidence "
            "excerpts verbatim from the document."
        )
    if reason == "invalid_evidence":
        return (
            "The previous evidence excerpts could not be verified against the museum "
            "document. Generate the answer again and copy each evidence excerpt "
            "verbatim from the document without paraphrasing, changing punctuation, "
            "or combining distant passages."
        )
    if reason == "invalid_answer":
        return (
            "The previous structured result did not contain a usable supported answer. "
            "Generate a concise answer from the document and include verifiable "
            "verbatim evidence excerpts."
        )
    return (
        f"Regenerate the {question_mode} answer using only the supplied museum document "
        "and include short verbatim evidence excerpts."
    )


def generate_information_answer(
    request: InformationRequest,
    *,
    provider: RAGProvider | None = None,
) -> InformationResponse:
    """Retrieve one known document and generate a validated grounded LLM answer."""

    if settings.RAG_PIPELINE_MODE != "live":
        raise FeatureNotReadyError(
            code="rag_pipeline_disabled",
            message=(
                "The controlled RAG engine is installed but disabled. Set "
                "RAG_PIPELINE_MODE=live in backend/.env and restart the backend."
            ),
            target_mission="3.5 configuration",
            details={"current_mode": settings.RAG_PIPELINE_MODE},
        )

    item = items_repository.get_item(request.item_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"Item not found: {request.item_id}")

    if item.get("item_type") not in {"artifact", "hall"}:
        raise HTTPException(
            status_code=422,
            detail="Information answers are available only for museum artifacts and halls.",
        )

    raw_document = item.get("full_document") or ""
    if not raw_document.strip():
        raise HTTPException(
            status_code=409,
            detail=f"Museum document is missing for item: {request.item_id}",
        )

    document = _prepare_document(raw_document)
    if not document:
        raise HTTPException(
            status_code=409,
            detail=f"Museum document is empty after validation: {request.item_id}",
        )
    if len(document) > settings.RAG_MAX_DOCUMENT_CHARS:
        raise ApplicationServiceError(
            status_code=409,
            code="rag_document_too_large",
            message=(
                "The museum document exceeds the configured controlled-RAG limit "
                "and must be reviewed before generation."
            ),
            retryable=False,
            details={
                "item_id": request.item_id,
                "document_characters": len(document),
                "maximum_characters": settings.RAG_MAX_DOCUMENT_CHARS,
            },
        )

    active_provider = provider or _get_live_provider()
    question_mode = _classify_question_mode(request.transcript)
    started = time.perf_counter()
    retry_instruction: str | None = None
    last_generation: RAGGeneration | None = None
    final_status = "not_in_document"

    for attempt in range(settings.RAG_GROUNDING_RETRIES + 1):
        generation = active_provider.generate(
            item_name=item["name"],
            document=document,
            question=request.transcript,
            question_mode=question_mode,
            retry_instruction=retry_instruction,
        )
        last_generation = generation

        if not generation.supported:
            final_status = "not_in_document"
            if question_mode == "overview" and attempt < settings.RAG_GROUNDING_RETRIES:
                retry_instruction = _retry_instruction(
                    "false_overview_unsupported", question_mode
                )
                continue
            break

        if not _evidence_is_supported(document, generation.evidence_excerpts):
            final_status = "grounding_validation_failed"
            if attempt < settings.RAG_GROUNDING_RETRIES:
                retry_instruction = _retry_instruction("invalid_evidence", question_mode)
                continue
            break

        answer = _limit_answer_words(generation.answer)
        if not answer or answer == GROUNDING_LIMIT_MESSAGE:
            final_status = "not_in_document"
            if attempt < settings.RAG_GROUNDING_RETRIES:
                retry_instruction = _retry_instruction("invalid_answer", question_mode)
                continue
            break

        elapsed_ms = max(1, round((time.perf_counter() - started) * 1000))
        return InformationResponse(
            question=request.transcript,
            answer=answer,
            grounded=True,
            source_label=GROUNDED_SOURCE_LABEL,
            is_mock=False,
            item_id=item["item_id"],
            item_name=item["name"],
            grounding_status="grounded",
            model_used=generation.model_used,
            response_latency_ms=elapsed_ms,
        )

    elapsed_ms = max(1, round((time.perf_counter() - started) * 1000))
    model_used = (
        last_generation.model_used if last_generation is not None else settings.RAG_MODEL
    )
    if question_mode == "overview":
        raise ApplicationServiceError(
            status_code=502,
            code="rag_overview_generation_failed",
            message=(
                "The museum guide could not prepare a verified overview from the item "
                "document. Please try the request again."
            ),
            retryable=True,
            details={
                "item_id": item["item_id"],
                "grounding_status": final_status,
                "attempts": settings.RAG_GROUNDING_RETRIES + 1,
            },
        )
    return _safe_fallback_response(
        request=request,
        item=item,
        status=final_status,
        model_used=model_used,
        elapsed_ms=elapsed_ms,
    )
