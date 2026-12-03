"use client";

import { useLocale } from "next-intl";
import { useEffect, useState } from "react";

import { LIVE, problemMessage } from "@/lib/api/auth";
import { childrenOf, getSummary, listProfiles, toProfile, toStats, type Summary } from "@/lib/api/parent";
import { CHILD_STATS, PROFILES, type ChildStats, type Profile } from "@/lib/demo/data";

export interface Family {
  children: Profile[];
  stats: Record<string, ChildStats>;
  /** Live only: the full weekly summary per child. */
  summaries: Record<string, Summary>;
  loading: boolean;
  error: string | null;
}

const DEMO: Family = {
  children: PROFILES.filter((p) => p.role === "child"),
  stats: CHILD_STATS,
  summaries: {},
  loading: false,
  error: null,
};

/** The parent's children and their latest week. Demo data unless NEXT_PUBLIC_API_MODE=live. */
export function useFamily(): Family {
  const locale = useLocale();
  const [live, setLive] = useState<Family>({ children: [], stats: {}, summaries: {}, loading: true, error: null });

  useEffect(() => {
    if (!LIVE) return;
    let cancelled = false;
    (async () => {
      const list = await listProfiles();
      if (cancelled) return;
      if (!list.ok) return setLive({ children: [], stats: {}, summaries: {}, loading: false, error: problemMessage(list.problem) });
      const kids = childrenOf(list.data);
      const results = await Promise.all(kids.map((k) => getSummary(k.id)));
      if (cancelled) return;
      const stats: Record<string, ChildStats> = {};
      const summaries: Record<string, Summary> = {};
      let error: string | null = null;
      kids.forEach((k, i) => {
        const r = results[i]!;
        if (r.ok) {
          stats[k.id] = toStats(k, r.data, locale);
          summaries[k.id] = r.data;
        } else error = problemMessage(r.problem);
      });
      setLive({ children: kids.map(toProfile), stats, summaries, loading: false, error });
    })();
    return () => {
      cancelled = true;
    };
  }, [locale]);

  return LIVE ? live : DEMO;
}
