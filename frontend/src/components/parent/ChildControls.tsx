"use client";

import { useEffect, useState } from "react";

import { Icon } from "@/components/ui/Icon";
import { Sheet, Switch, useToast } from "@/components/ui/Overlay";
import { LIVE, problemMessage } from "@/lib/api/auth";
import { getControls, patchControls, withdrawConsent, type ControlsUpdate, type ControlsView } from "@/lib/api/parent";
import { useRouter } from "@/i18n/navigation";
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

type Settings = { minutes: number; questions: number; newJourneys: boolean; blocked: string[]; weeklyEmail: boolean; review: boolean };

const humanize = (code: string) => {
  const t = code.replace(/_/g, " ");
  return t.charAt(0).toUpperCase() + t.slice(1);
};

function fromView(v: ControlsView): Settings {
  const c = v.controls;
  return {
    minutes: c.dailyTimeLimitMin ?? v.caps.timeLimit.max,
    questions: c.aiFollowupsPerDay,
    newJourneys: c.generationsEnabled,
    blocked: c.blockedCategories,
    weeklyEmail: c.weeklyEmail,
    review: c.conversationReview,
  };
}

function toUpdate(p: Partial<Settings>): ControlsUpdate {
  const u: ControlsUpdate = {};
  if (p.minutes !== undefined) u.dailyTimeLimitMin = p.minutes;
  if (p.questions !== undefined) u.aiFollowupsPerDay = p.questions;
  if (p.newJourneys !== undefined) u.generationsEnabled = p.newJourneys;
  if (p.blocked !== undefined) u.blockedCategories = p.blocked;
  if (p.weeklyEmail !== undefined) u.weeklyEmail = p.weeklyEmail;
  if (p.review !== undefined) u.conversationReview = p.review;
  return u;
}

/** Live: the child's controls and caps from the API; a change is saved at once and the server's answer wins. */
function useLiveControls(childId: string, enabled: boolean) {
  const [view, setView] = useState<ControlsView | null>(null);
  const [settings, setSettings] = useState<Settings | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!enabled) return;
    let cancelled = false;
    void getControls(childId).then((r) => {
      if (cancelled) return;
      if (r.ok) {
        setView(r.data);
        setSettings(fromView(r.data));
      } else setError(problemMessage(r.problem));
    });
    return () => {
      cancelled = true;
    };
  }, [childId, enabled]);

  /** Returns true when saved. `local` only moves the slider without saving. */
  async function save(patch: Partial<Settings>, local = false): Promise<boolean> {
    setSettings((cur) => (cur ? { ...cur, ...patch } : cur));
    if (local) return false;
    const r = await patchControls(childId, toUpdate(patch));
    if (r.ok) {
      setView(r.data);
      setSettings(fromView(r.data));
      setError(null);
      return true;
    }
    setError(problemMessage(r.problem));
    if (view) setSettings(fromView(view));
    return false;
  }
  return { view, settings, error, save };
}

/** S-PAR-03 · Controls: band-capped sliders/steppers, applied within 60s. */
export function ChildControls({ child }: { child: Profile }) {
  const demo = useDemo();
  const live = useLiveControls(child.id, LIVE);
  const c: Settings | null | undefined = LIVE ? live.settings : demo.controls[child.id];
  const cap = LIVE
    ? live.view
      ? { min: live.view.caps.timeLimit.min, max: live.view.caps.timeLimit.max, q: live.view.caps.maxFollowupsPerDay }
      : DEFAULT_CAP
    : (CAPS[child.band] ?? DEFAULT_CAP);
  const topics = LIVE && live.view ? live.view.caps.blockableCategories.map((id) => ({ id, label: humanize(id), desc: "" })) : TOPICS;
  const toast = useToast();
  const [withdraw, setWithdraw] = useState<0 | 1 | 2>(0);
  const [withdrawError, setWithdrawError] = useState<string | null>(null);
  const router = useRouter();

  async function confirmWithdraw() {
    if (!LIVE) {
      setWithdraw(0);
      toast.show(`Demo: ${child.name}'s profile would now be deactivated.`);
      return;
    }
    const r = await withdrawConsent(child.id);
    if (!r.ok) return setWithdrawError(problemMessage(r.problem));
    setWithdraw(0);
    router.push("/parent");
  }

  const saved = () => toast.show(`Saved. Applies to ${child.name}'s next activity.`);
  const save = (patch: Partial<Settings>) => {
    if (!LIVE) {
      demo.setControls(child.id, patch);
      saved();
      return;
    }
    void live.save(patch).then((ok) => ok && saved());
  };
  const slide = (minutes: number) => (LIVE ? void live.save({ minutes }, true) : demo.setControls(child.id, { minutes }));
  const commitSlider = () => (LIVE ? save({ minutes: c?.minutes ?? cap.max }) : saved());

  if (LIVE && live.error && !c) return <p role="alert" className="font-semibold text-retry">{live.error}</p>;
  if (!c) return LIVE ? <p role="status" className="text-text-muted">Loading controls…</p> : null;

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
          onChange={(e) => slide(Number(e.target.value))}
          onPointerUp={commitSlider}
          onKeyUp={commitSlider}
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

      {LIVE && live.error && <p role="alert" className="text-small font-semibold text-retry">{live.error}</p>}
      <section className={cn(card, "divide-y divide-line px-5")}>
        <Switch checked={c.newJourneys} onChange={(v) => save({ newJourneys: v })} label="New journeys made with AI" description="Off: only reviewed library lessons." />
        <Switch checked={c.weeklyEmail} onChange={(v) => save({ weeklyEmail: v })} label="Weekly email report" description="Sent every Sunday evening." />
        {(LIVE ? live.view?.caps.conversationReviewAvailable : child.band === "13-17") && (
          <Switch checked={c.review} onChange={(v) => save({ review: v })} label="Conversation review" description={`${child.name} is notified that you can see their questions.`} />
        )}
      </section>

      <section className={cn(card, "p-5")}>
        <h3 className="font-bold text-text">Blocked topics</h3>
        <ul className="mt-2 divide-y divide-line">
          {topics.map((t) => (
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
            <p className="text-text">{child.name} won&apos;t be able to use BALKADU. Their progress, skills and history will be deleted {LIVE ? <strong>after 7 days</strong> : <>on <strong>8 Dec 2026</strong></>}. You can undo this until then.</p>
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
              <Icon name="info" className="shrink-0 text-danger" /> {LIVE ? "You can undo this for 7 days. After that, deletion is permanent." : "You can undo this until 8 Dec 2026. After that, deletion is permanent."}
            </p>
            {withdrawError && <p role="alert" className="mt-3 text-small font-semibold text-retry">{withdrawError}</p>}
            <div className="mt-6 flex flex-col gap-2">
              <button type="button" onClick={() => void confirmWithdraw()} className={btn("danger", "md")}>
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
