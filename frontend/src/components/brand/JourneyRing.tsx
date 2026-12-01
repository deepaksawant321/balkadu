import { cn } from "@/lib/cn";

export const STEP_KEYS = ["discover", "understand", "visualise", "practise", "create", "evaluate", "recommend"] as const;
export type StepKey = (typeof STEP_KEYS)[number];
export const STEP_LABELS: Record<StepKey, string> = {
  discover: "Discover",
  understand: "Understand",
  visualise: "Visualise",
  practise: "Practise",
  create: "Create",
  evaluate: "Evaluate",
  recommend: "Recommend",
};

const SEG = 360 / 7;
const GAP = 6;

/**
 * The Journey Ring (DESIGN_SYSTEM §2.1): 7 arc segments, one per loop step.
 * `current` is 0-based; segments before it are done. `pulsing` = generating state.
 */
export function JourneyRing({
  current = -1,
  size = 120,
  stroke = 12,
  pulsing = false,
  spark = true,
  label,
  className,
  children,
}: {
  current?: number;
  size?: number;
  stroke?: number;
  pulsing?: boolean;
  spark?: boolean;
  label?: string;
  className?: string;
  children?: React.ReactNode;
}) {
  const r = 50 - stroke / 2 - 1;
  const circ = 2 * Math.PI * r;
  const len = (circ * (SEG - GAP)) / 360;

  return (
    <span className={cn("relative inline-grid shrink-0 place-items-center", className)} style={{ width: size, height: size }}>
      <svg
        viewBox="0 0 100 100"
        width={size}
        height={size}
        role={label ? "img" : undefined}
        aria-label={label}
        aria-hidden={label ? undefined : true}
      >
        <g fill="none" strokeWidth={stroke} strokeLinecap="round">
          {STEP_KEYS.map((key, i) => {
            const done = i < current;
            const isCurrent = i === current;
            const color =
              i === 0 && spark && current < 0
                ? "var(--bk-color-brand-marigold)"
                : done
                  ? "var(--bk-color-brand-ink)"
                  : isCurrent
                    ? "var(--bk-color-brand-marigold)"
                    : current < 0
                      ? "var(--bk-color-brand-ink)"
                      : "var(--bk-color-neutral-line)";
            return (
              <circle
                key={key}
                cx="50"
                cy="50"
                r={r}
                stroke={color}
                strokeDasharray={`${len} ${circ}`}
                transform={`rotate(${-90 + GAP / 2 + i * SEG} 50 50)`}
                className={pulsing ? "bk-pulse" : undefined}
                style={pulsing ? { animationDelay: `${i * 140}ms` } : undefined}
              />
            );
          })}
        </g>
      </svg>
      {children ? <span className="absolute inset-0 grid place-items-center text-center">{children}</span> : null}
    </span>
  );
}

export function stepLabel(i: number): string {
  return STEP_LABELS[STEP_KEYS[Math.max(0, Math.min(6, i))] ?? "discover"];
}

/** Logo: ring mark + lowercase wordmark (DESIGN_SYSTEM §2.2). */
export function Logo({ compact = false, responsive = false, className }: { compact?: boolean; responsive?: boolean; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2 text-ink", className)}>
      <JourneyRing size={compact ? 28 : 32} stroke={13} />
      {!compact && (
        <span className={cn("font-display text-[1.6rem] leading-none font-extrabold tracking-[-0.01em]", responsive && "max-[399px]:sr-only")}>balkadu</span>
      )}
    </span>
  );
}

/** Linear step progress used below 480px instead of the ring. */
export function LinearStepProgress({ current, total = 7, label }: { current: number; total?: number; label: string }) {
  return (
    <div>
      <p className="text-small font-semibold text-text-muted">{label}</p>
      <div className="mt-1 flex gap-1" aria-hidden="true">
        {Array.from({ length: total }, (_, i) => (
          <span
            key={i}
            className={cn(
              "h-1.5 flex-1 rounded-pill",
              i < current ? "bg-ink" : i === current ? "bg-marigold" : "bg-line",
            )}
          />
        ))}
      </div>
    </div>
  );
}
