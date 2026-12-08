"use client";

import { useEffect, useRef, useState } from "react";

import { Icon } from "@/components/ui/Icon";
import { problemMessage } from "@/lib/api/auth";
import { getMe } from "@/lib/api/learner";
import { queueAnswer } from "@/lib/offline/answers";
import { emptyDraft, promptOf, reportItem, responseOf, submitAttempt, type AttemptResult, type Draft, type ItemView, type Rating, type SessionOut } from "@/lib/api/studio";
import { btn, card, cn } from "@/lib/cn";

export interface LiveResult {
  itemId: string;
  correct: boolean;
  scored: boolean;
  xp: number;
  badges: string[];
  mastery: AttemptResult["mastery"];
}

// Kept outside the components: the answer time and the retry key are not part of what a screen renders.
const nowMs = () => Date.now();
const newKey = () => crypto.randomUUID();

const RATINGS: [Rating, string][] = [["again", "Again"], ["hard", "Hard"], ["good", "Good"], ["easy", "Easy"]];

type Answered = NonNullable<SessionOut["answered"]>;

/** Practice questions graded by the server: two tries, hints, and the server's own feedback.
 * `answered` is what the server already has, so a resumed lesson carries on instead of asking again. */
export function LivePractice({ sessionId, items, answered = [], onDone }: { sessionId: string; items: ItemView[]; answered?: Answered; onDone: (r: LiveResult[]) => void }) {
  // XP and badges for earlier answers were given at the time, so they are not counted again here.
  const [results, setResults] = useState<LiveResult[]>(() =>
    items.flatMap((it) => {
      const a = answered.find((x) => x.itemId === it.id && x.finished);
      return a ? [{ itemId: it.id, correct: a.correct === true, scored: it.scored && a.correct !== null, xp: 0, badges: [], mastery: null }] : [];
    }),
  );
  if (!items.length) return null;
  const resultFor = (id: string) => results.find((r) => r.itemId === id);
  const index = items.findIndex((it) => !resultFor(it.id));
  const item = items[index];
  if (!item)
    return (
      <div>
        <p className="text-text">You&apos;ve answered all the practice questions.</p>
        <button type="button" onClick={() => onDone(results)} className={btn("primary", "md", "mt-4 w-full")}>Continue</button>
      </div>
    );
  const open = items.filter((it) => !resultFor(it.id)).length;

  const finish = (r: LiveResult) => {
    const all = [...results, r];
    // The last open question hands over without first showing the "all answered" screen.
    if (open > 1) setResults(all);
    else onDone(items.flatMap((it) => all.filter((x) => x.itemId === it.id)));
  };

  return (
    <div>
      <div className="flex items-center justify-between gap-3">
        <ol className="flex gap-1.5" aria-label={`Question ${index + 1} of ${items.length}`}>
          {items.map((it, i) => (
            <li key={it.id} className={cn("h-2.5 rounded-pill transition-all", i === index ? "w-7 bg-ink" : resultFor(it.id) ? (resultFor(it.id)?.correct ? "w-2.5 bg-success" : "w-2.5 bg-retry") : "w-2.5 bg-line-strong")} />
          ))}
        </ol>
        <span className="text-small font-semibold text-text-muted">{index + 1} of {items.length}</span>
      </div>
      <Question key={item.id} sessionId={sessionId} item={item} firstAttemptNo={answered.some((a) => a.itemId === item.id) ? 2 : 1} onFinish={finish} last={open === 1} />
    </div>
  );
}

const field = "mt-1.5 min-h-12 w-full rounded-card border-2 border-line bg-surface-2 px-3 outline-none focus:border-ink";

function Question({ sessionId, item, firstAttemptNo, onFinish, last }: { sessionId: string; item: ItemView; firstAttemptNo: 1 | 2; onFinish: (r: LiveResult) => void; last: boolean }) {
  const p = promptOf(item);
  const [draft, setDraft] = useState<Draft>(emptyDraft(item));
  const [attemptNo, setAttemptNo] = useState<1 | 2>(firstAttemptNo);
  const [hints, setHints] = useState(0);
  const [result, setResult] = useState<AttemptResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [flipped, setFlipped] = useState(false);
  const [reported, setReported] = useState(false);
  // Answered with no connection: kept on this device, to be checked later.
  const [kept, setKept] = useState(false);
  const shownAt = useRef(nowMs());
  // Who is playing, learnt while online, so an answer kept offline is only sent for them.
  const who = useRef<string | null>(null);
  useEffect(() => {
    let alive = true;
    void getMe().then((me) => {
      if (alive && me.ok) who.current = me.data.activeProfileId;
    });
    return () => {
      alive = false;
    };
  }, []);

  const response = responseOf(draft, p.left.length);
  const locked = kept || (!!result && (result.correct === true || result.finished));

  async function check(over?: Draft) {
    const body = responseOf(over ?? draft, p.left.length);
    if (!body || busy) return;
    setBusy(true);
    setError(null);
    const key = newKey();
    const input = { sessionId, itemId: item.id, attemptNo, response: body, hintsUsed: hints, timeMs: nowMs() - shownAt.current };
    const answeredAt = new Date().toISOString();
    const r = await submitAttempt(input, key);
    setBusy(false);
    if (!r.ok && r.problem.status === 0 && queueAnswer({ ...input, key, answeredAt, profileId: who.current })) {
      // No connection: the answer is safe on this device and the learner can carry on.
      return setKept(true);
    }
    if (!r.ok) return setError(problemMessage(r.problem));
    setResult(r.data);
  }

  async function report() {
    const r = await reportItem(item.id, sessionId);
    if (r.ok) setReported(true);
    else setError(problemMessage(r.problem));
  }

  const retry = () => {
    setAttemptNo(2);
    setResult(null);
    shownAt.current = nowMs();
  };

  const next = () =>
    kept
      ? onFinish({ itemId: item.id, correct: false, scored: false, xp: 0, badges: [], mastery: null })
      : result && onFinish({ itemId: item.id, correct: result.correct === true, scored: item.scored && !result.practiceOnly && result.correct !== null, xp: result.xpAwarded ?? 0, badges: result.badges ?? [], mastery: result.mastery ?? null });

  return (
    <div className="bk-rise mt-5">
      {!item.scored && <p className="mb-2 inline-block rounded-pill bg-surface-2 px-3 py-1 text-caption font-semibold text-text-muted">Practice (unscored)</p>}

      {item.type === "mcq" && (
        <>
          <h2 className="text-h3 font-bold text-ink">{p.stem}</h2>
          <div className="mt-4 flex flex-col gap-2" role="radiogroup" aria-label="Answers">
            {p.options.map((o, i) => (
              <button key={i} type="button" role="radio" aria-checked={draft.type === "mcq" && draft.selected === i} disabled={locked || busy} onClick={() => setDraft({ type: "mcq", selected: i })} className={cn("min-h-14 rounded-card border-2 px-4 text-left font-semibold", draft.type === "mcq" && draft.selected === i ? "border-ink bg-ink-soft" : "border-line")}>
                <span className="mr-3 inline-grid size-7 place-items-center rounded-pill bg-surface-2 text-small">{"ABCD"[i]}</span>
                {o}
              </button>
            ))}
          </div>
        </>
      )}

      {item.type === "fill_blank" && (
        <>
          <h2 className="text-h3 font-bold text-ink">
            {p.sentence.split("___")[0]}
            <span className="mx-1 inline-block min-w-16 border-b-4 border-ink text-center">{draft.type === "fill_blank" && draft.text}</span>
            {p.sentence.split("___")[1]}
          </h2>
          <label htmlFor="blank" className="mt-4 block text-small font-semibold">Your answer{p.unit && ` (${p.unit})`}</label>
          <input id="blank" value={draft.type === "fill_blank" ? draft.text : ""} disabled={locked || busy} onChange={(e) => setDraft({ type: "fill_blank", text: e.target.value })} maxLength={60} autoComplete="off" className={field} />
        </>
      )}

      {item.type === "matching" && draft.type === "matching" && (
        <>
          <h2 className="text-h3 font-bold text-ink">{p.instruction || "Match each one"}</h2>
          <ul className="mt-4 space-y-3">
            {p.left.map((l, i) => (
              <li key={i} className="flex items-center gap-3">
                <span className="min-w-0 flex-1 rounded-card bg-surface-2 p-3 font-semibold">{l}</span>
                <label className="sr-only" htmlFor={`m${i}`}>Match for {l}</label>
                <select id={`m${i}`} disabled={locked || busy} value={draft.pairs[i] ?? ""} onChange={(e) => setDraft({ type: "matching", pairs: { ...draft.pairs, [i]: Number(e.target.value) } })} className="min-h-12 flex-1 rounded-card border-2 border-line bg-surface-2 px-3">
                  <option value="" disabled>Choose…</option>
                  {p.right.map((r, j) => <option key={j} value={j}>{r}</option>)}
                </select>
              </li>
            ))}
          </ul>
        </>
      )}

      {item.type === "flashcard" && (
        <>
          <button type="button" onClick={() => setFlipped(true)} className={cn(card, "mt-2 min-h-40 w-full p-6 text-center")}>
            <span className="block text-h3 font-bold text-ink">{flipped ? p.back : p.front}</span>
            {!flipped && <span className="mt-3 block text-small text-text-muted">Tap to see the answer</span>}
          </button>
          {flipped && !result && !kept && (
            <div className="mt-4 grid grid-cols-4 gap-2" role="group" aria-label="How well did you know it?">
              {RATINGS.map(([k, label]) => (
                <button key={k} type="button" disabled={busy} onClick={() => { const d: Draft = { type: "flashcard", rating: k }; setDraft(d); void check(d); }} className={btn("secondary", "md")}>{label}</button>
              ))}
            </div>
          )}
        </>
      )}

      {item.type !== "flashcard" && !locked && item.hints.length > 0 && (
        <div className="mt-4">
          {item.hints.slice(0, hints).map((h, i) => (
            <p key={i} className="mb-2 flex gap-2 rounded-card bg-marigold-soft p-3 text-small text-text"><Icon name="bulb" size={18} className="mt-0.5 shrink-0 text-marigold-text" /> {h}</p>
          ))}
          {hints < Math.min(2, item.hints.length) && (
            <button type="button" onClick={() => setHints(hints + 1)} className={btn("ghost", "sm", "-ml-3")}><Icon name="bulb" size={16} /> Hint</button>
          )}
        </div>
      )}

      {result && item.type !== "flashcard" && (
        <div role="status" className={cn("mt-4 rounded-card p-4", result.correct ? "bg-success-soft" : "bg-retry-soft")}>
          <p className="font-bold text-ink">{result.correct ? "Correct!" : result.finished ? "Not quite." : "Not quite. Have another go."}</p>
          {result.reveal && result.explanation && <p className="mt-1 text-text">{result.explanation}</p>}
          {result.correct && result.explanation && !result.reveal && <p className="mt-1 text-text">{result.explanation}</p>}
          {result.practiceOnly && <p className="mt-1 text-small text-text-muted">This one is for practice and doesn&apos;t count towards your score.</p>}
        </div>
      )}

      {result && item.type !== "flashcard" && (
        reported ? (
          <p role="status" className="mt-4 text-small font-semibold text-success">Thanks. We&apos;ll check this question, and it won&apos;t count against you.</p>
        ) : (
          <button type="button" onClick={() => void report()} className="mt-4 inline-flex items-center gap-1.5 text-small font-semibold text-text-muted underline underline-offset-4">
            <Icon name="flag" size={16} /> I think this answer is wrong
          </button>
        )
      )}

      {kept && (
        <div role="status" className="mt-4 rounded-card bg-info-soft p-4">
          <p className="font-bold text-ink">Saved on this device.</p>
          <p className="mt-1 text-text">You&apos;re offline. We&apos;ll check this answer as soon as you&apos;re back online.</p>
        </div>
      )}

      {error && <p role="alert" className="mt-4 text-small font-semibold text-retry">{error}</p>}

      <div className="mt-6 flex gap-2">
        {!result && !kept && item.type !== "flashcard" && (
          <button type="button" disabled={!response || busy} onClick={() => void check()} className={btn("primary", "md", "flex-1")}>{busy ? "Checking…" : "Check"}</button>
        )}
        {result && !locked && <button type="button" onClick={retry} className={btn("primary", "md", "flex-1")}>Try again</button>}
        {(kept || (result && locked)) && <button type="button" onClick={next} className={btn("primary", "md", "flex-1")}>{last ? "Finish practice" : "Next question"}</button>}
      </div>
    </div>
  );
}
