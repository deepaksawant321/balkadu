-- =============================================================================
-- BALKADU · Migration 0013 · One source for per-band policy values (review F11)
--
-- Default parent controls, band caps and AI quotas were defined twice: in code
-- (backend family/policy.py) and as platform.config rows that nothing read. Two
-- copies drift; the parent would see one value while another was enforced. The
-- code module is now the only source (version-controlled and unit-tested), so the
-- duplicate rows are removed. Config keeps values that exist only there
-- (rewards.daily_xp_cap, mastery.*, review.sample_rate.*, ...).
-- =============================================================================

BEGIN;

DELETE FROM platform.config
 WHERE key LIKE 'quota.followups.%'
    OR key LIKE 'quota.generations.%'
    OR key LIKE 'time.default_minutes.%';

COMMIT;
