"use client";

import { useLocale } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { JourneyRing, LinearStepProgress, STEP_KEYS, STEP_LABELS, stepLabel } from "@/components/brand/JourneyRing";
import { Kadu } from "@/components/brand/Kadu";
import { MasteryRing, masteryState, MASTERY_LABEL } from "@/components/brand/MasteryRing";
import { ActivityHost, ExplainBack, type ItemResult } from "@/components/learning/Activities";
import { JourneyCard, RecommendationCard, SourceBadge } from "@/components/learning/Cards";
import { DiagramFrame } from "@/components/learning/Diagram";
import { SkinRoot } from "@/components/shell/AppShell";
import { Icon } from "@/components/ui/Icon";
import { Sheet, useToast } from "@/components/ui/Overlay";
import { Link, useRouter } from "@/i18n/navigation";
import { btn, card, cn } from "@/lib/cn";
import { BADGES, CATALOGUE, JOURNEYS, type Journey } from "@/lib/demo/data";
import { useDemo } from "@/lib/demo/store";
import { LIVE } from "@/lib/api/auth";
import { isUuid } from "@/lib/api/learner";
import { LiveCreate } from "./LiveCreate";
import { LiveJourney } from "./LiveJourney";

export function JourneyStudio({ id }: { id: string }) {
  const demo = useDemo();
  if (LIVE && isUuid(id)) return <LiveJourney id={id} />;
  if (LIVE && id === "new") return <LiveCreate />;
  const journey = JOURNEYS[id];
  if (!journey) return <Generating />;
  return (
    <SkinRoot band={demo.profile.band}>
      <Studio key={journey.id} journey={journey} />
    </SkinRoot>
  );
}

function Studio({ journey }: { journey: Journey }) {
  const demo = useDemo();
  const router = useRouter();
  const locale = useLocale();
  const band = demo.profile.band;
  const canAsk = band === "13-17" || band === "18+";
  const canExplain = canAsk;
  const saved = demo.completed.includes(journey.id) ? 0 : (demo.progress[journey.id] ?? 0);

  const [step, setStep] = useState(saved);
  const [cardIx, setCardIx] = useState(0);
  const [results, setResults] = useState<ItemResult[] | null>(null);
  const [explainScore, setExplainScore] = useState<number | null>(null);
  const [created, setCreated] = useState(false);
  const [askOpen, setAskOpen] = useState(false);
  const [celebrate, setCelebrate] = useState<string | null>(null);
  const [term, setTerm] = useState<{ t: string; d: string } | null>(null);
  const [speaking, setSpeaking] = useState(false);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const completedRef = useRef(false);
  const toast = useToast();

  useEffect(() => {
    if (saved > 0) toast.show(`Welcome back to step ${saved + 1}`);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once on open
  }, []);

  const go = (s: number) => {
    window.speechSynthesis?.cancel();
    setSpeaking(false);
    setStep(s);
    demo.setProgress(journey.id, s);
    window.scrollTo({ top: 0 });
    setTimeout(() => headingRef.current?.focus(), 50);
  };

  // Evaluate: XP and mastery are server-computed in the real app; this mirrors the shape.
  const correct = results?.filter((r) => r.correct && r.scored).length ?? 0;
  const scored = results?.filter((r) => r.scored).length ?? 0;
  const itemXp = results?.reduce((a, r) => a + r.xp, 0) ?? 0;
  const xp = itemXp + 20 + (explainScore && explainScore >= 2 ? 10 : 0);
  const masteryTo = Math.min(95, journey.masteryFrom + correct * 4 + (explainScore ?? 1) * 2);

  useEffect(() => {
    if (step === 5 && !completedRef.current) {
      completedRef.current = true;
      const unlocked = demo.completeJourney(journey.id, xp);
      if (unlocked.length) setTimeout(() => setCelebrate(unlocked[0] ?? null), 1400);
    }
  }, [step, demo, journey.id, xp]);

  const speak = (text: string) => {
    const synth = window.speechSynthesis;
    if (!synth) return;
    if (speaking) {
      synth.cancel();
      setSpeaking(false);
      return;
    }
    const u = new SpeechSynthesisUtterance(text.replace(/\[\[|\]\]/g, ""));
    u.lang = locale === "en" ? "en-IN" : `${locale}-IN`;
    u.onend = () => setSpeaking(false);
    synth.speak(u);
    setSpeaking(true);
  };

  const canNext = step === 3 ? !!results : step === 4 ? (canExplain ? explainScore !== null : created) : step < 6;
  const next = () => {
    if (step === 1 && cardIx < journey.cards.length - 1) {
      setCardIx(cardIx + 1);
      return;
    }
    if (step < 6) go(step + 1);
  };
  const back = () => {
    if (step === 1 && cardIx > 0) return setCardIx(cardIx - 1);
    if (step > 0) go(step - 1);
  };

  const cardNow = journey.cards[cardIx] ?? journey.cards[0]!;
  const ownFooter = (step === 3 && !results) || (step === 4 && !(canExplain ? explainScore !== null : created));

  return (
    <div className="min-h-dvh pb-24 lg:pb-0">
      {/* Journey header */}
      <header className="sticky top-0 z-[var(--bk-z-sticky)] border-b border-line bg-surface/95 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-[1400px] items-center gap-2 px-2 md:h-16 md:px-4">
          <Link href="/app" aria-label="Exit journey (progress is saved)" className="grid size-11 shrink-0 place-items-center rounded-pill text-text hover:bg-surface-2">
            <Icon name="x" />
          </Link>
          <div className="min-w-0 flex-1">
            <p className="truncate font-display font-bold text-ink md:text-h4">{journey.title}</p>
            <p className="hidden truncate text-caption text-text-muted sm:block">
              {journey.subject} · {journey.classTag}
            </p>
          </div>
          <span className="hidden md:block">
            <SourceBadge source={journey.source} />
          </span>
          {canAsk && (
            <button type="button" onClick={() => setAskOpen(true)} className={btn("secondary", "sm", "lg:hidden")}>
              <Icon name="message" size={16} /> Ask
            </button>
          )}
        </div>
        <div className="px-4 pb-2 md:hidden">
          <LinearStepProgress current={step} label={`Step ${step + 1} of 7 · ${stepLabel(step)}`} />
        </div>
      </header>

      <div className="mx-auto grid max-w-[1400px] gap-6 px-4 pt-5 md:px-6 lg:grid-cols-12 lg:pt-8">
        {/* Step rail */}
        <aside className="hidden md:block lg:col-span-3">
          <div className="flex items-center gap-4 lg:sticky lg:top-24 lg:flex-col lg:items-stretch">
            <JourneyRing size={128} stroke={11} current={step} spark={false} label={`Step ${step + 1} of 7: ${stepLabel(step)}`} className="shrink-0 lg:mx-auto">
              <span>
                <span className="block font-display text-h3 font-bold text-ink">{step + 1}/7</span>
                <span className="block text-caption text-text-muted">{stepLabel(step)}</span>
              </span>
            </JourneyRing>
            <ol className="hidden flex-col gap-1 lg:flex">
              {STEP_KEYS.map((k, i) => {
                const reachable = i < step || (i === 1 && step > 1);
                return (
                  <li key={k}>
                    <button
                      type="button"
                      disabled={!reachable && i !== step}
                      onClick={() => reachable && go(i)}
                      aria-current={i === step ? "step" : undefined}
                      className={cn(
                        "flex min-h-11 w-full items-center gap-3 rounded-card px-3 text-left text-small font-semibold",
                        i === step ? "bg-ink-soft text-ink" : i < step ? "text-text hover:bg-surface-2" : "text-text-faint",
                      )}
                    >
                      <span className={cn("grid size-6 place-items-center rounded-pill text-caption", i < step ? "bg-ink text-surface" : i === step ? "bg-marigold text-ink-strong" : "border border-line-strong")}>
                        {i < step ? <Icon name="check" size={14} strokeWidth={3} /> : i + 1}
                      </span>
                      {STEP_LABELS[k]}
                      <span className="sr-only">{i < step ? ", completed" : i === step ? ", current" : ", locked"}</span>
                    </button>
                  </li>
                );
              })}
            </ol>
          </div>
        </aside>

        {/* Step canvas */}
        <main id="main" className="mx-auto w-full max-w-[720px] lg:col-span-6">
          <p className="hidden text-caption font-bold tracking-wide text-marigold-text uppercase md:block">
            Step {step + 1} of 7 · {stepLabel(step)}
          </p>

          {step === 0 && (
            <section className="bk-rise">
              <h1 ref={headingRef} tabIndex={-1} className="mt-1 text-h2 font-bold text-ink outline-none lg:text-h1">
                {journey.title}
              </h1>
              <div className={cn(card, "mt-5 overflow-hidden")}>
                <Illustration art={journey.art} />
                <div className="p-5 md:p-6">
                  <p className="text-body-lg text-text md:text-h4 md:leading-relaxed md:font-medium">{journey.hook}</p>
                  <button type="button" onClick={() => speak(journey.hook)} className={btn("ghost", "sm", "mt-3 -ml-3")}>
                    <Icon name="volume" size={18} /> {speaking ? "Stop" : "Listen"}
                  </button>
                </div>
              </div>
              <p className="mt-4 flex items-center gap-2 text-small text-text-muted">
                <Icon name="clock" size={16} /> About {journey.minutes} minutes · {journey.practice.length} practice questions
              </p>
            </section>
          )}

          {step === 1 && (
            <section className="bk-rise" key={cardIx}>
              <h1 ref={headingRef} tabIndex={-1} className="mt-1 text-h2 font-bold text-ink outline-none">
                {cardNow.title}
              </h1>
              <div className={cn(card, "mt-5 p-5 md:p-7")}>
                <p className="max-w-[68ch] text-body-lg leading-relaxed text-text">
                  <RichText text={cardNow.body} terms={cardNow.terms} onTerm={setTerm} />
                </p>
                <div className="mt-5 flex items-center justify-between">
                  <button type="button" onClick={() => speak(cardNow.body)} className={btn("ghost", "sm", "-ml-3")} aria-pressed={speaking}>
                    <Icon name="volume" size={18} /> {speaking ? "Stop" : "Read aloud"}
                  </button>
                  <span className="text-small font-semibold text-text-muted">
                    Card {cardIx + 1} of {journey.cards.length}
                  </span>
                </div>
              </div>
              <div className="mt-3 flex justify-center gap-1.5" aria-hidden="true">
                {journey.cards.map((_, i) => (
                  <span key={i} className={cn("h-2 rounded-pill transition-all", i === cardIx ? "w-6 bg-ink" : "w-2 bg-line-strong")} />
                ))}
              </div>
            </section>
          )}

          {step === 2 && (
            <section className="bk-rise">
              <h1 ref={headingRef} tabIndex={-1} className="mt-1 text-h2 font-bold text-ink outline-none">
                See it
              </h1>
              <div className="mt-5">
                <DiagramFrame diagram={journey.diagram} />
              </div>
              <div className="mt-4 rounded-card bg-marigold-soft p-5">
                <p className="flex items-center gap-2 font-bold text-ink">
                  <Icon name="eye" size={20} /> What to notice
                </p>
                <ul className="mt-2 space-y-1.5">
                  {journey.diagram.notice.map((n) => (
                    <li key={n} className="flex gap-2 text-text">
                      <Icon name="check" size={18} className="mt-1 shrink-0 text-success" /> {n}
                    </li>
                  ))}
                </ul>
              </div>
            </section>
          )}

          {step === 3 && (
            <section>
              <h1 ref={headingRef} tabIndex={-1} className="sr-only">
                Practise
              </h1>
              {results ? (
                <div className={cn(card, "bk-rise mt-2 p-6 text-center")}>
                  <p className="text-h3 font-bold text-ink">Practice done</p>
                  <p className="mt-1 text-text-muted">
                    {correct} of {scored} checked questions right. Let&apos;s lock it in.
                  </p>
                </div>
              ) : (
                <div className="mt-2">
                  <ActivityHost items={journey.practice} band={band} onDone={setResults} />
                </div>
              )}
            </section>
          )}

          {step === 4 && (
            <section className="mt-2">
              <h1 ref={headingRef} tabIndex={-1} className="sr-only">
                Create
              </h1>
              {canExplain ? (
                <ExplainBack prompt={journey.explainPrompt} keywords={journey.explainKeywords} onDone={(s) => { setExplainScore(s); go(5); }} />
              ) : created ? (
                <div className={cn(card, "bk-rise p-6 text-center")}>
                  <p className="text-h3 font-bold text-ink">Nice memory work</p>
                </div>
              ) : (
                <ActivityHost items={[journey.flash]} band={band} onDone={() => { setCreated(true); go(5); }} />
              )}
            </section>
          )}

          {step === 5 && (
            <section className="bk-rise">
              <h1 ref={headingRef} tabIndex={-1} className="mt-1 text-h2 font-bold text-ink outline-none">
                {band === "9-12" ? "Great work!" : "Your results"}
              </h1>
              <div className="mt-5 grid gap-4 sm:grid-cols-2">
                <div className={cn(card, "p-5")}>
                  <p className="text-small font-semibold text-text-muted">Score</p>
                  <p className="mt-1 font-display text-h1 font-bold text-ink tabular-nums">
                    {correct} <span className="text-h3 text-text-muted">of {scored || journey.practice.length}</span>
                  </p>
                  <p className="text-small text-text-muted">checked questions correct</p>
                </div>
                {!demo.hideGame && (
                  <div className={cn(card, "relative overflow-hidden bg-marigold-soft p-5")}>
                    <p className="text-small font-semibold text-text-muted">XP earned</p>
                    <p className="bk-pop mt-1 font-display text-h1 font-bold text-ink tabular-nums">+{xp}</p>
                    <p className="text-small text-text-muted">from learning, not time spent</p>
                  </div>
                )}
              </div>
              <div className={cn(card, "mt-4 flex items-center gap-4 p-5")}>
                <MasteryRing score={masteryTo} size={72} />
                <div>
                  <p className="font-bold text-ink">{journey.skill}</p>
                  <p className="text-text">
                    <span className="tabular-nums">{journey.masteryFrom}</span> → <strong className="tabular-nums">{masteryTo}</strong> · {MASTERY_LABEL[masteryState(masteryTo)]}
                  </p>
                  <p className="text-small text-text-muted">
                    {masteryTo >= 80 ? "Mastered. We'll check back in a few weeks." : "Not mastered yet. One more short session tomorrow will help."}
                  </p>
                </div>
              </div>
            </section>
          )}

          {step === 6 && (
            <section className="bk-rise">
              <h1 ref={headingRef} tabIndex={-1} className="mt-1 text-h2 font-bold text-ink outline-none">
                What&apos;s next
              </h1>
              <div className="mt-5 grid gap-3 sm:grid-cols-2">
                {journey.next.map((r) => (
                  <RecommendationCard key={r.title} rec={r} />
                ))}
              </div>
              <Link href="/app" className={btn("primary", "md", "mt-6 w-full sm:w-auto")}>
                Back to home
              </Link>
            </section>
          )}

          <button type="button" className="mt-8 inline-flex items-center gap-1.5 text-small font-semibold text-text-muted underline underline-offset-4">
            <Icon name="flag" size={16} /> Report a problem
          </button>
        </main>

        {/* Ask panel (13+ only; under-13s have no AI follow-ups, D-012) */}
        <aside className="hidden lg:col-span-3 lg:block">
          {canAsk ? (
            <div className={cn(card, "sticky top-24 p-4")}>
              <AskPanel journey={journey} step={step} />
            </div>
          ) : (
            <div className="sticky top-24 flex flex-col items-center gap-3 rounded-card bg-surface-2 p-5 text-center">
              <Kadu size={72} mood="hello" />
              <p className="text-small text-text">Stuck? Read the card again, or tap a dotted word to see what it means.</p>
            </div>
          )}
        </aside>
      </div>

      {/* Footer nav */}
      {!ownFooter && (
        <footer className="fixed inset-x-0 bottom-0 z-[var(--bk-z-sticky)] border-t border-line bg-surface/95 pb-[env(safe-area-inset-bottom)] backdrop-blur lg:static lg:mt-10 lg:border-0 lg:bg-transparent">
          <div className="mx-auto flex max-w-[720px] items-center gap-3 px-4 py-3">
            <button type="button" onClick={back} disabled={step === 0 && cardIx === 0} className={btn("secondary", "md")}>
              <Icon name="arrowLeft" size={18} /> <span className="hidden sm:inline">Back</span>
            </button>
            {step < 6 ? (
              <button type="button" onClick={next} disabled={!canNext} className={btn(step === 0 ? "accent" : "primary", "md", "flex-1")}>
                {step === 0 ? "Let's go" : step === 1 && cardIx < journey.cards.length - 1 ? "Next card" : "Next"}
                <Icon name="arrowRight" size={18} />
              </button>
            ) : (
              <button type="button" onClick={() => router.push("/app")} className={btn("primary", "md", "flex-1")}>
                Finish
              </button>
            )}
          </div>
        </footer>
      )}

      {canAsk && (
        <Sheet open={askOpen} onClose={() => setAskOpen(false)} title="Ask about this step" variant="drawer">
          <AskPanel journey={journey} step={step} />
        </Sheet>
      )}

      <Sheet open={!!term} onClose={() => setTerm(null)} title={term?.t ?? ""} maxWidth={420}>
        <p className="text-body-lg text-text">{term?.d}</p>
      </Sheet>

      <Celebration badgeId={celebrate} onClose={() => setCelebrate(null)} child={band === "9-12" || band === "5-8"} />
      {toast.node}
    </div>
  );
}

function RichText({ text, terms, onTerm }: { text: string; terms: Record<string, string>; onTerm: (t: { t: string; d: string }) => void }) {
  const parts = text.split(/(\[\[[^\]]+\]\])/g);
  return (
    <>
      {parts.map((p, i) => {
        const m = p.match(/^\[\[(.+)\]\]$/);
        if (!m) return <span key={i}>{p}</span>;
        const word = m[1];
        return (
          <button
            key={i}
            type="button"
            onClick={() => onTerm({ t: word ?? "", d: terms[word ?? ""] ?? "" })}
            className="rounded-xs bg-marigold-soft px-1 font-semibold text-ink underline decoration-dotted decoration-2 underline-offset-4"
          >
            {word}
          </button>
        );
      })}
    </>
  );
}

function AskPanel({ journey, step }: { journey: Journey; step: number }) {
  const demo = useDemo();
  const [q, setQ] = useState("");
  const [qas, setQas] = useState<{ q: string; a: string; kind: "answer" | "redirect" }[]>([]);
  const [loading, setLoading] = useState(false);
  const left = demo.questionsLeft;

  const ask = () => {
    const text = q.trim();
    if (!text || left <= 0) return;
    setLoading(true);
    setQ("");
    setTimeout(() => {
      const offTopic = /cricket|movie|song|game|ipl/i.test(text);
      setQas((s) => [
        ...s,
        offTopic
          ? { q: text, a: "That's a different topic. Start a new journey on it? (No question used.)", kind: "redirect" }
          : {
              q: text,
              a: `Good question. In “${journey.title}”, the key idea at this step (${stepLabel(step)}) is: ${(journey.cards[Math.min(step, journey.cards.length - 1)] ?? journey.cards[0]!).body.replace(/\[\[|\]\]/g, "").split(". ")[0]}.`,
              kind: "answer",
            },
      ]);
      if (!offTopic) demo.set({ questionsLeft: left - 1 });
      setLoading(false);
    }, 1200);
  };

  return (
    <div>
      <div className="flex items-center justify-between">
        <h2 className="font-bold text-ink">Ask about this step</h2>
        <span className="text-caption font-semibold text-text-muted tabular-nums">{left}/5 left today</span>
      </div>
      <ul className="mt-3 max-h-[50dvh] space-y-3 overflow-y-auto">
        {qas.length === 0 && <li className="rounded-card bg-surface-2 p-3 text-small text-text-muted">Your questions about this journey appear here.</li>}
        {qas.map((x, i) => (
          <li key={i} className="rounded-card border border-line p-3">
            <p className="text-small font-bold text-text">Q: {x.q}</p>
            <p className="mt-1 text-small text-text">{x.a}</p>
            {x.kind === "answer" ? (
              <p className="mt-2 text-caption font-semibold text-text-muted">Made with AI</p>
            ) : (
              <Link href={`/app/learn?q=${encodeURIComponent(x.q)}`} className={btn("secondary", "sm", "mt-2")}>
                Start a new journey
              </Link>
            )}
          </li>
        ))}
        {loading && <li className="bk-pulse h-16 rounded-card bg-surface-2" aria-label="Thinking" />}
      </ul>
      <form
        className="mt-3"
        onSubmit={(e) => {
          e.preventDefault();
          ask();
        }}
      >
        <label htmlFor="ask-q" className="sr-only">
          Your question
        </label>
        <textarea
          id="ask-q"
          value={q}
          maxLength={200}
          rows={2}
          disabled={left <= 0}
          onChange={(e) => setQ(e.target.value)}
          placeholder={left > 0 ? "Why is 1/3 bigger than 1/4?" : "You've used today's questions. Back tomorrow."}
          className="w-full rounded-card border-2 border-line bg-surface-2 p-3 text-small outline-none focus:border-ink disabled:opacity-60"
        />
        <div className="mt-2 flex items-center justify-between">
          <span className="text-caption text-text-faint tabular-nums">{q.length}/200</span>
          <button type="submit" disabled={!q.trim() || left <= 0 || loading} className={btn("primary", "sm")}>
            Ask
          </button>
        </div>
      </form>
    </div>
  );
}

/** S-RWD-03 · Celebration sheet: once per event, auto-dismiss after 4s for 13+. */
function Celebration({ badgeId, onClose, child }: { badgeId: string | null; onClose: () => void; child: boolean }) {
  const badge = BADGES.find((b) => b.id === badgeId);
  useEffect(() => {
    if (!badgeId || child) return;
    const t = setTimeout(onClose, 4000);
    return () => clearTimeout(t);
  }, [badgeId, child, onClose]);
  return (
    <Sheet open={!!badge} onClose={onClose} title="Badge unlocked" maxWidth={420} hideTitle>
      {badge && (
        <div className="py-4 text-center">
          {child ? (
            <div className="mx-auto w-fit">
              <Kadu size={96} mood="cheer" />
            </div>
          ) : (
            <span className="bk-pop mx-auto grid size-28 place-items-center rounded-pill bg-marigold text-ink-strong shadow-2">
              <Icon name={badge.icon} size={52} />
            </span>
          )}
          <p className="mt-5 text-caption font-bold tracking-wide text-marigold-text uppercase">New badge</p>
          <h2 className="mt-1 text-h2 font-bold text-ink">{badge.name}</h2>
          <p className="mt-1 text-text-muted">{badge.how}</p>
          <button type="button" onClick={onClose} className={btn("primary", "md", "mt-6 w-full")}>
            Continue
          </button>
        </div>
      )}
    </Sheet>
  );
}

function Illustration({ art }: { art: Journey["art"] }) {
  return (
    <svg viewBox="0 0 600 220" className="block h-auto w-full bg-marigold-soft" aria-hidden="true">
      {art === "fractions" ? (
        <>
          <circle cx="200" cy="115" r="80" fill="#E9C48A" stroke="var(--bk-color-brand-ink)" strokeWidth="4" />
          <path d="M200 115 L200 35 A80 80 0 0 1 269 155 Z" fill="var(--bk-color-brand-marigold)" stroke="var(--bk-color-brand-ink)" strokeWidth="4" />
          <line x1="200" y1="115" x2="131" y2="155" stroke="var(--bk-color-brand-ink)" strokeWidth="4" />
          <circle cx="410" cy="115" r="80" fill="#E9C48A" stroke="var(--bk-color-brand-ink)" strokeWidth="4" />
          <path d="M410 115 L410 35 A80 80 0 0 1 490 115 Z" fill="var(--bk-color-brand-marigold)" stroke="var(--bk-color-brand-ink)" strokeWidth="4" />
          <line x1="410" y1="115" x2="410" y2="195" stroke="var(--bk-color-brand-ink)" strokeWidth="4" />
          <line x1="330" y1="115" x2="490" y2="115" stroke="var(--bk-color-brand-ink)" strokeWidth="4" />
          <text x="200" y="215" textAnchor="middle" fontSize="18" fontWeight="700" fill="var(--bk-color-brand-ink)">1/3</text>
          <text x="410" y="215" textAnchor="middle" fontSize="18" fontWeight="700" fill="var(--bk-color-brand-ink)">1/4</text>
          <text x="305" y="122" textAnchor="middle" fontSize="40" fontWeight="800" fill="var(--bk-color-brand-ink)">?</text>
        </>
      ) : (
        <>
          <rect x="90" y="95" width="180" height="34" rx="17" fill="var(--bk-color-neutral-surface)" stroke="var(--bk-color-brand-ink)" strokeWidth="4" />
          <rect x="100" y="103" width="100" height="18" rx="9" fill="var(--bk-color-brand-marigold)" />
          <line x1="270" y1="112" x2="310" y2="112" stroke="var(--bk-color-brand-ink)" strokeWidth="4" />
          {[0, 1, 2, 3, 4].map((i) => (
            <g key={i} transform={`translate(${380 + (i % 3) * 60} ${60 + Math.floor(i / 3) * 80 + (i % 2) * 20})`}>
              <circle r="24" fill="var(--bk-color-feedback-info-soft)" stroke="var(--bk-color-feedback-info)" strokeWidth="4" />
              <path d="M-10 -4 L0 6 L12 -10" stroke="var(--bk-color-feedback-success)" strokeWidth="4" fill="none" strokeLinecap="round" />
            </g>
          ))}
        </>
      )}
    </svg>
  );
}

/** Generating state (no library match): pulsing ring, real status steps, fallback after a while. */
function Generating() {
  const params = useSearchParams();
  const topic = params.get("topic") ?? "your topic";
  const demo = useDemo();
  const [t, setT] = useState(0);
  useEffect(() => {
    const i = setInterval(() => setT((x) => x + 1), 1000);
    return () => clearInterval(i);
  }, []);
  const status = ["Understanding your question…", "Finding the best examples…", "Drawing the diagram…", "Checking the answers…"][Math.min(3, Math.floor(t / 2))];
  const failed = t >= 9;
  const related = CATALOGUE.filter((c) => c.bands.includes(demo.profile.band) && JOURNEYS[c.id]).slice(0, 3);

  return (
    <SkinRoot band={demo.profile.band}>
      <header className="flex h-14 items-center gap-2 border-b border-line bg-surface px-2 md:h-16 md:px-4">
        <Link href="/app/learn" aria-label="Exit" className="grid size-11 place-items-center rounded-pill hover:bg-surface-2">
          <Icon name="x" />
        </Link>
        <p className="truncate font-display font-bold text-ink md:text-h4">{topic}</p>
      </header>
      <main id="main" className="mx-auto max-w-[680px] px-4 py-10 text-center">
        {!failed ? (
          <>
            <div className="mx-auto w-fit">
              <JourneyRing size={140} stroke={11} pulsing />
            </div>
            <h1 className="mt-6 text-h2 font-bold text-ink">Building your journey</h1>
            <p className="mt-2 text-text-muted" aria-live="polite">
              {status}
            </p>
            {t >= 6 && <p className="mt-2 text-small text-text-faint">Still working, this one&apos;s new.</p>}
            <div className={cn(card, "mt-8 space-y-3 p-6 text-left")} aria-hidden="true">
              <div className="bk-pulse h-6 w-2/3 rounded-pill bg-surface-2" />
              <div className="bk-pulse h-4 w-full rounded-pill bg-surface-2" />
              <div className="bk-pulse h-4 w-5/6 rounded-pill bg-surface-2" />
              <div className="bk-pulse h-4 w-3/4 rounded-pill bg-surface-2" />
            </div>
          </>
        ) : (
          <div className="bk-rise">
            <div className="mx-auto grid size-16 place-items-center rounded-pill bg-info-soft text-info">
              <Icon name="info" size={32} />
            </div>
            <h1 className="mt-4 text-h2 font-bold text-ink">We couldn&apos;t finish this journey yet</h1>
            <p className="mt-2 text-text-muted">It didn&apos;t pass our checks, so we won&apos;t show it. These ready lessons are close.</p>
            <div className="mt-6 grid gap-3 text-left sm:grid-cols-2">
              {related.map((c) => (
                <JourneyCard key={c.id} item={c} />
              ))}
            </div>
            <p className="mt-6 text-caption text-text-faint">Demo: generation needs the backend, so this preview always shows the fallback.</p>
          </div>
        )}
      </main>
    </SkinRoot>
  );
}
