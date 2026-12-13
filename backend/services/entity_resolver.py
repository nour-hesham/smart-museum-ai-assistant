"""Deterministic museum entity resolver.

Resolution order:
1. Canonical museum-item or destination names.
2. Database alternative names.
3. Curated tourist aliases for navigation-only destinations and common speech.
4. Safe, distinctive database tags.
5. Fuzzy name/alias matching.
6. Last viewed information-item context.
7. Current navigation-location context.
8. Clarification.

No LLM, embeddings, or external service is used in this mission.
"""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
import re
import unicodedata
from typing import Callable, Iterable, Literal

from config import settings
from repositories import entity_repository
from schemas.query import (
    EntityCandidate,
    EntityResolutionRequest,
    EntityResolutionResponse,
    ResolvedEntity,
)


ResolutionScope = Literal["information", "directions", "any"]

# Tourist language that is not represented by museum_items alternative_names.
# Values are stable node_key/item_id identifiers, never display labels.
CURATED_ALIASES: dict[str, tuple[str, ...]] = {
    "node_atm": (
        "atm",
        "cash machine",
        "cash point",
        "cashpoint",
        "bank machine",
        "cash withdrawal",
        "cash",
    ),
    "node_clinic": (
        "clinic",
        "medical clinic",
        "medical help",
        "first aid",
        "first aid room",
        "doctor",
        "medical assistance",
        "feeling sick",
    ),
    "node_entrance": (
        "entrance",
        "museum entrance",
        "main entrance",
        "exit",
        "museum exit",
        "way out",
    ),
    "node_gift_shop": (
        "gift shop",
        "gift store",
        "museum shop",
        "souvenir shop",
        "souvenir store",
        "souvenirs",
    ),
    "node_information_desk": (
        "information desk",
        "info desk",
        "visitor information",
        "help desk",
        "information counter",
    ),
    "node_prayer_room": (
        "prayer room",
        "prayer area",
        "place to pray",
        "place for prayer",
        "pray",
        "musalla",
    ),
    "node_rest_room_facilities": (
        "rest room",
        "restroom",
        "bathroom",
        "toilet",
        "washroom",
        "wc",
        "facilities restroom",
        "facilities bathroom",
    ),
    "node_rest_room_greek_roman_hall": (
        "rest room",
        "restroom",
        "bathroom",
        "toilet",
        "washroom",
        "wc",
        "greek roman hall restroom",
        "greek roman restroom",
    ),
    "node_rest_room_king_khufus_boat_museum": (
        "rest room",
        "restroom",
        "bathroom",
        "toilet",
        "washroom",
        "wc",
        "khufu boat museum restroom",
        "khufu restroom",
    ),
    "node_starbucks": (
        "starbucks",
        "starbucks cafe",
        "coffee",
        "coffee shop",
        "cafe",
        "food",
        "restaurant",
        "eat",
        "snack",
        "drinks",
    ),
    "node_thirty_north": (
        "30 north",
        "thirty north",
        "30 north cafe",
        "coffee",
        "coffee shop",
        "cafe",
        "food",
        "restaurant",
        "eat",
        "snack",
        "drinks",
    ),
    "tuts_golden_burial_mask": (
        "king tut mask",
        "king toot mask",
        "tut mask",
        "tuts mask",
        "toot mask",
        "toots mask",
        "tut golden mask",
        "tuts golden mask",
        "toot golden mask",
        "toots golden mask",
        "toots golden burial mask",
        "tutes golden burial mask",
        "toots goldenberry and musk",
        "tarts golden burial mass",
        "terts golden burial mass",
        "tut golden burial mass",
        "golden burial mass",
        "gold face mask",
        "golden face mask",
        "golden burial mask",
        "death mask of tutankhamun",
    ),
    "tuts_dagger": (
        "tut dagger",
        "tuts dagger",
        "toot dagger",
        "toots dagger",
        "tutes dagger",
        "king tut dagger",
        "tutankhamun dagger",
    ),
    "tuts_coffins": (
        "tut coffins",
        "tuts coffins",
        "toot coffins",
        "toots coffins",
        "king tut coffins",
        "tutankhamun coffins",
    ),
    "tuts_burial_chamber": (
        "tut burial chamber",
        "tuts burial chamber",
        "toot burial chamber",
        "toots burial chamber",
        "king tut burial chamber",
        "tutankhamun burial chamber",
    ),
    "tuts_mummy_bands": (
        "tut mummy bands",
        "tuts mummy bands",
        "toot mummy bands",
        "toots mummy bands",
        "king tut mummy bands",
        "tutankhamun mummy bands",
    ),
    "golden_finger_toe_stalls_sandals": (
        "tut golden finger and toe stalls",
        "golden finger and toe stalls",
        "golden finger toe stalls and sandals",
        "tut golden sandals",
        "king tut golden sandals",
    ),
    "golden_throne": (
        "king tut throne",
        "tut throne",
        "tuts throne",
    ),
    "tutankhamun_galleries": (
        "king tut gallery",
        "king tut galleries",
        "tut gallery",
        "tut galleries",
        "tutankhamun gallery",
        "tutankhamen galleries",
        "tanghamun gatheries",
        "student common galleries",
        "two tanks and one galley",
    ),
    "pyramids_panorama": (
        "pyramids view",
        "pyramid view",
        "panorama of the pyramids",
        "pyramids viewing area",
    ),
    "ramesses_ii": (
        "ramesses statue",
        "ramses statue",
        "ramesses the second",
        "ramses the second",
        "rameses the second",
        "romceus the second",
        "remassus ii",
        "remesias ii",
    ),
    "arsinoe_ii": (
        "arsinoe two",
        "arsinoe the second",
        "arishna the second",
        "arisno the second",
        "arsenio ii",
        "asino ii",
        "asuno ii",
        "arsenault ii",
        "asinoh ii",
        "erisno ii",
    ),
    "column_of_king_ptolemy_ix": (
        "ptolemy nine column",
        "ptolemy the ninth column",
        "column of ptolemy nine",
    ),
    "sphinx_of_king_amenemhat_iii": (
        "amenemhat three sphinx",
        "amenemhat the third sphinx",
    ),
    "doorway_of_king_amenemhat_i": (
        "amenemhat one doorway",
        "amenemhat the first doorway",
    ),
    "king_thutmose_iii": (
        "thutmose three",
        "thutmose the third",
    ),
    "grand_stairs": (
        "grand stair",
        "grand steers",
        "grands desk",
    ),
    "burial_chamber_of_pepynefer": (
        "burial chamber of bibi nefer",
        "period chamber of pabinefer",
        "burial chamber of pepinefer",
        "burial chamber of pepinifer",
        "burial chamber of pepinephyr",
        "burial chamber of papinepha",
        "burial chamber of papinephare",
        "burial chamber of pippinifer",
        "burial chamber of pepinapur",
        "periodic chamber of pippin if you hear",
    ),
    "statue_of_goddess_sekhmet": (
        "statue of god sichmet",
        "statue of goddess sichmet",
    ),
    "king_khufus_boat": (
        "king khufus word",
    ),
}

# Generic aliases shared by repeated facility destinations may be disambiguated
# by the visitor's current location using the existing precomputed paths.
NEAREST_LOCATION_TERMS = {
    "rest room",
    "restroom",
    "bathroom",
    "toilet",
    "washroom",
    "wc",
    "nearest rest room",
    "nearest restroom",
    "nearest bathroom",
    "nearest toilet",
}

# Generic terms should never become direct single-tag matches.
GENERIC_SINGLE_TAGS = {
    "ancient",
    "artifact",
    "art",
    "boat",
    "cafe",
    "coffin",
    "egypt",
    "egyptian",
    "facilities",
    "first",
    "floor",
    "gold",
    "greek",
    "hall",
    "king",
    "museum",
    "new",
    "north",
    "period",
    "roman",
    "royal",
    "second",
    "stairs",
    "statue",
    "stone",
    "tutankhamun",
}

IMPLICIT_REFERENCE_PATTERNS = (
    re.compile(r"\b(this|that)\s+(item|artifact|exhibit|object|hall|place|one)\b"),
    re.compile(r"\bwho\s+is\s+(this|that|it)\b"),
    re.compile(r"\bwhat\s+is\s+(this|that|it)\b"),
    re.compile(
        r"\b(?:tell|give|show|provide)\s+(?:me|us)\s+"
        r"(?:(?:some|more|additional)\s+)?"
        r"(?:(?:information|details|background)\s+)?"
        r"about\s+(?:this|that|it)"
        r"(?:\s+(?:item|artifact|exhibit|object|hall|place|one))?\b"
    ),
    re.compile(
        r"\b(?:some|more|additional)\s+(?:information|details|background)"
        r"\s+about\s+(?:this|that|it)"
        r"(?:\s+(?:item|artifact|exhibit|object|hall|place|one))?\b"
    ),
    re.compile(r"\bmore\s+about\s+(this|that|it)\b"),
    re.compile(r"\b(this|that)\s+one\b"),
    re.compile(r"\b(?:tell|give|show|provide)\s+(?:me|us)\s+more\s+(?:information\s+)?about\s+the\s+(?:item|artifact|exhibit|object|hall)\b"),
    re.compile(r"\b(?:tell|give|show|provide)\s+(?:me|us)\s+(?:information|details|background)\s+about\s+the\s+(?:item|artifact|exhibit|object|hall)\b"),
    re.compile(r"\b(?:it|the\s+(?:item|artifact|exhibit|object|hall))\b"),
    re.compile(r"\bcurrent\s+(item|artifact|exhibit|object|hall|location)\b"),
    re.compile(r"\bwhere\s+am\s+i\b"),
    re.compile(r"\bwhat\s+is\s+here\b"),
)

SOURCE_BASE_SCORE = {
    "canonical_name": 1.00,
    "node_label": 0.995,
    "alternative_name": 0.985,
    "curated_alias": 0.975,
    "item_id": 0.955,
    "distinctive_tag": 0.925,
}


@dataclass(frozen=True)
class Alias:
    text: str
    normalized: str
    source: str


@dataclass
class CatalogEntity:
    node_key: str | None
    item_id: str | None
    label: str
    entity_type: str
    aliases: list[Alias]


@dataclass
class Match:
    entity: CatalogEntity
    score: float
    alias: Alias
    fuzzy: bool = False


def normalize_text(value: str) -> str:
    """Normalize names, possessives, common ASR variants, and royal numerals."""

    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(character for character in value if not unicodedata.combining(character))
    value = value.replace("&", " and ")
    value = value.replace("’", "'").replace("‘", "'").replace("`", "'")
    value = re.sub(r"\bwhere's\b", "where is", value, flags=re.IGNORECASE)
    value = re.sub(r"\bwhat's\b", "what is", value, flags=re.IGNORECASE)
    value = re.sub(r"\bwho's\b", "who is", value, flags=re.IGNORECASE)
    value = re.sub(r"(?<=\w)'(?=s\b)", "", value, flags=re.IGNORECASE)
    value = re.sub(r"[^a-zA-Z0-9]+", " ", value.lower())
    value = " ".join(value.split())

    # Spoken royal numerals are normalized only beside the relevant names.
    replacements = (
        (r"\b(ramesses|ramses|rameses|arsinoe)\s+(?:the\s+)?(?:second|two|2)\b", r"\1 ii"),
        (r"\b(ptolemy)\s+(?:the\s+)?(?:ninth|nine|9)\b", r"\1 ix"),
        (r"\b(amenemhat)\s+(?:the\s+)?(?:third|three|3)\b", r"\1 iii"),
        (r"\b(amenemhat)\s+(?:the\s+)?(?:first|one|1)\b", r"\1 i"),
        (r"\b(thutmose)\s+(?:the\s+)?(?:third|three|3)\b", r"\1 iii"),
    )
    for pattern, replacement in replacements:
        value = re.sub(pattern, replacement, value)
    return " ".join(value.split())


def _as_string_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(entry) for entry in value if str(entry).strip()]
    if isinstance(value, tuple):
        return [str(entry) for entry in value if str(entry).strip()]
    return []


def _entity_type(row: dict) -> str:
    if row.get("item_type") in {"artifact", "hall"}:
        return row["item_type"]
    return "facility" if row.get("node_type") == "facility" else str(row.get("node_type"))


def _entity_key(row: dict) -> str:
    return str(row.get("item_id") or row.get("node_key") or "")


def _build_catalog(rows: Iterable[dict]) -> list[CatalogEntity]:
    materialized = [dict(row) for row in rows]

    # Count normalized tags across entities so a one-word tag is accepted only
    # when it identifies one entity and is not a generic museum word. Also
    # prevent a hall's related-item tags (for example "Gift Shop" or
    # "Alexander the Great") from impersonating the actual destination/item.
    tag_owners: dict[str, set[str]] = {}
    strong_alias_owners: dict[str, set[str]] = {}
    for row in materialized:
        owner = _entity_key(row)
        strong_values = [
            row.get("item_name"),
            row.get("label"),
            str(row.get("item_id") or "").replace("_", " "),
            *_as_string_list(row.get("alternative_names")),
        ]
        for lookup_key in filter(None, (row.get("item_id"), row.get("node_key"))):
            strong_values.extend(CURATED_ALIASES.get(str(lookup_key), ()))
        for raw_value in strong_values:
            normalized = normalize_text(str(raw_value or ""))
            if normalized:
                strong_alias_owners.setdefault(normalized, set()).add(owner)

        for raw_tag in _as_string_list(row.get("tags")):
            normalized = normalize_text(raw_tag)
            if normalized:
                tag_owners.setdefault(normalized, set()).add(owner)

    catalog: list[CatalogEntity] = []
    for row in materialized:
        label = str(row.get("item_name") or row.get("label") or "").strip()
        if not label:
            continue

        aliases: list[Alias] = []
        seen: set[tuple[str, str]] = set()

        def add_alias(raw_text: str | None, source: str) -> None:
            if not raw_text:
                return
            normalized = normalize_text(str(raw_text))
            marker = (normalized, source)
            if not normalized or marker in seen:
                return
            seen.add(marker)
            aliases.append(Alias(str(raw_text), normalized, source))

        add_alias(row.get("item_name"), "canonical_name")
        add_alias(row.get("label"), "node_label")
        add_alias(str(row.get("item_id") or "").replace("_", " "), "item_id")

        for alternative_name in _as_string_list(row.get("alternative_names")):
            add_alias(alternative_name, "alternative_name")

        for lookup_key in filter(None, (row.get("item_id"), row.get("node_key"))):
            for curated_alias in CURATED_ALIASES.get(str(lookup_key), ()):
                add_alias(curated_alias, "curated_alias")

        owner = _entity_key(row)
        for raw_tag in _as_string_list(row.get("tags")):
            normalized_tag = normalize_text(raw_tag)
            token_count = len(normalized_tag.split())
            unique_owner = len(tag_owners.get(normalized_tag, set())) == 1
            strong_owners = strong_alias_owners.get(normalized_tag, set())
            points_to_other_entity = bool(strong_owners - {owner})
            if not points_to_other_entity and (
                token_count >= 2
                or (
                    unique_owner
                    and len(normalized_tag) >= 5
                    and normalized_tag not in GENERIC_SINGLE_TAGS
                )
            ):
                add_alias(raw_tag, "distinctive_tag")

        catalog.append(
            CatalogEntity(
                node_key=row.get("node_key"),
                item_id=row.get("item_id"),
                label=label,
                entity_type=_entity_type(row),
                aliases=aliases,
            )
        )

    return catalog


def _scope_allows(entity: CatalogEntity, scope: ResolutionScope) -> bool:
    if scope == "information":
        return entity.entity_type in {"artifact", "hall"} and bool(entity.item_id)
    if scope == "directions":
        return bool(entity.node_key)
    return True



ENTITY_FRAME_PATTERNS = (
    re.compile(
        r"^(?:please\s+)?(?:tell|teach|give|provide|show)\s+(?:me|us)\s+"
        r"(?:(?:some|more|additional)\s+)?"
        r"(?:(?:information|details|background|an\s+overview|a\s+summary)\s+)?"
        r"(?:about|on|for)?\s*(?P<entity>.+)$"
    ),
    re.compile(r"^(?:please\s+)?(?:explain|describe|introduce)\s+(?P<entity>.+)$"),
    re.compile(r"^(?:please\s+)?(?:where\s+(?:is|are)|locate|find)\s+(?P<entity>.+)$"),
    re.compile(
        r"^(?:please\s+)?(?:take|guide|direct|lead|navigate)\s+(?:me|us)"
        r"(?:\s+to)?\s+(?P<entity>.+)$"
    ),
    re.compile(r"^(?:please\s+)?(?:directions?|route|path|way)\s+(?:to|for)\s+(?P<entity>.+)$"),
    re.compile(r"^(?:what|who)\s+(?:is|was|are|were)\s+(?P<entity>.+)$"),
)

ENTITY_TRAILING_NOISE_RE = re.compile(
    r"\b(?:please|for\s+me|right\s+now|in\s+the\s+museum)\s*$"
)
GENERIC_ENTITY_WORDS = {
    "the", "this", "that", "it", "item", "artifact", "exhibit", "object",
    "hall", "place", "one", "museum", "information", "details", "background",
}


def extract_entity_phrases(normalized_query: str) -> list[str]:
    """Return focused entity spans before fuzzy matching the complete query."""

    phrases: list[str] = []
    for pattern in ENTITY_FRAME_PATTERNS:
        match = pattern.search(normalized_query)
        if not match:
            continue
        phrase = ENTITY_TRAILING_NOISE_RE.sub("", match.group("entity")).strip()
        phrase = re.sub(r"^(?:the\s+)?(?:item|artifact|exhibit|object|hall)\s+(?:called|named)\s+", "", phrase)
        phrase = re.sub(r"^(?:the\s+)", "", phrase)
        if phrase and phrase not in phrases:
            phrases.append(phrase)

    # Historical questions often place the entity in the middle. Preserve the
    # whole query as a fallback, but also keep noun phrases around known royal
    # name starters so fuzzy windows do not absorb the entire sentence.
    royal = re.search(
        r"\b(?:alexander|arsinoe|ramesses|ramses|rameses|ptolemy|amenemhat|"
        r"thutmose|tutankhamun|tut|khufu|hadrian|sekhmet|khety|pepynefer)"
        r"(?:\s+[a-z0-9]+){0,6}",
        normalized_query,
    )
    if royal:
        phrase = royal.group(0).strip()
        if phrase not in phrases:
            phrases.append(phrase)

    return phrases


def _meaningful_shared_token(left: str, right: str) -> bool:
    left_tokens = {token for token in left.split() if token not in GENERIC_ENTITY_WORDS}
    right_tokens = {token for token in right.split() if token not in GENERIC_ENTITY_WORDS}
    return bool(left_tokens & right_tokens)

def _contains_phrase(query: str, alias: str) -> bool:
    return f" {alias} " in f" {query} "


def _best_fuzzy_score(query: str, alias: str) -> float:
    query_tokens = query.split()
    alias_tokens = alias.split()
    if not query_tokens or not alias_tokens:
        return 0.0

    target_length = len(alias_tokens)
    candidate_windows: list[str] = []
    for length in {max(1, target_length - 1), target_length, target_length + 1}:
        if length > len(query_tokens):
            continue
        for start in range(0, len(query_tokens) - length + 1):
            candidate_windows.append(" ".join(query_tokens[start : start + length]))

    if not candidate_windows:
        candidate_windows = [query]

    alias_token_set = set(alias_tokens)
    best = 0.0
    for window in candidate_windows:
        sequence_ratio = SequenceMatcher(None, window, alias).ratio()
        window_tokens = set(window.split())
        overlap = len(window_tokens & alias_token_set)
        token_ratio = (2 * overlap) / max(1, len(window_tokens) + len(alias_token_set))
        score = (0.72 * sequence_ratio) + (0.28 * token_ratio)
        best = max(best, score)
    return best


def _query_variants(normalized_query: str) -> list[str]:
    focused = extract_entity_phrases(normalized_query)
    variants = [*focused, normalized_query]
    unique: list[str] = []
    for value in variants:
        if value and value not in unique:
            unique.append(value)
    return unique


def _collect_explicit_matches(
    normalized_query: str,
    catalog: list[CatalogEntity],
    scope: ResolutionScope,
) -> list[Match]:
    matches: list[Match] = []
    variants = _query_variants(normalized_query)
    for entity in catalog:
        if not _scope_allows(entity, scope):
            continue
        for alias in entity.aliases:
            if not any(_contains_phrase(variant, alias.normalized) for variant in variants):
                continue
            base = SOURCE_BASE_SCORE[alias.source]
            specificity_bonus = min(0.18, len(alias.normalized.split()) * 0.03)
            matches.append(
                Match(
                    entity=entity,
                    score=base + specificity_bonus,
                    alias=alias,
                )
            )
    return matches


def _collect_fuzzy_matches(
    normalized_query: str,
    catalog: list[CatalogEntity],
    scope: ResolutionScope,
) -> list[Match]:
    matches: list[Match] = []
    variants = _query_variants(normalized_query)
    focused_variants = extract_entity_phrases(normalized_query) or variants

    for entity in catalog:
        if not _scope_allows(entity, scope):
            continue
        best_match: Match | None = None
        for alias in entity.aliases:
            if alias.source == "distinctive_tag":
                continue

            best_score = 0.0
            for variant in focused_variants:
                score = _best_fuzzy_score(variant, alias.normalized)
                alias_tokens = alias.normalized.split()

                # Prevent accidental matches such as "Duggars" -> "Dagger".
                # Multi-word names need a meaningful shared token unless the
                # complete phrase is extremely close. Single-word aliases need
                # a very high edit similarity.
                if len(alias_tokens) == 1:
                    direct_ratio = SequenceMatcher(None, variant, alias.normalized).ratio()
                    if direct_ratio < 0.88:
                        score = 0.0
                elif not _meaningful_shared_token(variant, alias.normalized) and score < 0.90:
                    score = 0.0

                best_score = max(best_score, score)

            if len(alias.normalized) <= 4:
                best_score -= 0.05
            best_score *= SOURCE_BASE_SCORE[alias.source]
            candidate = Match(entity=entity, score=max(0.0, best_score), alias=alias, fuzzy=True)
            if best_match is None or candidate.score > best_match.score:
                best_match = candidate
        if best_match:
            matches.append(best_match)
    return matches


def _resolution_method_for_match(match: Match) -> str:
    if match.fuzzy:
        return "fuzzy_name"
    return {
        "canonical_name": "exact_name",
        "node_label": "exact_name",
        "alternative_name": "alternative_name",
        "curated_alias": "phonetic_alias",
        "item_id": "item_id",
        "distinctive_tag": "distinctive_tag",
    }.get(match.alias.source, "explicit")

def _deduplicate_matches(matches: list[Match]) -> list[Match]:
    best_by_key: dict[str, Match] = {}
    for match in matches:
        key = match.entity.item_id or match.entity.node_key or match.entity.label
        current = best_by_key.get(key)
        if current is None or match.score > current.score:
            best_by_key[key] = match
    return sorted(
        best_by_key.values(),
        key=lambda match: (-match.score, match.entity.label.casefold()),
    )


def _to_resolved_entity(match: Match, method: str) -> ResolvedEntity:
    return ResolvedEntity(
        entity_type=match.entity.entity_type,
        item_id=match.entity.item_id,
        node_key=match.entity.node_key,
        label=match.entity.label,
        resolution_method=method,
        confidence=round(max(0.0, min(1.0, match.score)), 4),
        matched_text=match.alias.text,
        matched_source=match.alias.source,
    )


def _to_candidate(match: Match) -> EntityCandidate:
    return EntityCandidate(
        entity_type=match.entity.entity_type,
        item_id=match.entity.item_id,
        node_key=match.entity.node_key,
        label=match.entity.label,
        confidence=round(max(0.0, min(1.0, match.score)), 4),
        matched_text=match.alias.text,
        matched_source=match.alias.source,
    )


def _context_entity_from_row(row: dict | None) -> CatalogEntity | None:
    if not row:
        return None
    catalog = _build_catalog([row])
    return catalog[0] if catalog else None


def has_implicit_reference(normalized_query: str) -> bool:
    return any(pattern.search(normalized_query) for pattern in IMPLICIT_REFERENCE_PATTERNS)


def _implicit_reference(normalized_query: str) -> bool:
    return has_implicit_reference(normalized_query)


def _clarification_message(scope: ResolutionScope, candidates: list[Match]) -> str:
    if candidates:
        names = [candidate.entity.label for candidate in candidates[:3]]
        if len(names) == 2:
            options = f"{names[0]} or {names[1]}"
        else:
            options = ", ".join(names[:-1]) + f", or {names[-1]}"
        return f"Which destination do you mean: {options}?"
    if scope == "information":
        return "Which museum artifact or hall do you mean?"
    if scope == "directions":
        return "Which museum destination do you mean?"
    return "Which museum item or destination do you mean?"


def _try_nearest_repeated_facility(
    normalized_query: str,
    current_node_key: str | None,
    top_matches: list[Match],
    nearest_destination_lookup: Callable[[str, list[str]], dict | None],
) -> Match | None:
    if not current_node_key or not top_matches:
        return None

    matched_term = top_matches[0].alias.normalized
    if matched_term not in NEAREST_LOCATION_TERMS:
        return None

    node_keys = [
        match.entity.node_key
        for match in top_matches
        if match.entity.node_key
        and match.alias.normalized == matched_term
        and match.entity.entity_type == "facility"
    ]
    if len(node_keys) < 2:
        return None

    nearest = nearest_destination_lookup(current_node_key, node_keys)
    if not nearest:
        return None

    nearest_key = nearest["to_node_key"]
    for match in top_matches:
        if match.entity.node_key == nearest_key:
            return Match(
                entity=match.entity,
                score=max(match.score, 0.99),
                alias=match.alias,
                fuzzy=match.fuzzy,
            )
    return None


def resolve_entity_from_rows(
    request: EntityResolutionRequest,
    rows: Iterable[dict],
    *,
    item_context_lookup: Callable[[str], dict | None] | None = None,
    node_context_lookup: Callable[[str], dict | None] | None = None,
    nearest_destination_lookup: Callable[[str, list[str]], dict | None] | None = None,
) -> EntityResolutionResponse:
    """Resolve against an explicit catalog.

    Optional lookup callbacks make the resolver deterministic and database-free
    for deployment regression tests while preserving the live repository
    behavior by default.
    """

    item_context_lookup = item_context_lookup or entity_repository.get_item_context
    node_context_lookup = node_context_lookup or entity_repository.get_node_context
    nearest_destination_lookup = (
        nearest_destination_lookup or entity_repository.get_nearest_destination
    )

    normalized_query = normalize_text(request.transcript)
    catalog = _build_catalog(rows)

    explicit_matches = _deduplicate_matches(
        _collect_explicit_matches(normalized_query, catalog, request.scope)
    )

    if explicit_matches:
        top_score = explicit_matches[0].score
        contenders = [
            match
            for match in explicit_matches
            if top_score - match.score <= settings.ENTITY_AMBIGUITY_MARGIN
        ]

        # A longer exact alias may legitimately contain another entity's
        # shorter name, for example "Graeco-Roman Art Hall" versus
        # "Graeco-Roman Art". Prefer the uniquely most-specific phrase;
        # equal aliases such as "coffee" and "restroom" remain ambiguous.
        if len(contenders) > 1:
            top_length = len(contenders[0].alias.normalized.split())
            next_lengths = [
                len(match.alias.normalized.split())
                for match in contenders[1:]
            ]
            if top_length > max(next_lengths, default=0):
                contenders = [contenders[0]]

        nearest = _try_nearest_repeated_facility(
            normalized_query,
            request.current_node_key,
            contenders,
            nearest_destination_lookup,
        )
        if nearest:
            return EntityResolutionResponse(
                status="resolved",
                entity=_to_resolved_entity(nearest, "nearest_destination"),
                candidates=[],
                needs_clarification=False,
                clarification_message=None,
                normalized_query=normalized_query,
            )

        if len(contenders) == 1:
            return EntityResolutionResponse(
                status="resolved",
                entity=_to_resolved_entity(contenders[0], _resolution_method_for_match(contenders[0])),
                candidates=[],
                needs_clarification=False,
                clarification_message=None,
                normalized_query=normalized_query,
            )

        return EntityResolutionResponse(
            status="clarification",
            entity=None,
            candidates=[_to_candidate(match) for match in contenders[:5]],
            needs_clarification=True,
            clarification_message=_clarification_message(request.scope, contenders),
            normalized_query=normalized_query,
        )

    fuzzy_matches = _deduplicate_matches(
        _collect_fuzzy_matches(normalized_query, catalog, request.scope)
    )
    qualified_fuzzy = [
        match
        for match in fuzzy_matches
        if match.score >= settings.ENTITY_FUZZY_THRESHOLD
    ]
    if qualified_fuzzy:
        top_score = qualified_fuzzy[0].score
        contenders = [
            match
            for match in qualified_fuzzy
            if top_score - match.score <= settings.ENTITY_AMBIGUITY_MARGIN
        ]
        if len(contenders) == 1:
            return EntityResolutionResponse(
                status="resolved",
                entity=_to_resolved_entity(contenders[0], "fuzzy_name"),
                candidates=[],
                needs_clarification=False,
                clarification_message=None,
                normalized_query=normalized_query,
            )
        return EntityResolutionResponse(
            status="clarification",
            entity=None,
            candidates=[_to_candidate(match) for match in contenders[:5]],
            needs_clarification=True,
            clarification_message=_clarification_message(request.scope, contenders),
            normalized_query=normalized_query,
        )

    if _implicit_reference(normalized_query):
        if request.current_item_id:
            content_context = _context_entity_from_row(
                item_context_lookup(request.current_item_id)
            )
            if content_context and _scope_allows(content_context, request.scope):
                context_match = Match(
                    entity=content_context,
                    score=0.96,
                    alias=Alias(
                        text=request.current_item_id,
                        normalized=normalize_text(request.current_item_id),
                        source="item_id",
                    ),
                )
                return EntityResolutionResponse(
                    status="resolved",
                    entity=_to_resolved_entity(context_match, "content_context"),
                    candidates=[],
                    needs_clarification=False,
                    clarification_message=None,
                    normalized_query=normalized_query,
                )

        if request.current_node_key:
            location_context = _context_entity_from_row(
                node_context_lookup(request.current_node_key)
            )
            if location_context and _scope_allows(location_context, request.scope):
                context_match = Match(
                    entity=location_context,
                    score=0.92,
                    alias=Alias(
                        text=request.current_node_key,
                        normalized=normalize_text(request.current_node_key),
                        source="node_label",
                    ),
                )
                return EntityResolutionResponse(
                    status="resolved",
                    entity=_to_resolved_entity(
                        context_match,
                        "current_location_context",
                    ),
                    candidates=[],
                    needs_clarification=False,
                    clarification_message=None,
                    normalized_query=normalized_query,
                )

    suggestion_matches = [
        match
        for match in fuzzy_matches
        if match.score >= max(0.60, settings.ENTITY_FUZZY_THRESHOLD - 0.12)
    ][:3]
    return EntityResolutionResponse(
        status="clarification",
        entity=None,
        candidates=[_to_candidate(match) for match in suggestion_matches],
        needs_clarification=True,
        clarification_message=_clarification_message(
            request.scope,
            suggestion_matches,
        ),
        normalized_query=normalized_query,
    )


def resolve_entity(request: EntityResolutionRequest) -> EntityResolutionResponse:
    """Resolve against the live database-backed public museum catalog."""
    return resolve_entity_from_rows(request, entity_repository.list_entities())
