-- =============================================================================
-- Smart Museum Assistant Kiosk
-- File: 04_seed_edges.sql
-- Purpose: Replace the map_edges rows with the final 85 walkable edge records.
-- Usage: Destructive navigation rebuild only, after 03_seed_nodes.sql.
-- Important: generate_precomputed_paths.py must be run after this file.
-- This file only seeds edges. Validation is in 05_validate_navigation.sql.
-- =============================================================================

BEGIN;

-- Remove any partially inserted or old edge rows.
DELETE FROM map_edges;

-- Reset the edge_id sequence when map_edges.edge_id is serial/identity-backed.
DO $$
DECLARE
    seq_name TEXT;
BEGIN
    seq_name := pg_get_serial_sequence('map_edges', 'edge_id');
    IF seq_name IS NOT NULL THEN
        EXECUTE format('ALTER SEQUENCE %s RESTART WITH 1', seq_name);
    END IF;
END $$;

INSERT INTO map_edges (
    from_node_key,
    to_node_key,
    weight,
    bidirectional,
    edge_type,
    instructions
)
VALUES
('J1', 'J2', 252, TRUE, 'walkable', NULL),
('J1', 'node_entrance', 72, TRUE, 'walkable', NULL),
('J1', 'node_grand_entrance_hall', 57, TRUE, 'walkable', NULL),
('J1', 'node_information_desk', 192, TRUE, 'walkable', NULL),
('J10', 'J11', 136, TRUE, 'walkable', NULL),
('J10', 'J3', 84, TRUE, 'walkable', NULL),
('J11', 'J4', 235, TRUE, 'walkable', NULL),
('J11', 'J5', 95, TRUE, 'walkable', NULL),
('J12', 'J13', 130, TRUE, 'walkable', NULL),
('J12', 'J36', 83, TRUE, 'walkable', NULL),
('J12', 'node_grand_stairs', 56, TRUE, 'walkable', NULL),
('J13', 'J14', 188, TRUE, 'walkable', NULL),
('J13', 'node_king_thutmose_iii', 83, TRUE, 'walkable', NULL),
('J14', 'J15', 188, TRUE, 'walkable', NULL),
('J14', 'node_doorway_of_king_amenemhat_i', 125.4, TRUE, 'walkable', NULL),
('J14', 'node_sphinx_of_king_amenemhat_iii', 83, TRUE, 'walkable', NULL),
('J15', 'J16', 165, TRUE, 'walkable', NULL),
('J15', 'node_column_of_king_ptolemy_ix', 83, TRUE, 'walkable', NULL),
('J15', 'node_statue_of_goddess_sekhmet', 125.4, TRUE, 'walkable', NULL),
('J16', 'J25', 83, TRUE, 'walkable', NULL),
('J16', 'J34', 160.33, TRUE, 'walkable', NULL),
('J16', 'node_houses_of_eternity', 47, TRUE, 'walkable', NULL),
('J17', 'J3', 167.57, TRUE, 'walkable', NULL),
('J17', 'J35', 90, TRUE, 'walkable', NULL),
('J17', 'node_ramesses_ii', 238.3, TRUE, 'walkable', NULL),
('J18', 'J22', 373, TRUE, 'walkable', NULL),
('J18', 'J26', 171, TRUE, 'walkable', NULL),
('J18', 'J33', 165.85, TRUE, 'walkable', NULL),
('J18', 'node_greek_roman_hall', 74, TRUE, 'walkable', NULL),
('J19', 'J25', 91, TRUE, 'walkable', NULL),
('J19', 'J27', 83, TRUE, 'walkable', NULL),
('J2', 'J35', 186.55, TRUE, 'walkable', NULL),
('J2', 'J37', 112, TRUE, 'walkable', NULL),
('J20', 'J24', 90, TRUE, 'walkable', NULL),
('J20', 'J26', 120, TRUE, 'walkable', NULL),
('J21', 'J22', 171, TRUE, 'walkable', NULL),
('J21', 'J24', 163, TRUE, 'walkable', NULL),
('J21', 'J28', 218, TRUE, 'walkable', NULL),
('J21', 'J30', 170, TRUE, 'walkable', NULL),
('J21', 'node_tuts_golden_burial_mask', 125, TRUE, 'walkable', NULL),
('J22', 'J23', 160, TRUE, 'walkable', NULL),
('J22', 'node_rest_room_greek_roman_hall', 98.6, TRUE, 'walkable', NULL),
('J22', 'node_tuts_burial_chamber', 173, TRUE, 'walkable', NULL),
('J22', 'node_tuts_mummy_bands', 192.75, TRUE, 'walkable', NULL),
('J23', 'J30', 171.29, TRUE, 'walkable', NULL),
('J23', 'node_tuts_coffins', 173.29, TRUE, 'walkable', NULL),
('J24', 'node_tutankhamun_galleries', 98, TRUE, 'walkable', NULL),
('J25', 'J28', 373, TRUE, 'walkable', NULL),
('J25', 'J38', 109, TRUE, 'walkable', NULL),
('J26', 'J38', 109, TRUE, 'walkable', NULL),
('J28', 'J29', 202.68, TRUE, 'walkable', NULL),
('J28', 'node_golden_finger_toe_stalls_sandals', 280, TRUE, 'walkable', NULL),
('J28', 'node_tuts_dagger', 125, TRUE, 'walkable', NULL),
('J29', 'node_golden_throne', 104, TRUE, 'walkable', NULL),
('J3', 'J6', 173, TRUE, 'walkable', NULL),
('J30', 'node_pyramids_panorama', 45, TRUE, 'walkable', NULL),
('J31', 'J33', 159, TRUE, 'walkable', NULL),
('J31', 'node_arsinoe_ii', 194.47, TRUE, 'walkable', NULL),
('J31', 'node_emperor_hadrian', 181.71, TRUE, 'walkable', NULL),
('J32', 'J34', 111, TRUE, 'walkable', NULL),
('J32', 'node_child_burial', 137.54, TRUE, 'walkable', NULL),
('J32', 'node_tombs_of_queens', 163.08, TRUE, 'walkable', NULL),
('J33', 'node_alexander_the_great', 105.91, TRUE, 'walkable', NULL),
('J33', 'node_graeco_roman_art', 137.46, TRUE, 'walkable', NULL),
('J34', 'node_burial_chamber_of_pepynefer', 136, TRUE, 'walkable', NULL),
('J34', 'node_coffin_of_khety', 104, TRUE, 'walkable', NULL),
('J35', 'J4', 136, TRUE, 'walkable', NULL),
('J36', 'J5', 149, TRUE, 'walkable', NULL),
('J37', 'J9', 250.57, TRUE, 'walkable', NULL),
('J37', 'node_king_khufus_boat', 354.45, TRUE, 'walkable', NULL),
('J4', 'J9', 169, TRUE, 'walkable', NULL),
('J4', 'node_hanging_obelisk_of_ramesses_ii', 136, TRUE, 'walkable', NULL),
('J6', 'J7', 159, TRUE, 'walkable', NULL),
('J6', 'node_facilities', 89, TRUE, 'walkable', NULL),
('J6', 'node_rest_room_facilities', 105, TRUE, 'walkable', NULL),
('J7', 'J8', 145, TRUE, 'walkable', NULL),
('J7', 'node_prayer_room', 182.28, TRUE, 'walkable', NULL),
('J8', 'node_atm', 176, TRUE, 'walkable', NULL),
('J8', 'node_clinic', 139, TRUE, 'walkable', NULL),
('J8', 'node_gift_shop', 230.6, TRUE, 'walkable', NULL),
('J8', 'node_starbucks', 159, TRUE, 'walkable', NULL),
('J8', 'node_thirty_north', 237.19, TRUE, 'walkable', NULL),
('J9', 'node_king_khufus_boat', 239.3, TRUE, 'walkable', NULL),
('J9', 'node_king_khufus_boats_museum', 46, TRUE, 'walkable', NULL),
('J9', 'node_rest_room_king_khufus_boat_museum', 156, TRUE, 'walkable', NULL);

COMMIT;
