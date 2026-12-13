"""Safe browser-audio normalization to mono 16 kHz PCM WAV."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import wave
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from core.errors import ApplicationServiceError

from .contracts import PreparedAudio


class AudioPreparationError(ApplicationServiceError):
    def __init__(
        self,
        *,
        code: str,
        message: str,
        status_code: int = 422,
        retryable: bool = True,
        details: dict | None = None,
    ) -> None:
        super().__init__(
            status_code=status_code,
            code=code,
            message=message,
            retryable=retryable,
            details=details,
        )


def _read_wav_info(path: Path) -> tuple[int, int, int, int]:
    try:
        with wave.open(str(path), "rb") as handle:
            return (
                handle.getframerate(),
                handle.getnchannels(),
                handle.getnframes(),
                handle.getsampwidth(),
            )
    except (wave.Error, OSError) as exc:
        raise AudioPreparationError(
            code="audio_decode_failed",
            message="The recording could not be decoded. Please record it again.",
            details={"reason": str(exc)},
        ) from exc


def _is_normalized_pcm_wav(path: Path, sample_rate: int) -> bool:
    try:
        rate, channels, _frames, sample_width = _read_wav_info(path)
    except ApplicationServiceError:
        return False
    return rate == sample_rate and channels == 1 and sample_width == 2


class AudioPreprocessor:
    def __init__(
        self,
        *,
        sample_rate: int,
        min_duration_seconds: float,
        max_duration_seconds: float,
        ffmpeg_path: str,
        conversion_timeout_seconds: float,
        temp_root: Path,
    ) -> None:
        self.sample_rate = sample_rate
        self.min_duration_seconds = min_duration_seconds
        self.max_duration_seconds = max_duration_seconds
        self.ffmpeg_path = ffmpeg_path
        self.conversion_timeout_seconds = conversion_timeout_seconds
        self.temp_root = temp_root

    @property
    def ffmpeg_available(self) -> bool:
        return bool(shutil.which(self.ffmpeg_path) or Path(self.ffmpeg_path).is_file())

    def _convert_with_ffmpeg(self, source_path: Path, normalized_path: Path) -> None:
        executable = shutil.which(self.ffmpeg_path) or self.ffmpeg_path
        if not self.ffmpeg_available:
            raise AudioPreparationError(
                status_code=503,
                code="ffmpeg_not_available",
                message=(
                    "The speech server is missing FFmpeg, which is required to process "
                    "browser recordings. Install FFmpeg and restart the backend."
                ),
                retryable=False,
            )

        command = [
            executable,
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-y",
            "-i",
            str(source_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(self.sample_rate),
            "-c:a",
            "pcm_s16le",
            str(normalized_path),
        ]
        try:
            completed = subprocess.run(
                command,
                check=False,
                capture_output=True,
                text=True,
                timeout=self.conversion_timeout_seconds,
            )
        except subprocess.TimeoutExpired as exc:
            raise AudioPreparationError(
                code="audio_conversion_timeout",
                message="The recording took too long to process. Please try again.",
            ) from exc
        except OSError as exc:
            raise AudioPreparationError(
                status_code=503,
                code="ffmpeg_start_failed",
                message="The speech server could not start FFmpeg.",
                retryable=False,
                details={"reason": str(exc)},
            ) from exc

        if completed.returncode != 0 or not normalized_path.is_file():
            error_text = (completed.stderr or "").strip()[-1000:]
            raise AudioPreparationError(
                code="audio_decode_failed",
                message="The recording format could not be decoded. Please record it again.",
                details={"ffmpeg": error_text} if error_text else None,
            )

    @contextmanager
    def prepare(
        self,
        *,
        payload: bytes,
        suffix: str,
        content_type: str,
    ) -> Iterator[PreparedAudio]:
        self.temp_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="museum-speech-", dir=self.temp_root) as temp_dir:
            directory = Path(temp_dir)
            safe_suffix = suffix if suffix.startswith(".") else ".bin"
            source_path = directory / f"upload{safe_suffix}"
            normalized_path = directory / "normalized.wav"
            source_path.write_bytes(payload)

            if safe_suffix == ".wav" and _is_normalized_pcm_wav(source_path, self.sample_rate):
                shutil.copyfile(source_path, normalized_path)
            else:
                self._convert_with_ffmpeg(source_path, normalized_path)

            rate, channels, frames, sample_width = _read_wav_info(normalized_path)
            if rate != self.sample_rate or channels != 1 or sample_width != 2:
                raise AudioPreparationError(
                    code="audio_normalization_failed",
                    message="The recording could not be normalized to the required audio format.",
                )

            duration_seconds = frames / float(rate) if rate else 0.0
            if duration_seconds < self.min_duration_seconds:
                raise AudioPreparationError(
                    status_code=400,
                    code="audio_too_short",
                    message=(
                        "The recording is too short. Please speak for at least "
                        f"{self.min_duration_seconds:g} seconds."
                    ),
                    details={"actual_duration_seconds": round(duration_seconds, 3)},
                )
            if duration_seconds > self.max_duration_seconds + 0.25:
                raise AudioPreparationError(
                    status_code=400,
                    code="audio_too_long",
                    message=(
                        "The recording exceeds the maximum of "
                        f"{self.max_duration_seconds:g} seconds."
                    ),
                    retryable=False,
                    details={"actual_duration_seconds": round(duration_seconds, 3)},
                )

            yield PreparedAudio(
                path=normalized_path,
                duration_seconds=duration_seconds,
                sample_rate=rate,
                channels=channels,
                source_suffix=safe_suffix,
                source_content_type=content_type,
            )
