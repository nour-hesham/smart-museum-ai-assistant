-- =============================================================================
-- Smart Museum Assistant Kiosk
-- File: 06_validate_tables.sql
-- Purpose: Read-only inventory and row-count validation for the application tables.
-- Usage: Safe to run at any time.
-- Navigation-specific integrity checks are kept in 05_validate_navigation.sql.
-- This file does not modify data.
-- =============================================================================

-- List all public base tables.
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;

-- Current row counts for the eight application tables.
SELECT 'museum_items' AS table_name, COUNT(*) AS row_count FROM museum_items
UNION ALL
SELECT 'map_nodes', COUNT(*) FROM map_nodes
UNION ALL
SELECT 'map_edges', COUNT(*) FROM map_edges
UNION ALL
SELECT 'precomputed_paths', COUNT(*) FROM precomputed_paths
UNION ALL
SELECT 'asr_configurations', COUNT(*) FROM asr_configurations
UNION ALL
SELECT 'accent_groups', COUNT(*) FROM accent_groups
UNION ALL
SELECT 'app_sessions', COUNT(*) FROM app_sessions
UNION ALL
SELECT 'interaction_logs', COUNT(*) FROM interaction_logs
ORDER BY table_name;
