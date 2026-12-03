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
