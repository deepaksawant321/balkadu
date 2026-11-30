# BALKADU · PostgreSQL Database Design

| Field | Value |
|---|---|
| Version | 0.1 (draft for founder review) |
| Date | 2026-11-28 |
| Phase | 5: Database schema and ER diagrams |
| Migrations | [`database/migrations/`](../../database/migrations) (0001–0012 + dev reset) |
| Inputs | [PRODUCT_REQUIREMENTS.md](../01-product/PRODUCT_REQUIREMENTS.md), [SYSTEM_ARCHITECTURE.md](../03-architecture/SYSTEM_ARCHITECTURE.md) (ADR-001 module schemas, ADR-006 pgvector) |
| Target | PostgreSQL 16+ (Cloud SQL), pgvector 0.7+, `citext`, `pg_trgm` (no `pgcrypto`: UUIDv7 uses core `gen_random_uuid()`) |
| Status | All migrations execute successfully (PGlite, 2026-11-28) and are exercised by the API test suite; trigger-raising paths still need a real PostgreSQL run in CI (see `docs/07-execution/IMPLEMENTATION_STATUS.md`) |

**Legend:** **[A]** assumption · **[L]** needs legal confirmation · **[R]** recommendation

---

## Contents
- [1. Design principles](#1-design-principles)
- [2. Conventions](#2-conventions)
- [3. Schema map](#3-schema-map)
- [4. ER diagrams](#4-er-diagrams)
- [5. Table catalogue](#5-table-catalogue)
- [6. Key design decisions](#6-key-design-decisions)
- [7. Indexing and query patterns](#7-indexing-and-query-patterns)
- [8. Partitioning and growth](#8-partitioning-and-growth)
- [9. School multi-tenancy (RLS)](#9-school-multi-tenancy-rls)
- [10. Data retention and deletion](#10-data-retention-and-deletion)
- [11. Roles and privileges](#11-roles-and-privileges)
- [12. Migration process](#12-migration-process)
- [13. Open questions and next steps](#13-open-questions-and-next-steps)

## 1. Design principles
1. **The learner profile is the root of a child's data.** Deleting `family.learner_profiles` cascades through every module, which makes erasure (DPDP, BR-PRV-3) one reliable operation instead of a checklist.
2. **Records that must outlive the subject** (consent evidence, safety cases under hold, the AI cost ledger, the audit log) keep **pseudonymous references** and have their foreign keys set to `NULL` on deletion.
3. **The database enforces the rules that protect children and trust:** consent append-only, verified-key-only scoring, the 5–8 reviewed-content rule, XP ledger immutability, the daily XP cap, acyclic prerequisites, school tenant isolation.
4. **Each module owns a schema** (ADR-001). Cross-schema foreign keys are allowed for integrity, but application code only touches another module's tables through that module's service.
5. **Append-only history, derived state:** attempts, evidence and the XP ledger are history; mastery and XP totals are recomputable projections.
6. **No free text where it isn't needed.** Learner free text exists only in `studio.followups` and `studio.generation_jobs`, both with short retention. Analytics, logs and AI billing never hold it.

## 2. Conventions
| Topic | Convention | Why |
|---|---|---|
| Primary keys | `uuid` **v7** (time-ordered), default `platform.uuid_generate_v7()`; the API may generate v7 client-side for offline attempts | Globally unique (safe for offline/sync and future sharding), not guessable like serial IDs, and time-ordered so B-tree inserts stay local (avoids v4 index bloat). PG 18's built-in `uuidv7()` can replace the function later |
| Natural keys | Reference tables use readable `text` codes (`content.subjects.code = 'maths'`, `rewards.badges.code`) | Stable and self-describing in JSON and logs |
| Enumerations | `text` + `CHECK (… IN (…))` instead of PostgreSQL `ENUM` types | Adding a value is a cheap constraint swap; enum value removal/reordering is painful |
| Time | `timestamptz` everywhere (stored UTC); IST business dates as explicit `date` columns (`ist_date`, `evidence_date`, `usage_date`) | Quotas, goals and XP caps reset at IST midnight (BR-AI-2); explicit dates avoid timezone bugs in queries |
| Shared domains | `platform.lang_code` (en/hi/mr), `platform.age_band`, `platform.i18n_text` (jsonb object with required `en`) | One definition of the valid values |
| JSONB | Only for **documents whose shape is versioned by the application** (journey content, item prompts/keys, rubrics, feedback, model params, i18n labels, analytics props). Every JSONB column has a `jsonb_typeof` check; nothing we filter or join on is hidden in JSONB | Flexible content without losing relational integrity where it matters |
| Naming | `snake_case`; plural table names; `<table>_<cols>_idx` for indexes; FKs named `<thing>_id` | Predictable for humans and AI assistants |
| Soft delete | **Not used** for personal data (hard delete + cascade). Content uses status (`unpublished`, `retired`) because history must keep pointing at it | Erasure must really erase; content versions must stay referable |
| `updated_at` | Trigger `platform.set_updated_at()` on mutable tables | Consistent |

## 3. Schema map
| Schema | Module | Main tables |
|---|---|---|
| `platform` | Shared kernel | `audit_log`*, `outbox`, `idempotency_keys`, `feature_flags`, `config`, `deletion_requests` |
| `identity` | Identity | `accounts`, `sessions`, `learner_credentials`, `parent_pins`, `staff_roles`, `staff_mfa` |
| `family` | Family & consent | `learner_profiles`, `guardianships`, `consent_notices`, `consent_records` |
| `controls` | Parent controls | `child_controls` |
| `content` | Content library & knowledge graph | `subjects`, `boards`, `nodes`, `node_edges`, `node_board_tags`, `journeys`, `journey_versions`, `items`, `review_tasks` |
| `validation` | Validation | `results` |
| `studio` | Learning Studio | `journey_sessions`, `generation_jobs`, `followups` |
| `activities` | Activities | `attempts`*, `gradings` |
| `intelligence` | Learning intelligence | `evidence`*, `mastery`, `mastery_transitions`, `explored_topics`, `diagnostics` |
| `rewards` | Rewards | `xp_ledger`, `profile_rewards`, `badges`, `profile_badges`, `weekly_goals`, `streaks` |
| `schools` | Schools (RLS) | `schools`, `school_staff`, `classes`, `class_teachers`, `class_codes`, `class_memberships`, `assignments` (P2) |
| `safety` | Safety | `moderation_events`, `cases` |
| `notifications` | Notifications | `preferences`, `messages` |
| `metering` | Quotas & cost | `daily_usage`, `budgets`, `daily_ai_cost`, `daily_kpis` |
| `ai` | AI gateway | `model_prices`, `prompt_versions`, `calls`* |
| `analytics` | Product analytics | `events`* |

\* partitioned monthly.

## 4. ER diagrams

Moved to [ER_DIAGRAM.md](ER_DIAGRAM.md).

## 5. Table catalogue
The SQL files are the source of truth for columns and constraints. This catalogue explains purpose and the non-obvious rules.

| Table | Purpose | Notable constraints / behaviour |
|---|---|---|
| `identity.accounts` | Adults and staff (children never have accounts) | Phone (+91 mobile pattern) or email required; age-gate `birth_year`; status |
| `identity.sessions` | Opaque-token sessions (hash only) | Exactly one principal (account **or** PIN/teen profile); child mode requires an account session; revocation reasons |
| `identity.learner_credentials` | PIN (9–12) and password (13–17) logins | System-style usernames (`^[A-Za-z][A-Za-z0-9]{5,23}$`), Argon2id hashes, lockout fields |
| `family.learner_profiles` | Every learner (adult self-profile or child) | One `self` profile per account; band/kind/access-mode consistency checks; max 6 children (trigger); `current_band` maintained from birth year/month |
| `family.guardianships` | Guardians per child (MVP 1, P2 many) | One primary guardian |
| `family.consent_records` | Verifiable parental consent evidence | **Append-only trigger**; purposes from a fixed list; survives erasure via SET NULL + HMAC refs; deletable only after `retain_until` |
| `controls.child_controls` | Parent settings per child | Ranges per PRD; band caps enforced in the API (`family.policy.validate_controls`, the only source of caps) |
| `content.nodes` / `node_edges` | Knowledge graph | Kinds subject/chapter/skill/topic; one tree parent; **cycle-prevention trigger** for prerequisite and part_of |
| `content.journeys` / `journey_versions` | Library journeys and immutable versions | Under-13 bands (5–8, 9–12) can only publish `library_reviewed` (CHECKs, D-012); step array of 3–7; current version FK (deferrable) |
| `content.items` | Activity items + answer keys | Verified keys need a method + timestamp; flashcards never verified; explain-back needs a rubric; skill FK checked to be a `skill` node |
| `content.review_tasks` | Human review queue | One open task per version |
| `validation.results` | Automated validation outcomes per check | Linked to version/item |
| `studio.journey_sessions` | Progress through a journey (resume) | One in-progress session per learner + journey |
| `studio.generation_jobs` | Library-miss generation jobs | Holds learner free text → 90-day retention |
| `studio.followups` | Journey-scoped Q&A | Only answered questions consume allowance (BR-AI-3 as a CHECK) |
| `activities.attempts` | Assessment history (partitioned) | `counts_for_mastery` only if the key was verified at attempt time (BR-CNT-3 as a CHECK); `content_version` for recomputation |
| `activities.gradings` | Explain-it-back AI grading | Confidence and `counted` flag |
| `intelligence.evidence` | Mastery evidence (partitioned) | IST `evidence_date` supports the "≥ 2 days" rule; invalidation flag |
| `intelligence.mastery` | Current mastery projection | State/score consistency CHECKs mirror FR-M4-05 |
| `intelligence.mastery_transitions` | State change history | Feeds reports, badges, analytics |
| `intelligence.explored_topics` / `diagnostics` | Open exploration; pre/post tests | One pre and one post per learner + node |
| `rewards.xp_ledger` | Immutable XP entries | Idempotent per reason+source; corrections reverse entries; **daily cap and balance via trigger**; no UPDATE |
| `rewards.profile_rewards` | XP total, level, level floor | Maintained by the ledger trigger |
| `rewards.badges` / `profile_badges` / `weekly_goals` / `streaks` | Motivation features | Week starts Monday; badge bands |
| `schools.*` | Pilot classes, codes, memberships, P2 assignments | Composite FKs keep `school_id` consistent; **RLS**; roster name only |
| `safety.moderation_events` | Moderation decisions (no text) | 180-day retention unless tied to an open/held case |
| `safety.cases` | Reports and classifier cases | SLA due time; legal hold; survives erasure via SET NULL |
| `notifications.*` | Preferences and send log (no bodies) | 180-day log retention |
| `metering.daily_usage` | Per-profile daily counters (reconciled from Redis) | Feeds limits, parent dashboard time charts |
| `metering.budgets` / `daily_ai_cost` / `daily_kpis` | Budgets and cost KPIs | Budget action `library_only` (BR-AI-4) |
| `ai.model_prices` / `prompt_versions` / `calls` | Price book, prompt registry, call ledger | Historical prices; one active prompt version per task; `cost_inr` generated from USD × FX |
| `analytics.events` | First-party events (partitioned by receive time) | Props < 4 KB, no FK, 13-month retention |
| `platform.*` | Audit, outbox, idempotency, flags, config, deletion requests | Audit is append-only for the app role |

## 6. Key design decisions

### 6.1 UUID strategy
**UUIDv7 everywhere** for entity keys. Benefits: no central sequence (offline-created attempts and future sharding are safe); IDs reveal nothing sequential to users; time-ordering keeps index inserts at the right edge of the B-tree like `bigserial`, avoiding the page splits of random v4. The timestamp inside a v7 ID is coarse creation time. This is acceptable because IDs are never shown to other users, and all child-facing URLs are behind authentication. Partitioned tables use composite primary keys `(id, <partition time>)` because PostgreSQL requires the partition key in unique constraints.

### 6.2 JSONB usage
| JSONB column | Why JSONB | Guardrails |
|---|---|---|
| `content.journey_versions.content` | The journey step document varies by step type and evolves with prompt/schema versions | `schema_version` column; API validates with the Pydantic schema; CHECK on step-array length |
| `content.items.prompt / answer_key / hints / explanation / rubric` | Activity-type-specific shapes (MCQ options vs matching pairs vs numeric tolerance) | `activity_type` discriminator; type checks; scoring code owns the schema |
| `*.title / name / description` (`platform.i18n_text`) | Labels in EN/HI/MR without join tables | Domain requires an `en` key |
| `intelligence.mastery.params` | Model-specific state (Elo rating, BKT probabilities) | `model_version` column; recomputable |
| `activities.gradings.feedback`, `validation.results.details`, `ai.prompt_versions.eval_summary` | Diagnostic documents | Object type checks |
| `analytics.events.props` | Event-specific properties | 4 KB limit; no free text by policy |

Anything used for filtering, joining, permissions or uniqueness is a real column.

### 6.3 Learning intelligence model
- **Evidence is the ledger, mastery is the projection.** Each scored, verified attempt produces evidence (weight lowered for hints and rapid guesses). The mastery service recomputes `score`, `state`, `distinct_days` and `params` incrementally on each evidence event, and fully from evidence when items are invalidated or the model version changes.
- **Spaced-evidence rule in data:** `state = 'mastered'` requires `score ≥ 80` and `distinct_days ≥ 2` (CHECK constraint), so a single lucky session can't mark mastery.
- **Fading:** a nightly job moves `mastered` rows whose `last_evidence_at` is older than 21 days and whose decayed estimate is below 80 to `fading` (partial index `mastery_fading_candidates_idx`).
- **Language-independent mastery:** evidence is keyed by skill, not by journey language.
- **Purpose limitation [L][Q-8]:** these tables serve the learner, parent and teacher reports, and de-identified aggregate quality analysis only.

### 6.4 Skill and knowledge graph
- One `nodes` table with kinds, and one `node_edges` table with typed relations: `part_of` (the curriculum tree: skill → chapter → subject), `prerequisite` (a DAG used for "next skill" recommendations), `related` (curiosity links).
- **Integrity:** the self-loop CHECK, one tree parent per node (partial unique index), and a **cycle-prevention trigger** (recursive CTE) for `prerequisite` and `part_of`.
- **Kind-checked foreign keys:** tables that must point at a skill carry a generated column `skill_kind = 'skill'` and a composite FK to `nodes(id, kind)`. The database itself guarantees mastery and items never point at a chapter or topic.
- **Board mapping** (`node_board_tags`) maps one skill to CBSE and Maharashtra SSC chapters and classes, so one skill graph serves both boards.
- **Semantic layer:** node and journey embeddings (768-d, cosine) for "learn anything" matching. A Postgres graph is enough for thousands of skills; a graph database isn't justified.

Example: all unmastered skills whose prerequisites are mastered (rule 4 of FR-M4-06):
```sql
SELECT s.id, s.code
FROM content.nodes s
WHERE s.kind = 'skill' AND s.status = 'active' AND s.subject_code = 'maths'
  AND NOT EXISTS (SELECT 1 FROM intelligence.mastery m
                  WHERE m.profile_id = $1 AND m.skill_id = s.id AND m.state = 'mastered')
  AND NOT EXISTS (
    SELECT 1 FROM content.node_edges e
    LEFT JOIN intelligence.mastery pm ON pm.profile_id = $1 AND pm.skill_id = e.from_node
    WHERE e.to_node = s.id AND e.relation = 'prerequisite'
      AND COALESCE(pm.state, 'not_started') NOT IN ('mastered','fading'));
```

### 6.5 XP and reward ledger
- **Ledger, not counter:** every XP change is an immutable row with `reason`, `source_type` and `source_id`. A unique index on `(profile_id, reason, source_id)` makes awards **idempotent** (retries and offline syncs can't double-award).
- **Corrections** (e.g. an item later found wrong) are new negative rows that `reverse` the original (one reversal per entry). History stays auditable, and the API can hide negative movements from children while keeping the **level floor** (`level_floor` never decreases).
- **Daily cap (BR-RWD-2)** and the balance are maintained by a `BEFORE INSERT` trigger. The API locks `profile_rewards` `FOR UPDATE` before inserting, which serialises a profile's awards and makes the cap race-free.
- **Level curve** in SQL (`rewards.level_for_xp`): reaching level L takes 50·L·(L−1) XP in total, so each level needs 100 × (L−1) more.

### 6.6 Parent–child relationships and consent
- **Children are profiles, not accounts.** `learner_profiles.owner_account_id` is the primary responsible adult; `guardianships` lists all guardians (multiple guardians in P2 without a schema change).
- **Access modes** are constrained by band: 5–8 child mode only; 9–12 child mode or PIN; 13–17 child mode or teen login.
- **Consent** is purpose-scoped (`learning_service`, `parent_reports`, `school_sharing` with a class `scope_ref`, `aggregate_improvement`). `family.has_active_consent()` supports the service-layer gate. Records are append-only by trigger. Withdrawal is a timestamp; changes create a superseding record.
- **18th birthday** handling (BR-ACC-5) converts the profile through an application workflow. Unclaimed profiles are erased via `deletion_requests` (reason `turned_18_unclaimed`).

### 6.7 AI usage and billing records
- `ai.calls` is the **cost record of truth** per model call: task, prompt version, provider, model, mode (online/batch/stream), tokens (incl. cached), latency, outcome, USD cost and the FX rate used. **INR cost is a generated column**, so it can't drift from its inputs.
- `ai.model_prices` keeps **price history** with effective dates, so recomputing old costs after a repricing stays correct (Gemini prices change between model generations).
- No prompts or outputs are stored in `ai.calls` (generated content lives in `content.journey_versions`; learner text only in short-retention studio tables).
- Rollups (`metering.daily_ai_cost`, `daily_kpis`) keep cost history after raw call partitions are dropped (24 months) and power the "AI cost per active learner" KPI.
- **Family and school billing (P2)** will add a `billing` schema (`orders`, `payments`, `entitlements`, `school_invoices`), with no card data stored, payment-provider references only, and purchases always made by an adult account (BR-AI-5). It's out of this migration set deliberately.

## 7. Indexing and query patterns
| Query (hot path) | Index |
|---|---|
| Session lookup on every request | `sessions.token_sha256` unique (+ Redis cache) |
| Library-first match (FR-M2-03) | Partial **HNSW** `journeys_embedding_hnsw_idx` on published journeys; then filter by band/language/difficulty |
| Catalogue by node/band/language | `journeys_catalogue_idx` (partial, published) |
| Learner home: continue + recent | `journey_sessions_one_open_idx`, `journey_sessions_recent_idx` |
| Mastery for a learner | PK `(profile_id, skill_id)` + `mastery_profile_state_idx` |
| Evidence for recompute | `evidence_profile_skill_idx (profile_id, skill_id, occurred_at DESC)` |
| Parent dashboard time chart | PK `daily_usage (profile_id, usage_date)` |
| XP cap check | `xp_ledger_profile_day_idx (profile_id, ist_date)` |
| Review / safety queues | Partial indexes on open statuses ordered by priority/SLA |
| Outbox dispatcher | Partial `outbox_unpublished_idx` |
| Catalogue fuzzy search | GIN trigram on `nodes.title->>'en'` |

Library-first query shape (pgvector ≥ 0.8 iterative scans recommended for filtered HNSW):
```sql
SET LOCAL hnsw.ef_search = 80;
SELECT id, 1 - (embedding <=> $1) AS similarity
FROM content.journeys
WHERE status = 'published' AND embedding IS NOT NULL
  AND age_band = $2 AND language = $3 AND difficulty BETWEEN $4 AND $5
ORDER BY embedding <=> $1
LIMIT 5;
-- serve the top row if similarity ≥ config 'library.similarity_threshold'
```
**[R]** If filtered recall is poor at scale, add partial HNSW indexes per `(age_band, language)` (12 combinations) or enable `hnsw.iterative_scan`.

## 8. Partitioning and growth
| Table | Partition key | Estimate at pilot **[A]** | Year-3 estimate **[A]** | Retention |
|---|---|---|---|---|
| `activities.attempts` | `created_at` monthly | ~0.5 M rows/month | 40–80 M rows/month | Kept while the profile exists; archive partitions older than 24 months to cold storage **[R]** |
| `intelligence.evidence` | `recorded_at` monthly | ~0.4 M/month | 30–60 M/month | As attempts |
| `ai.calls` | `created_at` monthly | ~50 k/month | ~5 M/month | 24 months (rollups kept) |
| `analytics.events` | `received_at` monthly | ~2 M/month | 100 M+/month | 13 months |
| `platform.audit_log` | `occurred_at` monthly | small | ~1 M/month | 36 months **[L]** |

- Partitions are created by `platform.ensure_monthly_partitions()` (3 months ahead) at deploy time and nightly, and dropped by `platform.drop_partitions_older_than()`. No `pg_partman` dependency.
- **Server-time partition keys:** offline syncs carry client times (`answered_at`, `occurred_at`) as ordinary columns, so late events never hit a missing partition.
- Everything else stays unpartitioned; it's bounded by the number of learners or by content.

## 9. School multi-tenancy (RLS)
- **Model:** a shared schema with a `school_id` tenant key on every school-owned row. **Composite foreign keys** (`(class_id, school_id) → classes(id, school_id)`) make it impossible for a membership, code, teacher link or assignment to point at a class in a different school.
- **Row-level security** is enabled on all `schools.*` tables. Policies allow a row when `platform.is_system_context()` or the row's `school_id` is in `platform.current_school_ids()`. These are read from per-transaction settings the API sets after authenticating a teacher:
  ```sql
  BEGIN;
  SET LOCAL app.account_id = '…';
  SET LOCAL app.school_ids = '…,…';   -- from schools.school_staff for this teacher
  SELECT … FROM schools.class_memberships WHERE class_id = $1;  -- RLS-filtered
  COMMIT;
  ```
  With nothing set, the policies return **no rows** (default deny).
- **Learners are not tenant-owned.** Families own profiles; a school sees a learner only through `class_memberships`, which requires a `school_sharing` consent record. Teachers' reads of learning data go through reporting services that select only first name + initial, mastery and completion (BR-SCH-2), never `studio.followups` or safety data.
- **Trusted flows** (class-code join by a parent, admin console, report jobs) use `SET LOCAL app.system = 'on'` inside the service that has already authorised the action.
- **Scaling path:** if a large chain or a government programme needs it, a tenant can move to its own database with the same schema. Composite tenant keys make that extraction mechanical.

## 10. Data retention and deletion

### 10.1 Retention schedule (implemented in `platform.run_retention()`; all periods [A][L])
| Data | Retention | Mechanism |
|---|---|---|
| Minors' follow-up Q&A | 90 days (parents can delete sooner) | Nightly delete |
| Generation jobs (learner free text) | 90 days | Nightly delete |
| Moderation events | 180 days, unless tied to an open or held case | Nightly delete |
| Safety cases | Until `retain_until` after closure; indefinitely under `legal_hold` | Nightly delete |
| Consent records | Until `retain_until` (legal period), even after erasure | Nightly delete of erased subjects only |
| Notification log | 180 days | Nightly delete |
| Sessions | 30 days after expiry/revocation | Nightly delete |
| Idempotency keys / outbox | 48 h / 7 days after publish | Nightly delete |
| Analytics events | 13 months | Partition drop |
| AI call ledger | 24 months (daily rollups kept) | Partition drop |
| Audit log | 36 months | Partition drop |
| Pending-consent child profiles | 7 days | Immediate erasure |
| Inactive child profiles | 12 months inactive → 30-day notice → erasure | `deletion_requests` (reason `inactivity`) |
| Learning history (attempts, evidence, mastery, XP) | While the profile exists | Erased with the profile |

### 10.2 Erasure flow

```mermaid
sequenceDiagram
  participant P as Parent / adult
  participant API as API (family service)
  participant DB as PostgreSQL
  participant J as Nightly job
  P->>API: Delete profile / account / withdraw consent
  API->>DB: lock profile, revoke sessions, INSERT deletion_requests (grace 7 days)
  API-->>P: Confirmation with deletion date
  Note over P,API: Within grace: cancel → status 'cancelled'
  J->>DB: SELECT platform.process_due_deletions()
  DB->>DB: erase_profile(): null ai.calls refs, delete analytics + idempotency rows
  DB->>DB: DELETE learner_profiles → cascade across all modules
  DB->>DB: consent_records / safety.cases FKs SET NULL (HMAC refs remain)
  DB->>DB: audit_log 'profile.erased' (pseudonymous)
  J->>J: purge Redis keys + GCS exports for the subject (app side)
```

- **Consent withdrawal** locks the profile immediately (`status = 'pending_deletion'`; the consent gate then blocks all processing) and schedules erasure. Grace period: 7 days **[A]**. Personal data is gone within 30 days (BR-PRV-3).
- **Account erasure** refuses while child profiles exist (MVP rule). It erases the self-profile and then the account.
- **Outside Postgres:** the job also deletes Redis keys (`quota:*`, `time:*`, session cache) and any GCS export files. Backups age out under the 30-day backup retention, which is documented in the privacy notice **[L]**.

## 11. Roles and privileges
| Role | Used by | Privileges |
|---|---|---|
| `balkadu_owner` | Migrations only (CI job) | Owns all objects; not used by the running app |
| `balkadu_app` | API + workers | DML on module tables, **minus**: no UPDATE/DELETE on `audit_log`, `xp_ledger`, `ai.calls`; no DELETE on `consent_records`, `attempts`, `evidence`, `learner_profiles`, `accounts` (erasure only via `SECURITY DEFINER` functions); subject to RLS on `schools.*` |
| `balkadu_readonly` | Read replica / analytics | SELECT everywhere **except** learner free text (`studio.followups`, `generation_jobs`); subject to RLS |
| `balkadu_audit_writer` | Audit insertion path | INSERT on `platform.audit_log` |

Login users (Cloud SQL IAM users or password users) are granted these group roles out of band; no credentials live in migrations. Note: privileges revoked on a partitioned parent don't propagate to partitions accessed by name; the app always queries parents **[R: lint for direct partition access]**.

## 12. Migration process
| File | Contents |
|---|---|
| `0001_platform.sql` | Extensions, roles, schemas, UUIDv7, helpers (RLS context, IST date), partition management, audit log, outbox, idempotency, flags, config, deletion requests |
| `0002_identity_family.sql` | Domains, age-band functions, accounts, staff, PINs, profiles (+ child limit), guardianships, consent notices/records (+ append-only guard), credentials, sessions |
| `0003_controls_content.sql` | Child controls, subjects/boards, knowledge graph (+ cycle guard), board tags, journeys/versions, items, review tasks, validation results |
| `0004_studio_activities.sql` | Journey sessions, generation jobs, follow-ups, attempts (partitioned), gradings |
| `0005_intelligence_rewards.sql` | Evidence (partitioned), mastery, transitions, explored topics, diagnostics, XP ledger (+ cap/balance trigger), badges, goals, streaks |
| `0006_schools.sql` | Schools, staff, classes, teachers, codes, memberships, assignments, RLS policies |
| `0007_safety_notifications.sql` | Moderation events, safety cases, notification preferences and log |
| `0008_metering_ai_analytics.sql` | Model prices, prompt versions, AI calls (partitioned), daily usage, budgets, cost rollups, KPIs, analytics events (partitioned) |
| `0009_retention_deletion_grants.sql` | `erase_profile`, `erase_account`, `process_due_deletions`, `run_retention`, privileges |
| `0010_reference_data.sql` | Boards, subjects, root nodes, badge catalogue, default config, default budgets |
| `0011_enrolled_devices.sql` | `identity.enrolled_devices`: parent-approved devices for child PIN login (review F3, D-011) |
| `0012_under13_reviewed_content.sql` | Under-13 reviewed-only CHECK, no generation jobs or follow-ups for under-13s, 9–12 quotas to 0, `content.queue_review_samples()`, `content.quality_sample_stats` (review F5, D-012) |
| `0013_policy_single_source.sql` | Removes the `quota.*` and `time.default_minutes.*` config rows; band defaults, caps and quotas live only in `family/policy.py` (review F11) |
| `0014_versioned_ref_keys.sql` | `ref_key_version` on `family.consent_records` (append-only guard updated) and `safety.cases` (review F9) |
| `0015_generation_job_context.sql` | `node_id`, `difficulty`, `guided` on `studio.generation_jobs`; one open job per learner |
| `9999_dev_reset.sql` | Development-only reset (guarded by database name) |

- In Phase 8 each file becomes an **Alembic revision** that executes the SQL (`op.execute(open(...).read())`). Later changes are written as new Alembic revisions. SQL-first keeps the schema reviewable and lets SQLAlchemy models mirror it rather than generate it.
- **Forward-only in production** with expand → migrate → contract (architecture §11). The dev reset script exists for local and test databases only.
- **CI checks [R]:** apply all migrations to an empty Postgres + pgvector container; run schema tests (consent guard, XP cap, cycle trigger, RLS default-deny, erasure cascade); compare SQLAlchemy metadata with the database to catch drift.

## 13. Open questions and next steps
**Open questions**
- **[L] Retention periods** (consent evidence, safety cases, conversations, audit log, backups) need counsel's confirmation (Q-6/Q-8).
- **[L] HMAC subject references:** confirm that pseudonymous references retained after erasure are acceptable under DPDP.
- **Q-9** (APAAR/school IDs): no column added; easy to add to `learner_profiles` if approved.
- **[A]** The embedding dimension (768) depends on the Phase 6 choice of embedding model.
- Billing schema for Family Plus and schools is deferred to P2 (§6.7).

**Next steps**
1. Founder review of this design (logged as D-007, Proposed).
2. **First Phase 8 task:** run all migrations on a disposable Postgres 16 + pgvector database and add the schema tests listed in §12. Until then the SQL is unexecuted.
3. Phase 6 (AI Learning Engine spec) will finalise the JSON schemas stored in `journey_versions.content` and `items.*`.
4. Phase 7 (API design) maps services and endpoints onto these tables.
