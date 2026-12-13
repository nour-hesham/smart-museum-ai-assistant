"""Read-only map and precomputed-route queries."""

from __future__ import annotations

from db.database import fetch_all, fetch_one


MAP_NODES_QUERY = """
    SELECT
        node_key,
        item_id,
        label,
        node_type,
        floor,
        zone_or_hall,
        x_coord,
        y_coord,
        has_qr,
        can_be_current_location,
        can_be_destination,
        qr_code_url
    FROM map_nodes
    ORDER BY node_type, label;
"""

QR_NODES_QUERY = "SELECT * FROM v_qr_nodes;"
DESTINATIONS_QUERY = "SELECT * FROM v_destination_nodes;"

PATH_QUERY = """
    SELECT
        path_id,
        from_node_key,
        from_label,
        to_node_key,
        to_label,
        path_node_keys,
        instructions_text,
        total_weight
    FROM v_navigation_paths
    WHERE from_node_key = %s
      AND to_node_key = %s;
"""

CURRENT_NODE_BY_ITEM_QUERY = """
    SELECT
        node_key,
        item_id,
        label,
        node_type,
        x_coord,
        y_coord
    FROM map_nodes
    WHERE item_id = %s
      AND can_be_current_location = TRUE;
"""

ROUTE_NODES_QUERY = """
    SELECT
        node_key,
        label,
        node_type,
        x_coord,
        y_coord
    FROM map_nodes
    WHERE node_key = ANY(%s);
"""


def list_map_nodes():
    return fetch_all(MAP_NODES_QUERY)


def list_qr_nodes():
    return fetch_all(QR_NODES_QUERY)


def list_destinations():
    return fetch_all(DESTINATIONS_QUERY)


def get_path(from_node_key: str, to_node_key: str):
    return fetch_one(PATH_QUERY, (from_node_key, to_node_key))


def get_current_node_for_item(item_id: str):
    return fetch_one(CURRENT_NODE_BY_ITEM_QUERY, (item_id,))


def get_nodes_by_keys(node_keys: list[str]):
    if not node_keys:
        return []
    return fetch_all(ROUTE_NODES_QUERY, (node_keys,))
