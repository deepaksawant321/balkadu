-- =============================================================================
-- BALKADU · Migration 0004 · Studio (journey sessions, generation jobs,
--                            follow-ups) and Activities (attempt history)
-- =============================================================================

BEGIN;

-- =============================================================================
-- STUDIO
-- =============================================================================

-- A learner working through a journey (resume support, FR-M2-13)
CREATE TABLE studio.journey_sessions (
  id                uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  profile_id        uuid        NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  journey_id        uuid        NOT NULL REFERENCES content.journeys(id) ON DELETE RESTRICT,
  journey_version   integer     NOT NULL,
  origin            text        NOT NULL CHECK (origin IN ('catalogue','search','recommendation','free_text','assignment','review')),
  assignment_id     uuid,                    -- schools.assignments (P2); FK added in 0006
  language          platform.lang_code NOT NULL,
  current_step      smallint    NOT NULL DEFAULT 1 CHECK (current_step BETWEEN 1 AND 7),
  current_item      smallint    CHECK (current_item BETWEEN 1 AND 20),
  status            text        NOT NULL DEFAULT 'in_progress' CHECK (status IN ('in_progress','completed','abandoned')),
  items_scored      smallint    NOT NULL DEFAULT 0 CHECK (items_scored >= 0),
  items_correct     smallint    NOT NULL DEFAULT 0 CHECK (items_correct >= 0),
  started_at        timestamptz NOT NULL DEFAULT now(),
  last_activity_at  timestamptz NOT NULL DEFAULT now(),
  completed_at      timestamptz,
  FOREIGN KEY (journey_id, journey_version) REFERENCES content.journey_versions (journey_id, version),
  CHECK (items_correct <= items_scored),
  CHECK ((status = 'completed') = (completed_at IS NOT NULL))
);

CREATE UNIQUE INDEX journey_sessions_one_open_idx
  ON studio.journey_sessions (profile_id, journey_id) WHERE status = 'in_progress';
CREATE INDEX journey_sessions_recent_idx
  ON studio.journey_sessions (profile_id, last_activity_at DESC);

-- AI generation jobs for library misses. requested_topic is learner free text:
-- kept 90 days max for minors (retention job), never sent to analytics.
CREATE TABLE studio.generation_jobs (
  id               uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  profile_id       uuid        REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  requested_topic  text        NOT NULL CHECK (char_length(requested_topic) <= 300),
  normalized_topic text,
  language         platform.lang_code NOT NULL,
  age_band         platform.age_band  NOT NULL,
  status           text        NOT NULL DEFAULT 'queued'
                   CHECK (status IN ('queued','stage1','stage2','validating','completed','failed','blocked','cancelled')),
  journey_id       uuid        REFERENCES content.journeys(id) ON DELETE SET NULL,
  failure_code     text,
  allowance_refunded boolean   NOT NULL DEFAULT false,
  cost_inr         numeric(12,4) NOT NULL DEFAULT 0 CHECK (cost_inr >= 0),
  created_at       timestamptz NOT NULL DEFAULT now(),
  stage1_ready_at  timestamptz,
  finished_at      timestamptz
);

CREATE INDEX generation_jobs_profile_idx ON studio.generation_jobs (profile_id, created_at DESC);
CREATE INDEX generation_jobs_open_idx    ON studio.generation_jobs (created_at) WHERE status IN ('queued','stage1','stage2','validating');

-- Journey-scoped follow-up questions (FR-M2-09…11). Parent-visible for 9–12.
CREATE TABLE studio.followups (
  id                  uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  session_id          uuid        NOT NULL REFERENCES studio.journey_sessions(id) ON DELETE CASCADE,
  profile_id          uuid        NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  step                smallint    NOT NULL CHECK (step BETWEEN 1 AND 7),
  question            text        NOT NULL CHECK (char_length(question) BETWEEN 1 AND 200),
  answer              text        CHECK (char_length(answer) <= 2000),
  status              text        NOT NULL CHECK (status IN ('answered','blocked','redirected','failed','safety_protocol')),
  allowance_consumed  boolean     NOT NULL,
  ai_call_id          uuid,
  created_at          timestamptz NOT NULL DEFAULT now(),
  CHECK (status <> 'answered' OR answer IS NOT NULL),
  CHECK (status = 'answered' OR NOT allowance_consumed)   -- BR-AI-3
);

CREATE INDEX followups_session_idx ON studio.followups (session_id, created_at);
CREATE INDEX followups_profile_idx ON studio.followups (profile_id, created_at DESC);

-- =============================================================================
-- ACTIVITIES · attempt history (append-only, partitioned monthly)
-- =============================================================================
CREATE TABLE activities.attempts (
  id                 uuid        NOT NULL DEFAULT platform.uuid_generate_v7(),
  created_at         timestamptz NOT NULL DEFAULT now(),
  answered_at        timestamptz NOT NULL,     -- client time of answer (offline sync), server-validated
  profile_id         uuid        NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  session_id         uuid        REFERENCES studio.journey_sessions(id) ON DELETE CASCADE,
  item_id            uuid        NOT NULL REFERENCES content.items(id),
  attempt_no         smallint    NOT NULL CHECK (attempt_no BETWEEN 1 AND 2),
  response           jsonb       NOT NULL CHECK (jsonb_typeof(response) = 'object'),
  is_correct         boolean,                  -- NULL for flashcards / ungraded explain-back
  score              smallint    CHECK (score BETWEEN 0 AND 3),
  hints_used         smallint    NOT NULL DEFAULT 0 CHECK (hints_used BETWEEN 0 AND 2),
  time_ms            integer     CHECK (time_ms BETWEEN 0 AND 3600000),
  key_status_at_attempt text     NOT NULL CHECK (key_status_at_attempt IN ('verified','unverified','rejected')),
  counts_for_mastery boolean     NOT NULL,     -- false when key unverified (BR-CNT-3) or rapid-guess
  content_version    integer     NOT NULL,
  source             text        NOT NULL DEFAULT 'journey' CHECK (source IN ('journey','review','diagnostic','assignment')),
  excluded_at        timestamptz,              -- item later invalidated / learner report upheld
  PRIMARY KEY (id, created_at),
  CHECK (NOT counts_for_mastery OR key_status_at_attempt = 'verified')
) PARTITION BY RANGE (created_at);

CREATE INDEX attempts_profile_time_idx ON activities.attempts (profile_id, created_at DESC);
CREATE INDEX attempts_item_idx         ON activities.attempts (item_id);
CREATE INDEX attempts_session_idx      ON activities.attempts (session_id) WHERE session_id IS NOT NULL;

-- Explain-it-back AI grading (FR-M3-05)
CREATE TABLE activities.gradings (
  attempt_id          uuid        NOT NULL,
  attempt_created_at  timestamptz NOT NULL,
  rubric_score        smallint    NOT NULL CHECK (rubric_score BETWEEN 0 AND 3),
  confidence          numeric(4,3) NOT NULL CHECK (confidence BETWEEN 0 AND 1),
  counted             boolean     NOT NULL,     -- confidence ≥ threshold at grading time
  feedback            jsonb       NOT NULL CHECK (jsonb_typeof(feedback) = 'object'),
  prompt_version      text        NOT NULL,
  model               text        NOT NULL,
  ai_call_id          uuid,
  created_at          timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (attempt_id, attempt_created_at),
  FOREIGN KEY (attempt_id, attempt_created_at) REFERENCES activities.attempts (id, created_at) ON DELETE CASCADE
);

SELECT platform.ensure_monthly_partitions('activities.attempts', 1, 3);

COMMIT;
