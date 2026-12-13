-- =============================================================================
-- Smart Museum Assistant Kiosk
-- File: 00_create_schema.sql
-- Purpose: Create the extension, tables, constraints, and indexes.
-- Usage: New database setup or intentional schema recreation only.
-- This file does not seed data or generate navigation paths.
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ============================================================
-- 1. museum_items
-- Stores only QR/basic-info/RAG items.
-- ============================================================

CREATE TABLE IF NOT EXISTS museum_items (
  id SERIAL PRIMARY KEY,

  item_id TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  alternative_names JSONB DEFAULT '[]'::jsonb,

  item_type TEXT NOT NULL CHECK (
    item_type IN ('artifact', 'hall')
  ),

  category TEXT,

  floor TEXT,
  hall TEXT,
  map_location TEXT,
  position_on_map TEXT,

  image_url TEXT,
  thumbnail_url TEXT,

  qr_basic_info JSONB NOT NULL,
  full_document TEXT NOT NULL,

  tags JSONB DEFAULT '[]'::jsonb,
  related_items JSONB DEFAULT '[]'::jsonb,

  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_museum_items_item_id
ON museum_items(item_id);

CREATE INDEX IF NOT EXISTS idx_museum_items_name
ON museum_items(name);


-- ============================================================
-- 2. map_nodes
-- Stores all map coordinate points except kiosks.
-- Includes QR items, destination-only x items, and junctions.
-- ============================================================

CREATE TABLE IF NOT EXISTS map_nodes (
  node_id SERIAL PRIMARY KEY,

  node_key TEXT UNIQUE NOT NULL,

  item_id TEXT REFERENCES museum_items(item_id)
    ON UPDATE CASCADE
    ON DELETE SET NULL,

  label TEXT NOT NULL,

  node_type TEXT NOT NULL CHECK (
    node_type IN (
      'artifact',
      'hall',
      'facility',
      'junction'
    )
  ),

  floor TEXT,
  zone_or_hall TEXT,

  x_coord FLOAT NOT NULL,
  y_coord FLOAT NOT NULL,

  has_qr BOOLEAN DEFAULT FALSE,
  can_be_current_location BOOLEAN DEFAULT FALSE,
  can_be_destination BOOLEAN DEFAULT TRUE,
  is_navigation_only BOOLEAN NOT NULL DEFAULT FALSE,

  qr_code_url TEXT,

  notes TEXT,

  created_at TIMESTAMPTZ DEFAULT NOW(),

  CONSTRAINT chk_qr_current_location
  CHECK (
    can_be_current_location = FALSE
    OR has_qr = TRUE
  )
);

CREATE INDEX IF NOT EXISTS idx_map_nodes_node_key
ON map_nodes(node_key);

CREATE INDEX IF NOT EXISTS idx_map_nodes_item_id
ON map_nodes(item_id);

CREATE INDEX IF NOT EXISTS idx_map_nodes_destination
ON map_nodes(can_be_destination);


-- ============================================================
-- 3. map_edges
-- Stores walkable connections between map nodes.
-- ============================================================

CREATE TABLE IF NOT EXISTS map_edges (
  edge_id SERIAL PRIMARY KEY,

  from_node_key TEXT NOT NULL REFERENCES map_nodes(node_key)
    ON UPDATE CASCADE
    ON DELETE CASCADE,

  to_node_key TEXT NOT NULL REFERENCES map_nodes(node_key)
    ON UPDATE CASCADE
    ON DELETE CASCADE,

  weight FLOAT NOT NULL DEFAULT 1,

  bidirectional BOOLEAN DEFAULT TRUE,

  edge_type TEXT DEFAULT 'walkable',

  instructions TEXT,

  created_at TIMESTAMPTZ DEFAULT NOW(),

  CONSTRAINT chk_no_self_edge
  CHECK (from_node_key <> to_node_key),

  CONSTRAINT uq_map_edge
  UNIQUE (from_node_key, to_node_key)
);

CREATE INDEX IF NOT EXISTS idx_map_edges_from
ON map_edges(from_node_key);

CREATE INDEX IF NOT EXISTS idx_map_edges_to
ON map_edges(to_node_key);


-- ============================================================
-- 4. precomputed_paths
-- Stores ready-made shortest paths from scanned QR node to destination.
-- ============================================================

CREATE TABLE IF NOT EXISTS precomputed_paths (
  path_id SERIAL PRIMARY KEY,

  from_node_key TEXT NOT NULL REFERENCES map_nodes(node_key)
    ON UPDATE CASCADE
    ON DELETE CASCADE,

  to_node_key TEXT NOT NULL REFERENCES map_nodes(node_key)
    ON UPDATE CASCADE
    ON DELETE CASCADE,

  path_node_keys JSONB NOT NULL,

  instructions_text TEXT,

  total_weight FLOAT,

  created_at TIMESTAMPTZ DEFAULT NOW(),

  CONSTRAINT uq_precomputed_path
  UNIQUE (from_node_key, to_node_key)
);

CREATE INDEX IF NOT EXISTS idx_precomputed_paths_from_to
ON precomputed_paths(from_node_key, to_node_key);


-- ============================================================
-- 5. asr_configurations
-- Stores ASR model/config names.
-- ============================================================

CREATE TABLE IF NOT EXISTS asr_configurations (
  config_id SERIAL PRIMARY KEY,

  config_name TEXT UNIQUE NOT NULL,
  model_type TEXT NOT NULL,
  model_variant TEXT,
  adapter_path TEXT,
  notes TEXT,

  created_at TIMESTAMPTZ DEFAULT NOW()
);


-- ============================================================
-- 6. accent_groups
-- Stores accent labels and maps them to ASR config.
-- ============================================================

CREATE TABLE IF NOT EXISTS accent_groups (
  accent_id SERIAL PRIMARY KEY,

  accent_label TEXT UNIQUE NOT NULL,

  config_id INTEGER REFERENCES asr_configurations(config_id)
    ON UPDATE CASCADE
    ON DELETE SET NULL,

  confidence_threshold FLOAT DEFAULT 0.70,

  notes TEXT,

  created_at TIMESTAMPTZ DEFAULT NOW()
);


-- ============================================================
-- 7. app_sessions
-- Stores visitor session state for scan + voice flow.
-- ============================================================

CREATE TABLE IF NOT EXISTS app_sessions (
  session_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

  started_at TIMESTAMPTZ DEFAULT NOW(),
  ended_at TIMESTAMPTZ,
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  last_interaction_at TIMESTAMPTZ,

  current_item_id TEXT REFERENCES museum_items(item_id)
    ON UPDATE CASCADE
    ON DELETE SET NULL,

  current_node_key TEXT REFERENCES map_nodes(node_key)
    ON UPDATE CASCADE
    ON DELETE SET NULL,

  last_intent TEXT,
  last_destination_node_key TEXT REFERENCES map_nodes(node_key)
    ON UPDATE CASCADE
    ON DELETE SET NULL,

  status TEXT DEFAULT 'active' CHECK (
    status IN ('active', 'completed', 'abandoned')
  )
);


-- ============================================================
-- 8. interaction_logs
-- Stores system evaluation and visitor interaction logs.
-- ============================================================

CREATE TABLE IF NOT EXISTS interaction_logs (
  log_id SERIAL PRIMARY KEY,
  request_id UUID UNIQUE NOT NULL DEFAULT gen_random_uuid(),

  session_id UUID REFERENCES app_sessions(session_id)
    ON UPDATE CASCADE
    ON DELETE SET NULL,

  timestamp TIMESTAMPTZ DEFAULT NOW(),
  started_at TIMESTAMPTZ DEFAULT NOW(),
  completed_at TIMESTAMPTZ,
  updated_at TIMESTAMPTZ DEFAULT NOW(),

  scanned_item_id TEXT REFERENCES museum_items(item_id)
    ON UPDATE CASCADE
    ON DELETE SET NULL,

  current_node_key TEXT REFERENCES map_nodes(node_key)
    ON UPDATE CASCADE
    ON DELETE SET NULL,

  destination_node_key TEXT REFERENCES map_nodes(node_key)
    ON UPDATE CASCADE
    ON DELETE SET NULL,

  accent_label TEXT,
  accent_confidence FLOAT,

  asr_config_id INTEGER REFERENCES asr_configurations(config_id)
    ON UPDATE CASCADE
    ON DELETE SET NULL,

  audio_duration_seconds FLOAT,
  classifier_model_used TEXT,
  asr_model_used TEXT,
  routing_decision TEXT,
  routing_reason TEXT,

  transcript TEXT,
  transcript_quality BOOLEAN,
  transcript_reliability_level TEXT CHECK (
    transcript_reliability_level IS NULL OR
    transcript_reliability_level IN ('usable', 'uncertain', 'unusable')
  ),
  transcript_reliability_score FLOAT,
  transcript_reliability_reason TEXT,

  intent TEXT CHECK (
    intent IS NULL OR intent IN (
      'information',
      'directions',
      'map',
      'map_only',
      'exhibit_info',
      'facility_info',
      'unknown'
    )
  ),
  intent_confidence FLOAT,

  entity_name TEXT,
  entity_type TEXT,
  resolved_item_id TEXT REFERENCES museum_items(item_id)
    ON UPDATE CASCADE
    ON DELETE SET NULL,
  resolved_node_key TEXT REFERENCES map_nodes(node_key)
    ON UPDATE CASCADE
    ON DELETE SET NULL,
  resolution_method TEXT,

  response_type TEXT CHECK (
    response_type IS NULL OR response_type IN (
      'rag',
      'deterministic',
      'navigation',
      'map',
      'clarification',
      'error'
    )
  ),

  response_text TEXT,
  grounding_status TEXT,

  speech_latency_ms INTEGER,
  preview_latency_ms INTEGER,
  response_latency_ms INTEGER,
  total_latency_ms INTEGER,

  fallback_type TEXT,
  fallback_events JSONB NOT NULL DEFAULT '[]'::jsonb,
  error_code TEXT,
  processing_status TEXT NOT NULL DEFAULT 'started' CHECK (
    processing_status IN (
      'started',
      'transcribed',
      'preview_resolved',
      'clarification',
      'completed',
      'cancelled',
      'failed',
      'timed_out',
      'error'
    )
  ),

  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,

  -- Retained only for backward schema compatibility. Mission 3.8 exposes no
  -- rating UI or rating endpoint, so application-created rows leave it NULL.
  user_rating SMALLINT CHECK (user_rating BETWEEN 1 AND 5)
);

CREATE INDEX IF NOT EXISTS idx_interaction_logs_session_timestamp
ON interaction_logs(session_id, timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_interaction_logs_status
ON interaction_logs(processing_status);

CREATE INDEX IF NOT EXISTS idx_interaction_logs_intent
ON interaction_logs(intent);

CREATE INDEX IF NOT EXISTS idx_interaction_logs_fallback
ON interaction_logs(fallback_type);

CREATE INDEX IF NOT EXISTS idx_interaction_logs_routing
ON interaction_logs(routing_decision);

CREATE INDEX IF NOT EXISTS idx_interaction_logs_grounding
ON interaction_logs(grounding_status);
