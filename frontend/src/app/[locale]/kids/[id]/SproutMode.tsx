"use client";

import { useLocale } from "next-intl";
import { useCallback, useEffect, useRef, useState } from "react";

import { Kadu } from "@/components/brand/Kadu";
import { SkinRoot } from "@/components/shell/AppShell";
import { Icon } from "@/components/ui/Icon";
import { PinSheet } from "@/components/ui/PinPad";
import { useRouter } from "@/i18n/navigation";
import { btn, cn } from "@/lib/cn";
import { ADVENTURES, PROFILES } from "@/lib/demo/data";
import { useDemo } from "@/lib/demo/store";

const BUDGET_SECONDS = 180; // demo: 3 minutes so the wind-down is easy to see

type Shape = "circle" | "square" | "triangle";
const CARDS = [
  { text: "This is a circle. It is round, like a roti!", shape: "circle" as Shape },
  { text: "This is a square. It has four equal sides, like a carrom board.", shape: "square" as Shape },
  { text: "This is a triangle. It has three sides, like a samosa!", shape: "triangle" as Shape },
];
const QUESTIONS: { q: string; answer: Shape }[] = [
  { q: "Which one is round like a roti?", answer: "circle" },
  { q: "Which one has three sides, like a samosa?", answer: "triangle" },
];

export function SproutMode({ id }: { id: string }) {
  const demo = useDemo();
  const router = useRouter();
  const locale = useLocale();
  const child = PROFILES.find((p) => p.id === id) ?? PROFILES[0];
  const [view, setView] = useState<"home" | "adventure" | "stickers" | "winddown">("home");
  const [elapsed, setElapsed] = useState(0);
  const [pin, setPin] = useState(false);
  const pressTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [pressing, setPressing] = useState(false);

  const say = useCallback(
    (text: string) => {
      const s = window.speechSynthesis;
      if (!s) return;
      s.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.lang = locale === "en" ? "en-IN" : `${locale}-IN`;
      u.rate = 0.95;
      s.speak(u);
    },
    [locale],
  );

  useEffect(() => {
    const t = setInterval(() => setElapsed((e) => e + 1), 1000);
    return () => clearInterval(t);
  }, []);
  useEffect(() => {
    if (elapsed >= BUDGET_SECONDS && view !== "winddown") {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- time budget reached
      setView("winddown");
      say("Great learning today! See you tomorrow.");
    }
  }, [elapsed, view, say]);

  const startPress = () => {
    setPressing(true);
    pressTimer.current = setTimeout(() => {
      setPressing(false);
      setPin(true);
    }, 2000);
  };
  const endPress = () => {
    setPressing(false);
    if (pressTimer.current) clearTimeout(pressTimer.current);
  };

  const sun = Math.min(1, elapsed / BUDGET_SECONDS);

  return (
    <SkinRoot band="5-8" className="bg-[linear-gradient(180deg,#FFF6E3,var(--bk-color-neutral-paper))]">
      <div className="mx-auto flex min-h-dvh max-w-[960px] flex-col px-4 pt-4 pb-8 md:px-8">
        {/* Top: sky time meter + parent lock */}
        <div className="flex items-center gap-3">
          <div className="relative h-14 flex-1 overflow-hidden rounded-pill bg-info-soft" role="img" aria-label="Time today: the sun is moving across the sky">
            <div className="absolute inset-y-0 left-0 bg-marigold-soft transition-all duration-1000" style={{ width: `${sun * 100}%` }} />
            <span className="absolute top-1/2 grid size-11 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-pill bg-marigold text-ink-strong shadow-2 transition-all duration-1000" style={{ left: `calc(${sun * 100}% * 0.9 + 5%)` }}>
              <Icon name="sun" size={26} strokeWidth={2.25} />
            </span>
          </div>
          <button
            type="button"
            aria-label="Parent lock: press and hold for 2 seconds"
            onPointerDown={startPress}
            onPointerUp={endPress}
            onPointerLeave={endPress}
            onKeyDown={(e) => e.key === "Enter" && setPin(true)}
            className={cn("relative grid size-14 shrink-0 place-items-center rounded-pill bg-surface text-text-muted shadow-1", pressing && "ring-4 ring-marigold")}
          >
            <Icon name="lock" />
          </button>
        </div>

        {view === "home" && (
          <main id="main" className="bk-rise mt-6 flex flex-1 flex-col">
            <div className="flex items-center gap-4">
              <button type="button" onClick={() => say(`Hi ${child.name}! Pick an adventure.`)} aria-label="Hear Kadu" className="shrink-0">
                <Kadu size={104} mood="hello" />
              </button>
              <div className="rounded-[var(--bk-radius-xl)] rounded-bl-sm bg-surface p-4 shadow-1">
                <h1 className="text-h2 font-bold text-ink">Hi {child.name}!</h1>
                <p className="text-body text-text">Pick an adventure.</p>
              </div>
            </div>
            <ul className="mt-8 grid gap-4 md:grid-cols-3">
              {ADVENTURES.map((a, i) => (
                <li key={a.id}>
                  <button
                    type="button"
                    onClick={() => {
                      say(a.title);
                      if (i === 0) setView("adventure");
                    }}
                    className="flex w-full items-center gap-4 rounded-[var(--bk-radius-xl)] border-2 border-line bg-surface p-4 text-left shadow-1 transition hover:-translate-y-1 hover:shadow-2 md:flex-col md:text-center"
                  >
                    <span className="grid size-24 shrink-0 place-items-center rounded-[var(--bk-radius-xl)] md:h-36 md:w-full" style={{ background: a.colour }}>
                      <AdventureArt art={a.art} />
                    </span>
                    <span className="font-playful text-h3 font-bold text-ink">{a.title}</span>
                    {i > 0 && <span className="sr-only">(coming soon in the demo)</span>}
                  </button>
                </li>
              ))}
            </ul>
            <button type="button" onClick={() => setView("stickers")} className={btn("secondary", "lg", "mt-6 self-center")}>
              <Icon name="star" /> My sticker book
            </button>
          </main>
        )}

        {view === "adventure" && <Adventure say={say} onExit={() => setView("home")} onDone={() => { demo.set({ stickers: demo.stickers + 1 }); setView("stickers"); }} />}

        {view === "stickers" && (
          <main id="main" className="bk-rise mt-6 flex flex-1 flex-col items-center text-center">
            <h1 className="text-h2 font-bold text-ink">My sticker book</h1>
            <ul className="mt-6 grid grid-cols-3 gap-4 md:grid-cols-6">
              {Array.from({ length: 12 }, (_, i) => (
                <li key={i} className={cn("grid size-20 place-items-center rounded-pill", i < demo.stickers ? "bk-pop bg-marigold text-ink-strong shadow-2" : "border-3 border-dashed border-line-strong text-line-strong")}>
                  <Icon name={(["star", "heart", "sun", "sparkles"] as const)[i % 4] ?? "star"} size={36} />
                </li>
              ))}
            </ul>
            <button type="button" onClick={() => setView("home")} className={btn("primary", "lg", "mt-8")}>
              Back home
            </button>
          </main>
        )}

        {view === "winddown" && (
          <main id="main" className="bk-rise flex flex-1 flex-col items-center justify-center text-center">
            <Kadu size={140} mood="wave" />
            <h1 className="mt-6 text-h1 font-bold text-ink">Great learning today!</h1>
            <p className="mt-2 text-body-lg text-text">See you tomorrow, {child.name}.</p>
            <p className="mt-8 flex items-center gap-2 text-small text-text-muted">
              <Icon name="lock" size={18} /> Ask a grown-up to unlock
            </p>
          </main>
        )}

        <button type="button" className="mt-6 self-center text-small font-semibold text-text-muted underline underline-offset-4">
          Tell a grown-up
        </button>
      </div>

      <PinSheet
        open={pin}
        onClose={() => setPin(false)}
        onSuccess={() => {
          setPin(false);
          window.speechSynthesis?.cancel();
          demo.set({ activeId: "priya" });
          router.push("/profiles");
        }}
      />
    </SkinRoot>
  );
}

function Adventure({ say, onExit, onDone }: { say: (t: string) => void; onExit: () => void; onDone: () => void }) {
  const [i, setI] = useState(0);
  const [picked, setPicked] = useState<Shape | null>(null);
  const [stars, setStars] = useState(0);
  const total = CARDS.length + QUESTIONS.length;
  const isCard = i < CARDS.length;
  const q = QUESTIONS[Math.max(0, i - CARDS.length)] ?? QUESTIONS[0]!;
  const cardNow = CARDS[Math.min(i, CARDS.length - 1)] ?? CARDS[0]!;

  useEffect(() => {
    // Sprout auto-plays narration once per card (DESIGN_SYSTEM §8).
    const c = CARDS[i];
    const qq = QUESTIONS[i - CARDS.length];
    if (c) say(c.text);
    else if (qq) say(qq.q);
  }, [i, say, total]);

  const pick = (s: Shape) => {
    setPicked(s);
    if (s === q.answer) {
      setStars((x) => x + 1);
      say("Yes! Well done!");
    } else say("Almost! Let's try once more.");
  };

  if (i >= total) {
    return (
      <main id="main" className="bk-rise flex flex-1 flex-col items-center justify-center text-center">
        <Kadu size={120} mood="cheer" />
        <h1 className="mt-4 text-h1 font-bold text-ink">You did it!</h1>
        <div className="mt-4 flex gap-2" aria-label={`${stars} stars`}>
          {[0, 1, 2].map((s) => (
            <span key={s} className={cn("bk-pop", s <= stars ? "text-marigold" : "text-line-strong")} style={{ animationDelay: `${s * 200}ms` }}>
              <Icon name="star" size={52} strokeWidth={2} />
            </span>
          ))}
        </div>
        <button type="button" onClick={onDone} className={btn("accent", "lg", "mt-8")}>
          Get my sticker
        </button>
      </main>
    );
  }

  return (
    <main id="main" className="mt-6 flex flex-1 flex-col">
      <div className="flex items-center gap-3">
        <button type="button" onClick={onExit} aria-label="Back to adventures" className="grid size-14 place-items-center rounded-pill bg-surface shadow-1">
          <Icon name="arrowLeft" />
        </button>
        <div className="flex flex-1 gap-2" aria-label={`Part ${i + 1} of ${total}`}>
          {Array.from({ length: total }, (_, k) => (
            <span key={k} className={cn("h-3 flex-1 rounded-pill", k <= i ? "bg-marigold" : "bg-line")} />
          ))}
        </div>
      </div>

      {isCard ? (
        <div key={i} className="bk-rise mt-6 flex flex-1 flex-col items-center rounded-[var(--bk-radius-xl)] bg-surface p-6 text-center shadow-2">
          <ShapeArt shape={cardNow.shape} size={180} />
          <p className="mt-6 max-w-md text-h3 font-semibold text-text">{cardNow.text}</p>
          <button type="button" onClick={() => say(cardNow.text)} className={btn("secondary", "lg", "mt-4")}>
            <Icon name="volume" /> Hear it again
          </button>
          <button type="button" onClick={() => setI(i + 1)} className={btn("primary", "lg", "mt-auto w-full max-w-sm")}>
            Next <Icon name="arrowRight" />
          </button>
        </div>
      ) : (
        <div key={i} className="bk-rise mt-6 flex flex-1 flex-col items-center text-center">
          <button type="button" onClick={() => say(q.q)} className="flex items-center gap-3 rounded-[var(--bk-radius-xl)] bg-surface p-4 shadow-1">
            <Icon name="volume" className="shrink-0 text-ink" />
            <span className="text-h3 font-bold text-ink">{q.q}</span>
          </button>
          <div className="mt-6 grid w-full grid-cols-3 gap-3 md:gap-6">
            {(["square", "circle", "triangle"] as Shape[]).map((s) => (
              <button
                key={s}
                type="button"
                aria-label={s}
                onClick={() => pick(s)}
                className={cn(
                  "grid aspect-square place-items-center rounded-[var(--bk-radius-xl)] border-4 bg-surface shadow-1 transition",
                  picked === s ? (s === q.answer ? "border-success bg-success-soft" : "bk-shake border-retry bg-retry-soft") : "border-line hover:border-line-strong",
                )}
              >
                <ShapeArt shape={s} size={90} />
              </button>
            ))}
          </div>
          <p className="mt-4 min-h-8 text-h4 font-bold" aria-live="polite">
            {picked && (picked === q.answer ? <span className="text-success">Yes! Well done!</span> : <span className="text-retry">Almost! Try once more.</span>)}
          </p>
          <button type="button" disabled={picked !== q.answer} onClick={() => { setPicked(null); setI(i + 1); }} className={btn("primary", "lg", "mt-auto w-full max-w-sm")}>
            Next <Icon name="arrowRight" />
          </button>
        </div>
      )}
    </main>
  );
}

function ShapeArt({ shape, size }: { shape: Shape; size: number }) {
  return (
    <svg viewBox="0 0 100 100" width={size} height={size} aria-hidden="true">
      {shape === "circle" && <circle cx="50" cy="50" r="40" fill="var(--bk-color-brand-marigold)" stroke="var(--bk-color-brand-ink)" strokeWidth="5" />}
      {shape === "square" && <rect x="12" y="12" width="76" height="76" rx="6" fill="var(--bk-color-feedback-info-soft)" stroke="var(--bk-color-brand-ink)" strokeWidth="5" />}
      {shape === "triangle" && <path d="M50 10 L92 88 L8 88 Z" fill="var(--bk-color-feedback-success-soft)" stroke="var(--bk-color-brand-ink)" strokeWidth="5" strokeLinejoin="round" />}
    </svg>
  );
}

function AdventureArt({ art }: { art: "shapes" | "mango" | "animals" }) {
  if (art === "shapes")
    return (
      <svg viewBox="0 0 120 80" className="h-20 w-28" aria-hidden="true">
        <circle cx="30" cy="45" r="20" fill="var(--bk-color-brand-marigold)" stroke="var(--bk-color-brand-ink)" strokeWidth="3" />
        <rect x="55" y="25" width="30" height="30" rx="3" fill="#fff" stroke="var(--bk-color-brand-ink)" strokeWidth="3" />
        <path d="M95 60 L110 30 L120 60 Z" fill="var(--bk-color-feedback-success)" stroke="var(--bk-color-brand-ink)" strokeWidth="3" />
      </svg>
    );
  if (art === "mango")
    return (
      <svg viewBox="0 0 120 80" className="h-20 w-28" aria-hidden="true">
        {[25, 60, 95].map((x) => (
          <g key={x}>
            <ellipse cx={x} cy="48" rx="15" ry="20" fill="var(--bk-color-brand-marigold)" stroke="var(--bk-color-brand-ink)" strokeWidth="3" />
            <path d={`M${x} 28 q6 -10 14 -8`} stroke="var(--bk-color-feedback-success)" strokeWidth="4" fill="none" />
          </g>
        ))}
      </svg>
    );
  return (
    <svg viewBox="0 0 120 80" className="h-20 w-28" aria-hidden="true">
      <path d="M10 70 Q60 10 110 70 Z" fill="var(--bk-color-feedback-success)" stroke="var(--bk-color-brand-ink)" strokeWidth="3" />
      <circle cx="60" cy="58" r="10" fill="var(--bk-color-brand-marigold)" stroke="var(--bk-color-brand-ink)" strokeWidth="3" />
      <circle cx="56" cy="56" r="2" fill="var(--bk-color-brand-ink)" />
      <circle cx="64" cy="56" r="2" fill="var(--bk-color-brand-ink)" />
    </svg>
  );
}
