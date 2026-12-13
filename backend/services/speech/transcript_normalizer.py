"""Conservative museum-name normalization for ASR output.

Only explicit, audited museum-name variants are rewritten. The original transcript
is retained for logging and the visitor-facing response reports any corrections.
"""
from __future__ import annotations
from dataclasses import dataclass
import json
from pathlib import Path
import re

from config import BACKEND_DIR

LEXICON_PATH = BACKEND_DIR / "data" / "speech" / "museum_transcript_lexicon.json"

@dataclass(frozen=True)
class TranscriptNormalization:
    transcript: str
    corrections: tuple[dict[str, str], ...]

_lexicon_cache: list[tuple[re.Pattern[str], str]] | None = None
_utterance_cache: dict[str, str] | None = None

def _utterance_key(value: str) -> str:
    value = str(value or "").casefold().replace("’", "'")
    value = re.sub(r"[^a-z0-9']+", " ", value)
    return " ".join(value.split())


def _compile_utterances() -> dict[str, str]:
    global _utterance_cache
    if _utterance_cache is not None:
        return _utterance_cache
    payload = json.loads(LEXICON_PATH.read_text(encoding="utf-8"))
    _utterance_cache = {
        _utterance_key(item["heard"]): str(item["normalized_to"]).strip()
        for item in payload.get("utterances", [])
        if str(item.get("heard") or "").strip() and str(item.get("normalized_to") or "").strip()
    }
    return _utterance_cache


def _compile_lexicon() -> list[tuple[re.Pattern[str], str]]:
    global _lexicon_cache
    if _lexicon_cache is not None:
        return _lexicon_cache
    payload = json.loads(LEXICON_PATH.read_text(encoding="utf-8"))
    pairs: list[tuple[str, str]] = []
    for item in payload.get("entities", []):
        canonical = str(item["canonical"]).strip()
        for variant in item.get("variants", []):
            variant = str(variant).strip()
            if variant and variant.casefold() != canonical.casefold():
                pairs.append((variant, canonical))
    pairs.sort(key=lambda pair: (-len(pair[0].split()), -len(pair[0])))
    compiled=[]
    for variant, canonical in pairs:
        pattern = re.compile(r"(?<![A-Za-z0-9])" + re.escape(variant) + r"(?![A-Za-z0-9])", re.IGNORECASE)
        compiled.append((pattern, canonical))
    _lexicon_cache = compiled
    return compiled

def normalize_museum_transcript(transcript: str) -> TranscriptNormalization:
    value = " ".join(str(transcript or "").strip().split())
    corrections: list[dict[str, str]] = []
    utterance_replacement = _compile_utterances().get(_utterance_key(value))
    if utterance_replacement:
        corrections.append({"heard": value, "normalized_to": utterance_replacement})
        value = utterance_replacement
    for pattern, canonical in _compile_lexicon():
        def replace(match: re.Match[str]) -> str:
            heard = match.group(0)
            corrections.append({"heard": heard, "normalized_to": canonical})
            return canonical
        value = pattern.sub(replace, value)
    return TranscriptNormalization(value, tuple(corrections))
