-- =============================================================================
-- BALKADU · Migration 0014 · Versioned keys for pseudonymous references (review F9)
--
-- One secret used to be the OTP pepper, the IP/UA hashing key and the key for the
-- pseudonymous references that outlive erasure. Rotating it after a leak would have
-- cut the link between retained consent evidence and its subject. The API now uses a
-- separate key per purpose, and reference keys are versioned: each reference records
-- the key version that produced it, so a new key can be introduced while old
-- evidence stays verifiable with the old one.
-- =============================================================================

BEGIN;

ALTER TABLE family.consent_records ADD COLUMN ref_key_version smallint NOT NULL DEFAULT 1 CHECK (ref_key_version >= 1);
ALTER TABLE family.consent_records ALTER COLUMN ref_key_version DROP DEFAULT;
COMMENT ON COLUMN family.consent_records.ref_key_version IS
  'Version of the reference key (API setting BALKADU_REF_KEYS) used for subject_ref and parent_ref';

ALTER TABLE safety.cases ADD COLUMN ref_key_version smallint CHECK (ref_key_version >= 1);
ALTER TABLE safety.cases ADD CONSTRAINT cases_ref_key_version_with_ref
  CHECK ((subject_ref IS NULL) = (ref_key_version IS NULL));

-- The append-only guard (0002) now also protects the key version.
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
  OR NEW.ref_key_version  IS DISTINCT FROM OLD.ref_key_version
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

COMMIT;
