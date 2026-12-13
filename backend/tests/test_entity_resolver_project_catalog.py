from __future__ import annotations

import csv
import json
from pathlib import Path

from repositories import entity_repository
from schemas.query import EntityResolutionRequest
from services import entity_resolver


BACKEND_DIR = Path(__file__).resolve().parents[1]
ITEMS_PATH = BACKEND_DIR / "data" / "museum_items" / "items.json"
NODES_PATH = BACKEND_DIR / "data" / "map_nodes" / "map_nodes.csv"


def _project_catalog_rows() -> tuple[list[dict], dict[str, dict]]:
    items = {
        item["item_id"]: item
        for item in json.loads(ITEMS_PATH.read_text(encoding="utf-8"))
    }
    rows: list[dict] = []
    with NODES_PATH.open(encoding="utf-8-sig", newline="") as handle:
        for node in csv.DictReader(handle):
            if node["can_be_destination"].strip().lower() not in {
                "true",
                "1",
                "yes",
                "t",
            }:
                continue
            item = items.get(node["item_id"])
            rows.append(
                {
                    "node_key": node["node_key"],
                    "item_id": node["item_id"] or None,
                    "label": node["label"],
                    "node_type": node["node_type"],
                    "floor": node["floor"],
                    "zone_or_hall": node["zone_or_hall"],
                    "can_be_destination": True,
                    "item_name": item["name"] if item else None,
                    "item_type": item["item_type"] if item else None,
                    "alternative_names": item["alternative_names"] if item else None,
                    "tags": item["tags"] if item else None,
                }
            )
    return rows, items


def test_all_project_item_names_and_alternative_names_resolve(monkeypatch):
    rows, items = _project_catalog_rows()
    monkeypatch.setattr(entity_repository, "list_entities", lambda: rows)

    failures: list[str] = []
    for item_id, item in items.items():
        phrases = [item["name"], *item["alternative_names"]]
        for phrase in phrases:
            result = entity_resolver.resolve_entity(
                EntityResolutionRequest(
                    transcript=f"Tell me about {phrase}.",
                    scope="information",
                )
            )
            resolved_id = result.entity.item_id if result.entity else None
            if resolved_id != item_id:
                failures.append(
                    f"{phrase!r}: expected {item_id}, got {resolved_id or result.status}"
                )

    assert not failures, "\n".join(failures)


def test_all_42_public_destination_labels_resolve(monkeypatch):
    rows, _items = _project_catalog_rows()
    monkeypatch.setattr(entity_repository, "list_entities", lambda: rows)

    failures: list[str] = []
    for row in rows:
        result = entity_resolver.resolve_entity(
            EntityResolutionRequest(
                transcript=f"Take me to {row['label']}.",
                scope="directions",
            )
        )
        resolved_key = result.entity.node_key if result.entity else None
        if resolved_key != row["node_key"]:
            failures.append(
                f"{row['label']!r}: expected {row['node_key']}, "
                f"got {resolved_key or result.status}"
            )

    assert len(rows) == 42
    assert not failures, "\n".join(failures)
