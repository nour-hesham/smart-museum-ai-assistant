"""Navigation service backed exclusively by frozen precomputed paths."""

from __future__ import annotations

from fastapi import HTTPException

from repositories import navigation_repository


def _ordered_route_nodes(path_node_keys: list[str]) -> list[dict]:
    rows = navigation_repository.get_nodes_by_keys(path_node_keys)
    row_map = {row["node_key"]: row for row in rows}
    return [row_map[key] for key in path_node_keys if key in row_map]


def get_route(from_node_key: str, to_node_key: str) -> dict:
    path = navigation_repository.get_path(from_node_key, to_node_key)
    if not path:
        raise HTTPException(
            status_code=404,
            detail=f"No path found from {from_node_key} to {to_node_key}",
        )

    return {
        "from_node_key": path["from_node_key"],
        "from_label": path["from_label"],
        "to_node_key": path["to_node_key"],
        "to_label": path["to_label"],
        "instructions_text": path["instructions_text"],
        "total_weight": float(path["total_weight"]),
        "path_node_keys": path["path_node_keys"],
        "route_nodes": _ordered_route_nodes(path["path_node_keys"]),
    }


def get_route_from_item(from_item_id: str, to_node_key: str) -> dict:
    current_node = navigation_repository.get_current_node_for_item(from_item_id)
    if not current_node:
        raise HTTPException(
            status_code=404,
            detail=f"No current-location node found for item_id: {from_item_id}",
        )

    if current_node["node_key"] == to_node_key:
        route_node = {
            "node_key": current_node["node_key"],
            "label": current_node["label"],
            "node_type": current_node["node_type"],
            "x_coord": current_node["x_coord"],
            "y_coord": current_node["y_coord"],
        }
        return {
            "from_item_id": from_item_id,
            "from_node_key": current_node["node_key"],
            "from_label": current_node["label"],
            "to_node_key": current_node["node_key"],
            "to_label": current_node["label"],
            "instructions_text": (
                "You are already at this destination. Look for the exhibit or hall "
                "around your current position."
            ),
            "total_weight": 0.0,
            "path_node_keys": [current_node["node_key"]],
            "route_nodes": [route_node],
            "already_here": True,
        }

    result = get_route(current_node["node_key"], to_node_key)
    return {"from_item_id": from_item_id, "already_here": False, **result}
