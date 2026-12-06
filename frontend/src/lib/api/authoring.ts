import { api, type Problem } from "./client";
import { call } from "./auth";
import type { components } from "./schema";

type Client = typeof api;
export type Node = components["schemas"]["NodeOut"];
export type NodeDetail = components["schemas"]["NodeDetail"];
export type NodeCreate = components["schemas"]["NodeCreate"];
export type NodeUpdate = components["schemas"]["NodeUpdate"];
export type NodeKind = Node["kind"];
export type NodeStatus = Node["status"];
export type I18n = components["schemas"]["I18nText"];
export type BoardTag = components["schemas"]["BoardTag"];
export type JourneyContent = components["schemas"]["JourneyContent"];
export type JourneyCreate = components["schemas"]["JourneyCreate"];
export type Band = JourneyCreate["ageBand"];
export type Language = JourneyCreate["language"];
export type UnpublishReason = components["schemas"]["JourneyUnpublish"]["reason"];

// ---------------------------------------------------------------- skill map
/** Staff lists include drafts and retired nodes, which the public lists leave out. */
export const listNodes = (query: { kind?: NodeKind; subject?: string; parentId?: string; status?: NodeStatus } = {}, client: Client = api) =>
  call(() => client.GET("/api/v1/admin/content/nodes", { params: { query } }));

export const getNodeDetail = (id: string, client: Client = api) =>
  call(() => client.GET("/api/v1/admin/content/nodes/{node_id}", { params: { path: { node_id: id } } }));

export const createNode = (body: NodeCreate, client: Client = api) => call(() => client.POST("/api/v1/admin/content/nodes", { body }));

export const updateNode = (id: string, body: NodeUpdate, client: Client = api) =>
  call(() => client.PATCH("/api/v1/admin/content/nodes/{node_id}", { params: { path: { node_id: id } }, body }));

/** `from` must be learnt before `to`. The server refuses links that would make a loop. */
export async function addPrerequisite(from: string, to: string, client: Client = api) {
  return call(() => client.POST("/api/v1/admin/content/edges", { body: { fromNode: from, toNode: to, relation: "prerequisite", weight: 1 } }));
}

export const removePrerequisite = (from: string, to: string, client: Client = api) =>
  call(() => client.POST("/api/v1/admin/content/edges/delete", { body: { fromNode: from, toNode: to, relation: "prerequisite", weight: 1 } }));

export const setBoardTags = (id: string, tags: BoardTag[], client: Client = api) =>
  call(() => client.PUT("/api/v1/admin/content/nodes/{node_id}/board-tags", { params: { path: { node_id: id } }, body: tags }));

/** What a node may contain: subjects hold chapters, chapters hold skills. Topics are searched, not nested. */
export const childKind = (k: NodeKind): NodeKind | null => (k === "subject" ? "chapter" : k === "chapter" ? "skill" : null);

export const titleOf = (n: { title: I18n }) => n.title.en;

/** The title in each language; a blank Hindi or Marathi box means "not translated yet", not an empty title. */
export function i18nFrom(en: string, hi: string, mr: string): I18n | null {
  const e = en.trim();
  if (!e) return null;
  return { en: e, hi: hi.trim() || null, mr: mr.trim() || null };
}

/** Class range as numbers 1 to 12 with min not above max, or null when it is not valid. */
export function classRange(min: string, max: string): { classMin: number | null; classMax: number | null } | null {
  const num = (s: string) => (s.trim() === "" ? null : Number(s));
  const a = num(min);
  const b = num(max);
  for (const v of [a, b]) if (v !== null && (!Number.isInteger(v) || v < 1 || v > 12)) return null;
  if (a !== null && b !== null && a > b) return null;
  return { classMin: a, classMax: b };
}

// ---------------------------------------------------------------- journeys
export type JourneyRow = components["schemas"]["JourneyAdminRow"];

/** Journeys in any state, newest first; for one skill when `nodeId` is given. */
export const listJourneys = (query: { nodeId?: string; status?: "draft" | "in_review" | "published" | "unpublished" | "rejected" } = {}, client: Client = api) =>
  call(() => client.GET("/api/v1/admin/content/journeys", { params: { query } }));

export const createJourney = (body: JourneyCreate, client: Client = api) =>
  call(() => client.POST("/api/v1/admin/content/journeys", { body }));

export const addVersion = (journeyId: string, content: JourneyContent, client: Client = api) =>
  call(() => client.POST("/api/v1/admin/content/journeys/{journey_id}/versions", { params: { path: { journey_id: journeyId } }, body: { content } }));

export const publishJourney = (journeyId: string, version: number, client: Client = api) =>
  call(() => client.POST("/api/v1/admin/content/journeys/{journey_id}/publish", { params: { path: { journey_id: journeyId } }, body: { version } }));

export const unpublishJourney = (journeyId: string, reason: UnpublishReason, client: Client = api) =>
  call(() => client.POST("/api/v1/admin/content/journeys/{journey_id}/unpublish", { params: { path: { journey_id: journeyId } }, body: { reason } }));

export const UNPUBLISH_REASONS: { value: UnpublishReason; label: string }[] = [
  { value: "content_error", label: "Content error" },
  { value: "outdated", label: "Out of date" },
  { value: "safety", label: "Safety" },
  { value: "duplicate", label: "Duplicate" },
  { value: "other", label: "Other" },
];

/** What the server found wrong with a journey for its age band ("journey_invalid"), one line each. */
export function problemList(p: Problem): string[] {
  const list = p.problems;
  return Array.isArray(list) ? list.filter((x): x is string => typeof x === "string") : [];
}

/** Reads the JSON a staff member typed. Only checks it is an object with the parts every journey has; the
 *  server checks everything else (shape, age rules, answer keys) and says what to fix. */
export function parseContent(text: string): { ok: true; value: JourneyContent } | { ok: false; error: string } {
  let v: unknown;
  try {
    v = JSON.parse(text);
  } catch (e) {
    return { ok: false, error: `That isn't valid JSON: ${(e as Error).message}` };
  }
  if (!v || typeof v !== "object" || Array.isArray(v)) return { ok: false, error: "The content must be one JSON object." };
  const o = v as Record<string, unknown>;
  const missing = ["title", "learningObjective", "hook", "cards", "items", "recap", "estimatedMinutes"].filter((k) => !(k in o));
  if (missing.length) return { ok: false, error: `Missing: ${missing.join(", ")}.` };
  if (!Array.isArray(o.cards) || !Array.isArray(o.items)) return { ok: false, error: "cards and items must be lists." };
  return { ok: true, value: o as unknown as JourneyContent };
}

/** A starting point for a new journey: every part is there, the words are placeholders to replace. */
export function starterContent(title: string): JourneyContent {
  return {
    title,
    learningObjective: "By the end, the learner can …",
    hook: "A question or a picture that makes the learner curious.",
    estimatedMinutes: 10,
    cards: [{ heading: "First idea", body: "Explain it in short sentences.", example: "A small everyday example." }],
    items: [],
    recap: "One sentence that gathers the idea.",
  } as JourneyContent;
}

/** A journey changes by adding a version, never in place. The latest content as editable text. */
export const contentText = (c: JourneyContent) => JSON.stringify(c, null, 2);
