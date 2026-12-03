"use client";

import { useEffect, useState } from "react";

import { Icon } from "@/components/ui/Icon";
import { problemMessage } from "@/lib/api/auth";
import { askFollowup, exchangeOf, exchangesOf, listFollowups, type Exchange } from "@/lib/api/studio";
import { btn, cn } from "@/lib/cn";

/** Ask about this step: answered by the AI under the daily allowance the server keeps. */
export function LiveAsk({ sessionId, step, hint }: { sessionId: string; step: number; hint?: string }) {
  const [q, setQ] = useState("");
  const [log, setLog] = useState<Exchange[]>([]);
  const [quota, setQuota] = useState<{ used: number; limit: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    void listFollowups(sessionId).then((r) => {
      if (cancelled) return;
      if (r.ok) {
        setLog(exchangesOf(r.data));
        setQuota({ used: r.data.usedToday, limit: r.data.limit });
      } else setError(problemMessage(r.problem));
    });
    return () => {
      cancelled = true;
    };
  }, [sessionId]);

  const left = quota ? Math.max(quota.limit - quota.used, 0) : null;
  const off = quota?.limit === 0;

  async function ask(mode: "ask" | "explain_another_way") {
    if (busy || (mode === "ask" && !q.trim())) return;
    setBusy(true);
    setError(null);
    const r = await askFollowup(sessionId, step, mode === "ask" ? q : "", mode);
    setBusy(false);
    if (!r.ok) return setError(problemMessage(r.problem));
    const ex = exchangeOf(r.data);
    setLog((l) => [...l, mode === "explain_another_way" ? { ...ex, question: "Explain it another way" } : ex]);
    setQuota({ used: r.data.usedToday, limit: r.data.limit });
    if (r.data.followup.status === "answered") setQ("");
  }

  return (
    <div>
      <div className="flex items-center justify-between">
        <h2 className="font-bold text-ink">Ask about this step</h2>
        {quota && !off && <span className="text-caption font-semibold text-text-muted tabular-nums">{left}/{quota.limit} left today</span>}
      </div>

      <ul className="mt-3 max-h-[50dvh] space-y-3 overflow-y-auto" aria-live="polite">
        {log.length === 0 && <li className="rounded-card bg-surface-2 p-3 text-small text-text-muted">Your questions about this journey appear here.</li>}
        {log.map((x) => (
          <li key={x.id} className={cn("rounded-card border p-3", x.kind === "safety" ? "border-info bg-info-soft" : "border-line")}>
            {x.question && <p className="text-small font-bold text-text">Q: {x.question}</p>}
            <p className="mt-1 text-small text-text">{x.body}</p>
            {x.helplines.length > 0 && (
              <ul className="mt-2 space-y-1 text-small font-semibold text-ink">
                {x.helplines.map((h) => <li key={h.number}>{h.name}: {h.number}</li>)}
              </ul>
            )}
            {x.kind === "answer" && <p className="mt-2 text-caption font-semibold text-text-muted">Made with AI</p>}
          </li>
        ))}
        {busy && <li className="bk-pulse h-16 rounded-card bg-surface-2" aria-label="Thinking" />}
      </ul>

      {error && <p role="alert" className="mt-3 text-small font-semibold text-retry">{error}</p>}
      {off && <p className="mt-3 text-small text-text-muted">Questions to the AI are turned off for this profile.</p>}

      <form className="mt-3" onSubmit={(e) => { e.preventDefault(); void ask("ask"); }}>
        <label htmlFor="ask-q" className="sr-only">Your question</label>
        <textarea
          id="ask-q"
          value={q}
          maxLength={200}
          rows={2}
          disabled={off || left === 0}
          onChange={(e) => setQ(e.target.value)}
          placeholder={left === 0 ? "You've used today's questions. Back tomorrow." : (hint ?? "Ask about this step")}
          className="w-full rounded-card border-2 border-line bg-surface-2 p-3 text-small outline-none focus:border-ink disabled:opacity-60"
        />
        <div className="mt-2 flex items-center justify-between gap-2">
          <span className="text-caption text-text-faint tabular-nums">{q.length}/200</span>
          <div className="flex gap-2">
            <button type="button" disabled={busy || off || left === 0} onClick={() => void ask("explain_another_way")} className={btn("secondary", "sm")}>
              <Icon name="refresh" size={16} /> Another way
            </button>
            <button type="submit" disabled={!q.trim() || busy || off || left === 0} className={btn("primary", "sm")}>Ask</button>
          </div>
        </div>
      </form>
      <p className="mt-3 text-caption text-text-faint">Answers are made by AI and can be wrong. Check with your teacher or a book.</p>
    </div>
  );
}
