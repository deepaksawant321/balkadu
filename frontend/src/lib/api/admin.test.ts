import { describe, expect, it, vi } from "vitest";

import { acknowledgeCase, byUrgency, caseInbox, claimTask, closeCase, decideTask, dueText, humanize, isStaff, reviewQueue, type SafetyCase } from "./admin";
import { apiClient } from "./client";

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
function clientWith(handler: (req: Request) => Response) {
  const calls: Request[] = [];
  const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const req = input instanceof Request ? input : new Request(input, init);
    calls.push(req.clone());
    return handler(req);
  }) as unknown as typeof globalThis.fetch;
  return { client: apiClient({ baseUrl: "http://api.test", fetch }), calls };
}

describe("admin calls", () => {
  it("asks for a status, and a reason only when chosen", async () => {
    const { client, calls } = clientWith(() => json(200, { tasks: [], counts: {} }));
    await reviewQueue("open", null, client);
    await reviewQueue("approved", "popular", client);
    expect(new URL(calls[0]!.url).search).toBe("?status=open&limit=100");
    expect(new URL(calls[1]!.url).search).toBe("?status=approved&reason=popular&limit=100");
  });

  it("claims and decides; an empty note is sent as null", async () => {
    const { client, calls } = clientWith(() => json(200, { id: "t1" }));
    await claimTask("t1", client);
    await decideTask("t1", "approve", "  ", client);
    await decideTask("t1", "reject", " Wrong unit ", client);
    expect(new URL(calls[0]!.url).pathname).toBe("/api/v1/admin/review/tasks/t1/claim");
    expect(await calls[1]!.json()).toEqual({ decision: "approve", notes: null });
    expect(await calls[2]!.json()).toEqual({ decision: "reject", notes: "Wrong unit" });
  });

  it("lists, acknowledges and closes cases", async () => {
    const { client, calls } = clientWith(() => json(200, { cases: [], counts: {}, overdue: 0, id: "c1" }));
    await caseInbox(true, client);
    await acknowledgeCase("c1", client);
    await closeCase("c1", "no_issue", client);
    expect(new URL(calls[0]!.url).search).toBe("?closed=true&limit=100");
    expect(await calls[2]!.json()).toEqual({ resolution: "no_issue" });
  });

  it("returns the server's reason when someone else got there first", async () => {
    const { client } = clientWith(() => json(409, { type: "x", title: "Conflict", status: 409, code: "review_task_not_open" }));
    const out = await claimTask("t1", client);
    expect(!out.ok && out.problem.code).toBe("review_task_not_open");
  });
});

describe("admin helpers", () => {
  const now = new Date("2026-12-06T10:00:00Z").getTime();
  it("words a deadline", () => {
    expect(dueText("2026-12-06T10:30:00Z", now)).toBe("due in 30 min");
    expect(dueText("2026-12-06T08:00:00Z", now)).toBe("2 h overdue");
    expect(dueText("2026-12-08T10:00:00Z", now)).toBe("due in 2 d");
  });
  it("puts overdue, then P1, then the soonest first", () => {
    const c = (id: string, priority: SafetyCase["priority"], overdue: boolean, slaDueAt: string) => ({ id, priority, overdue, slaDueAt }) as SafetyCase;
    const sorted = [c("a", "P3", false, "2026-12-07T00:00:00Z"), c("b", "P1", false, "2026-12-08T00:00:00Z"), c("c", "P3", true, "2026-12-05T00:00:00Z"), c("d", "P1", false, "2026-12-07T00:00:00Z")].sort(byUrgency);
    expect(sorted.map((x) => x.id)).toEqual(["c", "d", "b", "a"]);
  });
  it("humanizes codes and checks staff", () => {
    expect(humanize("ai_low_confidence")).toBe("Ai low confidence");
    expect(isStaff({ account: { isStaff: true } })).toBe(true);
    expect(isStaff({ account: null })).toBe(false);
    expect(isStaff(null)).toBe(false);
  });
});
