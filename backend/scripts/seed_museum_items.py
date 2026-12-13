import os
import json
import psycopg2
from psycopg2.extras import Json
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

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


def load_items():
    if not os.path.exists(ITEMS_JSON_PATH):
        raise FileNotFoundError(f"items.json not found at: {ITEMS_JSON_PATH}")

    with open(ITEMS_JSON_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_full_document(item_id):
    txt_path = os.path.join(FULL_DOCS_DIR, f"{item_id}.txt")

    if not os.path.exists(txt_path):
        raise FileNotFoundError(
            f"Missing full_document file for item_id '{item_id}': {txt_path}"
        )

    with open(txt_path, "r", encoding="utf-8") as f:
        return f.read().strip()


def seed_museum_items():
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL is missing. Check your .env file.")

    items = load_items()

    conn = psycopg2.connect(DATABASE_URL)
    cur = conn.cursor()

    inserted = 0
    updated = 0

    for item in items:
        item_id = item["item_id"]
        full_document = load_full_document(item_id)

        cur.execute(
            """
            INSERT INTO museum_items (
                item_id,
                name,
                alternative_names,
                item_type,
                category,
                floor,
                hall,
                map_location,
                position_on_map,
                image_url,
                thumbnail_url,
                qr_basic_info,
                full_document,
                tags,
                related_items
            )
            VALUES (
                %(item_id)s,
                %(name)s,
                %(alternative_names)s,
                %(item_type)s,
                %(category)s,
                %(floor)s,
                %(hall)s,
                %(map_location)s,
                %(position_on_map)s,
                %(image_url)s,
                %(thumbnail_url)s,
                %(qr_basic_info)s,
                %(full_document)s,
                %(tags)s,
                %(related_items)s
            )
            ON CONFLICT (item_id)
            DO UPDATE SET
                name = EXCLUDED.name,
                alternative_names = EXCLUDED.alternative_names,
                item_type = EXCLUDED.item_type,
                category = EXCLUDED.category,
                floor = EXCLUDED.floor,
                hall = EXCLUDED.hall,
                map_location = EXCLUDED.map_location,
                position_on_map = EXCLUDED.position_on_map,
                image_url = EXCLUDED.image_url,
                thumbnail_url = EXCLUDED.thumbnail_url,
                qr_basic_info = EXCLUDED.qr_basic_info,
                full_document = EXCLUDED.full_document,
                tags = EXCLUDED.tags,
                related_items = EXCLUDED.related_items;
            """,
            {
                "item_id": item_id,
                "name": item["name"],
                "alternative_names": Json(item.get("alternative_names", [])),
                "item_type": item["item_type"],
                "category": item.get("category", ""),
                "floor": item.get("floor", ""),
                "hall": item.get("hall", ""),
                "map_location": item.get("map_location", ""),
                "position_on_map": item.get("position_on_map", ""),
                "image_url": item.get("image_url", ""),
                "thumbnail_url": item.get("thumbnail_url", ""),
                "qr_basic_info": Json(item.get("qr_basic_info", {})),
                "full_document": full_document,
                "tags": Json(item.get("tags", [])),
                "related_items": Json(item.get("related_items", [])),
            },
        )

        if cur.rowcount == 1:
            inserted += 1
        else:
            updated += 1

        print(f"Seeded: {item_id}")

    conn.commit()
    cur.close()
    conn.close()

    print("\nMuseum items seeding completed.")
    print(f"Total items processed: {len(items)}")


if __name__ == "__main__":
    seed_museum_items()
