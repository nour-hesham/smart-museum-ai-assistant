from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from main import create_app
from repositories import entity_repository
from schemas.query import EntityResolutionRequest
from services import entity_resolver


CATALOG_ROWS = [
    {
        "node_key": "node_golden_throne",
        "item_id": "golden_throne",
        "label": "Golden Throne",
        "node_type": "artifact",
        "floor": "Second Floor",
        "zone_or_hall": "Tutankhamun Galleries",
        "can_be_destination": True,
        "item_name": "Golden Throne",
        "item_type": "artifact",
        "alternative_names": [
            "Golden Throne of Tutankhamun",
            "Tutankhamun's Golden Throne",
        ],
        "tags": ["Golden Throne", "Tutankhamun", "gold", "wood"],
    },
    {
        "node_key": "node_tuts_golden_burial_mask",
        "item_id": "tuts_golden_burial_mask",
        "label": "Tut’s Golden Burial Mask",
        "node_type": "artifact",
        "floor": "Second Floor",
        "zone_or_hall": "Tutankhamun Galleries",
        "can_be_destination": True,
        "item_name": "Tut’s Golden Burial Mask",
        "item_type": "artifact",
        "alternative_names": [
            "Golden Mask of Tutankhamun",
            "Tutankhamun's Mask",
        ],
        "tags": ["Tutankhamun", "Golden Burial Mask", "gold"],
    },
    {
        "node_key": "node_statue_of_goddess_sekhmet",
        "item_id": "statue_of_goddess_sekhmet",
        "label": "Statue of Goddess Sekhmet",
        "node_type": "artifact",
        "floor": "Between First and Second Floor",
        "zone_or_hall": "Grand Stairs",
        "can_be_destination": True,
        "item_name": "Statue of Goddess Sekhmet",
        "item_type": "artifact",
        "alternative_names": ["Sekhmet Statue"],
        "tags": ["Sekhmet", "Goddess Sekhmet", "statue", "healing"],
    },
    {
        "node_key": "node_facilities",
        "item_id": "facilities",
        "label": "Facilities",
        "node_type": "hall",
        "floor": "First Floor",
        "zone_or_hall": "Facilities / Services",
        "can_be_destination": True,
        "item_name": "Facilities",
        "item_type": "hall",
        "alternative_names": ["Facilities Hall", "Visitor Facilities"],
        "tags": ["Gift Shop", "Starbucks", "Rest Room", "visitor services"],
    },
    {
        "node_key": "node_gift_shop",
        "item_id": None,
        "label": "Gift Shop",
        "node_type": "facility",
        "floor": "First Floor",
        "zone_or_hall": "Facilities / Services",
        "can_be_destination": True,
        "item_name": None,
        "item_type": None,
        "alternative_names": None,
        "tags": None,
    },
    {
        "node_key": "node_starbucks",
        "item_id": None,
        "label": "Starbucks",
        "node_type": "facility",
        "floor": "First Floor",
        "zone_or_hall": "Facilities / Services",
        "can_be_destination": True,
        "item_name": None,
        "item_type": None,
        "alternative_names": None,
        "tags": None,
    },
    {
        "node_key": "node_thirty_north",
        "item_id": None,
        "label": "30 North",
        "node_type": "facility",
        "floor": "First Floor",
        "zone_or_hall": "Facilities / Services",
        "can_be_destination": True,
        "item_name": None,
        "item_type": None,
        "alternative_names": None,
        "tags": None,
    },
    {
        "node_key": "node_rest_room_facilities",
        "item_id": None,
        "label": "Rest Room — Facilities",
        "node_type": "facility",
        "floor": "First Floor",
        "zone_or_hall": "Facilities / Services",
        "can_be_destination": True,
        "item_name": None,
        "item_type": None,
        "alternative_names": None,
        "tags": None,
    },
    {
        "node_key": "node_rest_room_greek_roman_hall",
        "item_id": None,
        "label": "Rest Room — Greek Roman Hall",
        "node_type": "facility",
        "floor": "Second Floor",
        "zone_or_hall": "Greek Roman Hall",
        "can_be_destination": True,
        "item_name": None,
        "item_type": None,
        "alternative_names": None,
        "tags": None,
    },
]


def _patch_catalog(monkeypatch):
    monkeypatch.setattr(entity_repository, "list_entities", lambda: CATALOG_ROWS)
    monkeypatch.setattr(
        entity_repository,
        "get_item_context",
        lambda item_id: next(
            (row for row in CATALOG_ROWS if row.get("item_id") == item_id),
            None,
        ),
    )
    monkeypatch.setattr(
        entity_repository,
        "get_node_context",
        lambda node_key: next(
            (row for row in CATALOG_ROWS if row.get("node_key") == node_key),
            None,
        ),
    )


def _resolve(**kwargs):
    return entity_resolver.resolve_entity(EntityResolutionRequest(**kwargs))


def test_normalization_handles_curly_apostrophe_and_possessive():
    assert entity_resolver.normalize_text("Tut’s Golden Mask") == "tuts golden mask"
    assert entity_resolver.normalize_text("Tut's Golden Mask") == "tuts golden mask"


def test_canonical_name_resolution(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(
        transcript="Where is the Golden Throne?",
        scope="directions",
    )
    assert result.status == "resolved"
    assert result.entity.item_id == "golden_throne"
    assert result.entity.resolution_method == "exact_name"


def test_curated_tourist_alias_resolution(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(
        transcript="Tell me about the King Tut mask.",
        scope="information",
    )
    assert result.status == "resolved"
    assert result.entity.item_id == "tuts_golden_burial_mask"
    assert result.entity.matched_source == "curated_alias"


def test_distinctive_single_tag_resolution(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(
        transcript="Tell me about Sekhmet.",
        scope="information",
    )
    assert result.status == "resolved"
    assert result.entity.item_id == "statue_of_goddess_sekhmet"


def test_fuzzy_typo_resolution(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(
        transcript="Where is the golden thron?",
        scope="directions",
    )
    assert result.status == "resolved"
    assert result.entity.item_id == "golden_throne"
    assert result.entity.resolution_method == "fuzzy_name"


def test_explicit_entity_overrides_content_context(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(
        transcript="Tell me about the Golden Throne.",
        scope="information",
        current_item_id="facilities",
    )
    assert result.entity.item_id == "golden_throne"
    assert result.entity.resolution_method == "exact_name"


def test_extended_implicit_reference_uses_last_information_item(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(
        transcript="Tell me more information about this artifact.",
        scope="information",
        current_item_id="golden_throne",
    )
    assert result.status == "resolved"
    assert result.entity.item_id == "golden_throne"
    assert result.entity.resolution_method == "content_context"


def test_common_whisper_tut_pronunciation_alias_resolves(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(
        transcript="Tell me about the toot golden mask.",
        scope="information",
    )
    assert result.status == "resolved"
    assert result.entity.item_id == "tuts_golden_burial_mask"
    assert result.entity.matched_source == "curated_alias"


def test_content_context_precedes_current_location(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(
        transcript="Tell me more about this.",
        scope="information",
        current_item_id="golden_throne",
        current_node_key="node_facilities",
    )
    assert result.status == "resolved"
    assert result.entity.item_id == "golden_throne"
    assert result.entity.resolution_method == "content_context"


def test_current_location_context_for_information(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(
        transcript="Tell me more about this.",
        scope="information",
        current_node_key="node_facilities",
    )
    assert result.status == "resolved"
    assert result.entity.item_id == "facilities"
    assert result.entity.resolution_method == "current_location_context"


def test_information_scope_does_not_turn_gift_shop_into_facilities_hall(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(
        transcript="Tell me about the gift shop.",
        scope="information",
    )
    assert result.status == "clarification"
    assert result.entity is None


def test_directions_scope_resolves_navigation_only_facility(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(
        transcript="Take me to the souvenir shop.",
        scope="directions",
    )
    assert result.status == "resolved"
    assert result.entity.node_key == "node_gift_shop"
    assert result.entity.entity_type == "facility"
    assert result.entity.item_id is None


def test_generic_coffee_requires_clarification(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(
        transcript="Where can I get coffee?",
        scope="directions",
    )
    assert result.status == "clarification"
    keys = {candidate.node_key for candidate in result.candidates}
    assert keys == {"node_starbucks", "node_thirty_north"}


def test_generic_restroom_uses_nearest_precomputed_destination(monkeypatch):
    _patch_catalog(monkeypatch)
    monkeypatch.setattr(
        entity_repository,
        "get_nearest_destination",
        lambda _start, _keys: {
            "to_node_key": "node_rest_room_greek_roman_hall",
            "total_weight": 15.0,
        },
    )
    result = _resolve(
        transcript="Where is the nearest restroom?",
        scope="directions",
        current_node_key="node_golden_throne",
    )
    assert result.status == "resolved"
    assert result.entity.node_key == "node_rest_room_greek_roman_hall"
    assert result.entity.resolution_method == "nearest_destination"


def test_generic_restroom_without_location_requires_clarification(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(
        transcript="Where is the restroom?",
        scope="directions",
    )
    assert result.status == "clarification"
    assert len(result.candidates) == 2


def test_unknown_entity_returns_clarification(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(
        transcript="Where is the dinosaur gallery?",
        scope="directions",
    )
    assert result.status == "clarification"
    assert result.needs_clarification is True
    assert result.entity is None


def test_resolve_entity_endpoint(monkeypatch):
    _patch_catalog(monkeypatch)
    client = TestClient(create_app())
    response = client.post(
        "/api/query/resolve-entity",
        json={
            "transcript": "Where is the Golden Throne?",
            "scope": "directions",
            "current_item_id": None,
            "current_node_key": None,
        },
    )
    assert response.status_code == 200
    assert response.json()["entity"]["item_id"] == "golden_throne"


def test_prayer_tourist_alias_resolution(monkeypatch):
    _patch_catalog(monkeypatch)
    extended_rows = CATALOG_ROWS + [
        {
            "node_key": "node_prayer_room",
            "item_id": None,
            "label": "Prayer Room",
            "node_type": "facility",
            "floor": "First Floor",
            "zone_or_hall": "Facilities / Services",
            "can_be_destination": True,
            "item_name": None,
            "item_type": None,
            "alternative_names": None,
            "tags": None,
        }
    ]
    monkeypatch.setattr(entity_repository, "list_entities", lambda: extended_rows)
    result = _resolve(transcript="Where can I pray?", scope="directions")
    assert result.status == "resolved"
    assert result.entity.node_key == "node_prayer_room"


def test_generic_food_request_returns_cafe_clarification(monkeypatch):
    _patch_catalog(monkeypatch)
    result = _resolve(transcript="Where can I eat?", scope="directions")
    assert result.status == "clarification"
    assert {candidate.node_key for candidate in result.candidates} == {
        "node_starbucks",
        "node_thirty_north",
    }
