# BALKADU · System Architecture

| Field | Value |
|---|---|
| Version | 0.1 (draft for founder review) |
| Date | 2026-11-28 |
| Phase | 4: Technical architecture |
| Inputs | [PRODUCT_REQUIREMENTS.md](../01-product/PRODUCT_REQUIREMENTS.md) (FR/NFR/SEC/PRV IDs referenced below), [UX specification](../02-design/UX_SPECIFICATION.md), decisions D-001 to D-005 |
| Status | Draft. No code is written until Phases 5–7 (schema, AI engine spec, API design) are approved |

**Legend:** **[A]** assumption to confirm · **[R]** recommendation · **[L]** needs legal confirmation · **ADR-n** architecture decision record (§16)
**Note:** Versions named here are the current major lines as of this date. Pin exact versions in Phase 8 and check vendor docs then (Next.js 16 in particular has breaking changes, per `web/AGENTS.md`).

---

## Contents
1. [Architecture goals and constraints](#1-architecture-goals-and-constraints)
2. [Technology choices and why](#2-technology-choices-and-why)
3. [System context and container diagrams](#3-system-context-and-container-diagrams)
4. [Modular monolith design](#4-modular-monolith-design)
5. [Frontend architecture](#5-frontend-architecture)
6. [Backend module architecture](#6-backend-module-architecture)
7. [Authentication and permissions](#7-authentication-and-permissions)
8. [AI orchestration](#8-ai-orchestration)
9. [Caching and background jobs](#9-caching-and-background-jobs)
10. [Logging, monitoring and observability](#10-logging-monitoring-and-observability)
11. [Deployment strategy](#11-deployment-strategy)
12. [Security architecture](#12-security-architecture)
13. [Scalability](#13-scalability)
14. [Cost optimisation](#14-cost-optimisation)
15. [Repository layout and engineering workflow](#15-repository-layout-and-engineering-workflow)
16. [Architecture decision records](#16-architecture-decision-records)
17. [Risks, open questions and next steps](#17-risks-open-questions-and-next-steps)

---

## 1. Architecture goals and constraints

| Goal | Driven by | What it means for the design |
|---|---|---|
| **One developer can build and run it** | Solo founder, AI-assisted development (brief) | One backend deployable, one frontend deployable, managed services, no Kubernetes, boring and well-documented libraries |
| **Child safety and DPDP compliance by design** | PRD §9, BR-PRV, D-001 | Consent gates in the domain layer, data minimisation, audit log, India data residency, deletion pipelines, no third-party trackers |
| **AI cost under ₹15 per active learner per month** | G4, NFR-12 | Library-first serving, model routing, quotas enforced server-side, per-call cost metering, batch pre-generation |
| **Never trust generated answers** | Brief principle, BR-CNT-3 | Structured outputs, a validation pipeline, verified-key flag enforced in the scoring path |
| **Provider independence** | Brief principle, R10 | All AI calls behind an AI gateway with a provider interface; prompts versioned and provider-neutral |
| **Fast on low-end Android over 4G** | NFR-01/02/09 | Server rendering, small client bundles, PWA offline cache, compressed JSON, Mumbai region |
| **Grow without a rewrite** | NFR-06, 3-year plan | Modular monolith with enforced boundaries; stateless services; modules extractable later |

**Out of scope for this document:** the detailed data model (Phase 5), prompt and validation specs (Phase 6), and endpoint-level API contracts (Phase 7). This document defines the structures they plug into.

## 2. Technology choices and why

| Layer | Choice | Why this | Alternatives considered |
|---|---|---|---|
| Web frontend | **Next.js (App Router) + TypeScript + React** (founder decision) | Server rendering for fast first paint on cheap phones and SEO on public pages; one framework for the marketing site and the app; a large ecosystem that AI tools know well; the existing prototype already uses it | Remix/React Router (smaller ecosystem), SvelteKit (team-of-one familiarity and AI-assist coverage lower) |
| Styling | **Tailwind CSS v4** with tokens from `design-tokens.json` as CSS variables | Tokens map one-to-one to utilities; tiny CSS output; already in the prototype | CSS Modules (more hand-written CSS), CSS-in-JS (runtime cost on low-end devices) |
| Accessible primitives | **Radix UI primitives** (headless), styled in-house | Accessible dialogs, popovers, tabs and sliders without imposing a look (the Journey design system stays ours) | Building all a11y patterns by hand (slow, error-prone), heavy component kits (look like everyone else) |
| Backend API | **Python + FastAPI** (founder decision) | Async I/O for AI calls and SSE streaming; Pydantic gives typed request/response models **and** validation of AI JSON output; automatic OpenAPI for a generated TypeScript client; Python has the best AI, maths (SymPy) and data tooling | Node/NestJS (one language, but weaker AI/maths tooling), Django (heavier, sync-first) |
| Data validation | **Pydantic v2** | One schema system for API contracts, AI structured outputs and configuration | Marshmallow, attrs |
| ORM and migrations | **SQLAlchemy 2.0 (async) + Alembic** | Mature, explicit, supports Postgres features (JSONB, pgvector via `pgvector-python`, partitioning); Alembic is the standard migration tool | SQLModel (thin layer, less control), Tortoise (smaller community) |
| Database | **PostgreSQL** (founder decision) | Relational integrity for consent, families and evidence; JSONB for journey content; full-text search; one database for transactional, content and vector data; managed everywhere | MySQL (weaker JSON and extensions), MongoDB (weak relational guarantees for consent and permissions) |
| Vector search | **pgvector (HNSW indexes)** inside the same Postgres | Library-first matching (FR-M2-03) needs similarity search **filtered** by band, language and status; keeping vectors next to the rows means one query, one transaction, no sync jobs, no extra vendor | Pinecone/Qdrant/Weaviate (extra cost, data residency questions, sync complexity; revisit only beyond ~10 M vectors) |
| Cache, rate limits, queues | **Redis** (founder decision) | Atomic counters for quotas and rate limits, short-lived caches, pub/sub for streaming job progress, and the job broker, all in one service | Memcached (no counters/pub-sub/queues), Postgres-only queues (fine, but Redis is needed anyway for rate limits) |
| Background jobs | **Celery 5 (Redis broker) + Celery Beat** (ADR-004) | The most battle-tested Python job system: retries, time limits, routing to separate queues, scheduled jobs; very well covered by documentation and AI assistants | Taskiq/arq (async-native but smaller communities), Dramatiq (good, less common), RQ (too simple for routing/scheduling) |
| AI provider | **Google Gemini via Vertex AI** (founder decision: Gemini first) | Strong multilingual output including Hindi and Marathi **[A: validate in Phase 6 evals]**; native JSON-schema structured output; cheap Flash/Flash-Lite tiers; batch and context-caching discounts; Vertex AI offers enterprise terms (no training on customer data) and Indian-region hosting for the rest of the stack **[A][L: confirm model availability and data-processing location for asia-south1]** | Gemini Developer API (simpler keys, weaker enterprise terms), OpenAI/Anthropic (kept as fallback providers behind the gateway) |
| AI SDK | **`google-genai` Python SDK** wrapped by our AI gateway | Official SDK, supports both the Developer API and Vertex AI with the same code | LangChain/LlamaIndex (large abstraction surface we don't need; our gateway is ~1–2k lines and fully under our control) |
| Maths verification | **SymPy** | Deterministic recomputation of arithmetic and algebra answer keys (FR-P2-03) | Trusting the model (not allowed) |
| Hosting | **Google Cloud, Mumbai region (asia-south1)**: Cloud Run, Cloud SQL, Memorystore (ADR-002) | India data residency for personal data **[L]**; serverless containers (scale to zero in staging, no servers to patch); same cloud as Vertex AI (one bill, IAM-based auth to Gemini, no API keys in code) | AWS Mumbai (ECS + RDS + ElastiCache: equally good, more setup), Vercel + Neon + Upstash (great DX, but three vendors and less control over data location for child data) |
| Infrastructure as code | **Terraform** (or OpenTofu) | Reproducible environments; reviewable changes | Click-ops (unrepeatable), Pulumi (fine; Terraform has more examples) |
| CI/CD | **GitHub Actions** with Workload Identity Federation to GCP | Free tier sufficient; no long-lived cloud keys in CI | Cloud Build (fine; Actions keeps CI with the code) |
| Observability | **OpenTelemetry → Cloud Logging / Trace / Monitoring**; structured JSON logs (`structlog`); Cloud Error Reporting | Vendor-neutral instrumentation; data stays in the same cloud and region family; low cost at pilot scale | Datadog/New Relic (expensive), Sentry (good, optional later with strict PII scrubbing and a DPA) |
| Package managers | **uv** (Python), **pnpm** (JS) | Fast, lockfile-based, reproducible | pip/poetry, npm/yarn |

## 3. System context and container diagrams

### 3.1 System context

```mermaid
flowchart LR
  L[Learners<br/>5–8 · 9–12 · 13–17 · 18+]
  P[Parents]
  T[Pilot teachers]
  S[BALKADU staff<br/>reviewers · moderators · admin]
  B((BALKADU<br/>platform))
  G[Google Vertex AI<br/>Gemini models]
  F[Fallback AI provider]
  SMS[SMS gateway<br/>DLT-registered, India]
  EM[Email provider]
  CV[Consent verification<br/>provider · TBD by counsel]
  L -->|learn, practise| B
  P -->|consent, controls, reports| B
  T -->|weekly class report| B
  S -->|review, moderate, configure| B
  B -->|structured generation,<br/>embeddings, grading| G
  B -.->|on failure| F
  B -->|OTP| SMS
  B -->|reports, notices| EM
  B -->|verifiable parental consent| CV
```

### 3.2 Containers (deployment view)

```mermaid
flowchart TB
  subgraph Client
    BR[Browser / installed PWA<br/>Next.js client + service worker<br/>IndexedDB offline store]
  end
  subgraph Edge [Google Cloud edge]
    LB[HTTPS Load Balancer<br/>+ Cloud Armor WAF + Cloud CDN<br/>balkadu.in/* → web · /api/* → api]
  end
  subgraph Mumbai [GCP asia-south1]
    WEB[web · Cloud Run<br/>Next.js server: SSR, RSC, static]
    API[api · Cloud Run<br/>FastAPI modular monolith]
    WK[worker · Cloud Run worker pool / service<br/>Celery workers: interactive + batch queues]
    BEAT[scheduler · Celery Beat<br/>single instance]
    ADM[admin · Cloud Run<br/>same Next.js app, /admin, behind IAP]
    PG[(Cloud SQL PostgreSQL<br/>+ pgvector · private IP · PITR)]
    RD[(Memorystore Redis<br/>cache · rate limits · quotas · broker · pub/sub)]
    GCS[(Cloud Storage<br/>exports, audio cache, backups)]
    SM[Secret Manager]
  end
  VX[Vertex AI · Gemini]
  BR --> LB
  LB --> WEB
  LB --> API
  LB --> ADM
  WEB -->|server-side fetch with session| API
  API --> PG
  API --> RD
  API --> VX
  WK --> PG
  WK --> RD
  WK --> VX
  WK --> GCS
  BEAT --> RD
  API --> SM
  WK --> SM
```

**Key points**
- **Same origin** (ADR-005): the load balancer routes `/api/*` to FastAPI and everything else to Next.js. The browser sees one origin, so session cookies are first-party, no CORS is needed, and the CSP can be strict.
- **Web and API are separate Cloud Run services** so each scales and deploys independently. The worker runs the **same backend image** with a different command.
- **Admin** is the same Next.js codebase served from `admin.` (or `/admin`) behind **Identity-Aware Proxy** (Google sign-in for staff) **plus** in-app 2FA and roles (PERM-4, FR-P8-01).
- **No public IP on the database.** Cloud SQL and Memorystore are reached over private networking (Serverless VPC Access / Direct VPC egress).

### 3.3 Request flow: "Learn anything" journey (library miss)

```mermaid
sequenceDiagram
  participant U as Learner (browser)
  participant W as Next.js (web)
  participant A as FastAPI (api)
  participant R as Redis
  participant Q as Celery worker
  participant DB as Postgres + pgvector
  participant AI as AI gateway → Gemini
  U->>A: POST /api/studio/journeys {topic}
  A->>A: authN, profile, consent, band policy
  A->>R: check & reserve allowance (atomic)
  A->>AI: classify topic + safety (cheap model)
  A->>DB: vector search (band, language, status filters)
  alt library hit
    A-->>U: 200 {journeyId, source: library}
  else library miss
    A->>Q: enqueue generate_journey (interactive queue)
    A-->>U: 202 {jobId}
    U->>A: GET /api/studio/jobs/{jobId}/events (SSE)
    Q->>AI: stage 1 outline + Understand (structured JSON)
    Q->>Q: validate stage 1 (schema, safety, language)
    Q->>R: publish "step_ready: understand"
    R-->>A: pub/sub
    A-->>U: SSE event: Understand cards ready
    Q->>AI: stage 2 Visualise + Practise items
    Q->>Q: validate (SymPy, verifier model, schema)
    Q->>DB: store journey (library-auto), embeddings
    Q->>R: publish "complete" / "failed"
    A-->>U: SSE complete → render; on failure refund allowance
  end
```

---

## 4. Modular monolith design

### 4.1 Why a modular monolith (ADR-001)
- **One deployable, one database, one CI pipeline:** the right operating cost for a solo founder.
- **In-process calls** are faster and simpler than network calls; transactions span modules where needed (e.g. consent + profile creation).
- **Enforced boundaries** keep the option to extract a module later (the AI gateway and notifications are the likeliest candidates) without a rewrite.
- Microservices would add service discovery, distributed tracing needs, versioned internal APIs and multiple deploy pipelines, with no benefit at pilot scale.

### 4.2 Module map

| Module | Owns (data) | Responsibilities | PRD refs |
|---|---|---|---|
| `identity` | accounts, credentials, sessions, OTP state, staff roles, 2FA | Signup, login, OTP, sessions, PIN/teen passwords, staff auth | M1, SEC-03/04/06 |
| `family` | parent↔child links, learner profiles, age bands, consent records | Profiles, band derivation, consent capture/withdrawal, child mode | M1, FR-M1-08/09, BR-ACC, BR-PRV |
| `safety` | policies, moderation results, safety cases, blocked-topic events | Input/output moderation, PII detection, tier policies, safety protocol, case management | M7, P3, FR-M7-05/07 |
| `controls` | per-child settings (time, allowance, topics, review) | Parent controls, time accounting, enforcement checks | M7, BR-TIM |
| `content` | skill map, journeys, steps, items, answer keys, versions, embeddings, review queue | Library storage, versioning, review workflow, vector search | P4, P2 (storage), M4 skill map |
| `studio` | journey sessions, follow-up Q&A | Journey requests, library-first resolution, generation orchestration, resume, follow-ups | M2 |
| `activities` | attempts, gradings | Scoring with normalisation, attempts/hints, explain-it-back grading | M3 |
| `intelligence` | evidence, mastery, recommendations, diagnostics | Mastery model, states, decay, rule-based recommendations, pre/post tests | M4 |
| `rewards` | XP ledger, levels, badges, goals, streaks | XP rules and caps, badges, weekly goals | M5 |
| `reporting` | report snapshots | Learner/parent dashboards, weekly parent report, pilot class report | M6 |
| `schools` | schools, classes, class codes, memberships | Pilot class codes, roster, school-sharing consent (P2: assignments, teachers) | FR-M1-16, BR-SCH |
| `notifications` | message log, preferences | Email and SMS dispatch, templates (EN/HI/MR), unsubscribe | P9 |
| `metering` | usage counters, AI cost ledger, budgets | Quotas, global budget caps, cost per learner | P5, BR-AI |
| `ai_gateway` | AI call log, prompt registry metadata | Provider abstraction, routing, retries, structured output, cost capture | P1 |
| `validation` | validation runs and results | Schema, safety, SymPy, verifier, language checks; confidence scores | P2 |
| `analytics` | product events | First-party event ingestion and rollups | §10 PRD |
| `admin` | feature flags, config | Staff APIs: review, cases, support lookup, config | P8 |
| `platform` (shared kernel) | audit log, outbox | DB/session, Redis client, config, logging, tracing, auth context, event bus, errors, i18n helpers | — |

### 4.3 Dependency rules

```mermaid
flowchart LR
  subgraph Experience
    studio --> activities
    reporting
    schools
  end
  subgraph Learning
    intelligence
    rewards
  end
  subgraph Core
    identity
    family
    controls
    safety
    content
  end
  subgraph AI
    ai_gateway
    validation
    metering
  end
  studio --> content
  studio --> safety
  studio --> metering
  studio --> ai_gateway
  studio --> validation
  activities --> content
  activities --> ai_gateway
  activities -. event: AttemptRecorded .-> intelligence
  intelligence -. event: SkillMastered .-> rewards
  activities -. event: AttemptRecorded .-> rewards
  reporting --> intelligence
  reporting --> rewards
  reporting --> controls
  family --> identity
  controls --> family
  validation --> ai_gateway
  ai_gateway --> metering
  schools --> family
```

1. A module exposes a **public service interface** (`modules/<name>/service.py`) and **public schemas**. Everything else is private.
2. Other modules may call only that interface, never repositories or models of another module. **No cross-module SQL joins** in application code; reporting builds read models from events or calls services (a read-only reporting view in the database is allowed and documented).
3. Side effects across modules use **domain events** on an in-process bus (synchronous handlers inside the same transaction for consistency-critical work; **transactional outbox** → Celery for async work such as notifications and analytics).
4. `platform` may be used by all modules; it depends on none of them.
5. Boundaries are enforced in CI with **import-linter** contracts (one contract per rule above).
6. Each module gets its **own Postgres schema** (`identity.*`, `content.*`, …), which makes ownership visible and extraction easier.

---

## 5. Frontend architecture

### 5.1 Structure (`frontend/`)
```
frontend/
  app/
    (public)/            landing, how-it-works, families, schools, safety  → server components, static/ISR
    (auth)/start/        age gate, OTP, onboarding
    (learner)/app/       home, learn, journey/[id], skills, rewards       → data-heavy client islands
    (kids)/kids/[id]/    child mode (Sprout/Explorer), PIN-guarded exit
    (parent)/parent/     family, child/[id], reports, controls
    (admin)/admin/       review queue, cases, config (served behind IAP)
    api/                 only BFF helpers that must run server-side (e.g. session exchange); business APIs live in FastAPI
    manifest.ts, sw.ts   PWA manifest + service worker (Serwist)
  components/            design-system components (doc 04-component-library.md)
  features/              feature folders: studio/, activities/, rewards/, parent/ … (hooks, views, state)
  lib/
    api/                 generated OpenAPI client (openapi-typescript + openapi-fetch) + query hooks
    auth/                session helpers, profile/skin context
    i18n/                next-intl config, message catalogues en/hi/mr
    offline/             IndexedDB (Dexie) stores: downloaded journeys, attempt queue
    analytics/           first-party event client (batched, no PII)
  styles/tokens.css      generated from docs/02-design/design-tokens.json
```

### 5.2 Rendering strategy
| Surface | Rendering | Reason |
|---|---|---|
| Public pages | Static / incremental regeneration, React Server Components | Fast first paint, SEO, CDN-cacheable |
| App shells (home, skills, rewards, parent) | Server components fetch the first view from FastAPI with the session cookie forwarded; client components hydrate only interactive parts | Small JS bundles on cheap phones (NFR-01) |
| Studio and activities | Client components (interactive, offline-capable), SSE for generation progress | Real-time step delivery; offline attempts |
| Child mode | Client-heavy, pre-cached assets and audio | Works on shaky connections; no navigation away |

### 5.3 State and data
- **Server state:** TanStack Query with the generated typed client; cache keys per profile; optimistic updates only for non-scoring UI (e.g. goal edits). **Scores, XP and mastery always come from the server.**
- **Local UI state:** React state, plus Zustand for the few cross-component stores (active profile, Ask panel, audio player).
- **Offline:** the service worker caches the app shell, fonts and icons. Downloaded library journeys (max 5) and the attempt queue live in IndexedDB. Attempts carry an **idempotency key** and sync when back online (FR-M3-07, NFR-07). AI features show "Needs internet".
- **Streaming:** `EventSource` on `/api/studio/jobs/{id}/events`, with automatic reconnect and `Last-Event-ID` resume.

### 5.4 Theming, age skins and i18n
- `tokens.css` is generated by a script from `design-tokens.json` (CSS variables) and consumed by the Tailwind v4 theme.
- `data-skin` (`sprout|explorer|focus|studio`) is set on `<html>` from the active profile's band; dark mode only for Focus/Studio.
- **next-intl** with ICU messages in EN/HI/MR; locale in the URL prefix for public pages (`/hi/…`), and the profile language inside the app. Fonts are self-hosted via `next/font` (Anek, Mukta, Baloo 2) with Latin + Devanagari subsets.

### 5.5 Frontend quality gates
TypeScript strict; ESLint; Vitest + Testing Library for components; Playwright end-to-end for the critical journeys J1–J7 (at 360px and 1280px); axe accessibility checks in Playwright; Storybook for the component library; a bundle-size budget enforced in CI (learner initial JS ≤ 250 KB gzipped, NFR-01); Lighthouse CI on landing, home and the Studio page.

### 5.6 The existing `web/` prototype (ADR-007)
The prototype (Next.js 16, React 19, Tailwind 4) is a client-only reels-gate demo with state in `localStorage` (`lib/store.ts`). It belongs to the superseded direction (D-002). **Recommendation:** start a clean `frontend/` app in the monorepo and **port selectively**: the browser speech helper (`components/speech.ts`), activity UI ideas (`components/activities.tsx`) and the EN/HI/MR string catalogues (`lib/i18n*`, which also include Gujarati, out of MVP scope). The prototype stays in the repo, read-only, as a reference until Phase 8 ends.

---

## 6. Backend module architecture

### 6.1 Layout (`backend`)
```
backend/
  balkadu/
    main.py                 app factory: routers, middleware, lifespan
    platform/               config (pydantic-settings), db (async engine/session), redis, logging, tracing,
                            auth context, permissions engine, event bus + outbox, errors, audit, i18n, idempotency
    modules/
      identity/  family/  safety/  controls/  content/  studio/  activities/  intelligence/
      rewards/  reporting/  schools/  notifications/  metering/  ai_gateway/  validation/  analytics/  admin/
        ├─ api.py           FastAPI router (HTTP only: parse, authorise, call service, map errors)
        ├─ service.py       PUBLIC interface used by routers, other modules and tasks
        ├─ domain.py        entities, value objects, business rules (pure Python, unit-tested)
        ├─ repository.py    SQLAlchemy queries (private to the module)
        ├─ models.py        ORM tables in the module's Postgres schema (private)
        ├─ schemas.py       Pydantic DTOs (public ones re-exported from __init__)
        ├─ events.py        domain events published/handled
        └─ tasks.py         Celery tasks (thin wrappers that call service.py)
    worker.py               Celery app, queues, beat schedule
  migrations/               Alembic (one history; revisions labelled by module)
  prompts/                  versioned prompt templates + JSON schemas (see §8)
  evals/                    golden sets and evaluation scripts for prompts/validators
  tests/                    unit (domain), integration (DB/Redis via testcontainers), contract (OpenAPI), e2e
```

### 6.2 Request lifecycle
1. **Middleware:** request ID, structured logging context, OpenTelemetry span, security headers, body size limit, gzip/brotli.
2. **Authentication dependency:** resolves the session cookie to an `AuthContext` (account, active profile, role, band, consent status). See §7.
3. **Rate limiting:** a Redis sliding window per account/IP/route class.
4. **Router → service:** the service checks **permissions** (policy engine) and **business rules** (consent active, time limit, allowance) before doing work.
5. **Unit of work:** one `AsyncSession` per request; domain events collected and dispatched at commit; outbox rows written in the same transaction.
6. **Response:** Pydantic DTOs; errors mapped to a single problem-details format (`type`, `title`, `code`, `detail`, `requestId`) with i18n message keys.

### 6.3 Cross-cutting rules
- **Idempotency:** `Idempotency-Key` header required on attempt submission, journey requests and consent actions; stored in Redis (24 h) and Postgres for attempts.
- **Time:** all business dates in **IST** (quotas, goals, time limits), stored as UTC `timestamptz`.
- **Pagination:** cursor-based.
- **API versioning:** `/api/v1`; breaking changes need a new version; the OpenAPI spec is a build artifact and is checked for breaking changes in CI (oasdiff).
- **Content versions:** evidence and attempts reference `content_version` so invalidated items can be recomputed (BR-CNT-6).

---

## 7. Authentication and permissions

### 7.1 Why we build auth in-house (ADR-003)
BALKADU's identity model is unusual: **families** with parent-owned child profiles, **child mode** on a parent's device, PIN and teen logins without email or phone, **verifiable parental consent**, India-only phone OTP with DLT-registered SMS, and data residency. Hosted identity providers (Auth0, Clerk, Firebase Auth, Cognito) handle adult login well but would still need all the family/consent logic built on top, would store identities outside our control or region, and get expensive per monthly active user. The scope we build is small and well understood: OTP, sessions, PINs, passwords, staff 2FA. We use proven libraries for the cryptography and never roll our own.

### 7.2 Credentials and flows
| Actor | Login method | Storage |
|---|---|---|
| Adult / parent | Phone OTP (+91, SMS via a DLT-registered Indian gateway) or email magic link | OTP: hashed in Redis, 5-min TTL, attempt counters (SEC-03) |
| Explorer 9–12 (optional) | Username + 6-digit PIN issued by the parent | PIN hashed with Argon2id; lockout counters in Redis |
| Teen 13–17 | Username + password (set at first login) | Argon2id |
| Child mode (5–12) | Parent session + profile switch; exit requires the parent PIN | Parent PIN hashed with Argon2id |
| Staff | Google Workspace via IAP **and** in-app TOTP 2FA | TOTP secrets encrypted with a Cloud KMS key |

### 7.3 Sessions
- **Opaque, random session tokens** (256-bit) in a `__Host-` cookie: `Secure; HttpOnly; SameSite=Lax; Path=/`. The server stores a **hash** of the token in Postgres (source of truth: device, created, last seen, expiry), cached in Redis for fast lookup.
- Opaque tokens instead of JWTs, because we need **instant revocation** (consent withdrawal, a lost device, a parent removing a teen login) and the API is the only consumer.
- Rolling expiry: adults 30 days, teens 14 days (FR-M1-12). Child mode is a **profile context inside the parent session** (`active_profile_id` plus `child_mode=true`) and is not a separate login.
- **CSRF:** SameSite=Lax plus a double-submit CSRF token on state-changing requests, with Origin header checks.
- "Sign out of all devices" and server-side revocation are supported for every role.

### 7.4 Consent gate
`family.service.require_active_consent(profile_id, purpose)` is called by every service that processes a minor's data (studio, activities, intelligence, reporting, schools). It is enforced in the **service layer**, not the UI, and covered by tests that fail if a new endpoint touching a minor skips it. The consent-verification provider sits behind an interface (`ConsentVerifier`) so the method approved by counsel can be plugged in **[L][Q-6]**.

### 7.5 Permissions model
A **policy engine** in `platform/permissions` combines:
1. **Roles (RBAC):** `adult`, `parent`, `learner_child`, `learner_teen`, `teacher`, `reviewer`, `moderator`, `super_admin` (PRD §3.2).
2. **Relationships (ReBAC):** `parent_of(account, profile)`, `owns(account, profile)`, `member_of(profile, class)`, `teaches(account, class)`, `assigned_to(case, moderator)`.
3. **Context rules:** band (e.g. free text disabled for 5–8), consent status, school-sharing consent, conversation-review flag for teens.

```python
# illustrative only: final API defined in Phase 7
policy.authorize(ctx, action="profile.conversations.read", resource=profile)
#  → allowed if ctx.account is parent_of(profile) and (profile.band == "9-12"
#    or (profile.band == "13-17" and profile.controls.conversation_review))
```

- Every **object-level** read and write goes through `authorize` (SEC-05). The default is deny.
- **Staff access** to learner data requires an open case or a reason code, and writes an **audit log** entry (PERM-2).
- **Defence in depth (P2):** Postgres row-level security on the most sensitive tables (consent, conversations), keyed on a per-transaction `app.account_id` setting.

---

## 8. AI orchestration

### 8.1 Components

```mermaid
flowchart LR
  subgraph Callers
    ST[studio]
    AC[activities<br/>explain-it-back]
    SF[safety<br/>moderation]
    CT[content<br/>batch pre-generation]
  end
  subgraph GW [ai_gateway]
    TR[Task registry<br/>task → prompt version, schema, model chain, limits]
    PR[Prompt renderer<br/>Jinja templates · band/language variants]
    RT[Router + budget guard<br/>cheapest model that passes · fallback chain]
    PV[Provider adapters<br/>GeminiVertex · FallbackProvider · FakeProvider]
    OUT[Structured output parser<br/>Pydantic validation · 1 repair · 1 retry]
    LOG[Call logger<br/>tokens · cost · latency · outcome]
  end
  subgraph VAL [validation]
    V1[Schema & band rules]
    V2[Safety moderation]
    V3[SymPy recomputation]
    V4[Independent verifier model]
    V5[Language QA HI/MR]
  end
  ST --> TR
  AC --> TR
  SF --> TR
  CT --> TR
  TR --> PR --> RT --> PV --> OUT --> LOG
  OUT --> VAL
  LOG --> MT[(metering<br/>cost ledger)]
```

### 8.2 Provider abstraction
```python
class LLMProvider(Protocol):
    name: str
    async def generate_structured(self, req: StructuredRequest) -> StructuredResult: ...
    async def generate_stream(self, req: StructuredRequest) -> AsyncIterator[Chunk]: ...
    async def embed(self, texts: list[str], dim: int, task: EmbedTask) -> list[list[float]]: ...
    async def count_tokens(self, req: StructuredRequest) -> int: ...
    def price(self, model: str) -> ModelPrice: ...      # from config, never hard-coded

@dataclass
class StructuredRequest:
    task: str                     # e.g. "journey.understand.v3"
    model: str
    system: str                   # rendered from the template: never contains user text
    messages: list[Message]       # user content in delimited blocks
    response_schema: type[BaseModel]
    temperature: float
    max_output_tokens: int
    safety_tier: Literal["T1","T2","T3","T4"]
    cache_key: str | None         # for exact-match response cache
    metadata: CallMetadata        # pseudonymous profile id, journey id, request id (no PII)
```
- **Adapters:** `GeminiVertexProvider` (`google-genai` with `vertexai=True`, service-account auth via Workload Identity, JSON schema `response_schema`, safety settings mapped from the tier); `FallbackProvider` (a second vendor, configured but used only when the circuit breaker opens); `FakeProvider` (deterministic fixtures for tests and local development without cost).
- **No product module imports a vendor SDK.** Switching or mixing providers is a configuration change plus an evaluation run.

### 8.3 Task registry (examples)
| Task | Default model tier **[A]** | Fallback | Max latency | Notes |
|---|---|---|---|---|
| `topic.classify` | Flash-Lite | rules + Flash-Lite retry | 1.5 s | Subject, band suitability, ambiguity, broadness |
| `safety.moderate_input` | Flash-Lite + regex PII | fail closed for minors | 1 s | Tier-specific thresholds (FR-P3-01) |
| `journey.outline_understand` | Flash | Flash-Lite | 6 s p95 | Stage 1, streamed to the learner after validation |
| `journey.visualise_practise` | Flash | — | 14 s | Diagram specs + items + keys + hints |
| `item.verify` | Flash-Lite (different prompt) | Flash | batch | Independent answer check (V4) |
| `followup.answer` | Flash-Lite | Flash | 5 s p95 | Journey context + step; ≤150 words |
| `explain.grade` | Flash-Lite | Flash | 6 s p95 | Rubric scoring + confidence |
| `language.qa` | Flash-Lite | — | batch | Script, naturalness, glossary terms |
| `embed.topic` | Gemini embedding model, 768 dims | — | 0.5 s | Library search vectors |

Model names and prices live in configuration (Secret Manager / DB config table), **not in code**, so tiers can change when Google deprecates or reprices models (a risk noted in Phase 1).

### 8.4 Journey generation pipeline
1. **Classify and police** (`topic.classify`, `safety.moderate_input`): blocked → refusal card; ambiguous → clarification choices; broad → starter journeys.
2. **Library-first**: an embedding of the normalised topic is searched in pgvector with filters (`band`, `language`, `status in (library-reviewed, library-auto)`, `difficulty range`). Above the similarity threshold → serve.
3. **Generate in stages** in a Celery task on the **interactive** queue (so the API never holds a slow request):
   - Stage 1: outline + Understand cards → validation V1/V2/V5 → publish to SSE (first card ≤ 6 s target).
   - Stage 2: Visualise specs + Practise items with keys and hints → V1/V2/V3/V4/V5.
4. **Decide per item:** keys that pass SymPy or verifier agreement are marked `verified`; others are `unverified` and are shown as practice only (BR-CNT-3).
5. **Store** as `library-auto` with confidence scores, embeddings and the prompt and model versions; queue for human review if it's pilot syllabus or requested ≥ 3 times (FR-M2-05).
6. **Failure:** after 1 repair and 1 retry, emit `failed`; the API refunds the allowance (BR-AI-3) and offers related library journeys.

### 8.5 Guardrails
- **Prompt-injection hygiene:** user text is never interpolated into system instructions; it goes in delimited user blocks with an instruction that it is data. Outputs are schema-validated and rendered as **text** (no HTML), and links come only from an allow-list (SEC-08).
- **PII:** regex and heuristic detectors (Indian phone numbers, email, Aadhaar-like patterns, addresses) run **before** any call for minors. Calls carry pseudonymous IDs only.
- **Safety tiers** map to provider safety settings **and** our own moderation. For minors, our moderation fails **closed** (ERR-15).
- **Determinism where it matters:** low temperature for items and keys; seeds where supported; every generation records prompt version and model.

### 8.6 Cost controls built into the gateway
- **Budget guard:** before every call, check the per-profile allowance (`metering`), the global daily budget (degrade to library-only at 100%, BR-AI-4) and per-task token ceilings.
- **Exact-response cache** in Redis for repeated deterministic tasks (classification of the same normalised topic: 7-day TTL).
- **Gemini context caching** for long, stable system prompts and journey context in follow-ups **[A: benefit depends on prompt length thresholds]**.
- **Batch API** for nightly pre-generation and verification of the pilot syllabus (roughly half price).
- **Cost ledger:** every call writes `ai_call` (task, model, tokens in/out, cached tokens, cost in INR, latency, outcome, pseudonymous profile). This feeds the daily "AI cost per active learner" metric (FR-P5-03).

### 8.7 Evaluation (quality gate for prompts and models)
`evals/` holds golden sets per task (pilot-syllabus topics in EN/HI/MR, adversarial safety prompts, tricky answer keys). CI runs a **small eval suite** on prompt changes (FakeProvider for structure, plus live calls behind a manual approval label). A model or prompt change ships only if: schema-valid ≥ 99%, verifier agreement ≥ target, safety red-team pass = 100%, and the cost per journey is within budget. Details in Phase 6.

---

## 9. Caching and background jobs

### 9.1 Redis usage map
| Use | Key pattern (illustrative) | TTL / policy | Notes |
|---|---|---|---|
| Session lookup cache | `sess:{tokenHash}` | 10 min, refreshed | Postgres is the source of truth; revocation deletes the key |
| OTP + attempt counters | `otp:{phoneHash}`, `otp_fail:{phoneHash}` | 5 min / 15 min | Hashed identifiers only |
| Rate limits | `rl:{route}:{account|ip}:{window}` | sliding window | Lua script for atomicity |
| AI allowance counters | `quota:{profileId}:{yyyymmdd_ist}:{kind}` | expires at IST midnight + 1 day | Atomic reserve/refund; nightly reconciliation to `metering` tables |
| Global AI budget | `budget:{yyyymmdd}` | 2 days | Gateway checks before each call |
| Time-limit accounting | `time:{profileId}:{yyyymmdd_ist}` | 2 days | Heartbeats every 60 s from the client; server-authoritative (BR-TIM) |
| Response cache (deterministic AI tasks) | `aicache:{task}:{hash}` | 7 days | Classification, normalisation |
| Read-model cache | `home:{profileId}`, `catalogue:{band}:{lang}` | 60 s / 1 h | Invalidated by events |
| Job progress pub/sub | channel `job:{jobId}` | ephemeral | SSE fan-out from the API |
| Celery broker | Celery default keys | — | Separate Redis logical DB; `maxmemory-policy noeviction` on that instance **[R]** |

**Rule:** Redis is never the only copy of anything that matters. Quotas, XP, evidence and consent are persisted in Postgres. If Redis is lost, the cost is temporary slowness, not data loss.

### 9.2 Job queues and workers
| Queue | Concurrency | Examples | Time limit |
|---|---|---|---|
| `interactive` | Highest priority; autoscaled | Journey generation stages, follow-up fallbacks, explain-it-back retries | 60 s soft / 90 s hard |
| `default` | Normal | Embeddings, outbox dispatch, notifications, consent emails, data exports | 5 min |
| `batch` | Low, rate-limited to protect AI quotas | Syllabus pre-generation, verification sweeps, language QA, re-scoring after invalidation | 30 min |
| `scheduled` (Beat) | Single scheduler | Weekly parent reports (Sun 18:00 IST), class reports, mastery decay (nightly), quota reconciliation, retention purges, deletion jobs, cost rollups, inactive-profile notices | per job |

- Tasks are **idempotent** (keys per business action), retried with exponential backoff and jitter, and send failures to a dead-letter list surfaced in the admin console.
- **Transactional outbox:** services write events to `platform.outbox` in the same DB transaction, and a dispatcher task publishes them to Celery. Nothing is lost if the process dies between commit and enqueue.
- Long-running AI work never blocks an HTTP request; the API returns `202` plus a job ID and streams progress over SSE (§3.3).

### 9.3 HTTP and CDN caching
- Static assets: immutable, hashed filenames, `Cache-Control: public, max-age=31536000, immutable` through Cloud CDN.
- Public pages: ISR with revalidation; CDN-cached per locale.
- Authenticated API responses: `Cache-Control: private, no-store` (child data must not sit in shared caches).
- Library journey payloads: `ETag` + `If-None-Match` for cheap revalidation on repeat visits; the service worker stores downloaded journeys for offline use.

---

## 10. Logging, monitoring and observability

### 10.1 Signals
| Signal | Tooling | What is captured |
|---|---|---|
| **Logs** | `structlog` JSON → Cloud Logging | request ID, trace ID, route, status, latency, pseudonymous account/profile IDs, module, event name. **No names, phone numbers, emails, free text or AI content in logs** (PRV-09); a log-scrubbing processor redacts patterns as a safety net |
| **Traces** | OpenTelemetry SDK (FastAPI, SQLAlchemy, httpx, Redis, Celery, Next.js server) → Cloud Trace | End-to-end spans incl. AI calls (model, tokens, cost as span attributes) |
| **Metrics** | OpenTelemetry metrics → Cloud Monitoring | RED metrics per route, queue depth and age, AI latency/error/cost per task, library hit rate, quota denials, moderation blocks, SSE connections |
| **Errors** | Cloud Error Reporting (backend), a minimal first-party browser error endpoint (frontend) | Stack traces with PII scrubbing; source maps uploaded privately |
| **Audit** | `platform.audit_log` (append-only table, write-only role) | Staff data access, consent events, permission changes, deletions, config changes (FR-P3-05) |
| **Product analytics** | First-party `analytics.events` (PRD §10.2), daily rollups; BigQuery export later | Pseudonymous, no free text, minors' events retained ≤ 13 months **[A][L]** |
| **AI quality** | `ai_call` + `validation_result` tables and a dashboard | Schema-valid %, verifier agreement, rejection reasons, cost per journey, by prompt version |

### 10.2 Dashboards and alerts (mapped to NFRs)
| Alert | Threshold | Channel |
|---|---|---|
| API 5xx rate | > 2% for 5 min (NFR-13) | Email + phone push to founder |
| p95 latency, library journey | > 1.5 s for 10 min (NFR-02) | Email |
| Interactive queue age | > 20 s | Email + push |
| AI error rate per task | > 5% for 10 min | Email |
| Daily AI budget | 50% / 80% / 100% (FR-P5-02) | Email; 100% also flips library-only mode automatically |
| P1 safety case unacknowledged | SLA breach (NFR-14) | Push + SMS |
| Database CPU / connections / storage | > 80% | Email |
| Uptime checks (landing, `/api/health`) | 2 consecutive failures | Push |
| Error budget burn (availability 99.5%) | Fast-burn rate | Email |

**Runbooks** (Phase 9) for: AI provider outage, budget exhaustion, a safety incident, a data breach, a database restore, and a bad deploy rollback.

---

## 11. Deployment strategy

### 11.1 Environments
| Env | Purpose | Infra notes |
|---|---|---|
| `local` | Development | `docker compose`: Postgres + pgvector, Redis, api, worker, web; FakeProvider by default, live Gemini optional with a personal quota |
| `staging` | Pre-release testing with synthetic data only (never real child data) | Same Terraform modules, smallest tiers, scale to zero, Cloud SQL shared-core |
| `production` | Pilot and beyond | asia-south1; Cloud SQL with automated backups + point-in-time recovery; min 1 instance for api and web during pilot hours **[A]** |

### 11.2 Pipeline (GitHub Actions)

```mermaid
flowchart LR
  PR[Pull request] --> CI[Lint · typecheck · unit tests · import-linter<br/>OpenAPI diff · bundle budget · eval smoke · SAST · dependency audit]
  CI --> M[Merge to main]
  M --> BLD[Build images: web, api/worker<br/>SBOM · image scan · push to Artifact Registry]
  BLD --> STG[Deploy staging<br/>Alembic migrate job → Cloud Run revisions]
  STG --> E2E[Playwright e2e + smoke on staging]
  E2E --> APP{Manual approval}
  APP --> PRD[Deploy production<br/>migrate job → new revisions at 0% traffic]
  PRD --> CAN[Canary 10% for 15 min · watch alerts]
  CAN -->|healthy| FULL[100% traffic]
  CAN -->|unhealthy| RB[Instant rollback to previous revision]
```

- **Migrations:** Alembic runs as a one-off Cloud Run job before traffic shifts. Migrations follow **expand → migrate → contract** so the previous revision keeps working during rollout and rollback.
- **Rollback:** Cloud Run keeps previous revisions, so traffic can be shifted back in seconds.
- **Feature flags:** a DB-backed flag table read through a cached `flags` service (enable features per band, per school, or per percentage).
- **Infrastructure:** Terraform modules for networking, Cloud SQL, Memorystore, Cloud Run services and jobs, the load balancer with Cloud Armor, IAP, Secret Manager, Artifact Registry, monitoring and alert policies. State in a GCS bucket with versioning.
- **Secrets:** Secret Manager mounted as environment variables at runtime; no secrets in the repo, images or CI logs. Vertex AI uses the **service account identity**, so there's no Gemini API key at all.
- **Backups and DR:** Cloud SQL daily backups (30-day retention) + PITR (7 days); GCS bucket versioning; a quarterly restore drill (SEC-11). RPO ≤ 24 h, RTO ≤ 8 h for the pilot (NFR-07); production HA (regional Cloud SQL) is switched on when paid schools start.
- **Domains and TLS:** Google-managed certificates on the load balancer; `[DOMAIN]` to be chosen (name decision Q-1 pending).

---

## 12. Security architecture

Mapped to PRD SEC-01…14 and PRV-01…10. OWASP ASVS Level 2 is the baseline; OWASP Top 10 for LLM applications covers AI-specific threats.

| Area | Controls |
|---|---|
| **Network** | HTTPS only (TLS 1.2+, HSTS preload); Cloud Armor WAF rules (OWASP CRS, rate-based bans, geo allow-list optional); Cloud Run ingress limited to the load balancer; Cloud SQL/Redis on private IP only; egress to the internet only via Cloud NAT for SMS/email providers |
| **Identity** | Opaque sessions with server-side revocation; Argon2id for passwords/PINs; OTP rate limits and SMS-pumping protection (per-number and per-prefix caps); staff behind IAP + TOTP |
| **Authorisation** | Default-deny policy engine with object-level checks; consent gate in services; audit trail on staff access |
| **Application** | Pydantic validation on all input; output encoding; strict CSP (nonces, no `unsafe-inline`, `frame-ancestors 'none'`); CSRF tokens; secure headers; request size limits; no file uploads in the MVP |
| **AI-specific** | Prompt-injection hygiene, schema-enforced outputs, text-only rendering, allow-listed links, PII stripping before provider calls, minors' moderation fails closed, provider terms excluding training on our data **[L]** |
| **Data** | Encryption at rest (Google-managed keys; Cloud KMS CMEK for the consent and conversation tables **[R]**); field-level encryption for TOTP secrets and any contact details beyond what login needs; pseudonymous IDs in logs, analytics and AI calls; data minimisation (PRV-02) |
| **Secrets & supply chain** | Secret Manager; Workload Identity Federation for CI (no keys); Dependabot + `pip-audit` + `pnpm audit`; CodeQL/Semgrep SAST; container image scanning; SBOM per build; pinned base images |
| **Privacy operations** | Deletion pipeline (account and child deletion → hard delete within 30 days across Postgres, Redis, GCS and analytics; logs age out per retention), data export job (JSON + PDF), retention purges (conversations 90 days, inactive profiles 12 months) **[A][L]**, consent records retained per legal advice |
| **Incident response** | Breach playbook with DPDP notification timelines **[L]**; key rotation procedures; on-call is the founder, so automation and runbooks matter |
| **Assurance** | Threat model (STRIDE) per module in Phase 9; pre-pilot penetration test or structured review (SEC-14); a DPIA-style review of children's data (PRV-07) |

---

## 13. Scalability

### 13.1 Capacity at pilot (NFR-06) **[A]**
2,000 daily active learners, about 200 concurrent at peak (19:00–21:00 IST), about 15 requests/s at peak, and a few hundred AI calls per hour. A single small Cloud SQL instance and two to three Cloud Run instances per service handle this comfortably. **AI rate limits and cost will bind long before infrastructure does.**

### 13.2 How each layer scales
| Layer | Mechanism | When to act |
|---|---|---|
| web, api | Stateless Cloud Run autoscaling (concurrency ~40–80 per instance for async FastAPI) | Automatic |
| workers | Separate worker services per queue; scale on queue depth | Interactive queue age > 10 s |
| Postgres | Vertical scaling first; connection pooling (SQLAlchemy pool sized per instance + Cloud SQL Auth Proxy/connector; **PgBouncer** when instances × pool > ~200 connections); read replica for reporting and analytics | CPU > 60% sustained, or reporting queries affecting OLTP |
| Large tables | Monthly **partitioning** of `evidence`, `attempts`, `analytics.events`, `ai_call`; archive old partitions to GCS/BigQuery | > ~50 M rows |
| Vectors | HNSW index on library embeddings with filtered search; tens of thousands to a few million vectors fit comfortably | Revisit at > ~10 M vectors or p95 > 100 ms |
| Redis | Vertical scaling; separate instances for broker vs cache when the broker needs `noeviction` and the cache needs `allkeys-lru` | Memory > 70% |
| AI | Per-model token-bucket limiter in the gateway; multi-region Vertex endpoints and a fallback provider; more library reuse | Provider 429s, cost per learner rising |
| Static/content | CDN; service-worker caching; pre-rendered catalogue pages | — |

### 13.3 Extraction path (only if needed)
1. `ai_gateway` + `validation` as a separate internal service (independent scaling and deploys for AI-heavy work).
2. `notifications` (bursty weekly reports).
3. `analytics` into BigQuery with streaming ingestion.

The boundaries and outbox events in §4 make these mostly a packaging change.

### 13.4 Multi-region and global (Year 3)
Data stays in India for Indian users. Global expansion would add region-specific deployments (data-residency per market) driven by the same Terraform modules, not one global database.

---

## 14. Cost optimisation

### 14.1 Indicative monthly infrastructure cost at pilot **[A: verify with the GCP pricing calculator before committing; prices vary by region and change]**
| Item | Assumed configuration | Approx. USD / month |
|---|---|---|
| Cloud Run: web + api | min 1 instance each in production hours, scale to N | 25–60 |
| Cloud Run: workers + beat | 1 small always-on worker, others scale on demand | 15–40 |
| Cloud SQL PostgreSQL | 1 vCPU / 3.75 GB, 20–50 GB SSD, backups + PITR, zonal | 50–90 |
| Memorystore Redis | Basic tier, 1 GB | 35–50 |
| Load balancer + Cloud Armor | 1 forwarding rule, basic WAF policy | 25–40 |
| Logging/Monitoring/Trace | Within free allotments with sampling | 0–20 |
| Cloud Storage, Artifact Registry, Secret Manager | Small | 5–10 |
| Staging | Scale to zero, shared-core SQL | 15–30 |
| **Total infrastructure** | | **≈ 170–340** |
| SMS OTP (DLT) | Usage-based | depends on signups **[A]** |
| **AI (separate budget)** | < ₹15 per active learner per month (G4) | e.g. 500 active learners ≈ ₹7,500 (~USD 90) |

### 14.2 Levers
**Infrastructure**
- Scale to zero for staging and non-peak workers; min instances only for production web/api during pilot hours.
- Start Cloud SQL **zonal** and turn on HA when a paying school needs the uptime.
- Committed-use discounts once usage is steady (Year 2).
- Log sampling for high-volume success logs; keep errors and audit at 100%.
- If Memorystore's fixed cost is too high early on, a lean alternative is to run Redis on a small Compute Engine VM in the same VPC (trading cost for operations work) **[R: decide in Phase 8 based on budget Q-18]**.

**AI (the dominant variable cost)**
- Library-first serving, with a target hit rate of ≥ 80% (each reuse costs nothing).
- Staged generation: if stage 1 fails validation, stage 2 never runs.
- Cheapest-model routing per task, upgrading only on validation failure.
- Batch API for pre-generation and verification sweeps; Gemini context caching for follow-ups.
- Hard per-profile allowances, per-task token ceilings and a global daily budget switch.
- Weekly review of "cost per journey" by prompt version; prompt diet (shorter instructions, compact schemas).

---

## 15. Repository layout and engineering workflow

```
Balkadu/                         (monorepo; layout adopted 2026-11-29, D-010)
  docs/                          numbered areas 00–07 (see docs/README.md)
  frontend/                      Next.js app (learner, kids, parent, admin); generated API client in frontend/lib/api
  backend/                       FastAPI modular monolith (+ scheduled jobs); scripts/export_openapi.py
  database/                      SQL-first migrations (database/migrations)
  infra/                         (when needed) terraform/, docker/
  .github/workflows/             ci.yml, deploy.yml, evals.yml
  web/                           superseded prototype, local reference only (git-ignored)
```

- **Contract-first:** `backend/scripts/export_openapi.py` writes `docs/03-architecture/openapi.json` and the API specification; CI runs it with `--check`. The frontend generates its TypeScript types from `openapi.json` and never hand-writes API types.
- **Definition of done** for a feature: tests (unit + integration + an e2e path), a11y check, i18n keys for EN/HI/MR, analytics events, audit/consent checks where relevant, docs updated (keeping documentation in sync is a founder rule).
- **AI-assisted development guardrails:** `CLAUDE.md`/`AGENTS.md` per app describing module boundaries, commands and conventions; import-linter and type checks catch boundary violations that assistants commonly introduce.

---

## 16. Architecture decision records

| ADR | Decision | Status |
|---|---|---|
| ADR-001 | **Modular monolith** (FastAPI) with enforced module boundaries, a schema per module, and an outbox for async events | Confirmed (D-006) |
| ADR-002 | **Google Cloud, asia-south1**: Cloud Run, Cloud SQL, Memorystore, Vertex AI | Confirmed (D-006) **[L: data residency confirmation still needed]** |
| ADR-003 | **In-house auth** (OTP, opaque sessions, Argon2id, IAP + TOTP for staff), not a hosted identity provider | Confirmed (D-006) |
| ADR-004 | **Celery + Redis** for background jobs and scheduling | Confirmed (D-006) |
| ADR-005 | **Same-origin routing** via the HTTPS load balancer (`/api/*` → FastAPI) | Confirmed (D-006) |
| ADR-006 | **Library-first AI with pgvector in Postgres**; no separate vector database | Confirmed (D-006) |
| ADR-007 | **New monorepo**; the `web/` prototype is reference only, with selective porting | Confirmed (D-006) |
| ADR-008 | **OpenTelemetry + Google Cloud Operations** for observability; no third-party trackers in the product | Confirmed (D-006) |
| ADR-009 | **Staged, validated generation** streamed over SSE from a worker (no direct model-to-browser streaming of unvalidated content) | Confirmed (D-006) |

All nine were confirmed on 2026-11-28 (D-006). Increment 1 changed two details: the SQL migration runner replaces Alembic for now, and psycopg 3 replaces asyncpg (see [IMPLEMENTATION_STATUS.md](../07-execution/IMPLEMENTATION_STATUS.md)). The independent review proposes replacing Celery for scheduled jobs (ADR-004, finding F16); that is not yet decided. Full ADR files (context, decision, consequences) can go in `docs/adr/` later.

---

## 17. Risks, open questions and next steps

### 17.1 Architecture risks
| Risk | Mitigation |
|---|---|
| Gemini model or region availability or pricing changes (incl. data processing outside India) **[A][L]** | Provider abstraction + fallback; models in config; evals before switching; confirm Vertex AI data-processing location with counsel |
| A solo founder operating many managed services | Terraform, minimal service count, runbooks, automated alerts, a managed-only stack |
| Staged generation still too slow for the 6 s first-card target | Smaller stage-1 schema, the Flash-Lite tier for stage 1, a warm worker, pre-generation of popular topics |
| Celery + async FastAPI mismatch (sync workers) | Workers use the sync DB driver and service functions written to run in both; or move to an async job library later behind the `tasks.py` seam |
| Memorystore fixed cost at very low usage | VM-hosted Redis alternative (§14.2) |
| Assistant-generated code eroding module boundaries | import-linter, code review checklist, `AGENTS.md` per app |

### 17.2 Open questions
- **Q-12** (Gemini models, prices, Vertex terms and processing region), **Q-18** (monthly AI and infra budget ceiling), **Q-6/Q-7/Q-8** (consent mechanism, school exemption, evidence processing), **Q-10** (WhatsApp in P2 affects `notifications`), **Q-1** (domain name).
- D-005 (visual direction) was confirmed on 2026-11-28.

### 17.3 Next steps
Phases 5 and 6 are done, and Phase 7 was skipped in favour of a generated API contract (D-009). Current progress and next steps are tracked in [IMPLEMENTATION_STATUS.md](../07-execution/IMPLEMENTATION_STATUS.md); the review's P0/P1 fixes come first.
