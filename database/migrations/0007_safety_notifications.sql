-- =============================================================================
-- BALKADU · Migration 0007 · Safety (moderation, cases) and Notifications
-- =============================================================================

BEGIN;

-- =============================================================================
-- SAFETY
-- =============================================================================

-- Moderation decisions on learner free text and AI output (FR-P3-01).
-- Stores categories/scores, NOT the text itself (the text lives with its owner
-- record, e.g. studio.followups, and follows that record's retention).
CREATE TABLE safety.moderation_events (
  id            uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  created_at    timestamptz NOT NULL DEFAULT now(),
  profile_id    uuid        REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  surface       text        NOT NULL CHECK (surface IN ('learn_anything','followup','explain_back','ai_output')),
  direction     text        NOT NULL CHECK (direction IN ('input','output')),
  tier          text        NOT NULL CHECK (tier IN ('T1','T2','T3','T4')),
  categories    text[]      NOT NULL DEFAULT '{}',
  scores        jsonb       NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(scores) = 'object'),
  pii_detected  boolean     NOT NULL DEFAULT false,
  action        text        NOT NULL CHECK (action IN ('allowed','blocked','redirected','safety_protocol','failed_closed')),
  related_type  text,
  related_id    uuid,
  ai_call_id    uuid
);

CREATE INDEX moderation_events_profile_idx ON safety.moderation_events (profile_id, created_at DESC);
CREATE INDEX moderation_events_blocked_idx ON safety.moderation_events (created_at)
  WHERE action <> 'allowed';

-- Safety and content cases (J9, FR-P3-03). Must survive profile deletion when
-- under legal hold, so the profile FK is SET NULL and a pseudonymous ref is kept.
CREATE TABLE safety.cases (
  id                  uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  source              text        NOT NULL CHECK (source IN ('learner_report','parent_report','classifier','staff','content_report')),
  priority            text        NOT NULL CHECK (priority IN ('P1','P2','P3')),
  category            text        NOT NULL CHECK (category IN ('self_harm','abuse','sexual','violence','contact_attempt','personal_data','wrong_content','inappropriate_content','other')),
  status              text        NOT NULL DEFAULT 'open' CHECK (status IN ('open','acknowledged','actioned','closed')),
  profile_id          uuid        REFERENCES family.learner_profiles(id) ON DELETE SET NULL,
  subject_ref         bytea,                    -- HMAC(profile_id)
  reporter_account_id uuid        REFERENCES identity.accounts(id) ON DELETE SET NULL,
  target_type         text        CHECK (target_type IN ('journey','item','followup','moderation_event','profile')),
  target_id           uuid,
  description         text        CHECK (char_length(description) <= 1000),
  assigned_to         uuid        REFERENCES identity.accounts(id) ON DELETE SET NULL,
  opened_at           timestamptz NOT NULL DEFAULT now(),
  sla_due_at          timestamptz NOT NULL,
  acknowledged_at     timestamptz,
  closed_at           timestamptz,
  resolution          text        CHECK (resolution IN ('content_unpublished','policy_updated','parent_contacted','no_issue','escalated_external','other')),
  parent_notified_at  timestamptz,
  legal_hold          boolean     NOT NULL DEFAULT false,
  retain_until        date,
  CHECK ((status = 'closed') = (closed_at IS NOT NULL)),
  CHECK (status = 'open' OR acknowledged_at IS NOT NULL)
);

CREATE INDEX cases_queue_idx   ON safety.cases (priority, sla_due_at) WHERE status IN ('open','acknowledged');
CREATE INDEX cases_profile_idx ON safety.cases (profile_id) WHERE profile_id IS NOT NULL;
CREATE INDEX cases_target_idx  ON safety.cases (target_type, target_id);

-- =============================================================================
-- NOTIFICATIONS (no message bodies stored)
-- =============================================================================
CREATE TABLE notifications.preferences (
  account_id        uuid        PRIMARY KEY REFERENCES identity.accounts(id) ON DELETE CASCADE,
  weekly_report     boolean     NOT NULL DEFAULT true,
  product_updates   boolean     NOT NULL DEFAULT false,
  learning_reminders boolean    NOT NULL DEFAULT false,   -- adults/teens opt-in only (FR-P9-03)
  unsubscribed_all_at timestamptz,
  updated_at        timestamptz NOT NULL DEFAULT now()
);

CREATE TRIGGER notification_prefs_updated_at BEFORE UPDATE ON notifications.preferences
  FOR EACH ROW EXECUTE FUNCTION platform.set_updated_at();

CREATE TABLE notifications.messages (
  id                  uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  account_id          uuid        REFERENCES identity.accounts(id) ON DELETE SET NULL,
  channel             text        NOT NULL CHECK (channel IN ('email','sms')),
  template            text        NOT NULL,     -- e.g. 'weekly_report.v1', 'otp.v1'
  locale              platform.lang_code NOT NULL,
  status              text        NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','sent','delivered','bounced','failed','suppressed')),
  provider            text,
  provider_message_id text,
  error_code          text,
  created_at          timestamptz NOT NULL DEFAULT now(),
  sent_at             timestamptz
);

CREATE INDEX messages_account_idx ON notifications.messages (account_id, created_at DESC);
CREATE INDEX messages_retention_idx ON notifications.messages (created_at);

COMMIT;
