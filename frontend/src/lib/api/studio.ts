import { api, type Problem } from "./client";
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
  /** When the learner answered, if that was earlier than now (an answer sent after being kept offline). */
  answeredAt?: string;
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
        answeredAt: a.answeredAt ?? new Date().toISOString(),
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

// ---------------------------------------------------------------- report a problem
export const reportItem = (itemId: string, sessionId: string, client: Client = api) =>
  call(() => client.POST("/api/v1/activities/items/{item_id}/reports", { params: { path: { item_id: itemId } }, body: { sessionId } }));

// ---------------------------------------------------------------- pictures
export type Spec =
  | { template: "number_line"; min: number; max: number; step: number; marks: number[]; highlight: number[]; caption: string }
  | { template: "bar_model"; bars: { label: string; parts: number; filled: number }[]; caption: string }
  | { template: "labelled_diagram"; base: string; labels: string[]; caption: string }
  | { template: "flowchart"; steps: string[]; caption: string }
  | { template: "timeline"; events: { when: string; what: string }[]; caption: string }
  | { template: "comparison_table"; columns: string[]; rows: string[][]; caption: string };

export interface Picture {
  spec: Spec;
  notice: string[];
}

const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const strList = (v: unknown, max: number): string[] => (Array.isArray(v) ? v.filter((x): x is string => typeof x === "string").slice(0, max) : []);
const numList = (v: unknown, max: number): number[] => (Array.isArray(v) ? v.filter(isNum).slice(0, max) : []);

/** One of the approved diagram templates, or null if the data does not fit it (it is never drawn from guesses). */
export function parseSpec(raw: unknown): Spec | null {
  if (!raw || typeof raw !== "object") return null;
  const r = raw as Record<string, unknown>;
  const caption = typeof r.caption === "string" ? r.caption : "";
  switch (r.template) {
    case "number_line":
      return isNum(r.min) && isNum(r.max) && isNum(r.step) && r.step > 0 && r.max > r.min
        ? { template: "number_line", min: r.min, max: r.max, step: r.step, marks: numList(r.marks, 12), highlight: numList(r.highlight, 4), caption }
        : null;
    case "bar_model": {
      const bars = (Array.isArray(r.bars) ? r.bars : []).flatMap((b: unknown) => {
        const o = b as Record<string, unknown>;
        return o && typeof o.label === "string" && isNum(o.parts) && isNum(o.filled) && o.parts >= 1 ? [{ label: o.label, parts: Math.min(o.parts, 12), filled: Math.min(Math.max(o.filled, 0), o.parts) }] : [];
      });
      return bars.length ? { template: "bar_model", bars: bars.slice(0, 4), caption } : null;
    }
    case "labelled_diagram": {
      const labels = strList(r.labels, 8);
      return typeof r.base === "string" && labels.length ? { template: "labelled_diagram", base: r.base, labels, caption } : null;
    }
    case "flowchart": {
      const steps = strList(r.steps, 7);
      return steps.length >= 2 ? { template: "flowchart", steps, caption } : null;
    }
    case "timeline": {
      const events = (Array.isArray(r.events) ? r.events : []).flatMap((e: unknown) => {
        const o = e as Record<string, unknown>;
        return o && typeof o.when === "string" && typeof o.what === "string" ? [{ when: o.when, what: o.what }] : [];
      });
      return events.length >= 2 ? { template: "timeline", events: events.slice(0, 8), caption } : null;
    }
    case "comparison_table": {
      const columns = strList(r.columns, 4);
      const rows = (Array.isArray(r.rows) ? r.rows : []).map((row: unknown) => strList(row, 4)).filter((row) => row.length).slice(0, 6);
      return columns.length >= 2 && rows.length ? { template: "comparison_table", columns, rows, caption } : null;
    }
    default:
      return null;
  }
}

/** The Visualise step's pictures with what to notice in each; ones that can't be drawn keep their notes. */
export function picturesOf(step: StepView | undefined): { picture: Picture | null; notice: string[] }[] {
  return (step?.visuals ?? []).map((v) => {
    const spec = parseSpec(v.spec);
    const notice = strList(v.notice, 3);
    return { picture: spec ? { spec, notice } : null, notice };
  });
}

/** Evenly spaced tick values for a number line, never more than `max` of them. */
export function ticksOf(min: number, max: number, step: number, cap = 40): number[] {
  const n = Math.min(Math.floor((max - min) / step + 1e-9), cap - 1);
  return Array.from({ length: n + 1 }, (_, i) => Math.round((min + i * ((max - min) / Math.max(n, 1))) * 1e6) / 1e6);
}

// ---------------------------------------------------------------- create a journey
export type Resolution = components["schemas"]["Resolution"];
export type Queued = components["schemas"]["GenerationQueued"];
export type JobOut = components["schemas"]["JobOut"];

/** A typed topic: a ready lesson (`library`) or a job to follow (`generating`). */
export const requestJourney = (topic: string, client: Client = api) =>
  call(() => client.POST("/api/v1/studio/journeys", { body: { topic: topic.trim() } }));

export const getJob = (jobId: string, client: Client = api) =>
  call(() => client.GET("/api/v1/studio/jobs/{job_id}", { params: { path: { job_id: jobId } } }));

export const isDone = (j: Pick<JobOut, "status">) => j.status === "completed";
export const isStopped = (j: Pick<JobOut, "status">) => j.status === "failed" || j.status === "blocked" || j.status === "cancelled";

/** What the screen says while a job runs. */
export function jobStatusText(status: JobOut["status"]): string {
  switch (status) {
    case "queued":
      return "Understanding your question…";
    case "stage1":
      return "Finding the best examples…";
    case "stage2":
      return "Drawing the diagram…";
    case "validating":
      return "Checking the answers…";
    default:
      return "Almost there…";
  }
}

/** Why a typed topic didn't start, in words for the learner, with what they can do next. */
export interface TopicStop {
  kind: "support" | "blocked" | "choose" | "message";
  text: string;
  helplines: { name: string; number: string }[];
  /** Other topics to try; choosing one searches again. */
  choices: string[];
}

const listOf = (v: unknown): string[] => (Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : []);

export function topicStop(p: Problem): TopicStop {
  const helplines = Array.isArray(p.helplines)
    ? (p.helplines as unknown[]).flatMap((h) => {
        const o = h as Record<string, unknown>;
        return o && typeof o.name === "string" && typeof o.number === "string" ? [{ name: o.name, number: o.number }] : [];
      })
    : [];
  const text = typeof p.detail === "string" && p.detail ? p.detail : "We couldn't start that one. Try another topic.";
  switch (p.code) {
    case "safety_support":
      return { kind: "support", text, helplines, choices: [] };
    case "topic_blocked":
      return { kind: "blocked", text, helplines: [], choices: [] };
    case "clarify":
      return { kind: "choose", text, helplines: [], choices: listOf(p.options) };
    case "too_broad":
      return { kind: "choose", text, helplines: [], choices: listOf(p.suggestions) };
    default:
      return { kind: "message", text, helplines: [], choices: [] };
  }
}
