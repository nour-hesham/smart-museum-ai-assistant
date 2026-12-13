from __future__ import annotations

import csv
import json
from pathlib import Path
from uuid import uuid4

import pytest

from config import settings
from repositories import entity_repository
from schemas.query import EntityResolutionRequest, QueryPreviewRequest
from services import entity_resolver, intent_fallback, query_service


BACKEND_DIR = Path(__file__).resolve().parents[1]
ITEMS_PATH = BACKEND_DIR / "data" / "museum_items" / "items.json"
NODES_PATH = BACKEND_DIR / "data" / "map_nodes" / "map_nodes.csv"
ITEMS = json.loads(ITEMS_PATH.read_text(encoding="utf-8"))


def _project_catalog() -> list[dict]:
    items = {item["item_id"]: item for item in ITEMS}
    rows: list[dict] = []
    with NODES_PATH.open(encoding="utf-8-sig", newline="") as handle:
        for node in csv.DictReader(handle):
            if node["can_be_destination"].strip().lower() not in {
                "true",
                "1",
                "yes",
                "t",
            }:
                continue
            item = items.get(node["item_id"])
            rows.append(
                {
                    "node_key": node["node_key"],
                    "item_id": node["item_id"] or None,
                    "label": node["label"],
                    "node_type": node["node_type"],
                    "floor": node["floor"],
                    "zone_or_hall": node["zone_or_hall"],
                    "can_be_destination": True,
                    "item_name": item["name"] if item else None,
                    "item_type": item["item_type"] if item else None,
                    "alternative_names": item["alternative_names"] if item else None,
                    "tags": item["tags"] if item else None,
                }
            )
    return rows


@pytest.fixture
def project_catalog(monkeypatch):
    rows = _project_catalog()
    monkeypatch.setattr(entity_repository, "list_entities", lambda: rows)
    monkeypatch.setattr(
        entity_repository,
        "get_item_context",
        lambda item_id: next(
            (row for row in rows if row.get("item_id") == item_id),
            None,
        ),
    )
    monkeypatch.setattr(
        entity_repository,
        "get_node_context",
        lambda node_key: next(
            (row for row in rows if row.get("node_key") == node_key),
            None,
        ),
    )
    monkeypatch.setattr(settings, "QUERY_PIPELINE_MODE", "live")
    monkeypatch.setattr(settings, "INTENT_LLM_FALLBACK_ENABLED", False)
    monkeypatch.setattr(settings, "TRANSCRIPT_RELIABILITY_ENABLED", True)
    return rows


def _preview(
    transcript: str,
    *,
    current_item_id: str | None = None,
    current_node_key: str | None = None,
):
    return query_service.preview_query(
        QueryPreviewRequest(
            session_id=uuid4(),
            transcript=transcript,
            current_item_id=current_item_id,
            current_node_key=current_node_key,
        )
    )


@pytest.mark.parametrize(
    ("transcript", "item_id"),
    [
        ("Tell me about Toots Dagger.", "tuts_dagger"),
        ("Tell me about Tutes Dagger.", "tuts_dagger"),
        ("Tell me about Toots Golden Burial Mask.", "tuts_golden_burial_mask"),
        ("Tell me about King Toot Mask.", "tuts_golden_burial_mask"),
        ("Tell me about Ramses the Second.", "ramesses_ii"),
        ("Tell me about Arsinoe the Second.", "arsinoe_ii"),
        ("Tell me about Ptolemy the Ninth Column.", "column_of_king_ptolemy_ix"),
        ("Tell me about Amenemhat the Third Sphinx.", "sphinx_of_king_amenemhat_iii"),
        ("Tell me about Amenemhat the First Doorway.", "doorway_of_king_amenemhat_i"),
        ("Tell me about Thutmose the Third.", "king_thutmose_iii"),
    ],
)
def test_observed_speech_variants_resolve_conservatively(
    project_catalog,
    transcript,
    item_id,
):
    result = _preview(transcript)
    assert result.status == "resolved"
    assert result.intent.name == "information"
    assert result.entity.item_id == item_id
    assert result.entity.resolution_method in {
        "phonetic_alias",
        "alternative_name",
        "exact_name",
    }


@pytest.mark.parametrize(
    "transcript",
    [
        "Tell me about the Duggars.",
        "Tell me about the luggage.",
        "We're on to Chaco Friends.",
        "Show me the two-tongue fan moon calories.",
    ],
)
def test_corrupted_transcripts_do_not_create_random_museum_matches(
    project_catalog,
    transcript,
):
    result = _preview(transcript)
    assert result.status == "clarification"
    assert result.clarification_type == "transcript"
    assert result.entity is None
    assert result.entity_candidates == []
    assert result.transcript_reliability.retry_recommended is True


def test_known_information_intent_is_preserved_when_entity_is_unrecognized(project_catalog):
    result = _preview("Tell me about the luggage.")
    assert result.intent.name == "information"
    assert result.clarification_type == "transcript"
    assert "luggage" in result.clarification_message.lower()


def test_answer_availability_does_not_change_information_intent(project_catalog):
    result = _preview(
        "What was the exact room temperature when Alexander the Great "
        "artifact was discovered?"
    )
    assert result.status == "resolved"
    assert result.intent.name == "information"
    assert result.entity.item_id == "alexander_the_great"


def test_historical_where_and_destination_where_are_separated(project_catalog):
    history = _preview("Where was King Khufu's Boat discovered?")
    route = _preview("Where is King Khufu's Boat?")

    assert history.intent.name == "information"
    assert route.intent.name == "directions"
    assert history.entity.item_id == "king_khufus_boat"
    assert route.entity.item_id == "king_khufus_boat"


def test_context_reference_uses_last_successfully_resolved_information_item(project_catalog):
    result = _preview(
        "Tell me more information about this artifact.",
        current_item_id="alexander_the_great",
    )
    assert result.status == "resolved"
    assert result.intent.name == "information"
    assert result.entity.item_id == "alexander_the_great"
    assert result.entity.resolution_method == "content_context"


def test_missing_context_reference_requests_repeat_without_random_candidates(project_catalog):
    result = _preview("Tell me more information about this artifact.")
    assert result.status == "clarification"
    assert result.intent.name == "information"
    assert result.clarification_type == "transcript"
    assert result.entity_candidates == []
    assert result.transcript_reliability.reason == "context_reference_without_context"


def test_bare_known_entity_preserves_entity_and_asks_only_for_action(project_catalog):
    result = _preview("Golden Throne")
    assert result.status == "clarification"
    assert result.clarification_type == "intent"
    assert result.entity.item_id == "golden_throne"
    assert result.entity_candidates == []


def test_show_information_is_not_misclassified_as_map_or_directions(project_catalog):
    result = _preview("Show me information about the Golden Throne.")
    assert result.status == "resolved"
    assert result.intent.name == "information"
    assert result.entity.item_id == "golden_throne"


def test_map_only_request_never_requires_entity_resolution(project_catalog):
    result = _preview("Open the complete museum map.")
    assert result.status == "resolved"
    assert result.intent.name == "map"
    assert result.entity is None


def test_structured_intent_fallback_can_resolve_a_genuinely_ambiguous_action(
    project_catalog,
    monkeypatch,
):
    monkeypatch.setattr(settings, "INTENT_LLM_FALLBACK_ENABLED", True)
    monkeypatch.setattr(settings, "INTENT_LLM_MIN_CONFIDENCE", 0.80)
    monkeypatch.setattr(
        intent_fallback,
        "classify_ambiguous_intent",
        lambda _transcript: intent_fallback.FallbackDecision(
            intent="information",
            confidence=0.91,
            reason="The visitor requests an explanation of the item.",
        ),
    )

    result = _preview("I want Golden Throne explained.")
    assert result.status == "resolved"
    assert result.intent.name == "information"
    assert result.intent.method == "groq_fallback"
    assert result.entity.item_id == "golden_throne"


def test_structured_fallback_is_not_called_for_corrupted_speech(
    project_catalog,
    monkeypatch,
):
    monkeypatch.setattr(settings, "INTENT_LLM_FALLBACK_ENABLED", True)

    def fail_if_called(_transcript):
        raise AssertionError("Corrupted speech must be repeated, not sent to NLU fallback")

    monkeypatch.setattr(intent_fallback, "classify_ambiguous_intent", fail_if_called)
    result = _preview("We're on to Chaco Friends.")
    assert result.clarification_type == "transcript"


def test_unrelated_single_word_does_not_fuzzy_match_dagger(project_catalog):
    result = entity_resolver.resolve_entity(
        EntityResolutionRequest(
            transcript="Tell me about the Duggars.",
            scope="information",
        )
    )
    assert result.entity is None
    assert all(candidate.item_id != "tuts_dagger" for candidate in result.candidates)


@pytest.mark.parametrize("item", ITEMS, ids=lambda item: item["item_id"])
def test_every_information_item_canonical_name_resolves_through_full_preview(
    project_catalog,
    item,
):
    result = _preview(f"Tell me about {item['name']}.")
    assert result.status == "resolved"
    assert result.intent.name == "information"
    assert result.entity.item_id == item["item_id"]
    assert result.transcript_reliability.level == "usable"
