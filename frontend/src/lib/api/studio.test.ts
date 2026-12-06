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

import { parseSpec, picturesOf, reportItem, ticksOf } from "./studio";

describe("reportItem", () => {
  it("reports an item for the session, with no free text", async () => {
    const { client, calls } = clientWith(() => json(201, { caseId: "c1" }));
    const out = await reportItem("i1", "s1", client);
    expect(out.ok && out.data.caseId).toBe("c1");
    expect(new URL(calls[0]!.url).pathname).toBe("/api/v1/activities/items/i1/reports");
    expect(await calls[0]!.json()).toEqual({ sessionId: "s1" });
  });
});

describe("parseSpec", () => {
  it("accepts each approved template", () => {
    expect(parseSpec({ template: "number_line", min: 0, max: 1, step: 0.25, marks: [0.25], highlight: [0.25], caption: "c" })).toMatchObject({ template: "number_line" });
    expect(parseSpec({ template: "bar_model", bars: [{ label: "1/3", parts: 3, filled: 1 }], caption: "c" })).toMatchObject({ template: "bar_model" });
    expect(parseSpec({ template: "labelled_diagram", base: "plant", labels: ["Root"], caption: "c" })).toMatchObject({ base: "plant" });
    expect(parseSpec({ template: "flowchart", steps: ["a", "b"], caption: "c" })).toMatchObject({ template: "flowchart" });
    expect(parseSpec({ template: "timeline", events: [{ when: "1674", what: "Coronation" }, { when: "1680", what: "Passing" }], caption: "c" })).toMatchObject({ template: "timeline" });
    expect(parseSpec({ template: "comparison_table", columns: ["A", "B"], rows: [["1", "2"]], caption: "c" })).toMatchObject({ template: "comparison_table" });
  });

  it("refuses data that does not fit, rather than guessing", () => {
    expect(parseSpec(null)).toBeNull();
    expect(parseSpec({ template: "number_line", min: 5, max: 1, step: 1, caption: "" })).toBeNull();
    expect(parseSpec({ template: "number_line", min: 0, max: 1, step: 0, caption: "" })).toBeNull();
    expect(parseSpec({ template: "flowchart", steps: ["only one"], caption: "" })).toBeNull();
    expect(parseSpec({ template: "bar_model", bars: [{ label: 3 }], caption: "" })).toBeNull();
    expect(parseSpec({ template: "hologram" })).toBeNull();
  });

  it("keeps a bar's filled parts within its parts", () => {
    const spec = parseSpec({ template: "bar_model", bars: [{ label: "x", parts: 4, filled: 9 }], caption: "" });
    expect(spec && spec.template === "bar_model" && spec.bars[0]?.filled).toBe(4);
  });
});

describe("picturesOf / ticksOf", () => {
  it("keeps the notes of a picture that can't be drawn", () => {
    const step = { kind: "visualise", visuals: [{ spec: { template: "hologram" }, notice: ["Look here"] }] } as unknown as JourneyView["steps"][number];
    expect(picturesOf(step)).toEqual([{ picture: null, notice: ["Look here"] }]);
    expect(picturesOf(undefined)).toEqual([]);
  });
  it("spaces ticks evenly and caps them", () => {
    expect(ticksOf(0, 1, 0.25)).toEqual([0, 0.25, 0.5, 0.75, 1]);
    expect(ticksOf(0, 1000, 1).length).toBeLessThanOrEqual(40);
  });
});

import { getJob, isDone, isStopped, jobStatusText, requestJourney, topicStop } from "./studio";

describe("create a journey", () => {
  it("sends the trimmed topic and returns either answer", async () => {
    const { client, calls } = clientWith(() => json(202, { resolution: "generating", jobId: "j1", status: "queued", allowanceRemaining: 1 }));
    const out = await requestJourney("  how do plants drink water  ", client);
    expect(out.ok && out.data.resolution).toBe("generating");
    expect(await calls[0]!.json()).toEqual({ topic: "how do plants drink water" });
  });

  it("reads a job and knows when it is over", async () => {
    const { client, calls } = clientWith(() => json(200, { id: "j1", status: "completed", journeyId: "x", suggestions: [] }));
    const out = await getJob("j1", client);
    expect(out.ok && isDone(out.data)).toBe(true);
    expect(new URL(calls[0]!.url).pathname).toBe("/api/v1/studio/jobs/j1");
    expect(["failed", "blocked", "cancelled"].every((status) => isStopped({ status } as never))).toBe(true);
    expect(isStopped({ status: "stage1" })).toBe(false);
  });

  it("says something for each stage", () => {
    expect(jobStatusText("queued")).toMatch(/Understanding/);
    expect(jobStatusText("validating")).toMatch(/Checking/);
  });
});

describe("topicStop", () => {
  const problem = (code: string, extra: object = {}) => ({ type: "x", title: "t", status: 403, code, detail: "Words for the learner.", ...extra });
  it("shows helplines for a safety message", () => {
    expect(topicStop(problem("safety_support", { helplines: [{ name: "Tele-MANAS", number: "14416" }, { nope: 1 }] }))).toEqual({
      kind: "support", text: "Words for the learner.", helplines: [{ name: "Tele-MANAS", number: "14416" }], choices: [],
    });
  });
  it("offers choices when the topic is unclear or too big", () => {
    expect(topicStop(problem("clarify", { options: ["Mercury the planet", "Mercury the metal", 3] })).choices).toEqual(["Mercury the planet", "Mercury the metal"]);
    expect(topicStop(problem("too_broad", { suggestions: ["Newton's laws"] }))).toMatchObject({ kind: "choose", choices: ["Newton's laws"] });
  });
  it("treats a blocked topic as a plain stop and anything else as a message", () => {
    expect(topicStop(problem("topic_blocked")).kind).toBe("blocked");
    expect(topicStop(problem("generation_off"))).toMatchObject({ kind: "message", choices: [] });
  });
});
