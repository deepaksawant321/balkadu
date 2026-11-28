# BALKADU database migrations

The design rationale is in [docs/04-database/DATABASE_DESIGN.md](../docs/04-database/DATABASE_DESIGN.md).

- Target: PostgreSQL 16+ with the `vector`, `citext` and `pg_trgm` extensions.
- Apply the files in `migrations/` in numeric order as the migration owner role. Each file runs in its own transaction.
- `9999_dev_reset.sql` is for development only. It refuses to run unless the database name contains `dev` or `test`.
- **Status:** all migrations apply cleanly (verified on PGlite) and are applied by the API test suite on every run. CI must also run them on real PostgreSQL 16 + pgvector.
- Apply with `uv run python -m balkadu.platform.migrate --dsn postgresql://…` (from `backend/`). It records each file and its SHA-256 in `public.schema_migrations` and refuses to run if an applied file was changed. Production migrations are forward-only.
