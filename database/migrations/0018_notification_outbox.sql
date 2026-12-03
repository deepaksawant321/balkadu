-- =============================================================================
-- BALKADU · Migration 0018 · Notification outbox (increment 6, P9)
--
-- `notifications.messages` becomes the outbox. A message holds a template name and
-- identifiers only (no names, no text): the dispatcher looks the recipient and the
-- child's display name up when it sends, so a deleted profile leaves nothing here.
-- `dedupe_key` makes enqueueing idempotent (for example one alert per safety case).
-- =============================================================================

BEGIN;

ALTER TABLE notifications.messages
  ADD COLUMN params     jsonb    NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(params) = 'object'),
  ADD COLUMN dedupe_key text,
  ADD COLUMN attempts   smallint NOT NULL DEFAULT 0 CHECK (attempts >= 0);

CREATE UNIQUE INDEX messages_dedupe_idx ON notifications.messages (account_id, template, dedupe_key)
  WHERE dedupe_key IS NOT NULL;
CREATE INDEX messages_queue_idx ON notifications.messages (created_at) WHERE status = 'queued';

COMMIT;
