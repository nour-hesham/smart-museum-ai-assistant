"""Generate and store all precomputed shortest paths for the navigation graph.

Maintenance-only script:
- Do not run during normal application startup or Phase 3 feature development.
- Run only after map nodes or map edges are intentionally changed.
- Create a database backup before rebuilding navigation data.
"""

import os
import heapq
import psycopg2
from psycopg2.extras import Json
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")


def get_connection():
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL is missing. Check your .env file.")

    return psycopg2.connect(DATABASE_URL)


def fetch_nodes(cur):
    """
    Load all map nodes.

    can_be_current_location = TRUE:
        nodes that can be used as starting points after QR scan.

    can_be_destination = TRUE:
        nodes that visitors can ask directions to.

    junction nodes:
        used inside paths but not as start/destination.
    """

    cur.execute("""
        SELECT
            node_key,
            label,
            node_type,
            x_coord,
            y_coord,
            has_qr,
            can_be_current_location,
            can_be_destination
        FROM map_nodes
        ORDER BY node_key;
    """)

    rows = cur.fetchall()

    nodes = {}

    for row in rows:
        (
            node_key,
            label,
            node_type,
            x_coord,
            y_coord,
            has_qr,
            can_be_current_location,
            can_be_destination,
        ) = row

        nodes[node_key] = {
            "label": label,
            "node_type": node_type,
            "x_coord": float(x_coord),
            "y_coord": float(y_coord),
            "has_qr": bool(has_qr),
            "can_be_current_location": bool(can_be_current_location),
            "can_be_destination": bool(can_be_destination),
        }

    return nodes


def fetch_edges(cur):
    """
    Load map edges and build an adjacency list graph.

    If bidirectional = TRUE:
        A -> B and B -> A are both added to the graph.
    """

    cur.execute("""
        SELECT
            from_node_key,
            to_node_key,
            weight,
            bidirectional
        FROM map_edges
        ORDER BY from_node_key, to_node_key;
    """)

    rows = cur.fetchall()

    graph = {}

    for from_node, to_node, weight, bidirectional in rows:
        weight = float(weight)

        graph.setdefault(from_node, []).append((to_node, weight))

        if bidirectional:
            graph.setdefault(to_node, []).append((from_node, weight))

    return graph


def validate_graph(nodes, graph):
    """
    Basic validation before generating paths.
    """

    errors = []

    if not nodes:
        errors.append("No nodes found in map_nodes.")

    if not graph:
        errors.append("No edges found in map_edges.")

    start_nodes = [
        node_key
        for node_key, node in nodes.items()
        if node["can_be_current_location"]
    ]

    destination_nodes = [
        node_key
        for node_key, node in nodes.items()
        if node["can_be_destination"]
    ]

    if not start_nodes:
        errors.append("No start nodes found. Check can_be_current_location = TRUE.")

    if not destination_nodes:
        errors.append("No destination nodes found. Check can_be_destination = TRUE.")

    # Check if every edge references existing nodes
    for from_node, neighbors in graph.items():
        if from_node not in nodes:
            errors.append(f"Edge references missing from_node: {from_node}")

        for to_node, _ in neighbors:
            if to_node not in nodes:
                errors.append(f"Edge references missing to_node: {to_node}")

    if errors:
        print("Graph validation failed:")
        for error in errors:
            print("-", error)
        raise ValueError("Fix graph errors before generating precomputed paths.")

    return start_nodes, destination_nodes


def dijkstra(graph, start_node, destination_node):
    """
    Dijkstra shortest path algorithm.

    Returns:
        total_weight, path_node_keys

    Example:
        1234.5, ["node_ramesses_ii", "junction_x", "node_gift_shop"]
    """

    priority_queue = [(0.0, start_node, [start_node])]
    visited = set()

    while priority_queue:
        current_weight, current_node, path = heapq.heappop(priority_queue)

        if current_node == destination_node:
            return current_weight, path

        if current_node in visited:
            continue

        visited.add(current_node)

        for neighbor, edge_weight in graph.get(current_node, []):
            if neighbor not in visited:
                heapq.heappush(
                    priority_queue,
                    (
                        current_weight + edge_weight,
                        neighbor,
                        path + [neighbor],
                    ),
                )

    return None, None


def make_instruction_text(path, nodes):
    """
    Visitor-friendly instructions.

    The full path_node_keys still contains junctions for drawing the route.
    But the visitor should only hear/see meaningful public areas:
    - start item
    - halls passed through
    - final destination

    Internal junctions are hidden from the text.
    """

    if not path:
        return ""

    start_key = path[0]
    end_key = path[-1]

    start_label = nodes[start_key]["label"]
    end_label = nodes[end_key]["label"]

    # Convert internal junction names into public hall names.
    junction_to_public_area = {
        # Grand Entrance
        "junction_grand_entrance_center": "Grand Entrance Hall",
        "junction_grand_entrance_to_facilities": "Grand Entrance Hall",
        "junction_grand_entrance_to_boat_museum": "Grand Entrance Hall",

        # Facilities
        "junction_facilities_entrance": "Facilities",
        "junction_facilities_center": "Facilities",
        "junction_facilities_lower": "Facilities",

        # Boat Museum
        "junction_boat_museum_entrance": "King Khufu’s Boat Museum",
        "junction_boat_museum_center": "King Khufu’s Boat Museum",

        # Grand Stairs
        "junction_grand_stairs_bottom": "Grand Stairs",
        "junction_grand_stairs_middle": "Grand Stairs",
        "junction_grand_stairs_top": "Grand Stairs",

        # Second Floor
        "junction_second_floor_center": "Second Floor Central Area",

        # Houses of Eternity
        "junction_houses_of_eternity_entrance": "Houses of Eternity",
        "junction_houses_of_eternity_center": "Houses of Eternity",

        # Tutankhamun
        "junction_tutankhamun_entrance": "Tutankhamun Galleries",
        "junction_tutankhamun_center": "Tutankhamun Galleries",
        "junction_tutankhamun_right": "Tutankhamun Galleries",

        # Greek Roman
        "junction_greek_roman_entrance": "Greek Roman Hall",
        "junction_greek_roman_center": "Greek Roman Hall",

        # Pyramids Panorama
        "junction_pyramids_panorama_access": "Pyramids Panorama",
    }

    public_areas = []

    for node_key in path[1:-1]:
        node = nodes[node_key]

        if node["node_type"] == "junction":
            public_name = junction_to_public_area.get(node_key)

            if public_name and public_name not in public_areas:
                public_areas.append(public_name)

        elif node["node_type"] == "hall":
            if node["label"] not in public_areas:
                public_areas.append(node["label"])

    instructions = [f"Start at {start_label}."]

    if public_areas:
        if len(public_areas) == 1:
            instructions.append(f"Go through {public_areas[0]}.")
        else:
            areas_text = ", then ".join(public_areas)
            instructions.append(f"Go through {areas_text}.")

    instructions.append(f"Arrive at {end_label}.")

    return " ".join(instructions)


def clear_old_precomputed_paths(cur):
    """
    Delete old calculated paths before inserting the new final paths.
    """

    cur.execute("DELETE FROM precomputed_paths;")


def insert_precomputed_path(
    cur,
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight,
):
    """
    Insert or update one precomputed path.
    """

    cur.execute(
        """
        INSERT INTO precomputed_paths (
            from_node_key,
            to_node_key,
            path_node_keys,
            instructions_text,
            total_weight
        )
        VALUES (
            %(from_node_key)s,
            %(to_node_key)s,
            %(path_node_keys)s,
            %(instructions_text)s,
            %(total_weight)s
        )
        ON CONFLICT (from_node_key, to_node_key)
        DO UPDATE SET
            path_node_keys = EXCLUDED.path_node_keys,
            instructions_text = EXCLUDED.instructions_text,
            total_weight = EXCLUDED.total_weight;
        """,
        {
            "from_node_key": from_node_key,
            "to_node_key": to_node_key,
            "path_node_keys": Json(path_node_keys),
            "instructions_text": instructions_text,
            "total_weight": total_weight,
        },
    )


def generate_precomputed_paths():
    conn = get_connection()
    cur = conn.cursor()

    try:
        print("[INFO] Loading nodes...")
        nodes = fetch_nodes(cur)

        print("[INFO] Loading edges...")
        graph = fetch_edges(cur)

        start_nodes, destination_nodes = validate_graph(nodes, graph)

        print("\n[SUMMARY BEFORE GENERATION]")
        print("Total nodes:", len(nodes))
        print("Start/current-location nodes:", len(start_nodes))
        print("Destination nodes:", len(destination_nodes))
        print("Graph nodes with edges:", len(graph))

        print("\n[INFO] Deleting old precomputed paths...")
        clear_old_precomputed_paths(cur)

        inserted = 0
        skipped_same_node = 0
        skipped_no_path = 0

        print("[INFO] Calculating shortest paths...")

        for from_node_key in start_nodes:
            for to_node_key in destination_nodes:

                # Do not insert path from a node to itself.
                if from_node_key == to_node_key:
                    skipped_same_node += 1
                    continue

                total_weight, path = dijkstra(
                    graph,
                    from_node_key,
                    to_node_key
                )

                if not path:
                    print(f"[NO PATH] {from_node_key} -> {to_node_key}")
                    skipped_no_path += 1
                    continue

                instructions_text = make_instruction_text(path, nodes)

                insert_precomputed_path(
                    cur=cur,
                    from_node_key=from_node_key,
                    to_node_key=to_node_key,
                    path_node_keys=path,
                    instructions_text=instructions_text,
                    total_weight=total_weight,
                )

                inserted += 1

        conn.commit()

        print("\n[DONE] Precomputed paths generated successfully.")
        print("Inserted/updated paths:", inserted)
        print("Skipped same-node paths:", skipped_same_node)
        print("Skipped no-path routes:", skipped_no_path)

    except Exception as e:
        conn.rollback()
        print("\n[ERROR] Failed to generate precomputed paths.")
        print(e)
        raise

    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    generate_precomputed_paths()
