"use client";

import { useLocale } from "next-intl";
import { useEffect, useState } from "react";

import { LIVE, problemMessage } from "@/lib/api/auth";
import { getDashboard, getMe, getProfile, getRecommendations, resumeOf, skillName, upNext, type HomeRec, type Resume } from "@/lib/api/learner";
import { listSessions } from "@/lib/api/studio";

export interface HomeSkill {
  id: string;
  name: string;
  score: number;
  fading: boolean;
  notStarted: boolean;
}

export interface LiveHome {
  loading: boolean;
  error: string | null;
  name: string;
  band: string;
  firstRun: boolean;
  resume: (Resume & { step: number }) | null;
  recs: HomeRec[];
  level: { level: number; into: number; of: number };
  goal: { done: number; target: number };
  skills: HomeSkill[];
}

const EMPTY: LiveHome = {
  loading: true,
  error: null,
  name: "",
  band: "18+",
  firstRun: false,
  resume: null,
  recs: [],
  level: { level: 1, into: 0, of: 1 },
  goal: { done: 0, target: 3 },
  skills: [],
};

/** The learner's home from the API. Only used when NEXT_PUBLIC_API_MODE=live. */
export function useLearnerHome(): LiveHome {
  const locale = useLocale();
  const [home, setHome] = useState<LiveHome>(EMPTY);

  useEffect(() => {
    if (!LIVE) return;
    let cancelled = false;
    const fail = (error: string) => !cancelled && setHome({ ...EMPTY, loading: false, error });
    (async () => {
      const me = await getMe();
      if (!me.ok) return fail(problemMessage(me.problem));
      const id = me.data.activeProfileId;
      if (!id) return fail("Choose a profile first.");
      const [profile, dash, recs, open] = await Promise.all([getProfile(id), getDashboard(id), getRecommendations(id), listSessions("in_progress")]);
      if (cancelled) return;
      if (!profile.ok) return fail(problemMessage(profile.problem));
      if (!dash.ok) return fail(problemMessage(dash.problem));
      if (!recs.ok) return fail(problemMessage(recs.problem));

      const resumeBase = resumeOf(recs.data.recommendations);
      const session = resumeBase && open.ok ? open.data.find((s) => s.id === resumeBase.sessionId) : undefined;
      const r = dash.data.rewards;
      setHome({
        loading: false,
        error: null,
        name: profile.data.displayName,
        band: profile.data.band,
        firstRun: dash.data.recentJourneys.length === 0 && !resumeBase,
        resume: resumeBase ? { ...resumeBase, step: Math.min(Math.max((session?.currentStep ?? 1) - 1, 0), 6) } : null,
        recs: upNext(recs.data.recommendations),
        // `xpForNext` is what the whole level needs, so progress is xpIntoLevel / xpForNext.
        level: { level: r.level.level, into: r.level.xpIntoLevel, of: r.level.xpForNext },
        goal: { done: r.weeklyGoal.achieved, target: r.weeklyGoal.target },
        skills: dash.data.skills.map((s) => ({ id: s.skillId, name: skillName(s, locale), score: s.score, fading: s.state === "fading", notStarted: s.state === "not_started" })),
      });
    })();
    return () => {
      cancelled = true;
    };
  }, [locale]);

  return home;
}
