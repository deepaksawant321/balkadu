"use client";

import { useEffect, useState } from "react";

import { JourneyCard, RecommendationCard } from "@/components/learning/Cards";
import { Link } from "@/i18n/navigation";
import { problemMessage } from "@/lib/api/auth";
import { getMe, getRecommendations, listCatalogue, toCatalogueItem, upNext, type HomeRec } from "@/lib/api/learner";
import { btn } from "@/lib/cn";
import type { CatalogueItem } from "@/lib/demo/data";

const SHOWN = 4;

type Next = { recs: HomeRec[]; others: CatalogueItem[] } | { error: string };

/** Step 7: the server's suggestions, each with its "Because…" reason. A learner with none yet is offered
 *  other ready lessons instead, without an invented reason. */
async function load(journeyId: string): Promise<Next> {
  const me = await getMe();
  if (!me.ok) return { error: problemMessage(me.problem) };
  if (!me.data.activeProfileId) return { error: "Choose a profile first." };
  const out = await getRecommendations(me.data.activeProfileId);
  if (!out.ok) return { error: problemMessage(out.problem) };
  const recs = upNext(out.data.recommendations).filter((r) => r.journeyId !== journeyId);
  if (recs.length) return { recs: recs.slice(0, SHOWN), others: [] };
  const ready = await listCatalogue();
  if (!ready.ok) return { error: problemMessage(ready.problem) };
  return { recs: [], others: ready.data.filter((j) => j.id !== journeyId).slice(0, SHOWN).map(toCatalogueItem) };
}

export function LiveNext({ journeyId }: { journeyId: string }) {
  const [next, setNext] = useState<Next | null>(null);

  useEffect(() => {
    let cancelled = false;
    void load(journeyId).then((n) => !cancelled && setNext(n));
    return () => {
      cancelled = true;
    };
  }, [journeyId]);

  if (!next) return <p role="status" className="mt-5 text-text-muted">Finding what&apos;s next…</p>;

  return (
    <>
      {"error" in next ? (
        <p role="alert" className="mt-5 font-semibold text-retry">{next.error}</p>
      ) : next.recs.length ? (
        <div className="mt-5 grid gap-3 sm:grid-cols-2">
          {next.recs.map((r) => (
            <RecommendationCard key={r.title} rec={{ ...r, minutes: 0 }} />
          ))}
        </div>
      ) : next.others.length ? (
        <>
          <p className="mt-2 text-text-muted">Other lessons you can try</p>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {next.others.map((item) => (
              <JourneyCard key={item.id} item={item} />
            ))}
          </div>
        </>
      ) : (
        <p className="mt-5 text-text-muted">Nothing to suggest yet. Pick any topic you&apos;re curious about.</p>
      )}
      <div className="mt-6 flex flex-col gap-2 sm:flex-row">
        <Link href="/app/learn" className={btn("primary", "md")}>Choose a topic</Link>
        <Link href="/app" className={btn("secondary", "md")}>Back to home</Link>
      </div>
    </>
  );
}
