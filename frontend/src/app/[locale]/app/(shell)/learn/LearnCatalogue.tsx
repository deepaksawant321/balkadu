"use client";

import { useSearchParams } from "next/navigation";
import { useMemo, useState } from "react";

import { JourneyCard, journeyHref } from "@/components/learning/Cards";
import { Icon, type IconName } from "@/components/ui/Icon";
import { Chip, Sheet } from "@/components/ui/Overlay";
import { Link, useRouter } from "@/i18n/navigation";
import { btn, card, cn } from "@/lib/cn";
import { LIVE } from "@/lib/api/auth";
import { CATALOGUE } from "@/lib/demo/data";
import { useCatalogue } from "@/lib/learner/useCatalogue";
import { useDemo } from "@/lib/demo/store";

const SUBJECT_ICON: Record<string, IconName> = {
  Maths: "target",
  Science: "bulb",
  Space: "star",
  Body: "heart",
  Money: "chart",
  Nature: "sun",
  India: "flag",
  Technology: "sparkles",
};

const BROAD: Record<string, string[]> = {
  physics: ["Newton's three laws", "What is energy?", "How does light travel?", "Electric circuits", "Sound and vibration"],
  science: ["Photosynthesis: how plants make food", "States of matter", "The journey of food through your body", "Food chains in a forest", "Why is the sky blue?"],
};
const BLOCKED = ["violence", "weapon", "gun", "drugs"];

export function LearnCatalogue() {
  const params = useSearchParams();
  const router = useRouter();
  const demo = useDemo();
  const band = demo.profile.band;
  const [q, setQ] = useState(params.get("q") ?? "");
  const [subject, setSubject] = useState<string | null>(null);
  const [cls, setCls] = useState<string | null>(null);
  const [board, setBoard] = useState<string>("Maharashtra Board");
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [broad, setBroad] = useState<string | null>(null);

  const catalogue = useCatalogue(subject);
  const results = useMemo(
    () =>
      catalogue.items
        // Live: the server already limits by band and subject.
        .filter((c) => LIVE || (c.bands.includes(band) && (!subject || c.subject === subject)))
        .filter((c) => !cls || c.classTag === cls)
        .filter((c) => !q.trim() || c.title.toLowerCase().includes(q.trim().toLowerCase())),
    [catalogue.items, band, subject, cls, q],
  );

  const term = q.trim().toLowerCase();
  const isBlocked = term && BLOCKED.some((b) => term.includes(b));
  // Live: the server decides who may type a topic and how many are left; it answers with a reason.
  const canCreate = LIVE || (band !== "5-8" && band !== "9-12");

  const submit = () => {
    if (!term || isBlocked) return;
    if (BROAD[term]) setBroad(term);
    else if (results[0]) router.push(journeyHref(results[0].id, results[0].title));
    else if (canCreate && (LIVE || demo.newJourneysLeft > 0)) {
      if (!LIVE) demo.set({ newJourneysLeft: demo.newJourneysLeft - 1 });
      router.push(`/app/journey/new?topic=${encodeURIComponent(q.trim())}`);
    }
  };

  const filters = (
    <div className="space-y-6">
      <div>
        <h3 className="text-small font-bold text-text">Class</h3>
        <div className="mt-2 flex flex-wrap gap-2">
          {["Class 5", "Class 6", "Class 7", "Class 9"].map((c) => (
            <Chip key={c} selected={cls === c} onClick={() => setCls(cls === c ? null : c)}>
              {c}
            </Chip>
          ))}
        </div>
      </div>
      <div>
        <h3 className="text-small font-bold text-text">Board</h3>
        <div className="mt-2 flex flex-wrap gap-2">
          {["CBSE", "Maharashtra Board"].map((b) => (
            <Chip key={b} selected={board === b} onClick={() => setBoard(b)}>
              {b}
            </Chip>
          ))}
        </div>
      </div>
      <div>
        <h3 className="text-small font-bold text-text">Language</h3>
        <div className="mt-2 flex flex-wrap gap-2">
          <Chip selected>English</Chip>
          <Chip>हिंदी</Chip>
          <Chip>मराठी</Chip>
        </div>
      </div>
    </div>
  );

  return (
    <div>
      <h1 className="text-h2 font-bold text-ink lg:text-h1">Learn</h1>

      {/* Search + typeahead */}
      <form
        className="relative mt-4"
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <label htmlFor="search" className="sr-only">
          Search topics
        </label>
        <div className="bk-field flex items-center gap-2 rounded-card border-2 border-line bg-surface px-3 shadow-1 focus-within:border-ink">
          <Icon name="search" className="text-text-muted" />
          <input
            id="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search a topic or ask anything"
            maxLength={120}
            autoComplete="off"
            className="min-h-13 w-full bg-transparent py-3 text-body-lg outline-none"
          />
          {q && (
            <button type="button" aria-label="Clear" onClick={() => setQ("")} className="grid size-9 place-items-center rounded-pill text-text-muted hover:bg-surface-2">
              <Icon name="x" size={18} />
            </button>
          )}
        </div>
        {term && !isBlocked && (
          <div className="absolute inset-x-0 top-full z-20 mt-2 overflow-hidden rounded-card border border-line bg-surface shadow-3">
            {results.slice(0, 4).map((r) => (
              <Link key={r.id} href={journeyHref(r.id, r.title)} className="flex min-h-12 items-center justify-between gap-3 border-b border-line px-4 hover:bg-surface-2">
                <span className="font-semibold text-text">{r.title}</span>
                <span className="shrink-0 rounded-pill bg-success-soft px-2 py-0.5 text-caption font-semibold text-success">Ready lesson</span>
              </Link>
            ))}
            {BROAD[term] && (
              <button type="button" onClick={() => setBroad(term)} className="flex min-h-12 w-full items-center gap-2 border-b border-line px-4 text-left font-semibold text-ink hover:bg-surface-2">
                <Icon name="layers" size={18} /> “{q}” is a big topic. See 5 starter journeys
              </button>
            )}
            {canCreate ? (
              <button type="submit" disabled={!LIVE && demo.newJourneysLeft === 0} className="flex min-h-12 w-full items-center justify-between gap-3 px-4 text-left hover:bg-surface-2 disabled:opacity-50">
                <span className="flex items-center gap-2 font-semibold text-ink">
                  <Icon name="sparkles" size={18} /> Create a new journey: “{q}”
                </span>
                <span className="shrink-0 rounded-pill bg-surface-2 px-2 py-0.5 text-caption font-semibold text-text-muted">
                  {LIVE ? "Made with AI" : `Made with AI · ${demo.newJourneysLeft} left today`}
                </span>
              </button>
            ) : (
              !results.length && <p className="px-4 py-3 text-small text-text-muted">No ready lesson yet. Try another word, or pick a subject below.</p>
            )}
          </div>
        )}
      </form>

      {isBlocked && (
        <div className={cn(card, "mt-4 flex items-start gap-3 bg-surface-2 p-4")}>
          <Icon name="info" className="mt-0.5 shrink-0 text-info" />
          <div>
            <p className="font-semibold text-text">That&apos;s not something we cover on BALKADU.</p>
            <p className="mt-1 text-small text-text-muted">How about one of these instead?</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {["Why is the sky blue?", "Shivaji Maharaj's sea forts", "What is a black hole?"].map((s) => (
                <button key={s} type="button" onClick={() => setQ(s.split(" ")[0] ?? s)} className="min-h-10 rounded-pill border border-line-strong bg-surface px-3 text-small font-semibold">
                  {s}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Subjects */}
      <section className="mt-8" aria-labelledby="subjects">
        <h2 id="subjects" className="text-h4 font-bold text-ink">
          Browse by subject
        </h2>
        <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {catalogue.subjects.map(({ key: s, label }) => (
            <button
              key={s}
              type="button"
              aria-pressed={subject === s}
              onClick={() => setSubject(subject === s ? null : s)}
              className={cn(
                card,
                "flex min-h-16 items-center gap-3 p-3 text-left font-bold transition hover:shadow-2",
                subject === s ? "border-ink bg-ink-soft text-ink" : "text-text",
              )}
            >
              <span className={cn("grid size-10 place-items-center rounded-card", subject === s ? "bg-ink text-surface" : "bg-surface-2 text-ink")}>
                <Icon name={SUBJECT_ICON[s] ?? "book"} size={20} />
              </span>
              {label}
            </button>
          ))}
        </div>
      </section>

      {/* Filters + results */}
      <div className="mt-8 grid gap-6 lg:grid-cols-12">
        <aside className="hidden lg:col-span-3 lg:block">
          <div className={cn(card, "sticky top-24 p-5")}>
            <h2 className="mb-4 text-h4 font-bold text-ink">Filters</h2>
            {filters}
          </div>
        </aside>
        <section className="lg:col-span-9" aria-labelledby="results">
          <div className="flex items-center justify-between">
            <h2 id="results" className="text-h4 font-bold text-ink">
              {(subject && catalogue.subjects.find((x) => x.key === subject)?.label) || "All"} journeys <span className="font-normal text-text-muted">({results.length})</span>
            </h2>
            <button type="button" onClick={() => setFiltersOpen(true)} className={btn("secondary", "sm", "lg:hidden")}>
              <Icon name="sliders" size={16} /> Filters
            </button>
          </div>
          {catalogue.loading && <p role="status" className="mt-3 text-text-muted">Loading journeys…</p>}
          {catalogue.error && <p role="alert" className="mt-3 font-semibold text-retry">{catalogue.error}</p>}
          {results.length ? (
            <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {results.map((c) => (
                <JourneyCard key={c.id} item={c} progress={LIVE ? undefined : demo.completed.includes(c.id) ? 7 : demo.progress[c.id]} />
              ))}
            </div>
          ) : (
            <div className={cn(card, "mt-3 p-8 text-center")}>
              <p className="font-semibold text-text">No journeys match these filters.</p>
              <button type="button" onClick={() => { setSubject(null); setCls(null); setQ(""); }} className={btn("secondary", "md", "mt-4")}>
                Clear filters
              </button>
            </div>
          )}
        </section>
      </div>

      <Sheet open={filtersOpen} onClose={() => setFiltersOpen(false)} title="Filters">
        {filters}
        <button type="button" onClick={() => setFiltersOpen(false)} className={btn("primary", "md", "mt-6 w-full")}>
          Show {results.length} journeys
        </button>
      </Sheet>

      <Sheet open={!!broad} onClose={() => setBroad(null)} title={`Start with ${broad ?? ""}`}>
        <p className="text-text-muted">That&apos;s a big topic. Pick a starter journey:</p>
        <ul className="mt-4 space-y-2">
          {((broad && BROAD[broad]) || []).map((t) => (
            <li key={t}>
              <Link href={journeyHref(CATALOGUE.find((c) => c.title === t)?.id ?? "", t)} className="flex min-h-12 items-center justify-between rounded-card border border-line px-4 font-semibold hover:bg-surface-2">
                {t} <Icon name="chevronRight" size={18} />
              </Link>
            </li>
          ))}
        </ul>
      </Sheet>
    </div>
  );
}
