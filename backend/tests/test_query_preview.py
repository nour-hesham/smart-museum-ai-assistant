from __future__ import annotations

from uuid import uuid4

import pytest

from config import settings
from core.errors import FeatureNotReadyError
from schemas.query import (
    EntityCandidate,
    EntityResolutionResponse,
    QueryPreviewRequest,
    ResolvedEntity,
)
from services import entity_resolver, query_service


def _request(transcript: str) -> QueryPreviewRequest:
    return QueryPreviewRequest(
        session_id=uuid4(),
        transcript=transcript,
        current_node_key="node_facilities",
        current_item_id=None,
    )


def _resolved_entity(scope: str) -> EntityResolutionResponse:
    if scope == "information":
        entity = ResolvedEntity(
            entity_type="artifact",
            item_id="golden_throne",
            node_key="node_golden_throne",
            label="Golden Throne",
            resolution_method="explicit",
            confidence=1.0,
        )
    else:
        entity = ResolvedEntity(
            entity_type="facility",
            item_id=None,
            node_key="node_gift_shop",
            label="Gift Shop",
            resolution_method="explicit",
            confidence=1.0,
        )
    return EntityResolutionResponse(
        status="resolved",
        entity=entity,
        candidates=[],
        needs_clarification=False,
        clarification_message=None,
        normalized_query="normalized",
    )


def test_map_preview_bypasses_entity_resolution(monkeypatch):
    monkeypatch.setattr(settings, "QUERY_PIPELINE_MODE", "live")

    def fail_if_called(_request):
        raise AssertionError("Map-only intent must not call entity resolution")

    monkeypatch.setattr(entity_resolver, "resolve_entity", fail_if_called)
    result = query_service.preview_query(_request("Show me the museum map"))

    assert result.status == "resolved"
    assert result.intent.name == "map"
    assert result.entity is None
    assert result.needs_clarification is False


def test_information_preview_uses_information_scope(monkeypatch):
    monkeypatch.setattr(settings, "QUERY_PIPELINE_MODE", "live")
    captured = {}

    def fake_resolver(request):
        captured["scope"] = request.scope
        return _resolved_entity(request.scope)

    monkeypatch.setattr(entity_resolver, "resolve_entity", fake_resolver)
    result = query_service.preview_query(_request("Tell me about the Golden Throne"))

    assert captured["scope"] == "information"
    assert result.status == "resolved"
    assert result.intent.name == "information"
    assert result.entity.item_id == "golden_throne"


def test_directions_preview_uses_directions_scope(monkeypatch):
    monkeypatch.setattr(settings, "QUERY_PIPELINE_MODE", "live")
    captured = {}

    def fake_resolver(request):
        captured["scope"] = request.scope
        return _resolved_entity(request.scope)

    monkeypatch.setattr(entity_resolver, "resolve_entity", fake_resolver)
    result = query_service.preview_query(_request("Where is the gift shop?"))

    assert captured["scope"] == "directions"
    assert result.intent.name == "directions"
    assert result.entity.node_key == "node_gift_shop"


def test_entity_clarification_is_preserved(monkeypatch):
    monkeypatch.setattr(settings, "QUERY_PIPELINE_MODE", "live")
    candidate = EntityCandidate(
        entity_type="facility",
        item_id=None,
        node_key="node_starbucks",
        label="Starbucks",
        confidence=1.0,
    )
    monkeypatch.setattr(
        entity_resolver,
        "resolve_entity",
        lambda _request: EntityResolutionResponse(
            status="clarification",
            entity=None,
            candidates=[candidate],
            needs_clarification=True,
            clarification_message="Which café do you mean?",
            normalized_query="where can i get coffee",
        ),
    )

    result = query_service.preview_query(_request("Where can I get coffee?"))
    assert result.status == "clarification"
    assert result.clarification_type == "entity"
    assert result.intent.name == "directions"
    assert result.entity_candidates[0].label == "Starbucks"


def test_intent_clarification_can_still_report_understood_entity(monkeypatch):
    monkeypatch.setattr(settings, "QUERY_PIPELINE_MODE", "live")
    monkeypatch.setattr(
        entity_resolver,
        "resolve_entity",
        lambda request: _resolved_entity("information"),
    )

    result = query_service.preview_query(_request("Golden Throne"))
    assert result.status == "clarification"
    assert result.clarification_type == "intent"
    assert result.entity.item_id == "golden_throne"
    assert "information" in result.clarification_message.lower()


def test_disabled_query_mode_returns_controlled_error(monkeypatch):
    monkeypatch.setattr(settings, "QUERY_PIPELINE_MODE", "disabled")
    with pytest.raises(FeatureNotReadyError) as exc_info:
        query_service.preview_query(_request("Show me the museum map"))
    assert exc_info.value.code == "query_pipeline_disabled"
