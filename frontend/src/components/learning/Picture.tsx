import { Icon } from "@/components/ui/Icon";
import { ticksOf, type Spec } from "@/lib/api/studio";

const INK = "var(--bk-color-brand-ink)";
const MARIGOLD = "var(--bk-color-brand-marigold)";
const SURFACE = "var(--bk-color-neutral-surface-2)";

const BASE_NAME: Record<string, string> = {
  plant: "A plant", cell: "A cell", water_cycle: "The water cycle", solar_system: "The solar system",
  human_heart: "The human heart", circuit: "An electric circuit", food_chain: "A food chain", generic_boxes: "Parts",
};

/** One approved diagram template drawn from its spec, with its caption (FR-M2-15). Nothing is drawn from free text. */
export function Picture({ spec }: { spec: Spec }) {
  return (
    <figure className="rounded-card border border-line bg-surface p-4 md:p-6">
      <div className="overflow-x-auto">{draw(spec)}</div>
      {spec.caption && <figcaption className="mt-4 text-small text-text-muted">{spec.caption}</figcaption>}
    </figure>
  );
}

function draw(spec: Spec) {
  switch (spec.template) {
    case "number_line":
      return <NumberLine spec={spec} />;
    case "bar_model":
      return <Bars spec={spec} />;
    case "flowchart":
      return (
        <ol className="flex flex-wrap items-center gap-2" aria-label="Steps in order">
          {spec.steps.map((s, i) => (
            <li key={i} className="flex items-center gap-2">
              <span className="rounded-card border-2 border-ink bg-ink-soft px-3 py-2 font-semibold text-ink">{s}</span>
              {i < spec.steps.length - 1 && <Icon name="arrowRight" size={20} className="text-text-muted" />}
            </li>
          ))}
        </ol>
      );
    case "timeline":
      return (
        <ol className="space-y-0">
          {spec.events.map((e, i) => (
            <li key={i} className="relative flex gap-3 pb-4 last:pb-0">
              {i < spec.events.length - 1 && <span aria-hidden="true" className="absolute top-4 left-[7px] h-full w-0.5 bg-line" />}
              <span aria-hidden="true" className="relative mt-1 size-4 shrink-0 rounded-pill border-3 border-ink bg-surface" />
              <span>
                <span className="block font-bold text-ink">{e.when}</span>
                <span className="block text-text">{e.what}</span>
              </span>
            </li>
          ))}
        </ol>
      );
    case "comparison_table":
      return (
        <table className="w-full border-collapse text-left text-small">
          <thead>
            <tr>{spec.columns.map((c) => <th key={c} scope="col" className="border-b-2 border-ink px-3 py-2 font-bold text-ink">{c}</th>)}</tr>
          </thead>
          <tbody>
            {spec.rows.map((row, i) => (
              <tr key={i} className="odd:bg-surface-2">
                {spec.columns.map((_, j) => <td key={j} className="px-3 py-2 text-text">{row[j] ?? ""}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      );
    case "labelled_diagram":
      // The drawn art for each base arrives with the illustration set; until then the parts are listed.
      return (
        <div>
          <p className="font-bold text-ink">{BASE_NAME[spec.base] ?? "Parts"}</p>
          <ul className="mt-2 flex flex-wrap gap-2">
            {spec.labels.map((l, i) => (
              <li key={l} className="flex items-center gap-2 rounded-pill bg-marigold-soft px-3 py-1 font-semibold text-ink">
                <span aria-hidden="true" className="grid size-5 place-items-center rounded-pill bg-ink text-caption text-surface">{i + 1}</span> {l}
              </li>
            ))}
          </ul>
        </div>
      );
  }
}

function Bars({ spec }: { spec: Extract<Spec, { template: "bar_model" }> }) {
  const W = 560;
  const x0 = 96;
  return (
    <svg viewBox={`0 0 ${W} ${spec.bars.length * 68 + 8}`} role="img" aria-label={spec.bars.map((b) => `${b.label}: ${b.filled} of ${b.parts} parts`).join("; ")} className="w-full min-w-[420px]">
      {spec.bars.map((b, row) => {
        const y = 8 + row * 68;
        const w = (W - x0) / b.parts;
        return (
          <g key={row}>
            <text x="0" y={y + 30} fontSize="18" fontWeight="700" fill={INK}>{b.label}</text>
            {Array.from({ length: b.parts }, (_, i) => (
              <rect key={i} x={x0 + i * w} y={y} width={w} height={48} rx="6" fill={i < b.filled ? MARIGOLD : SURFACE} stroke={INK} strokeWidth="2" />
            ))}
          </g>
        );
      })}
    </svg>
  );
}

function NumberLine({ spec }: { spec: Extract<Spec, { template: "number_line" }> }) {
  const W = 560;
  const pad = 24;
  const at = (v: number) => pad + ((v - spec.min) / (spec.max - spec.min)) * (W - 2 * pad);
  const ticks = ticksOf(spec.min, spec.max, spec.step);
  const mark = (v: number) => Math.round(v * 1000) / 1000;
  return (
    <svg viewBox={`0 0 ${W} 110`} role="img" aria-label={`Number line from ${spec.min} to ${spec.max}${spec.highlight.length ? `, highlighting ${spec.highlight.map(mark).join(", ")}` : ""}`} className="w-full min-w-[420px]">
      <line x1={pad} x2={W - pad} y1="60" y2="60" stroke={INK} strokeWidth="3" />
      {ticks.map((t) => (
        <g key={t}>
          <line x1={at(t)} x2={at(t)} y1="52" y2="68" stroke={INK} strokeWidth="2" />
          <text x={at(t)} y="92" textAnchor="middle" fontSize="14" fill={INK}>{mark(t)}</text>
        </g>
      ))}
      {spec.marks.map((m) => <circle key={`m${m}`} cx={at(m)} cy="60" r="6" fill={INK} />)}
      {spec.highlight.map((h) => <circle key={`h${h}`} cx={at(h)} cy="60" r="10" fill={MARIGOLD} stroke={INK} strokeWidth="3" />)}
    </svg>
  );
}
