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

import { reasonText, resumeOf, upNext, type Recommendation } from "./learner";

const rec = (over: Partial<Recommendation>): Recommendation => ({ type: "next", priority: 50, reasonCode: "next_skill", params: {}, ...over }) as Recommendation;

describe("recommendations", () => {
  it("writes a 'Because…' line for each reason code, with its figures", () => {
    expect(reasonText({ reasonCode: "review_due", params: { skill: "Food chains", daysSince: 21 } })).toBe("Because it's been 21 days since you practised Food chains.");
    expect(reasonText({ reasonCode: "practise_shaky", params: { skill: "Fractions", score: 41.6 } })).toBe("Because Fractions is still new to you (42).");
    expect(reasonText({ reasonCode: "next_skill", params: { skill: "Decimals" } })).toBe("Because you're ready for Decimals.");
    expect(reasonText({ reasonCode: "something_new", params: {} })).toBe("Picked for you.");
  });

  it("separates the open journey from the up-next list", () => {
    const recs = [
      rec({ type: "continue", reasonCode: "continue_journey", params: { title: "Comparing fractions" }, journeyId: "j1", sessionId: "s1" }),
      rec({ type: "review", reasonCode: "review_due", params: { skill: "States of matter", daysSince: 25 }, nodeId: "n1" }),
      rec({ type: "next", params: {} }),
    ];
    expect(resumeOf(recs)).toEqual({ title: "Comparing fractions", journeyId: "j1", sessionId: "s1" });
    expect(upNext(recs)).toEqual([{ type: "review", title: "States of matter", reason: "Because it's been 25 days since you practised States of matter.", journeyId: undefined, nodeId: "n1" }]);
  });

  it("has no resume card when nothing is open", () => {
    expect(resumeOf([rec({})])).toBeNull();
  });
});
