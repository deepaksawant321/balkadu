-- Birth-date correction by a parent (BR-ACC-3): at most 2 corrections per child profile, each audited.
ALTER TABLE family.learner_profiles
  ADD COLUMN birth_corrections smallint NOT NULL DEFAULT 0
  CONSTRAINT learner_profiles_birth_corrections_max CHECK (birth_corrections BETWEEN 0 AND 2);

COMMENT ON COLUMN family.learner_profiles.birth_corrections IS
  'How many times a parent corrected the birth year/month (max 2, BR-ACC-3).';
