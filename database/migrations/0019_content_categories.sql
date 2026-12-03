-- =============================================================================
-- BALKADU · Migration 0019 · Content categories for parent-blocked topics (Q-19, US-M4-03)
--
-- Nodes carry the codes a parent can block (family.policy.BLOCKABLE_CATEGORIES). The codes are
-- validated in the API, not by a CHECK, because the list is an [A]ssumption that changes by
-- adding codes. A journey takes its node's categories; the learner-facing catalogue, lookup and
-- recommendations skip nodes overlapping the child's controls.blocked_categories.
-- =============================================================================

BEGIN;

ALTER TABLE content.nodes
  ADD COLUMN categories text[] NOT NULL DEFAULT '{}';

CREATE INDEX nodes_categories_idx ON content.nodes USING gin (categories) WHERE categories <> '{}';

COMMIT;
