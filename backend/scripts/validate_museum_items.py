import os
import json
import re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ITEMS_JSON_PATH = os.path.join(
    BASE_DIR,
    "data",
    "museum_items",
    "items.json"
)

FULL_DOCS_DIR = os.path.join(
    BASE_DIR,
    "data",
    "museum_items",
    "full_documents"
)

REQUIRED_FIELDS = [
    "item_id",
    "name",
    "alternative_names",
    "item_type",
    "category",
    "floor",
    "hall",
    "map_location",
    "position_on_map",
    "image_url",
    "thumbnail_url",
    "qr_basic_info",
    "full_document",
    "tags",
    "related_items",
]

ALLOWED_ITEM_TYPES = {"artifact", "hall"}

BAD_FULL_DOC_MARKERS = [
    "FINAL DATABASE TEMPLATE FILLED WITH ITEM DATA",
    '"id": null',
    '"item_id":',
    "<PARSED TEXT FOR PAGE",
]


def main():
    errors = []
    warnings = []

    with open(ITEMS_JSON_PATH, "r", encoding="utf-8") as f:
        items = json.load(f)

    if not isinstance(items, list):
        errors.append("items.json must be a JSON array/list.")

    item_ids = [item.get("item_id") for item in items]
    unique_item_ids = set(item_ids)

    if len(item_ids) != len(unique_item_ids):
        errors.append("Duplicate item_id found in items.json.")

    for item in items:
        item_id = item.get("item_id")

        for field in REQUIRED_FIELDS:
            if field not in item:
                errors.append(f"{item_id}: missing field '{field}'")

        if item.get("item_type") not in ALLOWED_ITEM_TYPES:
            errors.append(
                f"{item_id}: invalid item_type '{item.get('item_type')}'. "
                f"Allowed now: artifact, hall"
            )

        if item.get("full_document") != "":
            errors.append(f"{item_id}: full_document in items.json must be empty string.")

        if not isinstance(item.get("qr_basic_info"), dict):
            errors.append(f"{item_id}: qr_basic_info must be an object/dict.")

        txt_path = os.path.join(FULL_DOCS_DIR, f"{item_id}.txt")

        if not os.path.exists(txt_path):
            errors.append(f"{item_id}: missing full document txt file.")
            continue

        with open(txt_path, "r", encoding="utf-8") as f:
            doc = f.read()

        if not doc.strip().startswith("ITEM NAME:"):
            errors.append(f"{item_id}: txt file does not start with ITEM NAME:")

        if "GROUNDING LIMITATION:" not in doc:
            errors.append(f"{item_id}: txt file missing GROUNDING LIMITATION section.")

        if "I don't have that detail available for this item." not in doc:
            errors.append(f"{item_id}: txt file missing grounding limitation refusal sentence.")

        for marker in BAD_FULL_DOC_MARKERS:
            if marker in doc:
                warnings.append(f"{item_id}: possible leftover extraction marker found: {marker}")

        if len(doc.strip()) < 500:
            warnings.append(f"{item_id}: full document seems too short.")

    print("Validation summary")
    print("==================")
    print("Items found:", len(items))
    print("Unique item_ids:", len(unique_item_ids))
    print("Errors:", len(errors))
    print("Warnings:", len(warnings))

    if errors:
        print("\nERRORS:")
        for error in errors:
            print("-", error)

    if warnings:
        print("\nWARNINGS:")
        for warning in warnings:
            print("-", warning)

    if not errors:
        print("\nValidation passed. You can seed museum_items.")


if __name__ == "__main__":
    main()
