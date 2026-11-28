# BALKADU · ER Diagrams

Entity-relationship diagrams per area. Column-level truth: [database/migrations](../../database/migrations/). Design rationale: [DATABASE_DESIGN.md](DATABASE_DESIGN.md).


## 1. Identity, family and consent

```mermaid
erDiagram
  ACCOUNTS ||--o{ LEARNER_PROFILES : "owns (owner_account_id)"
  ACCOUNTS ||--o{ GUARDIANSHIPS : "is guardian"
  LEARNER_PROFILES ||--o{ GUARDIANSHIPS : "has guardians"
  ACCOUNTS ||--o{ SESSIONS : "account session"
  LEARNER_PROFILES ||--o{ SESSIONS : "PIN/teen session"
  LEARNER_PROFILES ||--o| LEARNER_CREDENTIALS : "login (9-17)"
  ACCOUNTS ||--o| PARENT_PINS : "child-mode exit PIN"
  ACCOUNTS ||--o{ STAFF_ROLES : "staff"
  CONSENT_NOTICES ||--o{ CONSENT_RECORDS : "shown version"
  LEARNER_PROFILES |o--o{ CONSENT_RECORDS : "subject (SET NULL on erase)"
  ACCOUNTS |o--o{ CONSENT_RECORDS : "parent (SET NULL on erase)"
  LEARNER_PROFILES ||--o| CHILD_CONTROLS : "parent settings"

  ACCOUNTS {
    uuid id PK
    text phone_e164 UK
    citext email UK
    smallint birth_year
    text status
  }
  LEARNER_PROFILES {
    uuid id PK
    uuid owner_account_id FK
    text kind "self | child"
    smallint birth_year
    smallint birth_month
    text current_band
    text access_mode
    text status
  }
  CONSENT_RECORDS {
    uuid id PK
    uuid profile_id FK "nullable"
    bytea subject_ref "HMAC"
    text_array purposes
    date retain_until
    timestamptz withdrawn_at
  }
  SESSIONS {
    uuid id PK
    bytea token_sha256 UK
    uuid account_id FK
    uuid learner_profile_id FK
    uuid active_profile_id FK
    bool child_mode
  }
```

## 2. Content library and knowledge graph

```mermaid
erDiagram
  SUBJECTS ||--o{ NODES : "subject_code"
  NODES ||--o{ NODE_EDGES : "from_node"
  NODES ||--o{ NODE_EDGES : "to_node"
  NODES ||--o{ NODE_BOARD_TAGS : "curriculum mapping"
  BOARDS ||--o{ NODE_BOARD_TAGS : ""
  NODES ||--o{ JOURNEYS : "topic or skill"
  JOURNEYS ||--|{ JOURNEY_VERSIONS : "immutable versions"
  JOURNEY_VERSIONS ||--|{ ITEMS : "activity items"
  NODES |o--o{ ITEMS : "skill (kind = skill)"
  JOURNEY_VERSIONS ||--o{ REVIEW_TASKS : "human review"
  JOURNEY_VERSIONS ||--o{ VALIDATION_RESULTS : "automated checks"

  NODES {
    uuid id PK
    text kind "subject|chapter|skill|topic"
    text code UK
    jsonb title "i18n"
    vector embedding "768"
  }
  NODE_EDGES {
    uuid from_node PK
    uuid to_node PK
    text relation PK "part_of|prerequisite|related"
    real weight
  }
  JOURNEYS {
    uuid id PK
    text language
    text age_band
    smallint difficulty
    text source
    text status
    vector embedding
  }
  ITEMS {
    uuid id PK
    text activity_type
    jsonb answer_key
    text key_status "verified|unverified|rejected"
  }
```

## 3. Learning activity, assessment history and intelligence

```mermaid
erDiagram
  LEARNER_PROFILES ||--o{ JOURNEY_SESSIONS : ""
  JOURNEYS ||--o{ JOURNEY_SESSIONS : ""
  JOURNEY_SESSIONS ||--o{ FOLLOWUPS : "scoped Q&A"
  JOURNEY_SESSIONS ||--o{ ATTEMPTS : ""
  ITEMS ||--o{ ATTEMPTS : ""
  ATTEMPTS ||--o| GRADINGS : "explain-it-back"
  ATTEMPTS ||--o{ EVIDENCE : "mastery-eligible"
  NODES ||--o{ EVIDENCE : "skill"
  LEARNER_PROFILES ||--o{ MASTERY : ""
  NODES ||--o{ MASTERY : "skill"
  LEARNER_PROFILES ||--o{ MASTERY_TRANSITIONS : ""
  LEARNER_PROFILES ||--o{ EXPLORED_TOPICS : ""
  LEARNER_PROFILES ||--o{ DIAGNOSTICS : "pre/post"
  LEARNER_PROFILES ||--o{ GENERATION_JOBS : ""

  ATTEMPTS {
    uuid id PK
    timestamptz created_at PK "partition key"
    uuid item_id FK
    bool is_correct
    text key_status_at_attempt
    bool counts_for_mastery
    int content_version
  }
  EVIDENCE {
    uuid id PK
    timestamptz recorded_at PK "partition key"
    uuid skill_id FK
    date evidence_date "IST"
    bool correct
    numeric weight
  }
  MASTERY {
    uuid profile_id PK
    uuid skill_id PK
    numeric score "0-100"
    text state
    smallint distinct_days
    jsonb params "model state"
  }
```

## 4. Rewards

```mermaid
erDiagram
  LEARNER_PROFILES ||--|| PROFILE_REWARDS : "balance (derived)"
  LEARNER_PROFILES ||--o{ XP_LEDGER : "immutable entries"
  XP_LEDGER |o--o| XP_LEDGER : "correction reverses"
  BADGES ||--o{ PROFILE_BADGES : ""
  LEARNER_PROFILES ||--o{ PROFILE_BADGES : ""
  LEARNER_PROFILES ||--o{ WEEKLY_GOALS : ""
  LEARNER_PROFILES ||--o| STREAKS : "optional"
  XP_LEDGER {
    uuid id PK
    int amount
    text reason
    uuid source_id "idempotent per reason"
    date ist_date
    uuid reverses_id FK
  }
```

## 5. Schools (tenant-scoped)

```mermaid
erDiagram
  SCHOOLS ||--o{ SCHOOL_STAFF : ""
  ACCOUNTS ||--o{ SCHOOL_STAFF : "teacher/admin"
  SCHOOLS ||--o{ CLASSES : ""
  CLASSES ||--o{ CLASS_TEACHERS : ""
  CLASSES ||--o{ CLASS_CODES : ""
  CLASSES ||--o{ CLASS_MEMBERSHIPS : ""
  LEARNER_PROFILES ||--o{ CLASS_MEMBERSHIPS : "via parent consent"
  CONSENT_RECORDS ||--o{ CLASS_MEMBERSHIPS : "school_sharing"
  CLASSES ||--o{ ASSIGNMENTS : "P2"
  JOURNEYS ||--o{ ASSIGNMENTS : ""
  CLASS_MEMBERSHIPS {
    uuid class_id PK
    uuid profile_id PK
    uuid school_id "tenant key (RLS)"
    uuid consent_record_id FK
    text roster_name "first name + initial"
  }
```

## 6. Safety, AI usage, metering, analytics

```mermaid
erDiagram
  LEARNER_PROFILES ||--o{ MODERATION_EVENTS : ""
  LEARNER_PROFILES |o--o{ SAFETY_CASES : "SET NULL on erase"
  ACCOUNTS |o--o{ SAFETY_CASES : "reporter / assignee"
  MODEL_PRICES ||..o{ AI_CALLS : "priced by (no FK)"
  PROMPT_VERSIONS ||..o{ AI_CALLS : "task+version (no FK)"
  AI_CALLS ||..o{ DAILY_AI_COST : "rolled up nightly"
  LEARNER_PROFILES ||--o{ DAILY_USAGE : "quotas, time"
  AI_CALLS {
    uuid id PK
    timestamptz created_at PK
    text task
    text model
    uuid profile_id "pseudonymous, no FK"
    int tokens_input
    int tokens_output
    numeric cost_usd
    numeric cost_inr "generated"
  }
  ANALYTICS_EVENTS {
    uuid id PK
    timestamptz received_at PK
    text event_name
    uuid profile_id "no FK"
    jsonb props
  }
```

