-- =============================================================================
-- DEVELOPMENT ONLY · Drops every BALKADU schema. Never run against staging or
-- production. Production migrations are forward-only (expand → migrate →
-- contract); a bad release is fixed with a new forward migration.
-- =============================================================================
DO $$
BEGIN
  IF current_database() NOT LIKE '%dev%' AND current_database() NOT LIKE '%test%' THEN
    RAISE EXCEPTION 'refusing to reset database %: name must contain "dev" or "test"', current_database();
  END IF;
END$$;

DROP SCHEMA IF EXISTS analytics, ai, metering, notifications, safety, schools, rewards,
  intelligence, activities, studio, validation, content, controls, family, identity, platform CASCADE;
