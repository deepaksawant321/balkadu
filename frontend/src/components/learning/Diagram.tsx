import type { Journey } from "@/lib/demo/data";

/** DiagramFrame (FR-M2-15): approved templates rendered from a spec, with a text alternative. */
export function DiagramFrame({ diagram }: { diagram: Journey["diagram"] }) {
  return (
    <figure className="rounded-card border border-line bg-surface p-4 md:p-6">
      <div className="overflow-x-auto">{diagram.kind === "bar-model" ? <BarModel /> : <Flow />}</div>
      <figcaption className="mt-4 text-small text-text-muted">{diagram.caption}</figcaption>
    </figure>
  );
}

function BarModel() {
  const W = 560;
  const bar = (y: number, parts: number, label: string) => (
    <g>
      <text x="0" y={y + 30} fontSize="20" fontWeight="700" fill="var(--bk-color-brand-ink)">
        {label}
      </text>
      {Array.from({ length: parts }, (_, i) => {
        const w = (W - 80) / parts;
        return (
          <rect
            key={i}
            x={80 + i * w}
            y={y}
            width={w}
            height={48}
            rx="6"
            fill={i === 0 ? "var(--bk-color-brand-marigold)" : "var(--bk-color-neutral-surface-2)"}
            stroke="var(--bk-color-brand-ink)"
            strokeWidth="2"
          />
        );
      })}
    </g>
  );
  return (
    <svg viewBox={`0 0 ${W} 200`} className="h-auto w-full min-w-[320px]" role="img" aria-label="Bar model: 1/3 shaded is longer than 1/4 shaded">
      {bar(10, 3, "1/3")}
      {bar(100, 4, "1/4")}
      <line x1={80 + (W - 80) / 3} y1="64" x2={80 + (W - 80) / 3} y2="96" stroke="var(--bk-color-feedback-success)" strokeWidth="3" strokeDasharray="5 4" />
      <text x={80 + (W - 80) / 3 + 8} y="86" fontSize="15" fontWeight="600" fill="var(--bk-color-feedback-success)">
        1/3 reaches further
      </text>
    </svg>
  );
}

function Flow() {
  const steps = ["Vaccine (antigen)", "Immune system practises", "Antibodies + memory cells", "Real germ: fast defence"];
  return (
    <ol className="grid gap-3 sm:grid-cols-4" aria-label="Flowchart">
      {steps.map((s, i) => (
        <li key={s} className="relative flex items-center gap-2 sm:flex-col sm:text-center">
          <span
            className={
              "grid size-14 shrink-0 place-items-center rounded-pill border-2 font-display text-h4 font-bold " +
              (i === steps.length - 1 ? "border-success bg-success-soft text-success" : i === 0 ? "border-marigold bg-marigold-soft text-marigold-text" : "border-ink bg-ink-soft text-ink")
            }
          >
            {i + 1}
          </span>
          <span className="font-semibold text-text">{s}</span>
          {i < steps.length - 1 && (
            <span aria-hidden="true" className="absolute top-7 left-[calc(50%+36px)] hidden h-0.5 w-[calc(100%-72px)] bg-ink sm:block" />
          )}
        </li>
      ))}
    </ol>
  );
}
