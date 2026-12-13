from __future__ import annotations

import io
import wave
from pathlib import Path

import pytest

from services.speech.audio import AudioPreparationError, AudioPreprocessor


def wav_bytes(duration: float, sample_rate: int = 16000) -> bytes:
    output = io.BytesIO()
    with wave.open(output, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(b"\x00\x00" * int(duration * sample_rate))
    return output.getvalue()


def processor(temp_root: Path) -> AudioPreprocessor:
    return AudioPreprocessor(
        sample_rate=16000,
        min_duration_seconds=0.5,
        max_duration_seconds=30,
        ffmpeg_path="ffmpeg",
        conversion_timeout_seconds=5,
        temp_root=temp_root,
    )


def test_normalized_wav_uses_safe_temporary_directory(tmp_path):
    audio_processor = processor(tmp_path)
    with audio_processor.prepare(
        payload=wav_bytes(1.0),
        suffix=".wav",
        content_type="audio/wav",
    ) as prepared:
        prepared_path = prepared.path
        assert prepared.sample_rate == 16000
        assert prepared.channels == 1
        assert prepared.duration_seconds == pytest.approx(1.0, abs=0.01)
        assert prepared_path.is_file()
    assert prepared_path.exists() is False


def test_actual_audio_duration_rejects_too_short_recording(tmp_path):
    with pytest.raises(AudioPreparationError) as exc_info:
        with processor(tmp_path).prepare(
            payload=wav_bytes(0.2),
            suffix=".wav",
            content_type="audio/wav",
        ):
            pass
    assert exc_info.value.code == "audio_too_short"
