"use client";

import { useState } from "react";

import { Icon } from "@/components/ui/Icon";
import { problemMessage } from "@/lib/api/auth";
import { promptOf, submitAttempt, type AttemptResult, type ItemView } from "@/lib/api/studio";
import { btn, cn } from "@/lib/cn";

const MIN = 20;
const MAX = 600;
const newKey = () => crypto.randomUUID();

/** Explain it back (the Create step): the learner's own words, read and scored by the server. */
export function LiveExplain({ sessionId, item, onDone }: { sessionId: string; item: ItemView; onDone: (r: AttemptResult) => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AttemptResult | null>(null);
  const len = text.trim().length;
  const g = result?.grading;

  async function submit() {
    setBusy(true);
    setError(null);
    const r = await submitAttempt({ sessionId, itemId: item.id, attemptNo: 1, response: { text: text.trim() }, hintsUsed: 0 }, newKey());
    setBusy(false);
    if (r.ok) setResult(r.data);
    else setError(problemMessage(r.problem));
  }

  return (
    <div>
      <h2 className="text-h3 font-bold text-ink">{promptOf(item).question}</h2>
      <p className="mt-1 text-small text-text-muted">Explaining something in your own words is the best test of understanding.</p>
      <label htmlFor="explain" className="mt-5 block text-small font-semibold">Your explanation</label>
      <textarea
        id="explain"
        value={text}
        disabled={!!result || busy}
        maxLength={MAX}
        rows={5}
        onChange={(e) => setText(e.target.value)}
        aria-describedby="explain-count"
        className="mt-1.5 w-full rounded-card border-2 border-line bg-surface-2 p-3 text-body-lg outline-none focus:border-ink"
      />
      <p id="explain-count" className={cn("mt-1 text-right text-caption tabular-nums", len > 0 && len < MIN ? "text-retry" : "text-text-muted")}>
        {len}/{MAX} {len > 0 && len < MIN && `· at least ${MIN} characters`}
      </p>

      {g?.support && (
        <div role="status" className="bk-rise mt-4 rounded-card border border-line bg-surface p-5">
          <p className="font-bold text-ink">We are here for you</p>
          <p className="mt-2 text-text">{g.support.message}</p>
          <ul className="mt-3 space-y-1 text-text">
            {g.support.helplines.map((h) => (
              <li key={h.number}>
                {h.name}: <strong>{h.number}</strong>
              </li>
            ))}
          </ul>
        </div>
      )}

      {g && !g.support && (
        <div className="bk-rise mt-4 rounded-card border border-line bg-surface p-5" aria-live="polite">
          <div className="flex items-center justify-between">
            <p className="font-bold text-ink">Feedback</p>
            {g.score !== null && (
              <span className="flex items-center gap-1.5" aria-label={`${g.score} of 3`}>
                {[0, 1, 2].map((i) => <span key={i} className={cn("size-4 rounded-pill", i < (g.score ?? 0) ? "bg-success" : "border-2 border-line-strong")} />)}
              </span>
            )}
          </div>
          {g.strengths && (<><p className="mt-3 text-small font-bold text-success">What you got right</p><p className="text-text">{g.strengths}</p></>)}
          {g.improvement && (<><p className="mt-3 text-small font-bold text-marigold-text">One thing to add</p><p className="text-text">{g.improvement}</p></>)}
          <p className="mt-3 inline-block rounded-pill bg-surface-2 px-2.5 py-0.5 text-caption font-semibold text-text-muted">
            Made with AI · {g.counted ? "graded" : "practice feedback, doesn't count"}
          </p>
        </div>
      )}
      {error && <p role="alert" className="mt-4 text-small font-semibold text-retry">{error}</p>}

      <div className="mt-6">
        {!result ? (
          <button type="button" disabled={len < MIN || busy} onClick={() => void submit()} aria-busy={busy} className={btn("primary", "md", "w-full")}>
            {busy ? "Reading your answer…" : "Submit for feedback"}
          </button>
        ) : (
          <button type="button" onClick={() => onDone(result)} className={btn("primary", "md", "w-full")}>
            Continue <Icon name="arrowRight" size={18} />
          </button>
        )}
      </div>
    </div>
  );
}
