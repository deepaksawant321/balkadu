-- =============================================================================
-- BALKADU · Migration 0012 · Under-13s get human-reviewed content only (review F5, D-012)
--
-- 1. Published journeys for the 5–8 and 9–12 bands must be `library_reviewed`
--    (extends BR-CNT-1 from 5–8 to all under-13s).
-- 2. No AI generation jobs for under-13 bands, and no AI follow-ups for under-13
--    learners: automated validation is not enough for children (the generator and
--    verifier share errors), and moderation checks safety, not correctness.
-- 3. MVP quota defaults for 9–12 set to zero to match.
-- 4. Human-review sampling of auto-validated content (13+ and adults) with an
--    error-rate view, so the quality of `library_auto` is measured, not assumed.
-- =============================================================================

BEGIN;

-- 1 ---------------------------------------------------------------------------
ALTER TABLE content.journeys
  ADD CONSTRAINT journeys_under13_reviewed_only
  CHECK (age_band NOT IN ('5-8','9-12') OR status <> 'published' OR source = 'library_reviewed');

-- 2 ---------------------------------------------------------------------------
ALTER TABLE studio.generation_jobs
  ADD CONSTRAINT generation_jobs_not_under13
  CHECK (age_band NOT IN ('5-8','9-12'));

CREATE OR REPLACE FUNCTION studio.refuse_under13_followup()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pg_temp
AS $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM family.learner_profiles
    WHERE id = NEW.profile_id AND current_band IN ('5-8','9-12')
  ) THEN
    RAISE EXCEPTION 'AI follow-ups are off for under-13 learners (D-012)'
      USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER followups_not_under13 BEFORE INSERT ON studio.followups
  FOR EACH ROW EXECUTE FUNCTION studio.refuse_under13_followup();

-- 3 ---------------------------------------------------------------------------
UPDATE platform.config SET value = '0', description = 'Daily AI follow-ups, 9–12: off in the MVP (D-012)'
  WHERE key = 'quota.followups.9-12.default';
UPDATE platform.config SET value = '0', description = 'Band cap, 9–12: off in the MVP (D-012)'
  WHERE key = 'quota.followups.9-12.max';
UPDATE platform.config SET value = '0', description = 'New journeys per day, 9–12: off, reviewed library only (D-012)'
  WHERE key = 'quota.generations.9-12';

INSERT INTO platform.config (key, value, description) VALUES
  ('review.sample_rate.library_auto', '0.05', 'Share of published library_auto journey versions sent to human review (D-012)')
ON CONFLICT (key) DO NOTHING;

COMMENT ON TABLE controls.child_controls IS
  'Band caps (under-13s 0 follow-ups and no generation, D-012; 13-17 max 15) are enforced in the API (family.policy.BAND_CAPS) because they depend on the current band; studio constraints are the backstop.';

-- 4 ---------------------------------------------------------------------------
ALTER TABLE content.review_tasks DROP CONSTRAINT review_tasks_reason_check;
ALTER TABLE content.review_tasks ADD CONSTRAINT review_tasks_reason_check
  CHECK (reason IN ('pilot_syllabus','popular','low_confidence','learner_report','language_qa','reverification',
                    'quality_sample'));

-- Deterministic sampling: a journey version is in the sample iff its hash falls under the
-- rate, so each version is decided once and re-running never draws it again.
CREATE OR REPLACE FUNCTION content.queue_review_samples(p_rate numeric DEFAULT NULL)
RETURNS int
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  rate numeric := coalesce(
    p_rate,
    (SELECT (value #>> '{}')::numeric FROM platform.config WHERE key = 'review.sample_rate.library_auto'),
    0.05);
  n int;
BEGIN
  IF rate < 0 OR rate > 1 THEN
    RAISE EXCEPTION 'sample rate must be between 0 and 1';
  END IF;
  INSERT INTO content.review_tasks (journey_id, journey_version, reason, priority)
  SELECT j.id, j.current_version, 'quality_sample', 4
  FROM content.journeys j
  WHERE j.source = 'library_auto'
    AND j.status = 'published'
    AND (abs(hashtext(j.id::text || ':' || j.current_version)) % 10000) < rate * 10000
    AND NOT EXISTS (
      SELECT 1 FROM content.review_tasks t
      WHERE t.journey_id = j.id AND t.journey_version = j.current_version
        AND (t.reason = 'quality_sample' OR t.status IN ('open','in_progress')));
  GET DIAGNOSTICS n = ROW_COUNT;
  RETURN n;
END;
$$;

-- Error rate of auto-validated content found by sampling (G5): edited or rejected = wrong.
CREATE VIEW content.quality_sample_stats AS
SELECT date_trunc('month', decided_at)::date                                AS month,
       count(*)                                                             AS reviewed,
       count(*) FILTER (WHERE status IN ('edited','rejected'))              AS found_wrong,
       round(count(*) FILTER (WHERE status IN ('edited','rejected'))::numeric / count(*), 3) AS error_rate
FROM content.review_tasks
WHERE reason = 'quality_sample' AND decided_at IS NOT NULL
GROUP BY 1;

REVOKE ALL ON FUNCTION content.queue_review_samples(numeric) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION content.queue_review_samples(numeric) TO balkadu_app;
GRANT SELECT ON content.quality_sample_stats TO balkadu_app, balkadu_readonly;

COMMIT;
