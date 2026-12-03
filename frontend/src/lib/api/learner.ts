import { api } from "./client";
import { call } from "./auth";
import { pick } from "./parent";
import type { CatalogueItem } from "@/lib/demo/data";
import type { components } from "./schema";

type Client = typeof api;
export type JourneySummary = components["schemas"]["JourneySummary"];
export type SubjectOut = components["schemas"]["SubjectOut"];

export const listSubjects = (client: Client = api) => call(() => client.GET("/api/v1/content/subjects"));

/** Ready lessons for the active profile's band; `subject` is a subject code. */
export const listCatalogue = (subject?: string | null, client: Client = api) =>
  call(() => client.GET("/api/v1/studio/catalogue", { params: { query: subject ? { subject } : {} } }));

export const toCatalogueItem = (j: JourneySummary): CatalogueItem => ({
  id: j.id,
  title: j.title,
  subject: "",
  minutes: j.estimatedMinutes ?? 10,
  // `ai_reviewed` is AI-made and checked by a person; no label means written by hand.
  source: j.aiLabel === "ai" ? "ai" : "reviewed",
  bands: [j.band],
});

export const subjectChoices = (subjects: SubjectOut[], locale: string) =>
  [...subjects].sort((a, b) => a.sortOrder - b.sortOrder).map((s) => ({ key: s.code, label: pick(s.name, locale) }));

export const isUuid = (s: string) => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(s);
