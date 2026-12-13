-- =============================================================================
-- Smart Museum Assistant Kiosk
-- File: 05_validate_navigation.sql
-- Purpose: Read-only validation of nodes, edges, and precomputed routes.
-- Usage: Safe to run after a rebuild or whenever navigation health is checked.
-- Expected final state: 80 nodes, 85 edges, 31 current-location nodes,
--                       42 destinations, and 1,271 precomputed paths.
-- This file does not modify data.
-- =============================================================================

-- =========================================================
-- 1. BASIC COUNTS
-- =========================================================

SELECT COUNT(*) AS total_nodes
FROM map_nodes;

SELECT COUNT(*) AS total_edges
FROM map_edges;

SELECT COUNT(*) AS total_precomputed_paths
FROM precomputed_paths;

SELECT COUNT(*) AS current_location_nodes
FROM map_nodes
WHERE can_be_current_location = TRUE;

SELECT COUNT(*) AS destination_nodes
FROM map_nodes
WHERE can_be_destination = TRUE;


-- =========================================================
-- 2. NODE DISTRIBUTION AND FLAGS
-- =========================================================

-- Expected node totals by type.
SELECT
    node_type,
    COUNT(*) AS node_count
FROM map_nodes
GROUP BY node_type
ORDER BY node_type;

-- Expected: 38 internal navigation-only junctions.
SELECT COUNT(*) AS navigation_only_junctions
FROM map_nodes
WHERE is_navigation_only = TRUE;

-- Expected: 0 rows.
-- A current-location node must have a QR.
SELECT
    node_key,
    label
FROM map_nodes
WHERE can_be_current_location = TRUE
  AND has_qr = FALSE
ORDER BY node_key;


-- =========================================================
-- 3. EDGE INTEGRITY
-- =========================================================

-- Expected: 0 rows.
-- Every edge endpoint must exist in map_nodes.
SELECT
    e.edge_id,
    e.from_node_key,
    e.to_node_key
FROM map_edges e
LEFT JOIN map_nodes from_node
    ON from_node.node_key = e.from_node_key
LEFT JOIN map_nodes to_node
    ON to_node.node_key = e.to_node_key
WHERE from_node.node_key IS NULL
   OR to_node.node_key IS NULL
ORDER BY e.edge_id;

-- Expected: 0 rows.
-- No undirected pair should be stored more than once.
SELECT
    LEAST(from_node_key, to_node_key) AS node_a,
    GREATEST(from_node_key, to_node_key) AS node_b,
    COUNT(*) AS duplicate_count
FROM map_edges
GROUP BY
    LEAST(from_node_key, to_node_key),
    GREATEST(from_node_key, to_node_key)
HAVING COUNT(*) > 1
ORDER BY node_a, node_b;


-- =========================================================
-- 4. SAME-HALL ROUTES
-- =========================================================

-- Tutankhamun Galleries:
-- Golden Throne -> Tut’s Dagger
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_golden_throne'
  AND to_node_key = 'node_tuts_dagger';

-- Houses of Eternity:
-- Tombs of Queens -> Coffin of Khety
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_tombs_of_queens'
  AND to_node_key = 'node_coffin_of_khety';

-- Greek Roman Hall:
-- Alexander the Great -> Emperor Hadrian
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_alexander_the_great'
  AND to_node_key = 'node_emperor_hadrian';


-- =========================================================
-- 5. SAME-FLOOR, DIFFERENT-HALL ROUTES
-- =========================================================

-- Houses of Eternity -> Greek Roman Hall
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_tombs_of_queens'
  AND to_node_key = 'node_alexander_the_great';

-- Tutankhamun Galleries -> Greek Roman Hall
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_golden_throne'
  AND to_node_key = 'node_emperor_hadrian';

-- Greek Roman Hall -> Pyramids Panorama
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_arsinoe_ii'
  AND to_node_key = 'node_pyramids_panorama';


-- =========================================================
-- 6. DIFFERENT-FLOOR ROUTES
-- =========================================================

-- First Floor -> Second Floor
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_king_khufus_boat'
  AND to_node_key = 'node_tuts_golden_burial_mask';

-- Second Floor -> First Floor
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_emperor_hadrian'
  AND to_node_key = 'node_ramesses_ii';

-- Grand Stairs artifact -> Second Floor artifact
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_king_thutmose_iii'
  AND to_node_key = 'node_golden_throne';


-- =========================================================
-- 7. FACILITY DESTINATION ROUTES
-- =========================================================

-- Boat Museum -> Gift Shop
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_king_khufus_boat'
  AND to_node_key = 'node_gift_shop';

-- Tutankhamun -> Prayer Room
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_tuts_golden_burial_mask'
  AND to_node_key = 'node_prayer_room';

-- Greek Roman Hall -> Clinic
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_alexander_the_great'
  AND to_node_key = 'node_clinic';

-- Houses of Eternity -> ATM
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_child_burial'
  AND to_node_key = 'node_atm';

-- Grand Entrance Hall -> Information Desk
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_grand_entrance_hall'
  AND to_node_key = 'node_information_desk';


-- =========================================================
-- 8. LONG ROUTES
-- =========================================================

-- Lower-left -> Upper-right
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_king_khufus_boat'
  AND to_node_key = 'node_emperor_hadrian';

-- Upper-left -> Lower-right
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_golden_throne'
  AND to_node_key = 'node_gift_shop';

-- Houses of Eternity -> Facilities
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_tombs_of_queens'
  AND to_node_key = 'node_starbucks';


-- =========================================================
-- 9. CHECK ROUTE IN BOTH DIRECTIONS
-- =========================================================

-- A -> B
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_ramesses_ii'
  AND to_node_key = 'node_golden_throne';

-- B -> A
SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
WHERE from_node_key = 'node_golden_throne'
  AND to_node_key = 'node_ramesses_ii';


-- =========================================================
-- 10. CHECK THAT SELF-ROUTES WERE NOT INSERTED
-- Expected result: 0
-- =========================================================

SELECT COUNT(*) AS self_routes
FROM precomputed_paths
WHERE from_node_key = to_node_key;


-- =========================================================
-- 11. CHECK FOR DESTINATIONS WITH NO PATHS
-- Expected result: 0 rows
-- =========================================================

SELECT
    n.node_key,
    n.label
FROM map_nodes n
WHERE n.can_be_destination = TRUE
  AND NOT EXISTS (
      SELECT 1
      FROM precomputed_paths p
      WHERE p.to_node_key = n.node_key
  )
ORDER BY n.node_key;


-- =========================================================
-- 12. CHECK FOR START NODES WITH MISSING ROUTES
-- Expected result: 0 rows
-- =========================================================

SELECT
    n.node_key,
    n.label
FROM map_nodes n
WHERE n.can_be_current_location = TRUE
  AND (
      SELECT COUNT(*)
      FROM precomputed_paths p
      WHERE p.from_node_key = n.node_key
  ) < (
      SELECT COUNT(*)
      FROM map_nodes d
      WHERE d.can_be_destination = TRUE
        AND d.node_key <> n.node_key
  )
ORDER BY n.node_key;


-- =========================================================
-- 13. CHECK PATH CONTENT FOR INVALID NODE KEYS
-- Expected result: 0 rows
-- =========================================================

SELECT
    p.from_node_key,
    p.to_node_key,
    path_element.node_key AS missing_node_key
FROM precomputed_paths p
CROSS JOIN LATERAL
    jsonb_array_elements_text(p.path_node_keys) AS path_element(node_key)
LEFT JOIN map_nodes n
    ON n.node_key = path_element.node_key
WHERE n.node_key IS NULL;


-- =========================================================
-- 14. CHECK EMPTY OR USELESS INSTRUCTIONS
-- =========================================================

SELECT
    from_node_key,
    to_node_key,
    instructions_text
FROM precomputed_paths
WHERE instructions_text IS NULL
   OR TRIM(instructions_text) = ''
ORDER BY from_node_key, to_node_key;

-- Find instructions that still only say "Follow the highlighted route"
SELECT
    from_node_key,
    to_node_key,
    instructions_text
FROM precomputed_paths
WHERE instructions_text ILIKE
      '%Start at%Follow the highlighted route on the museum map.%Arrive at%'
ORDER BY from_node_key, to_node_key
LIMIT 50;


-- =========================================================
-- 15. REVIEW LONGEST ROUTES
-- =========================================================

SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
ORDER BY total_weight DESC
LIMIT 20;


-- =========================================================
-- 16. REVIEW SHORTEST ROUTES
-- =========================================================

SELECT
    from_node_key,
    to_node_key,
    path_node_keys,
    instructions_text,
    total_weight
FROM precomputed_paths
ORDER BY total_weight ASC
LIMIT 20;


-- =========================================================
-- 17. CHECK PATH LENGTH IN NUMBER OF NODES
-- =========================================================

SELECT
    from_node_key,
    to_node_key,
    jsonb_array_length(path_node_keys) AS number_of_nodes,
    total_weight,
    instructions_text
FROM precomputed_paths
ORDER BY number_of_nodes DESC, total_weight DESC
LIMIT 30;


-- =========================================================
-- 18. SUMMARY BY START NODE
-- Each current-location node should normally have 41 routes
-- because there are 42 destinations and self-route is skipped.
-- =========================================================

SELECT
    from_node_key,
    COUNT(*) AS generated_routes
FROM precomputed_paths
GROUP BY from_node_key
ORDER BY generated_routes, from_node_key;


-- =========================================================
-- 19. SUMMARY BY DESTINATION
-- A destination that is also a current location should have 30 incoming routes.
-- A facility-only destination should have 31 incoming routes.
-- =========================================================

SELECT
    to_node_key,
    COUNT(*) AS incoming_routes
FROM precomputed_paths
GROUP BY to_node_key
ORDER BY incoming_routes, to_node_key;
