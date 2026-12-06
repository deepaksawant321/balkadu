import { JourneyRing } from "@/components/brand/JourneyRing";
import { LIVE } from "@/lib/api/auth";
import { isUuid } from "@/lib/api/learner";
import { Icon, type IconName } from "@/components/ui/Icon";
import { Link } from "@/i18n/navigation";
import { card, cn } from "@/lib/cn";
import type { CatalogueItem, Rec } from "@/lib/demo/data";
import { JOURNEYS } from "@/lib/demo/data";

export function journeyHref(id: string, title?: string) {
  if (LIVE && isUuid(id)) return `/app/journey/${id}`;
  return JOURNEYS[id] ? `/app/journey/${id}` : `/app/journey/new?topic=${encodeURIComponent(title ?? id)}`;
}

export function SourceBadge({ source }: { source: "reviewed" | "ai" }) {
  return source === "reviewed" ? (
    <span className="inline-flex items-center gap-1 rounded-pill border border-ink/30 px-2 py-0.5 text-caption font-semibold text-ink" title="Made with AI and checked by a reviewer">
      <Icon name="check" size={12} strokeWidth={2.5} /> Made with AI · reviewed
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 rounded-pill bg-surface-2 px-2 py-0.5 text-caption font-semibold text-text-muted" title="Made with AI, not yet reviewed">
      <Icon name="sparkles" size={12} /> Made with AI
    </span>
  );
}

export function JourneyCard({ item, progress }: { item: CatalogueItem; progress?: number }) {
  return (
    <Link href={journeyHref(item.id, item.title)} className={cn(card, "group flex h-full flex-col p-4 transition hover:-translate-y-0.5 hover:shadow-2")}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          <span className="rounded-pill bg-ink-soft px-2 py-0.5 text-caption font-semibold text-ink">{item.subject}</span>
          {item.classTag && <span className="rounded-pill bg-surface-2 px-2 py-0.5 text-caption font-semibold text-text-muted">{item.classTag}</span>}
        </div>
        <JourneyRing size={32} stroke={14} current={progress ?? 0} spark={false} label={progress === 7 ? "Completed" : progress ? `Step ${progress + 1} of 7` : "Not started"} />
      </div>
      <h3 className="mt-3 text-h4 font-bold text-ink group-hover:underline">{item.title}</h3>
      <div className="mt-auto flex flex-wrap items-center gap-2 pt-4 text-caption text-text-muted">
        <span className="inline-flex items-center gap-1">
          <Icon name="clock" size={14} /> {item.minutes} min
        </span>
        <SourceBadge source={item.source} />
      </div>
    </Link>
  );
}

const REC: Record<Rec["type"], { label: string; icon: IconName; tone: string }> = {
  review: { label: "Quick review", icon: "clock", tone: "bg-surface-2 text-text-muted" },
  practise: { label: "Practise", icon: "target", tone: "bg-info-soft text-info" },
  next: { label: "Next skill", icon: "arrowRight", tone: "bg-success-soft text-success" },
  curiosity: { label: "Curious?", icon: "sparkles", tone: "bg-marigold-soft text-marigold-text" },
};

/** RecommendationCard: every recommendation carries a "Because…" reason (FR-M4-08). */
/** Live: a recommendation without a ready journey id opens the catalogue on that topic. */
const recHref = (rec: Rec) => (LIVE ? (rec.journeyId && isUuid(rec.journeyId) ? journeyHref(rec.journeyId) : `/app/learn?q=${encodeURIComponent(rec.title)}`) : journeyHref(rec.journeyId ?? "", rec.title));

export function RecommendationCard({ rec }: { rec: Rec }) {
  const meta = REC[rec.type];
  return (
    <Link href={recHref(rec)} className={cn(card, "group flex h-full flex-col gap-2 p-4 transition hover:-translate-y-0.5 hover:shadow-2")}>
      <span className={cn("inline-flex w-fit items-center gap-1 rounded-pill px-2 py-0.5 text-caption font-bold tracking-wide uppercase", meta.tone)}>
        <Icon name={meta.icon} size={14} /> {meta.label}
      </span>
      <h3 className="text-h4 font-bold text-ink group-hover:underline">{rec.title}</h3>
      <p className="text-small text-text-muted">{rec.reason}</p>
      {rec.minutes > 0 && <span className="mt-auto pt-2 text-caption text-text-faint">{rec.minutes} min</span>}
    </Link>
  );
}

export function GoalRing({ done, goal, size = 64 }: { done: number; goal: number; size?: number }) {
  const r = 26;
  const circ = 2 * Math.PI * r;
  return (
    <span className="relative inline-grid place-items-center" style={{ width: size, height: size }}>
      <svg viewBox="0 0 64 64" width={size} height={size} aria-hidden="true">
        <circle cx="32" cy="32" r={r} fill="none" stroke="var(--bk-color-neutral-line)" strokeWidth="7" />
        <circle
          cx="32"
          cy="32"
          r={r}
          fill="none"
          stroke="var(--bk-color-brand-marigold)"
          strokeWidth="7"
          strokeLinecap="round"
          strokeDasharray={`${(circ * Math.min(done, goal)) / goal} ${circ}`}
          transform="rotate(-90 32 32)"
          style={{ transition: "stroke-dasharray 900ms var(--bk-ease-standard)" }}
        />
      </svg>
      <span className="absolute font-display text-small font-bold text-ink tabular-nums">
        {done}/{goal}
      </span>
    </span>
  );
}

export function XpBar({ into, of }: { into: number; of: number }) {
  return (
    <div className="h-2.5 w-full overflow-hidden rounded-pill bg-surface-2" role="progressbar" aria-valuenow={into} aria-valuemin={0} aria-valuemax={of} aria-label="XP to next level">
      <div className="h-full rounded-pill bg-marigold transition-all duration-700" style={{ width: `${(into / of) * 100}%` }} />
    </div>
  );
}
