-- =============================================================================
-- BALKADU · Migration 0005 · Learning intelligence (evidence, mastery,
--                            diagnostics) and Rewards (XP ledger, badges, goals)
-- =============================================================================

BEGIN;

-- =============================================================================
-- INTELLIGENCE
-- =============================================================================

-- Learning evidence: one row per scored, mastery-eligible observation (FR-M4-03).
-- Append-only; invalidation sets invalidated_at and triggers a mastery recompute.
CREATE TABLE intelligence.evidence (
  id                  uuid        NOT NULL DEFAULT platform.uuid_generate_v7(),
  occurred_at         timestamptz NOT NULL,     -- when the learner answered (client time, validated)
  recorded_at         timestamptz NOT NULL DEFAULT now(),   -- server time = partition key
  evidence_date       date        NOT NULL,     -- IST calendar date (spaced-evidence rule)
  profile_id          uuid        NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  skill_id            uuid        NOT NULL,
  skill_kind          text        GENERATED ALWAYS AS ('skill') STORED,
  source              text        NOT NULL CHECK (source IN ('attempt','explain_back','diagnostic','review')),
  attempt_id          uuid,
  attempt_created_at  timestamptz,
  correct             boolean     NOT NULL,
  first_attempt       boolean     NOT NULL,
  hints_used          smallint    NOT NULL DEFAULT 0 CHECK (hints_used BETWEEN 0 AND 2),
  time_ms             integer     CHECK (time_ms >= 0),
  difficulty          smallint    NOT NULL CHECK (difficulty BETWEEN 1 AND 5),
  weight              numeric(4,3) NOT NULL DEFAULT 1 CHECK (weight > 0 AND weight <= 1),
  content_version     integer     NOT NULL,
  invalidated_at      timestamptz,
  PRIMARY KEY (id, recorded_at),
  FOREIGN KEY (skill_id, skill_kind) REFERENCES content.nodes (id, kind),
  FOREIGN KEY (attempt_id, attempt_created_at) REFERENCES activities.attempts (id, created_at) ON DELETE CASCADE,
  CHECK ((attempt_id IS NULL) = (attempt_created_at IS NULL))
) PARTITION BY RANGE (recorded_at);

CREATE INDEX evidence_profile_skill_idx ON intelligence.evidence (profile_id, skill_id, occurred_at DESC);
CREATE INDEX evidence_attempt_idx       ON intelligence.evidence (attempt_id) WHERE attempt_id IS NOT NULL;

-- Current mastery per learner per skill (FR-M4-04/05). Derived, recomputable from evidence.
CREATE TABLE intelligence.mastery (
  profile_id          uuid        NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  skill_id            uuid        NOT NULL,
  skill_kind          text        GENERATED ALWAYS AS ('skill') STORED,
  score               numeric(5,2) NOT NULL DEFAULT 0 CHECK (score BETWEEN 0 AND 100),
  state               text        NOT NULL DEFAULT 'not_started'
                      CHECK (state IN ('not_started','learning','practising','mastered','fading')),
  evidence_count      integer     NOT NULL DEFAULT 0 CHECK (evidence_count >= 0),
  distinct_days       smallint    NOT NULL DEFAULT 0 CHECK (distinct_days >= 0),
  first_evidence_at   timestamptz,
  last_evidence_at    timestamptz,
  mastered_at         timestamptz,
  model_version       text        NOT NULL,      -- e.g. 'elo-v1'
  params              jsonb       NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(params) = 'object'),
  updated_at          timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (profile_id, skill_id),
  FOREIGN KEY (skill_id, skill_kind) REFERENCES content.nodes (id, kind),
  -- state/score consistency (PRD FR-M4-05)
  CHECK (state <> 'not_started' OR evidence_count = 0),
  CHECK (state <> 'learning'    OR score < 50),
  CHECK (state <> 'practising'  OR (score >= 50 AND (score < 80 OR distinct_days < 2))),
  CHECK (state <> 'mastered'    OR (score >= 80 AND distinct_days >= 2 AND mastered_at IS NOT NULL)),
  CHECK (state <> 'fading'      OR mastered_at IS NOT NULL)
);

CREATE INDEX mastery_profile_state_idx ON intelligence.mastery (profile_id, state);
CREATE INDEX mastery_fading_candidates_idx ON intelligence.mastery (last_evidence_at) WHERE state = 'mastered';
CREATE INDEX mastery_skill_idx ON intelligence.mastery (skill_id, state);   -- class heatmaps (P2)

CREATE TRIGGER mastery_updated_at BEFORE UPDATE ON intelligence.mastery
  FOR EACH ROW EXECUTE FUNCTION platform.set_updated_at();

-- State transitions (reports, rewards, analytics)
CREATE TABLE intelligence.mastery_transitions (
  id           uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  profile_id   uuid        NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  skill_id     uuid        NOT NULL REFERENCES content.nodes(id),
  from_state   text        NOT NULL,
  to_state     text        NOT NULL,
  score        numeric(5,2) NOT NULL,
  occurred_at  timestamptz NOT NULL DEFAULT now(),
  CHECK (from_state <> to_state)
);

CREATE INDEX mastery_transitions_profile_idx ON intelligence.mastery_transitions (profile_id, occurred_at DESC);

-- Open-topic exploration without mastery (FR-M4-02)
CREATE TABLE intelligence.explored_topics (
  profile_id        uuid        NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  node_id           uuid        NOT NULL REFERENCES content.nodes(id) ON DELETE CASCADE,
  first_explored_at timestamptz NOT NULL DEFAULT now(),
  last_explored_at  timestamptz NOT NULL DEFAULT now(),
  journeys_count    integer     NOT NULL DEFAULT 1 CHECK (journeys_count >= 1),
  PRIMARY KEY (profile_id, node_id)
);

-- Pre/post diagnostics for the pilot learning-gain metric (FR-M4-09, G1)
CREATE TABLE intelligence.diagnostics (
  id           uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  profile_id   uuid        NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  node_id      uuid        NOT NULL REFERENCES content.nodes(id),   -- chapter or skill
  phase        text        NOT NULL CHECK (phase IN ('pre','post')),
  score        smallint    NOT NULL CHECK (score >= 0),
  max_score    smallint    NOT NULL CHECK (max_score > 0),
  item_results jsonb       NOT NULL CHECK (jsonb_typeof(item_results) = 'array'),
  taken_at     timestamptz NOT NULL DEFAULT now(),
  CHECK (score <= max_score),
  UNIQUE (profile_id, node_id, phase)
);

-- =============================================================================
-- REWARDS
-- =============================================================================

-- Level curve: total XP needed to reach level L = 50·L·(L−1)
-- (L1 = 0, L2 = 100, L3 = 300, L4 = 600 …), i.e. each level needs 100·(L−1) more.
CREATE OR REPLACE FUNCTION rewards.level_for_xp(xp integer)
RETURNS smallint
LANGUAGE sql
IMMUTABLE
PARALLEL SAFE
AS $$
  SELECT GREATEST(1, floor((1 + sqrt(1 + 0.08 * GREATEST(xp, 0))) / 2))::smallint;
$$;

-- Materialised balance per profile; updated by the ledger trigger.
CREATE TABLE rewards.profile_rewards (
  profile_id    uuid        PRIMARY KEY REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  xp_total      integer     NOT NULL DEFAULT 0 CHECK (xp_total >= 0),
  level         smallint    NOT NULL DEFAULT 1 CHECK (level >= 1),
  level_floor   smallint    NOT NULL DEFAULT 1 CHECK (level_floor >= 1),  -- displayed level never drops for under-13s
  updated_at    timestamptz NOT NULL DEFAULT now()
);

-- Double-entry-style immutable ledger. Corrections are new rows that reverse old ones.
CREATE TABLE rewards.xp_ledger (
  id            uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  profile_id    uuid        NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  occurred_at   timestamptz NOT NULL DEFAULT now(),
  ist_date      date        NOT NULL,          -- original event date (daily cap, offline sync)
  amount        integer     NOT NULL CHECK (amount <> 0 AND amount BETWEEN -500 AND 500),
  reason        text        NOT NULL CHECK (reason IN (
                  'journey_completed','item_correct_first','item_correct_second','explain_back',
                  'skill_mastered','review_completed','correction')),
  source_type   text        NOT NULL CHECK (source_type IN ('journey_session','attempt','mastery','review','ledger')),
  source_id     uuid        NOT NULL,
  reverses_id   uuid        UNIQUE REFERENCES rewards.xp_ledger(id) ON DELETE CASCADE,
  CHECK ((reason = 'correction') = (reverses_id IS NOT NULL)),
  CHECK (reason = 'correction' OR amount > 0)
);

-- Idempotent awards: one award per reason per source
CREATE UNIQUE INDEX xp_ledger_award_once_idx ON rewards.xp_ledger (profile_id, reason, source_id)
  WHERE reason <> 'correction';
CREATE INDEX xp_ledger_profile_day_idx ON rewards.xp_ledger (profile_id, ist_date);

COMMENT ON TABLE rewards.xp_ledger IS
  'XP only for learning events (BR-RWD-1). Never UPDATE or DELETE rows; insert a correction instead.';

-- Ledger guard: daily cap on positive XP (BR-RWD-2) and balance maintenance.
-- The API locks rewards.profile_rewards FOR UPDATE before inserting, which
-- serialises awards per profile.
CREATE OR REPLACE FUNCTION rewards.apply_ledger_entry()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
  cap      integer := COALESCE((SELECT (value #>> '{}')::int FROM platform.config WHERE key = 'rewards.daily_xp_cap'), 300);
  day_sum  integer;
  new_total integer;
BEGIN
  IF NEW.amount > 0 THEN
    SELECT COALESCE(sum(amount), 0) INTO day_sum
    FROM rewards.xp_ledger
    WHERE profile_id = NEW.profile_id AND ist_date = NEW.ist_date AND amount > 0;
    IF day_sum + NEW.amount > cap THEN
      RAISE EXCEPTION 'daily XP cap % reached for profile %', cap, NEW.profile_id
        USING ERRCODE = 'check_violation', HINT = 'xp_daily_cap';
    END IF;
  END IF;

  INSERT INTO rewards.profile_rewards (profile_id) VALUES (NEW.profile_id)
  ON CONFLICT (profile_id) DO NOTHING;

  UPDATE rewards.profile_rewards
  SET xp_total    = GREATEST(0, xp_total + NEW.amount),
      level       = rewards.level_for_xp(GREATEST(0, xp_total + NEW.amount)),
      level_floor = GREATEST(level_floor, rewards.level_for_xp(GREATEST(0, xp_total + NEW.amount))),
      updated_at  = now()
  WHERE profile_id = NEW.profile_id
  RETURNING xp_total INTO new_total;

  RETURN NEW;
END;
$$;

CREATE TRIGGER xp_ledger_apply BEFORE INSERT ON rewards.xp_ledger
  FOR EACH ROW EXECUTE FUNCTION rewards.apply_ledger_entry();

CREATE OR REPLACE FUNCTION rewards.xp_ledger_immutable()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  RAISE EXCEPTION 'rewards.xp_ledger is append-only; insert a correction instead'
    USING ERRCODE = 'integrity_constraint_violation';
END;
$$;

-- UPDATE is always blocked. DELETE is not trigger-guarded because rows must
-- disappear when a profile is erased (FK cascade); the app role has no DELETE grant.
CREATE TRIGGER xp_ledger_no_update BEFORE UPDATE ON rewards.xp_ledger
  FOR EACH ROW EXECUTE FUNCTION rewards.xp_ledger_immutable();

-- Badge catalogue (FR-M5-04)
CREATE TABLE rewards.badges (
  code         text        PRIMARY KEY CHECK (code ~ '^[a-z0-9_]{3,40}$'),
  title        platform.i18n_text NOT NULL,
  description  platform.i18n_text NOT NULL,
  criteria     jsonb       NOT NULL CHECK (jsonb_typeof(criteria) = 'object'),
  bands        text[]      NOT NULL DEFAULT ARRAY['5-8','9-12','13-17','18+']
               CHECK (bands <@ ARRAY['5-8','9-12','13-17','18+']::text[] AND cardinality(bands) > 0),
  art_key      text        NOT NULL,
  sort_order   smallint    NOT NULL DEFAULT 0,
  active       boolean     NOT NULL DEFAULT true
);

CREATE TABLE rewards.profile_badges (
  profile_id   uuid        NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  badge_code   text        NOT NULL REFERENCES rewards.badges(code),
  awarded_at   timestamptz NOT NULL DEFAULT now(),
  source_id    uuid,
  seen_at      timestamptz,                    -- celebration shown once (S-RWD-03)
  PRIMARY KEY (profile_id, badge_code)
);

-- Weekly goals (FR-M5-05); week starts Monday IST
CREATE TABLE rewards.weekly_goals (
  profile_id   uuid        NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  week_start   date        NOT NULL CHECK (extract(isodow FROM week_start) = 1),
  target       smallint    NOT NULL CHECK (target BETWEEN 1 AND 14),
  achieved     smallint    NOT NULL DEFAULT 0 CHECK (achieved >= 0),
  achieved_at  timestamptz,
  PRIMARY KEY (profile_id, week_start)
);

-- Optional streaks (13+ and adults; off for under-13s, FR-M5-06)
CREATE TABLE rewards.streaks (
  profile_id        uuid     PRIMARY KEY REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  current_days      integer  NOT NULL DEFAULT 0 CHECK (current_days >= 0),
  longest_days      integer  NOT NULL DEFAULT 0 CHECK (longest_days >= 0),
  last_active_date  date,
  freezes_available smallint NOT NULL DEFAULT 1 CHECK (freezes_available BETWEEN 0 AND 2),
  CHECK (longest_days >= current_days)
);

SELECT platform.ensure_monthly_partitions('intelligence.evidence', 1, 3);

COMMIT;
