"use client";

import { useState } from "react";

import { MasteryRing, masteryState, MASTERY_LABEL } from "@/components/brand/MasteryRing";
import { ChildControls } from "@/components/parent/ChildControls";
import { TimeBars } from "@/components/shell/ParentShell";
import { Avatar } from "@/components/ui/Avatar";
import { Icon } from "@/components/ui/Icon";
import { Link } from "@/i18n/navigation";
import { card, cn } from "@/lib/cn";
import { ACTIVITY_LOG, BAND_LABEL, CHILD_STATS, PROFILES, SKILLS } from "@/lib/demo/data";
import { useDemo } from "@/lib/demo/store";
import { LIVE } from "@/lib/api/auth";
import { useFamily } from "@/lib/parent/useFamily";

const DEMO_TABS = ["Progress", "Activity", "Conversations", "Controls"] as const;
// Live: progress, activity and conversation views are not wired yet, so only Controls is offered.
const LIVE_TABS = ["Controls"] as const;
type Tab = (typeof DEMO_TABS)[number];

export function ChildDetail({ id }: { id: string }) {
  const family = useFamily();
  const TABS: readonly Tab[] = LIVE ? LIVE_TABS : DEMO_TABS;
  const child = (LIVE ? family.children : PROFILES).find((p) => p.id === id && p.role === "child") ?? (LIVE ? undefined : PROFILES[0]);
  const stats = (LIVE ? family.stats[id] : CHILD_STATS[id]) ?? { id, mastered: 0, journeys: 0, minutes: [0, 0, 0, 0, 0, 0, 0], flags: 0, consent: "active" as const };
  const demo = useDemo();
  const [tab, setTab] = useState<Tab>(LIVE ? "Controls" : "Progress");
  const counts = {
    mastered: SKILLS.filter((s) => masteryState(s.score, s.fading) === "mastered").length,
    practising: SKILLS.filter((s) => masteryState(s.score) === "practising").length,
    help: SKILLS.filter((s) => masteryState(s.score) === "learning").length,
  };

  if (!child) {
    return (
      <div>
        <Link href="/parent" className="inline-flex min-h-11 items-center gap-1 text-small font-semibold text-text-muted hover:text-ink">
          <Icon name="arrowLeft" size={18} /> Family
        </Link>
        <p role={family.error ? "alert" : "status"} className="mt-4 text-text-muted">{family.loading ? "Loading…" : (family.error ?? "We couldn't find that child.")}</p>
      </div>
    );
  }

  return (
    <div>
      <Link href="/parent" className="inline-flex min-h-11 items-center gap-1 text-small font-semibold text-text-muted hover:text-ink">
        <Icon name="arrowLeft" size={18} /> Family
      </Link>
      <div className="mt-2 flex items-center gap-4">
        <Avatar profile={child} size={64} />
        <div>
          <h1 className="text-h2 font-bold text-ink">{child.name}</h1>
          <p className="text-text-muted">
            {BAND_LABEL[child.band]} · {child.className}
          </p>
        </div>
      </div>

      <div role="tablist" aria-label={`${child.name}'s details`} className="bk-scroll-x -mx-4 mt-6 flex gap-1 overflow-x-auto border-b border-line px-4">
        {TABS.map((t) => (
          <button
            key={t}
            type="button"
            role="tab"
            id={`tab-${t}`}
            aria-selected={tab === t}
            aria-controls={`panel-${t}`}
            onClick={() => setTab(t)}
            onKeyDown={(e) => {
              const i = TABS.indexOf(t);
              if (e.key === "ArrowRight") setTab(TABS[(i + 1) % TABS.length] ?? t);
              if (e.key === "ArrowLeft") setTab(TABS[(i + TABS.length - 1) % TABS.length] ?? t);
            }}
            tabIndex={tab === t ? 0 : -1}
            className={cn("-mb-px min-h-12 shrink-0 border-b-3 px-4 font-semibold", tab === t ? "border-ink text-ink" : "border-transparent text-text-muted hover:text-text")}
          >
            {t}
          </button>
        ))}
      </div>

      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`} className="bk-fade mt-6">
        {tab === "Progress" && (
          <div className="grid gap-4 lg:grid-cols-12">
            <section className={cn(card, "p-5 lg:col-span-7")}>
              <h2 className="text-h4 font-bold text-ink">Skills</h2>
              <div className="mt-4 grid grid-cols-3 gap-3">
                {[
                  ["Mastered", counts.mastered, "bg-success-soft text-success"],
                  ["Practising", counts.practising, "bg-info-soft text-info"],
                  ["Needs help", counts.help, "bg-retry-soft text-retry"],
                ].map(([label, n, tone]) => (
                  <div key={label as string} className={cn("rounded-card p-3", tone as string)}>
                    <p className="font-display text-h2 font-bold tabular-nums">{n}</p>
                    <p className="text-small font-semibold">{label}</p>
                  </div>
                ))}
              </div>
              <ul className="mt-4 divide-y divide-line">
                {SKILLS.filter((s) => s.score !== null).map((s) => (
                  <li key={s.id} className="flex items-center gap-3 py-2.5">
                    <MasteryRing score={s.score} state={masteryState(s.score, s.fading)} size={32} />
                    <span className="flex-1 text-small font-semibold">{s.name}</span>
                    <span className="text-caption text-text-muted">{MASTERY_LABEL[masteryState(s.score, s.fading)]}</span>
                  </li>
                ))}
              </ul>
            </section>
            <div className="flex flex-col gap-4 lg:col-span-5">
              <section className={cn(card, "border-retry/40 bg-retry-soft p-5")}>
                <h2 className="flex items-center gap-2 text-h4 font-bold text-ink">
                  <Icon name="bulb" /> Where {child.name} is stuck
                </h2>
                <p className="mt-2 text-text">
                  <strong>Comparing fractions</strong> (mastery 48). Two wrong answers on unlike denominators.
                </p>
                <p className="mt-3 text-small font-semibold text-text">Try together</p>
                <ul className="mt-1 space-y-1 text-small text-text">
                  <li>· The &ldquo;Comparing fractions&rdquo; bar-model journey (12 min)</li>
                  <li>· Offline: cut two rotis into 3 and 4 pieces and compare one piece of each.</li>
                </ul>
              </section>
              <section className={cn(card, "p-5")}>
                <h2 className="text-h4 font-bold text-ink">Explored topics</h2>
                <ul className="mt-3 flex flex-wrap gap-2">
                  {["Monsoon", "Sea forts", "Planets", "Digestion"].map((t) => (
                    <li key={t} className="rounded-pill bg-surface-2 px-3 py-1 text-small font-semibold">
                      {t}
                    </li>
                  ))}
                </ul>
              </section>
              <section className={cn(card, "p-5")}>
                <h2 className="text-h4 font-bold text-ink">Safety flags</h2>
                {stats.flags ? (
                  <div className="mt-3 rounded-card bg-info-soft p-3 text-small">
                    <p className="font-semibold text-text">Blocked topic attempt · Thu 26 Nov</p>
                    <p className="mt-1 text-text-muted">{child.name} searched for a topic in the &ldquo;Violence&rdquo; category. Nothing was shown. You might ask what made them curious.</p>
                  </div>
                ) : (
                  <p className="mt-2 flex items-center gap-2 text-small text-success">
                    <Icon name="shield" size={18} /> No flags this week.
                  </p>
                )}
              </section>
            </div>
          </div>
        )}

        {tab === "Activity" && (
          <div className="grid gap-4 lg:grid-cols-12">
            <section className={cn(card, "p-5 lg:col-span-5")}>
              <h2 className="text-h4 font-bold text-ink">Time per day</h2>
              <p className="text-small text-text-muted">Last 7 days · limit {demo.controls[child.id]?.minutes} min</p>
              <div className="mt-4">
                <TimeBars minutes={stats.minutes} height={140} />
              </div>
            </section>
            <section className="lg:col-span-7">
              <ol className="space-y-4">
                {ACTIVITY_LOG.map((d) => (
                  <li key={d.day}>
                    <h3 className="text-small font-bold text-text-muted">{d.day}</h3>
                    <ul className="mt-2 space-y-2">
                      {d.items.map((it) => (
                        <li key={it.title} className={cn(card, "flex items-center justify-between gap-3 p-4")}>
                          <span>
                            <span className="block font-semibold text-text">{it.title}</span>
                            <span className="block text-caption text-text-muted">{it.minutes} min</span>
                          </span>
                          <span className="rounded-pill bg-surface-2 px-3 py-1 text-caption font-semibold text-text">{it.result}</span>
                        </li>
                      ))}
                    </ul>
                  </li>
                ))}
              </ol>
            </section>
          </div>
        )}

        {tab === "Conversations" && (
          <section className={cn(card, "max-w-2xl p-6")}>
            {child.band === "13-17" ? (
              demo.controls[child.id]?.review ? (
                <>
                  <p className="rounded-card bg-info-soft p-3 text-small font-semibold text-info">{child.name} is notified that you can see this.</p>
                  <ul className="mt-4 space-y-3">
                    <li className="rounded-card border border-line p-4">
                      <p className="text-caption text-text-muted">How do vaccines work? · Step 2</p>
                      <p className="mt-1 font-semibold">Q: Why do some vaccines need two doses?</p>
                      <p className="mt-1 text-small text-text">A: The second dose strengthens immune memory so protection lasts longer.</p>
                    </li>
                  </ul>
                </>
              ) : (
                <>
                  <h2 className="text-h4 font-bold text-ink">Conversation review is off</h2>
                  <p className="mt-2 text-text-muted">{child.name}&apos;s questions are private. You can turn on review in Controls; {child.name} will be told.</p>
                </>
              )
            ) : (
              <>
                <h2 className="text-h4 font-bold text-ink">No conversations</h2>
                <p className="mt-2 text-text-muted">Children under 13 don&apos;t ask AI follow-up questions. They learn from reviewed lessons and practice only.</p>
              </>
            )}
          </section>
        )}

        {tab === "Controls" && (
          <div className="max-w-2xl">
            <ChildControls child={child} />
          </div>
        )}
      </div>
    </div>
  );
}
