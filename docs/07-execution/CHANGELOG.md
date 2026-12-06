# BALKADU Documentation Changelog

## 2026-12-07 (Safety signal in explain-it-back text, C10)
- Code: `explain.grade` is now v2 (`prompt/explain/grade.v2.*`): the grader also reports `self_harm_signal`. When it is set, the text is not graded or counted, a P1 safety case is opened and the parent alerted (the same path as Ask), the stored attempt and grading keep neither the learner's words nor anything the model wrote about them, and the attempt result carries `grading.support` (a supportive message and the helplines) instead of feedback. A replayed answer returns the same result and opens no second case. Frontend: the explain step shows a support card in place of feedback.
- Tests: 3 new backend (`test_explain_safety.py`), 1 new frontend; backend 542 passed, 4 skipped; frontend 203 passed. Regenerated API specification and frontend types.
- Not done: this relies on the model's flag, so it is only as good as the grader; no eval set exists to measure misses (D-012 keeps under-13s out of free text). A separate input-moderation call was not added, because it would double the cost of every explanation.

## 2026-12-07 (Frequent alert dispatch job, C8)
- Code: `python -m balkadu.modules.notifications.dispatch_job` sends queued parent alerts on its own, so a safety alert no longer waits for the 02:30 run (the nightly job still dispatches too; two runs overlapping is safe because each message is claimed with `SKIP LOCKED`). Exit 0 done, 1 a message used its last attempt and will never be sent, 2 crash; a send that failed but will be retried is not an alarm. `DispatchResult` gained `gave_up`. Terraform (not validated): Cloud Run job `dispatch`, a scheduler every 10 minutes (`dispatch_schedule`), and two alerts (a message gave up; the scheduler could not start it).
- Tests: 3 new (`test_dispatch_job.py`: sent once, five attempts then give-up, provider recovery).
- Not done: a real email provider (the console adapter is all that exists; production still refuses to start); phone-only parents still get nothing.

## 2026-12-07 (Blocked categories flow down the tree)
- Code: migration 0021 adds `content.nodes.own_categories` (what staff set) and `content.refresh_categories(root)`; `categories` is now the effective set (own tags plus the parent's), so a tag on a subject or chapter covers every skill under it and every on-demand topic of that subject. The staff API still reads and writes the node's own tags in `categories` and now also returns `effectiveCategories`. The catalogue, library lookup, journey start, recommendations and generation filters needed no change because they already read the effective set. A new skill under a tagged chapter starts covered; retagging reaches everything below, and taking a tag back removes it.
- Tests: 5 new (`test_category_inheritance.py`); backend 535 passed, 4 skipped plus 1 failure that is not from this change (below). Regenerated API specification and frontend types.
- Known flaky test: `test_generation.py::test_stale_job_is_failed_and_refunded` fails when it runs in the first minutes after midnight India time, because it moves a job back 11 minutes across the day boundary of the allowance. It fails the same without this change. Not fixed here.
- Not done: the content editor does not yet show inherited tags.

## 2026-12-06 ("Download my data")
- Code: `GET /api/v1/profiles/{id}/export` (owner or guardian, not in child mode; audited as `profile.data_exported`; `Content-Disposition: attachment`, `no-store`): one JSON document, `balkadu.export.v1`, with the profile (and sign-in username), controls, consent (without hashes or pseudonymous references), lessons, generation requests, follow-ups, answers, gradings, evidence, mastery and its changes, explored topics, checks, XP, badges, goals, streak, class memberships, time and usage, reports, activity events and AI request metadata; an adult's own export also carries the account details and notification preferences. Secrets, session and device tokens, staff notes and technical idempotency records are left out (`export.EXCLUDED`, each with a reason). A test lists every table with a profile column and fails if one is neither exported nor excused, so a new table cannot be forgotten. Frontend: "Download my data" in live Settings (`exportData`, `saveBlob`).
- Tests: 5 backend (`test_export.py`) and 5 frontend; backend 531 passed, 4 skipped; frontend 202 passed. Regenerated API specification and frontend types.
- Not done: a download for a child's profile from the parent's child page; a limit on how often it can be requested; very large exports are built in memory in one response.

## 2026-12-06 (Birth-date correction, BR-ACC-3)
- Code: `PUT /api/v1/profiles/{id}/birth-date` (guardian only, not in child mode): at most 2 corrections per child (migration 0020 `birth_corrections`, CHECK 0..2), refused when the new date is under 5 or 18+, unchanged, or the limit is reached; the band is derived again and, if it changes, `family/bands.change_band` (now shared with the nightly job) applies the new band both up and down: the sign-in option falls back to child mode and the credential and sessions are removed when it does not exist in the new band, AI follow-up and generation settings take the new band's defaults, conversation review is switched off below 13, the daily limit is clamped. Audited as `profile.birth_date_corrected` and `profile.band_changed`.
- Tests: 8 new integration tests (`test_birth_date.py`); full suite 526 passed, 4 skipped. Regenerated API specification and frontend types.
- Not done: the parent-facing screen for the correction.

## 2026-12-03 (Increment 7: visibility and ops)
- Code: `modules/reports` (learner dashboard, parent child summary with "needs help", weekly parent email queued by the nightly job, opt-out preference), `modules/review` (review queue with claim and approve/reject, safety case inbox with acknowledge and close), review-task producers for low-confidence generated journeys and reported content, `modules/analytics` (journey started/completed events, staff summary). No migration.
- Docs: IMPLEMENTATION_STATUS (module 16), regenerated API specification and frontend types.

## 2026-12-03 (Increment 6, part 2: follow-ups and blocked categories)
- Code: `modules/followups` (`POST`/`GET /api/v1/studio/sessions/{id}/followups`, `GET /api/v1/profiles/{id}/followups` for conversation review; AI task `tutor.followup` v1 with prompt `tutor/followup.v1`; daily allowance taken before the call and returned unless answered; fixed responses for off-topic, unsafe and low-confidence; self-harm signal opens a P1 case); migration 0019 `content.nodes.categories` with tagging through the node API, and filtering in the catalogue, library lookup, journey start, recommendations and on-demand generation.
- Docs: IMPLEMENTATION_STATUS (module 15), regenerated API specification and frontend types.

## 2026-12-03 (Increment 6, part 1: time limits, notifications, band refresh, reports)
- Code: `modules/timeguard` (time heartbeat and status, daily limit enforcement before a new lesson starts, PIN-protected "extend today", migration 0017 `extra_seconds`); `modules/notifications` (outbox on `notifications.messages` with migration 0018, `EmailSender` with console/capture adapters, templates `safety_case.v1` and `pin_lockout.v1`, dispatcher with retries, hooked into the safety-case and PIN-lockout writes and the nightly job; `BALKADU_EMAIL_PROVIDER`, refused in production until a real adapter exists); `family/bands.py` (nightly age-band refresh: access mode, control clamps, 13-17 AI defaults, audit); `modules/safety` (`POST /api/v1/reports`, report a problem → `safety.cases` with priorities and response times). Tests: 463 passed, 4 skipped (was 442).
- Docs: IMPLEMENTATION_STATUS (module 14), regenerated API specification and frontend types.

## 2026-12-03 (Increment 5: rewards)
- Code: `modules/rewards` with the XP ledger service (awards once per reason and source, daily cap checked before insert with the trigger as backstop, rapid answers earn nothing, corrections reverse XP when an item is reported), the level curve and under-13 level floor, all 15 catalogue badges evaluated from their stored criteria, the weekly goal (band default, editable), and 13+ streaks with a weekly freeze. XP hooks: correct first/second try, counted explain-back, skill mastered, fading skill reviewed, journey completed. `GET /api/v1/profiles/{id}/rewards`, `PUT …/rewards/goal`, `POST …/rewards/badges/{code}/seen`; `xpAwarded`, `mastery` and `badges` are now filled in the attempt result, and the session-completion response carries `xpAwarded` and `badges`. No migration (tables existed). Tests: 442 passed, 4 skipped (was 412).
- Docs: IMPLEMENTATION_STATUS (module 13), DEVELOPMENT_PLAN, regenerated API specification and frontend types.

## 2026-12-03 (Increment 4: mastery and next-up)
- Code: `modules/intelligence` with the pure mastery model `elo-v1` and memory model `mem-v1` (`mastery.py`), persistence by full replay of non-invalidated evidence (`recompute`, called after every counted answer, on session completion and when a wrong-answer report invalidates evidence), `GET /api/v1/profiles/{id}/skills` and `GET /api/v1/profiles/{id}/recommendations` (continue, review, practise, next, each with a reason code), the nightly fade refresh in the maintenance job, and library lookup by `nodeId` now using the mastery target difficulty once a skill has evidence. No migration (tables existed). Tests: 412 passed, 4 skipped (was 383).
- Docs: IMPLEMENTATION_STATUS (module 12), regenerated API specification, frontend API types.

## 2026-12-01 (Frontend F1: scaffold)
- Code: `frontend/` Next.js 16 app with strict TypeScript, Tailwind v4 theme generated from `design-tokens.json` (skins, dark mode, Devanagari line height), self-hosted fonts, next-intl EN/HI/MR routing, typed OpenAPI client with CSRF middleware, Vitest (18 tests), bundle budget script, CI job `frontend`; `.claude/launch.json` runs it on port 3000 (the old prototype moved to 3001).
- Docs: frontend README, IMPLEMENTATION_STATUS (module 11), DEVELOPMENT_PLAN.

## 2026-11-30 (Increment 3: activities and scoring)
- Code: `modules/activities` with `POST /api/v1/activities/attempts` (Idempotency-Key, offline-safe replays) and `POST /api/v1/activities/items/{id}/reports`; answer normaliser (Devanagari digits, units, separators, fractions, tolerance); deterministic MCQ/matching/fill-in scoring through the per-learner shuffle; 2-attempt rule with reveal after the final attempt; `explain.grade` v1 AI task with the deterministic gate and a personal-data check before grading; evidence rows in `intelligence.evidence`; session score (`itemsScored`, `itemsCorrect`) with unfinished items closed on completion; migration 0016 (`activities.attempt_requests`), purged after 30 days by the nightly job. Tests: 383 passed, 4 skipped (was 301).
- Docs: DEVELOPMENT_PLAN (new), IMPLEMENTATION_STATUS (module 10, design changes), PROMPTS.md, regenerated API specification.

## 2026-11-29 (Increment 2: journey generation)
- Code: generation jobs on a library miss for 13+ and adults: daily allowance with refunds, stage 1 and stage 2 prompts, band and script validation with one regeneration, batched answer-key verification, output moderation for minors, storage as `library_auto`, job status and SSE progress; `Database.unit()` and `after_commit`; stricter library match for classified topics; migration 0015. Tests: 301 passed, 4 skipped (was 276).
- Docs: IMPLEMENTATION_STATUS (module 9, design changes), DATABASE_DESIGN, PROMPTS.md, SECURITY.md, backend README, regenerated API specification.

## 2026-11-29 (Increment 2: journey library and Studio, first slice)
- Code: `JourneyContent` v1 schema with per-band rules; staff journey authoring, versioning, publishing and unpublishing; learner journey views (keys stripped, stable option shuffle, AI labels); Studio journey requests with classification, policy table and safety protocol; catalogue; journey sessions with resume. Tests: 276 passed, 4 skipped (was 219).
- Docs: IMPLEMENTATION_STATUS (modules 7 and 8), OPEN_QUESTIONS Q-20 (crisis text and safety SLA), SECURITY.md, backend README, regenerated API specification.

## 2026-11-29 (Increment 2: AI gateway)
- Code: `modules/ai_gateway` with contracts, typed task registry and Jinja prompt templates (`topic.classify` v1), budget guard, cache, retries, circuit breaker, repair, `ai.calls` ledger, prompt-version pinning, FakeProvider and Gemini adapter (`google-genai`); new settings for the provider and model IDs with production guards. New dependencies: `google-genai`, `jinja2`. Tests: 219 passed, 4 skipped (was 171).
- Docs: IMPLEMENTATION_STATUS (module 6, design changes), PROMPTS.md (where templates live), SECURITY.md, backend README, `.env.example`.

## 2026-11-29 (Increment 2: parent controls API)
- Code: `GET`/`PATCH /api/v1/profiles/{id}/controls` with band caps returned to the client and enforced through `policy.validate_controls()` (now also checks blocked categories and conversation review); audit rows for changes and for conversation review on/off. Tests: 171 passed, 4 skipped (was 152).
- Docs: IMPLEMENTATION_STATUS (module 5, CI passed), OPEN_QUESTIONS Q-19 (blockable categories), SECURITY.md, regenerated API specification.

## 2026-11-29 (Review P1 fixes: F6–F14)
- Code: account suspended during the deletion grace period, with explicit cancel at sign-in (F6); leap-day-safe `add_years` (F7); separate OTP, hashing and versioned reference keys, migration 0014 (F9); same-origin proof required on every unsafe request (F10); `family/policy.py` the only policy source with `validate_controls`, migration 0013 (F11); `write_after_request` replaces mid-request commits (F12); pure ASGI middleware with a streaming test (F13); GitHub Actions CI on PostgreSQL 16 + pgvector (F14). F8 was already done with F3. Tests: 152 passed, 4 skipped (was 125).
- Docs: IMPLEMENTATION_STATUS (P1 table), SECURITY.md, DATABASE_DESIGN migration list, review update line, backend README (keys, CI, conventions), `.env.example`, regenerated API specification (`cancelDeletion`).

## 2026-11-29 (Review P0 fix: F5)
- Decision D-012 (answers Q-15): under-13s get human-reviewed content only and no AI free text in the MVP; 5% human-review sampling of auto content for 13+.
- Code: migration 0012 (CHECKs, follow-up trigger, quota config, sampling function and error-rate view); 9–12 control defaults to 0; `BAND_CAPS` and `ai_free_text_allowed()`; sampling in the nightly job. Tests: 125 passed, 4 skipped.
- Docs: PRD (permission matrix, band table, FR-M2-11, BR-CNT-1/2, BR-AI-1, A5), USER_JOURNEYS J4, SCREEN_CATALOGUE, AI_ARCHITECTURE §3.1/§4.4/§17, LEARNING_INTELLIGENCE §9.3, DATABASE_DESIGN, OPEN_QUESTIONS, IMPLEMENTATION_STATUS, SECURITY.md, review.

## 2026-11-29 (Review P0 fix: F3)
- Code: device enrolment for child PIN login (`/api/v1/devices`, migration 0011 `identity.enrolled_devices`); per-IP and global learner-login throttles before hashing; no remote lockout of a known child; `learner.login_locked` audit rows; random username suffixes; Argon2 in a bounded thread pool. Tests: 112 passed, 3 skipped.
- Docs: D-011 (PIN login only on enrolled devices), IMPLEMENTATION_STATUS, SECURITY.md, review update line, regenerated API specification, backend README.

## 2026-11-29 (Review P0 fixes: F1, F2, F4)
- Code: commit-before-response unit of work (F1); right-most trusted `X-Forwarded-For` with `BALKADU_TRUSTED_PROXY_HOPS`, a production guard and a global daily OTP SMS cap (F2); nightly maintenance job `balkadu.platform.maintenance` for deletions and retention (F4). Tests: 104 passed, 3 skipped (was 91).
- Docs: IMPLEMENTATION_STATUS (review-fixes table, remaining deployment work), SECURITY.md controls and open work, review update line, backend README.

## 2026-11-29 (Status consistency fixes)
- OPEN_QUESTIONS: Q-13 and Q-14 marked answered (D-003, D-004); removed the reference to the merged `06-mvp-recommendation.md`.
- SYSTEM_ARCHITECTURE §16–17: ADR-001…009 and D-005 shown as confirmed, matching the decision log; stale "next steps" (Phases 5–7) replaced with a pointer to IMPLEMENTATION_STATUS.
- DECISION_LOG: D-003 source link fixed; D-007's migration caveat dated and updated (applied on PGlite, not yet on real PostgreSQL).
- IMPLEMENTATION_STATUS: states that the review's 5 P0 and 9 P1 findings are still open and come before the next increment.

## 2026-11-29 (Repository restructure, D-010)
- Adopted the numbered docs layout (00–07) plus `frontend/`, `backend/`, `database/`. Moved `apps/api` → `backend/`, `db/` → `database/`; updated code paths; 91 tests still pass.
- Split documents: MARKET_RESEARCH (from the business blueprint), USER_JOURNEYS (from the PRD), ER_DIAGRAM (from the database design), AI_ARCHITECTURE / PROMPTS / LEARNING_INTELLIGENCE (from the AI engine spec). Merged UX_SPECIFICATION (layout + components) and ROADMAP (MVP plan + 3-year strategy).
- New: SECURITY.md (threat model and open work), FINANCIAL_PLAN.md, GO_TO_MARKET.md, generated API_SPECIFICATION.md + openapi.json (`backend/scripts/export_openapi.py`), `docs/README.md` index with a source-of-truth table, `frontend/README.md` placeholder.
- All 166 internal links and anchors verified.

## 2026-11-28 (Independent review)
- Added `docs/07-execution/reviews/2026-11-28-independent-technical-review.md`: 10-principle scorecard, 29 findings (5 P0, 9 P1, 9 P2, 6 P3) with business impact and fixes, and an assessment and mapping for the proposed docs/frontend/backend/database folder structure. Verdict: not approved for pilot until P0/P1 are fixed.

## 2026-11-28 (Phase 8, increment 1)
- D-005 to D-008 confirmed (the founder asked to implement the approved MVP). Logged D-009 (implementation choices).
- New monorepo: root git repository, `backend` FastAPI backend with platform kernel, identity (OTP, sessions, PIN, learner logins), family (profiles, consent, child mode, credentials, deletion) and content (subjects, boards, knowledge graph, search) modules; 91 tests passing, 3 skipped (real-Postgres-only).
- Migrations executed for the first time (on PGlite): removed the `pgcrypto` dependency (0001) and fixed config keys (0010).
- Added `docs/07-execution/IMPLEMENTATION_STATUS.md`, root `README.md`, `backend/README.md`, `.env.example`.

## 2026-11-28 (Phase 6)
- Added `docs/05-ai-engine/AI_ARCHITECTURE.md` v0.1: gateway interfaces, Gemini integration, staged lesson generation, personalisation, activity generation and key verification, deterministic scoring, knowledge graph workflow, mastery (`elo-v1`) and memory (`mem-v1`) models with verified worked examples, recommender, layered safety, eval datasets and gates, cost controls, engine APIs and test plan.
- Logged D-008 (AI Learning Engine) as Proposed.

## 2026-11-28 (Phase 5)
- Added `docs/04-database/DATABASE_DESIGN.md` v0.1 (ER diagrams, conventions, table catalogue, design decisions, indexing, partitioning, RLS tenancy, retention and erasure, privileges).
- Added `database/migrations/0001`–`0010` SQL migrations, `9999_dev_reset.sql` and `db/README.md`. Not yet executed against a database.
- Logged D-007 (database design) as Proposed.

## 2026-11-28 (Phase 4)
- Added `docs/03-architecture/SYSTEM_ARCHITECTURE.md` v0.1: technology rationale, context/container/sequence diagrams, modular monolith and module map, frontend and backend architecture, auth and permissions, AI orchestration, caching and jobs, observability, deployment, security, scalability, cost, ADR-001 to ADR-009.
- Logged D-006 (technical architecture) as Proposed.

## 2026-11-28 (Phase 3)
- Added `docs/phase-3/`: design system, design tokens (JSON), responsive layouts and navigation architecture, screen-by-screen specs, component library requirements, and the README index.
- Published 11 mockup boards on the "BALKADU Web App Design" canvas (source copy in `docs/02-design/mockups/`).
- Logged D-005 (visual design direction) as Proposed.

## 2026-11-28 (Phase 2)
- Founder approved the Phase 1 strategy: D-003 (Maharashtra first) and D-004 (MVP scope) marked Confirmed.
- Added `docs/01-product/PRODUCT_REQUIREMENTS.md` v0.1: user types and permissions, age-specific experiences, 12 user journeys, MVP module requirements (M1–M7, P1–P9) with user stories, acceptance criteria and edge cases, business rules, NFRs, security and privacy, analytics and KPIs, Phase 2 and future scope.

## 2026-11-28
- Added `docs/07-execution/DECISION_LOG.md` with D-001 (all ages from day one, confirmed) and D-002 (follow the new brief's direction, proposed).
- D-002 confirmed. Added the founder's reason to D-001 (avoid being seen as a kids' app) and the open question about the name.
- Phase 1 (Product discovery and market validation) started.
- Added the Phase 1 strategic analysis in `docs/phase-1/`: business strategy, product vision, module catalogue, competitive analysis, revenue model, MVP recommendation, risk register, open questions, 3-year growth strategy, sources and an index.
- Logged proposed decisions D-003 (Maharashtra first) and D-004 (MVP scope: journeys, not chat).
