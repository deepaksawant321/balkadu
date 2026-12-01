import { cn } from "@/lib/cn";

import { Icon } from "../ui/Icon";

export type MasteryState = "not-started" | "learning" | "practising" | "mastered" | "fading";

export const MASTERY_LABEL: Record<MasteryState, string> = {
  "not-started": "Not started",
  learning: "Learning",
  practising: "Practising",
  mastered: "Mastered",
  fading: "Review",
};

export function masteryState(score: number | null, fading = false): MasteryState {
  if (fading) return "fading";
  if (score === null) return "not-started";
  if (score >= 80) return "mastered";
  if (score >= 50) return "practising";
  return "learning";
}

const COLOR: Record<MasteryState, string> = {
  "not-started": "var(--bk-color-mastery-not-started)",
  learning: "var(--bk-color-mastery-learning)",
  practising: "var(--bk-color-mastery-practising)",
  mastered: "var(--bk-color-mastery-mastered)",
  fading: "var(--bk-color-mastery-fading)",
};

/** Mastery ring (DESIGN_SYSTEM §3.2): fill + icon + label, never colour alone. */
export function MasteryRing({
  score,
  state,
  size = 40,
  showLabel = false,
  className,
}: {
  score: number | null;
  state?: MasteryState;
  size?: number;
  showLabel?: boolean;
  className?: string;
}) {
  const s = state ?? masteryState(score);
  const r = 16;
  const circ = 2 * Math.PI * r;
  const pct = s === "mastered" ? 1 : s === "not-started" ? 0 : Math.max(0.08, (score ?? 0) / 100);

  return (
    <span className={cn("inline-flex items-center gap-2", className)}>
      <span className="relative inline-grid place-items-center" style={{ width: size, height: size }}>
        <svg viewBox="0 0 40 40" width={size} height={size} aria-hidden="true">
          <circle
            cx="20"
            cy="20"
            r={r}
            fill="none"
            stroke="var(--bk-color-neutral-line)"
            strokeWidth="4"
            strokeDasharray={s === "not-started" ? "3 3" : undefined}
          />
          {pct > 0 && (
            <circle
              cx="20"
              cy="20"
              r={r}
              fill="none"
              stroke={COLOR[s]}
              strokeWidth="4"
              strokeLinecap="round"
              strokeDasharray={`${circ * pct} ${circ}`}
              transform="rotate(-90 20 20)"
              style={{ transition: "stroke-dasharray 900ms var(--bk-ease-standard)" }}
            />
          )}
        </svg>
        <span className="absolute inset-0 grid place-items-center" style={{ color: COLOR[s] }}>
          {s === "mastered" ? (
            <Icon name="check" size={size * 0.42} strokeWidth={2.5} />
          ) : s === "fading" ? (
            <Icon name="clock" size={size * 0.42} strokeWidth={2.25} />
          ) : size >= 40 && score !== null ? (
            <span className="text-caption font-bold text-text tabular-nums">{score}</span>
          ) : null}
        </span>
      </span>
      {showLabel && <span className="text-small font-semibold text-text-muted">{MASTERY_LABEL[s]}</span>}
      {!showLabel && <span className="sr-only">{MASTERY_LABEL[s]}</span>}
    </span>
  );
}
