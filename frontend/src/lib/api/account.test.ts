import { describe, expect, it, vi } from "vitest";

import { apiClient } from "./client";

import { cleanName, deleteAccount, getWeeklyReport, graceText, setWeeklyReport, updateProfile } from "./account";

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

function clientWith(handler: (req: Request) => Response) {
  const calls: Request[] = [];
  const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const req = input instanceof Request ? input : new Request(input, init);
    calls.push(req.clone());
    return handler(req);
  }) as unknown as typeof globalThis.fetch;
  return { client: apiClient({ baseUrl: "http://api.test", fetch }), calls };
}

describe("account helpers", () => {
  it("reads and sets the weekly report", async () => {
    const { client, calls } = clientWith((r) => json(200, { weeklyReport: r.method === "PUT" ? false : true }));
    const got = await getWeeklyReport(client);
    expect(got.ok && got.data.weeklyReport).toBe(true);
    const set = await setWeeklyReport(false, client);
    expect(set.ok && set.data.weeklyReport).toBe(false);
    expect(await calls[1]!.json()).toEqual({ weeklyReport: false });
  });

  it("patches only the fields given", async () => {
    const { client, calls } = clientWith(() => json(200, { id: "p1" }));
    await updateProfile("p1", { displayName: "Asha", preferredLanguage: "mr" }, client);
    expect(calls[0]!.method).toBe("PATCH");
    expect(await calls[0]!.json()).toEqual({ displayName: "Asha", preferredLanguage: "mr" });
  });

  it("returns the grace date, or the server's reason when children remain", async () => {
    const ok = clientWith(() => json(202, { graceUntil: "2026-12-13T10:00:00Z", subjectId: "a" }));
    const done = await deleteAccount(ok.client);
    expect(done.ok && done.data.graceUntil).toBe("2026-12-13T10:00:00Z");
    const no = clientWith(() => json(409, { type: "x", title: "Conflict", status: 409, code: "children_exist" }));
    const out = await deleteAccount(no.client);
    expect(!out.ok && out.problem.code).toBe("children_exist");
  });

  it("cleans names and words the grace date", () => {
    expect(cleanName("  Asha   Rao ")).toBe("Asha Rao");
    expect(cleanName("   ")).toBeNull();
    expect(cleanName("x".repeat(41))).toBeNull();
    expect(graceText("2026-12-13T10:00:00Z", "en-IN")).toMatch(/13 December 2026/);
  });
});
