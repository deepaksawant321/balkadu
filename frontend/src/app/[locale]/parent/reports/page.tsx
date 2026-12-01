import { TimeBars } from "@/components/shell/ParentShell";
import { Icon } from "@/components/ui/Icon";
import { card, cn } from "@/lib/cn";
import { CHILD_STATS, PROFILES } from "@/lib/demo/data";

// Weekly report (WeeklyReportCard): the same content as the Sunday email, per child.
export default function ReportsPage() {
  const children = PROFILES.filter((p) => p.role === "child");
  const notes: Record<string, { good: string; work: string; tip: string }> = {
    aarav: {
      good: "Mastered Food chains and Place value to lakhs.",
      work: "Comparing fractions is at 48. Unlike denominators are the tricky part.",
      tip: "Cut two rotis into 3 and 4 pieces and ask which piece is bigger.",
    },
    meera: {
      good: "Finished 6 adventures, including Shapes around us.",
      work: "Counting past 20 needs a few more goes.",
      tip: "Count mangoes or spoons together at dinner.",
    },
    riya: {
      good: "Mastered Photosynthesis and scored 3/3 on an explain-it-back.",
      work: "Newton's third law is still at 'Learning'.",
      tip: "Ask her to explain why a balloon flies when you let it go.",
    },
  };

  return (
    <div>
      <h1 className="text-h2 font-bold text-ink lg:text-h1">Weekly reports</h1>
      <p className="mt-1 text-text-muted">23–29 November 2026 · next email Sunday 6 December</p>
      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        {children.map((c) => {
          const s = CHILD_STATS[c.id];
          const n = notes[c.id];
          if (!s || !n) return null;
          return (
            <article key={c.id} className={cn(card, "flex flex-col p-5")}>
              <h2 className="text-h3 font-bold text-ink">{c.name}&apos;s week</h2>
              <p className="text-small text-text-muted">
                {s.mastered} skills mastered · {s.journeys} journeys · {s.minutes.reduce((a, b) => a + b, 0)} min
              </p>
              <div className="mt-4">
                <TimeBars minutes={s.minutes} height={64} />
              </div>
              <ul className="mt-4 space-y-3 text-small">
                <li className="flex gap-2"><Icon name="check" size={18} className="mt-0.5 shrink-0 text-success" /> {n.good}</li>
                <li className="flex gap-2"><Icon name="bulb" size={18} className="mt-0.5 shrink-0 text-marigold-text" /> {n.work}</li>
                <li className="flex gap-2"><Icon name="heart" size={18} className="mt-0.5 shrink-0 text-info" /> Offline idea: {n.tip}</li>
              </ul>
            </article>
          );
        })}
      </div>
    </div>
  );
}
