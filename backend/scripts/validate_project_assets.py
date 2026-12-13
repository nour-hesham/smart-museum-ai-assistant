"""Validate the frozen Version 2.1 project data without modifying PostgreSQL."""

from __future__ import annotations

import csv
import json
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent

ITEMS_JSON = BACKEND_DIR / "data" / "museum_items" / "items.json"
FULL_DOCUMENTS = BACKEND_DIR / "data" / "museum_items" / "full_documents"
MAP_NODES = BACKEND_DIR / "data" / "map_nodes" / "map_nodes.csv"
MAP_EDGES = BACKEND_DIR / "data" / "map_nodes" / "map_edges.csv"
ITEM_IMAGES = PROJECT_DIR / "frontend" / "public" / "item_images"
QR_ITEM_IDS = PROJECT_DIR / "qr_codes" / "item_ids.txt"

EXPECTED = {
    "museum_items": 31,
    "map_nodes": 80,
    "map_edges": 85,
    "current_locations": 31,
    "destinations": 42,
    "junctions": 38,
}

TRUE_VALUES = {"1", "true", "yes", "y"}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def parse_bool(value: str | None) -> bool:
    return str(value or "").strip().lower() in TRUE_VALUES


def main() -> None:
    errors: list[str] = []

    items = json.loads(ITEMS_JSON.read_text(encoding="utf-8"))
    nodes = read_csv(MAP_NODES)
    edges = read_csv(MAP_EDGES)
    item_ids = {item["item_id"] for item in items}
    qr_ids = {
        line.strip()
        for line in QR_ITEM_IDS.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }

    counts = {
        "museum_items": len(items),
        "map_nodes": len(nodes),
        "map_edges": len(edges),
        "current_locations": sum(
            parse_bool(row.get("can_be_current_location")) for row in nodes
        ),
        "destinations": sum(parse_bool(row.get("can_be_destination")) for row in nodes),
        "junctions": sum(row.get("node_type") == "junction" for row in nodes),
    }

    for name, expected in EXPECTED.items():
        actual = counts[name]
        if actual != expected:
            errors.append(f"{name}: expected {expected}, found {actual}")

    for item_id in sorted(item_ids):
        if not (FULL_DOCUMENTS / f"{item_id}.txt").exists():
            errors.append(f"Missing full document: {item_id}.txt")
        if not (ITEM_IMAGES / f"{item_id}.webp").exists():
            errors.append(f"Missing item image: {item_id}.webp")

    if qr_ids != item_ids:
        errors.append(
            "qr_codes/item_ids.txt does not match the 31 museum_items item_id values."
        )

    unknown_node_items = sorted(
        {
            row.get("item_id", "").strip()
            for row in nodes
            if row.get("item_id", "").strip()
            and row.get("item_id", "").strip() not in item_ids
        }
    )
    if unknown_node_items:
        errors.append(f"Map nodes reference unknown museum items: {unknown_node_items}")

    node_keys = {row["node_key"] for row in nodes}
    for edge in edges:
        source = edge.get("source_node_key") or edge.get("from_node_key")
        target = edge.get("target_node_key") or edge.get("to_node_key")
        if source not in node_keys or target not in node_keys:
            errors.append(f"Invalid edge reference: {source} -> {target}")

    print("Version 2.2 asset validation")
    print("============================")
    for name, value in counts.items():
        print(f"{name}: {value}")
    print(f"full_documents: {len(list(FULL_DOCUMENTS.glob('*.txt')))}")
    print(f"item_images: {len(list(ITEM_IMAGES.glob('*.webp')))}")
    print(f"qr_item_ids: {len(qr_ids)}")

    if errors:
        print("\nFAILED")
        for error in errors:
            print(f"- {error}")
        raise SystemExit(1)

    print("\nPASSED: frozen project data is internally consistent.")


if __name__ == "__main__":
    main()
