-- =============================================================================
-- Smart Museum Assistant Kiosk
-- File: 01_create_views.sql
-- Purpose: Recreate the read-only helper views used by the backend.
-- Usage: Run after 00_create_schema.sql for a new database, or when views change.
-- This file does not modify table data.
-- =============================================================================

-- Remove old versions if they exist
DROP VIEW IF EXISTS v_interaction_evaluation;
DROP VIEW IF EXISTS v_navigation_paths;
DROP VIEW IF EXISTS v_item_nodes;
DROP VIEW IF EXISTS v_destination_nodes;
DROP VIEW IF EXISTS v_qr_nodes;

-- ============================================================
-- 1. QR / current-location nodes
-- These are nodes that can become "You are here" after scanning QR.
-- ============================================================

CREATE VIEW v_qr_nodes AS
SELECT
    mn.node_id,
    mn.node_key,
    mn.item_id,
    mn.label,
    mn.node_type,
    mn.floor,
    mn.zone_or_hall,
    mn.x_coord,
    mn.y_coord,
    mn.has_qr,
    mn.can_be_current_location,
    mn.can_be_destination,
    mn.qr_code_url
FROM map_nodes mn
WHERE mn.can_be_current_location = TRUE
ORDER BY mn.node_key;

-- ============================================================
-- 2. Destination nodes
-- These are nodes the visitor can ask directions to.
-- Includes artifacts, halls, facilities, and entrance.
-- Does NOT include junctions.
-- ============================================================

CREATE VIEW v_destination_nodes AS
SELECT
    mn.node_id,
    mn.node_key,
    mn.item_id,
    mn.label,
    mn.node_type,
    mn.floor,
    mn.zone_or_hall,
    mn.x_coord,
    mn.y_coord,
    mn.can_be_destination
FROM map_nodes mn
WHERE mn.can_be_destination = TRUE
ORDER BY mn.node_type, mn.label;

-- ============================================================
-- 3. Item nodes
-- Joins museum item data with its map coordinate.
-- Used by backend for item pages and QR pages.
-- ============================================================

CREATE VIEW v_item_nodes AS
SELECT
    mi.id AS museum_item_db_id,
    mi.item_id,
    mi.name,
    mi.alternative_names,
    mi.item_type,
    mi.category,
    mi.floor AS item_floor,
    mi.hall AS item_hall,
    mi.map_location,
    mi.position_on_map,
    mi.image_url,
    mi.thumbnail_url,
    mi.qr_basic_info,
    mi.full_document,
    mi.tags,
    mi.related_items,

    mn.node_id,
    mn.node_key,
    mn.label AS node_label,
    mn.node_type,
    mn.floor AS node_floor,
    mn.zone_or_hall,
    mn.x_coord,
    mn.y_coord,
    mn.has_qr,
    mn.can_be_current_location,
    mn.can_be_destination,
    mn.qr_code_url
FROM museum_items mi
LEFT JOIN map_nodes mn
    ON mi.item_id = mn.item_id
ORDER BY mi.item_id;

-- ============================================================
-- 4. Navigation paths
-- Joins precomputed path data with readable start/destination labels.
-- Used by backend directions endpoint.
-- ============================================================

CREATE VIEW v_navigation_paths AS
SELECT
    pp.path_id,
    pp.from_node_key,
    from_node.label AS from_label,
    from_node.node_type AS from_node_type,
    from_node.item_id AS from_item_id,
    from_node.x_coord AS from_x_coord,
    from_node.y_coord AS from_y_coord,

    pp.to_node_key,
    to_node.label AS to_label,
    to_node.node_type AS to_node_type,
    to_node.item_id AS to_item_id,
    to_node.x_coord AS to_x_coord,
    to_node.y_coord AS to_y_coord,

    pp.path_node_keys,
    pp.instructions_text,
    pp.total_weight
FROM precomputed_paths pp
JOIN map_nodes from_node
    ON pp.from_node_key = from_node.node_key
JOIN map_nodes to_node
    ON pp.to_node_key = to_node.node_key
ORDER BY pp.from_node_key, pp.to_node_key;

-- ============================================================
-- 5. Interaction evaluation view (Mission 3.8)
-- ============================================================

CREATE OR REPLACE VIEW v_interaction_evaluation AS
SELECT
    il.log_id,
    il.request_id,
    il.session_id,
    il.timestamp,
    il.processing_status,
    il.current_node_key,
    il.destination_node_key,
    il.accent_label,
    il.accent_confidence,
    il.classifier_model_used,
    il.asr_model_used,
    il.routing_decision,
    il.routing_reason,
    il.transcript,
    il.transcript_quality,
    il.transcript_reliability_level,
    il.transcript_reliability_score,
    il.intent,
    il.intent_confidence,
    il.resolved_item_id,
    il.resolved_node_key,
    il.entity_name,
    il.entity_type,
    il.resolution_method,
    il.response_type,
    il.grounding_status,
    il.fallback_type,
    il.fallback_events,
    il.error_code,
    il.speech_latency_ms,
    il.preview_latency_ms,
    il.response_latency_ms,
    il.total_latency_ms,
    il.started_at,
    il.completed_at,
    s.started_at AS session_started_at,
    s.ended_at AS session_ended_at,
    s.status AS session_status
FROM interaction_logs il
LEFT JOIN app_sessions s ON s.session_id = il.session_id;
