"use client";

import { useState } from "react";

import { Icon } from "@/components/ui/Icon";
import { Sheet, Switch, useToast } from "@/components/ui/Overlay";
import { btn, card, cn } from "@/lib/cn";
import type { Profile } from "@/lib/demo/data";
import { useDemo } from "@/lib/demo/store";

const DEFAULT_CAP = { min: 15, max: 90, q: 0 };
const CAPS: Record<string, { min: number; max: number; q: number }> = {
  "5-8": { min: 10, max: 45, q: 0 },
  "9-12": { min: 15, max: 90, q: 0 },
  "13-17": { min: 15, max: 180, q: 10 },
};

const TOPICS = [
  { id: "violence", label: "Violence and war", desc: "Battles, weapons and crime in detail." },
  { id: "romance", label: "Relationships", desc: "Dating and romance topics." },
  { id: "news", label: "Current affairs", desc: "News and politics." },
  { id: "horror", label: "Scary stories", desc: "Ghosts, horror and frightening content." },
];

/** S-PAR-03 · Controls: band-capped sliders/steppers, applied within 60s. */
export function ChildControls({ child }: { child: Profile }) {
  const demo = useDemo();
  const c = demo.controls[child.id];
  const cap = CAPS[child.band] ?? DEFAULT_CAP;
  const toast = useToast();
  const [withdraw, setWithdraw] = useState<0 | 1 | 2>(0);

  const save = (patch: Parameters<typeof demo.setControls>[1]) => {
    demo.setControls(child.id, patch);
    toast.show(`Saved. Applies to ${child.name}'s next activity.`);
  };

  if (!c) return null;

  return (
    <div className="flex flex-col gap-4">
      <section className={cn(card, "p-5")}>
        <div className="flex items-center justify-between gap-3">
          <label htmlFor={`time-${child.id}`} className="font-bold text-text">
            Daily time limit
          </label>
          <span className="rounded-pill bg-ink-soft px-3 py-1 font-display font-bold text-ink tabular-nums">{c.minutes} min</span>
        </div>
        <input
          id={`time-${child.id}`}
          type="range"
          min={cap.min}
          max={cap.max}
          step={5}
          value={c.minutes}
          onChange={(e) => demo.setControls(child.id, { minutes: Number(e.target.value) })}
          onPointerUp={() => toast.show(`Saved. Applies to ${child.name}'s next activity.`)}
          onKeyUp={() => toast.show(`Saved. Applies to ${child.name}'s next activity.`)}
          className="mt-4 h-2 w-full cursor-pointer accent-[var(--bk-color-brand-ink)]"
        />
        <p className="mt-1 flex justify-between text-caption text-text-muted">
          <span>{cap.min} min</span>
          <span>Range for this age: {cap.min}–{cap.max} min</span>
          <span>{cap.max} min</span>
        </p>
      </section>

      <section className={cn(card, "p-5")}>
        <p className="font-bold text-text">AI questions per day</p>
        {cap.q === 0 ? (
          <p className="mt-1 text-small text-text-muted">Not available under 13. Children learn from reviewed lessons and practice only.</p>
        ) : (
          <div className="mt-3 flex items-center gap-4">
            <button type="button" aria-label="Fewer" disabled={c.questions <= 0} onClick={() => save({ questions: c.questions - 1 })} className="grid size-11 place-items-center rounded-pill border border-line-strong text-h4 font-bold disabled:opacity-40">
              −
            </button>
            <span className="min-w-12 text-center font-display text-h3 font-bold text-ink tabular-nums" aria-live="polite">
              {c.questions}
            </span>
            <button type="button" aria-label="More" disabled={c.questions >= cap.q} onClick={() => save({ questions: c.questions + 1 })} className="grid size-11 place-items-center rounded-pill border border-line-strong text-h4 font-bold disabled:opacity-40">
              +
            </button>
            <span className="text-small text-text-muted">max {cap.q} for this age</span>
          </div>
        )}
      </section>

      <section className={cn(card, "divide-y divide-line px-5")}>
        <Switch checked={c.newJourneys} onChange={(v) => save({ newJourneys: v })} label="New journeys made with AI" description="Off: only reviewed library lessons." />
        <Switch checked={c.weeklyEmail} onChange={(v) => save({ weeklyEmail: v })} label="Weekly email report" description="Sent every Sunday evening." />
        {child.band === "13-17" && (
          <Switch checked={c.review} onChange={(v) => save({ review: v })} label="Conversation review" description={`${child.name} is notified that you can see their questions.`} />
        )}
      </section>

      <section className={cn(card, "p-5")}>
        <h3 className="font-bold text-text">Blocked topics</h3>
        <ul className="mt-2 divide-y divide-line">
          {TOPICS.map((t) => (
            <li key={t.id}>
              <Switch
                checked={c.blocked.includes(t.id)}
                onChange={(v) => save({ blocked: v ? [...c.blocked, t.id] : c.blocked.filter((x) => x !== t.id) })}
                label={t.label}
                description={t.desc}
              />
            </li>
          ))}
        </ul>
      </section>

      <section className={cn(card, "border-danger/40 p-5")}>
        <h3 className="font-bold text-danger">Withdraw consent and delete profile</h3>
        <p className="mt-1 text-small text-text-muted">{child.name}&apos;s profile stops working immediately and is deleted after 7 days.</p>
        <button type="button" onClick={() => setWithdraw(1)} className={btn("danger", "md", "mt-3")}>
          Withdraw consent
        </button>
      </section>

      <Sheet open={withdraw > 0} onClose={() => setWithdraw(0)} title={withdraw === 1 ? "Withdraw consent?" : "Are you sure?"}>
        {withdraw === 1 ? (
          <>
            <p className="text-text">{child.name} won&apos;t be able to use BALKADU. Their progress, skills and history will be deleted on <strong>8 Dec 2026</strong>. You can undo this until then.</p>
            <div className="mt-6 flex flex-col gap-2">
              <button type="button" onClick={() => setWithdraw(2)} className={btn("danger", "md")}>
                Continue
              </button>
              <button type="button" onClick={() => setWithdraw(0)} className={btn("ghost", "md")}>
                Keep {child.name}&apos;s profile
              </button>
            </div>
          </>
        ) : (
          <>
            <p className="flex gap-2 text-text">
              <Icon name="info" className="shrink-0 text-danger" /> You can undo this until 8 Dec 2026. After that, deletion is permanent.
            </p>
            <div className="mt-6 flex flex-col gap-2">
              <button type="button" onClick={() => { setWithdraw(0); toast.show(`Demo: ${child.name}'s profile would now be deactivated.`); }} className={btn("danger", "md")}>
                Withdraw consent and schedule deletion
              </button>
              <button type="button" onClick={() => setWithdraw(0)} className={btn("ghost", "md")}>
                Cancel
              </button>
            </div>
          </>
        )}
      </Sheet>
      {toast.node}
    </div>
  );
}
