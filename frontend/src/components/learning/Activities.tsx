"use client";

import { useMemo, useState } from "react";

import { Icon } from "@/components/ui/Icon";
import { btn, cn } from "@/lib/cn";
import type { Activity } from "@/lib/demo/data";
import type { Band } from "@/lib/skins";

export interface ItemResult {
  id: string;
  correct: boolean;
  scored: boolean;
  xp: number;
}

const RETRY: Record<Band, string> = {
  "5-8": "Almost! Let's try once more.",
  "9-12": "Close! Have another go.",
  "13-17": "Not quite. Try again.",
  "18+": "Incorrect. Try again.",
};

/**
 * ActivityHost (UX Part B §6): progress dots, prompt, answer area, Check/Next,
 * 2 attempts, hints, feedback panel. No visible timers.
 */
export function ActivityHost({ items, band, onDone }: { items: Activity[]; band: Band; onDone: (r: ItemResult[]) => void }) {
  const [index, setIndex] = useState(0);
  const [results, setResults] = useState<ItemResult[]>([]);
  const item = items[index];
  if (!item) return null;

  const finish = (r: ItemResult) => {
    const next = [...results, r];
    setResults(next);
    if (index + 1 < items.length) setIndex(index + 1);
    else onDone(next);
  };

  return (
    <div>
      <div className="flex items-center justify-between gap-3">
        <ol className="flex gap-1.5" aria-label={`Question ${index + 1} of ${items.length}`}>
          {items.map((it, i) => (
            <li
              key={it.id}
              className={cn(
                "h-2.5 rounded-pill transition-all",
                i === index ? "w-7 bg-ink" : i < index ? (results[i]?.correct ? "w-2.5 bg-success" : "w-2.5 bg-retry") : "w-2.5 bg-line-strong",
              )}
            />
          ))}
        </ol>
        <span className="text-small font-semibold text-text-muted">
          {index + 1} of {items.length}
        </span>
      </div>
      <div key={item.id} className="bk-rise mt-5">
        {item.kind === "mcq" && <Mcq item={item} band={band} onNext={finish} />}
        {item.kind === "match" && <Match item={item} onNext={finish} />}
        {item.kind === "blank" && <Blank item={item} band={band} onNext={finish} />}
        {item.kind === "flash" && <Flash item={item} onNext={finish} />}
      </div>
    </div>
  );
}

function Feedback({
  tone,
  title,
  body,
  xp,
  children,
}: {
  tone: "correct" | "retry" | "revealed";
  title: string;
  body?: string;
  xp?: number;
  children?: React.ReactNode;
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "bk-rise relative mt-4 rounded-card border-2 p-4",
        tone === "correct" ? "border-success bg-success-soft" : tone === "retry" ? "border-retry bg-retry-soft" : "border-line bg-surface-2",
      )}
    >
      <p className={cn("flex items-center gap-2 font-bold", tone === "correct" ? "text-success" : tone === "retry" ? "text-retry" : "text-text")}>
        <Icon name={tone === "correct" ? "check" : tone === "retry" ? "refresh" : "bulb"} size={20} strokeWidth={2.25} />
        {title}
      </p>
      {body && <p className="mt-1 text-text">{body}</p>}
      {xp ? (
        <span className="bk-float absolute -top-3 right-4 rounded-pill bg-marigold px-2.5 py-0.5 text-small font-bold text-ink-strong">+{xp} XP</span>
      ) : null}
      {children}
    </div>
  );
}

function StickyAction({ children }: { children: React.ReactNode }) {
  return (
    <div className="sticky bottom-0 -mx-4 mt-6 border-t border-line bg-paper/95 px-4 py-3 backdrop-blur md:static md:mx-0 md:border-0 md:bg-transparent md:p-0 md:backdrop-blur-none">
      {children}
    </div>
  );
}

function Mcq({ item, band, onNext }: { item: Extract<Activity, { kind: "mcq" }>; band: Band; onNext: (r: ItemResult) => void }) {
  const [sel, setSel] = useState<number | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<"answering" | "correct" | "retry" | "revealed">("answering");
  const [hint, setHint] = useState(false);
  const verified = item.verified !== false;

  const check = () => {
    if (sel === null) return;
    if (sel === item.answer) setState("correct");
    else if (attempt === 0) {
      setAttempt(1);
      setState("retry");
    } else setState("revealed");
  };
  const done = state === "correct" || state === "revealed";

  return (
    <div onKeyDown={(e) => e.key === "Enter" && sel !== null && (done ? onNext({ id: item.id, correct: state === "correct", scored: verified, xp: state === "correct" && verified ? 5 : 0 }) : check())}>
      {!verified && <span className="mb-2 inline-block rounded-pill bg-surface-2 px-2.5 py-0.5 text-caption font-bold text-text-muted">Practice</span>}
      <h2 className="text-h3 font-bold text-ink">{item.prompt}</h2>
      <div role="radiogroup" aria-label="Answers" className="mt-5 grid gap-3">
        {item.options.map((o, i) => {
          const isAnswer = done && i === item.answer;
          const isWrong = (state === "retry" || state === "revealed") && sel === i && i !== item.answer;
          return (
            <button
              key={o}
              type="button"
              role="radio"
              aria-checked={sel === i}
              disabled={done}
              onClick={() => {
                setSel(i);
                if (state === "retry") setState("answering");
              }}
              className={cn(
                "flex min-h-14 items-center gap-3 rounded-card border-2 bg-surface px-4 text-left text-body-lg font-semibold transition",
                isAnswer ? "border-success bg-success-soft" : isWrong ? "border-retry bg-retry-soft" : sel === i ? "border-ink bg-ink-soft" : "border-line hover:border-line-strong",
              )}
            >
              <span className={cn("grid size-7 shrink-0 place-items-center rounded-pill border-2 text-small", sel === i ? "border-ink bg-ink text-surface" : "border-line-strong text-text-muted")}>
                {isAnswer ? <Icon name="check" size={16} strokeWidth={3} /> : String.fromCharCode(65 + i)}
              </span>
              {o}
            </button>
          );
        })}
      </div>
      {hint && state !== "correct" && (
        <p className="bk-rise mt-4 flex gap-2 rounded-card bg-marigold-soft p-3 text-small text-text">
          <Icon name="bulb" size={18} className="shrink-0 text-marigold-text" /> {item.hint}
        </p>
      )}
      {state === "correct" && <Feedback tone="correct" title="Correct" body={item.explanation} xp={verified ? 5 : 0} />}
      {state === "retry" && <Feedback tone="retry" title={RETRY[band]} body="Pick another answer, or use a hint." />}
      {state === "revealed" && <Feedback tone="revealed" title={`The answer is ${item.options[item.answer]}`} body={item.explanation} />}
      {done && (
        <button type="button" className="mt-2 text-caption font-semibold text-text-muted underline underline-offset-2">
          I think this answer is wrong
        </button>
      )}
      <StickyAction>
        <div className="flex gap-2">
          {!done && !hint && (
            <button type="button" onClick={() => setHint(true)} className={btn("secondary", "md")}>
              <Icon name="bulb" size={18} /> Hint
            </button>
          )}
          {done ? (
            <button type="button" className={btn("primary", "md", "flex-1")} onClick={() => onNext({ id: item.id, correct: state === "correct", scored: verified, xp: state === "correct" && verified ? 5 : 0 })}>
              Next <Icon name="arrowRight" size={18} />
            </button>
          ) : (
            <button type="button" className={btn("primary", "md", "flex-1")} disabled={sel === null || state === "retry"} onClick={check}>
              Check
            </button>
          )}
        </div>
      </StickyAction>
    </div>
  );
}

const PAIR_TONES = ["bg-info-soft border-info", "bg-marigold-soft border-marigold", "bg-success-soft border-success", "bg-ink-soft border-ink"];

function Match({ item, onNext }: { item: Extract<Activity, { kind: "match" }>; onNext: (r: ItemResult) => void }) {
  const right = useMemo(() => [...item.pairs.map((p) => p[1])].sort((a, b) => a.localeCompare(b)), [item.pairs]);
  const [left, setLeft] = useState<number | null>(null);
  const [matched, setMatched] = useState<Record<number, string>>({});
  const [wrong, setWrong] = useState<string | null>(null);
  const [mistakes, setMistakes] = useState(0);
  const done = Object.keys(matched).length === item.pairs.length;

  const pickRight = (r: string) => {
    if (left === null || Object.values(matched).includes(r)) return;
    if (item.pairs[left]?.[1] === r) {
      setMatched({ ...matched, [left]: r });
      setLeft(null);
    } else {
      setWrong(r);
      setMistakes((m) => m + 1);
      setTimeout(() => setWrong(null), 650);
      setLeft(null);
    }
  };

  return (
    <div>
      <h2 className="text-h3 font-bold text-ink">{item.prompt}</h2>
      <p className="mt-1 text-small text-text-muted">Tap an item on the left, then its match on the right.</p>
      <div className="mt-5 grid grid-cols-2 gap-3">
        <div className="flex flex-col gap-3">
          {item.pairs.map(([l], i) => {
            const n = Object.keys(matched).map(Number).indexOf(i);
            return (
              <button
                key={l}
                type="button"
                aria-pressed={left === i}
                disabled={i in matched}
                onClick={() => setLeft(i)}
                className={cn(
                  "flex min-h-14 items-center gap-2 rounded-card border-2 px-3 text-left font-semibold transition",
                  i in matched ? PAIR_TONES[n % 4] : left === i ? "border-ink bg-ink-soft" : "border-line bg-surface hover:border-line-strong",
                )}
              >
                {i in matched && <span className="grid size-6 shrink-0 place-items-center rounded-pill bg-surface text-caption font-bold">{n + 1}</span>}
                {l}
              </button>
            );
          })}
        </div>
        <div className="flex flex-col gap-3">
          {right.map((r) => {
            const li = Object.entries(matched).find(([, v]) => v === r)?.[0];
            const n = li !== undefined ? Object.keys(matched).indexOf(li) : -1;
            return (
              <button
                key={r}
                type="button"
                disabled={li !== undefined || left === null}
                onClick={() => pickRight(r)}
                className={cn(
                  "flex min-h-14 items-center gap-2 rounded-card border-2 px-3 text-left font-semibold transition disabled:cursor-default",
                  li !== undefined ? PAIR_TONES[n % 4] : wrong === r ? "bk-shake border-retry bg-retry-soft" : "border-line bg-surface hover:border-line-strong",
                )}
              >
                {li !== undefined && <span className="grid size-6 shrink-0 place-items-center rounded-pill bg-surface text-caption font-bold">{n + 1}</span>}
                {r}
              </button>
            );
          })}
        </div>
      </div>
      <div aria-live="polite">{done && <Feedback tone="correct" title="All matched" body={mistakes ? `${mistakes} wrong tr${mistakes > 1 ? "ies" : "y"} on the way. That's how learning works.` : "Every pair right first time."} xp={mistakes <= 1 ? 5 : 0} />}</div>
      <StickyAction>
        <div className="flex gap-2">
          {!done && (
            <button type="button" className={btn("secondary", "md")} onClick={() => { setMatched({}); setLeft(null); }}>
              <Icon name="undo" size={18} /> Undo
            </button>
          )}
          <button type="button" disabled={!done} className={btn("primary", "md", "flex-1")} onClick={() => onNext({ id: item.id, correct: mistakes <= 1, scored: true, xp: mistakes <= 1 ? 5 : 0 })}>
            Next <Icon name="arrowRight" size={18} />
          </button>
        </div>
      </StickyAction>
    </div>
  );
}

function Blank({ item, band, onNext }: { item: Extract<Activity, { kind: "blank" }>; band: Band; onNext: (r: ItemResult) => void }) {
  const [val, setVal] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<"answering" | "correct" | "retry" | "revealed">("answering");
  const [hint, setHint] = useState(false);
  const numeric = /^\d+$/.test(item.answers[0] ?? "");
  const done = state === "correct" || state === "revealed";

  const check = () => {
    const v = val.trim().toLowerCase();
    if (!v) return;
    if (item.answers.some((a) => a.toLowerCase() === v)) setState("correct");
    else if (attempt === 0) {
      setAttempt(1);
      setState("retry");
    } else setState("revealed");
  };

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (done) onNext({ id: item.id, correct: state === "correct", scored: true, xp: state === "correct" ? 5 : 0 });
        else check();
      }}
    >
      <h2 className="text-h3 font-bold text-ink">{item.prompt}</h2>
      <p className="mt-6 flex flex-wrap items-center gap-2 text-h3 leading-relaxed text-text">
        <span>{item.before}</span>
        <label htmlFor="blank" className="sr-only">
          Missing answer
        </label>
        <input
          id="blank"
          value={val}
          disabled={done}
          inputMode={numeric ? "numeric" : "text"}
          autoComplete="off"
          onChange={(e) => {
            setVal(e.target.value);
            if (state === "retry") setState("answering");
          }}
          className={cn(
            "h-12 rounded-sm border-b-4 bg-surface-2 px-3 text-center font-bold outline-none",
            numeric ? "w-20" : "w-44",
            state === "correct" ? "border-success" : state === "retry" ? "border-retry" : "border-ink",
          )}
        />
        <span>{item.after}</span>
      </p>
      {hint && !done && (
        <p className="bk-rise mt-4 flex gap-2 rounded-card bg-marigold-soft p-3 text-small">
          <Icon name="bulb" size={18} className="shrink-0 text-marigold-text" /> {item.hint}
        </p>
      )}
      {state === "correct" && <Feedback tone="correct" title="Correct" body={item.explanation} xp={5} />}
      {state === "retry" && <Feedback tone="retry" title={RETRY[band]} />}
      {state === "revealed" && <Feedback tone="revealed" title={`The answer is ${item.answers[0]}`} body={item.explanation} />}
      <StickyAction>
        <div className="flex gap-2">
          {!done && !hint && (
            <button type="button" onClick={() => setHint(true)} className={btn("secondary", "md")}>
              <Icon name="bulb" size={18} /> Hint
            </button>
          )}
          <button type="submit" disabled={!val.trim() || state === "retry"} className={btn("primary", "md", "flex-1")}>
            {done ? "Next" : "Check"}
          </button>
        </div>
      </StickyAction>
    </form>
  );
}

function Flash({ item, onNext }: { item: Extract<Activity, { kind: "flash" }>; onNext: (r: ItemResult) => void }) {
  const [i, setI] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const card = item.cards[i] ?? item.cards[0]!;
  const advance = () => {
    setFlipped(false);
    if (i + 1 < item.cards.length) setI(i + 1);
    else onNext({ id: item.id, correct: true, scored: false, xp: 0 });
  };
  return (
    <div>
      <h2 className="text-h3 font-bold text-ink">{item.prompt}</h2>
      <p className="mt-1 text-small text-text-muted">
        Card {i + 1} of {item.cards.length} · no XP, just memory practice
      </p>
      <button
        type="button"
        onClick={() => setFlipped((f) => !f)}
        aria-label={flipped ? "Show question" : "Flip card to see the answer"}
        className={cn("mt-5 grid min-h-48 w-full place-items-center rounded-card border-2 p-6 text-center shadow-2 transition", flipped ? "border-success bg-success-soft" : "border-ink bg-surface")}
      >
        <span key={String(flipped)} className="bk-fade">
          <span className="block text-caption font-bold tracking-wide text-text-muted uppercase">{flipped ? "Answer" : "Question"}</span>
          <span className="mt-2 block text-h3 font-bold text-ink">{flipped ? card.back : card.front}</span>
          {!flipped && <span className="mt-3 block text-small text-text-muted">Tap to flip</span>}
        </span>
      </button>
      <StickyAction>
        {flipped ? (
          <div className="grid grid-cols-2 gap-2">
            <button type="button" className={btn("secondary", "md")} onClick={advance}>
              Not yet
            </button>
            <button type="button" className={btn("primary", "md")} onClick={advance}>
              I knew it
            </button>
          </div>
        ) : (
          <button type="button" className={btn("primary", "md", "w-full")} onClick={() => setFlipped(true)}>
            Flip
          </button>
        )}
      </StickyAction>
    </div>
  );
}

/** Explain it back (13+): 20–300 chars → rubric feedback (0–3 dots). */
export function ExplainBack({ prompt, keywords, onDone }: { prompt: string; keywords: string[]; onDone: (score: number) => void }) {
  const [text, setText] = useState("");
  const [score, setScore] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const len = text.trim().length;

  const submit = () => {
    setLoading(true);
    setTimeout(() => {
      const hits = keywords.filter((k) => text.toLowerCase().includes(k)).length;
      setScore(Math.min(3, Math.max(1, hits)));
      setLoading(false);
    }, 1100);
  };

  return (
    <div>
      <h2 className="text-h3 font-bold text-ink">{prompt}</h2>
      <p className="mt-1 text-small text-text-muted">Explaining something in your own words is the best test of understanding.</p>
      <label htmlFor="explain" className="mt-5 block text-small font-semibold">
        Your explanation
      </label>
      <textarea
        id="explain"
        value={text}
        disabled={score !== null}
        maxLength={300}
        rows={5}
        onChange={(e) => setText(e.target.value)}
        aria-describedby="explain-count"
        className="mt-1.5 w-full rounded-card border-2 border-line bg-surface-2 p-3 text-body-lg outline-none focus:border-ink"
      />
      <p id="explain-count" className={cn("mt-1 text-right text-caption tabular-nums", len > 0 && len < 20 ? "text-retry" : "text-text-muted")}>
        {len}/300 {len > 0 && len < 20 && "· at least 20 characters"}
      </p>
      {score !== null && (
        <div className="bk-rise mt-4 rounded-card border border-line bg-surface p-5" aria-live="polite">
          <div className="flex items-center justify-between">
            <p className="font-bold text-ink">Feedback</p>
            <span className="flex items-center gap-1.5" aria-label={`${score} of 3`}>
              {[0, 1, 2].map((i) => (
                <span key={i} className={cn("size-4 rounded-pill", i < score ? "bg-success" : "border-2 border-line-strong")} />
              ))}
            </span>
          </div>
          <p className="mt-3 text-small font-bold text-success">What you got right</p>
          <p className="text-text">{score >= 2 ? "You explained the key idea clearly, with the right words." : "You've started in the right direction."}</p>
          <p className="mt-3 text-small font-bold text-marigold-text">One thing to add</p>
          <p className="text-text">{score === 3 ? "Try adding an everyday example to make it stick." : `Mention ${keywords[0]} or ${keywords[2]} to make your explanation complete.`}</p>
          <p className="mt-3 inline-block rounded-pill bg-surface-2 px-2.5 py-0.5 text-caption font-semibold text-text-muted">Made with AI · practice feedback</p>
        </div>
      )}
      <StickyAction>
        {score === null ? (
          <button type="button" disabled={len < 20 || loading} onClick={submit} className={btn("primary", "md", "w-full")} aria-busy={loading}>
            {loading ? "Reading your answer…" : "Submit for feedback"}
          </button>
        ) : (
          <button type="button" onClick={() => onDone(score)} className={btn("primary", "md", "w-full")}>
            Continue <Icon name="arrowRight" size={18} />
          </button>
        )}
      </StickyAction>
    </div>
  );
}
