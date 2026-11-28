# BALKADU · Independent Technical Review

| Field | Value |
|---|---|
| Date | 2026-11-28 |
| Scope | All design documents (`docs/`), SQL migrations (`database/migrations/`), backend increment 1 (`backend/`), proposed repository structure |
| Method | Read the code and documents. Behaviours marked **[verified]** were checked by running code (FastAPI dependency timing, leap-day date arithmetic, Argon2 cost) or by direct source inspection |
| Update | 2026-11-29: the folder structure in §3 was adopted (D-010); F28 (docs) is partly addressed and F29 (API spec) is addressed apart from the CI check, which waits on CI (F14). **2026-11-29 (later):** F1–F4 are fixed in code and F5 is resolved by design decision D-012 with database enforcement (see [IMPLEMENTATION_STATUS.md](../IMPLEMENTATION_STATUS.md)); the infrastructure parts (Cloud Armor rules, Cloud Scheduler wiring, missed-run alert) wait on deployment. **2026-11-29 (P1):** F6–F14 are fixed in code; F14's CI workflow still needs its first run on GitHub. P2 and P3 findings remain open. |
| Verdict | **Not approved for pilot.** The design is directionally sound, but 5 P0 and 9 P1 findings must be fixed. Several design areas are heavier than a solo-founder pilot needs. "The tests pass" was not taken as evidence of correctness |

**Priority scale:** **P0** = blocks the pilot or creates legal/safety/financial exposure, fix now · **P1** = fix before pilot · **P2** = fix in the next 2 increments or simplify before the first production deploy · **P3** = backlog.

---

## 1. Scorecard against the 10 principles

| # | Principle | Result | Notes |
|---|---|---|---|
| 1 | No unnecessary microservices | ✅ Pass | Modular monolith (ADR-001). The infrastructure around it is heavy, though (F16) |
| 2 | No unnecessary AI calls | ⚠️ Partial | Library-first is right; per-journey call count is too high (F17) |
| 3 | No hard dependency on one AI provider | ⚠️ Partial | Gateway abstraction is right; embeddings and dimension lock to one vendor (F18) |
| 4 | No direct AI API calls from frontend | ✅ Pass | All AI is behind the backend gateway; no provider keys in clients |
| 5 | No uncontrolled AI-generated content | ❌ Violation (design) | Automatically validated (not human-reviewed) journeys and live follow-up answers reach 9–12-year-olds (F5) |
| 6 | No insecure child data handling | ❌ Violation (code) | Child PIN-login brute force (F3), spoofable rate limits (F2), deletions never executed (F4) |
| 7 | No duplicated business logic | ⚠️ Partial | Control defaults defined twice (F11); SQL/Python age-band rules are duplicated deliberately, now with a parity test (F21) |
| 8 | No unnecessary database complexity | ❌ Violation | ~50 tables, partitioning, RLS and P2 tables before the first user (F15) |
| 9 | No overengineering | ⚠️ Partial | Celery + Redis + outbox + 4 services (F16); two learner models (F20); four UI skins (F27) |
| 10 | No features without measurable user value | ⚠️ Partial | Badges, streaks, mascot, explain-back grading and open generation for children aren't tied to pilot metrics (F27) |

---

## 2. Findings

### P0: fix now

#### F1 · Success is returned even when the database commit fails **[verified]**
- **Problem:** `platform/deps.get_session` commits in the code after `yield`. In the installed FastAPI (0.165), that code runs **after the handler has produced its response**. A test with a deliberate failure at the commit point still returned **HTTP 200**.
- **Why it matters:** if a commit fails (constraint, deadlock, connection drop), the client is told the action succeeded when nothing was saved. For example, a parent believes consent was withdrawn or a profile deleted when it wasn't.
- **Business impact:** silent data loss; a DPDP risk when consent or deletion actions appear to succeed but don't; support load.
- **Solution:** make commit part of the request before the response. Options: (a) use FastAPI's function-scoped dependency exit (`Depends(get_session, scope="function")` in recent FastAPI; confirm against the installed version's docs); (b) an explicit unit-of-work dependency the router commits before returning. Add a regression test that fails if a commit error yields 2xx.
- **Priority:** P0.

#### F2 · Client IP for rate limiting is spoofable, or collapses to the load balancer's IP
- **Problem:** `platform/http.client_ip` takes the **first** `X-Forwarded-For` entry when `trust_forwarded_for=True`. Clients control that entry, and Google's load balancer appends the real client IP after whatever the client sent. With the default `False` behind the load balancer, every user shares the load balancer's address.
- **Why it matters:** the per-IP OTP limit (30/hour) is either bypassable (attackers rotate a fake header) or becomes **one global limit of 30 OTPs/hour for all of India**. Nothing in production config checks this.
- **Business impact:** SMS-pumping fraud (unbounded SMS bills), or a signup outage on launch day.
- **Solution:** parse `X-Forwarded-For` from the **right**, skipping a configured number of trusted proxy hops (the load balancer's documented format). Add a production config guard that requires the proxy setting. Add Cloud Armor rate rules and a global OTP circuit breaker (daily SMS budget). Test with spoofed headers.
- **Priority:** P0.

#### F3 · Child PIN logins are vulnerable to horizontal brute force
- **Problem:** `/auth/learner/login` locks a username after 5 failures but has **no per-IP, per-device or global throttle**. Usernames follow a guessable pattern: 12 adjectives × 11 nouns × 900 numbers ≈ **118,800** possibilities. PINs are 6 digits.
- **Why it matters:** an attacker can try common PINs across thousands of guessable usernames, about 4 attempts each, staying under every lockout. Each wave expects to compromise some child accounts. Targeted lockout of a known child's login is also trivial.
- **Business impact:** child account takeover is the worst-case trust event for a children's brand; DPDP breach notification.
- **Solution:**
  - per-IP and global rate limits on learner login, with progressive delay;
  - higher-entropy usernames (random 4–5 character suffix, or let the parent pick);
  - **device enrolment** for PIN login: the parent's account approves the device once, and a PIN works only on enrolled devices (fits the family model);
  - notify the parent on lockouts;
  - run Argon2 off the event loop (F8).
- **Priority:** P0.

#### F4 · Scheduled deletions and retention never run
- **Problem:** `platform.process_due_deletions()` and `platform.run_retention()` exist and are tested, but **no scheduler calls them**. The API promises "deleted after 7 days".
- **Why it matters:** deletion and consent-withdrawal requests would never complete, and minors' conversation retention (90 days) would never be enforced.
- **Business impact:** direct DPDP non-compliance; false statements to parents.
- **Solution:** a nightly Cloud Scheduler → Cloud Run Job (no Celery needed, see F16) calling both functions; plus Redis/GCS cleanup for erased subjects; an alert if the job doesn't run; and an integration test that time-travels `grace_until`.
- **Priority:** P0 (before any real user data).

#### F5 · AI-generated content reaches children without human review (design)
- **Problem:** the engine design serves `library_auto` journeys (automated validation only) to 9–12-year-olds for "learn anything" topics, and answers 9–12 follow-up questions with live LLM text checked only by moderation (no factual grounding). The verifier is usually the same vendor and model family, so its errors are **correlated** with the generator's.
- **Why it matters:** "Never trust generated educational answers without validation" is a founding principle. Moderation catches unsafe content, not wrong content, and a model checking another model of the same family isn't independent validation.
- **Business impact:** one viral "BALKADU taught my child something wrong" incident undermines the core positioning (trust, honest learning); schools won't adopt.
- **Solution:**
  - under-13s see **only `library_reviewed`** content; a child's open request shows the closest reviewed journeys and queues the topic for review;
  - 9–12 follow-ups off in the MVP (also settles Q-15), or limited to answers that quote the reviewed journey text (a grounding check);
  - 13+ and adults keep auto-validated content with the "Made with AI" label;
  - human-review sampling of auto content (e.g. 5%) with error-rate tracking (G5).
- **Priority:** P0 (design change before the Studio is built).

### P1: fix before pilot

#### F6 · Account deletion leaves the account active
- **Problem:** `schedule_account_deletion` revokes sessions and marks the self-profile, but **never sets `identity.accounts.status`**. The user can log straight back in during the grace period with no indication that deletion is pending, and later `erase_account` removes an account that may be in active use.
- **Impact:** confusing, possibly unintended erasure; complaints.
- **Solution:** set `status='pending_deletion'`. On login, show "Deletion scheduled for <date>. Cancel?" and require an explicit cancel; block learning use meanwhile.
- **Priority:** P1.

#### F7 · Creating a child profile crashes on 29 February **[verified]**
- **Problem:** `retain_until = today.replace(year=today.year + 7)` raises `ValueError` on leap day. The same pattern appears elsewhere in the design.
- **Impact:** onboarding outage for a day every four years (next: 29 Feb 2028, inside the 3-year plan).
- **Solution:** add years with a safe helper (fall back to 28 Feb) and unit-test 29 Feb.
- **Priority:** P1 (trivial fix).

#### F8 · Argon2 hashing blocks the async event loop **[verified ~45 ms/op]**
- **Problem:** PIN and password hashing and verification run synchronously inside async handlers.
- **Impact:** each login attempt stalls every other request on that worker for about 45 ms. Combined with F3, a login flood becomes a CPU denial of service.
- **Solution:** run hashing in a thread pool (`anyio.to_thread.run_sync`) with a bounded limiter. Rate-limit before hashing.
- **Priority:** P1.

#### F9 · One secret key serves every purpose
- **Problem:** `BALKADU_SECRET_KEY` is the OTP pepper, the IP/UA hashing key **and** the key for pseudonymous consent and safety references.
- **Impact:** rotating it after a leak breaks the link between retained consent evidence and its subject. A leak of one compromises all three uses.
- **Solution:** separate, versioned keys (`otp_pepper`, `hash_key`, `ref_key_v1`) from Secret Manager; store the key version alongside each reference.
- **Priority:** P1.

#### F10 · CSRF and origin protection have gaps
- **Problem:** CSRF is enforced only when a session cookie is present, and the origin check is skipped when the `Origin` header is absent. Login endpoints (OTP verify, learner login) therefore rely on browsers sending `Origin`.
- **Impact:** login CSRF (a victim silently signed into an attacker's account, so a child's activity lands in the attacker's account) on clients that omit `Origin`.
- **Solution:** for all unsafe requests, require `Sec-Fetch-Site: same-origin`, or `Origin`/`Referer` in the allow-list, and reject when all are missing (the web app is same-origin by design, ADR-005).
- **Priority:** P1.

#### F11 · Policy values are defined twice
- **Problem:** default parent controls are hard-coded in `family/policy.py` (`DEFAULT_CONTROLS`) **and** seeded in `platform.config` (`quota.followups.*`, `time.default_minutes.*`). The band **caps** (9–12 ≤ 10, 13–17 ≤ 15) exist only in config and are enforced nowhere yet.
- **Impact:** someone changes one copy, the other silently wins; parents see different limits from what is enforced.
- **Solution:** one source. Recommended: code constants in one `policy` module (version-controlled, testable), with the config rows deleted; or the reverse, read through one accessor. Enforce caps in the controls-update service.
- **Priority:** P1.

#### F12 · Services commit in the middle of a request
- **Problem:** `verify_parent_pin` and `learner_login` call `session.commit()` before raising, to persist lockout counters.
- **Impact:** this breaks the unit of work: any earlier pending change in the same request is committed even though the request fails. It's an easy source of future bugs.
- **Solution:** keep lockout counters in the key-value store (atomic increment + TTL, as OTP already does), or write them in a separate short session.
- **Priority:** P1.

#### F13 · The HTTP middleware will break Studio streaming
- **Problem:** `RequestContextMiddleware` uses Starlette's `BaseHTTPMiddleware`, which has known problems with streaming responses and background tasks. The Studio design depends on Server-Sent Events.
- **Impact:** buffered or broken step streaming, discovered late.
- **Solution:** rewrite it as pure ASGI middleware now (small change), and add a streaming test.
- **Priority:** P1 (before the Studio increment).

#### F14 · Database safety nets are untested, and there's no CI
- **Problem:** the consent append-only guard, child-limit trigger and cycle trigger are only exercised on real PostgreSQL, and no CI exists. The local harness (PGlite) cannot run them.
- **Impact:** the guarantees the design relies on for compliance are unverified.
- **Solution:** GitHub Actions with a Postgres 16 + pgvector service container, `BALKADU_TEST_DATABASE_URL` set, plus lint/format/test gates. Required before the next increment merges.
- **Priority:** P1.

### P2: simplify or fix soon

#### F15 · Database complexity is ahead of need
- **Problem:** 16 schemas and ~50 tables; monthly partitioning of 5 tables; school multi-tenancy with row-level security; Phase 2 tables (`schools.assignments`); analytics, outbox, AI-cost rollups and KPI tables. All this exists before a single learner, for a pilot expecting about 0.5 M attempts a month.
- **Why it matters:** every table is migration, test and mental load for a solo developer; partitioning complicates primary keys and foreign keys; RLS for a schools product that the MVP doesn't contain (the pilot uses exported reports) adds risk for no user value.
- **Business impact:** slower delivery of the things the pilot measures.
- **Solution:** before the first production deploy, **squash to an MVP schema**: identity, family, controls, content, studio, activities, intelligence (minus partitioning), rewards (ledger + badges), safety, the `ai.calls` cost ledger, and a minimal audit log. Defer partitioning until tables pass ~10–20 M rows (adding it later is a known, scriptable migration). Defer school RLS and assignments to P2. Keep the dropped SQL in a `db/later/` folder as designed-but-unapplied.
- **Priority:** P2 (cheap now, expensive after launch).

#### F16 · Infrastructure is heavier than the pilot needs
- **Problem:** the plan has Celery workers + Celery Beat + Memorystore Redis + a transactional outbox + an HTTPS load balancer with Cloud Armor + IAP + four Cloud Run services, for about 500 pilot learners.
- **Impact:** about USD 50–100/month of fixed cost (Memorystore, extra always-on instances) and a lot of operational surface for one person.
- **Solution:** pilot with the API on Cloud Run plus **Cloud Run Jobs with Cloud Scheduler** for nightly work (F4). For journey generation, use Cloud Tasks or a Postgres-backed job table (`SELECT … FOR UPDATE SKIP LOCKED`); store OTP and rate-limit counters in Postgres (an unlogged table) or a pay-per-use Redis. Introduce Celery and Memorystore when measured queue load justifies them. Keep the load balancer only if same-origin routing needs it (the Next.js server could proxy `/api` instead).
- **Priority:** P2.

#### F17 · Too many AI calls per generated journey
- **Problem:** per library miss, the design calls classify + input moderation + stage 1 + output moderation + stage 2 + **8 separate verifier calls** + language QA + embedding. Follow-ups are moderated on both input and output.
- **Impact:** cost per journey and latency are both higher than necessary; the ₹15 per learner target is fragile.
- **Solution:** merge classification and input moderation into one structured call; verify **all items in one batched call**; skip LLM output moderation for adults (provider safety filters + rules), keeping it for minors; run language QA only on hi/mr; cache classification. Expected about 40–60% fewer calls per miss. Re-run the §13 cost model.
- **Priority:** P2.

#### F18 · Embeddings lock in the provider
- **Problem:** `vector(768)` columns on `content.nodes` and `content.journeys` assume one embedding model. Switching providers means re-embedding everything and changing the schema in one step.
- **Impact:** weakens principle 3 exactly where switching is most likely (embedding prices and models churn).
- **Solution:** a side table `content.embeddings(entity_type, entity_id, model, dim, vector)` (or one column per model during migration), a backfill job, and queries filtered by the active model. Keep the source text so re-embedding is mechanical.
- **Priority:** P2.

#### F19 · AI-graded explanations change mastery shown to parents
- **Problem:** explain-it-back grades count toward mastery when the model's **self-reported** confidence is ≥ 0.7. LLM self-confidence is poorly calibrated.
- **Impact:** inaccurate mastery in parent and teacher reports undermines "honest progress".
- **Solution:** in the MVP, feedback only (no mastery effect) until agreement with teacher grades (κ ≥ 0.70) is demonstrated on pilot data.
- **Priority:** P2.

#### F20 · Two learner models before any data
- **Problem:** `elo-v1` mastery plus an FSRS-style memory model, both with untuned constants.
- **Impact:** tuning and explaining two models without data; harder debugging of "why is this skill fading?".
- **Solution:** MVP: Elo mastery plus **fixed review intervals** (1, 3, 7, 21 days after mastery). Introduce the memory model once pilot review data exists to fit it.
- **Priority:** P2.

#### F27 · Features without a measurable pilot purpose
- **Problem:** 15 badges, streaks, level floors, mascot animations, four age skins, a fully designed school dashboard, open "learn anything" generation for children, and explain-back grading. None is tied to a pilot metric (G1 learning gain, G2 retention, G3 trust, G4 cost, G5 safety).
- **Impact:** build, test and translation effort on things the pilot can't evaluate, and a larger content and safety surface.
- **Solution:** a rule: each MVP feature names the metric it moves, or it's cut. Concretely: **2 skins** (child 5–12, grown-up 13+) instead of 4; about 5 badges; no streaks; the school dashboard stays design-only; open generation 13+ only (with F5).
- **Priority:** P2.

#### F28 · Documentation is sprawling and already drifting
- **Problem:** the same rules are restated in the strategy, PRD, UX, architecture, database and engine documents. Drift has already happened: Alembic vs the SQL runner, `pgcrypto`, asyncpg vs psycopg, and config keys.
- **Impact:** future work (human or AI-assisted) follows a stale copy.
- **Solution:** one source per rule; other documents link to it. Adopt the proposed folder structure (§3) with the mapping below. Add a "source of truth" table to the README.
- **Priority:** P2.

#### F29 · No API specification
- **Problem:** Phase 7 was skipped, so `/api/docs` is the only contract.
- **Impact:** the frontend will couple to whatever the code happens to return; breaking changes go unnoticed.
- **Solution:** commit the generated OpenAPI as `docs/03-architecture/API_SPECIFICATION.md` (or the JSON), and add a CI diff check (oasdiff).
- **Priority:** P2.

### P3: backlog

| ID | Finding | Solution |
|---|---|---|
| F21 | Age-band rules exist in SQL and Python | Accepted as deliberate defence in depth **because** a 320-case parity test now exists; keep the test mandatory |
| F22 | Topic search uses `lower(title->>'en')` and hi/mr expressions not covered by the trigram index → sequential scans | Index the exact expressions used, or store a normalised search column |
| F23 | Sessions store `user_agent_hash` and `ip_hash` that nothing uses | Drop them (data minimisation) or use them for anomaly alerts |
| F24 | N+1 queries in profile listing; 3 queries per request in session resolution | Batch-load usernames and controls; cache session + roles for 60 s |
| F25 | Age gate can simply be re-tried with another year (PRD US-M1-02 AC3 not implemented) | Device-local flag + server throttle per device |
| F26 | Adults' `birth_month` is fabricated as 12 | Collect month at signup (it's already asked at the age gate) and store it |

---

## 3. Folder structure review (proposed "Claude Project" layout)

**Assessment:** the proposed layout is **good**: numbered areas, one concern per folder, and short stable filenames that AI tools and humans can navigate. It also forces the missing documents to be written. **Recommendation: adopt it**, with the small adjustments below.

### 3.1 Mapping from the current repository
| Proposed | Current source | Action |
|---|---|---|
| `00-business-strategy/BUSINESS_BLUEPRINT.md` | `phase-1/01-business-strategy.md` | Move |
| `00-business-strategy/MARKET_RESEARCH.md` | `phase-1/01-business-strategy.md` §2 + `phase-1/sources.md` | Split out |
| `00-business-strategy/COMPETITIVE_ANALYSIS.md` | `phase-1/04-competitive-analysis.md` | Move |
| `01-product/PRODUCT_VISION.md` | `phase-1/02-product-vision.md` | Move |
| `01-product/PRODUCT_REQUIREMENTS.md` | `BALKADU_PRD.md` | Move |
| `01-product/MODULE_CATALOGUE.md` | `phase-1/03-module-catalogue.md` | Move |
| `01-product/USER_JOURNEYS.md` | `BALKADU_PRD.md` §5 | Extract (the PRD then links to it) |
| `02-design/DESIGN_SYSTEM.md` | `phase-3/01-design-system.md` (+ `design-tokens.json`) | Move |
| `02-design/UX_SPECIFICATION.md` | `phase-3/02-layout-and-navigation.md` + `04-component-library.md` | Merge |
| `02-design/SCREEN_CATALOGUE.md` | `phase-3/03-screen-specs.md` (+ `mockups/`) | Move |
| `03-architecture/SYSTEM_ARCHITECTURE.md` | `BALKADU_TECHNICAL_ARCHITECTURE.md` | Move; correct the drift (F28) |
| `03-architecture/API_SPECIFICATION.md` | — (missing, F29) | Generate from OpenAPI |
| `03-architecture/SECURITY.md` | Scattered (PRD §9, architecture §12) | **Write**: threat model + this review's security findings |
| `04-database/DATABASE_DESIGN.md` | `BALKADU_DATABASE_DESIGN.md` | Move (text) |
| `04-database/ER_DIAGRAM.md` | `BALKADU_DATABASE_DESIGN.md` §4 | Extract |
| `05-ai-engine/AI_ARCHITECTURE.md` | `BALKADU_AI_LEARNING_ENGINE.md` §0–3, 11–14 | Split |
| `05-ai-engine/PROMPTS.md` | Prompts embedded in the engine doc | Extract (later: the prompt files themselves live in `backend/…/prompts/` and this doc indexes them) |
| `05-ai-engine/LEARNING_INTELLIGENCE.md` | Engine doc §6–10 | Split |
| `06-business/REVENUE_MODEL.md` | `phase-1/05-revenue-model.md` | Move |
| `06-business/FINANCIAL_PLAN.md` | — (missing) | **Write** (costs from architecture §14 and engine §13; runway; Q-4) |
| `06-business/GO_TO_MARKET.md` | Fragments in phase-1 §6, 09 | **Write** (Maharashtra pilot, schools, parent channels) |
| `07-execution/ROADMAP.md` | `phase-1/09-three-year-growth-strategy.md` + `06-mvp-recommendation.md` + implementation status | Merge |
| `07-execution/DECISION_LOG.md` | `decision-log.md` | Move |
| `07-execution/CHANGELOG.md` | `CHANGELOG.md` | Move |
| `frontend/` | — (`web/` is the superseded prototype) | Create when the frontend starts; keep `web/` out of the tree or move it to `archive/` |
| `backend/` | `backend/` | Rename (update `migrate.py` default path, test harness paths, READMEs) |
| `database/` | `db/` (migrations) | Rename |

### 3.2 Suggested additions
- `07-execution/IMPLEMENTATION_STATUS.md` (exists today) and `07-execution/reviews/` (this report).
- Keep `phase-1/sources.md` as `00-business-strategy/SOURCES.md` so the "verified facts" stay traceable.
- One-time effort: about an hour, including link updates. Do it **before** increment 2 so new work lands in the right place.

---

## 4. What is genuinely good (not an approval, but worth keeping)
- Modular monolith with an enforced dependency direction; dependency inversion for learner eligibility.
- Library-first AI with staged, validated generation; the LLM/deterministic boundary is explicit.
- Consent records that are append-only and outlive erasure through pseudonymous references; erasure as a single cascade.
- Hashed opaque sessions, `__Host-` cookies, no input echo in errors, PII-redacting logs, the admin API off by default.
- Migrations executed and exercised by tests; a parity test across the SQL and Python rules.

## 5. Recommended order of work
1. **Now (P0, about 2–3 days):** F1 commit timing · F2 client IP + SMS budget · F3 learner-login hardening · F4 nightly deletion/retention job · F5 under-13 content policy (design and docs).
2. **Before increment 2 merges (P1, about 2 days):** F6–F14, including CI with real Postgres and pure-ASGI middleware.
3. **Before the first production deploy (P2):** squash to an MVP schema (F15), simplify infrastructure (F16), the AI call merge and cost re-run (F17), the embeddings side table (F18), MVP feature cuts (F19, F20, F27), docs restructure + API spec (F28, F29).
