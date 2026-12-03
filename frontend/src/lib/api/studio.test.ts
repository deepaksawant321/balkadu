import { describe, expect, it, vi } from "vitest";

import { apiClient } from "./client";
import { cardsOf, openSession, saveStep, splitTerms, type JourneyView, type SessionOut } from "./studio";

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

const session = (over: Partial<SessionOut> = {}) => ({ id: "s1", journeyId: "j1", currentStep: 2, status: "in_progress", ...over }) as SessionOut;

describe("openSession", () => {
  it("resumes the open session for the same journey", async () => {
    const { client, calls } = clientWith(() => json(200, [session({ id: "other", journeyId: "j9" }), session()]));
    const out = await openSession("j1", client);
    expect(out.ok && out.data.id).toBe("s1");
    expect(calls).toHaveLength(1);
  });

  it("starts one when there is none", async () => {
    const { client, calls } = clientWith((req) => (req.method === "GET" ? json(200, []) : json(201, session({ id: "new", currentStep: 1 }))));
    const out = await openSession("j1", client);
    expect(out.ok && out.data.id).toBe("new");
    expect(await calls[1]!.json()).toEqual({ journeyId: "j1", origin: "catalogue" });
  });
});

describe("saveStep", () => {
  it("sends the one-based step", async () => {
    const { client, calls } = clientWith(() => json(200, session()));
    await saveStep("s1", 3, client);
    expect(calls[0]!.method).toBe("PATCH");
    expect(await calls[0]!.json()).toEqual({ currentStep: 3 });
  });
});

describe("cardsOf", () => {
  it("reads cards and skips malformed ones", () => {
    const step = { kind: "understand", cards: [{ heading: "A", body: "Body", keyTerms: [{ term: "x", definition: "y" }, { nope: 1 }] }, { heading: "", body: "z" }, {}] } as unknown as JourneyView["steps"][number];
    expect(cardsOf(step)).toEqual([{ heading: "A", body: "Body", example: null, keyTerms: [{ term: "x", definition: "y" }] }]);
    expect(cardsOf(undefined)).toEqual([]);
  });
});

describe("splitTerms", () => {
  const terms = [{ term: "fraction", definition: "part of a whole" }];
  it("marks the first mention of a term, ignoring case", () => {
    const out = splitTerms("A Fraction is a fraction.", terms);
    expect(out.map((p) => p.text).join("")).toBe("A Fraction is a fraction.");
    expect(out.filter((p) => p.term)).toHaveLength(1);
    expect(out.find((p) => p.term)?.text).toBe("Fraction");
  });
  it("leaves text alone when no term appears", () => {
    expect(splitTerms("Nothing here", terms)).toEqual([{ text: "Nothing here" }]);
  });
});
