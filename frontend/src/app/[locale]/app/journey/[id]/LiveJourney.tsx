"use client";

import { useEffect, useRef, useState } from "react";

import { LinearStepProgress, stepLabel } from "@/components/brand/JourneyRing";
import { SkinRoot } from "@/components/shell/AppShell";
import { Icon } from "@/components/ui/Icon";
import { Picture } from "@/components/learning/Picture";
import { LiveAsk } from "@/components/learning/LiveAsk";
import { LiveExplain } from "@/components/learning/LiveExplain";
import { LiveNext } from "@/components/learning/LiveNext";
import { LivePractice, type LiveResult } from "@/components/learning/LivePractice";
import { MasteryRing, masteryState, MASTERY_LABEL } from "@/components/brand/MasteryRing";
import { Sheet } from "@/components/ui/Overlay";
import { Link } from "@/i18n/navigation";
import { problemMessage } from "@/lib/api/auth";
import { badgeName, cardsOf, canAskFollowups, completeSession, earnedFromPractice, explainItem, getJourney, openSession, outcomeOf, picturesOf, practiceItems, saveStep, type AttemptResult, type Outcome, splitTerms, type JourneyView, type KeyTerm, type SessionOut } from "@/lib/api/studio";
import { btn, card, cn } from "@/lib/cn";

// A real journey, all graded by the server: Discover, Understand, Visualise, Practise, Create (explain it back, when
// the lesson has one), the results and what to learn next.
const PRACTISE = 3;
const CREATE = 4;
const RESULTS = 5;
const RECOMMEND = 6;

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
  const pictures = picturesOf(visual);
  const hook = journey.steps.find((s) => s.kind === "discover")?.hook ?? journey.learningObjective;

  // The server counts steps from 1; resume where the learner left off, within the part that is wired.
  const [step, setStep] = useState(Math.min(Math.max(session.currentStep - 1, 0), PRACTISE));
  const [cardIx, setCardIx] = useState(0);
  const [done, setDone] = useState<LiveResult[]>([]);
  const [explained, setExplained] = useState<AttemptResult | null>(null);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [finishing, setFinishing] = useState(false);
  const [askOpen, setAskOpen] = useState(false);
  const canAsk = canAskFollowups(journey.band) && step < RESULTS;
  const questions = practiceItems(journey);
  // Explain-it-back takes one answer, so a lesson resumed after it goes straight to the results.
  const explain = ((item) => (session.answered?.some((a) => a.itemId === item?.id) ? undefined : item))(explainItem(journey));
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
  const practising = step === PRACTISE;
  const creating = step === CREATE;
  const results = step === RESULTS;
  // The session is already complete here, so moving on is not saved.
  const showNext = () => {
    setStep(RECOMMEND);
    window.scrollTo({ top: 0 });
    setTimeout(() => headingRef.current?.focus(), 50);
  };

  async function finish(practice: LiveResult[], exp: AttemptResult | null) {
    setFinishing(true);
    setSaveError(null);
    const r = await completeSession(session.id);
    setFinishing(false);
    if (!r.ok) return setSaveError(problemMessage(r.problem));
    setOutcome(outcomeOf([...practice.map(earnedFromPractice), ...(exp ? [exp] : [])], r.data));
    setStep(RESULTS);
    window.scrollTo({ top: 0 });
  }

  return (
    <>
      <header className="sticky top-0 z-[var(--bk-z-sticky)] border-b border-line bg-surface/95 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-[720px] items-center gap-2 px-2 md:h-16 md:px-4">
          <Link href="/app/learn" aria-label="Exit journey (progress is saved)" className="grid size-11 shrink-0 place-items-center rounded-pill text-text hover:bg-surface-2">
            <Icon name="x" />
          </Link>
          <p className="min-w-0 flex-1 truncate font-display font-bold text-ink md:text-h4">{journey.title}</p>
          {canAsk && (
            <button type="button" onClick={() => setAskOpen(true)} className={btn("secondary", "sm")}>
              <Icon name="message" size={16} /> Ask
            </button>
          )}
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
            {pictures.map((p, i) => (
              <div key={i} className="mt-4">
                {p.picture && <Picture spec={p.picture.spec} />}
                {p.notice.length > 0 && (
                  <div className="mt-4 rounded-card bg-marigold-soft p-5">
                    <p className="flex items-center gap-2 font-bold text-ink"><Icon name="eye" size={20} /> What to notice</p>
                    <ul className="mt-2 space-y-1.5">
                      {p.notice.map((n) => (
                        <li key={n} className="flex gap-2 text-text"><Icon name="check" size={18} className="mt-1 shrink-0 text-success" /> {n}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            ))}
            {!pictures.length && <p className="mt-4 text-text-muted">There&apos;s no picture for this lesson. Move on when you&apos;re ready.</p>}
          </section>
        )}

        {practising && (
          <section>
            <h1 ref={headingRef} tabIndex={-1} className="sr-only">Practise</h1>
            {questions.length ? (
              <div className="mt-2"><LivePractice sessionId={session.id} items={questions} answered={session.answered} onDone={(r) => { setDone(r); if (explain) go(CREATE); else void finish(r, null); }} /></div>
            ) : (
              <p className="text-text-muted">This lesson has no practice questions yet.</p>
            )}
          </section>
        )}

        {creating && explain && (
          <section>
            <h1 ref={headingRef} tabIndex={-1} className="sr-only">Create</h1>
            <div className="mt-2">
              <LiveExplain sessionId={session.id} item={explain} onDone={(r) => { setExplained(r); void finish(done, r); }} />
            </div>
            {finishing && <p role="status" className="mt-4 text-text-muted">Adding up your results…</p>}
            {!finishing && explained && saveError && (
              <button type="button" onClick={() => void finish(done, explained)} className={btn("primary", "md", "mt-4 w-full")}>Try again</button>
            )}
          </section>
        )}

        {practising && !questions.length && !finishing && (
          <button type="button" onClick={() => void finish([], null)} className={btn("primary", "md", "mt-4")}>Finish</button>
        )}
        {practising && finishing && <p role="status" className="mt-4 text-text-muted">Adding up your results…</p>}
        {practising && !finishing && saveError && done.length > 0 && !explain && (
          <button type="button" onClick={() => void finish(done, null)} className={btn("primary", "md", "mt-4 w-full")}>Try again</button>
        )}

        {results && outcome && (
          <section className="bk-rise">
            <h1 ref={headingRef} tabIndex={-1} className="text-h2 font-bold text-ink outline-none">Your results</h1>
            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <div className={cn(card, "p-5")}>
                <p className="text-small font-semibold text-text-muted">Score</p>
                <p className="mt-1 font-display text-h1 font-bold text-ink tabular-nums">{outcome.correct} <span className="text-h3 text-text-muted">of {outcome.scored}</span></p>
                <p className="text-small text-text-muted">checked questions correct</p>
              </div>
              <div className={cn(card, "bg-marigold-soft p-5")}>
                <p className="text-small font-semibold text-text-muted">XP earned</p>
                <p className="bk-pop mt-1 font-display text-h1 font-bold text-ink tabular-nums">+{outcome.xp}</p>
                <p className="text-small text-text-muted">from learning, not time spent</p>
              </div>
            </div>
            {outcome.mastery && (
              <div className={cn(card, "mt-4 flex items-center gap-4 p-5")}>
                <MasteryRing score={Math.round(outcome.mastery.score)} size={72} />
                <div>
                  <p className="font-bold text-ink">{journey.title}</p>
                  <p className="text-text">Skill now at <strong className="tabular-nums">{Math.round(outcome.mastery.score)}</strong> · {MASTERY_LABEL[masteryState(outcome.mastery.score)]}</p>
                </div>
              </div>
            )}
            {outcome.badges.length > 0 && (
              <div className={cn(card, "mt-4 p-5")}>
                <p className="font-bold text-ink">New badge{outcome.badges.length > 1 ? "s" : ""}</p>
                <ul className="mt-2 flex flex-wrap gap-2">
                  {outcome.badges.map((b) => <li key={b} className="rounded-pill bg-success-soft px-3 py-1 font-semibold text-success">{badgeName(b)}</li>)}
                </ul>
              </div>
            )}
            <button type="button" onClick={showNext} className={btn("primary", "md", "mt-6 w-full sm:w-auto")}>
              What&apos;s next <Icon name="arrowRight" size={18} />
            </button>
          </section>
        )}

        {step === RECOMMEND && (
          <section className="bk-rise">
            <h1 ref={headingRef} tabIndex={-1} className="text-h2 font-bold text-ink outline-none">What&apos;s next</h1>
            <LiveNext journeyId={journey.id} />
          </section>
        )}

        {saveError && <p role="alert" className="mt-6 text-small font-semibold text-retry">{saveError}</p>}
      </main>

      {step <= 2 && (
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

      {canAsk && (
        <Sheet open={askOpen} onClose={() => setAskOpen(false)} title="Ask about this step" variant="drawer">
          <LiveAsk sessionId={session.id} step={step} hint={cardNow ? `Ask about “${cardNow.heading}”` : undefined} />
        </Sheet>
      )}

      <Sheet open={!!term} onClose={() => setTerm(null)} title={term?.term ?? ""} maxWidth={420}>
        <p className="text-body-lg text-text">{term?.definition}</p>
      </Sheet>
    </>
  );
}
