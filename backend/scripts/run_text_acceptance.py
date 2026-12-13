"""Run the frozen text-only intent/entity acceptance set against the live database.

This intentionally excludes microphone/ASR quality. It measures the downstream
NLU and entity-resolution application layer.

Usage from backend/:
    python -m scripts.run_text_acceptance
    python -m scripts.run_text_acceptance --output-dir ./exports
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from schemas.query import QueryPreviewRequest
from services import query_service

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = BACKEND_DIR / "data" / "evaluation" / "query_acceptance_cases.json"
SESSION_ID = UUID("00000000-0000-4000-8000-000000000099")


def _evaluate_case(case: dict) -> dict:
    response = query_service.preview_query(
        QueryPreviewRequest(
            session_id=SESSION_ID,
            transcript=case["transcript"],
            current_item_id=case.get("current_item_id"),
            current_node_key=case.get("current_node_key"),
        )
    )
    expected_intent = case["expected_intent"]
    actual_intent = response.intent.name
    intent_ok = (
        response.needs_clarification
        if expected_intent == "unclear"
        else actual_intent == expected_intent
    )

    entity = response.entity
    expected_item = case.get("expected_item_id")
    expected_node = case.get("expected_node_key")
    entity_expected = bool(expected_item or expected_node)
    entity_ok = True
    if entity_expected:
        entity_ok = bool(entity) and (
            (not expected_item or entity.item_id == expected_item)
            and (not expected_node or entity.node_key == expected_node)
        )
    clarification_ok = bool(response.needs_clarification) == bool(
        case.get("expected_clarification", False)
    )
    passed = intent_ok and entity_ok and clarification_ok
    return {
        "id": case["id"],
        "kind": case["kind"],
        "transcript": case["transcript"],
        "expected_intent": expected_intent,
        "actual_intent": actual_intent,
        "expected_item_id": expected_item,
        "actual_item_id": entity.item_id if entity else None,
        "expected_node_key": expected_node,
        "actual_node_key": entity.node_key if entity else None,
        "needs_clarification": response.needs_clarification,
        "intent_ok": intent_ok,
        "entity_ok": entity_ok,
        "clarification_ok": clarification_ok,
        "passed": passed,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET))
    parser.add_argument("--output-dir", default="./exports")
    parser.add_argument("--minimum-pass-rate", type=float, default=0.95)
    args = parser.parse_args()

    dataset = json.loads(Path(args.dataset).read_text(encoding="utf-8"))
    results = [_evaluate_case(case) for case in dataset["cases"]]
    passed = sum(result["passed"] for result in results)
    total = len(results)
    pass_rate = passed / total if total else 0.0

    kind_totals = Counter(result["kind"] for result in results)
    kind_passed = Counter(result["kind"] for result in results if result["passed"])
    by_kind = {
        kind: {
            "passed": kind_passed[kind],
            "total": count,
            "pass_rate": kind_passed[kind] / count,
        }
        for kind, count in sorted(kind_totals.items())
    }

    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    csv_path = output_dir / f"text_acceptance_{stamp}.csv"
    json_path = output_dir / f"text_acceptance_{stamp}.json"

    with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_version": dataset.get("version"),
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": pass_rate,
        "minimum_pass_rate": args.minimum_pass_rate,
        "by_kind": by_kind,
    }
    json_path.write_text(
        json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("Mission 3.9 text acceptance")
    print("============================")
    print(f"passed: {passed}/{total}")
    print(f"pass_rate: {pass_rate:.2%}")
    print(f"CSV: {csv_path}")
    print(f"JSON: {json_path}")
    return 0 if pass_rate >= args.minimum_pass_rate else 1


if __name__ == "__main__":
    raise SystemExit(main())
