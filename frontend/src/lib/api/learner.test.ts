import { describe, expect, it, vi } from "vitest";

import { apiClient } from "./client";
import { isUuid, listCatalogue, listSubjects, subjectChoices, toCatalogueItem, type JourneySummary, type SubjectOut } from "./learner";

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

function clientWith(body: unknown) {
  const calls: Request[] = [];
  const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const req = input instanceof Request ? input : new Request(input, init);
    calls.push(req.clone());
    return json(200, body);
  }) as unknown as typeof globalThis.fetch;
  return { client: apiClient({ baseUrl: "http://api.test", fetch }), calls };
}

const journey = (over: Partial<JourneySummary> = {}) =>
  ({ id: "6f1c1f0e-2b1a-4c58-9a57-0d2a8a3c9b11", nodeId: "n", title: "Comparing fractions", language: "en", band: "9-12", difficulty: 2, estimatedMinutes: 12, aiLabel: "ai_reviewed", ...over }) as JourneySummary;

describe("toCatalogueItem", () => {
  it("maps a ready lesson to a card", () => {
    expect(toCatalogueItem(journey())).toMatchObject({ title: "Comparing fractions", minutes: 12, source: "reviewed", bands: ["9-12"] });
  });
  it("marks unreviewed AI lessons and defaults a missing length", () => {
    expect(toCatalogueItem(journey({ aiLabel: "ai", estimatedMinutes: null }))).toMatchObject({ source: "ai", minutes: 10 });
    expect(toCatalogueItem(journey({ aiLabel: null })).source).toBe("reviewed");
  });
});

describe("subjects and catalogue", () => {
  it("orders subjects and picks the UI language", () => {
    const list = [
      { code: "science", name: { en: "Science", mr: "विज्ञान" }, sortOrder: 2, isCuriosity: false },
      { code: "maths", name: { en: "Maths" }, sortOrder: 1, isCuriosity: false },
    ] as SubjectOut[];
    expect(subjectChoices(list, "mr")).toEqual([{ key: "maths", label: "Maths" }, { key: "science", label: "विज्ञान" }]);
  });

  it("asks for a subject only when one is chosen", async () => {
    const { client, calls } = clientWith([journey()]);
    await listCatalogue("maths", client);
    await listCatalogue(null, client);
    await listSubjects(client);
    expect(new URL(calls[0]!.url).searchParams.get("subject")).toBe("maths");
    expect(new URL(calls[1]!.url).searchParams.has("subject")).toBe(false);
    expect(new URL(calls[2]!.url).pathname).toBe("/api/v1/content/subjects");
  });

  it("tells a real id from a demo slug", () => {
    expect(isUuid(journey().id)).toBe(true);
    expect(isUuid("comparing-fractions")).toBe(false);
  });
});
