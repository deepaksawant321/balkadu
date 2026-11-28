-- =============================================================================
-- BALKADU · Migration 0001 · Extensions, roles, schemas, platform kernel
-- Target: PostgreSQL 16+ (Cloud SQL), pgvector 0.7+
-- Run as the migration owner role (balkadu_owner). Idempotent where practical.
-- =============================================================================

BEGIN;

-- -----------------------------------------------------------------------------
-- Extensions
-- -----------------------------------------------------------------------------
-- (no pgcrypto: UUIDv7 uses the core gen_random_uuid() as its entropy source)
CREATE EXTENSION IF NOT EXISTS citext;     -- case-insensitive email/usernames
CREATE EXTENSION IF NOT EXISTS vector;     -- pgvector embeddings
CREATE EXTENSION IF NOT EXISTS pg_trgm;    -- fuzzy topic/catalogue search

-- -----------------------------------------------------------------------------
-- Roles (NOLOGIN group roles; login users are granted membership out of band,
-- passwords never live in migrations)
-- -----------------------------------------------------------------------------
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'balkadu_app') THEN
    CREATE ROLE balkadu_app NOLOGIN;        -- API + workers (subject to RLS)
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'balkadu_readonly') THEN
    CREATE ROLE balkadu_readonly NOLOGIN;   -- analytics / support read replica
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'balkadu_audit_writer') THEN
    CREATE ROLE balkadu_audit_writer NOLOGIN; -- may only INSERT into platform.audit_log
  END IF;
END$$;

-- -----------------------------------------------------------------------------
-- One schema per backend module (ADR-001)
-- -----------------------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS platform;
CREATE SCHEMA IF NOT EXISTS identity;
CREATE SCHEMA IF NOT EXISTS family;
CREATE SCHEMA IF NOT EXISTS controls;
CREATE SCHEMA IF NOT EXISTS content;
CREATE SCHEMA IF NOT EXISTS validation;
CREATE SCHEMA IF NOT EXISTS studio;
CREATE SCHEMA IF NOT EXISTS activities;
CREATE SCHEMA IF NOT EXISTS intelligence;
CREATE SCHEMA IF NOT EXISTS rewards;
CREATE SCHEMA IF NOT EXISTS schools;
CREATE SCHEMA IF NOT EXISTS safety;
CREATE SCHEMA IF NOT EXISTS notifications;
CREATE SCHEMA IF NOT EXISTS metering;
CREATE SCHEMA IF NOT EXISTS ai;
CREATE SCHEMA IF NOT EXISTS analytics;

-- -----------------------------------------------------------------------------
-- UUID v7 (time-ordered) generator.
-- PostgreSQL 18 ships uuidv7(); this function keeps PG16/17 compatible and can
-- be swapped for the built-in later without changing column defaults' semantics.
-- Layout (RFC 9562): 48-bit unix ms | ver(7) | 12 rand | var(10) | 62 rand
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION platform.uuid_generate_v7()
RETURNS uuid
LANGUAGE plpgsql
VOLATILE
PARALLEL SAFE
AS $$
DECLARE
  unix_ms bigint := floor(extract(epoch FROM clock_timestamp()) * 1000);
  buf     bytea  := uuid_send(gen_random_uuid());   -- 16 random bytes from core PG (13+)
BEGIN
  buf := set_byte(buf, 0, ((unix_ms >> 40) & 255)::int);
  buf := set_byte(buf, 1, ((unix_ms >> 32) & 255)::int);
  buf := set_byte(buf, 2, ((unix_ms >> 24) & 255)::int);
  buf := set_byte(buf, 3, ((unix_ms >> 16) & 255)::int);
  buf := set_byte(buf, 4, ((unix_ms >> 8)  & 255)::int);
  buf := set_byte(buf, 5, ( unix_ms        & 255)::int);
  buf := set_byte(buf, 6, ((get_byte(buf, 6) & 15) | 112));   -- version 7
  buf := set_byte(buf, 8, ((get_byte(buf, 8) & 63) | 128));   -- RFC variant
  RETURN encode(buf, 'hex')::uuid;
END;
$$;

COMMENT ON FUNCTION platform.uuid_generate_v7() IS
  'RFC 9562 UUIDv7. Default PK generator; the API may also generate v7 IDs client-side.';

-- -----------------------------------------------------------------------------
-- updated_at trigger
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION platform.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at := now();
  RETURN NEW;
END;
$$;

-- -----------------------------------------------------------------------------
-- Session context helpers (used by RLS policies; set with SET LOCAL per txn)
--   app.account_id  uuid of the acting account
--   app.school_ids  comma-separated school uuids the actor may access
--   app.system      'on' for trusted backend jobs / staff services
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION platform.current_account_id()
RETURNS uuid
LANGUAGE sql
STABLE
AS $$
  SELECT NULLIF(current_setting('app.account_id', true), '')::uuid;
$$;

CREATE OR REPLACE FUNCTION platform.current_school_ids()
RETURNS uuid[]
LANGUAGE sql
STABLE
AS $$
  SELECT COALESCE(
    string_to_array(NULLIF(current_setting('app.school_ids', true), ''), ',')::uuid[],
    ARRAY[]::uuid[]
  );
$$;

CREATE OR REPLACE FUNCTION platform.is_system_context()
RETURNS boolean
LANGUAGE sql
STABLE
AS $$
  SELECT COALESCE(current_setting('app.system', true), 'off') = 'on';
$$;

-- -----------------------------------------------------------------------------
-- IST helpers: business dates (quotas, goals, XP caps) are India dates
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION platform.ist_date(ts timestamptz)
RETURNS date
LANGUAGE sql
IMMUTABLE
PARALLEL SAFE
AS $$
  SELECT (ts AT TIME ZONE 'Asia/Kolkata')::date;
$$;

-- -----------------------------------------------------------------------------
-- Monthly range-partition maintenance.
-- Creates partitions for [month_start - months_back, month_start + months_ahead].
-- Called at deploy time and nightly by Celery Beat.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION platform.ensure_monthly_partitions(
  parent        regclass,
  months_back   int DEFAULT 1,
  months_ahead  int DEFAULT 3
)
RETURNS int
LANGUAGE plpgsql
AS $$
DECLARE
  parent_schema text;
  parent_name   text;
  m             date;
  part_name     text;
  created       int := 0;
BEGIN
  SELECT n.nspname, c.relname INTO parent_schema, parent_name
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE c.oid = parent;

  FOR i IN -months_back .. months_ahead LOOP
    m := (date_trunc('month', now() AT TIME ZONE 'UTC') + make_interval(months => i))::date;
    part_name := format('%s_%s', parent_name, to_char(m, 'YYYYMM'));
    IF NOT EXISTS (
      SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
      WHERE n.nspname = parent_schema AND c.relname = part_name
    ) THEN
      EXECUTE format(
        'CREATE TABLE %I.%I PARTITION OF %s FOR VALUES FROM (%L) TO (%L)',
        parent_schema, part_name, parent,
        (m::timestamp AT TIME ZONE 'UTC'),
        ((m + interval '1 month')::timestamp AT TIME ZONE 'UTC')
      );
      created := created + 1;
    END IF;
  END LOOP;
  RETURN created;
END;
$$;

-- Drops monthly partitions whose upper bound is older than keep_months.
CREATE OR REPLACE FUNCTION platform.drop_partitions_older_than(
  parent      regclass,
  keep_months int
)
RETURNS int
LANGUAGE plpgsql
AS $$
DECLARE
  r       record;
  cutoff  date := (date_trunc('month', now() AT TIME ZONE 'UTC') - make_interval(months => keep_months))::date;
  dropped int := 0;
  suffix  text;
BEGIN
  FOR r IN
    SELECT n.nspname AS sch, c.relname AS rel
    FROM pg_inherits i
    JOIN pg_class c ON c.oid = i.inhrelid
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE i.inhparent = parent
  LOOP
    suffix := right(r.rel, 6);
    IF suffix ~ '^\d{6}$' AND to_date(suffix, 'YYYYMM') < cutoff THEN
      EXECUTE format('DROP TABLE %I.%I', r.sch, r.rel);
      dropped := dropped + 1;
    END IF;
  END LOOP;
  RETURN dropped;
END;
$$;

-- -----------------------------------------------------------------------------
-- Audit log (append-only, partitioned monthly, no FKs: survives subject deletion)
-- -----------------------------------------------------------------------------
CREATE TABLE platform.audit_log (
  id             uuid        NOT NULL DEFAULT platform.uuid_generate_v7(),
  occurred_at    timestamptz NOT NULL DEFAULT now(),
  actor_type     text        NOT NULL CHECK (actor_type IN ('account','staff','system','job')),
  actor_ref      uuid,                      -- account id (pseudonymous); NULL for system
  action         text        NOT NULL,      -- e.g. 'consent.withdrawn', 'staff.view_conversations'
  resource_type  text        NOT NULL,
  resource_ref   uuid,
  reason_code    text,                      -- required for staff access to learner data (app-enforced)
  request_id     text,
  metadata       jsonb       NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(metadata) = 'object'),
  PRIMARY KEY (id, occurred_at)
) PARTITION BY RANGE (occurred_at);

CREATE INDEX audit_log_resource_idx ON platform.audit_log (resource_type, resource_ref, occurred_at DESC);
CREATE INDEX audit_log_actor_idx    ON platform.audit_log (actor_ref, occurred_at DESC);

COMMENT ON TABLE platform.audit_log IS
  'Append-only. balkadu_app has INSERT only (via balkadu_audit_writer). Never contains names, contact details or free text.';

-- -----------------------------------------------------------------------------
-- Transactional outbox (domain events → Celery)
-- -----------------------------------------------------------------------------
CREATE TABLE platform.outbox (
  id            uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  created_at    timestamptz NOT NULL DEFAULT now(),
  module        text        NOT NULL,
  event_type    text        NOT NULL,       -- e.g. 'activities.AttemptRecorded'
  aggregate_id  uuid,
  payload       jsonb       NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
  published_at  timestamptz,
  attempts      smallint    NOT NULL DEFAULT 0 CHECK (attempts >= 0),
  last_error    text
);

CREATE INDEX outbox_unpublished_idx ON platform.outbox (created_at) WHERE published_at IS NULL;

-- -----------------------------------------------------------------------------
-- Idempotency keys (dedupe for attempts, journey requests, consent actions)
-- -----------------------------------------------------------------------------
CREATE TABLE platform.idempotency_keys (
  scope          text        NOT NULL,      -- e.g. 'attempt.submit'
  actor_ref      uuid        NOT NULL,      -- profile or account id
  key            text        NOT NULL CHECK (length(key) BETWEEN 8 AND 128),
  request_hash   bytea       NOT NULL,
  response_code  smallint,
  response_body  jsonb,
  created_at     timestamptz NOT NULL DEFAULT now(),
  expires_at     timestamptz NOT NULL DEFAULT now() + interval '48 hours',
  PRIMARY KEY (scope, actor_ref, key)
);

CREATE INDEX idempotency_keys_expiry_idx ON platform.idempotency_keys (expires_at);

-- -----------------------------------------------------------------------------
-- Feature flags and runtime configuration
-- -----------------------------------------------------------------------------
CREATE TABLE platform.feature_flags (
  key         text        PRIMARY KEY CHECK (key ~ '^[a-z0-9_.-]{2,80}$'),
  enabled     boolean     NOT NULL DEFAULT false,
  rules       jsonb       NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(rules) = 'object'),
  description text,
  updated_at  timestamptz NOT NULL DEFAULT now(),
  updated_by  uuid
);

CREATE TRIGGER feature_flags_updated_at BEFORE UPDATE ON platform.feature_flags
  FOR EACH ROW EXECUTE FUNCTION platform.set_updated_at();

CREATE TABLE platform.config (
  key         text        PRIMARY KEY CHECK (key ~ '^[a-z0-9_.-]{2,80}$'),
  value       jsonb       NOT NULL,
  description text,
  updated_at  timestamptz NOT NULL DEFAULT now(),
  updated_by  uuid
);

CREATE TRIGGER config_updated_at BEFORE UPDATE ON platform.config
  FOR EACH ROW EXECUTE FUNCTION platform.set_updated_at();

-- -----------------------------------------------------------------------------
-- Deletion requests (no FK: the subject disappears when executed)
-- -----------------------------------------------------------------------------
CREATE TABLE platform.deletion_requests (
  id              uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  subject_type    text        NOT NULL CHECK (subject_type IN ('account','profile')),
  subject_id      uuid        NOT NULL,
  reason          text        NOT NULL CHECK (reason IN ('user_request','consent_withdrawn','inactivity','turned_18_unclaimed','pending_consent_expired','staff')),
  requested_by    uuid,
  requested_at    timestamptz NOT NULL DEFAULT now(),
  grace_until     timestamptz NOT NULL,
  status          text        NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled','cancelled','executing','completed','failed')),
  executed_at     timestamptz,
  error           text,
  CHECK (grace_until >= requested_at)
);

CREATE UNIQUE INDEX deletion_requests_one_active_idx
  ON platform.deletion_requests (subject_type, subject_id)
  WHERE status IN ('scheduled','executing');
CREATE INDEX deletion_requests_due_idx
  ON platform.deletion_requests (grace_until) WHERE status = 'scheduled';

-- Initial partitions
SELECT platform.ensure_monthly_partitions('platform.audit_log', 1, 3);

COMMIT;
