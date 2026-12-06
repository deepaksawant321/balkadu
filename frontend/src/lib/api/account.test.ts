import { describe, expect, it, vi } from "vitest";

import { apiClient } from "./client";

import { cleanName, deleteAccount, exportData, exportFileName, getWeeklyReport, graceText, setWeeklyReport, updateProfile } from "./account";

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

  it("asks for the export of one profile and returns the file", async () => {
    const { client, calls } = clientWith(() => json(200, { export: { format: "balkadu.export.v1" } }));
    const r = await exportData("3f2a9c1d-0000-0000-0000-000000000000", client);
    expect(r.ok).toBe(true);
    expect(calls[0]!.method).toBe("GET");
    expect(new URL(calls[0]!.url).pathname).toBe("/api/v1/profiles/3f2a9c1d-0000-0000-0000-000000000000/export");
    if (r.ok) expect(await (r.data as Blob).text()).toContain("balkadu.export.v1");
  });

  it("shows the server's reason when the export is refused", async () => {
    const { client } = clientWith(() => json(403, { type: "x", title: "No", status: 403, code: "child_mode" }));
    expect((await exportData("a", client)).ok).toBe(false);
  });

  it("names the file after the profile and the day", () => {
    expect(exportFileName("3f2a9c1d-aaaa", new Date("2026-12-06T10:00:00Z"))).toBe("balkadu-data-3f2a9c1d-2026-12-06.json");
  });
});
