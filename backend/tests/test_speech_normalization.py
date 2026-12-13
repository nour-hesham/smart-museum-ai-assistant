from services.intent_detector import classify_intent
from services.speech.transcript_normalizer import normalize_museum_transcript


def test_human_observed_museum_names_are_normalized():
    cases = {
        "Tell me about Remesus II.": "Tell me about Ramesses the Second.",
        "What is the burial chamber of Pepinepha?": "What is the Burial Chamber of Pepynefer?",
        "Tell me about Totsu Golden Barrier Mask.": "Tell me about Tut's Golden Burial Mask.",
        "How do I reach Tututankhamun's gallery?": "How do I reach Tutankhamun Galleries?",
        "Tell me about King Khofu's book.": "Tell me about King Khufu's Boat.",
    }
    for heard, expected in cases.items():
        result = normalize_museum_transcript(heard)
        assert result.transcript == expected
        assert result.corrections


def test_exact_map_utterance_recovery_is_conservative():
    result = normalize_museum_transcript("Show me the museum name.")
    assert result.transcript == "Show me the museum map"
    assert classify_intent(result.transcript).intent.name == "map"


def test_where_contraction_is_classified_as_directions():
    assert classify_intent("Where's the gift shop?").intent.name == "directions"


def test_unrelated_transcript_is_not_rewritten():
    heard = "What was the king's original name?"
    result = normalize_museum_transcript(heard)
    assert result.transcript == heard
    assert result.corrections == ()
