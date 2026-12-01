import { JourneyRing } from "./JourneyRing";

/** Kadu, the ring companion with eyes (Sprout/Explorer only). Decorative. */
export function Kadu({ size = 96, mood = "hello" }: { size?: number; mood?: "hello" | "cheer" | "wave" | "think" }) {
  const happy = mood === "cheer" || mood === "wave";
  return (
    <span className={mood === "wave" || mood === "cheer" ? "bk-bob inline-block" : "inline-block"} aria-hidden="true">
      <JourneyRing size={size} stroke={12} current={-1}>
        <svg viewBox="0 0 60 40" width={size * 0.5} height={size * 0.34}>
          <ellipse cx="18" cy="16" rx="6" ry={mood === "think" ? 4 : 7} fill="var(--bk-color-brand-ink)" />
          <ellipse cx="42" cy="16" rx="6" ry={mood === "think" ? 4 : 7} fill="var(--bk-color-brand-ink)" />
          <circle cx="20" cy="13" r="2" fill="var(--bk-color-neutral-surface)" />
          <circle cx="44" cy="13" r="2" fill="var(--bk-color-neutral-surface)" />
          <path
            d={happy ? "M20 28 Q30 38 40 28" : "M22 30 Q30 35 38 30"}
            stroke="var(--bk-color-brand-ink)"
            strokeWidth="3"
            fill="none"
            strokeLinecap="round"
          />
        </svg>
      </JourneyRing>
    </span>
  );
}
