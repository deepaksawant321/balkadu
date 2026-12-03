-- =============================================================================
-- BALKADU · Migration 0017 · Time accounting: "extend today's limit" (increment 6)
--
-- A parent may extend one day's limit with their PIN (PRD US-M7-01 AC1). The extra
-- seconds live on that day's usage row, so they expire with the day and never
-- change the parent's controls.
-- =============================================================================

BEGIN;

ALTER TABLE metering.daily_usage
  ADD COLUMN extra_seconds integer NOT NULL DEFAULT 0 CHECK (extra_seconds BETWEEN 0 AND 14400);

COMMIT;
