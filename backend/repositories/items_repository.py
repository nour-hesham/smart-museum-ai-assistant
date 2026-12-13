"""Read-only museum item queries."""

from __future__ import annotations

from db.database import fetch_all, fetch_one


ITEM_LIST_QUERY = """
    SELECT
        item_id,
        name,
        item_type,
        category,
        floor,
        hall,
        map_location,
        position_on_map,
        tags
    FROM museum_items
    ORDER BY name;
"""

ITEM_DETAIL_QUERY = """
    SELECT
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
    FROM museum_items
    WHERE item_id = %s;
"""

ITEM_MAP_NODE_QUERY = """
    SELECT
        item_id,
        name,
        node_key,
        node_label,
        node_type,
        node_floor,
        zone_or_hall,
        x_coord,
        y_coord,
        has_qr,
        can_be_current_location,
        can_be_destination
    FROM v_item_nodes
    WHERE item_id = %s;
"""


def list_items():
    return fetch_all(ITEM_LIST_QUERY)


def get_item(item_id: str):
    return fetch_one(ITEM_DETAIL_QUERY, (item_id,))


def get_item_map_node(item_id: str):
    return fetch_one(ITEM_MAP_NODE_QUERY, (item_id,))
