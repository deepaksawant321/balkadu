import { describe, expect, it, vi } from "vitest";

import { apiClient } from "./client";
import { childrenOf, getControls, getSummary, listProfiles, withdrawConsent, patchControls, pick, toProfile, toStats, type ProfileOut, type Summary } from "./parent";

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": status >= 400 ? "application/problem+json" : "application/json" } });

function clientWith(handler: (req: Request) => Response) {
  const calls: Request[] = [];
  const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const req = input instanceof Request ? input : new Request(input, init);
    calls.push(req.clone());
    return handler(req);
  }) as unknown as typeof globalThis.fetch;
  return { client: apiClient({ baseUrl: "http://api.test", fetch }), calls };
}

const profile = (over: Partial<ProfileOut> = {}) =>
  ({ id: "c1", kind: "child", displayName: "aarav", band: "9-12", classLevel: 5, status: "active", ...over }) as ProfileOut;

const summary = (over: Partial<Summary> = {}) =>
  ({
    masteredThisPeriod: [{ skillId: "s1", title: { en: "Food chains" } }],
    journeysCompletedPeriod: 5,
    dailyMinutes: [18, 25, 0, 32, 20, 15, 28].map((minutes, i) => ({ date: `2026-11-${23 + i}`, minutes })),
    needsHelp: [{ skillId: "s2", sessions: 4, score: 41, title: { en: "Fractions", mr: "अपूर्णांक" }, suggestedJourneyId: null }],
    safetyFlagsPeriod: 1,
    ...over,
  }) as Summary;

describe("mapping", () => {
  it("turns a child profile into the shape the screens use", () => {
    expect(toProfile(profile())).toMatchObject({ id: "c1", name: "aarav", initial: "A", className: "Class 5", role: "child", band: "9-12" });
    expect(toProfile(profile({ classLevel: null })).className).toBeUndefined();
  });

  it("turns a summary into the family-overview numbers", () => {
    expect(toStats(profile(), summary())).toEqual({
      id: "c1", mastered: 1, journeys: 5, minutes: [18, 25, 0, 32, 20, 15, 28], needsHelp: "Fractions", flags: 1, consent: "active",
    });
    expect(toStats(profile({ status: "pending_consent" }), summary({ needsHelp: [] }))).toMatchObject({ consent: "pending", needsHelp: undefined });
  });

  it("prefers the UI language for titles and falls back to English", () => {
    expect(pick({ en: "Fractions", mr: "अपूर्णांक" }, "mr")).toBe("अपूर्णांक");
    expect(pick({ en: "Fractions" }, "hi")).toBe("Fractions");
  });

  it("hides the parent's own profile and profiles being deleted", () => {
    const list = [profile(), profile({ id: "me", kind: "self" }), profile({ id: "gone", status: "pending_deletion" })];
    expect(childrenOf(list).map((p) => p.id)).toEqual(["c1"]);
  });
});

describe("calls", () => {
  it("lists profiles", async () => {
    const { client, calls } = clientWith(() => json(200, [profile()]));
    const out = await listProfiles(client);
    expect(out.ok && out.data).toHaveLength(1);
    expect(new URL(calls[0]!.url).pathname).toBe("/api/v1/profiles");
  });

  it("asks for a week ending on a given day, or the latest", async () => {
    const { client, calls } = clientWith(() => json(200, summary()));
    await getSummary("c1", "2026-11-29", client);
    await getSummary("c1", undefined, client);
    expect(new URL(calls[0]!.url).searchParams.get("end")).toBe("2026-11-29");
    expect(new URL(calls[1]!.url).searchParams.has("end")).toBe(false);
  });

  it("reads and patches controls", async () => {
    const { client, calls } = clientWith(() => json(200, { controls: {}, caps: {}, updatedAt: "2026-12-03T00:00:00Z" }));
    await getControls("c1", client);
    await patchControls("c1", { blockedCategories: ["war_and_conflict"] }, client);
    expect(calls[1]!.method).toBe("PATCH");
    expect(await calls[1]!.json()).toEqual({ blockedCategories: ["war_and_conflict"] });
  });

  it("returns the problem when a control is out of range", async () => {
    const { client } = clientWith(() => json(422, { type: "x", title: "t", status: 422, code: "time_limit_out_of_range" }));
    const out = await patchControls("c1", { dailyTimeLimitMin: 999 }, client);
    expect(!out.ok && out.problem.code).toBe("time_limit_out_of_range");
  });

  it("withdraws consent and returns when deletion happens", async () => {
    const { client, calls } = clientWith(() => json(202, { subjectId: "c1", graceUntil: "2026-12-10T00:00:00Z" }));
    const out = await withdrawConsent("c1", client);
    expect(out.ok && out.data.graceUntil).toBe("2026-12-10T00:00:00Z");
    expect(new URL(calls[0]!.url).pathname).toBe("/api/v1/profiles/c1/consent/withdraw");
  });
});
