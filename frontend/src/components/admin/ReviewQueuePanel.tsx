"use client";

import { useCallback, useEffect, useState } from "react";

import { Chip } from "@/components/ui/Overlay";

import { ReviewPreview } from "./ReviewPreview";
import { claimTask, decideTask, humanize, needsNotes, reviewQueue, TASK_STATUSES, type ReviewQueue, type ReviewTask, type TaskStatus } from "@/lib/api/admin";
import { problemMessage } from "@/lib/api/auth";
import { btn, card, cn } from "@/lib/cn";

/** Journeys waiting for a reviewer: claim one, then approve it or reject it with a note. */
export function ReviewQueuePanel() {
  const [status, setStatus] = useState<TaskStatus>("open");
  const [reason, setReason] = useState<string | null>(null);
  const [data, setData] = useState<ReviewQueue | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    let alive = true;
    reviewQueue(status, reason).then((r) => {
      if (!alive) return;
      if (r.ok) {
        setData(r.data);
        setError(null);
      } else setError(problemMessage(r.problem));
    });
    return () => {
      alive = false;
    };
  }, [status, reason, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);

  return (
    <div>
      <h1 className="text-h2 font-bold text-ink">Review queue</h1>
      <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Status">
        {TASK_STATUSES.map((s) => (
          <Chip key={s} selected={status === s} onClick={() => setStatus(s)}>
            {humanize(s)}
          </Chip>
        ))}
      </div>
      {data && Object.keys(data.counts).length > 0 && (
        <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Reason">
          <Chip selected={reason === null} onClick={() => setReason(null)}>
            All reasons
          </Chip>
          {Object.entries(data.counts).map(([k, n]) => (
            <Chip key={k} selected={reason === k} onClick={() => setReason(reason === k ? null : k)}>
              {humanize(k)} · {n}
            </Chip>
          ))}
        </div>
      )}
      {error && (
        <p role="alert" className="mt-4 rounded-card bg-warning-soft p-4 text-small text-text">
          {error}
        </p>
      )}
      <ul className="mt-4 space-y-3">
        {data?.tasks.map((t) => <TaskRow key={t.id} task={t} onChanged={reload} />)}
      </ul>
      {data && data.tasks.length === 0 && !error && <p className="mt-6 text-text-muted">Nothing here.</p>}
    </div>
  );
}

function TaskRow({ task, onChanged }: { task: ReviewTask; onChanged: () => void }) {
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [reading, setReading] = useState(false);

  const run = async (fn: () => ReturnType<typeof claimTask>) => {
    setBusy(true);
    const r = await fn();
    setBusy(false);
    if (r.ok) {
      setError(null);
      onChanged();
    } else {
      setError(problemMessage(r.problem));
      // Someone else may have picked it up: show what the queue says now.
      onChanged();
    }
  };

  const decide = (d: "approve" | "reject") => {
    if (needsNotes(d) && !notes.trim()) return setError("Say what is wrong, so the author can fix it.");
    void run(() => decideTask(task.id, d, notes));
  };

  return (
    <li className={cn(card, "p-4")}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-display font-bold text-ink">{task.title}</h2>
          <p className="mt-1 text-small text-text-muted">
            Band {task.band} · {task.language.toUpperCase()} · version {task.journeyVersion} · {humanize(task.source)}
            {task.confidence != null && ` · confidence ${Math.round(task.confidence * 100)}%`}
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <span className="rounded-pill bg-info-soft px-2 py-0.5 text-caption font-semibold text-info">{humanize(task.reason)}</span>
          <span className="rounded-pill bg-surface-2 px-2 py-0.5 text-caption font-semibold text-text-muted">Priority {task.priority}</span>
        </div>
      </div>
      {task.decisionNotes && <p className="mt-2 text-small text-text">Note: {task.decisionNotes}</p>}
      <button type="button" aria-expanded={reading} className={cn(btn("ghost", "sm"), "mt-3")} onClick={() => setReading((r) => !r)}>
        {reading ? "Hide the journey" : "Read the journey"}
      </button>
      {reading && <ReviewPreview journeyId={task.journeyId} />}
      {task.status === "open" && (
        <button type="button" disabled={busy} className={cn(btn("secondary", "sm"), "mt-3")} onClick={() => void run(() => claimTask(task.id))}>
          Claim
        </button>
      )}
      {task.status === "in_progress" && (
        <div className="mt-3">
          <label className="block text-small font-semibold text-text" htmlFor={`n-${task.id}`}>
            Note for the author (needed to reject)
          </label>
          <textarea id={`n-${task.id}`} value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} maxLength={2000} className="mt-1 w-full rounded-card border-2 border-line bg-surface p-2 outline-none focus:border-ink" />
          <div className="mt-2 flex gap-2">
            <button type="button" disabled={busy} className={btn("primary", "sm")} onClick={() => decide("approve")}>
              Approve
            </button>
            <button type="button" disabled={busy} className={btn("danger", "sm")} onClick={() => decide("reject")}>
              Reject
            </button>
          </div>
        </div>
      )}
      {error && (
        <p role="alert" className="mt-2 text-small text-danger">
          {error}
        </p>
      )}
    </li>
  );
}
