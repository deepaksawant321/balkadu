-- =============================================================================
-- BALKADU · Migration 0021 · Categories flow down the tree (Q-19, US-M4-03)
--
-- A tag on a subject or chapter now covers everything under it. `own_categories` is what staff
-- set on the node; `categories` (read by every filter) becomes the effective set: the node's own
-- tags plus its parent's effective tags. A topic created on demand has no parent edge, so it
-- inherits from the subject node of its subject. `content.refresh_categories(root)` recomputes a
-- node and everything below it; the API calls it after any create or tag change.
-- =============================================================================

BEGIN;

ALTER TABLE content.nodes ADD COLUMN own_categories text[] NOT NULL DEFAULT '{}';
UPDATE content.nodes SET own_categories = categories;

CREATE OR REPLACE FUNCTION content.refresh_categories(p_root uuid)
RETURNS void
LANGUAGE sql
AS $$
WITH RECURSIVE t(id, kind, subject_code, eff) AS (
  SELECT n.id, n.kind, n.subject_code,
         ARRAY(SELECT DISTINCT x
               FROM unnest(n.own_categories || COALESCE(p.categories, '{}') || COALESCE(sn.categories, '{}')) x
               ORDER BY x)
    FROM content.nodes n
    LEFT JOIN content.node_edges e ON e.from_node = n.id AND e.relation = 'part_of'
    LEFT JOIN content.nodes p ON p.id = e.to_node
    LEFT JOIN content.nodes sn
           ON n.kind = 'topic' AND e.from_node IS NULL AND sn.kind = 'subject' AND sn.subject_code = n.subject_code
   WHERE n.id = p_root
  UNION
  SELECT c.id, c.kind, c.subject_code,
         ARRAY(SELECT DISTINCT x FROM unnest(c.own_categories || t.eff) x ORDER BY x)
    FROM t
    JOIN content.nodes c
      ON EXISTS (SELECT 1 FROM content.node_edges e
                  WHERE e.from_node = c.id AND e.to_node = t.id AND e.relation = 'part_of')
      OR (t.kind = 'subject' AND c.kind = 'topic' AND c.subject_code = t.subject_code
          AND NOT EXISTS (SELECT 1 FROM content.node_edges e WHERE e.from_node = c.id AND e.relation = 'part_of'))
)
UPDATE content.nodes n
   SET categories = t.eff
  FROM t
 WHERE n.id = t.id AND n.categories IS DISTINCT FROM t.eff;
$$;

COMMIT;
