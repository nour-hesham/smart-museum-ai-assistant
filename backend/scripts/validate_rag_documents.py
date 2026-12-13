"""Validate the frozen museum documents used by controlled RAG.

This script is read-only. It does not connect to PostgreSQL and never modifies
museum data. It verifies the local source copies before deployment.
"""

from __future__ import annotations

import json
from pathlib import Path

from config import settings


BACKEND_DIR = Path(__file__).resolve().parents[1]
ITEMS_PATH = BACKEND_DIR / "data" / "museum_items" / "items.json"
DOCUMENTS_DIR = BACKEND_DIR / "data" / "museum_items" / "full_documents"


def main() -> int:
    items = json.loads(ITEMS_PATH.read_text(encoding="utf-8"))
    errors: list[str] = []
    sizes: list[int] = []

    for item in items:
        item_id = item["item_id"]
        path = DOCUMENTS_DIR / f"{item_id}.txt"
        if not path.exists():
            errors.append(f"missing document: {item_id}")
            continue
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            errors.append(f"empty document: {item_id}")
            continue
        sizes.append(len(text))
        if len(text) > settings.RAG_MAX_DOCUMENT_CHARS:
            errors.append(
                f"document too large: {item_id} ({len(text)} > "
                f"{settings.RAG_MAX_DOCUMENT_CHARS})"
            )

    print("Controlled RAG document validation")
    print("==================================")
    print(f"museum_items: {len(items)}")
    print(f"documents_found: {len(sizes)}")
    print(f"maximum_document_characters: {max(sizes, default=0)}")
    print(f"configured_limit: {settings.RAG_MAX_DOCUMENT_CHARS}")

    if errors:
        print("\nFAILED")
        for error in errors:
            print(f"- {error}")
        return 1

    print("\nPASSED: all museum documents are present and within the RAG limit.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
