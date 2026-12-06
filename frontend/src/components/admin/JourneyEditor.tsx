"use client";

import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { ReviewPreview } from "@/components/admin/ReviewPreview";
import { Link, useRouter } from "@/i18n/navigation";
import { getJourneyForReview, humanize, type JourneyForReview } from "@/lib/api/admin";
import { isUuid } from "@/lib/api/learner";
import { problemMessage } from "@/lib/api/auth";
import {
  addVersion,
  contentText,
  createJourney,
  getNodeDetail,
  parseContent,
  problemList,
  publishJourney,
  starterContent,
  titleOf,
  unpublishJourney,
  UNPUBLISH_REASONS,
  type Band,
  type Language,
  type UnpublishReason,
} from "@/lib/api/authoring";
import type { Problem } from "@/lib/api/client";
import { btn, card, cn } from "@/lib/cn";

const field = "mt-1 block min-h-11 w-full rounded-card border-2 border-line bg-surface px-3";
const BANDS: Band[] = ["5-8", "9-12", "13-17", "18+"];
const LANGUAGES: { value: Language; label: string }[] = [
  { value: "en", label: "English" },
  { value: "hi", label: "Hindi" },
  { value: "mr", label: "Marathi" },
];

/** What went wrong, and the server's list of what to fix when the journey did not pass its checks. */
function Failure({ problem }: { problem: Problem }) {
  const list = problemList(problem);
  return (
    <div role="alert" className="text-small text-danger">
      <p className="font-semibold">{problemMessage(problem)}</p>
      {list.length > 0 && (
        <ul className="mt-1 list-disc pl-5">
          {list.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** One journey: what is live, every version, publish or take down, and add a new version. */
export function JourneyEditor({ journeyId }: { journeyId: string }) {
  const [j, setJ] = useState<JourneyForReview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    if (!isUuid(journeyId)) return;
    let alive = true;
    getJourneyForReview(journeyId).then((r) => {
      if (!alive) return;
      if (r.ok) {
        setJ(r.data);
        setError(null);
      } else setError(problemMessage(r.problem));
    });
    return () => {
      alive = false;
    };
  }, [journeyId, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);

  if (!isUuid(journeyId))
    return (
      <p role="alert" className="rounded-card bg-warning-soft p-4 text-small text-text">
        That isn&apos;t a journey id.
      </p>
    );
  if (error && !j)
    return (
      <p role="alert" className="rounded-card bg-warning-soft p-4 text-small text-text">
        {error}
      </p>
    );
  if (!j) return <p className="text-text-muted">Loading…</p>;

  return (
    <div className="space-y-6">
      <div>
        <p className="text-small text-text-muted">
          <Link href="/admin/content" className="underline">
            Content
          </Link>
          {" / "}
          <Link href={`/admin/content/nodes/${j.nodeId}`} className="underline">
            Its skill
          </Link>
        </p>
        <h1 className="mt-1 text-h2 font-bold text-ink">{j.title}</h1>
        <p className="text-small text-text-muted">
          {j.band} · {j.language.toUpperCase()} · {humanize(j.source)} · {j.status === "published" ? `live, version ${j.currentVersion}` : humanize(j.status)} · asked for {j.requestCount} times
        </p>
      </div>

      <Publishing j={j} onChanged={reload} />
      <ReviewPreview key={`${j.id}-${tick}`} journeyId={j.id} />
      <NewVersion key={`nv-${tick}`} j={j} onAdded={reload} />
    </div>
  );
}

function Publishing({ j, onChanged }: { j: JourneyForReview; onChanged: () => void }) {
  const latest = j.versions.reduce((m, v) => Math.max(m, v.version), 0);
  const [version, setVersion] = useState(latest);
  const [reason, setReason] = useState<UnpublishReason>("content_error");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<Problem | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const live = j.status === "published";

  const run = async (fn: () => ReturnType<typeof publishJourney>, text: string) => {
    setBusy(true);
    const r = await fn();
    setBusy(false);
    if (r.ok) {
      setFailure(null);
      setDone(text);
      onChanged();
    } else {
      setDone(null);
      setFailure(r.problem);
    }
  };

  return (
    <section className={cn(card, "space-y-4 p-4")} aria-labelledby="publishing">
      <h2 id="publishing" className="font-display font-bold text-ink">
        Publishing
      </h2>
      <div className="flex flex-wrap items-end gap-2">
        <label className="text-small font-semibold text-text">
          Version to publish
          <select value={version} onChange={(e) => setVersion(Number(e.target.value))} className={cn(field, "w-auto")}>
            {[...j.versions]
              .sort((a, b) => b.version - a.version)
              .map((v) => (
                <option key={v.version} value={v.version}>
                  Version {v.version}
                  {v.aiMade ? " (AI-made)" : ""}
                  {v.version === j.currentVersion ? " (live)" : ""}
                </option>
              ))}
          </select>
        </label>
        <button type="button" disabled={busy || j.versions.length === 0} className={btn("primary", "md")} onClick={() => void run(() => publishJourney(j.id, version), `Version ${version} is live.`)}>
          Publish
        </button>
      </div>
      {live && (
        <div className="flex flex-wrap items-end gap-2 border-t border-line pt-4">
          <label className="text-small font-semibold text-text">
            Why take it down
            <select value={reason} onChange={(e) => setReason(e.target.value as UnpublishReason)} className={cn(field, "w-auto")}>
              {UNPUBLISH_REASONS.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </select>
          </label>
          <button type="button" disabled={busy} className={btn("danger", "md")} onClick={() => void run(() => unpublishJourney(j.id, reason), "Taken down. Learners no longer see it.")}>
            Take down
          </button>
        </div>
      )}
      {done && (
        <p role="status" className="text-small text-success">
          {done}
        </p>
      )}
      {failure && <Failure problem={failure} />}
    </section>
  );
}

function NewVersion({ j, onAdded }: { j: JourneyForReview; onAdded: () => void }) {
  const [text, setText] = useState(() => contentText(j.latestContent));
  const [busy, setBusy] = useState(false);
  const [local, setLocal] = useState<string | null>(null);
  const [failure, setFailure] = useState<Problem | null>(null);

  const save = async () => {
    const parsed = parseContent(text);
    if (!parsed.ok) {
      setFailure(null);
      return setLocal(parsed.error);
    }
    setLocal(null);
    setBusy(true);
    const r = await addVersion(j.id, parsed.value);
    setBusy(false);
    if (r.ok) {
      setFailure(null);
      onAdded();
    } else setFailure(r.problem);
  };

  return (
    <section className={cn(card, "p-4")} aria-labelledby="new-version">
      <h2 id="new-version" className="font-display font-bold text-ink">
        Add a new version
      </h2>
      <p className="text-small text-text-muted">A journey is never changed in place. Edit the text below and save it as the next version, then publish it above.</p>
      <label htmlFor="content-json" className="mt-3 block text-small font-semibold text-text">
        Journey content (JSON)
      </label>
      <textarea id="content-json" value={text} onChange={(e) => setText(e.target.value)} spellCheck={false} rows={18} className="mt-1 w-full rounded-card border-2 border-line bg-surface p-3 font-mono text-small" />
      <div className="mt-3 flex flex-wrap items-start gap-3">
        <button type="button" disabled={busy} className={btn("secondary", "md")} onClick={() => void save()}>
          Save as a new version
        </button>
        {local && (
          <p role="alert" className="text-small text-danger">
            {local}
          </p>
        )}
        {failure && <Failure problem={failure} />}
      </div>
    </section>
  );
}

/** Write the first version of a journey for a skill, then go to its page. */
export function NewJourney() {
  const nodeId = useSearchParams().get("nodeId") ?? "";
  const router = useRouter();
  const [skill, setSkill] = useState<string | null>(null);
  const [band, setBand] = useState<Band>("9-12");
  const [language, setLanguage] = useState<Language>("en");
  const [difficulty, setDifficulty] = useState(2);
  const initial = contentText(starterContent(""));
  const [text, setText] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [local, setLocal] = useState<string | null>(null);
  const [failure, setFailure] = useState<Problem | null>(null);

  useEffect(() => {
    if (!isUuid(nodeId)) return;
    let alive = true;
    getNodeDetail(nodeId).then((r) => {
      if (!alive || !r.ok) return;
      setSkill(titleOf(r.data));
      // Put the skill's name in the starter text, unless the person has already started typing.
      setText((t) => (t === initial ? contentText(starterContent(titleOf(r.data))) : t));
    });
    return () => {
      alive = false;
    };
  }, [nodeId, initial]);

  if (!isUuid(nodeId))
    return (
      <p role="alert" className="rounded-card bg-warning-soft p-4 text-small text-text">
        Open a skill and choose &ldquo;Write a journey for this skill&rdquo;.
      </p>
    );

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    const parsed = parseContent(text);
    if (!parsed.ok) {
      setFailure(null);
      return setLocal(parsed.error);
    }
    setLocal(null);
    setBusy(true);
    const r = await createJourney({ nodeId, ageBand: band, language, difficulty, content: parsed.value });
    setBusy(false);
    if (r.ok) router.push(`/admin/content/journeys/${r.data.id}`);
    else setFailure(r.problem);
  };

  return (
    <form onSubmit={create} className="space-y-4" aria-label="New journey">
      <div>
        <p className="text-small text-text-muted">
          <Link href={`/admin/content/nodes/${nodeId}`} className="underline">
            {skill ?? "Back to the skill"}
          </Link>
        </p>
        <h1 className="mt-1 text-h2 font-bold text-ink">New journey</h1>
      </div>
      <div className={cn(card, "grid gap-3 p-4 sm:grid-cols-3")}>
        <label className="text-small font-semibold text-text">
          Age band
          <select value={band} onChange={(e) => setBand(e.target.value as Band)} className={field}>
            {BANDS.map((b) => (
              <option key={b} value={b}>
                {b}
              </option>
            ))}
          </select>
        </label>
        <label className="text-small font-semibold text-text">
          Language
          <select value={language} onChange={(e) => setLanguage(e.target.value as Language)} className={field}>
            {LANGUAGES.map((l) => (
              <option key={l.value} value={l.value}>
                {l.label}
              </option>
            ))}
          </select>
        </label>
        <label className="text-small font-semibold text-text">
          Difficulty (1 to 5)
          <select value={difficulty} onChange={(e) => setDifficulty(Number(e.target.value))} className={field}>
            {[1, 2, 3, 4, 5].map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className={cn(card, "p-4")}>
        <label htmlFor="new-content" className="block text-small font-semibold text-text">
          Journey content (JSON)
        </label>
        <p className="text-small text-text-muted">The server checks the number of cards, the questions and the reading level for the age band, and lists anything to fix.</p>
        <textarea id="new-content" value={text} onChange={(e) => setText(e.target.value)} spellCheck={false} rows={18} className="mt-1 w-full rounded-card border-2 border-line bg-surface p-3 font-mono text-small" />
      </div>
      <div className="flex flex-wrap items-start gap-3">
        <button type="submit" disabled={busy} className={btn("primary", "md")}>
          Create the journey
        </button>
        {local && (
          <p role="alert" className="text-small text-danger">
            {local}
          </p>
        )}
        {failure && <Failure problem={failure} />}
      </div>
    </form>
  );
}
