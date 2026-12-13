"""Auditable intent detection for the museum visitor query pipeline.

Mission 3.7.2 keeps the visitor scope deliberately small:

* ``information`` — ask about an artifact or hall.
* ``directions`` — locate or navigate to an artifact, hall, or facility.
* ``map`` — open the complete museum map without requesting a route.

The detector uses strong grammatical patterns, calibrated confidence, and an
explicit ambiguity gate.  It never uses answer availability to decide intent:
a question may be an information request even when the requested fact is not
present in the museum document.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
import re
import unicodedata
from typing import Literal

from config import settings


IntentName = Literal["information", "directions", "map"]


@dataclass(frozen=True)
class ScoredIntent:
    name: IntentName
    raw_score: float
    confidence: float
    signals: tuple[str, ...] = ()
    method: str = "deterministic_rules"


@dataclass(frozen=True)
class IntentDetection:
    normalized_query: str
    intent: ScoredIntent
    alternatives: tuple[ScoredIntent, ...]
    needs_clarification: bool
    clarification_message: str | None
    clarification_reason: str | None = None


@dataclass
class _Accumulator:
    score: float = 0.0
    signals: list[str] = field(default_factory=list)

    def add(self, weight: float, signal: str) -> None:
        if signal in self.signals:
            return
        self.score += weight
        self.signals.append(signal)


APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "`": "'", "´": "'"})

# Map-only must be explicit.  Merely saying "show me" is never enough.
MAP_STANDALONE_RE = re.compile(r"^(?:the\s+)?(?:museum\s+)?(?:map|floor\s+plan|layout)$")
MAP_ACTION_RE = re.compile(
    r"\b(?:show|open|display|view|see|bring\s+up|pull\s+up)"
    r"(?:\s+(?:me|us))?\s+(?:the\s+)?(?:complete\s+|full\s+)?"
    r"(?:museum\s+)?(?:map|floor\s+plan|museum\s+layout|floor\s+layout)\b"
)
MAP_CONTENT_RE = re.compile(
    r"\bwhat\s+(?:is|can\s+i\s+see)\s+(?:on|in)\s+(?:the\s+)?"
    r"(?:museum\s+)?(?:map|floor\s+plan|layout)\b"
)
MAP_WHERE_RE = re.compile(
    r"\bwhere\s+(?:is|can\s+i\s+find)\s+(?:the\s+)?(?:museum\s+)?map\b"
)
MAP_NOUN_RE = re.compile(r"\b(?:museum\s+map|floor\s+plan|museum\s+layout|floor\s+layout)\b")

# Historical "where" questions are information questions, not navigation.
HISTORICAL_WHERE_RE = re.compile(
    r"\bwhere\b.{0,100}\b(?:found|discovered|unearthed|made|created|built|"
    r"originated|originally|came\s+from|come\s+from|excavated)\b"
)
HISTORICAL_WHEN_RE = re.compile(
    r"\bwhen\b.{0,100}\b(?:found|discovered|unearthed|made|created|built|"
    r"excavated|reigned|ruled)\b"
)

DIRECTION_WHERE_RE = re.compile(
    r"\bwhere\s+(?:is|are|can\s+(?:i|we)\s+(?:find|get|buy|use|see|view)|"
    r"do\s+i\s+find|would\s+i\s+find|could\s+i\s+find)\b"
)
DIRECTION_TELL_WHERE_RE = re.compile(
    r"\b(?:can|could|would)\s+you\s+(?:tell|show)\s+(?:me|us)\s+where\b"
)
DIRECTION_HOW_RE = re.compile(
    r"\bhow\s+(?:do|can|could|would)\s+(?:i|we)\s+"
    r"(?:get|go|walk|reach|find|travel)\b"
)
DIRECTION_COMMAND_RE = re.compile(
    r"\b(?:take|guide|direct|lead|navigate)\s+(?:me|us)(?:\s+to)?\b"
)
DIRECTION_ROUTE_RE = re.compile(r"\b(?:directions?|route|path|way)\s+(?:to|toward|towards|for)\b")
DIRECTION_LOCATION_RE = re.compile(
    r"\b(?:location\s+of|how\s+far|what\s+floor|which\s+floor|what\s+hall|"
    r"which\s+hall|nearest|closest)\b"
)
DIRECTION_ON_MAP_RE = re.compile(
    r"\b(?:locate|mark|find)\b.{0,35}\b(?:on|using)\s+(?:the\s+)?map\b|"
    r"\bmap\b.{0,20}\b(?:to|route|way)\b"
)
# "Show me X" remains a supported navigation shorthand, but it is weaker than
# a real location phrase and loses to explicit information language.
SHOW_ENTITY_RE = re.compile(
    r"^show\s+(?:me|us)\s+(?!information\b|details\b|background\b|"
    r"the\s+(?:museum\s+)?map\b|(?:museum\s+)?map\b).+"
)

INFORMATION_COMMAND_RE = re.compile(
    r"\b(?:tell|teach)\s+(?:me|us)\b.{0,45}\b(?:about|more)\b|"
    r"\b(?:give|provide|show)\s+(?:me|us)\b.{0,35}\b"
    r"(?:information|details|background|overview|summary)\b|"
    r"\b(?:explain|describe|introduce)\b"
)
INFORMATION_WH_RE = re.compile(
    r"\b(?:who|why|when|what)\s+(?:is|are|was|were|did|does|do|has|have|had)\b"
)
INFORMATION_HOW_RE = re.compile(
    r"\bhow\s+(?:old|large|big|small|heavy|high|tall|long|wide|important|"
    r"significant|was|were|is|are|did|does|do|many|much)\b"
)
INFORMATION_FACT_RE = re.compile(
    r"\b(?:made\s+of|material|materials|history|historical|significance|"
    r"important|importance|purpose|used\s+for|meaning|symbol|symbolism|"
    r"dynasty|period|reign|fun\s+fact|facts|story|weight|height|date|year|"
    r"discovered|discovery|found|origin|provenance|constructed|construction|"
    r"temperature|excavated|excavation|creator|owner)\b"
)
INFORMATION_NOUN_RE = re.compile(r"\b(?:information|details|background|overview|summary|introduction)\b")
INFORMATION_WHICH_RE = re.compile(
    r"\bwhich\s+(?:artifact|artifacts|exhibit|exhibits|item|items|objects|"
    r"king|queen|dynasty|period)\b"
)
IMPLICIT_INFO_RE = re.compile(
    r"\b(?:tell|give|show|provide)\s+(?:me|us)\s+"
    r"(?:(?:some|more|additional)\s+)?"
    r"(?:(?:information|details|background)\s+)?"
    r"about\s+(?:this|that|it|the\s+(?:item|artifact|exhibit|object|hall))\b|"
    r"\b(?:tell\s+me\s+more|more\s+about\s+(?:this|that|it))\b|"
    r"\b(?:what|who)\s+is\s+(?:this|that|it)\b"
)
COMPARISON_RE = re.compile(r"\b(?:compare|difference\s+between|similarities|different\s+from)\b")
MULTI_CONNECTOR_RE = re.compile(r"\b(?:and\s+then|then|also|plus|and)\b")

FACILITY_TERMS = {
    "atm", "bathroom", "cafe", "cash machine", "cash point", "clinic",
    "coffee", "coffee shop", "entrance", "exit", "first aid", "gift shop",
    "gift store", "help desk", "information desk", "medical help",
    "prayer room", "pray", "place to pray", "restaurant", "food", "eat",
    "snack", "rest room", "restroom", "souvenir shop", "starbucks",
    "thirty north", "toilet", "washroom", "wc", "30 north",
}


def normalize_text(text: str) -> str:
    value = unicodedata.normalize("NFKD", (text or "").translate(APOSTROPHES))
    value = "".join(character for character in value if not unicodedata.combining(character))
    value = value.casefold()
    value = re.sub(r"\bwhere's\b", "where is", value)
    value = re.sub(r"\bwhat's\b", "what is", value)
    value = re.sub(r"\bwho's\b", "who is", value)
    value = re.sub(r"(?<=\w)'(?=s\b)", "", value)
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def _contains_facility_term(query: str) -> bool:
    padded = f" {query} "
    return any(f" {term} " in padded for term in FACILITY_TERMS)


def _confidence_from_score(score: float) -> float:
    """Calibrated rule confidence without artificial 99% values."""

    if score <= 0:
        return 0.0
    # 3.5 -> .70, 4.5 -> .77, 6 -> .87, 7.5 -> .96.
    confidence = 0.455 + (0.069 * min(score, 7.5))
    return round(min(0.96, max(0.0, confidence)), 4)


def _clarification_message(first: IntentName, second: IntentName | None, *, multi: bool) -> str:
    if multi:
        return (
            "Please choose one request at a time: ask for information, request "
            "directions, or open the museum map."
        )
    if {first, second} == {"information", "directions"}:
        return "Would you like information about the item or directions to it?"
    if {first, second} == {"directions", "map"}:
        return "Would you like directions to a destination or only the full museum map?"
    if {first, second} == {"information", "map"}:
        return "Would you like information about an item or the full museum map?"
    return "Would you like information, directions, or the museum map?"


def override_detection(
    detection: IntentDetection,
    *,
    intent: IntentName,
    confidence: float,
    signal: str,
    method: str,
) -> IntentDetection:
    """Return a resolved detection after a validated fallback decision."""

    previous = [detection.intent, *detection.alternatives]
    alternatives = tuple(candidate for candidate in previous if candidate.name != intent)
    selected = ScoredIntent(
        name=intent,
        raw_score=max(0.0, confidence * 10),
        confidence=round(max(0.0, min(1.0, confidence)), 4),
        signals=(signal,),
        method=method,
    )
    return IntentDetection(
        normalized_query=detection.normalized_query,
        intent=selected,
        alternatives=alternatives[:2],
        needs_clarification=False,
        clarification_message=None,
        clarification_reason=None,
    )


def classify_intent(transcript: str) -> IntentDetection:
    query = normalize_text(transcript)
    scores: dict[IntentName, _Accumulator] = {
        "information": _Accumulator(),
        "directions": _Accumulator(),
        "map": _Accumulator(),
    }

    def add(intent: IntentName, weight: float, signal: str) -> None:
        scores[intent].add(weight, signal)

    historical_where = bool(HISTORICAL_WHERE_RE.search(query))
    historical_when = bool(HISTORICAL_WHEN_RE.search(query))
    explicit_map = bool(MAP_ACTION_RE.search(query) or MAP_STANDALONE_RE.fullmatch(query))

    # Map-only.
    if MAP_STANDALONE_RE.fullmatch(query):
        add("map", 7.0, "standalone_map_request")
    if MAP_ACTION_RE.search(query):
        add("map", 6.5, "display_map_command")
    if MAP_CONTENT_RE.search(query):
        add("map", 6.0, "map_content_request")
    if MAP_WHERE_RE.search(query):
        add("map", 5.5, "map_location_request")
    if MAP_NOUN_RE.search(query):
        add("map", 2.0, "map_mentioned")

    # Directions.
    if DIRECTION_HOW_RE.search(query):
        add("directions", 6.5, "how_to_reach")
    if DIRECTION_COMMAND_RE.search(query):
        add("directions", 6.5, "navigation_command")
    if DIRECTION_ROUTE_RE.search(query):
        add("directions", 6.0, "route_phrase")
    if DIRECTION_LOCATION_RE.search(query):
        add("directions", 5.5, "location_detail")
    if DIRECTION_ON_MAP_RE.search(query):
        add("directions", 5.5, "destination_on_map")
    if (DIRECTION_WHERE_RE.search(query) or DIRECTION_TELL_WHERE_RE.search(query)) and not historical_where and not MAP_WHERE_RE.search(query):
        add("directions", 6.0, "where_is_destination")
    if SHOW_ENTITY_RE.search(query) and not INFORMATION_NOUN_RE.search(query):
        add("directions", 4.5, "show_entity_shorthand")

    if _contains_facility_term(query):
        if query.startswith("where "):
            add("directions", 6.0, "where_is_facility")
        if re.search(r"\b(?:i|we)\s+(?:need|want|am\s+looking\s+for|are\s+looking\s+for)\b", query):
            add("directions", 5.5, "facility_need")
        if re.search(r"\b(?:find|locate|looking\s+for|is\s+there|can\s+i\s+use|can\s+i\s+get|can\s+i\s+buy)\b", query):
            add("directions", 5.0, "facility_search")
        if query in FACILITY_TERMS or len(query.split()) <= 3:
            add("directions", 4.8, "facility_only_request")

    # Information.  Answerability is intentionally not considered here.
    if INFORMATION_COMMAND_RE.search(query):
        add("information", 6.5, "information_command")
    if INFORMATION_WH_RE.search(query):
        add("information", 5.0, "wh_information_question")
    if INFORMATION_HOW_RE.search(query):
        add("information", 5.0, "how_information_question")
    if INFORMATION_FACT_RE.search(query):
        add("information", 5.5, "museum_fact_question")
    if INFORMATION_NOUN_RE.search(query):
        add("information", 4.5, "information_noun")
    if INFORMATION_WHICH_RE.search(query):
        add("information", 5.0, "which_information_question")
    if IMPLICIT_INFO_RE.search(query):
        add("information", 6.5, "implicit_information_reference")
    if COMPARISON_RE.search(query):
        add("information", 5.5, "comparison_request")
    if historical_where:
        add("information", 7.0, "historical_where_question")
    if historical_when:
        add("information", 6.5, "historical_when_question")
    if re.search(r"\babout\b", query):
        add("information", 2.5, "about_phrase")

    # Explicit information wording overrides weak "show me" navigation.
    if scores["information"].score >= 5.0 and "show_entity_shorthand" in scores["directions"].signals:
        scores["directions"].score = max(0.0, scores["directions"].score - 3.0)
        scores["directions"].signals.remove("show_entity_shorthand")

    # A map mentioned as a route visual must not override navigation.
    if scores["directions"].score >= 5.0 and not explicit_map:
        scores["map"].score = max(0.0, scores["map"].score - 2.0)

    priority = {"information": 0, "directions": 1, "map": 2}
    ranked = sorted(
        (
            ScoredIntent(
                name=name,
                raw_score=acc.score,
                confidence=_confidence_from_score(acc.score),
                signals=tuple(acc.signals),
            )
            for name, acc in scores.items()
        ),
        key=lambda item: (-item.raw_score, priority[item.name]),
    )

    top, second = ranked[0], ranked[1]
    strong_classes = [item for item in ranked if item.raw_score >= 4.5]
    multi_intent = bool(MULTI_CONNECTOR_RE.search(query)) and len(strong_classes) >= 2
    no_evidence = top.raw_score <= 0
    low_confidence = top.confidence < settings.INTENT_CONFIDENCE_THRESHOLD
    close_competition = (
        second.raw_score >= 3.0
        and (top.confidence - second.confidence) < settings.INTENT_AMBIGUITY_MARGIN
    )

    needs = no_evidence or low_confidence or close_competition or multi_intent
    reason = None
    if multi_intent:
        reason = "multiple_intents"
    elif no_evidence:
        reason = "no_intent_evidence"
    elif low_confidence:
        reason = "low_intent_confidence"
    elif close_competition:
        reason = "ambiguous_intent"

    return IntentDetection(
        normalized_query=query,
        intent=top,
        alternatives=tuple(ranked[1:]),
        needs_clarification=needs,
        clarification_message=(
            _clarification_message(
                top.name,
                second.name if second.raw_score > 0 else None,
                multi=multi_intent,
            )
            if needs
            else None
        ),
        clarification_reason=reason,
    )
