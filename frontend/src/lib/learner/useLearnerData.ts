"use client";

import { useEffect, useState } from "react";

import { LIVE, problemMessage } from "@/lib/api/auth";
import { getMe, getRewards, getSkills, listSubjects, type Rewards, type SkillMastery, type SubjectOut } from "@/lib/api/learner";

interface Load<T> {
  loading: boolean;
  error: string | null;
  data: T | null;
  profileId: string | null;
}

/** Loads something for the active profile (live only). The profile comes from the session, never from the URL. */
function useForActiveProfile<T>(load: (profileId: string) => Promise<{ ok: true; data: T } | { ok: false; problem: Parameters<typeof problemMessage>[0] }>): Load<T> {
  const [state, setState] = useState<Load<T>>({ loading: true, error: null, data: null, profileId: null });
  useEffect(() => {
    if (!LIVE) return;
    let cancelled = false;
    const done = (s: Load<T>) => !cancelled && setState(s);
    (async () => {
      const me = await getMe();
      if (!me.ok) return done({ loading: false, error: problemMessage(me.problem), data: null, profileId: null });
      const id = me.data.activeProfileId;
      if (!id) return done({ loading: false, error: "Choose a profile first.", data: null, profileId: null });
      const r = await load(id);
      done(r.ok ? { loading: false, error: null, data: r.data, profileId: id } : { loading: false, error: problemMessage(r.problem), data: null, profileId: id });
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `load` is a stable module-level function at each call site
  }, []);
  return state;
}

export const useSkills = () => useForActiveProfile<{ skills: SkillMastery[]; subjects: SubjectOut[] }>(async (id) => {
  const [skills, subjects] = await Promise.all([getSkills(id), listSubjects()]);
  if (!skills.ok) return skills;
  return { ok: true, data: { skills: skills.data.skills, subjects: subjects.ok ? subjects.data : [] } };
});

export const useRewards = () => useForActiveProfile<Rewards>(getRewards);
