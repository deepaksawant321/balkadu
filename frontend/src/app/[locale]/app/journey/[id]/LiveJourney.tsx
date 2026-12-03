"use client";

import { useEffect, useRef, useState } from "react";

import { LinearStepProgress, stepLabel } from "@/components/brand/JourneyRing";
import { SkinRoot } from "@/components/shell/AppShell";
import { Icon } from "@/components/ui/Icon";
import { LivePractice, type LiveResult } from "@/components/learning/LivePractice";
import { Sheet } from "@/components/ui/Overlay";
import { Link } from "@/i18n/navigation";
import { problemMessage } from "@/lib/api/auth";
import { cardsOf, getJourney, openSession, practiceItems, saveStep, splitTerms, type JourneyView, type KeyTerm, type SessionOut } from "@/lib/api/studio";
import { btn, card, cn } from "@/lib/cn";

// A real journey: Discover (hook), Understand (cards), Visualise (what to notice) and Practise (graded by the server).
// Create, results, recommendations and follow-ups come in the next slices, so the path ends after practice.
const LAST_STEP = 3;

export function LiveJourney({ id }: { id: string }) {
  const [state, setState] = useState<{ journey: JourneyView; session: SessionOut } | { error: string } | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const [journey, session] = await Promise.all([getJourney(id), openSession(id)]);
      if (cancelled) return;
      if (!journey.ok) return setState({ error: problemMessage(journey.problem) });
      if (!session.ok) return setState({ error: problemMessage(session.problem) });
      setState({ journey: journey.data, session: session.data });
    })();
    return () => {
      cancelled = true;
    };
  }, [id]);

  if (!state) return <Shell><p role="status" className="p-6 text-text-muted">Opening your journey…</p></Shell>;
  if ("error" in state)
    return (
      <Shell>
        <div className="mx-auto max-w-[560px] p-6">
          <p role="alert" className="font-semibold text-retry">{state.error}</p>
          <Link href="/app/learn" className={btn("secondary", "md", "mt-4")}>Back to Learn</Link>
        </div>
      </Shell>
    );
  return <Shell><Reading journey={state.journey} session={state.session} /></Shell>;
}

function Shell({ children }: { children: React.ReactNode }) {
  return <SkinRoot band="18+"><div className="min-h-dvh">{children}</div></SkinRoot>;
}

function Reading({ journey, session }: { journey: JourneyView; session: SessionOut }) {
  const cards = cardsOf(journey.steps.find((s) => s.kind === "understand"));
  const visual = journey.steps.find((s) => s.kind === "visualise");
  const notices = (visual?.visuals ?? []).flatMap((v) => (Array.isArray(v.notice) ? (v.notice as unknown[]).filter((n): n is string => typeof n === "string") : []));
  const hook = journey.steps.find((s) => s.kind === "discover")?.hook ?? journey.learningObjective;

  // The server counts steps from 1; resume where the learner left off, within the part that is wired.
  const [step, setStep] = useState(Math.min(Math.max(session.currentStep - 1, 0), LAST_STEP + 1));
  const [cardIx, setCardIx] = useState(0);
  const [done, setDone] = useState<LiveResult[] | null>(null);
  const questions = practiceItems(journey);
  const [term, setTerm] = useState<KeyTerm | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);

  const go = (s: number) => {
    setStep(s);
    window.scrollTo({ top: 0 });
    setTimeout(() => headingRef.current?.focus(), 50);
    void saveStep(session.id, s + 1).then((r) => setSaveError(r.ok ? null : problemMessage(r.problem)));
  };
  const next = () => (step === 1 && cardIx < cards.length - 1 ? setCardIx(cardIx + 1) : go(step + 1));
  const back = () => (step === 1 && cardIx > 0 ? setCardIx(cardIx - 1) : step > 0 && go(step - 1));

  const cardNow = cards[cardIx];
  const reachedEnd = step > LAST_STEP || (step === LAST_STEP && !!done);
  const practising = step === LAST_STEP && !done;

  return (
    <>
      <header className="sticky top-0 z-[var(--bk-z-sticky)] border-b border-line bg-surface/95 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-[720px] items-center gap-2 px-2 md:h-16 md:px-4">
          <Link href="/app/learn" aria-label="Exit journey (progress is saved)" className="grid size-11 shrink-0 place-items-center rounded-pill text-text hover:bg-surface-2">
            <Icon name="x" />
          </Link>
          <p className="min-w-0 flex-1 truncate font-display font-bold text-ink md:text-h4">{journey.title}</p>
        </div>
        <div className="mx-auto max-w-[720px] px-4 pb-2">
          <LinearStepProgress current={Math.min(step, 6)} label={`Step ${Math.min(step, 6) + 1} of 7 · ${stepLabel(Math.min(step, 6))}`} />
        </div>
      </header>

      <main id="main" className="mx-auto w-full max-w-[720px] px-4 pt-6 pb-28">
        {step === 0 && (
          <section className="bk-rise">
            <h1 ref={headingRef} tabIndex={-1} className="text-h2 font-bold text-ink outline-none">{journey.title}</h1>
            <div className={cn(card, "mt-5 p-5 md:p-6")}>
              <p className="text-body-lg text-text md:text-h4 md:leading-relaxed md:font-medium">{hook}</p>
            </div>
            <p className="mt-4 flex items-center gap-2 text-small text-text-muted">
              <Icon name="clock" size={16} /> About {journey.estimatedMinutes ?? 10} minutes · {journey.items.length} practice questions
            </p>
          </section>
        )}

        {step === 1 && cardNow && (
          <section className="bk-rise" key={cardIx}>
            <h1 ref={headingRef} tabIndex={-1} className="text-h2 font-bold text-ink outline-none">{cardNow.heading}</h1>
            <div className={cn(card, "mt-5 p-5 md:p-7")}>
              <p className="max-w-[68ch] text-body-lg leading-relaxed text-text">
                {splitTerms(cardNow.body, cardNow.keyTerms).map((p, i) =>
                  p.term ? (
                    <button key={i} type="button" onClick={() => setTerm(p.term ?? null)} className="rounded-xs bg-marigold-soft px-1 font-semibold text-ink underline decoration-dotted decoration-2 underline-offset-4">
                      {p.text}
                    </button>
                  ) : (
                    <span key={i}>{p.text}</span>
                  ),
                )}
              </p>
              {cardNow.example && <p className="mt-4 rounded-card bg-surface-2 p-3 text-small text-text"><strong>For example:</strong> {cardNow.example}</p>}
              <p className="mt-5 text-right text-small font-semibold text-text-muted">Card {cardIx + 1} of {cards.length}</p>
            </div>
          </section>
        )}
        {step === 1 && !cardNow && <p className="text-text-muted">This lesson has no explanation cards yet.</p>}

        {step === 2 && (
          <section className="bk-rise">
            <h1 ref={headingRef} tabIndex={-1} className="text-h2 font-bold text-ink outline-none">See it</h1>
            <div className="mt-4 rounded-card bg-marigold-soft p-5">
              <p className="flex items-center gap-2 font-bold text-ink"><Icon name="eye" size={20} /> What to notice</p>
              <ul className="mt-2 space-y-1.5">
                {notices.map((n) => (
                  <li key={n} className="flex gap-2 text-text"><Icon name="check" size={18} className="mt-1 shrink-0 text-success" /> {n}</li>
                ))}
              </ul>
              {!notices.length && <p className="mt-2 text-text-muted">No picture for this lesson.</p>}
            </div>
            <p className="mt-3 text-caption text-text-faint">Pictures are coming to the live studio soon.</p>
          </section>
        )}

        {practising && (
          <section>
            <h1 ref={headingRef} tabIndex={-1} className="sr-only">Practise</h1>
            {questions.length ? (
              <div className="mt-2"><LivePractice sessionId={session.id} items={questions} onDone={(r) => { setDone(r); void saveStep(session.id, LAST_STEP + 1); }} /></div>
            ) : (
              <p className="text-text-muted">This lesson has no practice questions yet.</p>
            )}
          </section>
        )}

        {reachedEnd && (
          <section className="bk-rise">
            <h1 ref={headingRef} tabIndex={-1} className="text-h2 font-bold text-ink outline-none">Practice done</h1>
            {done && <p className="mt-3 text-body-lg text-text">{done.filter((r) => r.correct && r.scored).length} of {done.filter((r) => r.scored).length} checked questions right.</p>}
            <p className="mt-3 text-text-muted">Explain-it-back, your results and what to learn next aren&apos;t in the live studio yet. Your place is saved.</p>
            <Link href="/app/learn" className={btn("primary", "md", "mt-6")}>Back to Learn</Link>
          </section>
        )}

        {saveError && <p role="alert" className="mt-6 text-small font-semibold text-retry">{saveError}</p>}
      </main>

      {!reachedEnd && !practising && (
        <footer className="fixed inset-x-0 bottom-0 z-[var(--bk-z-sticky)] border-t border-line bg-surface/95 pb-[env(safe-area-inset-bottom)] backdrop-blur">
          <div className="mx-auto flex max-w-[720px] items-center gap-3 px-4 py-3">
            <button type="button" onClick={back} disabled={step === 0 && cardIx === 0} className={btn("secondary", "md")}>
              <Icon name="arrowLeft" size={18} /> <span className="hidden sm:inline">Back</span>
            </button>
            <button type="button" onClick={next} className={btn(step === 0 ? "accent" : "primary", "md", "flex-1")}>
              {step === 0 ? "Let's go" : step === 1 && cardIx < cards.length - 1 ? "Next card" : "Next"} <Icon name="arrowRight" size={18} />
            </button>
          </div>
        </footer>
      )}

      <Sheet open={!!term} onClose={() => setTerm(null)} title={term?.term ?? ""} maxWidth={420}>
        <p className="text-body-lg text-text">{term?.definition}</p>
      </Sheet>
    </>
  );
}
