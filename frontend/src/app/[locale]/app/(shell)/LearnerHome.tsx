"use client";

import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { JourneyRing, stepLabel } from "@/components/brand/JourneyRing";
import { MasteryRing, masteryState, MASTERY_LABEL } from "@/components/brand/MasteryRing";
import { GoalRing, JourneyCard, journeyHref, RecommendationCard, XpBar } from "@/components/learning/Cards";
import { Icon } from "@/components/ui/Icon";
import { Link, useRouter } from "@/i18n/navigation";
import { btn, card, cn } from "@/lib/cn";
import { BADGES, CATALOGUE, JOURNEYS, SKILLS, SUGGESTIONS, type Rec } from "@/lib/demo/data";
import { levelOf, useDemo, XP_PER_LEVEL } from "@/lib/demo/store";
import { LIVE } from "@/lib/api/auth";
import { useCatalogue } from "@/lib/learner/useCatalogue";
import { useLearnerHome } from "@/lib/learner/useLearnerHome";

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

export function LearnerHome() {
  const demo = useDemo();
  const router = useRouter();
  const params = useSearchParams();
  const live = useLearnerHome();
  const liveCatalogue = useCatalogue(null);
  const profile = LIVE ? { ...demo.profile, name: live.name, band: live.band as typeof demo.profile.band } : demo.profile;
  const [hello, setHello] = useState("Hello");
  // eslint-disable-next-line react-hooks/set-state-in-effect -- time of day is client-only (avoids hydration mismatch)
  useEffect(() => setHello(greeting()), []);

  const firstRun = LIVE ? live.firstRun : params.get("first") === "1" || (Object.keys(demo.progress).length === 0 && demo.completed.length === 0);
  const inProgress = Object.entries(demo.progress).find(([id, step]) => JOURNEYS[id] && step < 6 && !demo.completed.includes(id));
  const demoJ = inProgress ? JOURNEYS[inProgress[0]] : null;
  const continueJ = LIVE
    ? live.resume && { id: live.resume.journeyId, title: live.resume.title, sub: "Pick up where you left off" }
    : demoJ && { id: demoJ.id, title: demoJ.title, sub: `${demoJ.subject} · ${demoJ.classTag} · about ${Math.round(demoJ.minutes * (1 - (inProgress?.[1] ?? 0) / 7))} minutes left` };
  const continueStep = LIVE ? (live.resume?.step ?? 0) : (inProgress ? inProgress[1] : 0);
  const demoLevel = levelOf(demo.xp);
  const level = LIVE ? live.level.level : demoLevel.level;
  const into = LIVE ? live.level.into : demoLevel.into;
  const levelOf_ = LIVE ? live.level.of : XP_PER_LEVEL;
  const goalDone = LIVE ? live.goal.done : demo.goalDone;
  const goalTarget = LIVE ? live.goal.target : 3;
  const catalogue = (LIVE ? liveCatalogue.items : CATALOGUE).filter((c) => LIVE || c.bands.includes(profile.band));
  const skills = LIVE ? live.skills.map((s) => ({ id: s.id, name: s.name, score: s.score, fading: s.fading })) : SKILLS.slice(0, 6).map((s) => ({ id: s.id, name: s.name, score: s.score, fading: !!s.fading }));
  const [query, setQuery] = useState("");

  const recs: Rec[] = LIVE
    ? live.recs.map((r) => ({ ...r, minutes: 0 }))
    : profile.band === "18+"
      ? [
          { type: "next", title: "How do vaccines work?", reason: "Because you picked Health as an interest.", journeyId: "how-vaccines-work", minutes: 14 },
          { type: "curiosity", title: "Compound interest, simply", reason: "Because you're curious about Money.", minutes: 12 },
          { type: "curiosity", title: "How does UPI move money?", reason: "Because people who liked Money explored this.", minutes: 9 },
        ]
      : [
          { type: "review", title: "States of matter", reason: "Because you mastered it 3 weeks ago. 3 questions, 2 min.", minutes: 2 },
          { type: "practise", title: "Equivalent fractions", reason: "Because you're practising it (mastery 64).", journeyId: "comparing-fractions", minutes: 10 },
          { type: "curiosity", title: "Why does the monsoon arrive in June?", reason: 'Because you liked "Clouds and rain".', minutes: 9 },
        ];

  // No suggestion yet: offer other ready lessons instead, without an invented reason.
  const others = LIVE && !recs.length ? catalogue.filter((c) => c.id !== continueJ?.id).slice(0, 3) : [];
  const showUpNext = !firstRun && !(LIVE && (live.loading || live.error)) && (recs.length > 0 || others.length > 0);

  const learn = (topic: string) => {
    if (LIVE) return router.push(`/app/learn?q=${encodeURIComponent(topic)}`);
    const match = CATALOGUE.find((c) => c.title.toLowerCase().includes(topic.toLowerCase().replace("?", "").slice(0, 12)));
    router.push(match ? journeyHref(match.id, match.title) : `/app/learn?q=${encodeURIComponent(topic)}`);
  };

  return (
    <div className="grid gap-6 lg:grid-cols-12 lg:gap-8">
      <div className="flex flex-col gap-6 lg:col-span-8">
        {/* Greeting */}
        <section className="flex items-center justify-between gap-4">
          <div>
            <h1 className="text-h2 font-bold text-ink lg:text-h1">
              {firstRun ? `Welcome, ${profile.name}` : `${hello}, ${profile.name}`}
            </h1>
            <p className="mt-1 text-text-muted">
              {firstRun
                ? "Let's start with something you're curious about."
                : `${goalDone} of ${goalTarget} journeys done this week.${goalDone < goalTarget ? " One more reaches your goal." : " Goal reached!"}`}
            </p>
          </div>
          {!demo.hideGame && (
            <div className="lg:hidden">
              <GoalRing done={goalDone} goal={goalTarget} size={60} />
            </div>
          )}
        </section>

        {LIVE && live.loading && <p role="status" className="text-text-muted">Loading your home…</p>}
        {LIVE && live.error && <p role="alert" className="font-semibold text-retry">{live.error}</p>}

        {firstRun ? (
          <section className={cn(card, "border-marigold bg-marigold-soft p-5 md:p-6")}>
            <p className="text-caption font-bold tracking-wide text-marigold-text uppercase">Start your first journey</p>
            <h2 className="mt-1 text-h3 font-bold text-ink">Pick one to try. It takes about 12 minutes.</h2>
            <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {catalogue.slice(0, 6).map((c) => (
                <JourneyCard key={c.id} item={c} />
              ))}
            </div>
          </section>
        ) : continueJ ? (
          <section>
            <Link href={`/app/journey/${continueJ.id}`} className={cn(card, "group flex flex-col gap-5 border-ink/20 p-5 shadow-2 transition hover:shadow-3 sm:flex-row sm:items-center md:p-6")}>
              <JourneyRing size={96} stroke={11} current={continueStep} spark={false} className="shrink-0">
                <span className="font-display text-h4 font-bold text-ink">
                  {continueStep + 1}/7
                </span>
              </JourneyRing>
              <div className="flex-1">
                <p className="text-caption font-bold tracking-wide text-marigold-text uppercase">
                  Continue · Step {continueStep + 1} of 7 · {stepLabel(continueStep)}
                </p>
                <h2 className="mt-1 text-h3 font-bold text-ink">{continueJ.title}</h2>
                <p className="text-small text-text-muted">{continueJ.sub}</p>
              </div>
              <span className={btn("primary", "md", "w-full sm:w-auto")}>
                Continue <Icon name="arrowRight" size={18} />
              </span>
            </Link>
          </section>
        ) : null}

        {/* Rewards snapshot on mobile sits after Continue */}
        {!demo.hideGame && (
          <Link href="/app/rewards" className={cn(card, "flex items-center gap-4 p-4 lg:hidden")}>
            <JourneyRing size={48} stroke={13} current={7} spark={false}>
              <span className="font-display text-small font-bold text-ink">{level}</span>
            </JourneyRing>
            <div className="flex-1">
              <p className="text-small font-bold text-ink">
                Level {level} <span className="font-normal text-text-muted tabular-nums">· {into} / {levelOf_} XP</span>
              </p>
              <div className="mt-1.5">
                <XpBar into={into} of={levelOf_} />
              </div>
            </div>
            <Icon name="chevronRight" className="text-text-muted" />
          </Link>
        )}

        {/* Up next */}
        {showUpNext && (
          <section aria-labelledby="upnext">
            <h2 id="upnext" className="text-h3 font-bold text-ink">
              Up next for you
            </h2>
            {others.length > 0 && <p className="mt-1 text-text-muted">Other lessons you can try</p>}
            <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {recs.map((r) => (
                <RecommendationCard key={r.title} rec={r} />
              ))}
              {others.map((c) => (
                <JourneyCard key={c.id} item={c} />
              ))}
            </div>
          </section>
        )}

        {/* Learn anything */}
        {profile.band !== "5-8" && (
          <section className={cn(card, "p-5 md:p-6")} aria-labelledby="learnany">
            <h2 id="learnany" className="text-h3 font-bold text-ink">
              What do you want to learn today?
            </h2>
            <form
              className="mt-4 flex gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                if (query.trim()) learn(query.trim());
              }}
            >
              <label htmlFor="learn-q" className="sr-only">
                Topic
              </label>
              <div className="bk-field flex flex-1 items-center gap-2 rounded-card border-2 border-line bg-surface-2 px-3 focus-within:border-ink">
                <Icon name="search" size={20} className="text-text-muted" />
                <input
                  id="learn-q"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  maxLength={120}
                  placeholder="Try: how do plants drink water?"
                  className="min-h-12 w-full bg-transparent outline-none"
                />
              </div>
              <button type="submit" className={btn("primary", "md")} disabled={!query.trim()}>
                Go
              </button>
            </form>
            <div className="mt-3 flex flex-wrap gap-2">
              {SUGGESTIONS[profile.band].map((s) => (
                <button key={s} type="button" onClick={() => learn(s)} className="min-h-10 rounded-pill border border-line-strong bg-surface px-3.5 text-small font-semibold text-text hover:bg-surface-2">
                  {s}
                </button>
              ))}
            </div>
            {!LIVE && (
              <p className="mt-3 text-caption text-text-muted">
                New journeys today: {demo.newJourneysLeft} left · ready lessons are always free
              </p>
            )}
          </section>
        )}
      </div>

      {/* Side panel */}
      <aside className="flex flex-col gap-4 lg:col-span-4">
        {!demo.hideGame && (
          <div className={cn(card, "hidden items-center gap-4 p-5 lg:flex")}>
            <GoalRing done={goalDone} goal={goalTarget} />
            <div>
              <p className="font-bold text-ink">Weekly goal</p>
              <p className="text-small text-text-muted">{goalTarget} journeys · resets Monday</p>
            </div>
          </div>
        )}
        {!demo.hideGame && (
          <Link href="/app/rewards" className={cn(card, "hidden p-5 hover:shadow-2 lg:block")}>
            <div className="flex items-center gap-3">
              <JourneyRing size={52} stroke={13} current={7} spark={false}>
                <span className="font-display text-h4 font-bold text-ink">{level}</span>
              </JourneyRing>
              <div className="flex-1">
                <p className="font-bold text-ink">Level {level}</p>
                <p className="text-small text-text-muted tabular-nums">
                  {into} / {levelOf_} XP
                </p>
              </div>
            </div>
            <div className="mt-3">
              <XpBar into={into} of={levelOf_} />
            </div>
            {!LIVE && <div className="mt-4 flex items-center gap-2 rounded-card bg-marigold-soft p-3 text-small">
              <Icon name="compass" size={20} className="text-marigold-text" />
              <span>
                New badge: <strong>{BADGES.find((b) => b.id === demo.badges[demo.badges.length - 1])?.name}</strong>
              </span>
            </div>}
          </Link>
        )}
        <section className={cn(card, "p-5")} aria-labelledby="skills-snap">
          <div className="flex items-center justify-between">
            <h2 id="skills-snap" className="text-h4 font-bold text-ink">
              Your skills
            </h2>
            <Link href="/app/skills" className="text-small font-semibold text-ink underline underline-offset-4">
              See all skills
            </Link>
          </div>
          <ul className="mt-3 divide-y divide-line">
            {skills.map((s) => (
              <li key={s.id} className="flex items-center gap-3 py-2.5">
                <MasteryRing score={s.score} state={masteryState(s.score, s.fading)} size={32} />
                <span className="flex-1 text-small font-semibold text-text">{s.name}</span>
                <span className="text-caption text-text-muted">{MASTERY_LABEL[masteryState(s.score, s.fading)]}</span>
              </li>
            ))}
          </ul>
        </section>
      </aside>
    </div>
  );
}
