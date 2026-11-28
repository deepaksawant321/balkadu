-- =============================================================================
-- BALKADU · Migration 0003 · Parent controls, content library, skill &
--                            knowledge graph, validation results
-- =============================================================================

BEGIN;

-- =============================================================================
-- CONTROLS (per-child parent settings, FR-M7-01)
-- =============================================================================
CREATE TABLE controls.child_controls (
  profile_id             uuid        PRIMARY KEY REFERENCES family.learner_profiles(id) ON DELETE CASCADE,
  daily_time_limit_min   smallint    CHECK (daily_time_limit_min BETWEEN 10 AND 240),  -- NULL = no limit (13–17 default)
  ai_followups_per_day   smallint    NOT NULL DEFAULT 5 CHECK (ai_followups_per_day BETWEEN 0 AND 15),
  generations_enabled    boolean     NOT NULL DEFAULT true,
  generations_per_day    smallint    NOT NULL DEFAULT 2 CHECK (generations_per_day BETWEEN 0 AND 5),
  blocked_categories     text[]      NOT NULL DEFAULT '{}' CHECK (cardinality(blocked_categories) <= 30),
  conversation_review    boolean     NOT NULL DEFAULT false,   -- teens only; teen is notified (FR-M6-03)
  weekly_email           boolean     NOT NULL DEFAULT true,
  streaks_enabled        boolean     NOT NULL DEFAULT false,
  updated_at             timestamptz NOT NULL DEFAULT now(),
  updated_by             uuid        REFERENCES identity.accounts(id) ON DELETE SET NULL
);

COMMENT ON TABLE controls.child_controls IS
  'Band caps (e.g. 9–12 max 10 follow-ups) are enforced in the API because they depend on the current band.';

CREATE TRIGGER child_controls_updated_at BEFORE UPDATE ON controls.child_controls
  FOR EACH ROW EXECUTE FUNCTION platform.set_updated_at();

-- =============================================================================
-- CONTENT · reference data
-- =============================================================================
CREATE TABLE content.subjects (
  code        text PRIMARY KEY CHECK (code ~ '^[a-z_]{2,30}$'),
  name        platform.i18n_text NOT NULL,
  sort_order  smallint NOT NULL DEFAULT 0,
  is_curiosity boolean NOT NULL DEFAULT false   -- curiosity themes (space, money, …) vs school subjects
);

CREATE TABLE content.boards (
  code  text PRIMARY KEY CHECK (code ~ '^[a-z_]{2,20}$'),
  name  platform.i18n_text NOT NULL
);

-- =============================================================================
-- CONTENT · knowledge graph
-- Nodes: subject → chapter → skill (curriculum tree) plus free 'topic' nodes for
-- open "learn anything" journeys. Edges: part_of (tree), prerequisite (DAG),
-- related (undirected semantics, stored once).
-- =============================================================================
CREATE TABLE content.nodes (
  id               uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  kind             text        NOT NULL CHECK (kind IN ('subject','chapter','skill','topic')),
  code             text        UNIQUE CHECK (code ~ '^[A-Z0-9_.]{3,80}$'),   -- e.g. MATH.FRAC.COMPARE_UNIT
  subject_code     text        REFERENCES content.subjects(code),
  title            platform.i18n_text NOT NULL,
  description      jsonb       CHECK (description IS NULL OR jsonb_typeof(description) = 'object'),
  class_min        smallint    CHECK (class_min BETWEEN 1 AND 12),
  class_max        smallint    CHECK (class_max BETWEEN 1 AND 12),
  status           text        NOT NULL DEFAULT 'active' CHECK (status IN ('draft','active','retired')),
  normalized_label text,                      -- topics: normalised learner phrasing for dedupe
  embedding        vector(768),
  embedding_model  text,
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (id, kind),                          -- target for kind-checked composite FKs
  CHECK (class_min IS NULL OR class_max IS NULL OR class_min <= class_max),
  CHECK (kind = 'topic' OR code IS NOT NULL),               -- curriculum nodes need stable codes
  CHECK (kind IN ('subject','topic') OR subject_code IS NOT NULL),
  CHECK (embedding IS NULL OR embedding_model IS NOT NULL)
);

CREATE INDEX nodes_kind_subject_idx ON content.nodes (kind, subject_code) WHERE status = 'active';
CREATE INDEX nodes_title_trgm_idx   ON content.nodes USING gin ((title->>'en') gin_trgm_ops);
CREATE UNIQUE INDEX nodes_topic_label_idx ON content.nodes (normalized_label) WHERE kind = 'topic';
CREATE INDEX nodes_embedding_hnsw_idx ON content.nodes USING hnsw (embedding vector_cosine_ops)
  WHERE embedding IS NOT NULL;

CREATE TRIGGER nodes_updated_at BEFORE UPDATE ON content.nodes
  FOR EACH ROW EXECUTE FUNCTION platform.set_updated_at();

CREATE TABLE content.node_edges (
  from_node   uuid    NOT NULL REFERENCES content.nodes(id) ON DELETE CASCADE,
  to_node     uuid    NOT NULL REFERENCES content.nodes(id) ON DELETE CASCADE,
  relation    text    NOT NULL CHECK (relation IN ('part_of','prerequisite','related')),
  weight      real    NOT NULL DEFAULT 1.0 CHECK (weight > 0 AND weight <= 1),
  created_at  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (from_node, to_node, relation),
  CHECK (from_node <> to_node)
);

COMMENT ON TABLE content.node_edges IS
  'part_of: child → parent (skill part_of chapter). prerequisite: from_node must be mastered before to_node. related: from < to by convention.';

CREATE INDEX node_edges_to_idx ON content.node_edges (to_node, relation);
-- a node has at most one tree parent
CREATE UNIQUE INDEX node_edges_single_parent_idx ON content.node_edges (from_node) WHERE relation = 'part_of';

-- Keep prerequisite and part_of graphs acyclic
CREATE OR REPLACE FUNCTION content.prevent_graph_cycles()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  IF NEW.relation IN ('prerequisite','part_of') AND EXISTS (
    WITH RECURSIVE reach(node) AS (
      SELECT e.to_node FROM content.node_edges e
      WHERE e.from_node = NEW.to_node AND e.relation = NEW.relation
      UNION
      SELECT e.to_node FROM content.node_edges e
      JOIN reach r ON e.from_node = r.node
      WHERE e.relation = NEW.relation
    )
    SELECT 1 FROM reach WHERE node = NEW.from_node
  ) THEN
    RAISE EXCEPTION 'edge % -> % (%) would create a cycle', NEW.from_node, NEW.to_node, NEW.relation
      USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER node_edges_no_cycles BEFORE INSERT OR UPDATE ON content.node_edges
  FOR EACH ROW EXECUTE FUNCTION content.prevent_graph_cycles();

-- Board/class/chapter mapping for curriculum nodes (CBSE, Maharashtra SSC)
CREATE TABLE content.node_board_tags (
  node_id      uuid     NOT NULL REFERENCES content.nodes(id) ON DELETE CASCADE,
  board_code   text     NOT NULL REFERENCES content.boards(code),
  class_level  smallint NOT NULL CHECK (class_level BETWEEN 1 AND 12),
  chapter_ref  text     CHECK (char_length(chapter_ref) <= 80),   -- textbook chapter label
  PRIMARY KEY (node_id, board_code, class_level)
);

CREATE INDEX node_board_tags_lookup_idx ON content.node_board_tags (board_code, class_level);

-- =============================================================================
-- CONTENT · journeys (library) and versions
-- =============================================================================
CREATE TABLE content.journeys (
  id               uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  node_id          uuid        NOT NULL REFERENCES content.nodes(id) ON DELETE RESTRICT,
  title            text        NOT NULL CHECK (char_length(title) BETWEEN 2 AND 160),
  language         platform.lang_code NOT NULL,
  age_band         platform.age_band  NOT NULL,
  difficulty       smallint    NOT NULL CHECK (difficulty BETWEEN 1 AND 5),
  source           text        NOT NULL CHECK (source IN ('library_reviewed','library_auto','staff_authored')),
  status           text        NOT NULL DEFAULT 'draft'
                   CHECK (status IN ('draft','in_review','published','unpublished','rejected')),
  current_version  integer     CHECK (current_version >= 1),
  confidence       numeric(4,3) CHECK (confidence BETWEEN 0 AND 1),
  estimated_minutes smallint   CHECK (estimated_minutes BETWEEN 1 AND 60),
  request_count    integer     NOT NULL DEFAULT 0 CHECK (request_count >= 0),
  embedding        vector(768),
  embedding_model  text,
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now(),
  published_at     timestamptz,
  unpublished_at   timestamptz,
  CHECK (status <> 'published' OR (current_version IS NOT NULL AND published_at IS NOT NULL)),
  CHECK (age_band <> '5-8' OR status <> 'published' OR source = 'library_reviewed')   -- BR-CNT-1
);

-- Library-first lookup (FR-M2-03): filtered ANN search on published journeys.
CREATE INDEX journeys_embedding_hnsw_idx ON content.journeys
  USING hnsw (embedding vector_cosine_ops)
  WHERE status = 'published' AND embedding IS NOT NULL;
CREATE INDEX journeys_catalogue_idx ON content.journeys (node_id, age_band, language, difficulty)
  WHERE status = 'published';
CREATE INDEX journeys_review_idx ON content.journeys (status, request_count DESC)
  WHERE status IN ('draft','in_review');

CREATE TRIGGER journeys_updated_at BEFORE UPDATE ON content.journeys
  FOR EACH ROW EXECUTE FUNCTION platform.set_updated_at();

-- Immutable versions. `content` holds the step structure (Discover…Recommend)
-- validated against JSON schema version `schema_version` by the API.
CREATE TABLE content.journey_versions (
  journey_id        uuid        NOT NULL REFERENCES content.journeys(id) ON DELETE CASCADE,
  version           integer     NOT NULL CHECK (version >= 1),
  schema_version    smallint    NOT NULL CHECK (schema_version >= 1),
  content           jsonb       NOT NULL CHECK (
                      jsonb_typeof(content) = 'object'
                      AND jsonb_typeof(content->'steps') = 'array'
                      AND jsonb_array_length(content->'steps') BETWEEN 3 AND 7),
  prompt_task       text,
  prompt_version    text,
  model             text,
  validation_summary jsonb      NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(validation_summary) = 'object'),
  created_by_account uuid       REFERENCES identity.accounts(id) ON DELETE SET NULL,  -- staff edits
  created_at        timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (journey_id, version)
);

-- current_version must exist
ALTER TABLE content.journeys
  ADD CONSTRAINT journeys_current_version_fk
  FOREIGN KEY (id, current_version) REFERENCES content.journey_versions (journey_id, version)
  DEFERRABLE INITIALLY DEFERRED;

-- =============================================================================
-- CONTENT · activity items with answer keys
-- =============================================================================
CREATE TABLE content.items (
  id                  uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  journey_id          uuid        NOT NULL,
  journey_version     integer     NOT NULL,
  position            smallint    NOT NULL CHECK (position BETWEEN 1 AND 20),
  activity_type       text        NOT NULL CHECK (activity_type IN ('mcq','matching','fill_blank','flashcard','explain_back')),
  skill_id            uuid,
  skill_kind          text        GENERATED ALWAYS AS ('skill') STORED,
  difficulty          smallint    NOT NULL CHECK (difficulty BETWEEN 1 AND 5),
  prompt              jsonb       NOT NULL CHECK (jsonb_typeof(prompt) = 'object'),
  answer_key          jsonb       CHECK (answer_key IS NULL OR jsonb_typeof(answer_key) = 'object'),
  hints               jsonb       NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(hints) = 'array' AND jsonb_array_length(hints) <= 2),
  explanation         jsonb       CHECK (explanation IS NULL OR jsonb_typeof(explanation) = 'object'),
  rubric              jsonb       CHECK (rubric IS NULL OR jsonb_typeof(rubric) = 'object'),
  key_status          text        NOT NULL DEFAULT 'unverified' CHECK (key_status IN ('verified','unverified','rejected')),
  verification_method text        CHECK (verification_method IN ('sympy','verifier_agreement','human','rule')),
  verified_at         timestamptz,
  invalidated_at      timestamptz,
  created_at          timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (journey_id, journey_version) REFERENCES content.journey_versions (journey_id, version) ON DELETE CASCADE,
  FOREIGN KEY (skill_id, skill_kind) REFERENCES content.nodes (id, kind),
  UNIQUE (journey_id, journey_version, position),
  -- BR-CNT-3: a key can only be 'verified' with a method; flashcards are never scored
  CHECK (key_status <> 'verified' OR (verification_method IS NOT NULL AND verified_at IS NOT NULL)),
  CHECK (activity_type IN ('flashcard','explain_back') OR answer_key IS NOT NULL),
  CHECK (activity_type <> 'explain_back' OR rubric IS NOT NULL),
  CHECK (activity_type <> 'flashcard' OR key_status <> 'verified')
);

CREATE INDEX items_skill_idx ON content.items (skill_id) WHERE skill_id IS NOT NULL AND invalidated_at IS NULL;

-- =============================================================================
-- CONTENT · human review queue (FR-P2-06)
-- =============================================================================
CREATE TABLE content.review_tasks (
  id               uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  journey_id       uuid        NOT NULL,
  journey_version  integer     NOT NULL,
  reason           text        NOT NULL CHECK (reason IN ('pilot_syllabus','popular','low_confidence','learner_report','language_qa','reverification')),
  priority         smallint    NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
  status           text        NOT NULL DEFAULT 'open' CHECK (status IN ('open','in_progress','approved','edited','rejected')),
  assigned_to      uuid        REFERENCES identity.accounts(id) ON DELETE SET NULL,
  decided_by       uuid        REFERENCES identity.accounts(id) ON DELETE SET NULL,
  decision_notes   text,
  created_at       timestamptz NOT NULL DEFAULT now(),
  decided_at       timestamptz,
  FOREIGN KEY (journey_id, journey_version) REFERENCES content.journey_versions (journey_id, version) ON DELETE CASCADE,
  CHECK ((status IN ('approved','edited','rejected')) = (decided_at IS NOT NULL))
);

CREATE UNIQUE INDEX review_tasks_one_open_idx ON content.review_tasks (journey_id, journey_version)
  WHERE status IN ('open','in_progress');
CREATE INDEX review_tasks_queue_idx ON content.review_tasks (priority, created_at) WHERE status = 'open';

-- =============================================================================
-- VALIDATION · automated check results (FR-P2-01…05)
-- =============================================================================
CREATE TABLE validation.results (
  id               uuid        PRIMARY KEY DEFAULT platform.uuid_generate_v7(),
  journey_id       uuid        NOT NULL,
  journey_version  integer     NOT NULL,
  item_id          uuid        REFERENCES content.items(id) ON DELETE CASCADE,
  check_type       text        NOT NULL CHECK (check_type IN ('schema','band_rules','safety','sympy','verifier','language')),
  outcome          text        NOT NULL CHECK (outcome IN ('pass','fail','warn','skipped')),
  score            numeric(4,3) CHECK (score BETWEEN 0 AND 1),
  details          jsonb       NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(details) = 'object'),
  ai_call_id       uuid,                      -- refers to ai.calls (partitioned; no FK)
  created_at       timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (journey_id, journey_version) REFERENCES content.journey_versions (journey_id, version) ON DELETE CASCADE
);

CREATE INDEX validation_results_journey_idx ON validation.results (journey_id, journey_version, check_type);

COMMIT;
