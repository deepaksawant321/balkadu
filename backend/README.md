# BALKADU API

FastAPI modular monolith (see [system architecture](../docs/03-architecture/SYSTEM_ARCHITECTURE.md)).

## Modules implemented
| Module | Path | What it does |
|---|---|---|
| platform | `balkadu/platform/` | Config, DB sessions, key-value store (Redis / in-memory), crypto helpers, PII-redacting logs, problem-details errors, CSRF/origin/security-header middleware, audit log, SQL migration runner, age bands |
| identity | `balkadu/modules/identity/` | Phone OTP signup/login with neutral age gate, opaque hashed sessions, logout/logout-all, parent PIN (child-mode exit), learner PIN/teen password logins with lockouts and throttles, parent-enrolled devices for PIN login |
| family | `balkadu/modules/family/` | Self and child profiles, band rules, parental consent records (pluggable verifier), default parent controls, child mode, learner credentials, deletion scheduling, consent withdrawal, account deletion |
| ai_gateway | `balkadu/modules/ai_gateway/` | The only way to call a model: task registry and prompt templates (`balkadu/prompts/`), band policy, budgets, cache, retries, circuit breaker, repair, cost ledger (`ai.calls`); FakeProvider and Gemini (Vertex AI) adapter |
| content | `balkadu/modules/content/` | Subjects, boards, knowledge-graph nodes (subject → chapter → skill, topics), prerequisites with cycle prevention, board/class mapping, multilingual topic search, staff editor API; journey library (`JourneyContent` v1 with per-band rules, staff authoring and publishing, learner views without answer keys) |
| studio | `balkadu/modules/studio/` | Journey requests (catalogue, typed topics with classification and the safety policy, library-first), safety protocol, catalogue, journey sessions with resume; journey generation on a library miss (allowance, two-stage generation, validation, key verification, moderation for minors, progress via SSE) |

## Requirements
- [uv](https://docs.astral.sh/uv/) (installs Python 3.12 and dependencies)
- Node.js + npm (integration tests run PostgreSQL in WebAssembly via PGlite)
- For local running: PostgreSQL 16+ with `vector`, `pg_trgm`, `citext`

## Common commands
```bash
uv sync                                   # create .venv and install
uv run pytest                             # unit + integration tests (PGlite, no Docker needed)
uv run ruff check balkadu tests           # lint
uv run ruff format balkadu tests          # format
uv run python -m balkadu.platform.migrate --dsn postgresql://…/balkadu_dev   # apply database/migrations
uv run uvicorn balkadu.main:create_app --factory --reload                    # run (needs Postgres)
uv run python scripts/export_openapi.py [--check]                             # regenerate / verify docs/03-architecture API contract
uv run python -m balkadu.platform.maintenance                                # nightly job: due deletions + retention (exit 0 ok, 1 failed deletions, 2 crash)
```

### Testing against real PostgreSQL
Set `BALKADU_TEST_DATABASE_URL=postgresql://user:pass@host:5432/balkadu_test` (an **empty** database). This also runs the 3 tests that PGlite cannot (PL/pgSQL `RAISE` crashes the PGlite socket server). CI should always use real PostgreSQL 16 + pgvector.

## Configuration
Environment variables use the `BALKADU_` prefix; see `.env.example` and `balkadu/platform/config.py`. Production refuses to start without Redis, a real SMS provider, an approved consent method, real keys and `BALKADU_TRUSTED_PROXY_HOPS` (2 behind the Google Cloud load balancer). `BALKADU_OTP_MAX_SMS_PER_DAY` caps OTP SMS across all users.

Keys (each ≥ 32 characters, all different): `BALKADU_OTP_PEPPER` (OTP codes, phone hashing), `BALKADU_HASH_KEY` (IP/UA hashing) and `BALKADU_REF_KEYS` (JSON, version → key) with `BALKADU_REF_KEY_VERSION` for pseudonymous references that outlive erasure. To rotate a reference key, add a new version and make it current; never remove a version that stored references still use.

AI: `BALKADU_AI_PROVIDER` is `fake` by default (no network, no cost). For Gemini during development set `gemini_api` and `BALKADU_GEMINI_API_KEY`; production uses `vertex_gemini` with `BALKADU_GCP_PROJECT`, `BALKADU_GCP_LOCATION` and explicit `BALKADU_AI_MODELS` (tier alias → model ID). Each model needs a row in `ai.model_prices`, or calls fail closed.

## CI
`.github/workflows/ci.yml` runs lint, format, the API-contract check and the whole test suite against PostgreSQL 16 + pgvector on every push and pull request, and fails if any test is skipped.

## Conventions
- Routers parse and authorise; `service.py` holds the module's public interface; models are private.
- JSON is camelCase; errors are `application/problem+json` with a stable `code`.
- Never log personal data: the log processor redacts known keys and phone/email patterns as a safety net.
- Schema changes are new SQL files in `database/migrations/` (applied files are immutable; the runner checks hashes).
- Services never call `session.commit()`. A write that must survive a failed request (attempt counters, lockouts) goes through `platform.db.write_after_request`.
- Per-band defaults, caps and quotas live only in `modules/family/policy.py`.
- Model calls go through `ai_gateway.service` only. A prompt change needs a new task version; the app refuses to start otherwise.
- Every unsafe request must come from an allowed origin; non-browser clients send `Origin`.
