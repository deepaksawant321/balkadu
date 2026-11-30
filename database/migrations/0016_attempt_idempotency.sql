-- =============================================================================
-- BALKADU · Migration 0016 · Idempotent attempt submission (Activities, increment 3)
--
-- Attempts made offline are synced later and may be sent more than once (FR-M3-07).
-- Each submission carries an Idempotency-Key chosen by the app. The first result is
-- stored here and returned again for a repeat with the same key and body; the same
-- key with a different body is refused. activities.attempts is partitioned, so it
-- can't hold this uniqueness itself.
--
-- Rows hold no learner text (the result has scores and feedback only) and are
-- purged after 30 days by the nightly maintenance job.
-- =============================================================================

BEGIN;

CREATE TABLE activities.attempt_requests (
  profile_id       uuid        NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  idempotency_key  text        NOT NULL CHECK (idempotency_key ~ '^[A-Za-z0-9_-]{8,64}$'),
  request_sha256   bytea       NOT NULL CHECK (length(request_sha256) = 32),
  result           jsonb       NOT NULL CHECK (jsonb_typeof(result) = 'object'),
  created_at       timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (profile_id, idempotency_key)
);

CREATE INDEX attempt_requests_created_idx ON activities.attempt_requests (created_at);

COMMIT;
