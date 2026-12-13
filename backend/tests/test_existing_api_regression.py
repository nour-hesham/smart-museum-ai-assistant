from __future__ import annotations

from routes import directions, items, map as map_routes


def test_item_list_shape(monkeypatch):
    monkeypatch.setattr(items.items_repository, "list_items", lambda: [{"item_id": "x"}])
    assert items.get_all_items() == {"items": [{"item_id": "x"}]}


def test_map_list_shapes(monkeypatch):
    monkeypatch.setattr(
        map_routes.navigation_repository,
        "list_map_nodes",
        lambda: [{"node_key": "J1"}],
    )
    monkeypatch.setattr(
        map_routes.navigation_repository,
        "list_qr_nodes",
        lambda: [{"node_key": "node_x"}],
    )
    monkeypatch.setattr(
        map_routes.navigation_repository,
        "list_destinations",
        lambda: [{"node_key": "node_y"}],
    )

    assert map_routes.get_map_nodes() == {"nodes": [{"node_key": "J1"}]}
    assert map_routes.get_qr_nodes() == {"nodes": [{"node_key": "node_x"}]}
    assert map_routes.get_destination_nodes() == {
        "destinations": [{"node_key": "node_y"}]
    }


def test_directions_route_delegates_without_shape_change(monkeypatch):
    expected = {
        "from_node_key": "node_a",
        "from_label": "A",
        "to_node_key": "node_b",
        "to_label": "B",
        "instructions_text": "Start at A. Arrive at B.",
        "total_weight": 12.0,
        "path_node_keys": ["node_a", "J1", "node_b"],
        "route_nodes": [],
    }
    monkeypatch.setattr(directions.navigation_service, "get_route", lambda *_: expected)
    assert directions.get_directions("node_a", "node_b") == expected
