-- =============================================================================
-- Smart Museum Assistant Kiosk
-- Mission 3.9: final interaction/session lifecycle hardening
-- Non-destructive: no navigation/content reset, delete, truncate, or reseed.
-- =============================================================================

BEGIN;

ALTER TABLE app_sessions
  DROP CONSTRAINT IF EXISTS app_sessions_status_check;

ALTER TABLE app_sessions
  ADD CONSTRAINT app_sessions_status_check
  CHECK (status IN ('active', 'completed', 'abandoned', 'expired'));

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
      'cancelled',
      'failed',
      'timed_out',
      'error'
    )
  );

CREATE INDEX IF NOT EXISTS idx_interaction_logs_stale_lifecycle
ON interaction_logs(updated_at)
WHERE processing_status IN ('started', 'transcribed', 'preview_resolved');

CREATE INDEX IF NOT EXISTS idx_app_sessions_stale_lifecycle
ON app_sessions(last_interaction_at)
WHERE status = 'active';

COMMENT ON COLUMN interaction_logs.processing_status IS
'Lifecycle state. Terminal states are clarification, completed, cancelled, failed, timed_out, and legacy error.';

COMMENT ON COLUMN interaction_logs.user_rating IS
'Legacy nullable field retained for schema compatibility only. Version 2.9.0 has no rating UI, endpoint, write path, or evaluation metric.';

COMMIT;
