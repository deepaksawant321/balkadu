"use client";

import { useState } from "react";

import { MasteryRing, masteryState, MASTERY_LABEL, type MasteryState } from "@/components/brand/MasteryRing";
import { journeyHref } from "@/components/learning/Cards";
import { Icon } from "@/components/ui/Icon";
import { Chip } from "@/components/ui/Overlay";
import { Link } from "@/i18n/navigation";
import { btn, card, cn } from "@/lib/cn";
import { SKILLS, type Skill } from "@/lib/demo/data";
import { useDemo } from "@/lib/demo/store";

// S-RWD-02 · My skills: subject tabs → chapters → skill rows; map view for Explorers.
export default function SkillsPage() {
  const demo = useDemo();
  const [subject, setSubject] = useState<"Maths" | "Science">("Maths");
  const [filter, setFilter] = useState<MasteryState | null>(null);
  const [view, setView] = useState<"list" | "map">(demo.profile.band === "9-12" ? "map" : "list");
  const [selected, setSelected] = useState<Skill | null>(null);

  const skills = SKILLS.filter((s) => s.subject === subject).filter((s) => !filter || masteryState(s.score, s.fading) === filter);
  const chapters = [...new Set(skills.map((s) => s.chapter))];

  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="text-h2 font-bold text-ink lg:text-h1">My skills</h1>
        <div className="inline-flex rounded-pill border border-line bg-surface p-1" role="group" aria-label="View">
          {(["list", "map"] as const).map((v) => (
            <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)} className={cn("min-h-9 rounded-pill px-4 text-small font-semibold capitalize", view === v ? "bg-ink text-surface" : "text-text-muted")}>
              {v}
            </button>
          ))}
        </div>
      </div>

      <div role="tablist" aria-label="Subjects" className="mt-5 flex gap-1 border-b border-line">
        {(["Maths", "Science"] as const).map((s) => (
          <button key={s} type="button" role="tab" aria-selected={subject === s} onClick={() => setSubject(s)} className={cn("-mb-px min-h-11 border-b-3 px-4 font-semibold", subject === s ? "border-ink text-ink" : "border-transparent text-text-muted")}>
            {s}
          </button>
        ))}
      </div>

      <div className="bk-scroll-x -mx-4 mt-4 flex gap-2 overflow-x-auto px-4">
        {(["learning", "practising", "mastered", "fading"] as const).map((f) => (
          <Chip key={f} className="shrink-0" selected={filter === f} onClick={() => setFilter(filter === f ? null : f)}>
            {MASTERY_LABEL[f]}
          </Chip>
        ))}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8">
          {view === "list" ? (
            <div className="space-y-4">
              {chapters.map((ch) => (
                <details key={ch} open className={cn(card, "group overflow-hidden")}>
                  <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between px-5 font-bold text-ink">
                    {ch}
                    <Icon name="chevronDown" className="transition group-open:rotate-180" />
                  </summary>
                  <ul className="divide-y divide-line border-t border-line">
                    {skills
                      .filter((s) => s.chapter === ch)
                      .map((s) => (
                        <SkillRow key={s.id} skill={s} onSelect={() => setSelected(s)} />
                      ))}
                  </ul>
                </details>
              ))}
              {!skills.length && <p className={cn(card, "p-6 text-center text-text-muted")}>No skills in this state yet.</p>}
            </div>
          ) : (
            <SkillMap skills={skills} onSelect={setSelected} />
          )}
        </div>
        <aside className="lg:col-span-4">
          {selected ? (
            <div className={cn(card, "bk-rise p-5 lg:sticky lg:top-24")}>
              <div className="flex items-center gap-3">
                <MasteryRing score={selected.score} state={masteryState(selected.score, selected.fading)} size={56} />
                <div>
                  <h2 className="text-h4 font-bold text-ink">{selected.name}</h2>
                  <p className="text-small text-text-muted">
                    {MASTERY_LABEL[masteryState(selected.score, selected.fading)]}
                    {selected.score !== null && ` · mastery ${selected.score}`}
                  </p>
                </div>
              </div>
              <p className="mt-4 text-small text-text">
                {selected.fading
                  ? "You mastered this a while ago. A 2-minute review keeps it fresh."
                  : selected.score === null
                    ? "You haven't started this skill yet. It builds on the ones before it."
                    : "A few more correct answers across two sessions will move this forward."}
              </p>
              <Link href={journeyHref("comparing-fractions")} className={btn("primary", "md", "mt-4 w-full")}>
                {selected.fading ? "Review" : selected.score === null ? "Start" : "Practise"}
              </Link>
            </div>
          ) : (
            <div className={cn(card, "p-5")}>
              <h2 className="font-bold text-ink">Explored topics</h2>
              <p className="mt-1 text-small text-text-muted">Open topics you&apos;ve learned about (no mastery score).</p>
              <ul className="mt-3 flex flex-wrap gap-2">
                {["Monsoon", "Black holes", "Sea forts", "UPI"].map((t) => (
                  <li key={t} className="rounded-pill bg-surface-2 px-3 py-1 text-small font-semibold">
                    {t}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}

function SkillRow({ skill, onSelect }: { skill: Skill; onSelect: () => void }) {
  const state = masteryState(skill.score, skill.fading);
  return (
    <li className="flex items-center gap-3 px-5 py-3">
      <button type="button" onClick={onSelect} className="flex flex-1 items-center gap-3 text-left">
        <MasteryRing score={skill.score} state={state} size={40} />
        <span>
          <span className="block font-semibold text-text">{skill.name}</span>
          <span className="block text-caption text-text-muted">{MASTERY_LABEL[state]}</span>
        </span>
      </button>
      {state !== "mastered" && (
        <Link href={journeyHref("comparing-fractions")} className={btn("secondary", "sm")}>
          {state === "fading" ? "Review" : "Practise"}
        </Link>
      )}
    </li>
  );
}

/** Stepping-stone path with prerequisite connectors (SVG + list fallback). */
function SkillMap({ skills, onSelect }: { skills: Skill[]; onSelect: (s: Skill) => void }) {
  return (
    <div className={cn(card, "overflow-hidden bg-[linear-gradient(180deg,var(--bk-color-neutral-surface),var(--bk-color-neutral-surface-2))] p-4 md:p-8")}>
      <ol className="relative mx-auto flex max-w-md flex-col gap-6">
        {skills.map((s, i) => {
          const state = masteryState(s.score, s.fading);
          return (
            <li key={s.id} className={cn("relative flex", i % 2 ? "justify-end" : "justify-start")}>
              {i < skills.length - 1 && (
                <svg aria-hidden="true" className="absolute top-12 left-1/2 h-10 w-1/2 -translate-x-1/2" viewBox="0 0 100 40" preserveAspectRatio="none">
                  <path d={i % 2 ? "M90 0 C 90 30, 10 10, 10 40" : "M10 0 C 10 30, 90 10, 90 40"} stroke="var(--bk-color-neutral-line-strong)" strokeWidth="3" strokeDasharray="6 6" fill="none" vectorEffect="non-scaling-stroke" />
                </svg>
              )}
              <button
                type="button"
                onClick={() => onSelect(s)}
                className={cn(
                  "relative z-10 flex w-[70%] items-center gap-3 rounded-[var(--bk-radius-lg)] border-2 bg-surface p-3 text-left shadow-1 transition hover:shadow-2",
                  state === "mastered" ? "border-success" : state === "practising" ? "border-info" : state === "learning" ? "border-marigold" : "border-line",
                )}
              >
                <MasteryRing score={s.score} state={state} size={40} />
                <span>
                  <span className="block font-bold text-text">{s.name}</span>
                  <span className="block text-caption text-text-muted">{MASTERY_LABEL[state]}</span>
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
