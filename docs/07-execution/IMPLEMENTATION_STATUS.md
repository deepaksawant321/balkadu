# BALKADU · Implementation Status

**Last updated:** 2026-12-03 · **Phase:** 8 (MVP implementation), increments 1–2 + review fixes; increments 3 (activities and scoring), 4 (mastery and next-up) and 5 (rewards) built. Plan: [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md)
**Test result:** `uv run pytest` → **463 passed, 4 skipped** locally (the 4 skips need real PostgreSQL, see "Test environment"). CI on PostgreSQL 16 + pgvector passed on 2026-11-29 for the review fixes. `ruff check` and `ruff format --check` are clean.

---

## Increment 1 scope
Project setup, platform kernel, authentication, learner profiles and consent, subject/topic management. Nothing outside the approved MVP (D-004) was built.

> **Not approved for pilot.** Passing tests do not cover every problem found in the [independent review](reviews/2026-11-28-independent-technical-review.md). As of 2026-11-29, **all 5 P0 findings (F1–F5) and all 9 P1 findings (F6–F14) are fixed in code** (see the two tables below), and CI passes on real PostgreSQL. Still open: the infrastructure halves of F2 and F4.

## Review fixes (2026-11-29)
| Finding | What changed | Tests |
|---|---|---|
| **F1** failed commit returned 2xx | `SessionDep` uses `Depends(get_session, scope="function")`, so the commit runs after the handler but before the response is sent; a commit error becomes 500 `internal_error` (`platform/deps.py`) | `tests/integration/test_unit_of_work.py`: fails on the old code, passes now |
| **F2** spoofable / collapsed client IP | `trust_forwarded_for` replaced by `BALKADU_TRUSTED_PROXY_HOPS`: the client IP is that many entries from the **right** of `X-Forwarded-For`; short or malformed headers fall back to the TCP peer (`platform/http.py`). Production refuses to start with 0. New global daily OTP SMS cap `BALKADU_OTP_MAX_SMS_PER_DAY` (default 2000) → 503 `otp_unavailable` | 7 spoofing/format unit tests, production-guard test, SMS-budget test |
| **F4** deletions/retention never ran | New job `python -m balkadu.platform.maintenance`: runs `process_due_deletions()` in committed batches until none are due, then `run_retention()`, logs `nightly_maintenance` and writes a `maintenance.nightly_run` audit heartbeat. Exit 0 ok, 1 if any deletion request is `failed`, 2 if the job crashed (incl. unreachable DB, 10 s connect timeout) | `tests/integration/test_maintenance.py`: due deletion executed after time travel, grace period respected, multi-batch |
| **F3** child PIN brute force | (1) Per-IP failure throttle (30 per 15 min, generous for shared school IPs) checked **before** hashing → 429 `login_rate_limited`. (2) **Device enrolment:** a parent approves a device once (`POST /api/v1/devices`, sets an HttpOnly `__Host-bk_device` cookie; list and revoke with `GET`/`DELETE /api/v1/devices`); a 6-digit PIN then works only on a device enrolled by one of that child's guardians, otherwise 403 `device_not_enrolled` with no username lookup. New table `identity.enrolled_devices` (migration 0011, token hash only). (3) Global failure breaker on the teen-password path for unenrolled devices → 429 `login_busy`. (4) Attempts from the wrong device or wrong path never count against the child's lockout, so a known child can't be locked out remotely. (5) Lockouts write a `learner.login_locked` audit row (the parent-alert source). (6) Suggested usernames end in a 4-character random suffix from an unambiguous alphabet (about 122 million combinations, was about 119,000). (7) Argon2 runs in a bounded thread pool (part of F8) | `tests/integration/test_learner_login_security.py` (8 tests); existing PIN-login tests now enrol a device first |
| **F5** AI content reached under-13s unreviewed | Design changed (D-012, answers Q-15): under-13s see only `library_reviewed` content and get no AI follow-ups or generation in the MVP. Migration 0012 enforces it: a CHECK stops publishing non-reviewed journeys for 5–8 and 9–12, a CHECK refuses generation jobs for those bands, and a trigger refuses follow-ups for under-13 learners. 9–12 control defaults and quota config set to 0; `BAND_CAPS` and `ai_free_text_allowed()` in `family/policy.py` for the controls endpoint and Studio. Nightly 5% human-review sample of published `library_auto` content (`content.queue_review_samples()`, run by the maintenance job) with a monthly error-rate view. PRD, AI engine, journeys, screens and database docs updated | `tests/integration/test_content_safety.py` (12 run on PGlite, 1 trigger test on real PostgreSQL only); unit tests for defaults and caps |

## Review fixes, P1 (2026-11-29)
| Finding | What changed | Tests |
|---|---|---|
| **F6** account deletion left the account usable | `schedule_account_deletion` sets `identity.accounts.status = 'pending_deletion'`, so its sessions stop resolving. Signing in during the grace period returns 409 `account_pending_deletion` with `deletionScheduledFor`; the person requests a new code and sends `cancelDeletion: true` to keep the account, which cancels the request, restores the self-profile and writes `account.deletion_cancelled` | `test_account_pending_deletion_needs_explicit_cancel` |
| **F7** child creation crashed on 29 February | `timeutil.add_years()` falls back to 28 February; used for consent `retain_until` (the only `replace(year=...)` in the code) | 3 unit tests; `test_child_created_on_leap_day` |
| **F8** Argon2 blocked the event loop | Already fixed with F3 (bounded thread pool) | (F3 tests) |
| **F9** one secret for everything | `BALKADU_SECRET_KEY` replaced by `BALKADU_OTP_PEPPER` (OTP and phone hashing), `BALKADU_HASH_KEY` (IP/UA hashing, rate-limit keys) and versioned `BALKADU_REF_KEYS` + `BALKADU_REF_KEY_VERSION` (pseudonymous references). Each must be ≥ 32 characters and all must differ; production refuses dev defaults. Migration 0014 adds `ref_key_version` to `family.consent_records` (protected by the append-only guard) and `safety.cases` | 5 config unit tests; `test_consent_refs_use_the_versioned_reference_key` |
| **F10** CSRF/origin gaps | Every unsafe request must prove it is same-origin: `Origin` in the allow-list (decisive), else `Sec-Fetch-Site: same-origin`, else a `Referer` from an allowed origin; with none of them it gets 403 `bad_origin`. Covers the login endpoints, which have no CSRF cookie yet | `test_unsafe_requests_must_prove_same_origin`, `test_safe_requests_need_no_origin` |
| **F11** policy values defined twice | `family/policy.py` is the only source of band defaults, caps (now including daily time-limit ranges from PRD §4.1) and adult quotas; migration 0013 deletes the duplicate `quota.*` and `time.default_minutes.*` config rows. `validate_controls()` enforces the caps, ready for the controls endpoint (FR-M7-01) | defaults-within-caps and 10 cap cases (unit); `test_policy_values_are_not_duplicated_in_config` |
| **F12** services committed mid-request | No service commits any more. `platform.db.write_after_request()` registers a write that runs in its own transaction after the request's transaction ends (commit or rollback); parent-PIN and learner-login failure counters, lockouts and the `learner.login_locked` audit row use it, with atomic `failed_count + 1` updates | `test_after_request_writes_survive_a_failed_request`; existing lockout tests |
| **F13** middleware would break streaming | `RequestContextMiddleware` is pure ASGI (no `BaseHTTPMiddleware`); it only edits the response-start message | `test_streaming.py`: chunk 2 is produced only after chunk 1 reached the client; headers and log context present |
| **F14** no CI; DB safety nets untested | `.github/workflows/ci.yml`: Postgres 16 + pgvector service, `uv sync --locked`, ruff lint and format, API-contract `--check`, full pytest with `BALKADU_TEST_DATABASE_URL`; the job fails if any test is skipped | First run passed on GitHub (2026-11-29) |

**Still to do for F3:** the parent notification itself (needs the notifications module; the audit row is ready); a device-enrolment step in the parent UI when `frontend/` starts; teen password accounts can still be locked out by someone who knows the username (only the global and per-IP limits apply there).

**Still to do for F2/F4 (deployment, not code):** Cloud Armor rate rules; confirm the load balancer's `X-Forwarded-For` format on a real request (expected `<client>,<lb>` → hops = 2); Cloud Scheduler → Cloud Run Job running the maintenance job nightly; an alert on a non-zero exit or on no `nightly_maintenance` log for 26 hours.

## Module reports

### 1. Project setup and platform kernel
- **Plan:** a monorepo with `backend` (uv, Python 3.12, FastAPI); a SQL-first migration runner; a shared kernel for config, DB, key-value store, crypto, logging, errors and HTTP middleware.
- **Dependencies:** PostgreSQL 16+ (`vector`, `pg_trgm`, `citext`), Redis in production, Node/npm for tests.
- **Built:** `balkadu/platform/*`:
  - `Settings` with production guards (Redis, real SMS, approved consent method, separate real keys for OTP, hashing and references all required);
  - problem-details errors that never echo submitted input;
  - structlog JSON with PII redaction;
  - an Argon2id hasher, HMAC helpers and opaque tokens;
  - middleware for request IDs, origin checks, double-submit CSRF and security headers (`no-store` for API responses);
  - the audit-log writer;
  - the migration runner (`python -m balkadu.platform.migrate`) with immutable-file hash checks.
- **Tests:** 23 unit tests (ages, crypto, redaction, key-value store, config guards), plus 2 integration parity tests (Python vs SQL age bands across 320 cases; UUIDv7 ordering); all migrations applied on every test run.
- **Security and privacy:** no personal data in logs; secrets only from the environment; strict `extra="forbid"` request models.

### 2. Authentication (identity)
- **Plan:** PRD M1 / FR-M1-01…03, 10–12, 15; architecture §7.
- **Built:**
  - phone OTP request and verify, with India mobile validation, HMAC-hashed codes in the key-value store, a 30 s resend cooldown, hourly per-phone and per-IP limits, and a lock after 5 wrong codes for 15 min;
  - signup with a neutral age gate: under-18s get no account and nothing is stored, and the current terms must be accepted;
  - opaque session tokens (only SHA-256 stored) in `__Host-` cookies (Secure, HttpOnly, SameSite=Lax), rolling 30-day (adult) and 14-day (teen) expiry;
  - logout and logout-all with server-side revocation;
  - a parent PIN with lockout (5 wrong attempts → 10 min);
  - learner PIN and teen password logins: generic errors with no username enumeration, timing equalisation, lockout, and a must-change-password flow.
- **Tests:**
  - 13 integration tests: signup and login, under-18 refusal, terms, invalid phone, lockout, no input echo, CSRF, origin, logout and replay, logout-all, security headers, hashed token storage;
  - OTP unit tests: single use, cooldown, lockout, hourly limit.
- **Outstanding:**
  - email magic-link login isn't built yet (FR-M1-01 lists phone OTP *or* email);
  - there's no real SMS gateway adapter: DLT-registered Indian SMS is required before production;
  - staff TOTP and Identity-Aware Proxy aren't built, so the admin API is off by default (`BALKADU_ADMIN_API_ENABLED=false`);
  - there's no global per-IP rate limit beyond the OTP limits; this is planned at the Cloud Armor layer.

### 3. Learner profiles, consent and child mode (family)
- **Plan:** PRD M1, M7 (FR-M1-04…09, 13, 14, 16), J2, J6, J10; DPDP consent.
- **Built:**
  - adult self-profiles;
  - child profiles with band derivation that mirrors the SQL functions; under-5 and 18+ are refused; allowed access modes are enforced per band; a limit of 6 children is checked by the API with the DB trigger as a race backstop;
  - consent with required and optional purposes, a current-notice check, and a pluggable `ConsentVerifier`. `declaration_v0` is a dev placeholder, refused in production until counsel approves a method;
  - consent records with HMAC pseudonymous references, a retention date, and a hashed IP and device;
  - default parent controls per band (5–8: no AI, 30 min);
  - guardianships;
  - profile reads and updates with object-level access checks (other parents get 404, never 403);
  - child mode: entering it requires a parent PIN; parent actions are blocked inside it; exiting requires the PIN;
  - learner credentials: system-suggested usernames that can't contain the child's name, simple-PIN rejection, and session revocation on change;
  - deletion scheduling with a 7-day grace period and cancellation;
  - consent withdrawal, which withdraws the records, schedules erasure, revokes sessions and blocks login;
  - account deletion, blocked while children exist;
  - an audit trail for every change.
- **Tests:** 24 integration tests, covering creation, consent, age rules, limits, privacy isolation, updates, child mode, PIN lockout, PIN/teen logins, deletion, withdrawal, account deletion, consent append-only (real Postgres only), and erasure keeping the consent evidence.
- **Outstanding:**
  - ~~editing a parent-controls endpoint (FR-M7-01)~~ built in increment 2 (see module 5 below); the controls UI comes with `frontend/`;
  - ~~birth-date correction (BR-ACC-3)~~ built: `PUT /profiles/{id}/birth-date`, max 2 corrections, audited, band change applied up or down (migration 0020); the parent screen for it is not built;
  - the 18th-birthday conversion workflow (BR-ACC-5) isn't built;
  - the nightly band refresh job isn't built: `current_band` is set at creation, so a scheduled job must update it when children cross band boundaries;
  - Hindi and Marathi consent notices need legal text;
  - ~~the job that runs `platform.process_due_deletions()` and `platform.run_retention()`~~ built as `balkadu.platform.maintenance` (F4); only the Cloud Scheduler wiring remains.

### 4. Subject and topic management (content)
- **Plan:** knowledge graph per the database design §6.4, the engine spec §7, and FR-M4-01.
- **Built:**
  - public endpoints for subjects, boards, node listing (by kind, subject, parent, board, class), node detail (parent, children, prerequisites, board tags) and multilingual fuzzy topic search (pg_trgm across EN/HI/MR);
  - a staff API for creating and updating nodes, with parent-kind rules (chapter under subject, skill under chapter);
  - prerequisite and related edges, with an app-level cycle check and the DB trigger as backstop;
  - board tags;
  - audit entries for all staff changes.
- **Tests:** 9 integration tests (8 run on PGlite, plus 1 DB-backstop test on real Postgres only).
- **Outstanding:**
  - embeddings for nodes (vector search) come with the AI gateway increment;
  - there's no AI-assisted skill proposal workflow yet (engine §7.2);
  - the pilot syllabus (Classes 4–9 Maths and Science) still has to be authored by reviewers.

### 5. Parent controls (increment 2)
- **Plan:** PRD FR-M7-01, FR-M7-02, US-M7-01; screen S-PAR-03; band caps from `family/policy.py` (review F11).
- **Built:**
  - `GET /api/v1/profiles/{id}/controls`: the child's controls plus the band's caps (time-limit range and whether a limit is required, follow-up and generation caps, whether conversation review is available, the blockable categories), so the UI can draw its sliders from the server;
  - `PATCH /api/v1/profiles/{id}/controls`: partial update of time limit, AI follow-ups, generation on/off and count, blocked categories, conversation review and weekly email. The merged result must pass `policy.validate_controls()` for the child's current band, otherwise 422 with a specific code and the caps;
  - guardians only, not in child mode; other parents get 404; self profiles 409 `not_child_profile`; profiles pending deletion are read-only;
  - no cache: enforcement will read the row on each request, so changes apply to the child's next request (FR-M7-02);
  - audit `controls.updated` (changed field names only) and `controls.conversation_review_on|off` (the source for the teen notice, FR-M6-03, until notifications exist).
- **Tests:** 19 integration tests (`tests/integration/test_controls.py`) plus the policy unit tests.
- **Outstanding:**
  - nothing enforces the controls yet: the time-limit wind-down, follow-up quota and generation quota arrive with the activities and AI gateway modules;
  - the blocked-category list is an MVP assumption (`policy.BLOCKABLE_CATEGORIES`, Q-19) and content isn't tagged with it yet (US-M4-03);
  - the PIN-protected "extend today's limit" from US-M7-01 AC1 needs time accounting first;
  - `current_band` is fixed at creation until the band refresh job exists, so caps follow the band at creation for now;
  - the teen notice for conversation review needs the notifications module.

### 6. AI gateway (increment 2)
- **Plan:** AI_ARCHITECTURE §1 (gateway), §2 (Gemini), §13 (cost); FR-P1-01, FR-P1-03, FR-P5-02; D-012.
- **Built** (`balkadu/modules/ai_gateway/`, public interface in `service.py`):
  - contracts and error taxonomy (`BudgetDenied`, `PolicyDenied`, `InputTooLong`, `SafetyBlocked`, `SchemaFailure`, `ProviderUnavailable`), each with an HTTP mapping;
  - task registry (`registry.py`) with versioned Jinja templates in `balkadu/prompts/`: every variable required; learner text only through the `learner` filter inside `<learner_input>` in the user turn (escaped so it can't close the tag); checked at startup. First task: `topic.classify` v1 (13+ only, cached 7 days);
  - `run()` lifecycle: band check (under-13s refused, D-012) → token ceiling → budget guard over `metering.budgets` (global, task, band; IST day or month; at the limit → `BudgetDenied`, "library-only"; 50/80/100% alerts logged once per period) → cache → routed provider call with per-task timeout, retries with jittered backoff (2 interactive, 5 batch) and a per-(provider, model) circuit breaker → Pydantic parse → one repair call → next route entry → post-validation;
  - every attempt recorded in `ai.calls` (outcome, attempt, tokens, cost from `ai.model_prices`, INR at `ai.fx_usd_inr`) through `write_after_request`, so costs count against budgets even when the request fails. A real provider with no price in effect fails closed;
  - `sync_prompt_versions()` at app startup records each task version (status `candidate`) and refuses to start if a template or schema changed without a version bump;
  - FakeProvider (scriptable, deterministic, free) for tests and local work; Gemini adapter over `google-genai` (Vertex AI in production via the service account; API key for local development only), with JSON-schema conversion, tier-based safety settings, thinking budget 0 by default, token counts including cached and thinking tokens, and error classification (429/5xx transient);
  - settings `BALKADU_AI_PROVIDER`, `BALKADU_AI_MODELS`, `BALKADU_GCP_PROJECT`, `BALKADU_GCP_LOCATION`, `BALKADU_GEMINI_API_KEY`; production requires Vertex AI, a project and explicitly set model IDs.
- **Tests:** 26 unit tests (registry, escaping, schema conversion, breaker, cost formula, Gemini adapter with real SDK response types, config guards) and 22 integration tests (`test_ai_gateway.py`: every lifecycle step and outcome).
- **Outstanding:**
  - no model prices are seeded: add `ai.model_prices` rows for the chosen models before using Vertex AI (calls fail closed without them);
  - model IDs are placeholders until the evals (§12) choose them; no eval suites yet, so no prompt version is promoted from `candidate`;
  - not built yet: streaming (Studio SSE), batch prediction, provider context caching, embeddings (do F18's side table first), OpenTelemetry spans, `count_tokens` (a character estimate is used instead);
  - per-profile allowances (follow-ups, generations per day) belong to the calling modules with the parent controls; the gateway enforces only the money budgets;
  - not yet called against live Vertex AI.

### 7. Journey library (increment 2)
- **Plan:** PRD §6.2 journey structure, FR-M2-12, BR-CNT-1…6; AI_ARCHITECTURE §3.3–§3.5, §5.1–§5.2.
- **Built** (`modules/content/journey_schema.py`, `library.py`):
  - `JourneyContent` v1: hook, 2–5 explanation cards, up to 2 template diagrams (number line, bar model, labelled diagram, flowchart, timeline, comparison table, with geometry checks), 4–10 items (MCQ, matching, fill-in, flashcard), explain-back prompt, recap; camelCase over HTTP;
  - per-band rules (`validate_for_band`): words per card, sentence length, card and key-term counts, which item types each band gets, explain-back required for 13+ and not used under 13, no "all/none of the above", no negative stems under 13, at least 3 scored items. All problems are returned together;
  - storage: learner-safe steps in `journey_versions.content`; items with answer keys in `content.items`; immutable versions;
  - staff API (`/api/v1/admin/content/journeys`): create, add version, publish, unpublish, read (rebuilds the authored document). Publishing by a reviewer is the human review: source becomes `library_reviewed` and MCQ/matching/fill-in keys are marked verified by a human (explain-back stays rubric-graded, flashcards never scored). All audited;
  - learner view: answer keys, rationales and explanations stripped; MCQ options and matching right-hand column in a stable per-(learner, item) shuffled order that scoring will reuse; `scored` flag per item (FR-M3-01); "Made with AI" / "Made with AI · reviewed" labels (FR-M2-12); English fallback marked; band must match exactly and under-13s see only reviewed content (also a database CHECK);
  - library lookup by topic node: learner's language first, then difficulty nearest the target (2 until mastery exists, US-M2-02 AC2), then popularity; each hit counted, and an auto-validated journey requested 3 times enters human review once (BR-CNT-5).
- **Tests:** 21 integration tests (`test_journeys.py`) plus unit tests.

### 8. Studio, first slice (increment 2)
- **Plan:** PRD FR-M2-01…03, FR-M2-13, US-M2-01 AC1/AC4, US-M2-04; AI_ARCHITECTURE §3.1–§3.2, §11.5, §14.2; D-012.
- **Built** (`modules/studio/`, routes under `/api/v1/studio`):
  - `POST /journeys` by `nodeId` (library lookup) or typed `topic`: 5–8 get 403 `free_text_not_allowed` (tap choices only); 9–12 search the reviewed catalogue with no AI (D-012); 13+ and adults go through `topic.classify` and the policy table (tier × safety category → allow, reviewed-only, block, safety protocol), then clarify (409 with options), too broad (422 with suggestions), library hit (200, with up to 3 alternatives and `guidedMode` for homework-copy intent) or `not_in_library` (404 with journeys from the same subject). An AI outage returns 503 instead of serving unclassified free text (FR-M2-02);
  - safety protocol (FR-M7-05): fixed supportive text in EN/HI/MR with helplines (Tele-MANAS 14416, plus Childline 1098 for minors) and a P1 `safety.cases` row written after the request, so it survives the error response; the learner's words are not stored;
  - `GET /catalogue` (by node or subject) and `GET /journeys/{id}` (current version, or a version the learner has a session on);
  - sessions: `POST /sessions` starts or resumes the open session (201/200), `GET /sessions[?status=]`, `GET`/`PATCH /sessions/{id}` for step and item position, completion and abandonment; positions are checked against the pinned version; sessions keep their version when a journey is revised or unpublished (`journeyAvailable: false` → "This lesson is being improved");
  - `family.current_learner()`: the profile a request acts for (PIN/teen login, or the account's active profile), with the consent check.
- **Tests:** 24 integration tests (`test_studio.py`) and policy/shuffle unit tests.
- **Outstanding (next slices):**
  - ~~generating a journey on a library miss~~ built (module 9);
  - activities: submitting answers, scoring with the same option order, XP and mastery (M3, M4);
  - follow-ups and "explain another way"; blocked-category filtering once content is tagged (Q-19); time limits;
  - topic requests from 9–12 that miss the catalogue aren't queued for review yet (needs a topic-request table);
  - parent notification for safety cases (notifications module, playbook [L]); crisis text and helplines need review (Q-20);
  - embedding-based library matching (after F18); matching is by fuzzy topic search for now.

### 9. Journey generation (increment 2)
- **Plan:** PRD FR-M2-04…06, US-M2-01 AC2/AC3, FR-P5-01, NFR-03; AI_ARCHITECTURE §3.1–§3.5, §5.3, §11; review F17; D-012.
- **Built** (`modules/studio/generation.py`, migration 0015, four new prompt templates):
  - on a library miss for 13+ or an adult (and not a sensitive topic for a minor), `POST /studio/journeys` charges one generation from the learner's daily allowance (parent controls for teens; 3 a day for adults) in `metering.daily_usage` with an atomic guarded upsert, finds or creates a `topic` node for the classified topic, creates the job and returns **202** `{jobId, allowanceRemaining}`. One open job per learner (a repeat request returns it, no extra charge). Allowance used → 429 with `resetsAt` (IST midnight); generation switched off by a parent → 403 `generation_off`;
  - the job starts only after the request commits (new `platform.db.after_commit`) and runs in its own short transactions (`Database.unit()`): stage 1 (`journey.outline_understand`) with band and Devanagari/English script checks and one regeneration with feedback → the Understand cards go to the progress stream at once → stage 2 (`journey.visualise_practise`) with full band validation and one regeneration → all answer keys checked in one `item.verify` call (agreement and confidence ≥ 0.8 → `verified` by `verifier_agreement`; otherwise practice only) → `safety.moderate_output` for 13–17 with the T3 thresholds (adults skip it, F17) → stored as a published `library_auto` journey with provenance (prompt task, version, model) and a validation summary;
  - a model refusal ("UNSAFE"), validation failing twice, moderation, budget or AI failures end the job (`blocked` or `failed` with a code) and **refund the allowance** (US-M2-01 AC3); job cost is recorded in INR;
  - `GET /studio/jobs/{id}` (status, Understand preview, failure message and up to 3 related catalogue journeys) and `GET /studio/jobs/{id}/events` (SSE: `stage`, `step_ready`, `complete` / `failed`; polls the job row so it works across instances; closes after 60 s);
  - library-first now needs a close topic match (similarity ≥ 0.6) on the classified path, so a similar topic doesn't get the wrong lesson; 9–12 catalogue search stays lenient;
  - in-process runner (asyncio tasks, drained on shutdown); a job left open for 10 minutes by a crashed process is failed and refunded on the learner's next request.
- **Tests:** 19 integration tests (`test_generation.py`) and 6 unit tests (verifier agreement, moderation thresholds, keys hidden from the verifier, script check).
- **Outstanding:**
  - not yet run against live Vertex AI; prompts are `candidate` until eval suites exist (§12), and the latency targets (first card ≤ 6 s, full journey ≤ 20 s) are unmeasured;
  - SymPy checking of `math_check` claims is not built (keys rely on the verifier);
  - stage 1 and stage 2 run in sequence after the request; streaming the model output itself is not used;
  - a queue-backed worker (Cloud Tasks or similar) instead of in-process tasks before scale-out; a model call holds a database connection for its duration;
  - generation for catalogue (`nodeId`) misses; personalised difficulty from mastery; the glossary and learner-context inputs of the stage 1 prompt;
  - the review queue for low-confidence journeys and language QA for hi/mr (only the script check runs).

### 10. Activities and scoring (increment 3)
- **Plan:** PRD FR-M3-01…05, FR-M3-07, FR-M3-08, US-M3-01…04; LEARNING_INTELLIGENCE §6.1–§6.3; AI_ARCHITECTURE §14.1–§14.2, §15.1; D-012.
- **Built** (`modules/activities/`, `modules/intelligence/models.py`, migration 0016, prompt `explain/grade.v1`):
  - `POST /api/v1/activities/attempts` with a required `Idempotency-Key` (8–64 chars): a repeat with the same key and body returns the first result (200, `Idempotent-Replayed: true`); the same key with a different body → 422 `idempotency_key_reused`. Attempts are serialised per session by locking the session row. `answeredAt` is clamped to [now − 30 days, now + 5 min];
  - scoring (pure): MCQ and matching map display positions back through the same per-learner shuffle the learner saw; matching is all-or-nothing and must pair every left item once; fill-in uses the normaliser (NFC, Devanagari digits, vulgar fractions, case and whitespace, the item's unit, Indian/Western thousands separators, decimals with tolerance, fractions and mixed numbers; equivalent fractions only with the `=equiv` marker); flashcards are self-rated and never scored;
  - attempt rules: 2 attempts for MCQ, matching and fill-in (the second only after a wrong first), 1 for flashcards and explain-back; hints used ≤ the item's hints. The answer and explanation are revealed only when the item is finished (right, or after attempt 2), never before;
  - only a `verified`, not invalidated key counts (BR-CNT-3): other items return `practiceOnly: true`, with no evidence and no session score;
  - evidence (`intelligence.evidence`) when a counted item is finished and the item or the journey's node is a skill: correct, first attempt, hints, time and weight (0.2 for answers under 1 s); `evidence.outcome_y()` holds the §6.2 y table for the mastery model;
  - session score: `itemsScored` / `itemsCorrect` on `SessionOut`; completing a session closes items left after a wrong first attempt as wrong, so leaving can't hide a mistake;
  - explain-back (13+ and adults only): 20–300 characters; phone numbers and e-mail addresses refused (422 `personal_data`) before any model call; `explain.grade` v1 (flash-lite, temperature 0, 8 s, post-validated to one judgement per key idea); gate: score cross-check (confidence − 0.3 when off by more than 1), counted when confidence ≥ 0.7 and not off-topic/unsafe; feedback trimmed to 80 words; off-topic or unsafe text gets fixed feedback and no score; stored in `activities.gradings`; evidence weight = confidence. An AI failure stores nothing, so the same key can be retried;
  - wrong-answer reports: `POST /api/v1/activities/items/{id}/reports` (learner's own session required) opens a P3 `content_report` / `wrong_content` case on the item with the learner's last answer (no free text); one open case per learner per item; the learner's earlier evidence on the item is invalidated and later attempts on it are practice until the case closes;
  - nightly job purges idempotency records older than 30 days.
- **Tests:** 57 unit tests (`test_activities_unit.py`: normaliser, scoring, y table, rapid-guess weight, gate, personal-data check) and 24 integration tests (`test_activities.py`), plus one maintenance test.
- **Outstanding:**
  - XP, mastery and badges in the attempt result are fixed (0 / null / []) until increments 4 and 5;
  - SymPy equivalence for `expression` answers (compared as text without spaces for now) and for `math_check` claims;
  - input moderation (`safety.moderate_input`) for explain-back text: the personal-data check, the grader's off-topic/unsafe flag and, since 2026-12-07, its self-harm flag (opens a P1 case and shows helplines, grader prompt v2) run; no separate moderation call;
  - item health monitoring (§6.4), hint and attempt analytics;
  - offline download of journeys (the frontend's IndexedDB queue uses this endpoint);
  - the explain-back threshold (0.7) is an assumption until the eval suite (§12) calibrates it.

### 11. Frontend scaffold (F1)
- **Plan:** SYSTEM_ARCHITECTURE §5.1–§5.5; DESIGN_SYSTEM (tokens, skins, dark mode, fonts); DEVELOPMENT_PLAN F1.
- **Built** (`frontend/`):
  - Next.js 16.4 (App Router, Turbopack), React 19, TypeScript strict with `noUncheckedIndexedAccess`; ESLint (Next core web vitals);
  - `scripts/build-tokens.mjs` generates `src/styles/tokens.css` (`--bk-*` variables) and `theme.css` (Tailwind v4 `@theme inline`) from `design-tokens.json`: colours, type scale, spacing, radius, shadows, motion, breakpoints, layout and z-index; per-skin type scale, card radius and Sprout touch targets via `data-skin`; dark mode for Studio and Focus only (OS preference or `data-theme`); 1.15× line height for Devanagari via `lang`;
  - fonts self-hosted through `next/font` (Mukta, Anek Latin, Anek Devanagari, Baloo 2; Latin and Devanagari subsets);
  - next-intl routing for EN/HI/MR (English unprefixed, `/hi`, `/mr`), message catalogues, a language switcher, localised not-found page; locale handling in `src/proxy.ts` (Next 16's name for middleware);
  - typed API client: types generated from `openapi.json` by openapi-typescript, `openapi-fetch` with credentials, a CSRF double-submit middleware and a problem-details type; `/api/*` forwarded to FastAPI in development;
  - a placeholder home page that exercises all of the above (the real landing page is F2);
  - CI job `frontend`: tokens and API types up to date, lint, types, Vitest, build, initial-JS budget (≤ 250 KB gzipped per pre-rendered page).
- **Tests:** 18 Vitest tests (skins, CSRF middleware and cookie parsing, problem detection, catalogue key parity, token generation). Checked in the browser: EN and MR render with the right fonts, line height and active language; no console errors; no sideways scroll at 375 px.
- **Outstanding:**
  - initial JS is already 194 KB of the 250 KB budget for a near-empty page (React, Next runtime, next-intl); watch it as screens are added;
  - Hindi and Marathi strings are drafts awaiting native-speaker review;
  - not built yet: PWA manifest and service worker, offline IndexedDB stores, TanStack Query, Radix primitives, Storybook, Playwright and axe, Lighthouse CI (they arrive with the screens that need them, F2–F8);
  - the backend's `allowed_origins` default is `https://localhost:3000`; local development over http needs `BALKADU_ALLOWED_ORIGINS` set.

### 11a. Frontend F2, first slice: live sign-up and sign-in
- **Built:** `src/lib/api/auth.ts` (typed `requestOtp`, `verifyOtp` with sign-up details and terms version, `createSelfProfile`, `chooseProfile`, `toPhone`, and kind messages for the API's error codes; outcomes are values, never throws) with 8 Vitest tests over a fake `fetch`; `apiClient` takes an optional `fetch`. With `NEXT_PUBLIC_API_MODE=live` (and `NEXT_PUBLIC_TERMS_VERSION` matching the backend), `/start` and `/signin` call the real API: phone only (the API has no email OTP, so that option is hidden), birth month added, resend delay from the server, the code is verified together with the sign-up details when the terms are accepted (wrong code returns to the code step, `under_18` to the parent step), then the self profile is created and chosen. Without the flag the clickable demo is unchanged (checked in the browser).
- **Outstanding:** only auth is live; every other screen still reads demo data, and a live sign-in also sets the demo state so those pages render. Not yet run end to end against a running backend (needs Postgres); email OTP is not supported by the API; Next: F4 learner and Studio.

### 11b. Frontend F2, second slice: live add-child and consent
- **Built:** `src/lib/api/family.ts` (`getConsentNotice`, `createChild`, `setParentPin`, `setLearnerCredential`; same outcome-values style as `auth.ts`) with 7 Vitest tests; more kind messages for `too_young`, `is_adult`, `child_limit_reached` and the consent codes. With `NEXT_PUBLIC_API_MODE=live`, `/parent/add-child` fetches the consent notice in the parent's language, sends the two required purposes (plus the optional one only if ticked) with the declaration and the notice id, and creates the child. Child mode then sets the parent PIN (4 to 6 digits); PIN and teen login set the child's secret and show the generated username. If the second call fails after the profile exists, the page says so rather than inviting a duplicate. A profile that comes back not `active` shows "waiting for consent to be verified". The OTP step is replaced by a note, because the verifier already relies on the phone verified at sign-in. Demo mode is unchanged (checked in the browser).
- **Outstanding:** the controls step shows a note instead of the demo values (the real defaults come from the server and are editable once F3 lands); the consent notice is fetched in the UI language, not the child's; not yet run against a live backend.

### 11c. Frontend F3: live parent pages
- **Built:** `src/lib/api/parent.ts` (`listProfiles`, `getSummary`, `getControls`, `patchControls`, `withdrawConsent`, plus pure mappers from the API shapes to the screens' shapes) with 9 Vitest tests, and a `useFamily()` hook that returns the demo family or, with `NEXT_PUBLIC_API_MODE=live`, the parent's children and each child's latest weekly summary. With the flag on:
  - **Family overview** shows real children, their mastered skills, journeys, minutes per day, "needs help" and safety-flag counts, and "consent pending" for a profile not yet active, with loading, error and empty states;
  - **Weekly reports** are built from the summary (skills mastered, the skill that needs help); the demo's offline tips are hidden because the API has none;
  - **Controls** load the child's real controls and caps (time-limit range, follow-up and generation caps, blockable categories, conversation review only where available). Changes save at once and the server's answer replaces the screen's value; a refused change shows the API's message;
  - **Withdraw consent** calls the API and returns to the family page;
  - **Child page** shows only the Controls tab in live mode.
  Demo mode is unchanged (all four pages checked in the browser; the check caught a missing `"use client"` on Reports, now fixed).
- **Outstanding:** the child page's Progress, Activity and Conversations tabs are still demo-only (so hidden in live mode); blocked-topic labels are the category codes made readable, pending proper translations; the new-journeys switch does not yet disable itself when the server says generation is not allowed (the server refuses and the message shows); not yet run against a live backend.

### 11d. Frontend F4, first slice: live Learn catalogue
- **Built:** `src/lib/api/learner.ts` (`listSubjects`, `listCatalogue`, `toCatalogueItem`, `subjectChoices`, `isUuid`) with 5 Vitest tests, and a `useCatalogue()` hook. With `NEXT_PUBLIC_API_MODE=live`, `/app/learn` lists the ready lessons the API returns for the active profile (band and subject filtering is the server's), the subject tiles come from `/content/subjects` in the UI language (falling back to English), and the search box filters by title. Lesson cards link to `/app/journey/<id>` for real ids. Loading and error states show. Demo mode is unchanged (checked in the browser).
- **Outstanding:** opening a lesson still goes to the demo `JourneyStudio`, so the next slice wires sessions (start, steps, practice, answers, follow-ups); "Create a new journey" is hidden in live mode until then; the Class and Board filters are still demo-only (the API has no matching filter); card progress rings need the session list; the learner home (recommendations, dashboard) is still demo data.

### 11e. Frontend F4, second slice: live journey reading path
- **Built:** `src/lib/api/studio.ts` (`getJourney`, `openSession` which resumes the learner's open session for the journey or starts one, `saveStep`, and pure helpers `cardsOf` and `splitTerms`) with 6 Vitest tests; `LiveJourney.tsx`, shown by `JourneyStudio` when `NEXT_PUBLIC_API_MODE=live` and the id is a real journey id. It loads the journey and session together, shows Discover (the hook, length, question count), Understand (cards with tappable key terms and examples) and Visualise (the "what to notice" points), saves the step to the session as the learner moves, and resumes where they left off. Demo journeys are unchanged (checked in the browser).
- **Outstanding:** the live path stops after step 3 with a "Practice is coming" screen. Still to build: a renderer for the six visual templates (bar model, number line, labelled diagram, flowchart, timeline, comparison table), the five practice item types with server-graded attempts, explain-back, results (score, XP, mastery from the server), recommendations, the Ask panel (follow-ups), report-a-problem, and the "create a new journey" job flow. Not yet run against a live backend.

### 11f. Frontend F4, third slice: live practice, graded by the server
- **Built:** in `studio.ts`, `submitAttempt` (with the per-answer `Idempotency-Key`), `responseOf` (the documented answer shape per question type, nothing sent until there is an answer), `emptyDraft`, `practiceItems`, `explainItem` and `promptOf`; `components/learning/LivePractice.tsx` for multiple choice, fill in the blank, matching (a choice per left item) and flashcards (flip, then rate). It sends each answer with its hints and time taken, shows the server's verdict and explanation, offers the second try as attempt 2, shows "Practice (unscored)" for unverified items, and shows the server's error without losing the answer. `LiveJourney` now runs steps 1 to 4 and ends with the score the server confirmed. 12 helper tests and 3 component tests (answer, retry, hint and error).
- **Outstanding:** explain-it-back (the Create step), the results step (XP, mastery and badges shown from the attempt results), recommendations, the Ask panel (follow-ups), report-a-problem and the diagram renderer; the live path still ends after practice. The answer's XP and mastery fields are returned by the server but not yet shown. Not yet run against a live backend.

### 11g. Frontend F4, fourth slice: live explain-it-back and results
- **Built:** `components/learning/LiveExplain.tsx` (the Create step: the learner's text goes to the attempts API; the server's score, "what you got right" and "one thing to add" are shown, with "practice feedback, doesn't count" when the grade is uncounted) and the finish of `LiveJourney`: after practice (and explain-back, when the lesson has one) it completes the session, then shows the results from the server: score, XP (the sum of each answer's XP plus the completion award), the skill's standing after the last counted answer, and any new badges, with a retry if completing fails. In `studio.ts`: `completeSession`, `outcomeOf`, `earnedFromPractice`, `masteryOf`, `badgeName`. 5 more helper tests and 3 component tests (needs a real attempt, sends once and shows feedback, uncounted feedback).
- **Outstanding:** recommendations ("what's next"), the Ask panel (follow-ups), report-a-problem, the diagram renderer and "create a new journey"; the results show the skill's score after the lesson but not the score before it (the API returns only the after value); badge names are the code made readable, pending translations; the learner home and rewards pages are still demo data. Not yet run against a live backend.

### 11h. Frontend F4, fifth slice: live learner home
- **Built:** in `learner.ts`, `getMe`, `getProfile`, `getDashboard`, `getRecommendations`, `reasonText` (a "Because…" line per reason code, using the server's figures, FR-M4-08), `resumeOf`, `upNext` and `skillName` (3 more tests); a `useLearnerHome()` hook that finds the active profile through `/auth/me`, then loads the profile, dashboard, recommendations and open sessions together. With `NEXT_PUBLIC_API_MODE=live` the home shows the learner's real name, the open journey as "Continue" with its saved step, the "Up next" cards with reasons, level and XP (progress is `xpIntoLevel / xpForNext`; the API's `xpForNext` is the whole level's need), the weekly goal (achieved and target from the server), and the skill list. First-run is "no journeys yet and nothing open", and its starter cards are real lessons. A recommendation without a ready journey opens Learn on that topic. Search and suggestions go to Learn; the "new journeys left" line is hidden. Demo mode is unchanged (checked in the browser).
- **Outstanding:** the Skills page, the Rewards page and Settings are still demo data (the same dashboard call feeds the first two); the greeting shows a blank name for a moment while loading; "Create a new journey" and the Ask panel are still to come; recommendations carry no length, so those cards omit the minutes; not yet run against a live backend.

### 11i. Frontend F4, sixth slice: live Skills and Rewards
- **Built:** in `learner.ts`, `getSkills`, `getRewards`, `markBadgeSeen` (the API answers 204 with no body, handled as success), `groupBySubject`, `skillAdvice` and `unseenBadges` (4 more tests); `useSkills()` and `useRewards()` hooks that load for the active profile from the session. With `NEXT_PUBLIC_API_MODE=live`:
  - **Skills:** subject tabs come from the learner's own skills (labels in the UI language), with the same list and map views, mastery filter, and a panel that says what a skill needs next. Practise links open Learn on that skill. Empty, loading and error states show;
  - **Rewards:** level and XP (progress is `xpIntoLevel / xpForNext`), the weekly goal and streak, the badge grid from the server (earned and locked), milestones built from the dates badges were earned, and opening an unseen badge tells the server it was seen.
  Demo mode is unchanged (both pages checked in the browser).
- **Outstanding:** the API has no chapters, so live skills are one list per subject; the active-days strip is demo-only (the API gives a streak, not days); badge icons are one generic star until the art keys have icons, and names are the server's English titles; "Explored topics" is hidden in live mode; Settings is still demo; the Practise link searches by the skill's name rather than opening its lesson directly; not yet run against a live backend.

### 11j. Frontend F4, seventh slice: live Ask panel (follow-ups)
- **Built:** in `studio.ts`, `listFollowups`, `askFollowup` (the screen's step counted from 0 becomes the server's 1 to 7), `canAskFollowups` (13 and over only), `exchangeOf` and `exchangesOf` (6 tests); readable messages for `followups_not_allowed`, `followups_off`, `followup_quota_reached`, `question_required`, `personal_data` and `step_out_of_range`; `components/learning/LiveAsk.tsx` with 5 component tests. In a live journey, learners 13 and over get an Ask button that opens the panel as a drawer: it restores the answered questions of the session, shows "n/limit left today" from the server's own count, sends the question with the current step, and has an "Another way" button (explain it another way, no typing). An answer is labelled "Made with AI"; a refusal or redirect shows the server's fixed text without that label; a safety message shows the helplines and none of the learner's words; when the day's allowance is used or the profile has questions off, the box is disabled with a kind note. Demo mode is unchanged (checked in the browser).
- **Outstanding:** the panel is not offered on the results step; a redirect has no "start a new journey" button yet (that needs the generation flow); the Ask panel is a drawer on every screen size rather than a side column on desktop; report-a-problem, the diagram renderer and "create a new journey" are still to come; not yet run against a live backend.

### 11k. Frontend F4, eighth slice: live pictures and report-a-problem
- **Built:**
  - **Pictures:** `parseSpec` and `picturesOf` in `studio.ts` read the Visualise step's data into one of the six approved templates, and refuse data that doesn't fit (nothing is drawn from guesses); `components/learning/Picture.tsx` draws number line, bar model, flowchart, timeline and comparison table, each with a text alternative and its caption; a labelled diagram lists its parts under its subject. The live Visualise step shows each picture and its "what to notice" points, and keeps the notes when a picture can't be drawn.
  - **Report a problem:** `reportItem` (one tap, no free text; the server records the learner's last answer and the item stops counting). After answering a question the learner can say "I think this answer is wrong", once; they are thanked and told it won't count against them.
  Tests: 10 helper tests, 5 picture tests and 1 more practice test.
- **Outstanding:** the illustrated art for labelled diagrams (plant, cell, water cycle and the rest) is not drawn yet, so those list their parts; report-a-problem is on practice questions only (not on cards or pictures); "create a new journey" and Settings are still to come; not yet run against a live backend.

### 11l. Frontend F4, ninth slice: creating a new journey
- **Built:**
  - **Helpers** in `studio.ts`: `requestJourney` (topic in, a ready lesson or a job out), `getJob`, `isDone`/`isStopped`, `jobStatusText` and `topicStop`, which turns the server's refusal codes into what the learner sees: helplines for a safety message, a plain stop for a blocked topic, choices for an unclear or too-big topic, and the server's own words for the rest.
  - **`LiveCreate.tsx`** (live mode, `/app/journey/new?topic=…`): a ready lesson opens at once; a queued job is followed every 2 seconds (a dropped connection is retried, and it gives up after 5 minutes) and opens the journey when done. A failed, blocked or cancelled job shows the server's message, close ready lessons and a note when today's count was given back. A safety message never repeats what the learner typed. Choosing an option searches again.
  - **Learn:** "Create a new journey" now shows in live mode and the server decides who may use it and how many are left; demo mode is unchanged.
  Tests: 8 helper tests and 6 screen tests.
- **Outstanding:** progress comes from polling, not the job's event stream; the generating screen doesn't show how many new journeys are left today (the queue response carries it); the home search still goes through Learn; Settings is still demo; not yet run against a live backend.

### 11m. Frontend F4, tenth slice: live Settings
- **Built:**
  - **`lib/api/account.ts`:** `getWeeklyReport`, `setWeeklyReport`, `updateProfile` (only the fields given), `deleteAccount`, `cleanName` (trimmed, 1 to 40 characters) and `graceText`.
  - **`components/settings/LiveAccount.tsx`**, shown in live mode on Settings: change your name and lesson language (saved to the profile); the weekly-report switch (account holders only; put back if saving fails); delete my account with a confirmation, then the last day of the grace period. A learner session sees only the profile part. The server's reason is shown when children's profiles still exist.
  - In live mode the demo-only "Reset demo data", "Download my data" and the demo delete dialog are hidden. Demo mode is unchanged.
  Tests: 4 helper tests and 4 screen tests.
- **Outstanding:** ~~"Download my data" has no endpoint yet~~ now built (section 11w): the live Settings page downloads the active profile's data; the interface language and the lesson language are two separate settings; read-aloud, data saver and theme are still stored on the device only; the teen "what my parent sees" panel is static text; not yet run against a live backend.

### 11n. Frontend F7, first slice: staff review queue and safety cases
- **Built:**
  - **`lib/api/admin.ts`:** `reviewQueue`, `claimTask`, `decideTask`, `caseInbox`, `acknowledgeCase`, `closeCase`, plus `dueText`, `byUrgency` (overdue, then P1 first, then soonest), `humanize`, `isStaff`.
  - **`/admin`** (`AdminShell`): a staff-only area with Review queue and Safety cases. In live mode it checks the session is a staff account first (the server checks the role again); in demo it says the screens need the live service.
  - **Review queue:** filter by status and reason; claim a task; approve, or reject with a note (the screen asks for the note before sending, the server insists on it too). A lost race ("someone already picked this up") shows the server's words and refreshes the list.
  - **Safety cases:** open or closed, most urgent first, an overdue banner, deadline in words; acknowledge, then close with what was done.
  Tests: 7 helper tests and 7 screen tests.
- **Reader (added after):** each task has "Read the journey" (`ReviewPreview.tsx`, from the admin journey view): objective and hook, every card with its example and key terms, the pictures (drawn with the learner renderer; one that doesn't fit its template is flagged as "learners won't see it"), every question with the options, the marked right answer, the explanation and the maths check, the explain-it-back prompt with the model answer and the grader's key ideas, and the recap. `itemWarnings` flags a marked answer outside the options, duplicate options, no accepted answer and a missing explanation; these prompt a closer look and don't replace reading. 3 more helper tests and 2 more screen tests.
- **Outstanding:** the reviewer can't compare a version with the previous one, or edit in place (reject with a note instead); the content editor (nodes, edges, journeys, versions, publish), analytics summary, support lookup, class reports and config screens are not built; no staff sign-in with a second factor (a backend gap); the screens don't tell a reviewer from a moderator, so the other role's screen shows the server's refusal; not yet run against a live backend.

### 11o. Frontend F8: hardening (end-to-end, accessibility, offline, speed)
- **Built:**
  - **Playwright** (`frontend/e2e`, `npm run e2e`, config in `playwright.config.ts`): runs against the demo (no backend) in the machine's own Chrome, at 360 px (phone) and 1280 px. `journeys.spec.ts`: J1 (guest starts, picks a language, finds a ready lesson), J1/J4 (a practice answer is checked), J3 (child mode greeting), J5 (a teen sees what the parent sees), J6 (a control change survives a reload), language switch, and a check that the first Tab goes to "Skip to main content" and nothing scrolls sideways. J7 (class codes) has no screens yet.
  - **axe** (`a11y.spec.ts`): 14 screens at both widths, WCAG 2.1 A and AA. The first run found 13 failures, all fixed: the success green on its soft background was 4.49:1 (the token is now `#1A7650`, 4.9:1; design tokens and design system doc updated), the parent header's logo label didn't contain its visible text, the phone "switch profile" link had no name, the step dots had a label on a plain span, and the landing page's sideways-scrolling list couldn't be reached by keyboard. All 28 scans pass.
  - **Installable and offline:** `manifest.ts` and icons (SVG, plus 192 and 512 px PNG made by `scripts/make-icons.mjs`), a hand-written service worker (`public/sw.js`, registered in production only): pages network-first with the last copy when offline and an offline page as a last resort; built files and fonts cache-first; the API is never cached. An offline banner on every screen. `offline.spec.ts` (run against a production build with `E2E_PROD=1`) checks the manifest and icons, and that an opened page still opens offline while a new one shows the offline page. It found and fixed a bug in the worker (the copy was cloned too late, so nothing was stored).
  - **Speed** (Lighthouse 13, mobile, production build): landing 97 performance (LCP 1.3 s); home 80 and a journey 83 (LCP about 4.7 s); accessibility 100, SEO 100 and best practices 96 on all three. Initial JS 198.7 KB gzipped (budget 250 KB). The favicon 404 is fixed.
  Tests: 28 axe scans, 14 journey checks, 4 offline checks (all pass); the 140 unit and component tests still pass.
- **Outstanding:** the home and journey LCP is slow because their first paint waits for the demo data to load in the browser (in live mode it comes from the API; measure again there); Lighthouse isn't wired into CI and the e2e suite isn't run in CI yet (no pipeline exists); downloading journeys for offline use and the offline answer queue (FR-M3-07: IndexedDB, replay with the same idempotency key) are not built, so offline today means "pages already opened still open"; the e2e checks cover the demo, not the live API; keyboard walkthroughs of the Studio and activities are not recorded; no visual regression snapshots; Hindi and Marathi screens are not scanned.

### 11p. Infrastructure: container images and a local stack (first slice)
- **Built:**
  - **`backend/Dockerfile`** (build from the repository root: `docker build -f backend/Dockerfile -t balkadu-api .`): two stages with `uv sync --frozen --no-dev` (the lock file decides every version), Python 3.12 slim, runs as a non-root user, health check on `/api/health`, listens on `$PORT` (8000 by default, as Cloud Run sets it), uvicorn told not to read forwarded headers (the app does it with `BALKADU_TRUSTED_PROXY_HOPS`). The same image runs the migrations (`python -m balkadu.platform.migrate --dsn …`) and the nightly job (`python -m balkadu.platform.maintenance`) by changing the command; `database/` is copied next to the code because the migration runner looks for it there. `backend/Dockerfile.dockerignore` keeps tests, docs, secrets and `.venv` out.
  - **`frontend/Dockerfile`**: `npm ci`, `npm run build` with `NEXT_OUTPUT=standalone` (new, off by default in `next.config.ts`, so normal builds are unchanged), then only the self-contained server, static files and `public/` in a non-root runtime image with a health check. `NEXT_PUBLIC_API_MODE` and `BALKADU_API_ORIGIN` are build arguments (both are fixed at build time).
  - **`compose.yaml`** (`docker compose up --build`): Postgres 16 with pgvector, Redis, a one-shot `migrate`, the API, and the web app in live mode on http://localhost:3000; `docker compose run --rm maintenance` runs the nightly job. Throwaway keys, console SMS, the offline fake AI provider, ports bound to localhost only.
  - **Checked without Docker:** the standalone web build was made and started the way the image does (pages redirect to the right language, manifest, service worker and icons are served); the backend settings load with the compose values; `compose.yaml` parses and its services and dependencies are as intended.
- **Not checked:** **neither image has been built and no container has run**, because Docker isn't installed on this machine. The first `docker compose up --build` may need small fixes (for example the `uv` version pin, or a missing file in a copy step). I haven't seen the API start against Postgres in a container.
- **Outstanding:** Terraform (Cloud Run for the API and web, Cloud SQL PG16 with pgvector, Memorystore, Secret Manager, Mumbai region), Cloud Scheduler for the nightly job, Cloud Armor, alerts (non-zero exit; no `nightly_maintenance` log in 26 hours); image build and push in CI; image vulnerability scanning; a separate migration role for production.

### 11q. Infrastructure: Terraform for Google Cloud (first slice; never applied)
- **Built** (`infra/terraform/`, one root module per environment, one GCP project and state prefix each; see its README for the first-time steps and each release):
  - **Network and data:** private VPC and subnet, Cloud NAT for outbound only, Cloud SQL PostgreSQL 16 (private address, TLS only, daily backups kept 30 days, point-in-time recovery 7 days, zonal until `db_high_availability`), Memorystore Redis 7 with AUTH. Nothing has a public address.
  - **Secrets and identities:** the three keys (one per purpose, all different), the database URL and the Redis URL in Secret Manager, generated by Terraform; one service account per workload, the API's read access granted per secret, Vertex AI used through the service account (no API key).
  - **Run:** Cloud Run services `api` and `web` (ingress only from the load balancer), and two jobs using the API image: `migrate` and `maintenance`. Health probes on `/api/health` and `/manifest.webmanifest`.
  - **Edge:** global HTTPS load balancer with a managed certificate (`/api/*` to the API, everything else to the web app, HTTP redirects to HTTPS), Cloud Armor (SQL injection and XSS rules, a per-address rate limit).
  - **Operations:** Cloud Scheduler starts the nightly job at 02:30 India time; an uptime check and alerts for the site being down, API 5xx above 2% for 5 minutes, database CPU above 80%, the nightly job failing, and the scheduler failing; staging and production variable files; Artifact Registry with immutable tags.
  - **Checked:** every file parses and was put in canonical layout with the HashiCorp HCL library (no syntax errors).
- **Not checked:** **`terraform validate`, `plan` and `apply` have not run** (Terraform isn't installed here and there is no cloud project), so attribute names, provider versions and permissions may need fixes on the first `plan`; nothing was created in a real project. `.terraform.lock.hcl` doesn't exist yet and should be committed after the first `init`.
- **Known limits:**
  - **Production can't start** until a real SMS provider, a real email provider and an approved consent method exist (the API refuses to start otherwise). Staging runs as `development` with synthetic data.
  - **Alert not written:** "no nightly log in 26 hours" can't be written (Cloud Monitoring limits "absent" to 23.5 hours); a failed job and a failed scheduler are watched instead.
  - **Shared database user:** the API and both jobs use one database user that can create extensions; a narrower runtime role is later.
  - **Public invoker:** the services allow `allUsers` to invoke, but ingress limits traffic to the load balancer.
  - **Not set up yet:**
    - IAP for `/admin`
    - Cloud CDN
    - Cloud KMS keys for the consent and conversation tables
    - alerts that need app metrics (queue age, AI error rate and cost, safety-case SLA)
    - CI deploys
    - image scanning
    - SBOMs

### 12. Mastery and recommendations (increment 4)
- **Plan:** PRD FR-M4-03…08, US-M2-02 AC2; LEARNING_INTELLIGENCE §8 (`elo-v1`), §9 (rule-based recommendations), §10.1 (`mem-v1`).
- **Built** (`modules/intelligence/`):
  - `mastery.py` (pure): per-skill ability θ with item difficulty, decaying learning rate and the rapid-guess weight; score = 100·σ(θ); the five-state machine with the "two distinct days" rule for `mastered`; the memory model (stability, retrievability R, initial stability, review and lapse updates); fading after 21 days or R < 0.80, and the return to mastered only after a review day with quality ≥ 0.6. The spec's worked examples (§8.3, §10.2) are unit-test vectors;
  - `service.recompute()` replays the learner-skill's non-invalidated evidence in time order and stores the row in `intelligence.mastery` (θ and memory in `params`) plus a `mastery_transitions` row when the state changes. It runs after each counted answer or grading, after session completion closes unfinished items, and after a wrong-answer report invalidates evidence (BR-CNT-6), all in the request's own transaction. One code path serves incremental updates and full recomputes, so they cannot disagree;
  - `GET /api/v1/profiles/{id}/skills`: the learner's skills with score, state (a due fade is shown even before the job saves it), evidence count, distinct days, next review date and the target difficulty; counts per state. Own session, owner or guardian; others get 404;
  - `GET /api/v1/profiles/{id}/recommendations`: `continue` (open journey active in the last 14 days), `review` (recall below 90%, or fading), `practise` (learning or practising with evidence in 30 days, not practised today) and `next` (not-started skills whose prerequisites are all mastered or fading, class range ±1 when the profile has a class). Priorities and constraints follow §9.2: top 5, at most 1 continue and 2 review, −15 for a third item from one subject. Each item carries a `reasonCode` and `params` for i18n, no model text (FR-M4-08);
  - the nightly maintenance job saves `fading` for mastered skills whose time has come (`skillsFaded` in its log and audit row);
  - library lookup by `nodeId` uses the mastery target difficulty (§8.5) once the skill has evidence, and stays at 2 before that (US-M2-02 AC2).
- **Tests:** 20 unit tests (`test_mastery_unit.py`, including a 300-sequence check that every state satisfies the database CHECKs) and 10 integration tests (`test_mastery.py`: creation, wrong answers, invalidation, replay safety, nightly fade, each recommendation type, authentication).
- **Outstanding:**
  - XP, mastery and badge fields in the attempt result are filled since increment 5;
  - `curiosity` and `assignment` recommendations, the dismissal penalty, parent-blocked categories and the time-limit constraint (increment 6) are not applied; `continue`, `review`, `practise` and `next` are rules over the graph, not yet personalised by interests;
  - explain-back evidence uses y = 1 or 0 from `correct` (score ≥ 2); a graded 1 of 3 counts as wrong, where §6.2 would give 0.33. Add the rubric score to evidence if the eval suite shows it matters;
  - `prerequisite_gap`, `chapter_progress`, pre/post diagnostics (FR-M4-09) and per-item difficulty calibration (§8.6) are not built;
  - `current_band` still follows the band at creation (no nightly band refresh yet).

### 13. Rewards (increment 5)
- **Plan:** PRD FR-M5-01…08, US-M5-01/02, BR-RWD-1…5; database design §6.5 (ledger, trigger, badge catalogue).
- **Built** (`modules/rewards/`):
  - `rules.py` (pure): XP amounts (journey +20, item first try +5, second try +2, explain-back ≥ 2 +10, skill mastered +50, fading skill reviewed +15), the level curve (the same as `rewards.level_for_xp`: 100 more XP per level than the one before), the under-13 level floor, Monday-start weeks, band goal defaults, and the streak step with one automatic freeze a week;
  - `service.award()`: once per (profile, reason, source); the daily cap (`rewards.daily_xp_cap`, 300) is checked in code and clips the last award, with the database trigger as backstop; the profile's `profile_rewards` row is locked first, which serialises awards; an item answered in under 1 s earns nothing (BR-RWD-3). Offline syncs are dated by `answeredAt`;
  - hooks: counted correct answers and counted explain-back in `submit_attempt`; skill mastered and fading-skill review in `intelligence.recompute`; journey completion (only with ≥ 1 scored item) in `update_session`. An item reported wrong has its XP reversed by correction rows (the ledger is never updated), and under-13s keep their level floor;
  - badges: all 15 catalogue badges are evaluated from their `criteria` after each learning event (journeys, skills mastered by subject, subjects, reviews, explain-back 3s, languages, weekly goals, perfect journey, parent journey), filtered by band and granted once; unknown criteria never award;
  - weekly goal: created on first use with the band default (5–8: 2, others: 3) or last week's target; counts completed journeys; editable by the learner or a guardian;
  - streaks only for 13+ and adults; none are stored or shown under 13;
  - `GET /api/v1/profiles/{id}/rewards` (XP, level progress, daily cap, weekly goal, every band badge with earned/seen, streak), `PUT …/rewards/goal`, `POST …/rewards/badges/{code}/seen`; the attempt result now carries `xpAwarded`, `mastery` and `badges`, and the completion response carries `xpAwarded` and `badges`. No leaderboards or comparisons anywhere (BR-RWD-4).
- **Tests:** 9 unit tests (`test_rewards_unit.py`) and 14 integration tests (`test_rewards.py`: each XP rule, rapid answers, replay safety, daily cap, journey completion and first badge, no XP for unscored journeys, reversal and level floor, streaks by band, goal edit and met, badges per band, mastery XP once, access).
- **Outstanding:**
  - "adults may hide gamification" (FR-M5-08) and the optional streak switch need a stored preference; not built;
  - the weekly-goal "family challenge" and certificates are P2; parent weekly report mentions of badges come with the reports (increment 7);
  - badge titles exist in English only (Hindi and Marathi need native review); the `family_learner` criterion is a simple proxy (an adult who is also a guardian completed a journey);
  - band-adjusted XP for 5-8 stickers and the celebration copy are frontend work; no loss-aversion text is returned by the API (BR-RWD-5);
  - `explain_back` XP is paid on the counted grading only; capped awards are not retried later the same day.

### 14. Control and safety enforcement, part 1 (increment 6)
- **Plan:** PRD US-M7-01, FR-M7-02, FR-M7-04, FR-P9-01…03, BR-ACC-4; DEVELOPMENT_PLAN increment 6 items 1, 4, 5, 6.
- **Built:**
  - **Time limits** (`modules/timeguard/`, migration 0017): `POST /api/v1/time/heartbeat` (1–60 s of active time per report, stored per IST day in `metering.daily_usage`), `GET /api/v1/time/status` (limit, used, remaining, `windDown` at 5 minutes, `limitReached`). The limit is read from the parent's controls on every call, so a change applies at once (FR-M7-02). At the limit a new lesson cannot start (`POST /studio/sessions` for a new session, `POST /studio/journeys`) → 403 `time_limit_reached`; a lesson already open can be resumed and finished. `POST /api/v1/time/extend` adds 5–60 minutes for that day with the parent PIN (up to 4 h a day), through the normal PIN lockout; adults and profiles without a limit have nothing to extend;
  - **Notifications** (`modules/notifications/`, migration 0018): outbox on `notifications.messages` holding a template name and identifiers only; `enqueue_for_guardians` is idempotent by `dedupe_key`; the dispatcher sends each message in its own transaction, retries up to 5 runs, and marks phone-only parents `suppressed` with `no_email` rather than losing the alert. Two templates: `safety_case.v1` (a supportive note with the helplines, never the child's words) and `pin_lockout.v1`. Enqueued from inside the existing after-request writes, so they survive the error response. The nightly job dispatches (`notificationsSent`, `notificationsFailed` in its log); `EmailSender` has console and capture adapters, and production refuses them (`BALKADU_EMAIL_PROVIDER`);
  - **Band refresh** (`family/bands.py`, in the nightly job): children are moved to their current band; a 9-12 PIN login ends at 13 (credential and sessions removed, access mode becomes child mode); the daily limit is clamped into the new band's range; entering 13-17 turns on that band's AI follow-up and generation defaults; blocked categories are kept; each change is audited. A child who turns 18 is counted (`childrenTurned18`) and left unchanged;
  - **Report a problem** (`modules/safety/`): `POST /api/v1/reports` for a lesson or a question, by a learner or a parent, into `safety.cases` (inappropriate content, contact and personal data P2 with 24 h; wrong content and other P3 with 72 h); one open case per reporter, target and category; under-13s pick a category only.
- **Tests:** 5 time tests, 6 notification tests, 5 band tests, 5 report tests.
- **Outstanding for increment 6:**
  - the teen notice for conversation review (FR-M6-03): teens have no email; needs the teen's own contact or an in-app notice;
  - emails are English only (Hindi and Marathi need review) and only two alert templates exist; no real provider adapter, so production cannot start; a frequent scheduler should run the dispatcher between nightly runs;
  - `child_turned_18`: the 18th-birthday conversion workflow (BR-ACC-5) is still not built;
  - the time heartbeat trusts the app's seconds (capped at 60 per report); no server-side wall-clock check yet;
  - blocked-category tagging and AI follow-ups with their quota: built, see module 15.

### 15. Control and safety enforcement, part 2 (increment 6)
- **Plan:** PRD FR-M2-09…11, US-M2-05, US-M4-03, BR-AI-3, FR-M6-03; Q-19; D-012; DEVELOPMENT_PLAN increment 6 items 2 and 3.
- **Built:**
  - **Follow-ups** (`modules/followups/`, prompt `tutor/followup.v1`, AI task `tutor.followup`, no migration: `studio.followups` and `metering.daily_usage.followups_used` existed): `POST /api/v1/studio/sessions/{id}/followups` (`mode` `ask` or `explain_another_way`, step 1–7, question up to 200 characters), `GET` on the same path for the lesson's questions. 13+ and adults only (403 `followups_not_allowed` for under-13s; the database also refuses). The limit is the parent's `aiFollowupsPerDay` (403 `followups_off` at 0) or the adult free quota of 5; one allowance is taken before the model call (atomic, so two parallel requests cannot both use the last one) and given back unless the learner got an answer (BR-AI-3); at the limit 429 `followup_quota_reached`. The model is grounded in the lesson's own text (hook and cards); learner text only enters through the `learner` filter in the user prompt. What the learner sees is decided in code: personal data is refused before any model call (422); off-topic gets a fixed redirect; unsafe, contact attempt and jailbreak get a fixed refusal; confidence below 0.4 or an empty answer gets "not sure"; 13-17 answers also pass output moderation; any AI error fails closed. A self-harm signal opens a P1 safety case, alerts the parent by email, shows the helplines and stores no words;
  - **Conversation review** (FR-M6-03): `GET /api/v1/profiles/{id}/followups` for the owner or a guardian, only while the teen's `conversationReview` switch is on (403 `review_not_enabled` otherwise); safety-protocol rows are never listed;
  - **Blocked categories** (migration 0019 `content.nodes.categories`): staff tag a node through `categories` on node create and update (codes from `policy.BLOCKABLE_CATEGORIES`, validated in the API); journeys take their node's categories. For a child, nodes overlapping `controls.blocked_categories` leave the catalogue and library lookup, a journey of such a node cannot be opened or started (404; a lesson already open stays open), they are not recommended (next, practise, review, continue), and a typed topic that lands on a blocked node is refused (`topic_blocked`) instead of being generated.
- **Tests:** 19 follow-up tests, 6 category tests. Full suite: see the changelog.
- **Outstanding:**
  - ~~categories are on the node itself~~ tags now flow down (migration 0021): a tag on a subject or chapter covers its skills, and an on-demand topic inherits its subject's tags. An on-demand topic is still not tagged by what it is about until the classifier returns categories; the content editor does not show inherited tags yet;
  - the category list is still an assumption (Q-19);
  - the teen notice for conversation review (above), and no Hindi or Marathi text for the fixed follow-up messages (the client renders them from the status codes);
  - follow-up output is not yet reviewed against labelled samples (evals); thresholds (confidence 0.4, moderation scores) are [A];
  - there is no admin UI for tagging yet, only the API.

### 16. Visibility and ops (increment 7)
- **Plan:** PRD FR-M6-01, FR-M6-02, FR-M6-04, US-M6-01, US-M6-02, FR-P8-02, FR-P8-03, FR-P2-06; DEVELOPMENT_PLAN increment 7 items 1–4. No migration (tables existed).
- **Built:**
  - **Dashboards** (`modules/reports/`): `GET /api/v1/profiles/{id}/dashboard` (the learner's own home, or a guardian: XP, level, weekly goal, badges, skills by state, five recent journeys, topics explored) and `GET /api/v1/profiles/{id}/summary?end=` (the parent's view over seven IST days: skills mastered in the period and in total, in progress, journeys completed, daily minutes, topics, follow-ups used, number of safety flags without detail, and "needs help": skills with at least 3 sessions and a score under 50, each with a suggested published journey). Owner or guardian only, never in child mode (403); no conversation text and no comparison with anyone (FR-M6-06);
  - **Weekly parent email** (FR-M6-04): `weekly_report.v1`, one email per parent with a section per child (children with the email switched off are left out), queued by the nightly job once per week after Sunday 6 pm IST (idempotent by week), built at send time from the week in the outbox row (no text stored). A quiet week says so kindly and suggests a starter skill; no guilt wording. `GET`/`PUT /api/v1/notifications/preferences` turns it off (US-M6-01 AC3). Phone-only parents are `suppressed` as before. `BALKADU_PUBLIC_APP_URL` sets the dashboard link;
  - **Review queue** (`modules/review/`, reviewers): `GET /api/v1/admin/review/tasks[?status&reason]` (priority order, counts per reason), `POST …/{id}/claim`, `POST …/{id}/decision` (approve = publish as `library_reviewed` with human-verified keys; reject needs notes and unpublishes the journey if that version is live). New producers: generated journeys with verifier confidence under 0.8 (`low_confidence`), and reported lessons or questions (`learner_report`); popular and 5% sample tasks existed already. Audited;
  - **Safety case inbox** (moderators): `GET /api/v1/admin/cases[?closed]` (priority then due time, overdue flag, counts), `POST …/{id}/acknowledge`, `POST …/{id}/close` with a resolution. Audited;
  - **Analytics** (`modules/analytics/`): server-side `journey_started` and `journey_completed` events (ids and counts only, no text, no third-party SDK) and `GET /api/v1/admin/analytics/summary?days=` (super admin: per-day counts, active and returning learners).
- **Tests:** 11 dashboard and weekly report tests, 13 review and inbox tests, 4 analytics tests.
- **Outstanding:**
  - the weekly email is English only and plain text; a frequent scheduler should run the dispatcher; the Sunday 6 pm target depends on when the nightly job runs (it queues once the week has ended);
  - the topic-request queue for 9–12 misses (needs a topic-request table), the content editor UI and support lookup (FR-P8-04), pilot class reports (FR-M6-05) and configuration screens are not built;
  - staff MFA/IAP is still a prerequisite for enabling the admin API in production; the case inbox shows the report description to moderators as written;
  - analytics has only two events and no client events (return visits are derived from them); the daily KPI table is not yet filled;
  - thresholds (low confidence 0.8, needs-help 3 sessions under 50) are [A].

### 11r. Frontend F7, third slice: content editor
- **Built** (staff only, live mode; in the demo these routes show the same "needs the live service" notice as the other staff screens). A **Content** entry joins the staff navigation.
  - `/admin/content`: the subjects, and a box to open a journey by its id.
  - `/admin/content/nodes/{id}`: one subject, chapter or skill. Edit the title in English, Hindi and Marathi, the class range, the status (draft, active, retired) and categories; only changed fields are sent. List what is under it and add a chapter or skill (always created as a draft). On a skill: add or remove "learn these first" links (the server refuses loops and wrong kinds, and its reason is shown) and a link to write a journey. On a chapter or skill: edit the school-board tags (the list is replaced as a whole).
  - `/admin/content/journeys/{id}`: the whole journey as the reviewer reader shows it, every version, publish a chosen version, take a live journey down with a reason, and add a new version. A journey is never changed in place.
  - `/admin/content/journeys/new?nodeId=`: age band, language, difficulty and the content, starting from a template that has every part.
  - `frontend/src/lib/api/authoring.ts` (typed calls and helpers; 10 tests) and 16 component tests in `ContentEditor.test.tsx`.
- **Checked:** type check, lint and all 166 tests pass; the new routes load in the demo with no console errors and show the gate notice.
- **Not checked:** **nothing has run against a live backend**; the calls are tested against fake responses only. The screens were not seen as a signed-in staff member.
- **Known limits:**
  - **Journey content is JSON text**, not a form. The server checks it (card count, questions, reading level for the band) and its list of problems is shown, but a structured editor with pictures and question types is still to build.
  - **No lists:** (fixed in section 11t) the server now has staff lists of journeys and nodes.
  - **Prerequisite choices** come from the skills of the same subject that are active; a draft skill can't be picked until it is active.
  - **Roles:** the screens don't tell moderators from admins; the server decides what each may do and says so.
  - **Not here yet:** comparing two versions, translations in bulk, deleting a node.

### 11s. Frontend F7, fourth slice: analytics summary
- **Built:** an **Analytics** entry in the staff navigation and `/admin/analytics`: choose the last 7, 30 or 90 days; see active learners, learners who came back on another day, the return rate, and each event with its total and a bar per day (the daily numbers are also there as text for screen readers). Counts only, no names. Helpers `analyticsSummary`, `returnRate` and `eventRows` in `lib/api/admin.ts`; 4 tests.
- **Checked:** type check, lint and all 170 tests pass.
- **Not checked:** nothing has run against a live backend or in the browser as a signed-in super admin; the server allows this screen to super admins only and its refusal is shown to others.
- **Known limits:** no charts beyond the bars, no export, no split by age band or language (the server summary doesn't give one).
- **Left from F7:** the API has no endpoints for support lookup, class reports or config, so those screens wait for the backend.

### 11t. Staff lists for the content editor (backend and frontend)
- **Backend:** three staff-only routes (`reviewer` or `super_admin`): `GET /admin/content/nodes` (same filters as the public list, plus `status`, and it includes drafts and retired nodes), `GET /admin/content/nodes/{id}` (a draft can be opened), and `GET /admin/content/journeys` (any state, newest first, filter by `nodeId` or `status`; one line per journey). Also fixed: a node's detail now lists its draft and retired children when read by staff (before, a chapter's new draft skills did not show). OpenAPI, the API specification and the frontend types were regenerated. 2 new integration tests.
- **Frontend:** the content editor now reads the staff routes. The Content page shows the 20 newest journeys; a skill page lists its journeys. So a draft can be found without its id, and a new draft chapter or skill appears under its parent. 2 new component tests and 1 call test.
- **Checked:** backend 518 passed, 4 skipped, ruff clean (mypy is not installed in this environment, so it was not run); frontend type check, lint and 173 tests pass.
- **Not checked:** nothing run against real PostgreSQL (the suite uses PGlite) or a live frontend session.
- **Still open:** the lists are not paged (100 journeys, 200 nodes), and there is no search.

### 11u. CI: end-to-end checks and image builds
- **Built:** two new jobs in `.github/workflows/ci.yml`. `e2e` runs the Playwright journeys and accessibility checks (`npm run e2e`) on the runner's own Chrome and keeps the traces of any failure for 7 days. `images` builds the API image and the web image (live mode) on every change, without pushing. Playwright retries a failed test once in CI.
- **Checked:** the workflow file parses and has the four jobs. A local run of the whole end-to-end suite gave 40 passed, 4 skipped and 2 failed; the 2 were one journey test that passed when run again (a slow first page build on the dev server), which is why the retry was added.
- **Ran on GitHub:** run #12 on the pull request (commit `ff70a8b`) passed all four jobs: `backend` (including the real-PostgreSQL tests), `frontend`, `e2e` (on the runner's Chrome) and `images` (both images built, the first time they were built anywhere). An earlier run failed in `backend` because the under-13 trigger test (real PostgreSQL only) inserted a journey session without its required `origin`; that test insert was fixed.
- **Not checked:** the images were built but never started, and the compose stack was not run. The Lighthouse check is still manual.

### 11v. Frontend: answers kept offline (live mode)
- **Built:** when a practice answer can't reach the server (no connection), it is kept on the device (`lib/offline/answers.ts`, in `localStorage`) with its Idempotency-Key and the time the learner answered, and the learner carries on: the screen says "Saved on this device" and moves to the next question. `PendingAnswers` (in the page layout) sends the kept answers oldest first when the app opens, when the connection returns, every minute while any wait, or on "Send now", and then says they were checked and the XP earned. The server already accepted this: it takes the answer time (up to 30 days back) and returns the first result for a repeated key. `submitAttempt` now accepts that time.
- **Rules for what is kept and let go:** a dropped connection, a signed-out device, a busy server (408, 429, 5xx) keeps the answer and stops the pass. Any other refusal (for example the lesson or session is gone) lets the answer go and counts it as "could not be counted". Answers older than 30 days are let go. At most 200 are kept. One pass runs at a time, and an answer kept during a pass is not lost.
- **Checked:** type check, lint, 197 tests (18 new: the queue, the banner, the practice step offline, and who an answer belongs to), build and bundle budget (home page 206.2 KB gzipped against the 250 KB limit; it was 198.7 KB, the layout now carries the queue).
- **Not checked:** **nothing ran against a live backend, and the offline path was not tried in a real browser** (live mode needs the backend). The service worker still does not cache `/api/`, so a lesson is available offline only while its page is still open.
- **Known limits:**
  - **No feedback until later:** the answer key never leaves the server, so a kept answer gets no "right or wrong" on the spot, no second try, and is not counted in the results screen; its XP, mastery and badges arrive when it is sent.
  - **Explain-it-back, Ask and new journeys still need the internet** (they need the AI).
  - **Another child on the same device:** each kept answer records who gave it (the active profile, learnt while online). Before sending, the app asks who is signed in now and sends only that learner's answers; the others wait, and the banner says they wait for the learner who gave them to sign in. If the profile was not known when the answer was kept (the app had not yet learnt it), the answer is sent for whoever is signed in. If who is signed in can't be found out, nothing is sent. Answers of a learner who never comes back stay on the device until they are 30 days old.
  - **No count of dropped answers is kept** beyond the message after a pass.

### 11w. Download my data (backend and frontend)
- **Built:** `GET /api/v1/profiles/{id}/export` (`family/export.py`): an owner or guardian, never in child mode, gets one JSON file with everything held about the profile (see the changelog for the list); an adult's own export also has their account details and notification preferences. Left out on purpose, each with a reason in `EXCLUDED`: credential hashes, session and device tokens, the pseudonymous references and hashed IP and device in consent and safety records, staff notes, and technical idempotency records. The download is audited and sent `no-store`. Live Settings has a "Download my data" button.
- **Guard against forgetting a table:** `test_every_table_that_names_a_profile_is_exported_or_excused` reads the database's own columns and fails if a table with a profile column is neither exported nor excused.
- **Tests:** 5 backend, 5 frontend.
- **Not checked:** not run on real PostgreSQL (PGlite only) or against a live backend; the file was not opened in a real browser download.
- **Known limits:** a parent cannot yet download a child's data from the child page (the endpoint allows it, the screen is not built); no limit on how often it is requested; built in memory in one response (fine at pilot size, stream it later); no legal review of what the file must contain (Q-6, Q-8).

## Test environment
- **PGlite** (PostgreSQL 17 in WebAssembly, run through `py-pglite`) runs the real migrations without Docker. Known limits, worked around in the test harness:
  1. PL/pgSQL `RAISE` crashes PGlite's socket server, so 3 trigger-backstop tests are marked `needs_real_postgres` and skipped unless `BALKADU_TEST_DATABASE_URL` points at real PostgreSQL;
  2. asyncpg can't talk to PGlite, so the API uses **psycopg 3** (async), which is also fine for production;
  3. auto-prepared statements are disabled for the test engine.
- **Real PostgreSQL in CI is required before release** (Postgres 16 + pgvector service container).

## Changes made to earlier design artefacts during this increment
| Artefact | Change | Why |
|---|---|---|
| `database/migrations/0001` | `pgcrypto` removed; UUIDv7 now uses core `gen_random_uuid()` bytes | One fewer extension; it isn't available in PGlite and isn't needed |
| `database/migrations/0010` | Config keys `…18+…` renamed to `…adult…` | The key format check forbids `+` (found when the migrations were first executed) |
| Architecture §6.1 | The SQL migration runner replaces the planned Alembic wrapper (for now) | Simpler, SQL-first, with hash-checked immutability; Alembic can still be added later |
| Architecture §2 | Driver: psycopg 3 (async), not asyncpg | Works with the test harness; comparable in production |
| PROMPTS.md task registry | Typed Python (`ai_gateway/registry.py`) instead of `prompts/registry.yaml`; templates in `backend/balkadu/prompts/` as `<task>.<version>.system.j2` and `.user.j2` | A wrong schema or route fails at import and in tests; no YAML dependency |
| AI_ARCHITECTURE §1.4 | Token ceilings use a character estimate instead of a `count_tokens` call | Saves a provider round trip per call; revisit if Indic-script estimates prove too loose |
| AI_ARCHITECTURE §5.3, §11 | Answer keys verified in one batched call; output moderation only for minors | Review F17: fewer calls per generated journey |
| AI_ARCHITECTURE §13.4 | Per-profile allowances counted directly in `metering.daily_usage` (no Redis counters) | Durable and atomic with one statement; nothing to reconcile |
| LEARNING_INTELLIGENCE §6.2 | Rapid guesses (< 1 s) produce evidence with weight 0.2 instead of no evidence | §6.2 says both; the weight keeps the signal without letting fast taps move mastery much |
| AI_ARCHITECTURE §14.2 | Attempts need a `sessionId`; explain-back and flashcards take one attempt | Review sets without a session come with spaced repetition (P2); a second AI grading would double the cost |
| PRD FR-M3-08 | Wrong-answer reports carry no free text; the case records the learner's last answer | Under-13s have no free text (PRD §4.1, D-012) and the answer is what a reviewer needs |
| DATABASE_DESIGN (attempts) | Explain-back attempt rows keep `counts_for_mastery = false`; evidence comes from a counted grading | The CHECK ties `counts_for_mastery` to a verified key, which a rubric-graded item doesn't have |

## Overall outstanding issues (carry forward)
1. CI runs on GitHub (F14); Dockerfiles and a local compose stack (section 11p) and Terraform (section 11q) are written; the two images now build in CI (section 11u) but have never been started, and the compose stack and Terraform have never been run, validated or applied.
2. Real SMS and email providers; staff MFA/IAP; legal approval of the consent method, notice texts and retention periods.
3. Phase 7 API contracts were skipped at your request; the API contract is now generated from code into `docs/03-architecture/API_SPECIFICATION.md` and `openapi.json` (`backend/scripts/export_openapi.py`, with a `--check` mode for CI).
4. The frontend scaffold (F1) is built; screens start with F2 (onboarding).
5. Increment 2 done (not yet run against live Vertex AI); increments 3 (activities and scoring), 4 (mastery and recommendations) and 5 (rewards) done → control and safety enforcement (increment 6) next, per [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md).
