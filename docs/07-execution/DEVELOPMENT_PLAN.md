# BALKADU · Module-wise Development Plan

**Date:** 2026-11-30 · **Status:** Proposed (needs founder approval) · **Inputs:** [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md), [ROADMAP.md](ROADMAP.md) Part A, [MODULE_CATALOGUE.md](../01-product/MODULE_CATALOGUE.md) §3–§4, [SYSTEM_ARCHITECTURE.md](../03-architecture/SYSTEM_ARCHITECTURE.md) §5, [SCREEN_CATALOGUE.md](../02-design/SCREEN_CATALOGUE.md)

This plan picks up from increment 2 (journey generation done, commit `f37950f`) and takes every MVP module to "pilot-ready". It follows the catalogue's critical path **P1 → P2 → P4 → M2 → M3 → M4**, then motivation, visibility and operations.

---

## 1. Where each module stands today

| Module | State | What's left for MVP |
|---|---|---|
| Platform kernel | ✅ Done | Dockerfiles, Terraform, Cloud Run, Cloud Scheduler wiring |
| M1 Auth & profiles | 🟢 Mostly done | Email magic link, real SMS (DLT), birth-date correction, 18th-birthday conversion, nightly band refresh |
| M7 Parent controls & safety | 🟡 API only | **Enforcement** (time limit, follow-up and generation quotas), category tagging, report-a-problem, PIN "extend today" |
| P1 AI gateway | 🟢 Done (Fake + Gemini) | Seed `ai.model_prices`, eval suites, embeddings, live Vertex run |
| P2 Content validation | 🟡 Partial | SymPy maths check, low-confidence review queue, hi/mr language QA |
| P4 Library & skill map | 🟡 Partial | Pilot syllabus authoring (Classes 4–9 Maths + Science), embeddings, topic-request queue |
| M2 Studio | 🟢 Core done | Follow-ups / "explain another way", generation for catalogue misses |
| M3 Activity engine | 🟢 Built (increment 3) | XP/mastery in results, SymPy, input moderation |
| **M4 Learning intelligence** | 🟢 Built (increment 4) | Diagnostics (pre/post), `prerequisite_gap`, calibration |
| M5 Rewards | 🟢 Built (increment 5) | Hide-gamification setting, HI/MR badge text |
| M6 Dashboards | 🔴 Not started | Learner + parent views, weekly email |
| P6 Localisation | 🟡 Backend strings only | next-intl catalogues EN/HI/MR, legal notice texts |
| P7 Analytics | 🔴 Not started | First-party events, no PII |
| P8 Admin console | 🟡 Staff APIs only | Review queue UI, safety cases, config |
| P9 Notifications | 🔴 Not started | Email provider, parent alerts (safety, lockout, teen review notice), weekly report |
| Frontend | 🟡 F1 scaffold built | Screens F2–F8 |

## 2. Build sequence

Each increment is a vertical slice: migration (if any) → service → API → tests → contract export → status doc update. One commit per module slice, CI green before the next.

### Increment 3 · Practise and score (M3 + evidence half of M4) — ✅ built 2026-11-30
**Goal:** a learner can answer every item in a journey and get a trustworthy score.
1. **Attempts API** — `POST /studio/sessions/{id}/attempts` with idempotency key (offline sync, FR-M3-07); scoring reuses the per-(learner, item) shuffle; only `verified` keys count toward score, others are "practice" (BR-CNT-3).
2. **Item types** — MCQ, matching, fill-in (normalised answer comparison, numeric tolerance), flashcards (self-rated, never scored).
3. **Explain-back (13+ / adults)** — new AI task `item.grade_explain_back` v1 with rubric; band check; counts against no allowance but against money budget.
4. **Evidence log** — every scored attempt writes an evidence row linked to skill nodes.
5. **Session completion** — summary (score, correct/total, skills touched) on `PATCH … complete`.
- **Done when:** all 5 types scored end to end in integration tests; tampered option order rejected; replayed idempotency key returns the original result.

### Increment 4 · Mastery and next-up (M4 v0) — ✅ built 2026-12-03
1. Mastery model per skill (Elo/BKT-style, parameters in config, deterministic and unit-tested).
2. Mastery read API (`GET /profiles/{id}/skills`) with parent-visible framing (Q-8: "educational evidence").
3. Rule-based recommendations: "practise shaky skills", "next skill in tree" respecting prerequisites; feeds library lookup difficulty (replaces fixed difficulty 2, US-M2-02 AC2).
4. Pre/post check support for the pilot mastery-gain metric.

### Increment 5 · Motivation (M5) — ✅ built 2026-12-03
1. XP ledger (append-only) for completed journeys and mastered skills — **never for time spent**.
2. Levels, ~15 badges (rules in code, catalogue in reference data), weekly goal (no loss-aversion streaks under 13).
3. Rewards API for learner home and S-RWD screens.

### Increment 6 · Control and safety enforcement (M7 completion + P9 email)
1. **Time accounting** per child per IST day; wind-down at the limit; PIN-protected "extend today" (US-M7-01 AC1).
2. ~~Follow-up quota + **M2 follow-ups / "explain another way"** (13+ only, D-012) inside a journey.~~ Built.
3. ~~Blocked-category tagging on content and filtering in lookup/catalogue (Q-19).~~ Built.
4. Report-a-problem → `safety.cases`.
5. **P9 notifications (email first):** provider adapter + outbox table; parent alerts for safety cases, PIN lockouts, teen conversation-review notice.
6. Nightly band refresh job (added to the maintenance job).

### Increment 7 · Visibility (M6) and ops (P8, P7)
1. ~~Learner dashboard API (skills, journeys, XP) and parent per-child view (mastered skills, time, topics, flagged events).~~ Built.
2. ~~Weekly parent email (from P9 outbox, scheduled by the maintenance job).~~ Built.
3. ~~Admin review queue: low-confidence generated journeys, 5% samples, topic requests from 9–12, safety cases.~~ Built, except the 9–12 topic requests.
4. ~~Minimal first-party analytics events (journey started/completed, return visits) — no third-party SDKs.~~ Built.

### Frontend track (starts in parallel with Increment 3)
The backend API for auth, profiles, controls and Studio already exists, so the frontend need not wait.

| Step | Screens | Depends on |
|---|---|---|
| F1 Scaffold ✅ | Next.js App Router, TS strict, Tailwind v4 tokens from `design-tokens.json`, generated OpenAPI client, next-intl EN/HI/MR, CI (lint, Vitest, bundle budget) | — |
| F2 Public + onboarding | S-PUB-01..03, age gate, OTP, consent, child creation, device enrolment | M1 (done) |
| F3 Parent shell | S-PAR-01..04 (family, child, controls sliders from server caps) | M1, M7 API (done) |
| F4 Learner + Studio | S-LRN-01..02, S-STU-01, SSE progress, child mode S-KID-01..02 with age skins | M2 (done) |
| F5 Activities | S-ACT-01..06, offline attempt queue (IndexedDB) | Increment 3 |
| F6 Rewards + dashboards | S-RWD-01..03, parent reports | Increments 5, 7 |
| F7 Admin | review queue, cases | Increment 7 |
| F8 Hardening | Playwright J1–J7 at 360/1280 px, axe, Lighthouse, PWA/offline | all |

School screens (S-SCH-*) stay out: the MVP supports schools manually (class code + weekly export).

### Infrastructure and content tracks (continuous)
- **Infra:** Dockerfiles → Terraform (Cloud Run API + web, Cloud SQL PG16 + pgvector, Memorystore, Mumbai region) → Cloud Scheduler for maintenance → Cloud Armor rules → alerts (non-zero exit, missing `nightly_maintenance` log 26 h). Needed before any live AI or pilot traffic.
- **AI readiness:** seed model prices, build eval suites (AI_ARCHITECTURE §12), first live Vertex run, measure latency targets (first card ≤ 6 s, full journey ≤ 20 s).
- **Content:** reviewers author the pilot syllabus skill map and reviewed journeys for Classes 4–9 Maths and Science — this is the longest lead item for under-13s (D-012: they only see reviewed content).

## 3. Milestones

| Milestone | Contents | Exit check |
|---|---|---|
| **MS-1 Learning loop (backend)** | Increments 3–4 | A 13+ learner: topic → journey → attempts → mastery → next-up, all via API |
| **MS-2 Usable app** | Increment 5 + F1–F5 | Same loop in the browser on a 360 px phone, all three languages |
| **MS-3 Safe for children** | Increment 6 + infra + legal items | Controls enforced, parent alerts sent, consent method approved by counsel |
| **MS-4 Pilot-ready** | Increment 7 + F6–F8 + content + security review (Phase 9) | Roadmap §6 metrics measurable; reviewed syllabus loaded; 0 open P0/P1 |

## 4. Blockers outside code (track in OPEN_QUESTIONS / RISK_REGISTER)
- Legal approval of the consent method, notice texts (incl. Hindi, Marathi) and retention periods — blocks MS-3.
- DLT-registered SMS provider and email provider choice — blocks real signups.
- Crisis text and helpline review (Q-20); blocked-category list (Q-19).
- Content reviewers for Maths/Science and Marathi — blocks under-13 pilot.

## 5. Working rules
- Stay inside the approved MVP (D-004); anything new goes to the decision log first.
- Every slice: tests first for scoring/safety rules, `ruff` clean, `export_openapi.py --check`, CI on real PostgreSQL with zero skips.
- Update IMPLEMENTATION_STATUS.md module report and CHANGELOG.md with each slice.
