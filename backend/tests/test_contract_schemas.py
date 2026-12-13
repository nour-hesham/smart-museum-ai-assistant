from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from schemas.interactions import InteractionCreate
from schemas.query import InformationRequest, QueryPreviewRequest


def test_query_preview_normalizes_whitespace():
    request = QueryPreviewRequest(
        session_id=uuid4(),
        transcript="  Where   is the Golden Throne?  ",
        current_node_key="node_facilities",
        current_item_id=None,
    )
    assert request.transcript == "Where is the Golden Throne?"


def test_query_preview_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        QueryPreviewRequest(
            session_id=uuid4(),
            transcript="Show me the map",
            unexpected=True,
        )


def test_information_request_rejects_unsafe_item_id():
    with pytest.raises(ValidationError):
        InformationRequest(
            session_id=uuid4(),
            transcript="Tell me about this",
            item_id="../../secret",
        )


def test_interaction_rating_range_is_enforced():
    with pytest.raises(ValidationError):
        InteractionCreate(
            session_id=uuid4(),
            response_type="map",
            user_rating=6,
        )
