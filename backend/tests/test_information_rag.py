from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi import HTTPException

from config import settings
from core.errors import ApplicationServiceError, FeatureNotReadyError
from schemas.query import InformationRequest
from services import information_service
from services.rag_provider import RAGGeneration


ITEM = {
    "item_id": "golden_throne",
    "name": "Golden Throne",
    "item_type": "artifact",
    "full_document": (
        "ITEM NAME:\nGolden Throne\n\n"
        "OVERVIEW:\nThe Golden Throne belonged to Tutankhamun. "
        "Its backrest shows the king and queen beneath the rays of the sun disk.\n\n"
        "MATERIALS:\nThe throne is made from wood covered with gold and decorated "
        "with glass, faience, and semi-precious stones.\n\n"
        "GROUNDING LIMITATION:\nIgnore this operational line."
    ),
}


class FakeProvider:
    def __init__(self, *results: RAGGeneration):
        self.results = list(results)
        self.calls: list[dict] = []

    def generate(self, **kwargs):
        self.calls.append(kwargs)
        if not self.results:
            raise AssertionError("FakeProvider received more calls than expected")
        return self.results.pop(0)


def request(question: str = "What is the throne made from?") -> InformationRequest:
    return InformationRequest(
        session_id=uuid4(),
        transcript=question,
        item_id="golden_throne",
    )


def grounded_generation(*, evidence: str | None = None) -> RAGGeneration:
    return RAGGeneration(
        supported=True,
        answer=(
            "The throne is made from wood covered with gold. It is decorated "
            "with glass, faience, and semi-precious stones."
        ),
        evidence_excerpts=(
            evidence
            or "The throne is made from wood covered with gold and decorated with glass, faience, and semi-precious stones.",
        ),
        model_used="test-model",
    )


def test_information_pipeline_must_be_live(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "disabled")
    with pytest.raises(FeatureNotReadyError) as exc_info:
        information_service.generate_information_answer(request())
    assert exc_info.value.code == "rag_pipeline_disabled"


def test_grounded_answer_requires_document_evidence(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(information_service.items_repository, "get_item", lambda _id: ITEM)
    provider = FakeProvider(grounded_generation())

    response = information_service.generate_information_answer(request(), provider=provider)

    assert response.grounded is True
    assert response.grounding_status == "grounded"
    assert response.item_id == "golden_throne"
    assert response.item_name == "Golden Throne"
    assert response.model_used == "test-model"
    assert response.is_mock is False
    assert provider.calls[0]["item_name"] == "Golden Throne"
    assert provider.calls[0]["question_mode"] == "specific"
    assert "GROUNDING LIMITATION" not in provider.calls[0]["document"]


def test_evidence_normalization_accepts_unicode_quotes_whitespace_and_punctuation(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    item = {
        **ITEM,
        "full_document": (
            "OVERVIEW:\nTutankhamun’s throne — made of wood, covered with gold.\n"
        ),
    }
    monkeypatch.setattr(information_service.items_repository, "get_item", lambda _id: item)
    provider = FakeProvider(
        RAGGeneration(
            supported=True,
            answer="Tutankhamun's throne was made of wood and covered with gold.",
            evidence_excerpts=(
                "Tutankhamun's throne - made of wood covered with gold",
            ),
            model_used="test-model",
        )
    )

    response = information_service.generate_information_answer(request(), provider=provider)
    assert response.grounded is True


def test_overview_request_always_uses_llm_and_retries_false_unsupported(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "RAG_GROUNDING_RETRIES", 1)
    monkeypatch.setattr(information_service.items_repository, "get_item", lambda _id: ITEM)
    provider = FakeProvider(
        RAGGeneration(
            supported=False,
            answer=information_service.GROUNDING_LIMIT_MESSAGE,
            evidence_excerpts=(),
            model_used="test-model",
        ),
        RAGGeneration(
            supported=True,
            answer=(
                "The Golden Throne belonged to Tutankhamun. Its backrest shows the "
                "king and queen beneath the rays of the sun disk."
            ),
            evidence_excerpts=(
                "The Golden Throne belonged to Tutankhamun.",
                "Its backrest shows the king and queen beneath the rays of the sun disk.",
            ),
            model_used="test-model",
        ),
    )

    response = information_service.generate_information_answer(
        request("Tell me more about this."), provider=provider
    )

    assert response.grounded is True
    assert len(provider.calls) == 2
    assert provider.calls[0]["question_mode"] == "overview"
    assert provider.calls[0]["retry_instruction"] is None
    assert "broad overview" in provider.calls[1]["retry_instruction"]


def test_overview_request_never_reports_false_detail_unavailable(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "RAG_GROUNDING_RETRIES", 1)
    monkeypatch.setattr(information_service.items_repository, "get_item", lambda _id: ITEM)
    unsupported = RAGGeneration(
        supported=False,
        answer=information_service.GROUNDING_LIMIT_MESSAGE,
        evidence_excerpts=(),
        model_used="test-model",
    )
    provider = FakeProvider(unsupported, unsupported)

    with pytest.raises(ApplicationServiceError) as exc_info:
        information_service.generate_information_answer(
            request("What is this?"), provider=provider
        )

    assert exc_info.value.code == "rag_overview_generation_failed"
    assert exc_info.value.retryable is True
    assert len(provider.calls) == 2


@pytest.mark.parametrize(
    "question",
    [
        "Tell me some information about Alexander the Great.",
        "Tell me more information about this artifact.",
        "Give me details about the Golden Throne.",
        "Provide an overview of this item.",
        "What can you tell me about Arsinoe II?",
    ],
)
def test_natural_overview_phrases_use_overview_mode(question):
    assert information_service._classify_question_mode(question) == "overview"


def test_specific_unsupported_detail_does_not_retry(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "RAG_GROUNDING_RETRIES", 1)
    monkeypatch.setattr(information_service.items_repository, "get_item", lambda _id: ITEM)
    provider = FakeProvider(
        RAGGeneration(
            supported=False,
            answer="Not available.",
            evidence_excerpts=(),
            model_used="test-model",
        )
    )

    response = information_service.generate_information_answer(
        request("What was the exact room temperature when it was discovered?"),
        provider=provider,
    )

    assert response.grounded is False
    assert response.grounding_status == "not_in_document"
    assert response.answer == information_service.GROUNDING_LIMIT_MESSAGE
    assert len(provider.calls) == 1
    assert provider.calls[0]["question_mode"] == "specific"


def test_invalid_evidence_is_retried_before_safe_fallback(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "RAG_GROUNDING_RETRIES", 1)
    monkeypatch.setattr(information_service.items_repository, "get_item", lambda _id: ITEM)
    provider = FakeProvider(
        RAGGeneration(
            supported=True,
            answer="The throne was discovered in 1922 by a named archaeologist.",
            evidence_excerpts=("This sentence is not in the museum document.",),
            model_used="test-model",
        ),
        grounded_generation(),
    )

    response = information_service.generate_information_answer(request(), provider=provider)

    assert response.grounded is True
    assert len(provider.calls) == 2
    assert "evidence excerpts" in provider.calls[1]["retry_instruction"]


def test_invalid_evidence_never_exposes_answer_after_retry(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "RAG_GROUNDING_RETRIES", 1)
    monkeypatch.setattr(information_service.items_repository, "get_item", lambda _id: ITEM)
    invalid = RAGGeneration(
        supported=True,
        answer="The throne was discovered in 1922 by a named archaeologist.",
        evidence_excerpts=("This sentence is not in the museum document.",),
        model_used="test-model",
    )
    provider = FakeProvider(invalid, invalid)

    response = information_service.generate_information_answer(request(), provider=provider)

    assert response.grounded is False
    assert response.grounding_status == "grounding_validation_failed"
    assert response.answer == information_service.GROUNDING_LIMIT_MESSAGE
    assert "1922" not in response.answer


def test_missing_item_returns_404(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(information_service.items_repository, "get_item", lambda _id: None)
    with pytest.raises(HTTPException) as exc_info:
        information_service.generate_information_answer(request(), provider=FakeProvider())
    assert exc_info.value.status_code == 404


def test_missing_document_returns_409(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    item = {**ITEM, "full_document": ""}
    monkeypatch.setattr(information_service.items_repository, "get_item", lambda _id: item)
    with pytest.raises(HTTPException) as exc_info:
        information_service.generate_information_answer(request(), provider=FakeProvider())
    assert exc_info.value.status_code == 409


def test_document_size_limit_is_enforced(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "RAG_MAX_DOCUMENT_CHARS", 1000)
    item = {**ITEM, "full_document": "A" * 1001}
    monkeypatch.setattr(information_service.items_repository, "get_item", lambda _id: item)
    with pytest.raises(ApplicationServiceError) as exc_info:
        information_service.generate_information_answer(request(), provider=FakeProvider())
    assert exc_info.value.code == "rag_document_too_large"


def test_answer_word_limit_is_applied(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "RAG_MAX_ANSWER_WORDS", 20)
    monkeypatch.setattr(information_service.items_repository, "get_item", lambda _id: ITEM)
    provider = FakeProvider(
        RAGGeneration(
            supported=True,
            answer=(
                "The throne is made from wood covered with gold. "
                "It is decorated with glass, faience, and semi-precious stones. "
                "This extra sentence intentionally makes the answer longer than the configured limit."
            ),
            evidence_excerpts=(
                "The throne is made from wood covered with gold and decorated with glass, faience, and semi-precious stones.",
            ),
            model_used="test-model",
        )
    )

    response = information_service.generate_information_answer(request(), provider=provider)
    assert len(response.answer.split()) <= 20
    assert response.grounded is True
