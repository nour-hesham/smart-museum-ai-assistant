"""Optional structured Groq fallback for genuinely ambiguous intent phrases.

The fallback is deliberately narrow: it never resolves museum entities and it
never sees museum documents.  It may choose only information, directions, map,
or unclear.  Provider failures degrade to deterministic clarification rather
than breaking the visitor flow.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Literal

from groq import Groq
from pydantic import BaseModel, ConfigDict, Field

from config import settings


logger = logging.getLogger(__name__)
FallbackIntent = Literal["information", "directions", "map", "unclear"]


class _IntentPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())

    intent: FallbackIntent
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str = Field(min_length=1, max_length=240)


@dataclass(frozen=True)
class FallbackDecision:
    intent: FallbackIntent
    confidence: float
    reason: str


_SYSTEM_PROMPT = """You classify one English request made to a museum kiosk.
Return only one JSON object with exactly: intent, confidence, reason.
Allowed intent values: information, directions, map, unclear.

Definitions:
- information: asks for facts, description, history, material, date, meaning,
  significance, discovery, or an overview of an artifact or hall.
- directions: asks where a museum destination/facility is or how to reach it.
- map: explicitly asks to open or view the complete museum map/floor plan.
- unclear: damaged speech, unsupported conversation, a bare entity name with no
  requested action, or more than one action.

Important distinctions:
- 'Where was it discovered?' is information.
- 'Where is the artifact?' is directions.
- 'Show me information about the mask' is information.
- Never invent or correct an artifact name. Never infer an entity.
"""


def classify_ambiguous_intent(transcript: str) -> FallbackDecision | None:
    if not settings.INTENT_LLM_FALLBACK_ENABLED:
        return None
    if not settings.GROQ_API_KEY.strip():
        return None

    kwargs: dict[str, object] = {
        "api_key": settings.GROQ_API_KEY,
        "timeout": settings.INTENT_LLM_TIMEOUT_SECONDS,
        "max_retries": 0,
    }
    if settings.GROQ_BASE_URL:
        kwargs["base_url"] = settings.GROQ_BASE_URL

    try:
        client = Groq(**kwargs)
        response = client.chat.completions.create(
            model=settings.INTENT_LLM_MODEL,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": transcript},
            ],
            response_format={"type": "json_object"},
            max_completion_tokens=120,
            temperature=0,
        )
        choices = getattr(response, "choices", None) or []
        if not choices:
            return None
        content = (getattr(choices[0].message, "content", None) or "").strip()
        payload = _IntentPayload.model_validate(json.loads(content))
        return FallbackDecision(
            intent=payload.intent,
            confidence=payload.confidence,
            reason=payload.reason,
        )
    except Exception:  # noqa: BLE001 - safe optional fallback.
        logger.warning("Intent fallback was unavailable; using deterministic gate.", exc_info=True)
        return None
