"use client";

import { useCallback, useEffect, useState } from "react";

import { Link } from "@/i18n/navigation";
import { problemMessage } from "@/lib/api/auth";
import {
  addPrerequisite,
  childKind,
  classRange,
  createNode,
  getNodeDetail,
  i18nFrom,
  listJourneys,
  listNodes,
  removePrerequisite,
  setBoardTags,
  titleOf,
  updateNode,
  type BoardTag,
  type JourneyRow,
  type Node,
  type NodeDetail,
  type NodeStatus,
} from "@/lib/api/authoring";
import { humanize } from "@/lib/api/admin";
import { btn, card, cn } from "@/lib/cn";

const BOARDS: { value: BoardTag["boardCode"]; label: string }[] = [
  { value: "cbse", label: "CBSE" },
  { value: "mh_ssc", label: "Maharashtra Board" },
  { value: "icse", label: "ICSE" },
  { value: "other", label: "Other" },
];

const field = "mt-1 block min-h-11 w-full rounded-card border-2 border-line bg-surface px-3";

/** The top of the skill map: every subject. Chapters and skills are reached from each subject's page. */
export function SkillMap() {
  const [subjects, setSubjects] = useState<Node[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    listNodes({ kind: "subject" }).then((r) => {
      if (!alive) return;
      if (r.ok) setSubjects(r.data);
      else setError(problemMessage(r.problem));
    });
    return () => {
      alive = false;
    };
  }, []);

  return (
    <div>
      <h1 className="text-h2 font-bold text-ink">Content</h1>
      <p className="mt-1 text-text-muted">Subjects, chapters and skills. Open a skill to edit it or to write its journey.</p>
      {error && (
        <p role="alert" className="mt-4 rounded-card bg-warning-soft p-4 text-small text-text">
          {error}
        </p>
      )}
      {subjects && (
        <ul className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {subjects.map((s) => (
            <li key={s.id}>
              <Link href={`/admin/content/nodes/${s.id}`} className={cn(card, "flex min-h-16 items-center justify-between gap-3 p-4 font-display font-bold text-ink hover:bg-surface-2")}>
                {titleOf(s)}
                <span className="text-caption font-semibold text-text-muted">{humanize(s.status)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      {subjects && subjects.length === 0 && !error && <p className="mt-6 text-text-muted">No subjects yet.</p>}
      <RecentJourneys />
      <OpenJourney />
    </div>
  );
}

function JourneyList({ rows }: { rows: JourneyRow[] }) {
  return (
    <ul className="mt-2 divide-y divide-line">
      {rows.map((j) => (
        <li key={j.id}>
          <Link href={`/admin/content/journeys/${j.id}`} className="flex min-h-11 flex-wrap items-center justify-between gap-x-3 hover:bg-surface-2">
            <span className="font-semibold text-text">{j.title}</span>
            <span className="text-caption text-text-muted">
              {j.band} · {j.language.toUpperCase()} · {j.status === "published" ? `live v${j.currentVersion}` : humanize(j.status)}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

function useJourneys(query: Parameters<typeof listJourneys>[0]) {
  const [rows, setRows] = useState<JourneyRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const key = JSON.stringify(query);
  useEffect(() => {
    let alive = true;
    listJourneys(JSON.parse(key)).then((r) => {
      if (!alive) return;
      if (r.ok) setRows(r.data);
      else setError(problemMessage(r.problem));
    });
    return () => {
      alive = false;
    };
  }, [key]);
  return { rows, error };
}

/** The newest journeys in any state, so staff can find a draft without its id. */
function RecentJourneys() {
  const { rows, error } = useJourneys({});
  if (error || !rows || rows.length === 0) return null;
  return (
    <section className={cn(card, "mt-8 p-4")} aria-labelledby="recent-journeys">
      <h2 id="recent-journeys" className="font-display font-bold text-ink">
        Recent journeys
      </h2>
      <JourneyList rows={rows.slice(0, 20)} />
    </section>
  );
}

function SkillJourneys({ nodeId }: { nodeId: string }) {
  const { rows } = useJourneys({ nodeId });
  return (
    <section className={cn(card, "p-4")} aria-labelledby="skill-journeys">
      <h2 id="skill-journeys" className="font-display font-bold text-ink">
        Journeys for this skill
      </h2>
      {rows && rows.length > 0 ? <JourneyList rows={rows} /> : <p className="mt-2 text-text-muted">{rows ? "None yet." : "Loading…"}</p>}
    </section>
  );
}

/** Journeys by id, for one that is not on this list or was shared as a link. */
function OpenJourney() {
  const [id, setId] = useState("");
  const clean = id.trim();
  return (
    <section className={cn(card, "mt-8 max-w-xl p-4")} aria-labelledby="open-journey">
      <h2 id="open-journey" className="font-display font-bold text-ink">
        Open a journey by its id
      </h2>
      <div className="mt-2 flex gap-2">
        <label className="sr-only" htmlFor="journey-id">
          Journey id
        </label>
        <input id="journey-id" value={id} onChange={(e) => setId(e.target.value)} className={cn(field, "mt-0")} placeholder="Journey id" />
        <Link href={`/admin/content/journeys/${clean}`} aria-disabled={!clean} className={btn("secondary", "md")}>
          Open
        </Link>
      </div>
    </section>
  );
}

/** One node: its titles, class range, status, what is under it, its prerequisites and board tags. */
export function NodeEditor({ nodeId }: { nodeId: string }) {
  const [node, setNode] = useState<NodeDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    let alive = true;
    getNodeDetail(nodeId).then((r) => {
      if (!alive) return;
      if (r.ok) {
        setNode(r.data);
        setError(null);
      } else setError(problemMessage(r.problem));
    });
    return () => {
      alive = false;
    };
  }, [nodeId, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);

  if (error && !node)
    return (
      <p role="alert" className="rounded-card bg-warning-soft p-4 text-small text-text">
        {error}
      </p>
    );
  if (!node) return <p className="text-text-muted">Loading…</p>;

  const below = childKind(node.kind);
  return (
    <div className="space-y-6">
      <div>
        <p className="text-small text-text-muted">
          <Link href="/admin/content" className="underline">
            Content
          </Link>
          {node.parent && (
            <>
              {" / "}
              <Link href={`/admin/content/nodes/${node.parent.id}`} className="underline">
                {titleOf(node.parent)}
              </Link>
            </>
          )}
        </p>
        <h1 className="mt-1 text-h2 font-bold text-ink">{titleOf(node)}</h1>
        <p className="text-small text-text-muted">
          {humanize(node.kind)} · {humanize(node.status)}
        </p>
        {node.status === "draft" && <p className="mt-1 text-small text-text-muted">A draft is hidden from learners until you set it to active.</p>}
      </div>

      <EditForm key={`${node.id}-${tick}`} node={node} onSaved={reload} />

      {below && <Children node={node} kind={below} onAdded={reload} />}

      {node.kind === "skill" && (
        <>
          <Prerequisites node={node} onChanged={reload} />
          <SkillJourneys nodeId={node.id} />
          <Link href={`/admin/content/journeys/new?nodeId=${node.id}`} className={cn(btn("primary", "md"), "w-fit")}>
            Write a journey for this skill
          </Link>
        </>
      )}
      {(node.kind === "chapter" || node.kind === "skill") && <BoardTags key={`bt-${node.id}-${tick}`} node={node} onSaved={reload} />}
    </div>
  );
}

function EditForm({ node, onSaved }: { node: NodeDetail; onSaved: () => void }) {
  const [en, setEn] = useState(node.title.en);
  const [hi, setHi] = useState(node.title.hi ?? "");
  const [mr, setMr] = useState(node.title.mr ?? "");
  const [min, setMin] = useState(node.classMin?.toString() ?? "");
  const [max, setMax] = useState(node.classMax?.toString() ?? "");
  const [status, setStatus] = useState<NodeStatus>(node.status);
  const [cats, setCats] = useState((node.categories ?? []).join(", "));
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    const title = i18nFrom(en, hi, mr);
    const range = classRange(min, max);
    if (!title) return setMsg({ ok: false, text: "The English title can't be empty." });
    if (!range) return setMsg({ ok: false, text: "Classes are whole numbers from 1 to 12, and the first can't be above the last." });
    // Send only what changed, so an edit never overwrites a field someone else just changed.
    const body: Parameters<typeof updateNode>[1] = {};
    if (JSON.stringify(title) !== JSON.stringify({ en: node.title.en, hi: node.title.hi ?? null, mr: node.title.mr ?? null })) body.title = title;
    if (range.classMin !== node.classMin) body.classMin = range.classMin;
    if (range.classMax !== node.classMax) body.classMax = range.classMax;
    if (status !== node.status) body.status = status;
    const categories = cats.split(",").map((c) => c.trim()).filter(Boolean);
    if (categories.join(",") !== (node.categories ?? []).join(",")) body.categories = categories;
    if (Object.keys(body).length === 0) return setMsg({ ok: true, text: "Nothing changed." });
    setBusy(true);
    const r = await updateNode(node.id, body);
    setBusy(false);
    if (r.ok) {
      setMsg({ ok: true, text: "Saved." });
      onSaved();
    } else setMsg({ ok: false, text: problemMessage(r.problem) });
  };

  return (
    <form onSubmit={save} className={cn(card, "space-y-3 p-4")} aria-label="Edit details">
      <h2 className="font-display font-bold text-ink">Details</h2>
      <label className="block text-small font-semibold text-text">
        Title (English)
        <input value={en} onChange={(e) => setEn(e.target.value)} className={field} />
      </label>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block text-small font-semibold text-text">
          Title (Hindi)
          <input value={hi} onChange={(e) => setHi(e.target.value)} lang="hi" className={field} />
        </label>
        <label className="block text-small font-semibold text-text">
          Title (Marathi)
          <input value={mr} onChange={(e) => setMr(e.target.value)} lang="mr" className={field} />
        </label>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="block text-small font-semibold text-text">
          First class
          <input value={min} onChange={(e) => setMin(e.target.value)} inputMode="numeric" className={field} />
        </label>
        <label className="block text-small font-semibold text-text">
          Last class
          <input value={max} onChange={(e) => setMax(e.target.value)} inputMode="numeric" className={field} />
        </label>
        <label className="block text-small font-semibold text-text">
          Status
          <select value={status} onChange={(e) => setStatus(e.target.value as NodeStatus)} className={field}>
            <option value="draft">Draft</option>
            <option value="active">Active</option>
            <option value="retired">Retired</option>
          </select>
        </label>
      </div>
      <label className="block text-small font-semibold text-text">
        Categories (separated by commas)
        <input value={cats} onChange={(e) => setCats(e.target.value)} className={field} />
      </label>
      <div className="flex items-center gap-3">
        <button type="submit" disabled={busy} className={btn("primary", "md")}>
          Save
        </button>
        {msg && (
          <p role={msg.ok ? "status" : "alert"} className={cn("text-small", msg.ok ? "text-success" : "text-danger")}>
            {msg.text}
          </p>
        )}
      </div>
    </form>
  );
}

function Children({ node, kind, onAdded }: { node: NodeDetail; kind: Node["kind"]; onAdded: () => void }) {
  const [en, setEn] = useState("");
  const [hi, setHi] = useState("");
  const [mr, setMr] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    const title = i18nFrom(en, hi, mr);
    if (!title) return setError("Give it an English title.");
    setBusy(true);
    // New things start as drafts, so nothing reaches a learner before it has a journey.
    const r = await createNode({ kind, parentId: node.id, subjectCode: node.subjectCode, title, status: "draft" });
    setBusy(false);
    if (r.ok) {
      setEn("");
      setHi("");
      setMr("");
      setError(null);
      onAdded();
    } else setError(problemMessage(r.problem));
  };

  return (
    <section className={cn(card, "p-4")} aria-labelledby="children">
      <h2 id="children" className="font-display font-bold text-ink">
        {kind === "chapter" ? "Chapters" : "Skills"}
      </h2>
      {node.children.length > 0 ? (
        <ul className="mt-2 divide-y divide-line">
          {node.children.map((c) => (
            <li key={c.id}>
              <Link href={`/admin/content/nodes/${c.id}`} className="flex min-h-11 items-center justify-between gap-3 hover:bg-surface-2">
                <span className="font-semibold text-text">{titleOf(c)}</span>
                <span className="text-caption text-text-muted">{humanize(c.status)}</span>
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-text-muted">Nothing here yet.</p>
      )}
      <form onSubmit={add} className="mt-4 space-y-3" aria-label={`Add a ${kind}`}>
        <h3 className="text-small font-bold text-text">Add a {kind}</h3>
        <label className="block text-small font-semibold text-text">
          Title (English)
          <input value={en} onChange={(e) => setEn(e.target.value)} className={field} />
        </label>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="block text-small font-semibold text-text">
            Title (Hindi, optional)
            <input value={hi} onChange={(e) => setHi(e.target.value)} lang="hi" className={field} />
          </label>
          <label className="block text-small font-semibold text-text">
            Title (Marathi, optional)
            <input value={mr} onChange={(e) => setMr(e.target.value)} lang="mr" className={field} />
          </label>
        </div>
        <button type="submit" disabled={busy} className={btn("secondary", "md")}>
          Add as draft
        </button>
        {error && (
          <p role="alert" className="text-small text-danger">
            {error}
          </p>
        )}
      </form>
    </section>
  );
}

function Prerequisites({ node, onChanged }: { node: NodeDetail; onChanged: () => void }) {
  const [options, setOptions] = useState<Node[]>([]);
  const [pick, setPick] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!node.subjectCode) return;
    let alive = true;
    listNodes({ kind: "skill", subject: node.subjectCode }).then((r) => {
      if (alive && r.ok) setOptions(r.data);
    });
    return () => {
      alive = false;
    };
  }, [node.subjectCode]);

  const taken = new Set([node.id, ...node.prerequisites.map((p) => p.id)]);
  const choices = options.filter((o) => !taken.has(o.id));

  const run = async (fn: () => ReturnType<typeof addPrerequisite>) => {
    setBusy(true);
    const r = await fn();
    setBusy(false);
    if (r.ok) {
      setError(null);
      setPick("");
      onChanged();
    } else setError(problemMessage(r.problem));
  };

  return (
    <section className={cn(card, "p-4")} aria-labelledby="prereqs">
      <h2 id="prereqs" className="font-display font-bold text-ink">
        Learn these first
      </h2>
      {node.prerequisites.length > 0 ? (
        <ul className="mt-2 divide-y divide-line">
          {node.prerequisites.map((p) => (
            <li key={p.id} className="flex min-h-11 items-center justify-between gap-3">
              <Link href={`/admin/content/nodes/${p.id}`} className="font-semibold text-text underline">
                {titleOf(p)}
              </Link>
              <button type="button" disabled={busy} aria-label={`Remove ${titleOf(p)}`} className={btn("ghost", "sm")} onClick={() => void run(() => removePrerequisite(p.id, node.id))}>
                Remove
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-text-muted">No skill is needed before this one.</p>
      )}
      <div className="mt-4 flex flex-wrap items-end gap-2">
        <label className="min-w-56 flex-1 text-small font-semibold text-text">
          Add a skill to learn first
          <select value={pick} onChange={(e) => setPick(e.target.value)} className={field}>
            <option value="">Choose a skill</option>
            {choices.map((o) => (
              <option key={o.id} value={o.id}>
                {titleOf(o)}
              </option>
            ))}
          </select>
        </label>
        <button type="button" disabled={busy || !pick} className={btn("secondary", "md")} onClick={() => void run(() => addPrerequisite(pick, node.id))}>
          Add
        </button>
      </div>
      {error && (
        <p role="alert" className="mt-2 text-small text-danger">
          {error}
        </p>
      )}
    </section>
  );
}

function BoardTags({ node, onSaved }: { node: NodeDetail; onSaved: () => void }) {
  const [rows, setRows] = useState<BoardTag[]>(node.boardTags);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const patch = (i: number, next: Partial<BoardTag>) => setRows((rs) => rs.map((r, j) => (j === i ? { ...r, ...next } : r)));

  const save = async () => {
    setBusy(true);
    const r = await setBoardTags(node.id, rows);
    setBusy(false);
    if (r.ok) {
      setMsg({ ok: true, text: "Saved." });
      onSaved();
    } else setMsg({ ok: false, text: problemMessage(r.problem) });
  };

  return (
    <section className={cn(card, "p-4")} aria-labelledby="boards">
      <h2 id="boards" className="font-display font-bold text-ink">
        School boards
      </h2>
      <p className="text-small text-text-muted">Where this appears in each board&apos;s books. Saving replaces the whole list.</p>
      <ul className="mt-3 space-y-3">
        {rows.map((t, i) => (
          <li key={i} className="grid gap-2 sm:grid-cols-[1fr_6rem_1fr_auto] sm:items-end">
            <label className="text-small font-semibold text-text">
              Board
              <select value={t.boardCode} onChange={(e) => patch(i, { boardCode: e.target.value as BoardTag["boardCode"] })} className={field}>
                {BOARDS.map((b) => (
                  <option key={b.value} value={b.value}>
                    {b.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-small font-semibold text-text">
              Class
              <input value={t.classLevel} inputMode="numeric" onChange={(e) => patch(i, { classLevel: Number(e.target.value) || 0 })} className={field} />
            </label>
            <label className="text-small font-semibold text-text">
              Chapter in the book
              <input value={t.chapterRef ?? ""} onChange={(e) => patch(i, { chapterRef: e.target.value || null })} className={field} />
            </label>
            <button type="button" className={btn("ghost", "sm")} aria-label={`Remove board row ${i + 1}`} onClick={() => setRows((rs) => rs.filter((_, j) => j !== i))}>
              Remove
            </button>
          </li>
        ))}
      </ul>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <button type="button" className={btn("secondary", "md")} onClick={() => setRows((rs) => [...rs, { boardCode: "cbse", classLevel: node.classMin ?? 6, chapterRef: null }])}>
          Add a board
        </button>
        <button type="button" disabled={busy} className={btn("primary", "md")} onClick={() => void save()}>
          Save boards
        </button>
        {msg && (
          <p role={msg.ok ? "status" : "alert"} className={cn("text-small", msg.ok ? "text-success" : "text-danger")}>
            {msg.text}
          </p>
        )}
      </div>
    </section>
  );
}
