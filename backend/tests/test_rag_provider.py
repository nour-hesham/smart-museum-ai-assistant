from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from config import settings
from core.errors import ApplicationServiceError
from services.rag_provider import GroqChatRAGProvider


class FakeCompletions:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        value = self.responses.pop(0)
        if isinstance(value, Exception):
            raise value
        return value


class FakeChat:
    def __init__(self, completions):
        self.completions = completions


class FakeClient:
    def __init__(self, completions):
        self.chat = FakeChat(completions)


def completion(payload, *, model="llama-3.3-70b-versatile", response_id="chat_test", finish_reason="stop"):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=json.dumps(payload) if not isinstance(payload, str) else payload),
                finish_reason=finish_reason,
            )
        ],
        model=model,
        id=response_id,
    )


def provider_with(*responses):
    provider = GroqChatRAGProvider.__new__(GroqChatRAGProvider)
    provider._client = FakeClient(FakeCompletions(responses))
    return provider


def supported_payload():
    return {
        "supported": True,
        "answer": "The document supports this answer.",
        "evidence_excerpts": ["Exact evidence from the document."],
    }


def test_provider_uses_groq_json_object_mode_and_configured_temperature(monkeypatch):
    monkeypatch.setattr(settings, "RAG_MODEL", "llama-3.3-70b-versatile")
    monkeypatch.setattr(settings, "RAG_FORMAT_RETRIES", 1)
    monkeypatch.setattr(settings, "RAG_TEMPERATURE", 0.2)
    provider = provider_with(completion(supported_payload(), response_id="chat_test"))

    result = provider.generate(
        item_name="Test Item",
        document="Exact evidence from the document.",
        question="Tell me about it.",
        question_mode="overview",
    )

    call = provider._client.chat.completions.calls[0]
    assert result.supported is True
    assert result.response_id == "chat_test"
    assert call["model"] == "llama-3.3-70b-versatile"
    assert call["response_format"] == {"type": "json_object"}
    assert call["max_completion_tokens"] == settings.RAG_MAX_OUTPUT_TOKENS
    assert call["temperature"] == 0.2
    assert "QUESTION MODE: overview" in call["messages"][1]["content"]
    assert "Exact evidence from the document." in call["messages"][1]["content"]
    assert all("tool" not in key for key in call)


def test_provider_includes_grounding_retry_guidance():
    provider = provider_with(completion(supported_payload()))
    provider.generate(
        item_name="Test",
        document="Exact evidence from the document.",
        question="Tell me more.",
        question_mode="overview",
        retry_instruction="Copy exact evidence from the document.",
    )

    messages = provider._client.chat.completions.calls[0]["messages"]
    assert "RETRY GUIDANCE FROM THE GROUNDING VALIDATOR" in messages[-1]["content"]
    assert "Copy exact evidence" in messages[-1]["content"]


def test_provider_retries_once_after_invalid_json(monkeypatch):
    monkeypatch.setattr(settings, "RAG_FORMAT_RETRIES", 1)
    provider = provider_with(
        completion("not-json"),
        completion(
            {
                "supported": False,
                "answer": "I don't have that detail available for this item.",
                "evidence_excerpts": [],
            }
        ),
    )

    result = provider.generate(item_name="Test", document="Doc", question="Question")

    assert result.supported is False
    assert len(provider._client.chat.completions.calls) == 2
    second_messages = provider._client.chat.completions.calls[1]["messages"]
    assert "failed JSON/schema validation" in second_messages[-1]["content"]


def test_provider_rejects_invalid_output_after_retry(monkeypatch):
    monkeypatch.setattr(settings, "RAG_FORMAT_RETRIES", 1)
    provider = provider_with(completion("not-json"), completion("still-not-json"))

    with pytest.raises(ApplicationServiceError) as exc_info:
        provider.generate(item_name="Test", document="Doc", question="Question")
    assert exc_info.value.code == "rag_invalid_provider_output"
    assert exc_info.value.status_code == 502


def test_provider_rejects_truncated_output(monkeypatch):
    monkeypatch.setattr(settings, "RAG_FORMAT_RETRIES", 0)
    provider = provider_with(completion("{}", finish_reason="length"))

    with pytest.raises(ApplicationServiceError) as exc_info:
        provider.generate(item_name="Test", document="Doc", question="Question")
    assert exc_info.value.code == "rag_invalid_provider_output"


def test_provider_requires_groq_api_key(monkeypatch):
    monkeypatch.setattr(settings, "RAG_PROVIDER", "groq")
    monkeypatch.setattr(settings, "GROQ_API_KEY", "")
    with pytest.raises(ApplicationServiceError) as exc_info:
        GroqChatRAGProvider()
    assert exc_info.value.code == "rag_api_key_missing"
    assert exc_info.value.details["configuration"] == "GROQ_API_KEY"
