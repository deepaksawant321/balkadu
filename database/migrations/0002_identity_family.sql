-- =============================================================================
-- BALKADU · Migration 0002 · Identity (accounts, sessions, credentials) and
--                            Family (learner profiles, guardianship, consent)
-- =============================================================================

BEGIN;

-- -----------------------------------------------------------------------------
-- Domain types shared across modules
-- -----------------------------------------------------------------------------
CREATE DOMAIN platform.lang_code AS text
  CHECK (VALUE IN ('en','hi','mr'));

CREATE DOMAIN platform.age_band AS text
  CHECK (VALUE IN ('5-8','9-12','13-17','18+'));

-- i18n text: {"en": "...", "hi": "...", "mr": "..."}; English required
CREATE DOMAIN platform.i18n_text AS jsonb
  CHECK (jsonb_typeof(VALUE) = 'object' AND VALUE ? 'en');

-- -----------------------------------------------------------------------------
-- Age band derivation (month precision).
-- Birthday is treated as the LAST day of the birth month, so a learner is never
-- placed in an older band early (conservative for consent and safety tiers).
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION family.age_years(birth_year int, birth_month int, at_date date)
RETURNS int
LANGUAGE sql
IMMUTABLE
PARALLEL SAFE
AS $$
  SELECT floor(
    ((extract(year FROM at_date)::int * 12 + extract(month FROM at_date)::int)
     - (birth_year * 12 + birth_month) - 1) / 12.0
  )::int;
$$;

CREATE OR REPLACE FUNCTION family.age_band_for(birth_year int, birth_month int, at_date date)
RETURNS text
LANGUAGE sql
IMMUTABLE
PARALLEL SAFE
AS $$
  SELECT CASE
    WHEN a < 5  THEN 'under-5'
    WHEN a <= 8 THEN '5-8'
    WHEN a <= 12 THEN '9-12'
    WHEN a <= 17 THEN '13-17'
    ELSE '18+'
  END
  FROM (SELECT family.age_years(birth_year, birth_month, at_date) AS a) s;
$$;

-- =============================================================================
-- IDENTITY
-- =============================================================================

-- Adults (learners, parents, teachers) and staff. Children never have accounts.
CREATE TABLE identity.accounts (
  id              uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  phone_e164      text        UNIQUE CHECK (phone_e164 ~ '^\+91[6-9][0-9]{9}$'),
  email           citext      UNIQUE CHECK (email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' AND length(email) <= 254),
  phone_verified_at timestamptz,
  email_verified_at timestamptz,
  birth_year      smallint    NOT NULL CHECK (birth_year BETWEEN 1900 AND 2100),
  locale          platform.lang_code NOT NULL DEFAULT 'en',
  is_staff        boolean     NOT NULL DEFAULT false,
  status          text        NOT NULL DEFAULT 'active'
                  CHECK (status IN ('active','locked','pending_deletion')),
  terms_version   text        NOT NULL,
  terms_accepted_at timestamptz NOT NULL,
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now(),
  last_login_at   timestamptz,
  CONSTRAINT accounts_contact_required CHECK (phone_e164 IS NOT NULL OR email IS NOT NULL)
);

CREATE TRIGGER accounts_updated_at BEFORE UPDATE ON identity.accounts
  FOR EACH ROW EXECUTE FUNCTION platform.set_updated_at();

COMMENT ON COLUMN identity.accounts.birth_year IS
  'Age-gate result. Only adults (18+) can hold accounts (BR-ACC-1); enforced by the API at signup.';

-- Staff roles and MFA
CREATE TABLE identity.staff_roles (
  account_id  uuid        NOT NULL REFERENCES identity.accounts(id) ON DELETE CASCADE,
  role        text        NOT NULL CHECK (role IN ('reviewer','moderator','super_admin')),
  granted_by  uuid        REFERENCES identity.accounts(id) ON DELETE SET NULL,
  granted_at  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (account_id, role)
);

CREATE TABLE identity.staff_mfa (
  account_id         uuid        PRIMARY KEY REFERENCES identity.accounts(id) ON DELETE CASCADE,
  totp_secret_cipher bytea       NOT NULL,      -- encrypted with Cloud KMS (envelope)
  kms_key_version    text        NOT NULL,
  enabled_at         timestamptz NOT NULL DEFAULT now(),
  last_used_at       timestamptz
);

-- Parent PIN for exiting child mode (FR-M1-10)
CREATE TABLE identity.parent_pins (
  account_id    uuid        PRIMARY KEY REFERENCES identity.accounts(id) ON DELETE CASCADE,
  pin_hash      text        NOT NULL,           -- Argon2id encoded string
  failed_count  smallint    NOT NULL DEFAULT 0 CHECK (failed_count >= 0),
  locked_until  timestamptz,
  updated_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TRIGGER parent_pins_updated_at BEFORE UPDATE ON identity.parent_pins
  FOR EACH ROW EXECUTE FUNCTION platform.set_updated_at();

-- =============================================================================
-- FAMILY
-- =============================================================================

-- A learner profile is the root of all learning data (deleting it cascades).
--   kind = 'self'  : an adult's own learner profile (exactly one per account)
--   kind = 'child' : a minor managed by a parent (owner_account_id = primary guardian)
CREATE TABLE family.learner_profiles (
  id                 uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  owner_account_id   uuid        NOT NULL REFERENCES identity.accounts(id) ON DELETE RESTRICT,
  kind               text        NOT NULL CHECK (kind IN ('self','child')),
  display_name       text        NOT NULL CHECK (char_length(display_name) BETWEEN 2 AND 20),
  birth_year         smallint    NOT NULL CHECK (birth_year BETWEEN 1900 AND 2100),
  birth_month        smallint    NOT NULL CHECK (birth_month BETWEEN 1 AND 12),
  current_band       platform.age_band NOT NULL,   -- maintained by API on login + nightly job
  preferred_language platform.lang_code NOT NULL DEFAULT 'en',
  avatar_key         text        NOT NULL DEFAULT 'default' CHECK (avatar_key ~ '^[a-z0-9_-]{1,40}$'),
  school_name        text        CHECK (char_length(school_name) <= 120),
  class_level        smallint    CHECK (class_level BETWEEN 1 AND 12),
  board              text        CHECK (board IN ('cbse','mh_ssc','icse','other')),
  access_mode        text        NOT NULL
                     CHECK (access_mode IN ('self','child_mode','pin_login','teen_login')),
  interests          text[]      NOT NULL DEFAULT '{}' CHECK (cardinality(interests) <= 10),
  status             text        NOT NULL DEFAULT 'active'
                     CHECK (status IN ('pending_consent','active','locked','pending_deletion')),
  created_at         timestamptz NOT NULL DEFAULT now(),
  updated_at         timestamptz NOT NULL DEFAULT now(),
  last_active_at     timestamptz,
  -- consistency between kind, band and access mode
  CONSTRAINT profile_self_is_adult   CHECK (kind <> 'self'  OR (current_band = '18+' AND access_mode = 'self')),
  CONSTRAINT profile_child_is_minor  CHECK (kind <> 'child' OR current_band <> '18+'),
  CONSTRAINT profile_access_by_band  CHECK (
       kind = 'self'
    OR (current_band = '5-8'   AND access_mode = 'child_mode')
    OR (current_band = '9-12'  AND access_mode IN ('child_mode','pin_login'))
    OR (current_band = '13-17' AND access_mode IN ('child_mode','teen_login'))
  )
);

CREATE UNIQUE INDEX learner_profiles_one_self_idx
  ON family.learner_profiles (owner_account_id) WHERE kind = 'self';
CREATE INDEX learner_profiles_owner_idx
  ON family.learner_profiles (owner_account_id);
CREATE INDEX learner_profiles_inactive_idx
  ON family.learner_profiles (last_active_at) WHERE kind = 'child';

CREATE TRIGGER learner_profiles_updated_at BEFORE UPDATE ON family.learner_profiles
  FOR EACH ROW EXECUTE FUNCTION platform.set_updated_at();

-- Max 6 child profiles per owner (FR-M1-04). Trigger, because CHECK cannot count rows.
CREATE OR REPLACE FUNCTION family.enforce_child_limit()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  IF NEW.kind = 'child' AND (
    SELECT count(*) FROM family.learner_profiles
    WHERE owner_account_id = NEW.owner_account_id AND kind = 'child' AND id <> NEW.id
  ) >= 6 THEN
    RAISE EXCEPTION 'child profile limit reached for account %', NEW.owner_account_id
      USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER learner_profiles_child_limit
  BEFORE INSERT OR UPDATE OF owner_account_id, kind ON family.learner_profiles
  FOR EACH ROW EXECUTE FUNCTION family.enforce_child_limit();

-- Guardianship: all responsible adults for a child (MVP: exactly one, the owner;
-- P2: multiple guardians). The owner always has a primary guardianship row.
CREATE TABLE family.guardianships (
  profile_id         uuid        NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  guardian_account_id uuid       NOT NULL REFERENCES identity.accounts(id) ON DELETE CASCADE,
  relationship       text        NOT NULL DEFAULT 'parent' CHECK (relationship IN ('parent','guardian')),
  is_primary         boolean     NOT NULL DEFAULT false,
  created_at         timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (profile_id, guardian_account_id)
);

CREATE UNIQUE INDEX guardianships_one_primary_idx
  ON family.guardianships (profile_id) WHERE is_primary;
CREATE INDEX guardianships_guardian_idx
  ON family.guardianships (guardian_account_id);

-- Consent notice versions shown to parents (PRV-01)
CREATE TABLE family.consent_notices (
  id            uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  version       text        NOT NULL CHECK (version ~ '^\d+\.\d+$'),
  language      platform.lang_code NOT NULL,
  purposes      jsonb       NOT NULL CHECK (jsonb_typeof(purposes) = 'array'),
  body_sha256   bytea       NOT NULL CHECK (octet_length(body_sha256) = 32),
  published_at  timestamptz NOT NULL DEFAULT now(),
  retired_at    timestamptz,
  UNIQUE (version, language)
);

-- Consent records: evidence of verifiable parental consent (FR-M1-09).
-- Append-only. Must OUTLIVE the profile for the legally required period, so the
-- profile/parent FKs are SET NULL on deletion and pseudonymous refs are kept.
CREATE TABLE family.consent_records (
  id                  uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  profile_id          uuid        REFERENCES family.learner_profiles(id) ON DELETE SET NULL,
  subject_ref         bytea       NOT NULL,   -- HMAC(profile_id) with a server key
  parent_account_id   uuid        REFERENCES identity.accounts(id) ON DELETE SET NULL,
  parent_ref          bytea       NOT NULL,   -- HMAC(account_id)
  notice_id           uuid        NOT NULL REFERENCES family.consent_notices(id),
  purposes            text[]      NOT NULL CHECK (
                        cardinality(purposes) > 0 AND
                        purposes <@ ARRAY['learning_service','parent_reports','school_sharing','aggregate_improvement']::text[]),
  scope_ref           uuid,                   -- e.g. class id for 'school_sharing'
  method              text        NOT NULL,   -- consent-verifier method id (pending legal approval)
  verification_ref    text,                   -- provider transaction id, never the identity document
  ip_hash             bytea,
  device_hash         bytea,
  granted_at          timestamptz NOT NULL DEFAULT now(),
  withdrawn_at        timestamptz,
  superseded_by       uuid        REFERENCES family.consent_records(id),
  retain_until        date        NOT NULL,   -- set from legal retention policy
  CHECK (withdrawn_at IS NULL OR withdrawn_at >= granted_at)
);

CREATE INDEX consent_records_profile_idx ON family.consent_records (profile_id) WHERE profile_id IS NOT NULL;
CREATE INDEX consent_records_active_idx  ON family.consent_records (profile_id)
  WHERE withdrawn_at IS NULL AND superseded_by IS NULL;
CREATE INDEX consent_records_retention_idx ON family.consent_records (retain_until);

-- Append-only guard: only withdrawal, supersession and FK nulling may change;
-- deletion only after retain_until.
CREATE OR REPLACE FUNCTION family.consent_records_guard()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    IF OLD.retain_until >= current_date THEN
      RAISE EXCEPTION 'consent record % is under retention until %', OLD.id, OLD.retain_until
        USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN OLD;
  END IF;

  IF NEW.subject_ref      IS DISTINCT FROM OLD.subject_ref
  OR NEW.parent_ref       IS DISTINCT FROM OLD.parent_ref
  OR NEW.notice_id        IS DISTINCT FROM OLD.notice_id
  OR NEW.purposes         IS DISTINCT FROM OLD.purposes
  OR NEW.scope_ref        IS DISTINCT FROM OLD.scope_ref
  OR NEW.method           IS DISTINCT FROM OLD.method
  OR NEW.verification_ref IS DISTINCT FROM OLD.verification_ref
  OR NEW.granted_at       IS DISTINCT FROM OLD.granted_at
  OR (NEW.profile_id        IS DISTINCT FROM OLD.profile_id        AND NEW.profile_id IS NOT NULL)
  OR (NEW.parent_account_id IS DISTINCT FROM OLD.parent_account_id AND NEW.parent_account_id IS NOT NULL)
  OR (OLD.withdrawn_at IS NOT NULL AND NEW.withdrawn_at IS DISTINCT FROM OLD.withdrawn_at)
  THEN
    RAISE EXCEPTION 'consent records are append-only (id %)', OLD.id
      USING ERRCODE = 'integrity_constraint_violation';
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER consent_records_append_only
  BEFORE UPDATE OR DELETE ON family.consent_records
  FOR EACH ROW EXECUTE FUNCTION family.consent_records_guard();

-- Convenience: does a profile currently hold active consent for a purpose?
CREATE OR REPLACE FUNCTION family.has_active_consent(p_profile uuid, p_purpose text)
RETURNS boolean
LANGUAGE sql
STABLE
AS $$
  SELECT EXISTS (
    SELECT 1 FROM family.consent_records
    WHERE profile_id = p_profile
      AND withdrawn_at IS NULL
      AND superseded_by IS NULL
      AND p_purpose = ANY (purposes)
  );
$$;

-- =============================================================================
-- IDENTITY (tables that reference profiles)
-- =============================================================================

-- PIN logins (9–12) and teen passwords (13–17), FR-M1-10/11
CREATE TABLE identity.learner_credentials (
  profile_id    uuid        PRIMARY KEY REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  username      citext      NOT NULL UNIQUE CHECK (username ~ '^[A-Za-z][A-Za-z0-9]{5,23}$'),
  kind          text        NOT NULL CHECK (kind IN ('pin','password')),
  secret_hash   text        NOT NULL,         -- Argon2id encoded string
  must_change   boolean     NOT NULL DEFAULT true,
  failed_count  smallint    NOT NULL DEFAULT 0 CHECK (failed_count >= 0),
  locked_until  timestamptz,
  created_at    timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TRIGGER learner_credentials_updated_at BEFORE UPDATE ON identity.learner_credentials
  FOR EACH ROW EXECUTE FUNCTION platform.set_updated_at();

-- Sessions: opaque tokens, only the SHA-256 hash is stored (ADR-003).
-- Either an account session (adult/parent/staff, optionally in child mode) or a
-- learner-credential session (PIN/teen login).
CREATE TABLE identity.sessions (
  id                 uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  token_sha256       bytea       NOT NULL UNIQUE CHECK (octet_length(token_sha256) = 32),
  account_id         uuid        REFERENCES identity.accounts(id) ON DELETE CASCADE,
  learner_profile_id uuid        REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  active_profile_id  uuid        REFERENCES family.learner_profiles(id) ON DELETE SET NULL,
  child_mode         boolean     NOT NULL DEFAULT false,
  user_agent_hash    bytea,
  ip_hash            bytea,
  created_at         timestamptz NOT NULL DEFAULT now(),
  last_seen_at       timestamptz NOT NULL DEFAULT now(),
  expires_at         timestamptz NOT NULL,
  revoked_at         timestamptz,
  revoke_reason      text        CHECK (revoke_reason IN ('logout','logout_all','consent_withdrawn','password_change','admin','expired_cleanup','profile_deleted')),
  CONSTRAINT sessions_one_principal CHECK ((account_id IS NULL) <> (learner_profile_id IS NULL)),
  CONSTRAINT sessions_child_mode_needs_account CHECK (NOT child_mode OR account_id IS NOT NULL),
  CHECK (expires_at > created_at)
);

CREATE INDEX sessions_account_active_idx ON identity.sessions (account_id)
  WHERE revoked_at IS NULL AND account_id IS NOT NULL;
CREATE INDEX sessions_learner_active_idx ON identity.sessions (learner_profile_id)
  WHERE revoked_at IS NULL AND learner_profile_id IS NOT NULL;
CREATE INDEX sessions_expiry_idx ON identity.sessions (expires_at);

COMMIT;
