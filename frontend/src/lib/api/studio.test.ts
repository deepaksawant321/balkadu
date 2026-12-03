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

import { emptyDraft, explainItem, practiceItems, promptOf, responseOf, submitAttempt, type ItemView } from "./studio";

describe("responseOf", () => {
  it("sends nothing until the learner has answered", () => {
    expect(responseOf({ type: "mcq", selected: null })).toBeNull();
    expect(responseOf({ type: "fill_blank", text: "  " })).toBeNull();
    expect(responseOf({ type: "flashcard", rating: null })).toBeNull();
    expect(responseOf({ type: "matching", pairs: { 0: 1 } }, 2)).toBeNull();
  });
  it("builds the shapes the API documents", () => {
    expect(responseOf({ type: "mcq", selected: 2 })).toEqual({ selectedIndex: 2 });
    expect(responseOf({ type: "fill_blank", text: " 3/4 " })).toEqual({ text: "3/4" });
    expect(responseOf({ type: "flashcard", rating: "good" })).toEqual({ rating: "good" });
    expect(responseOf({ type: "matching", pairs: { 0: 1, 1: 0 } }, 2)).toEqual({ pairs: [{ left: 0, right: 1 }, { left: 1, right: 0 }] });
  });
  it("starts every type with an empty draft", () => {
    expect(emptyDraft({ type: "mcq" })).toEqual({ type: "mcq", selected: null });
    expect(emptyDraft({ type: "matching" })).toEqual({ type: "matching", pairs: {} });
  });
});

describe("submitAttempt", () => {
  it("sends the idempotency key and the answer", async () => {
    const { client, calls } = clientWith(() => json(201, { attemptId: "a", itemId: "i", correct: true, finished: true }));
    const out = await submitAttempt({ sessionId: "s", itemId: "i", attemptNo: 1, response: { selectedIndex: 1 }, hintsUsed: 5 }, "key-12345678", client);
    expect(out.ok).toBe(true);
    expect(calls[0]!.headers.get("Idempotency-Key")).toBe("key-12345678");
    const body = await calls[0]!.json();
    expect(body).toMatchObject({ sessionId: "s", itemId: "i", attemptNo: 1, response: { selectedIndex: 1 }, hintsUsed: 2 });
    expect(typeof body.answeredAt).toBe("string");
  });
});

describe("items", () => {
  const item = (type: ItemView["type"], position: number, prompt: ItemView["prompt"] = {}) => ({ id: `i${position}`, type, position, difficulty: 2, prompt, hints: [], scored: true }) as ItemView;
  const journey = { items: [item("explain_back", 5), item("mcq", 2), item("fill_blank", 1)] } as unknown as JourneyView;
  it("puts practice in order and keeps explain-back for the Create step", () => {
    expect(practiceItems(journey).map((i) => i.position)).toEqual([1, 2]);
    expect(explainItem(journey)?.position).toBe(5);
  });
  it("reads prompts without trusting their shape", () => {
    expect(promptOf(item("mcq", 1, { stem: "Which?", options: ["a", 3, "b"] }))).toMatchObject({ stem: "Which?", options: ["a", "b"], left: [] });
  });
});

import { badgeName, completeSession, earnedFromPractice, masteryOf, outcomeOf } from "./studio";

describe("outcomeOf", () => {
  const done = session({ itemsScored: 4, itemsCorrect: 3, xpAwarded: 20, badges: ["first_journey"] });
  it("adds answer XP to the completion award and merges badges", () => {
    const out = outcomeOf(
      [{ xpAwarded: 5, badges: ["first_journey"] }, { xpAwarded: 5, badges: ["perfect_practice"], mastery: { skillId: "k", score: 61.5, state: "practising" } }, { xpAwarded: 0 }],
      done,
    );
    expect(out).toEqual({ xp: 30, badges: ["first_journey", "perfect_practice"], mastery: { skillId: "k", score: 61.5, state: "practising" }, scored: 4, correct: 3 });
  });
  it("copes with nothing earned", () => {
    expect(outcomeOf([], session({ itemsScored: 0, itemsCorrect: 0 }))).toMatchObject({ xp: 0, badges: [], mastery: null });
  });
  it("ignores a malformed mastery object", () => {
    expect(masteryOf({ score: 3 })).toBeNull();
    expect(masteryOf(null)).toBeNull();
  });
  it("names a badge from its code", () => {
    expect(badgeName("explain_it_pro")).toBe("Explain it pro");
  });
});

describe("completeSession", () => {
  it("patches the status to completed", async () => {
    const { client, calls } = clientWith(() => json(200, session({ status: "completed", xpAwarded: 20 })));
    const out = await completeSession("s1", client);
    expect(out.ok && out.data.xpAwarded).toBe(20);
    expect(await calls[0]!.json()).toEqual({ status: "completed" });
  });
});

describe("practice results feed the outcome", () => {
  it("counts XP carried on a practice result once it is mapped", () => {
    const practice = [{ xp: 5, badges: ["first_journey"], mastery: null }];
    const out = outcomeOf(practice.map(earnedFromPractice), session({ xpAwarded: 20 }));
    expect(out.xp).toBe(25);
  });
});

import { askFollowup, canAskFollowups, exchangeOf, exchangesOf, type FollowupList, type FollowupResult } from "./studio";

const fu = (over: object = {}) => ({ id: "f1", step: 2, question: "Why?", answer: "Because.", status: "answered", allowanceConsumed: true, createdAt: "2026-12-03T10:00:00Z", ...over });
const result = (followup: object, extra: object = {}) => ({ followup: fu(followup), message: null, helplines: null, usedToday: 1, limit: 5, ...extra }) as unknown as FollowupResult;

describe("follow-ups", () => {
  it("sends the one-based step and a trimmed question", async () => {
    const { client, calls } = clientWith(() => json(201, result({})));
    await askFollowup("s1", 1, "  Why is it bigger?  ", "ask", client);
    expect(await calls[0]!.json()).toEqual({ step: 2, mode: "ask", question: "Why is it bigger?" });
  });

  it("only offers the AI to 13 and over", () => {
    expect(["5-8", "9-12"].some(canAskFollowups)).toBe(false);
    expect(canAskFollowups("13-17") && canAskFollowups("18+")).toBe(true);
  });

  it("shows the AI's answer as an answer", () => {
    expect(exchangeOf(result({}))).toMatchObject({ kind: "answer", body: "Because.", question: "Why?" });
  });

  it("shows the server's fixed text when it would not answer", () => {
    const e = exchangeOf(result({ status: "redirected", answer: null }, { message: "That's a different topic." }));
    expect(e).toMatchObject({ kind: "notice", body: "That's a different topic." });
  });

  it("shows helplines and no question for a safety case", () => {
    const e = exchangeOf(result({ status: "safety_protocol", answer: null, question: "—" }, { message: "You matter.", helplines: [{ name: "Tele-MANAS", number: "14416" }] }));
    expect(e).toMatchObject({ kind: "safety", question: "", body: "You matter.", helplines: [{ name: "Tele-MANAS", number: "14416" }] });
  });

  it("restores only answered questions, oldest first", () => {
    const list = { followups: [fu({ id: "b", createdAt: "2026-12-03T11:00:00Z" }), fu({ id: "x", status: "blocked", answer: null }), fu({ id: "a" })], usedToday: 2, limit: 5 } as unknown as FollowupList;
    expect(exchangesOf(list).map((e) => e.id)).toEqual(["a", "b"]);
  });
});
