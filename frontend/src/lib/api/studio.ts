import { api } from "./client";
import { call } from "./auth";
import type { components } from "./schema";

type Client = typeof api;
export type JourneyView = components["schemas"]["JourneyView"];
export type SessionOut = components["schemas"]["SessionOut"];
export type StepView = components["schemas"]["StepView"];
export type KeyTerm = components["schemas"]["KeyTerm"];

export const getJourney = (journeyId: string, client: Client = api) =>
  call(() => client.GET("/api/v1/studio/journeys/{journey_id}", { params: { path: { journey_id: journeyId } } }));

export const listSessions = (status: "in_progress" | "completed" | "abandoned", client: Client = api) =>
  call(() => client.GET("/api/v1/studio/sessions", { params: { query: { status } } }));

export const startSession = (journeyId: string, client: Client = api) =>
  call(() => client.POST("/api/v1/studio/sessions", { body: { journeyId, origin: "catalogue" } }));

/** `currentStep` is 1 to 7 on the server (the screens count from 0). */
export const saveStep = (sessionId: string, currentStep: number, client: Client = api) =>
  call(() =>
    client.PATCH("/api/v1/studio/sessions/{session_id}", { params: { path: { session_id: sessionId } }, body: { currentStep } }),
  );

/** Open the session the learner already has for this journey, or start one. */
export async function openSession(journeyId: string, client: Client = api) {
  const open = await listSessions("in_progress", client);
  if (open.ok) {
    const existing = open.data.find((s) => s.journeyId === journeyId);
    if (existing) return { ok: true as const, data: existing };
  }
  return startSession(journeyId, client);
}

export interface Card {
  heading: string;
  body: string;
  example?: string | null;
  keyTerms: KeyTerm[];
}

/** The Understand step's cards, read defensively: the API types them as free-form objects. */
export function cardsOf(step: StepView | undefined): Card[] {
  return (step?.cards ?? []).flatMap((c) => {
    const heading = typeof c.heading === "string" ? c.heading : "";
    const body = typeof c.body === "string" ? c.body : "";
    if (!heading || !body) return [];
    const terms = Array.isArray(c.keyTerms) ? (c.keyTerms as KeyTerm[]).filter((t) => t && typeof t.term === "string" && typeof t.definition === "string") : [];
    return [{ heading, body, example: typeof c.example === "string" ? c.example : null, keyTerms: terms }];
  });
}

export type Piece = { text: string; term?: KeyTerm };

/** Splits a card's text so the first mention of each key term can be tapped for its meaning. */
export function splitTerms(text: string, terms: KeyTerm[]): Piece[] {
  let pieces: Piece[] = [{ text }];
  for (const term of terms) {
    const next: Piece[] = [];
    let used = false;
    for (const p of pieces) {
      const at = p.term || used ? -1 : p.text.toLowerCase().indexOf(term.term.toLowerCase());
      if (at < 0) {
        next.push(p);
        continue;
      }
      used = true;
      if (at > 0) next.push({ text: p.text.slice(0, at) });
      next.push({ text: p.text.slice(at, at + term.term.length), term });
      if (at + term.term.length < p.text.length) next.push({ text: p.text.slice(at + term.term.length) });
    }
    pieces = next;
  }
  return pieces;
}

// ---------------------------------------------------------------- practice
export type ItemView = components["schemas"]["ItemView"];
export type AttemptResult = components["schemas"]["AttemptResult"];
export type Rating = "again" | "hard" | "good" | "easy";

/** What the learner has entered, per question type. */
export type Draft =
  | { type: "mcq"; selected: number | null }
  | { type: "matching"; pairs: Record<number, number> }
  | { type: "fill_blank"; text: string }
  | { type: "flashcard"; rating: Rating | null }
  | { type: "explain_back"; text: string };

export const emptyDraft = (item: Pick<ItemView, "type">): Draft => {
  switch (item.type) {
    case "mcq": return { type: "mcq", selected: null };
    case "matching": return { type: "matching", pairs: {} };
    case "fill_blank": return { type: "fill_blank", text: "" };
    case "flashcard": return { type: "flashcard", rating: null };
    case "explain_back": return { type: "explain_back", text: "" };
  }
};

/** The answer, in the display order the server expects; null until there is something to send. */
export function responseOf(draft: Draft, leftCount = 0): Record<string, unknown> | null {
  switch (draft.type) {
    case "mcq":
      return draft.selected === null ? null : { selectedIndex: draft.selected };
    case "matching": {
      const pairs = Object.entries(draft.pairs).map(([left, right]) => ({ left: Number(left), right }));
      return pairs.length === leftCount && leftCount > 0 ? { pairs } : null;
    }
    case "fill_blank":
      return draft.text.trim() ? { text: draft.text.trim() } : null;
    case "flashcard":
      return draft.rating ? { rating: draft.rating } : null;
    case "explain_back":
      return draft.text.trim().length >= 3 ? { text: draft.text.trim() } : null;
  }
}

export interface AttemptInput {
  sessionId: string;
  itemId: string;
  attemptNo: 1 | 2;
  response: Record<string, unknown>;
  hintsUsed: number;
  timeMs?: number;
}

/** One answer. The key makes a retry of the same answer safe (the server returns the first result). */
export const submitAttempt = (a: AttemptInput, key: string, client: Client = api) =>
  call(() =>
    client.POST("/api/v1/activities/attempts", {
      params: { header: { "Idempotency-Key": key } },
      body: {
        sessionId: a.sessionId,
        itemId: a.itemId,
        attemptNo: a.attemptNo,
        response: a.response,
        hintsUsed: Math.min(2, Math.max(0, a.hintsUsed)),
        timeMs: a.timeMs ?? null,
        answeredAt: new Date().toISOString(),
      },
    }),
  );

/** The practice questions: everything but the explain-back (that is the Create step). */
export const practiceItems = (journey: JourneyView): ItemView[] =>
  [...journey.items].filter((i) => i.type !== "explain_back").sort((a, b) => a.position - b.position);

export const explainItem = (journey: JourneyView): ItemView | undefined => journey.items.find((i) => i.type === "explain_back");

const str = (v: unknown) => (typeof v === "string" ? v : "");
const strs = (v: unknown) => (Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : []);

/** Prompt fields, read defensively: the API types a prompt as a free-form object. */
export const promptOf = (item: ItemView) => ({
  stem: str(item.prompt.stem),
  options: strs(item.prompt.options),
  instruction: str(item.prompt.instruction),
  left: strs(item.prompt.left),
  right: strs(item.prompt.right),
  sentence: str(item.prompt.sentence),
  unit: str(item.prompt.unit),
  front: str(item.prompt.front),
  back: str(item.prompt.back),
  question: str(item.prompt.question),
});

// ---------------------------------------------------------------- finishing
/** Completing the session awards the journey XP and any badges, and settles the score. */
export const completeSession = (sessionId: string, client: Client = api) =>
  call(() => client.PATCH("/api/v1/studio/sessions/{session_id}", { params: { path: { session_id: sessionId } }, body: { status: "completed" } }));

export interface Mastery {
  skillId: string;
  score: number;
  state: string;
}

export interface Outcome {
  xp: number;
  badges: string[];
  /** The skill's standing after the last answer that counted, if any did. */
  mastery: Mastery | null;
  scored: number;
  correct: number;
}

type Earned = { xpAwarded?: number; badges?: string[]; mastery?: Record<string, unknown> | null };

export function masteryOf(m: Record<string, unknown> | null | undefined): Mastery | null {
  return m && typeof m.skillId === "string" && typeof m.score === "number" && typeof m.state === "string"
    ? { skillId: m.skillId, score: m.score, state: m.state }
    : null;
}

/** Everything earned in the journey: XP from each answer plus the completion award, deduplicated badges. */
export function outcomeOf(answers: Earned[], session: SessionOut): Outcome {
  const badges = [...new Set([...answers.flatMap((a) => a.badges ?? []), ...(session.badges ?? [])])];
  const mastery = [...answers].reverse().map((a) => masteryOf(a.mastery)).find((m) => m !== null) ?? null;
  return {
    xp: answers.reduce((n, a) => n + (a.xpAwarded ?? 0), 0) + (session.xpAwarded ?? 0),
    badges,
    mastery,
    scored: session.itemsScored,
    correct: session.itemsCorrect,
  };
}

/** A practice result keeps its XP as `xp`; the outcome reads `xpAwarded`, as the attempt result does. */
export const earnedFromPractice = (r: { xp: number; badges: string[]; mastery: Record<string, unknown> | null | undefined }): Earned => ({
  xpAwarded: r.xp,
  badges: r.badges,
  mastery: r.mastery,
});

export const badgeName = (code: string) => {
  const t = code.replace(/_/g, " ");
  return t.charAt(0).toUpperCase() + t.slice(1);
};

// ---------------------------------------------------------------- follow-up questions
export type FollowupResult = components["schemas"]["FollowupResult"];
export type FollowupList = components["schemas"]["FollowupList"];
export type FollowupOut = components["schemas"]["FollowupOut"];

export const listFollowups = (sessionId: string, client: Client = api) =>
  call(() => client.GET("/api/v1/studio/sessions/{session_id}/followups", { params: { path: { session_id: sessionId } } }));

/** `step` is the screen's step counted from 0; the server counts from 1. */
export const askFollowup = (sessionId: string, step: number, question: string, mode: "ask" | "explain_another_way" = "ask", client: Client = api) =>
  call(() =>
    client.POST("/api/v1/studio/sessions/{session_id}/followups", {
      params: { path: { session_id: sessionId } },
      body: { step: Math.min(7, Math.max(1, step + 1)), mode, question: question.trim() },
    }),
  );

/** Only learners 13 and over can ask the AI (under-13s have no follow-ups). */
export const canAskFollowups = (band: string) => band === "13-17" || band === "18+";

/** What the learner is shown for one exchange. Fixed texts for refusals come from the server; answers are AI-made. */
export interface Exchange {
  id: string;
  question: string;
  body: string;
  kind: "answer" | "notice" | "safety";
  helplines: { name: string; number: string }[];
}

export function exchangeOf(r: FollowupResult): Exchange {
  const f = r.followup;
  const answered = f.status === "answered" && !!f.answer;
  return {
    id: f.id,
    // A safety case stores no question, so there is nothing of it to show back.
    question: f.status === "safety_protocol" ? "" : f.question,
    body: answered ? (f.answer as string) : (r.message ?? "We couldn't answer that one. Try asking it another way."),
    kind: f.status === "safety_protocol" ? "safety" : answered ? "answer" : "notice",
    helplines: r.helplines ?? [],
  };
}

export const exchangesOf = (list: FollowupList): Exchange[] =>
  [...list.followups]
    .sort((a, b) => a.createdAt.localeCompare(b.createdAt))
    .filter((f) => f.status === "answered" && !!f.answer)
    .map((f) => ({ id: f.id, question: f.question, body: f.answer as string, kind: "answer" as const, helplines: [] }));
