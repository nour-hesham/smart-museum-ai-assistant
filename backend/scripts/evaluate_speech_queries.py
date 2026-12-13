"""Offline Mission 2.7 speech-to-entity regression.

This script evaluates deterministic deployment normalization and the database-free
entity resolver against anonymized Mission 2.6 ASR hypotheses. It does not load
neural models, touch PostgreSQL, or claim a new untouched human holdout result.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from schemas.query import EntityResolutionRequest
from services.entity_resolver import resolve_entity_from_rows
from services.intent_detector import classify_intent
from services.speech.transcript_normalizer import normalize_museum_transcript

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_ITEMS = BACKEND_DIR / "data" / "museum_items" / "items.json"
DEFAULT_NODES = BACKEND_DIR / "data" / "map_nodes" / "map_nodes.csv"


def _truthy(value: Any) -> bool:
    return str(value).strip().casefold() in {"1", "true", "yes", "y"}


def load_catalog(items_path: Path, nodes_path: Path) -> tuple[list[dict], dict[str, dict], dict[str, dict]]:
    items = json.loads(items_path.read_text(encoding="utf-8"))
    by_item = {str(item["item_id"]): item for item in items}
    rows: list[dict] = []
    with nodes_path.open(newline="", encoding="utf-8-sig") as handle:
        for node in csv.DictReader(handle):
            if not _truthy(node.get("can_be_destination")):
                continue
            item = by_item.get(str(node.get("item_id") or ""), {})
            rows.append({
                **node,
                "can_be_destination": True,
                "item_id": node.get("item_id") or None,
                "item_name": item.get("name"),
                "item_type": item.get("item_type"),
                "alternative_names": item.get("alternative_names", []),
                "tags": item.get("tags", []),
            })
    by_node = {str(row["node_key"]): row for row in rows}
    item_context = {str(row["item_id"]): row for row in rows if row.get("item_id")}
    return rows, by_node, item_context


def load_cases(path: Path) -> list[dict]:
    if path.suffix.lower() == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        return list(payload if isinstance(payload, list) else payload["cases"])
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if rows and {"condition", "policy"}.issubset(rows[0]):
        rows = [row for row in rows if row.get("condition") == "clean" and row.get("policy") == "general_baseline"]
    return rows


def _expected_intent(value: str) -> str:
    return "map" if value in {"map", "map_only"} else value


def _actual_key(response) -> str | None:
    if not response.entity:
        return None
    return response.entity.item_id or response.entity.node_key


def _entity_correct(expected: str | None, actual: str | None) -> bool:
    expected = (expected or "").strip()
    if not expected:
        return actual is None
    if not actual:
        return False
    if expected == "gift_shop":
        return actual in {"gift_shop", "node_gift_shop"}
    if expected == "rest_room":
        return "rest_room" in actual
    return actual == expected or actual == f"node_{expected}"


def evaluate(cases: list[dict], catalog: list[dict], by_node: dict[str, dict], by_item: dict[str, dict]) -> dict:
    records: list[dict] = []
    for case in cases:
        raw = str(case.get("hypothesis") or case.get("transcript") or "").strip()
        if not raw:
            continue
        normalized = normalize_museum_transcript(raw)
        expected_intent = _expected_intent(str(case.get("expected_intent") or ""))
        detection = classify_intent(normalized.transcript)
        intent_correct = detection.intent.name == expected_intent
        expected_entity = (case.get("expected_entity_id") or None)
        entity_required = expected_intent != "map" and bool(expected_entity)
        response = None
        actual_entity = None
        if entity_required:
            request = EntityResolutionRequest(
                transcript=normalized.transcript,
                scope="information" if expected_intent == "information" else "directions",
                current_item_id=(case.get("current_item_id") or None),
                current_node_key=(case.get("current_node_key") or None),
            )
            response = resolve_entity_from_rows(
                request,
                catalog,
                item_context_lookup=lambda item_id: by_item.get(item_id),
                node_context_lookup=lambda node_key: by_node.get(node_key),
                nearest_destination_lookup=lambda _start, _keys: None,
            )
            actual_entity = _actual_key(response)
        entity_correct = True if not entity_required else _entity_correct(str(expected_entity), actual_entity)
        task_success = intent_correct and entity_correct
        records.append({
            "sample_id": case.get("sample_id"),
            "speaker_id": case.get("speaker_id"),
            "accent_label": case.get("accent_label"),
            "prompt_id": case.get("prompt_id"),
            "raw_hypothesis": raw,
            "normalized_transcript": normalized.transcript,
            "normalization_corrections": list(normalized.corrections),
            "expected_intent": expected_intent,
            "predicted_intent": detection.intent.name,
            "intent_correct": intent_correct,
            "expected_entity_id": expected_entity,
            "resolved_entity_id": actual_entity,
            "entity_status": response.status if response else "not_required",
            "entity_correct": entity_correct,
            "task_success": task_success,
        })
    total = len(records)
    entity_records = [record for record in records if record["expected_entity_id"]]
    corrected = [record for record in records if record["normalization_corrections"]]
    failures = [record for record in records if not record["task_success"]]
    by_accent: dict[str, dict] = {}
    for accent in sorted({str(record["accent_label"]) for record in records}):
        subset = [record for record in records if str(record["accent_label"]) == accent]
        by_accent[accent] = {
            "samples": len(subset),
            "intent_accuracy": sum(record["intent_correct"] for record in subset) / len(subset),
            "task_success": sum(record["task_success"] for record in subset) / len(subset),
        }
    source_entity_rows = [case for case in cases if case.get("expected_entity_id")]
    source_baseline = {
        "intent_accuracy": (
            sum(_truthy(case.get("intent_correct")) for case in cases) / len(cases)
            if cases and "intent_correct" in cases[0] else None
        ),
        "entity_accuracy_entity_required": (
            sum(_truthy(case.get("entity_correct")) for case in source_entity_rows) / len(source_entity_rows)
            if source_entity_rows and "entity_correct" in source_entity_rows[0] else None
        ),
        "task_success_overall": (
            sum(_truthy(case.get("speech_task_success_proxy")) for case in cases) / len(cases)
            if cases and "speech_task_success_proxy" in cases[0] else None
        ),
    }
    return {
        "schema_version": "1.0",
        "description": "Deployment regression on Mission 2.6 clean general-ASR hypotheses; not a new untouched holdout result.",
        "samples": total,
        "source_mission_2_6_baseline": source_baseline,
        "intent_accuracy": sum(record["intent_correct"] for record in records) / total if total else 0.0,
        "entity_required_samples": len(entity_records),
        "entity_accuracy": sum(record["entity_correct"] for record in entity_records) / len(entity_records) if entity_records else 0.0,
        "task_success": sum(record["task_success"] for record in records) / total if total else 0.0,
        "normalized_samples": len(corrected),
        "failures": len(failures),
        "by_accent": by_accent,
        "failure_records": failures,
        "records": records,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=Path, required=True, help="Mission 2.6 CSV or packaged JSON cases")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--items", type=Path, default=DEFAULT_ITEMS)
    parser.add_argument("--nodes", type=Path, default=DEFAULT_NODES)
    args = parser.parse_args()
    catalog, by_node, by_item = load_catalog(args.items, args.nodes)
    result = evaluate(load_cases(args.cases), catalog, by_node, by_item)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key not in {"records", "failure_records"}}, indent=2))
    print(f"Report: {args.output}")
    return 0 if result["samples"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
