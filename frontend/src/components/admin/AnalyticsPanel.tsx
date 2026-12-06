"use client";

import { useEffect, useState } from "react";

import { Chip } from "@/components/ui/Overlay";
import { analyticsSummary, eventRows, humanize, returnRate, type AnalyticsSummary } from "@/lib/api/admin";
import { problemMessage } from "@/lib/api/auth";
import { card, cn } from "@/lib/cn";

const PERIODS = [7, 30, 90] as const;

/** How the product is used: learners, how many came back, and each event per day. Counts only, no names. */
export function AnalyticsPanel() {
  const [days, setDays] = useState<number>(7);
  const [data, setData] = useState<AnalyticsSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    analyticsSummary(days).then((r) => {
      if (!alive) return;
      if (r.ok) {
        setData(r.data);
        setError(null);
      } else setError(problemMessage(r.problem));
    });
    return () => {
      alive = false;
    };
  }, [days]);

  const rate = data ? returnRate(data) : null;
  const rows = data ? eventRows(data) : [];

  return (
    <div>
      <h1 className="text-h2 font-bold text-ink">Analytics</h1>
      <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Period">
        {PERIODS.map((p) => (
          <Chip key={p} selected={days === p} onClick={() => setDays(p)}>
            Last {p} days
          </Chip>
        ))}
      </div>
      {error && (
        <p role="alert" className="mt-4 rounded-card bg-warning-soft p-4 text-small text-text">
          {error}
        </p>
      )}
      {data && (
        <>
          <p className="mt-4 text-small text-text-muted">
            {data.periodStart} to {data.periodEnd}
          </p>
          <dl className="mt-2 grid gap-3 sm:grid-cols-3">
            <Tile label="Active learners" value={String(data.activeLearners)} />
            <Tile label="Came back on another day" value={String(data.returningLearners)} />
            <Tile label="Return rate" value={rate === null ? "–" : `${rate}%`} />
          </dl>
          <section className="mt-6" aria-labelledby="events">
            <h2 id="events" className="text-h4 font-bold text-ink">
              Events
            </h2>
            {rows.length === 0 ? (
              <p className="mt-2 text-text-muted">No events in this period.</p>
            ) : (
              <ul className="mt-3 space-y-3">
                {rows.map((r) => {
                  const peak = Math.max(1, ...r.days.map((d) => d.count));
                  return (
                    <li key={r.name} className={cn(card, "p-4")}>
                      <div className="flex items-baseline justify-between gap-3">
                        <h3 className="font-display font-bold text-ink">{humanize(r.name)}</h3>
                        <span className="font-semibold text-text">{r.total}</span>
                      </div>
                      <div className="mt-2 flex h-12 items-end gap-0.5" aria-hidden="true">
                        {r.days.map((d) => (
                          <span key={d.date} title={`${d.date}: ${d.count}`} className="min-w-0.5 flex-1 rounded-t bg-ink" style={{ height: `${Math.max(4, (d.count / peak) * 100)}%` }} />
                        ))}
                      </div>
                      <p className="sr-only">
                        {r.days.map((d) => `${d.date}: ${d.count}`).join(", ")}
                      </p>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>
        </>
      )}
    </div>
  );
}

function Tile({ label, value }: { label: string; value: string }) {
  return (
    <div className={cn(card, "p-4")}>
      <dt className="text-small text-text-muted">{label}</dt>
      <dd className="mt-1 font-display text-h2 font-bold text-ink">{value}</dd>
    </div>
  );
}
