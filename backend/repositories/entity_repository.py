"""Read-only catalog queries used by deterministic entity resolution."""

from __future__ import annotations

from db.database import fetch_all, fetch_one


ENTITY_CATALOG_QUERY = """
    SELECT
        n.node_key,
        n.item_id,
        n.label,
        n.node_type,
        n.floor,
        n.zone_or_hall,
        n.can_be_destination,
        m.name AS item_name,
        m.item_type,
        m.alternative_names,
        m.tags
    FROM map_nodes AS n
    LEFT JOIN museum_items AS m
        ON m.item_id = n.item_id
    WHERE n.can_be_destination = TRUE
    ORDER BY n.label;
"""

NEAREST_DESTINATION_QUERY = """
    SELECT
        p.to_node_key,
        p.total_weight
    FROM precomputed_paths AS p
    WHERE p.from_node_key = %s
      AND p.to_node_key = ANY(%s)
    ORDER BY p.total_weight ASC, p.to_node_key ASC
    LIMIT 1;
"""

NODE_CONTEXT_QUERY = """
    SELECT
        n.node_key,
        n.item_id,
        n.label,
        n.node_type,
        n.floor,
        n.zone_or_hall,
        n.can_be_destination,
        m.name AS item_name,
        m.item_type,
        m.alternative_names,
        m.tags
    FROM map_nodes AS n
    LEFT JOIN museum_items AS m
        ON m.item_id = n.item_id
    WHERE n.node_key = %s;
"""

ITEM_CONTEXT_QUERY = """
    SELECT
        n.node_key,
        m.item_id,
        COALESCE(n.label, m.name) AS label,
        COALESCE(n.node_type, m.item_type) AS node_type,
        n.floor,
        n.zone_or_hall,
        COALESCE(n.can_be_destination, FALSE) AS can_be_destination,
        m.name AS item_name,
        m.item_type,
        m.alternative_names,
        m.tags
    FROM museum_items AS m
    LEFT JOIN map_nodes AS n
        ON n.item_id = m.item_id
       AND n.can_be_destination = TRUE
    WHERE m.item_id = %s
    ORDER BY n.node_key NULLS LAST
    LIMIT 1;
"""


def list_entities():
    """Return all public destinations enriched with museum-item metadata."""

    return fetch_all(ENTITY_CATALOG_QUERY)


def get_node_context(node_key: str):
    """Return one node and optional museum-item metadata for context fallback."""

    return fetch_one(NODE_CONTEXT_QUERY, (node_key,))


def get_item_context(item_id: str):
    """Return one museum item and its public destination node when available."""

    return fetch_one(ITEM_CONTEXT_QUERY, (item_id,))


def get_nearest_destination(
    from_node_key: str,
    candidate_node_keys: list[str],
):
    """Return the nearest candidate using the already frozen path table."""

    if not candidate_node_keys:
        return None

    if from_node_key in candidate_node_keys:
        return {
            "to_node_key": from_node_key,
            "total_weight": 0.0,
        }

    return fetch_one(
        NEAREST_DESTINATION_QUERY,
        (from_node_key, candidate_node_keys),
    )
