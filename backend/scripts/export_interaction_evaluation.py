"""Export final interaction-level and aggregate evaluation artifacts.

Usage from backend/:
    python -m scripts.export_interaction_evaluation
    python -m scripts.export_interaction_evaluation --output-dir ./exports

No visitor-rating field or rating metric is exported.
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from repositories import interactions_repository
from services import interaction_service


def _json_default(value):
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _json_default(value) for key, value in row.items()})


def _distribution_rows(values: dict[str, int], label_name: str) -> list[dict]:
    return [
        {label_name: label, "count": count}
        for label, count in sorted(values.items(), key=lambda item: (-item[1], item[0]))
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="./exports")
    args = parser.parse_args()

    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    rows = [dict(row) for row in interactions_repository.export_rows()]
    # Defensive exclusion: ratings are deliberately outside product scope.
    rows = [{key: value for key, value in row.items() if key != "user_rating"} for row in rows]
    summary = interaction_service.evaluation_summary().model_dump(mode="json")
    integrity = dict(interactions_repository.get_integrity_metrics() or {})

    interaction_csv = output_dir / f"interaction_evaluation_{stamp}.csv"
    interaction_json = output_dir / f"interaction_evaluation_{stamp}.json"
    summary_json = output_dir / f"evaluation_summary_{stamp}.json"
    fallback_csv = output_dir / f"fallback_summary_{stamp}.csv"
    intent_csv = output_dir / f"intent_summary_{stamp}.csv"
    latency_csv = output_dir / f"latency_summary_{stamp}.csv"

    _write_csv(interaction_csv, rows)
    _write_csv(
        fallback_csv,
        _distribution_rows(summary.get("fallback_distribution", {}), "fallback"),
    )
    _write_csv(
        intent_csv,
        _distribution_rows(summary.get("intent_distribution", {}), "intent"),
    )
    _write_csv(
        latency_csv,
        [
            {
                "average_latency_ms": summary.get("average_latency_ms"),
                "median_latency_ms": summary.get("median_latency_ms"),
                "p95_latency_ms": summary.get("p95_latency_ms"),
            }
        ],
    )

    payload = {
        "summary": summary,
        "integrity": integrity,
        "interactions": rows,
    }
    interaction_json.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=_json_default),
        encoding="utf-8",
    )
    summary_json.write_text(
        json.dumps(
            {"summary": summary, "integrity": integrity},
            ensure_ascii=False,
            indent=2,
            default=_json_default,
        ),
        encoding="utf-8",
    )

    print(f"Exported interactions: {len(rows)}")
    for path in (
        interaction_csv,
        interaction_json,
        summary_json,
        fallback_csv,
        intent_csv,
        latency_csv,
    ):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
