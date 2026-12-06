"use client";

import { useCallback, useEffect, useState } from "react";

import { Chip } from "@/components/ui/Overlay";
import { acknowledgeCase, byUrgency, caseInbox, closeCase, dueText, humanize, RESOLUTIONS, type CaseInbox, type Resolution, type SafetyCase } from "@/lib/api/admin";
import { problemMessage } from "@/lib/api/auth";
import { btn, card, cn } from "@/lib/cn";

const nowMs = () => Date.now();

/** Safety cases, most urgent first: acknowledge one, then close it with what was done. */
export function CaseInboxPanel() {
  const [closed, setClosed] = useState(false);
  const [data, setData] = useState<CaseInbox | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    let alive = true;
    caseInbox(closed).then((r) => {
      if (!alive) return;
      if (r.ok) {
        setData(r.data);
        setError(null);
      } else setError(problemMessage(r.problem));
    });
    return () => {
      alive = false;
    };
  }, [closed, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  const cases = data ? [...data.cases].sort(byUrgency) : [];

  return (
    <div>
      <h1 className="text-h2 font-bold text-ink">Safety cases</h1>
      <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Show">
        <Chip selected={!closed} onClick={() => setClosed(false)}>
          Open
        </Chip>
        <Chip selected={closed} onClick={() => setClosed(true)}>
          Closed
        </Chip>
      </div>
      {data && data.overdue > 0 && !closed && (
        <p role="status" className="mt-4 rounded-card bg-danger-soft p-3 font-semibold text-danger">
          {data.overdue} overdue
        </p>
      )}
      {error && (
        <p role="alert" className="mt-4 rounded-card bg-warning-soft p-4 text-small text-text">
          {error}
        </p>
      )}
      <ul className="mt-4 space-y-3">
        {cases.map((c) => (
          <CaseRow key={c.id} item={c} onChanged={reload} />
        ))}
      </ul>
      {data && cases.length === 0 && !error && <p className="mt-6 text-text-muted">No cases.</p>}
    </div>
  );
}

function CaseRow({ item, onChanged }: { item: SafetyCase; onChanged: () => void }) {
  const [resolution, setResolution] = useState<Resolution>("no_issue");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async (fn: () => Promise<{ ok: boolean; problem?: Parameters<typeof problemMessage>[0] }>) => {
    setBusy(true);
    const r = await fn();
    setBusy(false);
    setError(r.ok || !r.problem ? null : problemMessage(r.problem));
    onChanged();
  };

  return (
    <li className={cn(card, "p-4", item.overdue && "border-danger")}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-display font-bold text-ink">{humanize(item.category)}</h2>
          <p className="mt-1 text-small text-text-muted">
            {humanize(item.source)} · {humanize(item.status)}
            {item.status !== "closed" && ` · ${dueText(item.slaDueAt, nowMs())}`}
          </p>
        </div>
        <span className={cn("rounded-pill px-2 py-0.5 text-caption font-bold", item.priority === "P1" ? "bg-danger-soft text-danger" : "bg-surface-2 text-text-muted")}>{item.priority}</span>
      </div>
      {item.description && <p className="mt-2 text-text">{item.description}</p>}
      {item.resolution && <p className="mt-2 text-small text-text-muted">Resolved: {humanize(item.resolution)}</p>}
      {item.status === "open" && (
        <button type="button" disabled={busy} className={cn(btn("secondary", "sm"), "mt-3")} onClick={() => void run(() => acknowledgeCase(item.id))}>
          Acknowledge
        </button>
      )}
      {(item.status === "acknowledged" || item.status === "actioned") && (
        <div className="mt-3 flex flex-wrap items-end gap-2">
          <label className="text-small font-semibold text-text">
            What was done
            <select value={resolution} onChange={(e) => setResolution(e.target.value as Resolution)} className="mt-1 block min-h-11 rounded-card border-2 border-line bg-surface px-2">
              {RESOLUTIONS.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </select>
          </label>
          <button type="button" disabled={busy} className={btn("primary", "sm")} onClick={() => void run(() => closeCase(item.id, resolution))}>
            Close case
          </button>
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
