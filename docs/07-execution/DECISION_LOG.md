# BALKADU Decision Log

Each entry records a confirmed decision, who made it, why, and what it changes.
Status values: **Confirmed** (founder approved), **Proposed** (awaiting approval), **Superseded**.

---

## D-001 · Audience: all age groups from day one
- **Date:** 2026-11-28
- **Status:** Confirmed (founder)
- **Decision:** The Phase 1 pilot serves all age groups from day one, each with its own age-specific experience. It does not start with a single age band.
- **Why (founder):** So BALKADU isn't seen as a kids' app. All ages is a positioning decision first, and the product, brand and UX have to back it up.
- **Supersedes:** The age 8–12 focus in `docs/archive/balkadu-business-plan-v1.html` (draft v1) and in the `web/` prototype.
- **Alternatives considered:** A pilot for ages 8–12 only, with other ages added later. The team recommended this, and the founder declined it.
- **Consequences / risks raised by the team:**
  - The pilot has three groups who pay or decide: parents (for children), schools (for students) and adult learners. Each needs separate validation.
  - Learners under 18 need verifiable parental consent under the DPDP Act 2023, so consent and parent-linking are in MVP scope from day one.
  - Content, safety filters, tone and activities must vary by age band. This adds cost to content, AI prompt design and testing.
  - Pilot metrics must be segmented by age band, or the results won't be interpretable.
- **Open questions:** The age bands themselves, whether under-5s are included, and whether the name "BALKADU" (बालक means child) works against the "not a kids' app" positioning. These will be captured in the Phase 1 discovery doc.

---

## D-002 · Product direction follows the new brief, not business plan v1
- **Date:** 2026-11-28
- **Status:** Confirmed (founder, 2026-11-28)
- **Decision:** The core loop is the AI Learning Studio loop (Discover → Understand → Visualise → Practise → Create → Evaluate → Recommend) with Activities and Rewards. Educational reels and "earn screen time" move to the Future module. Languages are English, Hindi and Marathi. Revenue comes from free learning, school partnerships and optional purchases rather than a family subscription.
- **Impact:** `docs/archive/balkadu-business-plan-v1.html` and the `web/` prototype are marked as superseded reference material. Neither is deleted.

---

## D-003 · Maharashtra-first geography
- **Date:** 2026-11-28
- **Status:** Confirmed (founder approved the Phase 1 strategy, 2026-11-28)
- **Decision:** Pilot and Year-1 growth focus on Maharashtra (Pune/Mumbai metro + one tier-2 city), with English and Marathi content validated first, while the product stays available India-wide.
- **Why:** It turns Marathi into an advantage, keeps school sales local, and narrows syllabus mapping (CBSE + Maharashtra SSC).
- **Source:** `docs/00-business-strategy/BUSINESS_BLUEPRINT.md`, `docs/07-execution/ROADMAP.md` (the MVP recommendation was merged into it)

---

## D-004 · MVP scope: "Journeys, not chat"
- **Date:** 2026-11-28
- **Status:** Confirmed (founder approved the Phase 1 strategy, 2026-11-28)
- **Decision:** The MVP scope is as defined in `docs/07-execution/ROADMAP.md`: structured learning journeys with limited follow-up chat; 5 activity types; mastery v0; XP, levels and badges; learner and parent dashboards; consent and parent controls. Reels, social, teacher dashboard, payments integration, native app, drawing, speaking and coding are deferred.
- **Why:** It differentiates from free AI chat, keeps AI cost under control, and is feasible for a solo founder.

---

## D-005 · Visual design direction: the "Journey" design system
- **Date:** 2026-11-28
- **Status:** Confirmed (founder asked to implement the approved MVP, 2026-11-28)
- **Decision:** A warm paper background (#FAF8F4), ink brand colour (#1F2A6B) and a single marigold accent (#F4A623); typography in Anek Latin/Devanagari (display), Mukta (body) and Baloo 2 (child skins); the 7-segment Journey Ring as the signature motif (logo, progress, AI-thinking state, and the companion "Kadu" for ages 5–12 only); four age skins (Sprout, Explorer, Focus, Studio) sharing one set of tokens and one information architecture.
- **Why:** It reads as premium and all-ages at the front door (D-001), makes AI visible as structure rather than chat (D-004), and avoids school-ERP, chatbot and social-media patterns.
- **Source:** `docs/02-design/`, canvas https://claude.ai/artifact/48j7gMy9iECHVMKVPMJD82

---

## D-006 · Technical architecture (ADR-001 to ADR-009)
- **Date:** 2026-11-28
- **Status:** Confirmed (founder asked to implement the approved MVP, 2026-11-28)
- **Decision:** A FastAPI modular monolith with enforced module boundaries, a schema per module and a transactional outbox; Next.js on Cloud Run; same-origin routing through a GCP HTTPS load balancer; Google Cloud asia-south1 (Cloud Run, Cloud SQL Postgres + pgvector, Memorystore Redis, Vertex AI Gemini); in-house auth with opaque sessions; Celery for jobs; library-first, staged and validated AI generation behind a provider-agnostic AI gateway; OpenTelemetry with Google Cloud Operations; a new monorepo, with the `web/` prototype kept as reference.
- **Why:** Operable by a solo founder, India data residency, AI cost control, provider independence, and room to grow without a rewrite.
- **Source:** `docs/03-architecture/SYSTEM_ARCHITECTURE.md` §16

---

## D-007 · Database design
- **Date:** 2026-11-28
- **Status:** Confirmed (founder asked to implement the approved MVP, 2026-11-28)
- **Decision:** PostgreSQL with one schema per module; UUIDv7 keys; the learner profile as the erasure root (cascade), with consent, safety, AI cost and audit records kept through pseudonymous refs; a knowledge graph as nodes + typed edges with cycle prevention; evidence → mastery projection with spaced-evidence CHECKs; an immutable, idempotent XP ledger with a daily cap trigger; school multi-tenancy through `school_id`, composite FKs and RLS; monthly partitioning of attempts, evidence, AI calls, analytics and audit; retention and erasure as SQL functions run nightly.
- **Why:** Reliable DPDP erasure, child-safety rules enforced in the database, AI cost accountability, and growth without redesign.
- **Source:** `docs/04-database/DATABASE_DESIGN.md`, `database/migrations/`
- **Caveat:** When this was decided, the migrations had not been executed against a database (the founder declined local testing on 2026-11-28). **Update 2026-11-28 (increment 1):** they now apply cleanly on PGlite on every test run (D-009). They have still not been run on real PostgreSQL 16 + pgvector, which CI must do before release.

---

## D-008 · AI Learning Engine design
- **Date:** 2026-11-28
- **Status:** Confirmed (founder asked to implement the approved MVP, 2026-11-28)
- **Decision:** LLMs (Gemini via a provider-agnostic gateway) only write and classify. Scoring, evidence, mastery (`elo-v1`, a logistic ability model with a 2-day rule), spaced repetition (`mem-v1`, an FSRS-inspired memory model), recommendations (a rule-based ranker) and safety policy are deterministic backend code. Generation is staged and structured (Pydantic schemas); answer keys are verified by SymPy plus an independent verifier model; explain-back grades count only above a confidence threshold. Model tiers are chosen by eval gates; the cost target is about ₹13 per active learner per month at the low tier. Proprietary intelligence comes from the validated library, the curriculum graph, calibrated item difficulty, the misconception library and outcome data, without training a foundation model.
- **Source:** `docs/05-ai-engine/AI_ARCHITECTURE.md`

---

## D-009 · Implementation choices in increment 1
- **Date:** 2026-11-28
- **Status:** Confirmed (made during implementation; founder approved the toolchain: uv + PGlite, and a root git repository)
- **Decision:** psycopg 3 (async) as the Postgres driver; a SQL-first migration runner with hash-checked immutable files instead of Alembic for now; no `pgcrypto` (UUIDv7 uses core `gen_random_uuid()`); integration tests on PGlite, with trigger-raising tests reserved for real PostgreSQL; the staff admin API disabled by default until staff MFA/IAP exists; `declaration_v0` consent verifier as a dev-only placeholder refused in production; Phase 7 API contracts skipped at the founder's request (the OpenAPI schema is the interim contract).
- **Why:** These keep the toolchain runnable on the founder's machine without Docker, keep the schema the single source of truth, and fail safe in production.
- **Source:** `docs/07-execution/IMPLEMENTATION_STATUS.md`

---

## D-012 · Under-13s get human-reviewed content only, and no AI free text in the MVP
- **Date:** 2026-11-29
- **Status:** Confirmed (founder asked to fix review finding F5, adopting the review's recommended option)
- **Decision:** Learners aged 5–12 see only `library_reviewed` journeys. They get no AI follow-up questions and no on-demand journey generation in the MVP; a topic they ask for that isn't in the reviewed library shows the closest reviewed journeys and joins the review queue. Teens and adults keep auto-validated content (labelled "Made with AI"), and 5% of it is sampled for human review with the error rate tracked. Answers Q-15.
- **Why:** Automated validation and moderation catch unsafe content, not wrong content, and a verifier from the same model family shares the generator's mistakes. A single "BALKADU taught my child something wrong" incident would undermine the trust positioning and school adoption.
- **Alternative not taken (for now):** 9–12 follow-ups limited to answers that quote the reviewed journey text, checked by a grounding test. It can be added later once the grounding check is built and evaluated.
- **Consequences:** the "learn anything" promise is narrower for 9–12 in the MVP, so the reviewed library has to cover the pilot syllabus plus popular curiosity topics; reviewer capacity (Q-17) matters more. AI cost for under-13s drops to near zero. Enforced in the database (migration 0012) and in default controls.
- **Source:** review F5, `docs/05-ai-engine/AI_ARCHITECTURE.md` §3.1 and §4.4

---

## D-011 · Child PIN login only on parent-enrolled devices
- **Date:** 2026-11-29
- **Status:** Confirmed (founder asked to fix review finding F3, whose solution includes device enrolment)
- **Decision:** A 6-digit PIN login (ages 9–12) works only on a device that one of the child's guardians has approved from their own signed-in account. Parents can list and remove devices. Teen password logins don't need an enrolled device.
- **Why:** PINs are only 6 digits and usernames are guessable, so throttles alone can't stop someone trying common PINs across many children's accounts. Tying the PIN to the family's device takes remote guessing off the table and fits the family model.
- **Consequences:** the parent onboarding flow needs an "Allow PIN login on this device" step; a child can't sign in with a PIN on a new device (for example at a friend's or a school computer) until a parent approves it there. School deployments will need their own approval model later.
- **Source:** review F3, `docs/07-execution/IMPLEMENTATION_STATUS.md`

---

## D-010 · Repository and documentation structure
- **Date:** 2026-11-29
- **Status:** Confirmed (founder chose "Restructure folders first" after the 2026-11-28 review)
- **Decision:** Adopt the founder's layout: `docs/00-business-strategy … 07-execution`, `frontend/`, `backend/` (was `apps/api`), `database/` (was `db/`). Documents were split and merged so each rule has one home; the API specification is generated from code (`backend/scripts/export_openapi.py`); the superseded business plan moved to `docs/archive/`; the `web/` prototype stays local and git-ignored.
- **Why:** Predictable navigation for humans and AI tools, fewer duplicated rules (review F28), and a maintained API contract (F29).
- **Source:** `docs/README.md`, `docs/07-execution/reviews/2026-11-28-independent-technical-review.md` §3
