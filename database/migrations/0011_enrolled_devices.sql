-- =============================================================================
-- BALKADU · Migration 0011 · Enrolled devices for child PIN login (review F3)
-- A parent approves a device once; a 6-digit PIN then works only on devices enrolled
-- by one of that child's guardians, so PINs cannot be guessed from anywhere else.
-- Only the SHA-256 of the device token is stored. Rows go with the account (erasure).
-- =============================================================================

BEGIN;

CREATE TABLE identity.enrolled_devices (
  id            uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  account_id    uuid        NOT NULL REFERENCES identity.accounts(id) ON DELETE CASCADE,
  token_sha256  bytea       NOT NULL UNIQUE CHECK (octet_length(token_sha256) = 32),
  created_at    timestamptz NOT NULL DEFAULT now(),
  last_used_at  timestamptz,
  revoked_at    timestamptz
);

CREATE INDEX enrolled_devices_account_idx ON identity.enrolled_devices (account_id) WHERE revoked_at IS NULL;

COMMENT ON TABLE identity.enrolled_devices IS
  'Devices a parent approved for their children''s PIN logins (review F3). Token hash only; no device fingerprinting.';

GRANT SELECT, INSERT, UPDATE, DELETE ON identity.enrolled_devices TO balkadu_app;
GRANT SELECT ON identity.enrolled_devices TO balkadu_readonly;

COMMIT;
