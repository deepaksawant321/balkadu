"use client";

import { useState } from "react";

import { JourneyRing } from "@/components/brand/JourneyRing";
import { GoalRing, XpBar } from "@/components/learning/Cards";
import { Icon } from "@/components/ui/Icon";
import { Sheet, Switch } from "@/components/ui/Overlay";
import { card, cn } from "@/lib/cn";
import { BADGES, DAYS, type Badge } from "@/lib/demo/data";
import { levelOf, useDemo, XP_PER_LEVEL } from "@/lib/demo/store";
import { LIVE } from "@/lib/api/auth";
import { markBadgeSeen } from "@/lib/api/learner";
import { useRewards } from "@/lib/learner/useLearnerData";

const nice = (iso: string) => new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short" });

// S-RWD-01 · Rewards & progress. No leaderboard anywhere.
export default function RewardsPage() {
  const demo = useDemo();
  const live = useRewards();
  const r = live.data;
  const demoLevel = levelOf(demo.xp);
  const level = LIVE ? (r?.level.level ?? 1) : demoLevel.level;
  const into = LIVE ? (r?.level.xpIntoLevel ?? 0) : demoLevel.into;
  // `xpForNext` is what the whole level needs, so progress is xpIntoLevel / xpForNext.
  const levelXp = LIVE ? Math.max(r?.level.xpForNext ?? 1, 1) : XP_PER_LEVEL;
  const goalDone = LIVE ? (r?.weeklyGoal.achieved ?? 0) : demo.goalDone;
  const goalTarget = LIVE ? (r?.weeklyGoal.target ?? 3) : 3;
  const badgeList: { badge: Badge; earned: boolean }[] = LIVE
    ? (r?.badges ?? []).map((b) => ({ badge: { id: b.code, name: b.title, how: b.description, icon: "star" }, earned: b.earned }))
    : BADGES.map((b) => ({ badge: b, earned: demo.badges.includes(b.id) }));
  const earnedIds = new Set(badgeList.filter((x) => x.earned).map((x) => x.badge.id));
  const openBadge = (b: Badge) => {
    setBadge(b);
    const live1 = r?.badges.find((x) => x.code === b.id);
    if (LIVE && live.profileId && live1?.earned && !live1.seen) void markBadgeSeen(live.profileId, b.id);
  };
  const [badge, setBadge] = useState<Badge | null>(null);
  const [howXp, setHowXp] = useState(false);
  const active = [true, true, false, true, true, false, false];
  const adult = demo.profile.band === "18+";

  return (
    <div>
      <h1 className="text-h2 font-bold text-ink lg:text-h1">Rewards &amp; progress</h1>

      {adult && (
        <div className={cn(card, "mt-4 px-5")}>
          <Switch
            checked={demo.hideGame}
            onChange={(v) => demo.set({ hideGame: v })}
            label="Hide game elements"
            description="Hide XP, levels and badges across the app. Your progress still counts."
          />
        </div>
      )}

      {LIVE && live.loading && <p role="status" className="mt-6 text-text-muted">Loading your rewards…</p>}
      {LIVE && live.error && <p role="alert" className="mt-6 font-semibold text-retry">{live.error}</p>}

      {demo.hideGame ? (
        <p className={cn(card, "mt-6 p-6 text-text-muted")}>Game elements are hidden. Your skills and milestones are still on the Skills page.</p>
      ) : (
        <>
          <div className="mt-6 grid gap-4 lg:grid-cols-12">
            <section className={cn(card, "flex flex-col items-center gap-5 bg-ink-soft p-6 sm:flex-row lg:col-span-8")}>
              <JourneyRing size={120} stroke={11} current={7} spark={false}>
                <span>
                  <span className="block text-caption font-semibold text-text-muted">Level</span>
                  <span className="block font-display text-h1 leading-none font-extrabold text-ink">{level}</span>
                </span>
              </JourneyRing>
              <div className="w-full flex-1">
                <p className="text-h4 font-bold text-ink tabular-nums">
                  {into} / {levelXp} XP
                </p>
                <p className="text-small text-text-muted">{levelXp - into} XP to level {level + 1}</p>
                <div className="mt-3">
                  <XpBar into={into} of={levelXp} />
                </div>
                <button type="button" onClick={() => setHowXp(true)} className="mt-3 text-small font-semibold text-ink underline underline-offset-4">
                  How XP works
                </button>
              </div>
            </section>
            <section className={cn(card, "p-6 lg:col-span-4")}>
              <div className="flex items-center gap-4">
                <GoalRing done={goalDone} goal={goalTarget} />
                <div>
                  <h2 className="font-bold text-ink">Weekly goal</h2>
                  <p className="text-small text-text-muted">{goalTarget} journeys a week</p>
                </div>
              </div>
              {LIVE ? (
                r?.streak && <p className="mt-5 text-small text-text-muted">Streak: <strong className="text-ink">{r.streak.currentDays}</strong> day{r.streak.currentDays === 1 ? "" : "s"} (best {r.streak.longestDays})</p>
              ) : (
              <ol className="mt-5 flex justify-between" aria-label="Active days this week">
                {DAYS.map((d, i) => (
                  <li key={d} className="flex flex-col items-center gap-1">
                    <span className={cn("grid size-8 place-items-center rounded-pill", active[i] ? "bg-success text-surface" : "border border-line-strong text-transparent")}>
                      <Icon name="check" size={16} strokeWidth={2.5} />
                    </span>
                    <span className="text-caption text-text-muted">{d[0]}</span>
                    <span className="sr-only">{active[i] ? "active" : "not active"}</span>
                  </li>
                ))}
              </ol>
              )}
            </section>
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-12">
            <section className="lg:col-span-8" aria-labelledby="badges">
              <h2 id="badges" className="text-h3 font-bold text-ink">
                Badges
              </h2>
              <ul className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
                {badgeList.map(({ badge: b, earned }) => {
                  return (
                    <li key={b.id}>
                      <button type="button" onClick={() => openBadge(b)} className={cn(card, "flex h-full w-full flex-col items-center gap-2 p-4 text-center transition hover:shadow-2", !earned && "border-dashed bg-transparent")}>
                        <span className={cn("grid size-14 place-items-center rounded-pill", earned ? "bg-marigold text-ink-strong" : "border-2 border-dashed border-line-strong text-text-faint")}>
                          <Icon name={b.icon} size={26} />
                        </span>
                        <span className={cn("text-small font-bold", earned ? "text-ink" : "text-text-muted")}>{b.name}</span>
                        {!earned && <span className="text-caption text-text-faint">Locked</span>}
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>
            <section className="lg:col-span-4" aria-labelledby="milestones">
              <h2 id="milestones" className="text-h3 font-bold text-ink">
                Milestones
              </h2>
              <ol className={cn(card, "mt-3 space-y-0 p-5")}>
                {(LIVE
                  ? (r?.badges ?? []).filter((b) => b.earned && b.awardedAt).sort((a, b) => (b.awardedAt ?? "").localeCompare(a.awardedAt ?? "")).map((b) => ({ t: `Earned ${b.title}`, d: nice(b.awardedAt ?? "") }))
                  : [
                  ...(demo.completed.length ? [{ t: `Completed ${demo.completed.length} journey${demo.completed.length > 1 ? "s" : ""}`, d: "Today" }] : []),
                  { t: "Mastered Food chains", d: "26 Nov" },
                  { t: "Earned Curious Explorer", d: "24 Nov" },
                  { t: "Mastered Place value to lakhs", d: "19 Nov" },
                  { t: "Joined BALKADU", d: "12 Nov" },
                ]).map((m, i, arr) => (
                  <li key={m.t} className="relative flex gap-3 pb-5 last:pb-0">
                    {i < arr.length - 1 && <span className="absolute top-4 left-[7px] h-full w-0.5 bg-line" aria-hidden="true" />}
                    <span className="relative mt-1 size-4 shrink-0 rounded-pill border-3 border-ink bg-surface" />
                    <span>
                      <span className="block text-small font-semibold text-text">{m.t}</span>
                      <span className="block text-caption text-text-muted">{m.d}</span>
                    </span>
                  </li>
                ))}
              </ol>
            </section>
          </div>
        </>
      )}

      <Sheet open={!!badge} onClose={() => setBadge(null)} title={badge?.name ?? ""} maxWidth={400}>
        {badge && (
          <div className="text-center">
            <span className={cn("mx-auto grid size-24 place-items-center rounded-pill", earnedIds.has(badge.id) ? "bk-pop bg-marigold text-ink-strong" : "border-2 border-dashed border-line-strong text-text-faint")}>
              <Icon name={badge.icon} size={44} />
            </span>
            <p className="mt-4 font-semibold text-text">{earnedIds.has(badge.id) ? "You earned this badge." : "How to earn it"}</p>
            <p className="mt-1 text-text-muted">{badge.how}</p>
          </div>
        )}
      </Sheet>
      <Sheet open={howXp} onClose={() => setHowXp(false)} title="How XP works">
        <ul className="space-y-3 text-text">
          <li className="flex gap-3"><Icon name="check" className="shrink-0 text-success" /> +5 XP for each correct answer on a checked question.</li>
          <li className="flex gap-3"><Icon name="check" className="shrink-0 text-success" /> +20 XP for finishing a journey.</li>
          <li className="flex gap-3"><Icon name="check" className="shrink-0 text-success" /> +10 XP for a thoughtful explain-it-back.</li>
          <li className="flex gap-3"><Icon name="info" className="shrink-0 text-info" /> XP only comes from learning. Time spent or logging in never earns XP.</li>
        </ul>
      </Sheet>
    </div>
  );
}
