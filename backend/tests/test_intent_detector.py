from __future__ import annotations

import pytest

from services.intent_detector import classify_intent, normalize_text


@pytest.mark.parametrize(
    ("transcript", "expected"),
    [
        ("Tell me about Tut’s Golden Burial Mask.", "information"),
        ("Who was Alexander the Great?", "information"),
        ("What is the Golden Throne?", "information"),
        ("Why is this mask important?", "information"),
        ("When was King Khufu's Boat discovered?", "information"),
        ("What is this made of?", "information"),
        ("How old is the coffin of Khety?", "information"),
        ("Where was King Khufu's Boat discovered?", "information"),
        ("Where did this artifact come from?", "information"),
        ("Which exhibits are in Tutankhamun Galleries?", "information"),
        ("Compare Arsinoe II and Alexander the Great.", "information"),
        ("Tell me more about this.", "information"),
        ("Where is the Golden Throne?", "directions"),
        ("Can you tell me where the Golden Throne is?", "directions"),
        ("How can I get to the gift shop?", "directions"),
        ("Take me to the nearest restroom.", "directions"),
        ("Give me directions to the Grand Stairs.", "directions"),
        ("What floor is the Golden Throne on?", "directions"),
        ("Which hall contains Emperor Hadrian?", "directions"),
        ("Show me the Golden Throne.", "directions"),
        ("Show me the Golden Throne on the map.", "directions"),
        ("Where can I buy coffee?", "directions"),
        ("Is there a restroom?", "directions"),
        ("I need medical help.", "directions"),
        ("gift shop", "directions"),
        ("Show me the museum map.", "map"),
        ("Open the floor plan.", "map"),
        ("museum map", "map"),
        ("Where is the museum map?", "map"),
        ("What is on the museum map?", "map"),
    ],
)
def test_high_confidence_intent_corpus(transcript, expected):
    result = classify_intent(transcript)
    assert result.intent.name == expected
    assert result.needs_clarification is False
    assert result.intent.confidence >= 0.75
    assert result.intent.signals


def test_entity_name_without_action_requires_intent_clarification():
    result = classify_intent("Golden Throne")
    assert result.needs_clarification is True
    assert result.clarification_reason == "no_intent_evidence"
    assert "information" in result.clarification_message.lower()
    assert "directions" in result.clarification_message.lower()


def test_unsupported_conversation_requires_intent_clarification():
    result = classify_intent("Hello, thank you")
    assert result.needs_clarification is True
    assert result.intent.confidence == 0.0


@pytest.mark.parametrize(
    "transcript",
    [
        "Tell me about the Golden Throne and show me the map.",
        "Tell me about the Golden Throne and then take me there.",
        "Show me the map and explain the burial mask.",
    ],
)
def test_multiple_intents_are_not_silently_routed(transcript):
    result = classify_intent(transcript)
    assert result.needs_clarification is True
    assert result.clarification_reason == "multiple_intents"
    assert "one request at a time" in result.clarification_message.lower()


def test_historical_where_question_is_not_navigation():
    result = classify_intent("Where was the Statue of Sekhmet originally found?")
    assert result.intent.name == "information"
    assert result.needs_clarification is False


def test_map_used_as_route_visual_does_not_override_directions():
    result = classify_intent("Locate the Golden Throne on the map")
    assert result.intent.name == "directions"
    assert result.needs_clarification is False


def test_text_normalization_handles_curly_apostrophes_and_accents():
    assert normalize_text("Tut’s  Golden—Mask") == "tuts golden mask"
