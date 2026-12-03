"use client";

import { TimeBars } from "@/components/shell/ParentShell";
import { Avatar } from "@/components/ui/Avatar";
import { Icon } from "@/components/ui/Icon";
import { Link } from "@/i18n/navigation";
import { btn, card, cn } from "@/lib/cn";
import { BAND_LABEL } from "@/lib/demo/data";
import { LIVE } from "@/lib/api/auth";
import { useFamily } from "@/lib/parent/useFamily";

// S-PAR-01 · Family overview. Honest tone, no sibling comparisons, no gamified parent UI.
function weekLabel(s?: { periodStart: string; periodEnd: string }) {
  if (!s) return "This week";
  const f = (d: string) => new Date(`${d}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "long" });
  return `This week, ${f(s.periodStart)} – ${f(s.periodEnd)}.`;
}

export default function FamilyOverview() {
  const { children, stats, summaries, loading, error } = useFamily();

  return (
    <div>
      <h1 className="text-h2 font-bold text-ink lg:text-h1">Your family</h1>
      <p className="mt-1 text-text-muted">{LIVE ? weekLabel(Object.values(summaries)[0]) : "This week, 23–29 November."}</p>
      {loading && <p role="status" className="mt-4 text-text-muted">Loading your family…</p>}
      {error && <p role="alert" className="mt-4 font-semibold text-retry">{error}</p>}
      {LIVE && !loading && !error && children.length === 0 && <p className="mt-4 text-text-muted">No children yet. Add one to see their week here.</p>}

      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        <section className="flex flex-col gap-4 lg:col-span-7" aria-label="Children">
          {children.map((c) => {
            const s = stats[c.id];
            if (!s) return null;
            const total = s.minutes.reduce((a, b) => a + b, 0);
            return (
              <article key={c.id} className={cn(card, "p-5")}>
                <div className="flex items-center gap-3">
                  <Avatar profile={c} size={48} />
                  <div className="flex-1">
                    <h2 className="text-h4 font-bold text-ink">{c.name}</h2>
                    <p className="text-small text-text-muted">
                      {BAND_LABEL[c.band]} · {c.className}
                    </p>
                  </div>
                  <Link href={`/parent/child/${c.id}`} className={btn("secondary", "sm")}>
                    Open <Icon name="chevronRight" size={16} />
                  </Link>
                </div>
                <div className="mt-4 grid grid-cols-3 gap-3 text-center sm:grid-cols-[1fr_1fr_1fr_2fr] sm:text-left">
                  <div>
                    <p className="font-display text-h3 font-bold text-ink tabular-nums">{s.mastered}</p>
                    <p className="text-caption text-text-muted">skills mastered</p>
                  </div>
                  <div>
                    <p className="font-display text-h3 font-bold text-ink tabular-nums">{s.journeys}</p>
                    <p className="text-caption text-text-muted">journeys</p>
                  </div>
                  <div>
                    <p className="font-display text-h3 font-bold text-ink tabular-nums">
                      {Math.floor(total / 60)}h {total % 60}m
                    </p>
                    <p className="text-caption text-text-muted">active time</p>
                  </div>
                  <div className="col-span-3 sm:col-span-1">
                    <TimeBars minutes={s.minutes} height={52} />
                  </div>
                </div>
                {(s.needsHelp || s.flags > 0) && (
                  <div className="mt-4 flex flex-wrap gap-2">
                    {s.needsHelp && (
                      <span className="inline-flex items-center gap-1.5 rounded-pill bg-retry-soft px-3 py-1 text-small font-semibold text-retry">
                        <Icon name="bulb" size={16} /> Needs help: {s.needsHelp}
                      </span>
                    )}
                    {s.flags > 0 && (
                      <span className="inline-flex items-center gap-1.5 rounded-pill bg-info-soft px-3 py-1 text-small font-semibold text-info">
                        <Icon name="flag" size={16} /> {s.flags} safety flag
                      </span>
                    )}
                  </div>
                )}
              </article>
            );
          })}
          <Link href="/parent/add-child" className={cn(card, "flex min-h-16 items-center justify-center gap-2 border-dashed font-semibold text-ink hover:bg-surface-2")}>
            <Icon name="plus" /> Add a child
          </Link>
        </section>

        <aside className="flex flex-col gap-4 lg:col-span-5">
          <section className={cn(card, "p-5")}>
            <div className="flex items-center justify-between">
              <h2 className="text-h4 font-bold text-ink">This week&apos;s report</h2>
              {!LIVE && <span className="text-caption text-text-muted">Emailed Sun 6 Dec</span>}
            </div>
            {LIVE && <p className="mt-2 text-small text-text-muted">A summary for each child, and the same one we email every Sunday evening.</p>}
            {!LIVE && <ul className="mt-4 space-y-3 text-small">
              <li className="flex gap-2"><Icon name="check" size={18} className="mt-0.5 shrink-0 text-success" /> Aarav mastered 3 skills, including Food chains.</li>
              <li className="flex gap-2"><Icon name="bulb" size={18} className="mt-0.5 shrink-0 text-marigold-text" /> Fractions need a little more practice. An offline idea: cut a roti into 3 and 4 pieces and compare.</li>
              <li className="flex gap-2"><Icon name="check" size={18} className="mt-0.5 shrink-0 text-success" /> Meera finished 6 adventures and earned 2 stickers.</li>
              <li className="flex gap-2"><Icon name="info" size={18} className="mt-0.5 shrink-0 text-info" /> Riya tried a blocked topic once. Details are in her safety flags.</li>
            </ul>}
            <Link href="/parent/reports" className={btn("secondary", "md", "mt-4 w-full")}>
              Read the full report
            </Link>
          </section>
          <section className={cn(card, "p-5")}>
            <h2 className="text-h4 font-bold text-ink">Family &amp; consent</h2>
            <ul className="mt-3 divide-y divide-line">
              {children.map((c) => (
                <li key={c.id} className="flex items-center justify-between py-2.5">
                  <span className="flex items-center gap-2 font-semibold">
                    <Avatar profile={c} size={28} /> {c.name}
                  </span>
                  <span className="inline-flex items-center gap-1 text-small font-semibold text-success">
                    <Icon name="shield" size={16} /> {stats[c.id]?.consent === "pending" ? "Consent pending" : "Consent active"}
                  </span>
                </li>
              ))}
            </ul>
          </section>
          <Link href="/app" className={cn(card, "flex items-center gap-3 p-5 hover:bg-surface-2")}>
            <span className="grid size-11 place-items-center rounded-card bg-ink text-surface">
              <Icon name="book" />
            </span>
            <span className="flex-1">
              <span className="block font-bold text-ink">My learning</span>
              <span className="block text-small text-text-muted">Switch to your own learner profile</span>
            </span>
            <Icon name="chevronRight" className="text-text-muted" />
          </Link>
        </aside>
      </div>
    </div>
  );
}
