-- =============================================================================
-- BALKADU · Migration 0006 · Schools: multi-tenancy with row-level security
--
-- Tenancy model: shared schema, every school-owned row carries school_id, and
-- RLS restricts the application role to the schools in app.school_ids (set per
-- transaction by the API from the teacher's staff memberships). Trusted flows
-- (class-code join, admin console, report jobs) run with app.system = 'on'.
-- Learner profiles are NOT owned by schools: families own them, and a school
-- only sees a learner through a class membership backed by school-sharing consent.
-- =============================================================================

BEGIN;

CREATE TABLE schools.schools (
  id            uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  name          text        NOT NULL CHECK (char_length(name) BETWEEN 2 AND 160),
  udise_code    text        UNIQUE CHECK (udise_code ~ '^[0-9]{11}$'),
  city          text        NOT NULL,
  state         text        NOT NULL DEFAULT 'Maharashtra',
  board         text        NOT NULL REFERENCES content.boards(code),
  medium        platform.lang_code NOT NULL DEFAULT 'en',
  status        text        NOT NULL DEFAULT 'pilot' CHECK (status IN ('pilot','active','suspended','churned')),
  data_agreement_signed_at timestamptz,         -- PRV-10 written agreement
  created_at    timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TRIGGER schools_updated_at BEFORE UPDATE ON schools.schools
  FOR EACH ROW EXECUTE FUNCTION platform.set_updated_at();

CREATE TABLE schools.school_staff (
  school_id   uuid        NOT NULL REFERENCES schools.schools(id) ON DELETE CASCADE,
  account_id  uuid        NOT NULL REFERENCES identity.accounts(id) ON DELETE CASCADE,
  role        text        NOT NULL CHECK (role IN ('teacher','school_admin')),
  created_at  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (school_id, account_id)
);

CREATE INDEX school_staff_account_idx ON schools.school_staff (account_id);

CREATE TABLE schools.classes (
  id             uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  school_id      uuid        NOT NULL REFERENCES schools.schools(id) ON DELETE CASCADE,
  name           text        NOT NULL CHECK (char_length(name) BETWEEN 1 AND 40),   -- e.g. '6 B'
  class_level    smallint    NOT NULL CHECK (class_level BETWEEN 1 AND 12),
  subject_code   text        NOT NULL REFERENCES content.subjects(code),
  academic_year  text        NOT NULL CHECK (academic_year ~ '^\d{4}-\d{2}$'),      -- '2027-28'
  term_ends_on   date,
  created_at     timestamptz NOT NULL DEFAULT now(),
  UNIQUE (school_id, academic_year, name, subject_code),
  UNIQUE (id, school_id)                     -- composite FK target (keeps tenant consistent)
);

CREATE TABLE schools.class_teachers (
  class_id    uuid        NOT NULL,
  school_id   uuid        NOT NULL,
  account_id  uuid        NOT NULL,
  PRIMARY KEY (class_id, account_id),
  FOREIGN KEY (class_id, school_id) REFERENCES schools.classes (id, school_id) ON DELETE CASCADE,
  FOREIGN KEY (school_id, account_id) REFERENCES schools.school_staff (school_id, account_id) ON DELETE CASCADE
);

-- Class codes (FR-M1-16, BR-SCH-3)
CREATE TABLE schools.class_codes (
  code        text        PRIMARY KEY CHECK (code ~ '^[A-HJ-NP-Z2-9]{8}$'),   -- no ambiguous 0/O/1/I
  class_id    uuid        NOT NULL,
  school_id   uuid        NOT NULL,
  created_by  uuid        REFERENCES identity.accounts(id) ON DELETE SET NULL,
  created_at  timestamptz NOT NULL DEFAULT now(),
  expires_at  timestamptz NOT NULL,
  revoked_at  timestamptz,
  FOREIGN KEY (class_id, school_id) REFERENCES schools.classes (id, school_id) ON DELETE CASCADE,
  CHECK (expires_at > created_at AND expires_at <= created_at + interval '90 days')
);

CREATE INDEX class_codes_class_idx ON schools.class_codes (class_id);

-- A learner in a class. Requires an active 'school_sharing' consent scoped to the class.
CREATE TABLE schools.class_memberships (
  class_id           uuid        NOT NULL,
  school_id          uuid        NOT NULL,
  profile_id         uuid        NOT NULL REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  consent_record_id  uuid        NOT NULL REFERENCES family.consent_records(id),
  roster_name        text        NOT NULL CHECK (char_length(roster_name) BETWEEN 2 AND 40),  -- 'Aarav K.' (first name + initial, BR-SCH-2)
  joined_at          timestamptz NOT NULL DEFAULT now(),
  left_at            timestamptz,
  PRIMARY KEY (class_id, profile_id),
  FOREIGN KEY (class_id, school_id) REFERENCES schools.classes (id, school_id) ON DELETE CASCADE
);

CREATE INDEX class_memberships_profile_idx ON schools.class_memberships (profile_id);
CREATE INDEX class_memberships_school_idx  ON schools.class_memberships (school_id) WHERE left_at IS NULL;

-- Assignments (Phase 2 teacher product; table created now so the model is stable)
CREATE TABLE schools.assignments (
  id           uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  class_id     uuid        NOT NULL,
  school_id    uuid        NOT NULL,
  journey_id   uuid        NOT NULL REFERENCES content.journeys(id),
  title        text        NOT NULL CHECK (char_length(title) BETWEEN 2 AND 160),
  due_on       date,
  created_by   uuid        REFERENCES identity.accounts(id) ON DELETE SET NULL,
  created_at   timestamptz NOT NULL DEFAULT now(),
  archived_at  timestamptz,
  FOREIGN KEY (class_id, school_id) REFERENCES schools.classes (id, school_id) ON DELETE CASCADE
);

CREATE INDEX assignments_class_idx ON schools.assignments (class_id, due_on);

ALTER TABLE studio.journey_sessions
  ADD CONSTRAINT journey_sessions_assignment_fk
  FOREIGN KEY (assignment_id) REFERENCES schools.assignments(id) ON DELETE SET NULL;

-- -----------------------------------------------------------------------------
-- Row-level security
-- -----------------------------------------------------------------------------
ALTER TABLE schools.schools           ENABLE ROW LEVEL SECURITY;
ALTER TABLE schools.school_staff      ENABLE ROW LEVEL SECURITY;
ALTER TABLE schools.classes           ENABLE ROW LEVEL SECURITY;
ALTER TABLE schools.class_teachers    ENABLE ROW LEVEL SECURITY;
ALTER TABLE schools.class_codes       ENABLE ROW LEVEL SECURITY;
ALTER TABLE schools.class_memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE schools.assignments       ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON schools.schools
  USING (platform.is_system_context() OR id = ANY (platform.current_school_ids()))
  WITH CHECK (platform.is_system_context());

CREATE POLICY tenant_isolation ON schools.school_staff
  USING (platform.is_system_context() OR school_id = ANY (platform.current_school_ids()))
  WITH CHECK (platform.is_system_context());

CREATE POLICY tenant_isolation ON schools.classes
  USING (platform.is_system_context() OR school_id = ANY (platform.current_school_ids()))
  WITH CHECK (platform.is_system_context() OR school_id = ANY (platform.current_school_ids()));

CREATE POLICY tenant_isolation ON schools.class_teachers
  USING (platform.is_system_context() OR school_id = ANY (platform.current_school_ids()))
  WITH CHECK (platform.is_system_context() OR school_id = ANY (platform.current_school_ids()));

CREATE POLICY tenant_isolation ON schools.class_codes
  USING (platform.is_system_context() OR school_id = ANY (platform.current_school_ids()))
  WITH CHECK (platform.is_system_context() OR school_id = ANY (platform.current_school_ids()));

-- Joining a class is done by the class-code service in system context (the parent
-- is not a school member); teachers may read and end memberships of their school.
CREATE POLICY tenant_isolation ON schools.class_memberships
  USING (platform.is_system_context() OR school_id = ANY (platform.current_school_ids()))
  WITH CHECK (platform.is_system_context() OR school_id = ANY (platform.current_school_ids()));

CREATE POLICY tenant_isolation ON schools.assignments
  USING (platform.is_system_context() OR school_id = ANY (platform.current_school_ids()))
  WITH CHECK (platform.is_system_context() OR school_id = ANY (platform.current_school_ids()));

COMMIT;
