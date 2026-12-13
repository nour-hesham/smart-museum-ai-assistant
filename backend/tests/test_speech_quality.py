from services.speech.quality import assess_transcript_quality


def assess(text: str, **kwargs):
    return assess_transcript_quality(
        text,
        min_alpha_chars=2,
        max_no_speech_probability=0.65,
        min_avg_logprob=-1.2,
        **kwargs,
    )


def test_valid_short_museum_command_is_accepted():
    result = assess("Map")
    assert result.quality_ok is True
    assert result.transcript == "Map"


def test_empty_transcript_is_rejected():
    result = assess("   ")
    assert result.quality_ok is False
    assert result.reason == "empty_transcript"


def test_no_speech_probability_is_enforced():
    result = assess("Show me the map", no_speech_probability=0.9)
    assert result.quality_ok is False
    assert result.reason == "no_speech_detected"


def test_repeated_words_are_rejected():
    result = assess("map map map map map map")
    assert result.quality_ok is False
    assert result.reason == "repeated_words"
