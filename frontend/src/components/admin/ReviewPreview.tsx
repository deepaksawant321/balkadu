"use client";

import { useEffect, useState } from "react";

import { Picture } from "@/components/learning/Picture";
import { answerLine, getJourneyForReview, itemWarnings, type JourneyForReview, type ReviewItem } from "@/lib/api/admin";
import { problemMessage } from "@/lib/api/auth";
import { parseSpec } from "@/lib/api/studio";
import { card, cn } from "@/lib/cn";

/** The whole journey as a reviewer needs to read it: cards, every question with its right answer, the create prompt and pictures. */
export function ReviewPreview({ journeyId }: { journeyId: string }) {
  const [j, setJ] = useState<JourneyForReview | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    getJourneyForReview(journeyId).then((r) => {
      if (!alive) return;
      if (r.ok) setJ(r.data);
      else setError(problemMessage(r.problem));
    });
    return () => {
      alive = false;
    };
  }, [journeyId]);

  if (error)
    return (
      <p role="alert" className="mt-3 text-small text-danger">
        {error}
      </p>
    );
  if (!j) return <p className="mt-3 text-small text-text-muted">Loading the journey…</p>;

  const c = j.latestContent;
  return (
    <div className={cn(card, "mt-3 space-y-5 bg-surface-2 p-4 text-left")}>
      <div>
        <p className="text-small text-text-muted">
          Version {j.currentVersion ?? "(draft)"} · {c.estimatedMinutes} min · difficulty {j.difficulty}
        </p>
        <p className="mt-1 text-small font-semibold text-text">Learning objective</p>
        <p className="text-text">{c.learningObjective}</p>
        <p className="mt-2 text-small font-semibold text-text">Hook</p>
        <p className="text-text">{c.hook}</p>
      </div>

      <section aria-label="Explanation cards">
        <h3 className="font-display font-bold text-ink">Cards</h3>
        <ol className="mt-2 space-y-3">
          {c.cards.map((card_, i) => (
            <li key={i}>
              <p className="font-semibold text-text">{card_.heading}</p>
              <p className="text-text">{card_.body}</p>
              {card_.example && <p className="mt-1 text-small text-text-muted">Example: {card_.example}</p>}
              {card_.keyTerms && card_.keyTerms.length > 0 && (
                <p className="mt-1 text-small text-text-muted">Key terms: {card_.keyTerms.map((k) => `${k.term} (${k.definition})`).join("; ")}</p>
              )}
            </li>
          ))}
        </ol>
      </section>

      {c.visuals && c.visuals.length > 0 && (
        <section aria-label="Pictures">
          <h3 className="font-display font-bold text-ink">Pictures</h3>
          <div className="mt-2 space-y-3">
            {c.visuals.map((v, i) => {
              const spec = parseSpec(v.spec);
              return (
                <div key={i}>
                  {spec ? <Picture spec={spec} /> : <p className="text-small text-danger">This picture can&apos;t be drawn (its data doesn&apos;t fit the template). Learners won&apos;t see it.</p>}
                  {v.notice.length > 0 && <p className="mt-1 text-small text-text-muted">Notice: {v.notice.join(" · ")}</p>}
                </div>
              );
            })}
          </div>
        </section>
      )}

      <section aria-label="Questions">
        <h3 className="font-display font-bold text-ink">Questions ({c.items.length})</h3>
        <ol className="mt-2 space-y-4">
          {c.items.map((it, i) => (
            <ItemBlock key={i} item={it} />
          ))}
        </ol>
      </section>

      {c.createPrompt && (
        <section aria-label="Explain it back">
          <h3 className="font-display font-bold text-ink">Explain it back</h3>
          <p className="text-text">{c.createPrompt.question}</p>
          <p className="mt-1 text-small font-semibold text-text">Model answer</p>
          <p className="text-text">{c.createPrompt.exemplarAnswer}</p>
          <p className="mt-1 text-small font-semibold text-text">Key ideas the grader looks for</p>
          <ul className="list-disc pl-5 text-text">
            {c.createPrompt.rubricKeyIdeas.map((k) => (
              <li key={k}>{k}</li>
            ))}
          </ul>
        </section>
      )}

      <p className="text-text">
        <span className="font-semibold">Recap:</span> {c.recap}
      </p>
    </div>
  );
}

function ItemBlock({ item }: { item: ReviewItem }) {
  const warnings = itemWarnings(item);
  const prompt = item.type === "mcq" ? item.stem : item.type === "matching" ? item.instruction : item.type === "fill_blank" ? item.sentence : item.front;
  return (
    <li>
      <p className="text-small text-text-muted">
        {item.type.replace("_", " ")} · difficulty {item.difficulty}
      </p>
      <p className="font-semibold text-text">{prompt}</p>
      {item.type === "mcq" && (
        <ul className="mt-1 list-disc pl-5 text-text">
          {item.options.map((o, i) => (
            <li key={i} className={i === item.correctIndex ? "font-semibold text-success" : undefined}>
              {o}
              {i === item.correctIndex && " ✓"}
            </li>
          ))}
        </ul>
      )}
      <p className="mt-1 text-text">
        <span className="font-semibold">Right answer:</span> {answerLine(item)}
      </p>
      {"explanation" in item && item.explanation && <p className="text-small text-text-muted">{item.explanation}</p>}
      {"mathCheck" in item && item.mathCheck && <p className="text-small text-text-muted">Check: {item.mathCheck}</p>}
      {warnings.map((w) => (
        <p key={w} role="note" className="mt-1 text-small font-semibold text-danger">
          ⚠ {w}
        </p>
      ))}
    </li>
  );
}
