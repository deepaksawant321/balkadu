-- =============================================================================
-- BALKADU · Migration 0009 · Erasure procedures, retention jobs, privileges
--
-- Erasure design: a learner profile is the root of all learning data, so
-- DELETE FROM family.learner_profiles cascades through every module. Records that
-- must outlive the subject (consent evidence, safety cases under hold, AI cost
-- ledger, audit log) keep only pseudonymous references and have their FKs set
-- to NULL. Tables without FKs to profiles (analytics, ai.calls, idempotency) are
-- cleaned explicitly here.
-- =============================================================================

BEGIN;

-- -----------------------------------------------------------------------------
-- Erase one learner profile (hard delete). SECURITY DEFINER so the app role can
-- call it without holding DELETE on every table.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION platform.erase_profile(p_profile uuid, p_reason text, p_actor uuid DEFAULT NULL)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_exists boolean;
BEGIN
  SELECT true INTO v_exists FROM family.learner_profiles WHERE id = p_profile FOR UPDATE;
  IF NOT FOUND THEN
    RETURN;   -- idempotent
  END IF;

  -- tables that reference the profile without FKs
  UPDATE ai.calls SET profile_id = NULL WHERE profile_id = p_profile;
  DELETE FROM analytics.events WHERE profile_id = p_profile;
  DELETE FROM platform.idempotency_keys WHERE actor_ref = p_profile;

  -- revoke live sessions before the cascade removes them (audit clarity)
  UPDATE identity.sessions
     SET revoked_at = now(), revoke_reason = 'profile_deleted'
   WHERE (learner_profile_id = p_profile OR active_profile_id = p_profile) AND revoked_at IS NULL;

  -- the cascade: controls, credentials, sessions, journeys, follow-ups, attempts,
  -- gradings, evidence, mastery, rewards, memberships, moderation, usage, …
  DELETE FROM family.learner_profiles WHERE id = p_profile;

  INSERT INTO platform.audit_log (actor_type, actor_ref, action, resource_type, resource_ref, reason_code)
  VALUES (CASE WHEN p_actor IS NULL THEN 'job' ELSE 'account' END, p_actor,
          'profile.erased', 'learner_profile', p_profile, p_reason);
END;
$$;

-- -----------------------------------------------------------------------------
-- Erase an adult account. Child profiles must be erased first (PRD J10, MVP).
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION platform.erase_account(p_account uuid, p_reason text, p_actor uuid DEFAULT NULL)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  v_self uuid;
BEGIN
  PERFORM 1 FROM identity.accounts WHERE id = p_account FOR UPDATE;
  IF NOT FOUND THEN
    RETURN;
  END IF;

  IF EXISTS (SELECT 1 FROM family.learner_profiles WHERE owner_account_id = p_account AND kind = 'child') THEN
    RAISE EXCEPTION 'account % still owns child profiles; erase or transfer them first', p_account
      USING ERRCODE = 'foreign_key_violation';
  END IF;

  SELECT id INTO v_self FROM family.learner_profiles WHERE owner_account_id = p_account AND kind = 'self';
  IF v_self IS NOT NULL THEN
    PERFORM platform.erase_profile(v_self, p_reason, p_actor);
  END IF;

  DELETE FROM platform.idempotency_keys WHERE actor_ref = p_account;
  DELETE FROM identity.accounts WHERE id = p_account;   -- cascades sessions, pins, roles, guardianships, prefs

  INSERT INTO platform.audit_log (actor_type, actor_ref, action, resource_type, resource_ref, reason_code)
  VALUES (CASE WHEN p_actor IS NULL THEN 'job' ELSE 'account' END, p_actor,
          'account.erased', 'account', p_account, p_reason);
END;
$$;

-- -----------------------------------------------------------------------------
-- Execute deletion requests whose grace period has passed (called by Celery Beat)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION platform.process_due_deletions(p_limit int DEFAULT 100)
RETURNS int
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  r     record;
  done  int := 0;
BEGIN
  FOR r IN
    SELECT * FROM platform.deletion_requests
    WHERE status = 'scheduled' AND grace_until <= now()
    ORDER BY grace_until
    LIMIT p_limit
    FOR UPDATE SKIP LOCKED
  LOOP
    BEGIN
      UPDATE platform.deletion_requests SET status = 'executing' WHERE id = r.id;
      IF r.subject_type = 'profile' THEN
        PERFORM platform.erase_profile(r.subject_id, r.reason, r.requested_by);
      ELSE
        PERFORM platform.erase_account(r.subject_id, r.reason, r.requested_by);
      END IF;
      UPDATE platform.deletion_requests SET status = 'completed', executed_at = now() WHERE id = r.id;
      done := done + 1;
    EXCEPTION WHEN OTHERS THEN
      UPDATE platform.deletion_requests SET status = 'failed', error = SQLERRM WHERE id = r.id;
    END;
  END LOOP;
  RETURN done;
END;
$$;

-- -----------------------------------------------------------------------------
-- Retention policy (values are proposals pending legal review, BR-PRV-5/6)
-- Returns a JSON summary of rows affected; run nightly.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION platform.run_retention()
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
  n       int;
  summary jsonb := '{}'::jsonb;
BEGIN
  -- 1. Minors' AI conversations: 90 days (BR-PRV-5)
  DELETE FROM studio.followups f
   USING family.learner_profiles p
   WHERE f.profile_id = p.id AND p.kind = 'child' AND f.created_at < now() - interval '90 days';
  GET DIAGNOSTICS n = ROW_COUNT; summary := summary || jsonb_build_object('followups_minor', n);

  -- 2. Generation jobs (contain learner free text): 90 days
  DELETE FROM studio.generation_jobs WHERE created_at < now() - interval '90 days';
  GET DIAGNOSTICS n = ROW_COUNT; summary := summary || jsonb_build_object('generation_jobs', n);

  -- 3. Moderation events: 180 days unless referenced by an open or held case
  DELETE FROM safety.moderation_events m
   WHERE m.created_at < now() - interval '180 days'
     AND NOT EXISTS (
       SELECT 1 FROM safety.cases c
       WHERE c.target_type = 'moderation_event' AND c.target_id = m.id
         AND (c.status <> 'closed' OR c.legal_hold));
  GET DIAGNOSTICS n = ROW_COUNT; summary := summary || jsonb_build_object('moderation_events', n);

  -- 4. Closed safety cases past retention and not on hold
  DELETE FROM safety.cases
   WHERE status = 'closed' AND NOT legal_hold AND retain_until IS NOT NULL AND retain_until < current_date;
  GET DIAGNOSTICS n = ROW_COUNT; summary := summary || jsonb_build_object('safety_cases', n);

  -- 5. Consent records of erased subjects past their legal retention
  DELETE FROM family.consent_records
   WHERE profile_id IS NULL AND retain_until < current_date;
  GET DIAGNOSTICS n = ROW_COUNT; summary := summary || jsonb_build_object('consent_records', n);

  -- 6. Notification log: 180 days
  DELETE FROM notifications.messages WHERE created_at < now() - interval '180 days';
  GET DIAGNOSTICS n = ROW_COUNT; summary := summary || jsonb_build_object('messages', n);

  -- 7. Dead sessions: 30 days after expiry/revocation
  DELETE FROM identity.sessions
   WHERE COALESCE(revoked_at, expires_at) < now() - interval '30 days';
  GET DIAGNOSTICS n = ROW_COUNT; summary := summary || jsonb_build_object('sessions', n);

  -- 8. Expired idempotency keys and published outbox rows (7 days)
  DELETE FROM platform.idempotency_keys WHERE expires_at < now();
  GET DIAGNOSTICS n = ROW_COUNT; summary := summary || jsonb_build_object('idempotency_keys', n);
  DELETE FROM platform.outbox WHERE published_at < now() - interval '7 days';
  GET DIAGNOSTICS n = ROW_COUNT; summary := summary || jsonb_build_object('outbox', n);

  -- 9. Child profiles stuck in pending consent for 7 days: erase immediately
  PERFORM platform.erase_profile(p.id, 'pending_consent_expired', NULL)
     FROM family.learner_profiles p
    WHERE p.status = 'pending_consent' AND p.created_at < now() - interval '7 days';

  -- 10. Inactive child profiles (12 months): schedule erasure with 30-day grace.
  --     The parent notice is sent by the notifications job when the request appears.
  INSERT INTO platform.deletion_requests (subject_type, subject_id, reason, grace_until)
  SELECT 'profile', p.id, 'inactivity', now() + interval '30 days'
    FROM family.learner_profiles p
   WHERE p.kind = 'child'
     AND COALESCE(p.last_active_at, p.created_at) < now() - interval '12 months'
     AND NOT EXISTS (SELECT 1 FROM platform.deletion_requests d
                     WHERE d.subject_type = 'profile' AND d.subject_id = p.id
                       AND d.status IN ('scheduled','executing'));
  GET DIAGNOSTICS n = ROW_COUNT; summary := summary || jsonb_build_object('inactivity_scheduled', n);

  -- 11. Partition-level retention
  summary := summary || jsonb_build_object(
    'analytics_partitions_dropped', platform.drop_partitions_older_than('analytics.events', 13),
    'ai_call_partitions_dropped',   platform.drop_partitions_older_than('ai.calls', 24),
    'audit_partitions_dropped',     platform.drop_partitions_older_than('platform.audit_log', 36));

  -- 12. Keep future partitions ready
  PERFORM platform.ensure_monthly_partitions(t, 0, 3)
     FROM unnest(ARRAY['platform.audit_log','activities.attempts','intelligence.evidence',
                       'ai.calls','analytics.events']::regclass[]) AS t;

  RETURN summary;
END;
$$;

-- -----------------------------------------------------------------------------
-- Privileges
-- -----------------------------------------------------------------------------
DO $$
DECLARE
  s text;
BEGIN
  FOREACH s IN ARRAY ARRAY['platform','identity','family','controls','content','validation','studio',
                           'activities','intelligence','rewards','schools','safety','notifications',
                           'metering','ai','analytics']
  LOOP
    EXECUTE format('GRANT USAGE ON SCHEMA %I TO balkadu_app, balkadu_readonly', s);
    EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA %I TO balkadu_app', s);
    EXECUTE format('GRANT SELECT ON ALL TABLES IN SCHEMA %I TO balkadu_readonly', s);
    EXECUTE format('GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA %I TO balkadu_app', s);
    EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA %I GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO balkadu_app', s);
    EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA %I GRANT SELECT ON TABLES TO balkadu_readonly', s);
  END LOOP;
END$$;

-- Append-only and erasure-only tables: the app may not rewrite history directly
REVOKE UPDATE, DELETE ON platform.audit_log FROM balkadu_app;
GRANT  INSERT ON platform.audit_log TO balkadu_audit_writer;
REVOKE UPDATE, DELETE ON rewards.xp_ledger FROM balkadu_app;
REVOKE DELETE ON family.consent_records FROM balkadu_app;
REVOKE DELETE ON family.learner_profiles, identity.accounts FROM balkadu_app;   -- only via erase_* functions
REVOKE DELETE ON activities.attempts, intelligence.evidence FROM balkadu_app;    -- exclude/invalidate instead
REVOKE UPDATE, DELETE ON ai.calls FROM balkadu_app;

-- Read-only role never sees free text written by learners
REVOKE SELECT ON studio.followups, studio.generation_jobs FROM balkadu_readonly;

-- Erasure and retention functions: only the app role (not readonly)
REVOKE EXECUTE ON FUNCTION platform.erase_profile(uuid, text, uuid),
                           platform.erase_account(uuid, text, uuid),
                           platform.process_due_deletions(int),
                           platform.run_retention() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION platform.erase_profile(uuid, text, uuid),
                          platform.erase_account(uuid, text, uuid),
                          platform.process_due_deletions(int),
                          platform.run_retention() TO balkadu_app;

COMMIT;
