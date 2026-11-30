-- =============================================================================
-- BALKADU · Migration 0015 · Generation job context (Studio generation, increment 2)
--
-- A generation job needs what the request already decided: the topic node the new
-- journey will hang under, the target difficulty, and whether it opens in guided
-- mode (homework-copy intent). Keeping these on the job lets the job run after the
-- request, in its own transactions.
-- =============================================================================

BEGIN;

ALTER TABLE studio.generation_jobs
  ADD COLUMN node_id    uuid     REFERENCES content.nodes(id) ON DELETE SET NULL,
  ADD COLUMN difficulty smallint NOT NULL DEFAULT 2 CHECK (difficulty BETWEEN 1 AND 5),
  ADD COLUMN guided     boolean  NOT NULL DEFAULT false;

-- One open job per learner at a time (a second request returns the open one).
CREATE UNIQUE INDEX generation_jobs_one_open_idx ON studio.generation_jobs (profile_id)
  WHERE status IN ('queued','stage1','stage2','validating');

COMMIT;
