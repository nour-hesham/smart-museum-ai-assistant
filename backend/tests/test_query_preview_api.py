from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from config import settings
from main import create_app
from repositories import entity_repository


client = TestClient(create_app())

CATALOG = [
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
        "alternative_names": ["Golden Throne of Tutankhamun"],
        "tags": ["Golden Throne", "Tutankhamun"],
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
        "alternative_names": ["Facilities Hall"],
        "tags": ["visitor services"],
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
]


def _patch_catalog(monkeypatch):
    monkeypatch.setattr(entity_repository, "list_entities", lambda: CATALOG)
    monkeypatch.setattr(
        entity_repository,
        "get_item_context",
        lambda item_id: next(
            (row for row in CATALOG if row.get("item_id") == item_id),
            None,
        ),
    )
    monkeypatch.setattr(
        entity_repository,
        "get_node_context",
        lambda node_key: next(
            (row for row in CATALOG if row.get("node_key") == node_key),
            None,
        ),
    )


def _payload(transcript: str, **context):
    return {
        "session_id": str(uuid4()),
        "transcript": transcript,
        "current_node_key": context.get("current_node_key"),
        "current_item_id": context.get("current_item_id"),
    }


def test_preview_information_endpoint(monkeypatch):
    monkeypatch.setattr(settings, "QUERY_PIPELINE_MODE", "live")
    _patch_catalog(monkeypatch)
    response = client.post(
        "/api/query/preview",
        json=_payload("Tell me about the Golden Throne"),
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "resolved"
    assert data["intent"]["name"] == "information"
    assert data["entity"]["item_id"] == "golden_throne"
    assert data["clarification_type"] is None


def test_preview_directions_endpoint(monkeypatch):
    monkeypatch.setattr(settings, "QUERY_PIPELINE_MODE", "live")
    _patch_catalog(monkeypatch)
    response = client.post(
        "/api/query/preview",
        json=_payload("Where is the gift shop?"),
    )
    assert response.status_code == 200
    data = response.json()
    assert data["intent"]["name"] == "directions"
    assert data["entity"]["node_key"] == "node_gift_shop"


def test_preview_context_information_endpoint(monkeypatch):
    monkeypatch.setattr(settings, "QUERY_PIPELINE_MODE", "live")
    _patch_catalog(monkeypatch)
    response = client.post(
        "/api/query/preview",
        json=_payload(
            "Tell me more about this",
            current_node_key="node_facilities",
        ),
    )
    assert response.status_code == 200
    data = response.json()
    assert data["entity"]["item_id"] == "facilities"
    assert data["entity"]["resolution_method"] == "current_location_context"


def test_preview_intent_clarification_endpoint(monkeypatch):
    monkeypatch.setattr(settings, "QUERY_PIPELINE_MODE", "live")
    _patch_catalog(monkeypatch)
    response = client.post(
        "/api/query/preview",
        json=_payload("Golden Throne"),
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "clarification"
    assert data["clarification_type"] == "intent"
    assert data["entity"]["item_id"] == "golden_throne"
