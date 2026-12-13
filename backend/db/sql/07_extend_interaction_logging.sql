-- =============================================================================
-- Smart Museum Assistant Kiosk
-- Mission 3.8: Persistent interaction logging and evaluation
-- Purpose: Non-destructively extend app_sessions and interaction_logs.
-- Safe: does not delete, truncate, reseed, or modify navigation data.
-- =============================================================================

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

ALTER TABLE app_sessions
  ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT NOW(),
  ADD COLUMN IF NOT EXISTS last_interaction_at TIMESTAMPTZ;

ALTER TABLE interaction_logs
  ADD COLUMN IF NOT EXISTS request_id UUID,
  ADD COLUMN IF NOT EXISTS audio_duration_seconds FLOAT,
  ADD COLUMN IF NOT EXISTS classifier_model_used TEXT,
  ADD COLUMN IF NOT EXISTS asr_model_used TEXT,
  ADD COLUMN IF NOT EXISTS routing_decision TEXT,
  ADD COLUMN IF NOT EXISTS routing_reason TEXT,
  ADD COLUMN IF NOT EXISTS transcript_reliability_level TEXT,
  ADD COLUMN IF NOT EXISTS transcript_reliability_score FLOAT,
  ADD COLUMN IF NOT EXISTS transcript_reliability_reason TEXT,
  ADD COLUMN IF NOT EXISTS intent_confidence FLOAT,
  ADD COLUMN IF NOT EXISTS resolved_item_id TEXT REFERENCES museum_items(item_id)
    ON UPDATE CASCADE ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS resolved_node_key TEXT REFERENCES map_nodes(node_key)
    ON UPDATE CASCADE ON DELETE SET NULL,
  ADD COLUMN IF NOT EXISTS resolution_method TEXT,
  ADD COLUMN IF NOT EXISTS grounding_status TEXT,
  ADD COLUMN IF NOT EXISTS speech_latency_ms INTEGER,
  ADD COLUMN IF NOT EXISTS preview_latency_ms INTEGER,
  ADD COLUMN IF NOT EXISTS total_latency_ms INTEGER,
  ADD COLUMN IF NOT EXISTS fallback_events JSONB NOT NULL DEFAULT '[]'::jsonb,
  ADD COLUMN IF NOT EXISTS error_code TEXT,
  ADD COLUMN IF NOT EXISTS processing_status TEXT DEFAULT 'started',
  ADD COLUMN IF NOT EXISTS started_at TIMESTAMPTZ DEFAULT NOW(),
  ADD COLUMN IF NOT EXISTS completed_at TIMESTAMPTZ,
  ADD COLUMN IF NOT EXISTS metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT NOW();

UPDATE interaction_logs
SET request_id = gen_random_uuid()
WHERE request_id IS NULL;

UPDATE interaction_logs
SET fallback_events = jsonb_build_array(fallback_type)
WHERE fallback_type IS NOT NULL
  AND fallback_type <> 'none'
  AND (fallback_events IS NULL OR fallback_events = '[]'::jsonb);

ALTER TABLE interaction_logs
  ALTER COLUMN request_id SET DEFAULT gen_random_uuid(),
  ALTER COLUMN request_id SET NOT NULL;

-- Preserve historical values while allowing the current three-intent API names.
ALTER TABLE app_sessions
  DROP CONSTRAINT IF EXISTS app_sessions_status_check;

ALTER TABLE app_sessions
  ADD CONSTRAINT app_sessions_status_check
  CHECK (status IN ('active', 'completed', 'abandoned'));

ALTER TABLE interaction_logs
  DROP CONSTRAINT IF EXISTS interaction_logs_intent_check;

ALTER TABLE interaction_logs
  ADD CONSTRAINT interaction_logs_intent_check
  CHECK (
    intent IS NULL OR intent IN (
      'information',
      'directions',
      'map',
      'map_only',
      'exhibit_info',
      'facility_info',
      'unknown'
    )
  );

ALTER TABLE interaction_logs
  DROP CONSTRAINT IF EXISTS interaction_logs_processing_status_check;

ALTER TABLE interaction_logs
  ADD CONSTRAINT interaction_logs_processing_status_check
  CHECK (
    processing_status IN (
      'started',
      'transcribed',
      'preview_resolved',
      'clarification',
      'completed',
      'error'
    )
  );

ALTER TABLE interaction_logs
  DROP CONSTRAINT IF EXISTS interaction_logs_transcript_reliability_level_check;

ALTER TABLE interaction_logs
  ADD CONSTRAINT interaction_logs_transcript_reliability_level_check
  CHECK (
    transcript_reliability_level IS NULL OR
    transcript_reliability_level IN ('usable', 'uncertain', 'unusable')
  );

CREATE UNIQUE INDEX IF NOT EXISTS uq_interaction_logs_request_id
ON interaction_logs(request_id);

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

CREATE INDEX IF NOT EXISTS idx_app_sessions_last_interaction
ON app_sessions(last_interaction_at DESC);

COMMENT ON COLUMN interaction_logs.user_rating IS
'Legacy nullable field retained for schema compatibility. Mission 3.8 exposes no rating UI or rating endpoint; new rows leave this value NULL.';

COMMIT;
