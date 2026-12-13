-- =============================================================================
-- Smart Museum Assistant Kiosk
-- File: 03_seed_nodes.sql
-- Purpose: Insert the final 80 map nodes, including the 38 internal junctions.
-- Usage: Destructive navigation rebuild only, after
--        an empty navigation schema.
-- Requirement: map_nodes must already contain the is_navigation_only column
--              created by 00_create_schema.sql.
-- This file only seeds nodes. Validation is in 05_validate_navigation.sql.
-- =============================================================================

BEGIN;

INSERT INTO map_nodes (
    node_key, item_id, label, node_type, floor, zone_or_hall, x_coord, y_coord, has_qr, can_be_current_location, can_be_destination, qr_code_url, is_navigation_only
)
VALUES
('node_alexander_the_great', 'alexander_the_great', 'Alexander the Great', 'artifact', 'Second Floor', 'Greek Roman Hall', 1176.0, 775.0, TRUE, TRUE, TRUE, '/item/alexander_the_great', FALSE),
('node_arsinoe_ii', 'arsinoe_ii', 'Arsinoe II', 'artifact', 'Second Floor', 'Greek Roman Hall', 1454.0, 535.0, TRUE, TRUE, TRUE, '/item/arsinoe_ii', FALSE),
('node_atm', NULL, 'ATM', 'facility', 'First Floor', 'Facilities / Services', 1315.0, 1822.0, FALSE, FALSE, TRUE, NULL, FALSE),
('node_burial_chamber_of_pepynefer', 'burial_chamber_of_pepynefer', 'Burial Chamber of Pepynefer', 'artifact', 'Second Floor', 'Houses of Eternity', 384.0, 535.0, TRUE, TRUE, TRUE, '/item/burial_chamber_of_pepynefer', FALSE),
('node_child_burial', 'child_burial', 'Child Burial', 'artifact', 'Second Floor', 'Houses of Eternity', 183.0, 775.0, TRUE, TRUE, TRUE, '/item/child_burial', FALSE),
('node_clinic', NULL, 'Clinic', 'facility', 'First Floor', 'Facilities / Services', 1454.0, 1646.0, FALSE, FALSE, TRUE, NULL, FALSE),
('node_coffin_of_khety', 'coffin_of_khety', 'Coffin of Khety', 'artifact', 'Second Floor', 'Houses of Eternity', 384.0, 775.0, TRUE, TRUE, TRUE, '/item/coffin_of_khety', FALSE),
('node_column_of_king_ptolemy_ix', 'column_of_king_ptolemy_ix', 'Column of King Ptolemy IX', 'artifact', 'Between First and Second Floor', 'Grand Stairs', 614.0, 900.0, TRUE, TRUE, TRUE, '/item/column_of_king_ptolemy_ix', FALSE),
('node_doorway_of_king_amenemhat_i', 'doorway_of_king_amenemhat_i', 'Doorway of King Amenemhat I', 'artifact', 'Between First and Second Floor', 'Grand Stairs', 614.0, 1182.0, TRUE, TRUE, TRUE, '/item/doorway_of_king_amenemhat_i', FALSE),
('node_emperor_hadrian', 'emperor_hadrian', 'Emperor Hadrian', 'artifact', 'Second Floor', 'Greek Roman Hall', 1464.0, 775.0, TRUE, TRUE, TRUE, '/item/emperor_hadrian', FALSE),
('node_entrance', NULL, 'Entrance', 'facility', 'First Floor', 'Grand Entrance Hall', 875.0, 2245.0, FALSE, FALSE, TRUE, NULL, FALSE),
('node_facilities', 'facilities', 'Facilities', 'hall', 'First Floor', 'Facilities / Services', 1067.0, 1501.0, TRUE, TRUE, TRUE, '/item/facilities', FALSE),
('node_gift_shop', NULL, 'Gift Shop', 'facility', 'First Floor', 'Facilities / Services', 1464.0, 1822.0, FALSE, FALSE, TRUE, NULL, FALSE),
('node_golden_finger_toe_stalls_sandals', 'golden_finger_toe_stalls_sandals', 'Golden Finger & Toe Stalls & Sandals', 'artifact', 'Second Floor', 'Tutankhamun Galleries', 334.0, 362.0, TRUE, TRUE, TRUE, '/item/golden_finger_toe_stalls_sandals', FALSE),
('node_golden_throne', 'golden_throne', 'Golden Throne', 'artifact', 'Second Floor', 'Tutankhamun Galleries', 334.0, 237.0, TRUE, TRUE, TRUE, '/item/golden_throne', FALSE),
('node_graeco_roman_art', 'graeco_roman_art', 'Graeco-Roman Art', 'artifact', 'Second Floor', 'Greek Roman Hall', 1176.0, 535.0, TRUE, TRUE, TRUE, '/item/graeco_roman_art', FALSE),
('node_grand_entrance_hall', 'grand_entrance_hall', 'Grand Entrance Hall', 'hall', 'First Floor', 'Grand Entrance Hall', 875.0, 2116.0, TRUE, TRUE, TRUE, '/item/grand_entrance_hall', FALSE),
('node_grand_stairs', 'grand_stairs', 'Grand Stairs', 'hall', 'Between First and Second Floor', 'Grand Stairs', 531.0, 1350.0, TRUE, TRUE, TRUE, '/item/grand_stairs', FALSE),
('node_greek_roman_hall', 'greek_roman_hall', 'Greek Roman Hall', 'hall', 'Second Floor', 'Greek Roman Hall', 1077.0, 735.0, TRUE, TRUE, TRUE, '/item/greek_roman_hall', FALSE),
('node_hanging_obelisk_of_ramesses_ii', 'hanging_obelisk_of_ramesses_ii', 'Hanging Obelisk of Ramesses II', 'artifact', 'First Floor', 'Grand Entrance Hall', 763.0, 1600.0, TRUE, TRUE, TRUE, '/item/hanging_obelisk_of_ramesses_ii', FALSE),
('node_houses_of_eternity', 'houses_of_eternity', 'Houses of Eternity', 'hall', 'Second Floor', 'Houses of Eternity', 484.0, 735.0, TRUE, TRUE, TRUE, '/item/houses_of_eternity', FALSE),
('node_information_desk', NULL, 'Information Desk', 'facility', 'First Floor', 'Grand Entrance Hall', 1067.0, 2173.0, FALSE, FALSE, TRUE, NULL, FALSE),
('node_king_khufus_boat', 'king_khufus_boat', 'King Khufu’s Boat', 'artifact', 'First Floor', 'King Khufu’s Boat Museum', 410.0, 1889.0, TRUE, TRUE, TRUE, '/item/king_khufus_boat', FALSE),
('node_king_khufus_boats_museum', 'king_khufus_boats_museum', 'King Khufu’s Boats Museum', 'hall', 'First Floor', 'King Khufu’s Boat Museum', 640.0, 1736.0, TRUE, TRUE, TRUE, '/item/king_khufus_boats_museum', FALSE),
('node_king_thutmose_iii', 'king_thutmose_iii', 'King Thutmose III', 'artifact', 'Between First and Second Floor', 'Grand Stairs', 614.0, 1276.0, TRUE, TRUE, TRUE, '/item/king_thutmose_iii', FALSE),
('node_prayer_room', NULL, 'Prayer Room', 'facility', 'First Floor', 'Facilities / Services', 1464.0, 1396.0, FALSE, FALSE, TRUE, NULL, FALSE),
('node_pyramids_panorama', 'pyramids_panorama', 'Pyramids Panorama', 'hall', 'Second Floor', 'Pyramids Panorama', 832.0, 147.0, TRUE, TRUE, TRUE, '/item/pyramids_panorama', FALSE),
('node_ramesses_ii', 'ramesses_ii', 'Ramesses II', 'artifact', 'First Floor', 'Grand Entrance Hall', 983.0, 1869.0, TRUE, TRUE, TRUE, '/item/ramesses_ii', FALSE),
('node_rest_room_facilities', NULL, 'Rest Room — Facilities', 'facility', 'First Floor', 'Facilities / Services', 1156.0, 1396.0, FALSE, FALSE, TRUE, NULL, FALSE),
('node_rest_room_greek_roman_hall', NULL, 'Rest Room — Greek Roman Hall', 'facility', 'Second Floor', 'Greek Roman Hall', 1067.0, 437.0, FALSE, FALSE, TRUE, NULL, FALSE),
('node_rest_room_king_khufus_boat_museum', NULL, 'Rest Room — King Khufu’s Boat Museum', 'facility', 'First Floor', 'King Khufu’s Boat Museum', 594.0, 1580.0, FALSE, FALSE, TRUE, NULL, FALSE),
('node_sphinx_of_king_amenemhat_iii', 'sphinx_of_king_amenemhat_iii', 'Sphinx of King Amenemhat III', 'artifact', 'Between First and Second Floor', 'Grand Stairs', 614.0, 1088.0, TRUE, TRUE, TRUE, '/item/sphinx_of_king_amenemhat_iii', FALSE),
('node_starbucks', NULL, 'Starbucks', 'facility', 'First Floor', 'Facilities / Services', 1156.0, 1646.0, FALSE, FALSE, TRUE, NULL, FALSE),
('node_statue_of_goddess_sekhmet', 'statue_of_goddess_sekhmet', 'Statue of Goddess Sekhmet', 'artifact', 'Between First and Second Floor', 'Grand Stairs', 614.0, 994.0, TRUE, TRUE, TRUE, '/item/statue_of_goddess_sekhmet', FALSE),
('node_thirty_north', NULL, '30 North', 'facility', 'First Floor', 'Facilities / Services', 1156.0, 1822.0, FALSE, FALSE, TRUE, NULL, FALSE),
('node_tombs_of_queens', 'tombs_of_queens', 'Tombs of Queens', 'artifact', 'Second Floor', 'Houses of Eternity', 183.0, 535.0, TRUE, TRUE, TRUE, '/item/tombs_of_queens', FALSE),
('node_tutankhamun_galleries', 'tutankhamun_galleries', 'Tutankhamun Galleries', 'hall', 'Second Floor', 'Tutankhamun Galleries', 832.0, 427.0, TRUE, TRUE, TRUE, '/item/tutankhamun_galleries', FALSE),
('node_tuts_burial_chamber', 'tuts_burial_chamber', 'Tut’s Burial Chamber', 'artifact', 'Second Floor', 'Tutankhamun Galleries', 1176.0, 362.0, TRUE, TRUE, TRUE, '/item/tuts_burial_chamber', FALSE),
('node_tuts_coffins', 'tuts_coffins', 'Tut’s Coffins', 'artifact', 'Second Floor', 'Tutankhamun Galleries', 1176.0, 192.0, TRUE, TRUE, TRUE, '/item/tuts_coffins', FALSE),
('node_tuts_dagger', 'tuts_dagger', 'Tut’s Dagger', 'artifact', 'Second Floor', 'Tutankhamun Galleries', 614.0, 237.0, TRUE, TRUE, TRUE, '/item/tuts_dagger', FALSE),
('node_tuts_golden_burial_mask', 'tuts_golden_burial_mask', 'Tut’s Golden Burial Mask', 'artifact', 'Second Floor', 'Tutankhamun Galleries', 832.0, 237.0, TRUE, TRUE, TRUE, '/item/tuts_golden_burial_mask', FALSE),
('node_tuts_mummy_bands', 'tuts_mummy_bands', 'Tut’s Mummy Bands', 'artifact', 'Second Floor', 'Tutankhamun Galleries', 1176.0, 277.0, TRUE, TRUE, TRUE, '/item/tuts_mummy_bands', FALSE),
('J1', NULL, 'J1', 'junction', 'First Floor', 'Grand Entrance Hall', 875.0, 2173.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J10', NULL, 'J10', 'junction', 'Between First and Second Floor', 'Grand Stairs', 899.0, 1501.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J11', NULL, 'J11', 'junction', 'Between First and Second Floor', 'Grand Stairs', 763.0, 1501.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J12', NULL, 'J12', 'junction', 'Between First and Second Floor', 'Grand Stairs', 531.0, 1406.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J13', NULL, 'J13', 'junction', 'Between First and Second Floor', 'Grand Stairs', 531.0, 1276.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J14', NULL, 'J14', 'junction', 'Between First and Second Floor', 'Grand Stairs', 531.0, 1088.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J15', NULL, 'J15', 'junction', 'Between First and Second Floor', 'Grand Stairs', 531.0, 900.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J16', NULL, 'J16', 'junction', 'Second Floor', 'Houses of Eternity / Central', 531.0, 735.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J17', NULL, 'J17', 'junction', 'First Floor', 'Grand Entrance Hall', 899.0, 1646.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J18', NULL, 'J18', 'junction', 'Second Floor', 'Greek Roman Hall', 1003.0, 735.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J19', NULL, 'J19', 'junction', 'Second Floor', 'Houses of Eternity / Central', 614.0, 826.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J2', NULL, 'J2', 'junction', 'First Floor', 'Grand Entrance Hall', 875.0, 1921.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J20', NULL, 'J20', 'junction', 'Second Floor', 'Tutankhamun Galleries / Panoramic Area', 832.0, 615.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J21', NULL, 'J21', 'junction', 'Second Floor', 'Tutankhamun Galleries / Panoramic Area', 832.0, 362.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J22', NULL, 'J22', 'junction', 'Second Floor', 'Tutankhamun Galleries / Panoramic Area', 1003.0, 362.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J23', NULL, 'J23', 'junction', 'Second Floor', 'Tutankhamun Galleries / Panoramic Area', 1003.0, 202.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J24', NULL, 'J24', 'junction', 'Second Floor', 'Tutankhamun Galleries / Panoramic Area', 832.0, 525.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J25', NULL, 'J25', 'junction', 'Second Floor', 'Houses of Eternity / Central', 614.0, 735.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J26', NULL, 'J26', 'junction', 'Second Floor', 'Tutankhamun Galleries / Panoramic Area', 832.0, 735.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J27', NULL, 'J27', 'junction', 'Second Floor', 'Houses of Eternity / Central', 531.0, 826.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J28', NULL, 'J28', 'junction', 'Second Floor', 'Tutankhamun Galleries / Panoramic Area', 614.0, 362.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J29', NULL, 'J29', 'junction', 'Second Floor', 'Tutankhamun Galleries / Panoramic Area', 430.0, 277.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J3', NULL, 'J3', 'junction', 'First Floor', 'Facilities / Services', 983.0, 1501.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J30', NULL, 'J30', 'junction', 'Second Floor', 'Tutankhamun Galleries / Panoramic Area', 832.0, 192.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J31', NULL, 'J31', 'junction', 'Second Floor', 'Greek Roman Hall', 1315.0, 671.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J32', NULL, 'J32', 'junction', 'Second Floor', 'Houses of Eternity / Central', 273.0, 671.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J33', NULL, 'J33', 'junction', 'Second Floor', 'Greek Roman Hall', 1156.0, 671.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J34', NULL, 'J34', 'junction', 'Second Floor', 'Houses of Eternity / Central', 384.0, 671.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J35', NULL, 'J35', 'junction', 'First Floor', 'Grand Entrance Hall', 899.0, 1736.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J36', NULL, 'J36', 'junction', 'Between First and Second Floor', 'Grand Stairs', 614.0, 1406.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J37', NULL, 'J37', 'junction', 'First Floor', 'Grand Entrance Hall', 763.0, 1921.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J38', NULL, 'J38', 'junction', 'Second Floor', 'Tutankhamun Galleries / Panoramic Area', 723.0, 735.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J4', NULL, 'J4', 'junction', 'First Floor', 'Grand Entrance Hall', 763.0, 1736.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J5', NULL, 'J5', 'junction', 'Between First and Second Floor', 'Grand Stairs', 763.0, 1406.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J6', NULL, 'J6', 'junction', 'First Floor', 'Facilities / Services', 1156.0, 1501.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J7', NULL, 'J7', 'junction', 'First Floor', 'Facilities / Services', 1315.0, 1501.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J8', NULL, 'J8', 'junction', 'First Floor', 'Facilities / Services', 1315.0, 1646.0, FALSE, FALSE, FALSE, NULL, TRUE),
('J9', NULL, 'J9', 'junction', 'First Floor', 'King Khufu’s Boat Museum', 594.0, 1736.0, FALSE, FALSE, FALSE, NULL, TRUE);

COMMIT;
