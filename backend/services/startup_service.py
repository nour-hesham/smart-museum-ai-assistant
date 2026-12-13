"""Best-effort startup hardening for the final demonstration release."""

from __future__ import annotations

import logging
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from config import settings
from services import interaction_service, speech_service

logger = logging.getLogger(__name__)


def cleanup_stale_audio() -> int:
    """Remove old request directories without touching active or external files."""

    if not settings.CLEAN_TEMP_AUDIO_ON_STARTUP:
        return 0
    root = settings.speech_temp_path
    if not root.exists():
        return 0
    cutoff = datetime.now(timezone.utc) - timedelta(
        minutes=settings.TEMP_AUDIO_MAX_AGE_MINUTES
    )
    removed = 0
    for child in root.iterdir():
        try:
            modified = datetime.fromtimestamp(child.stat().st_mtime, tz=timezone.utc)
            if modified >= cutoff:
                continue
            if child.is_dir():
                shutil.rmtree(child, ignore_errors=False)
            else:
                child.unlink(missing_ok=True)
            removed += 1
        except Exception:
            logger.warning("Could not remove stale temporary audio entry: %s", child.name)
    return removed


def run_startup_tasks() -> dict[str, object]:
    """Run non-fatal maintenance and optionally warm the speech model."""

    result: dict[str, object] = {
        "stale_audio_removed": 0,
        "interactions_finalized": 0,
        "sessions_expired": 0,
        "speech_warmup_started": False,
    }
    try:
        result["stale_audio_removed"] = cleanup_stale_audio()
    except Exception:
        logger.exception("Temporary audio startup cleanup failed.")

    if settings.FINALIZE_STALE_ON_STARTUP:
        try:
            lifecycle = interaction_service.finalize_stale_records()
            result["interactions_finalized"] = lifecycle["interactions"]
            result["sessions_expired"] = lifecycle["sessions"]
        except Exception:
            logger.exception("Stale lifecycle startup maintenance failed.")

    if (
        settings.SPEECH_WARMUP_ON_STARTUP
        and settings.SPEECH_WARMUP_ENABLED
        and settings.SPEECH_PIPELINE_MODE == "live"
    ):
        speech_service.start_warmup_background()
        result["speech_warmup_started"] = True
    return result
