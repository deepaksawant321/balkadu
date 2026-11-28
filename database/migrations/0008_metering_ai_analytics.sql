-- =============================================================================
-- BALKADU · Migration 0008 · Metering (quotas, budgets), AI usage & billing
--                            records, first-party analytics
-- =============================================================================

BEGIN;

-- =============================================================================
-- AI · model price book, prompt registry, call ledger
-- =============================================================================

-- Price history per model so historical costs stay correct after repricing.
CREATE TABLE ai.model_prices (
  provider              text        NOT NULL CHECK (provider IN ('vertex_gemini','gemini_api','fallback','fake')),
  model                 text        NOT NULL,
  effective_from        timestamptz NOT NULL,
  effective_to          timestamptz,
  usd_per_mtok_input    numeric(10,4) NOT NULL CHECK (usd_per_mtok_input >= 0),
  usd_per_mtok_output   numeric(10,4) NOT NULL CHECK (usd_per_mtok_output >= 0),
  usd_per_mtok_cached   numeric(10,4) NOT NULL DEFAULT 0 CHECK (usd_per_mtok_cached >= 0),
  batch_discount        numeric(4,3) NOT NULL DEFAULT 0 CHECK (batch_discount BETWEEN 0 AND 1),
  PRIMARY KEY (provider, model, effective_from),
  CHECK (effective_to IS NULL OR effective_to > effective_from)
);

-- Prompt registry metadata (templates live in the repo; hashes pin what ran)
CREATE TABLE ai.prompt_versions (
  task           text        NOT NULL CHECK (task ~ '^[a-z_]+(\.[a-z_]+)*$'),   -- e.g. 'journey.outline_understand'
  version        text        NOT NULL CHECK (version ~ '^v\d+(\.\d+)?$'),
  template_sha256 bytea      NOT NULL,
  schema_sha256  bytea       NOT NULL,
  status         text        NOT NULL DEFAULT 'candidate' CHECK (status IN ('candidate','active','retired')),
  eval_summary   jsonb       NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(eval_summary) = 'object'),
  created_at     timestamptz NOT NULL DEFAULT now(),
  activated_at   timestamptz,
  PRIMARY KEY (task, version)
);

CREATE UNIQUE INDEX prompt_versions_one_active_idx ON ai.prompt_versions (task) WHERE status = 'active';

-- Every model call (FR-P1-03): the AI usage and billing record of truth.
-- No prompts or outputs stored; profile_id is pseudonymous and deliberately has
-- NO FK so cost history survives profile erasure (the deletion job nulls it).
CREATE TABLE ai.calls (
  id               uuid        NOT NULL DEFAULT platform.uuid_generate_v7(),
  created_at       timestamptz NOT NULL DEFAULT now(),
  task             text        NOT NULL,
  prompt_version   text,
  provider         text        NOT NULL,
  model            text        NOT NULL,
  mode             text        NOT NULL DEFAULT 'online' CHECK (mode IN ('online','batch','stream')),
  profile_id       uuid,
  age_band         text        CHECK (age_band IN ('5-8','9-12','13-17','18+')),
  journey_id       uuid,
  job_id           uuid,
  request_id       text,
  tokens_input     integer     NOT NULL DEFAULT 0 CHECK (tokens_input >= 0),
  tokens_output    integer     NOT NULL DEFAULT 0 CHECK (tokens_output >= 0),
  tokens_cached    integer     NOT NULL DEFAULT 0 CHECK (tokens_cached >= 0),
  latency_ms       integer     CHECK (latency_ms >= 0),
  outcome          text        NOT NULL CHECK (outcome IN ('ok','schema_invalid','repaired','safety_blocked','timeout','rate_limited','provider_error','budget_denied','cache_hit')),
  attempt          smallint    NOT NULL DEFAULT 1 CHECK (attempt BETWEEN 1 AND 5),
  cost_usd         numeric(12,6) NOT NULL DEFAULT 0 CHECK (cost_usd >= 0),
  fx_usd_inr       numeric(8,4)  NOT NULL CHECK (fx_usd_inr > 0),
  cost_inr         numeric(12,4) GENERATED ALWAYS AS (round(cost_usd * fx_usd_inr, 4)) STORED,
  error_code       text,
  PRIMARY KEY (id, created_at)
) PARTITION BY RANGE (created_at);

CREATE INDEX calls_task_time_idx    ON ai.calls (task, created_at DESC);
CREATE INDEX calls_profile_time_idx ON ai.calls (profile_id, created_at DESC) WHERE profile_id IS NOT NULL;
CREATE INDEX calls_journey_idx      ON ai.calls (journey_id) WHERE journey_id IS NOT NULL;

-- =============================================================================
-- METERING · quotas, budgets, cost rollups
-- =============================================================================

-- Daily per-profile usage, reconciled nightly from Redis counters (FR-P5-01, BR-TIM)
CREATE TABLE metering.daily_usage (
  profile_id        uuid     NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  usage_date        date     NOT NULL,          -- IST
  active_seconds    integer  NOT NULL DEFAULT 0 CHECK (active_seconds BETWEEN 0 AND 86400),
  followups_used    smallint NOT NULL DEFAULT 0 CHECK (followups_used >= 0),
  generations_used  smallint NOT NULL DEFAULT 0 CHECK (generations_used >= 0),
  grades_used       smallint NOT NULL DEFAULT 0 CHECK (grades_used >= 0),
  ai_cost_inr       numeric(10,4) NOT NULL DEFAULT 0 CHECK (ai_cost_inr >= 0),
  updated_at        timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (profile_id, usage_date)
);

CREATE INDEX daily_usage_date_idx ON metering.daily_usage (usage_date);

-- Budgets (FR-P5-02): global and per-task caps; checked by the AI gateway
CREATE TABLE metering.budgets (
  scope        text          NOT NULL CHECK (scope IN ('global','task','band')),
  scope_key    text          NOT NULL DEFAULT '*',
  period       text          NOT NULL CHECK (period IN ('day','month')),
  limit_inr    numeric(12,2) NOT NULL CHECK (limit_inr > 0),
  alert_ratios numeric(3,2)[] NOT NULL DEFAULT ARRAY[0.5,0.8,1.0]::numeric(3,2)[],
  action_at_limit text        NOT NULL DEFAULT 'library_only' CHECK (action_at_limit IN ('library_only','alert_only')),
  updated_at   timestamptz   NOT NULL DEFAULT now(),
  PRIMARY KEY (scope, scope_key, period)
);

-- Daily cost rollup for dashboards (kept after raw ai.calls partitions age out)
CREATE TABLE metering.daily_ai_cost (
  usage_date       date          NOT NULL,
  task             text          NOT NULL,
  provider         text          NOT NULL,
  model            text          NOT NULL,
  age_band         text          NOT NULL DEFAULT 'n/a',
  calls            integer       NOT NULL CHECK (calls >= 0),
  tokens_input     bigint        NOT NULL CHECK (tokens_input >= 0),
  tokens_output    bigint        NOT NULL CHECK (tokens_output >= 0),
  tokens_cached    bigint        NOT NULL DEFAULT 0 CHECK (tokens_cached >= 0),
  cost_inr         numeric(14,4) NOT NULL CHECK (cost_inr >= 0),
  PRIMARY KEY (usage_date, task, provider, model, age_band)
);

-- Daily KPI: AI cost per active learner (FR-P5-03)
CREATE TABLE metering.daily_kpis (
  usage_date             date          PRIMARY KEY,
  active_learners        integer       NOT NULL CHECK (active_learners >= 0),
  ai_cost_inr            numeric(14,4) NOT NULL CHECK (ai_cost_inr >= 0),
  library_hit_rate       numeric(5,4)  CHECK (library_hit_rate BETWEEN 0 AND 1),
  generations            integer       NOT NULL DEFAULT 0,
  computed_at            timestamptz   NOT NULL DEFAULT now()
);

-- =============================================================================
-- ANALYTICS · first-party product events (PRD §10.2), pseudonymous, no free text
-- =============================================================================
CREATE TABLE analytics.events (
  id            uuid        NOT NULL DEFAULT platform.uuid_generate_v7(),
  occurred_at   timestamptz NOT NULL,         -- client time (may be late for offline events)
  received_at   timestamptz NOT NULL DEFAULT now(),   -- server time = partition key
  event_name    text        NOT NULL CHECK (event_name ~ '^[a-z][a-z0-9_]{2,60}$'),
  profile_id    uuid,                         -- pseudonymous; no FK (erasure job deletes rows)
  account_role  text        CHECK (account_role IN ('adult','parent','child','teen','teacher','staff','guest')),
  age_band      text        CHECK (age_band IN ('5-8','9-12','13-17','18+')),
  language      text        CHECK (language IN ('en','hi','mr')),
  channel       text        CHECK (channel IN ('consumer','school')),
  client        text        CHECK (client IN ('web','pwa','android','server')),
  props         jsonb       NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(props) = 'object' AND pg_column_size(props) < 4096),
  PRIMARY KEY (id, received_at)
) PARTITION BY RANGE (received_at);

CREATE INDEX events_name_time_idx    ON analytics.events (event_name, received_at DESC);
CREATE INDEX events_profile_time_idx ON analytics.events (profile_id, received_at DESC) WHERE profile_id IS NOT NULL;

SELECT platform.ensure_monthly_partitions('ai.calls', 1, 3);
SELECT platform.ensure_monthly_partitions('analytics.events', 1, 3);

COMMIT;
