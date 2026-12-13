from __future__ import annotations

import json
from pathlib import Path

from config import settings


BACKEND_DIR = Path(__file__).resolve().parents[1]


def test_all_31_project_documents_are_present_and_within_limit():
    items = json.loads(
        (BACKEND_DIR / "data" / "museum_items" / "items.json").read_text(
            encoding="utf-8"
        )
    )
    assert len(items) == 31

    documents_dir = BACKEND_DIR / "data" / "museum_items" / "full_documents"
    for item in items:
        document = documents_dir / f"{item['item_id']}.txt"
        assert document.exists(), item["item_id"]
        text = document.read_text(encoding="utf-8").strip()
        assert text
        assert len(text) <= settings.RAG_MAX_DOCUMENT_CHARS


def test_all_31_items_support_llm_overview_pipeline(monkeypatch):
    """Every item document can pass through the LLM-backed overview path."""

    from uuid import uuid4

    from schemas.query import InformationRequest
    from services import information_service
    from services.rag_provider import RAGGeneration

    items = json.loads(
        (BACKEND_DIR / "data" / "museum_items" / "items.json").read_text(
            encoding="utf-8"
        )
    )
    documents_dir = BACKEND_DIR / "data" / "museum_items" / "full_documents"

    monkeypatch.setattr(settings, "RAG_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "RAG_GROUNDING_RETRIES", 1)

    class OverviewProvider:
        def __init__(self, evidence: str):
            self.evidence = evidence
            self.calls = []

        def generate(self, **kwargs):
            self.calls.append(kwargs)
            return RAGGeneration(
                supported=True,
                answer=self.evidence,
                evidence_excerpts=(self.evidence,),
                model_used="test-overview-model",
            )

    for source_item in items:
        document = (documents_dir / f"{source_item['item_id']}.txt").read_text(
            encoding="utf-8"
        )
        prepared = information_service._prepare_document(document)
        evidence = next(
            line.strip()
            for line in prepared.splitlines()
            if len(line.strip().split()) >= 6 and not line.strip().endswith(":")
        )
        item = {
            "item_id": source_item["item_id"],
            "name": source_item["name"],
            "item_type": source_item["item_type"],
            "full_document": document,
        }
        monkeypatch.setattr(
            information_service.items_repository,
            "get_item",
            lambda _item_id, current=item: current,
        )
        provider = OverviewProvider(evidence)
        response = information_service.generate_information_answer(
            InformationRequest(
                session_id=uuid4(),
                transcript="Tell me more about this.",
                item_id=source_item["item_id"],
            ),
            provider=provider,
        )
        assert response.grounded is True, source_item["item_id"]
        assert provider.calls[0]["question_mode"] == "overview"
