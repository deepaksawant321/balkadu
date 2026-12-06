# BALKADU · Pending items before UAT, publishing and "development complete"

**Date:** 2026-12-06 · **Source:** [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md), [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md), [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md). Nothing here is new scope (D-004); it is the "Outstanding" and "Not checked" lines gathered in one place.

**Honest state today:** the backend (increments 1–7) and the frontend screens are built and pass their tests, and CI passed on GitHub. But **nothing has ever run against a live backend in a browser, no container has been started, Terraform has never been validated or applied, and no cloud project exists.** The first UAT environment is therefore a "first run" and will find problems.

## A. Blocks publishing a UAT environment (do first)

| # | Item | Why | Who |
|---|---|---|---|
| A1 | **Choose the UAT target** (Vercel demo only, Google Cloud, or an own server) | No server exists; this machine has no Docker, Terraform, gcloud or gh | You |
| A2 | Start the stack once: `docker compose up --build` (or run Postgres + API + web directly) and fix what breaks | Images built in CI but never started; compose never run | Dev |
| A3 | Run the **live-mode** web app against the real API end to end (sign-up, add child, lesson, practice, results) | All `NEXT_PUBLIC_API_MODE=live` screens are tested against fakes only | Dev |
| A4 | If Google Cloud: `terraform init/validate/plan`, commit `.terraform.lock.hcl`, apply staging | Never validated; attribute names and permissions may need fixes | You + Dev |
| A5 | Confirm the load balancer's `X-Forwarded-For` shape (expect hops = 2) and wire the nightly job's alert | Security findings F2 and F4, deployment halves | Dev |
| A6 | Seed UAT data: a syllabus slice (skills, a few reviewed journeys), a staff account, test parents | Under-13s only see human-reviewed content (D-012), so an empty library shows nothing | Content + Dev |
| A7 | Seed `ai.model_prices` and choose real model IDs, or run UAT with the offline fake AI provider and say so | Live AI calls fail closed without prices; never run against Vertex AI | Dev |

## B. Needed for a UAT that real testers (not only you) can use

| # | Item | Notes |
|---|---|---|
| B1 | A real SMS provider (DLT-registered) **or** a staging switch that shows the OTP to testers | Production refuses to start without one; staging runs as `development` with console SMS |
| B2 | A real email provider adapter | Safety alerts, lockout alerts and the weekly report need it; phone-only parents get `suppressed` today |
| B3 | Staff sign-in with a second factor (or IAP) for `/admin` | Admin API is off by default; needed to test review queue, cases, content editor |
| B4 | Hindi and Marathi text reviewed by a native speaker | UI strings are drafts; consent notices, emails and badge titles are English only |
| B5 | Reviewed pilot content (Classes 4–9 Maths and Science, Marathi reviewer) | Longest lead item for the under-13 pilot |

## C. Code still open (can be finished without outside input)

| # | Item | Where it stands |
|---|---|---|
| C1 | ~~Birth-date correction (BR-ACC-3)~~ **API done 2026-12-06** (parent screen still to build). 18th-birthday conversion (BR-ACC-5) | Conversion not built; turning-18 children are counted and left unchanged |
| C2 | Email magic-link login (FR-M1-01) | Not built; phone OTP only |
| C3 | Teen notice when conversation review is switched on (FR-M6-03) | Needs a teen contact or an in-app notice |
| C4 | ~~"Download my data"~~ **done 2026-12-06** for the signed-in profile; parent download of a child's data from the child page not built; legal check of contents pending (D1) | Endpoint, button, completeness test |
| C5 | Topic-request queue for 9–12 misses | Needs a table and a review screen |
| C6 | Staff screens: support lookup, class reports, configuration | Backend has no endpoints for them |
| C7 | Journey content editor as a form (today it is JSON text); version comparison | Known limit of F7 |
| C8 | ~~A frequent scheduler for the dispatcher~~ **done 2026-12-07** (job, Terraform and alerts; Terraform unvalidated). Still needs B2 (a real email provider) to send anything real | Alerts no longer wait for the night |
| C9 | "Adults may hide gamification" setting; frontend child page Progress, Activity and Conversations tabs in live mode | Hidden in live mode today |
| C10 | SymPy checks for `expression` answers and `math_check` claims; input moderation for explain-back text (**safety signal done 2026-12-07**, relies on the grader's flag; the fixed-reply path for abuse is the older one) | SymPy still open |
| C11 | Offline: lesson download for offline use (the answer queue is built) | Offline today means "pages already open" |
| C12 | ~~Tags inherited from chapters to skills~~ **done 2026-12-07**, and topics made on demand inherit their subject's tags. Still open: the classifier does not return categories for a new topic; the editor does not show inherited tags | A topic about a blocked theme under an untagged subject is still not blocked |

## D. Needs a decision or sign-off from you, not code

| # | Item | Open question |
|---|---|---|
| D1 | Legal approval of the consent method, notice texts and retention periods | Q-6, Q-7, Q-8; production cannot start without an approved method |
| D2 | Crisis text and helpline numbers, and the safety-case response time | Q-20 |
| D3 | List of categories parents may block | Q-19 |
| D4 | Syllabus boards for the pilot | Q-16 |
| D5 | Monthly AI budget ceiling | Q-18 |
| D6 | Reviewers to hire or contract | Q-17 |

## E. Quality gates before calling it "complete"

- All CI jobs green on the release commit: `backend` (zero skipped tests), `frontend`, `e2e`, `images`.
- A manual UAT pass of the seven journeys (J1–J7) in all three languages at 360 px and 1280 px, in live mode. J7 (class codes) has no screens; the MVP supports schools manually.
- Lighthouse re-measured against the live API (home and journey LCP are slow in demo mode); not part of CI.
- AI eval suites (AI_ARCHITECTURE §12) and a first live Vertex AI run to measure latency (first card ≤ 6 s, full journey ≤ 20 s); prompts stay `candidate` until then.
- Security review (roadmap Phase 9) with 0 open P0/P1; image scanning and SBOMs are not set up.

## Suggested order

1. A1 → A2 → A3 (get one running environment and fix first-run problems).
2. B1–B3 so testers can sign in; A6–A7 so there is something to learn.
3. C1–C5 in parallel with UAT feedback.
4. D items run on your side all along; they gate the real pilot, not the first UAT.
