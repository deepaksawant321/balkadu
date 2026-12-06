import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { flushAnswers, MAX_PENDING, pendingCount, queueAnswer, type PendingAnswer } from "./answers";

const NOW = Date.parse("2026-12-06T12:00:00Z");
const answer = (n: number, over: Partial<PendingAnswer> = {}): PendingAnswer => ({
  key: `k${n}`,
  sessionId: "s1",
  itemId: `i${n}`,
  attemptNo: 1,
  response: { selectedIndex: 0 },
  hintsUsed: 0,
  timeMs: 1200,
  answeredAt: "2026-12-06T11:00:00Z",
  ...over,
});
const ok = (xp = 0, badges: string[] = []) => ({ ok: true as const, data: { xpAwarded: xp, badges } as never });
const refused = (status: number) => ({ ok: false as const, problem: { type: "x", title: "t", status, code: "c", detail: "d" } });

beforeEach(() => localStorage.clear());
afterEach(() => vi.restoreAllMocks());

describe("kept answers", () => {
  it("keeps an answer once even if it is kept twice", () => {
    expect(queueAnswer(answer(1))).toBe(true);
    expect(queueAnswer(answer(1))).toBe(true);
    expect(pendingCount()).toBe(1);
  });

  it("ignores stored junk instead of breaking", () => {
    localStorage.setItem("balkadu.pendingAnswers.v1", JSON.stringify([{ nope: true }, answer(1)]));
    expect(pendingCount()).toBe(1);
    localStorage.setItem("balkadu.pendingAnswers.v1", "not json");
    expect(pendingCount()).toBe(0);
  });

  it("refuses more than the limit", () => {
    for (let i = 0; i < MAX_PENDING; i++) queueAnswer(answer(i));
    expect(queueAnswer(answer(9999))).toBe(false);
  });

  it("says no when storage is unavailable", () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("full");
    });
    expect(queueAnswer(answer(1))).toBe(false);
  });
});

describe("sending kept answers", () => {
  it("sends oldest first with their own key and time, and totals the reward", async () => {
    queueAnswer(answer(1));
    queueAnswer(answer(2));
    const send = vi.fn().mockResolvedValueOnce(ok(5, ["first_try"])).mockResolvedValueOnce(ok(3, ["first_try", "streak"]));
    const r = await flushAnswers(send, NOW);
    expect(send.mock.calls.map((c) => c[0].key)).toEqual(["k1", "k2"]);
    expect(r).toEqual({ sent: 2, dropped: 0, left: 0, other: 0, xp: 8, badges: ["first_try", "streak"] });
    expect(pendingCount()).toBe(0);
  });

  it("stops at the first answer that should wait, and keeps it and the rest", async () => {
    queueAnswer(answer(1));
    queueAnswer(answer(2));
    queueAnswer(answer(3));
    const send = vi.fn().mockResolvedValueOnce(ok()).mockResolvedValueOnce(refused(0));
    const r = await flushAnswers(send, NOW);
    expect(r).toMatchObject({ sent: 1, dropped: 0, left: 2 });
    expect(send).toHaveBeenCalledTimes(2);
  });

  it.each([401, 408, 429, 503])("keeps everything when the server says %i", async (status) => {
    queueAnswer(answer(1));
    const r = await flushAnswers(vi.fn().mockResolvedValue(refused(status)), NOW);
    expect(r).toMatchObject({ sent: 0, dropped: 0, left: 1 });
  });

  it("lets go of an answer the server refused for good, and carries on", async () => {
    queueAnswer(answer(1));
    queueAnswer(answer(2));
    const send = vi.fn().mockResolvedValueOnce(refused(422)).mockResolvedValueOnce(ok(2));
    const r = await flushAnswers(send, NOW);
    expect(r).toMatchObject({ sent: 1, dropped: 1, left: 0, xp: 2 });
  });

  it("lets go of answers older than the server will take", async () => {
    queueAnswer(answer(1, { answeredAt: "2026-10-01T00:00:00Z" }));
    const send = vi.fn();
    const r = await flushAnswers(send, NOW);
    expect(send).not.toHaveBeenCalled();
    expect(r).toMatchObject({ dropped: 1, left: 0 });
  });

  it("does not lose an answer kept while a send is under way", async () => {
    queueAnswer(answer(1));
    const sent: string[] = [];
    const send = async (a: PendingAnswer) => {
      sent.push(a.key);
      queueAnswer(answer(2));
      return ok();
    };
    await flushAnswers(send, NOW);
    expect(sent).toEqual(["k1", "k2"]);
  });

  it("runs one pass at a time", async () => {
    queueAnswer(answer(1));
    let release!: () => void;
    const gate = new Promise<void>((res) => (release = res));
    const send = vi.fn(async () => {
      await gate;
      return ok();
    });
    const a = flushAnswers(send, NOW);
    const b = flushAnswers(send, NOW);
    release();
    await Promise.all([a, b]);
    expect(send).toHaveBeenCalledTimes(1);
  });

  it("sends only the active learner's answers and leaves the others waiting", async () => {
    queueAnswer(answer(1, { profileId: "kid-a" }));
    queueAnswer(answer(2, { profileId: "kid-b" }));
    queueAnswer(answer(3));
    const sent: string[] = [];
    const send = async (a: PendingAnswer) => {
      sent.push(a.key);
      return ok(1);
    };
    const r = await flushAnswers(send, NOW, "kid-b");
    expect(sent).toEqual(["k2", "k3"]);
    expect(r).toMatchObject({ sent: 2, other: 1, left: 1 });
    const later = await flushAnswers(send, NOW, "kid-a");
    expect(sent).toEqual(["k2", "k3", "k1"]);
    expect(later).toMatchObject({ sent: 1, other: 0, left: 0 });
  });

  it("still stops at a connection problem after skipping someone else's answer", async () => {
    queueAnswer(answer(1, { profileId: "kid-a" }));
    queueAnswer(answer(2, { profileId: "kid-b" }));
    queueAnswer(answer(3, { profileId: "kid-b" }));
    const send = vi.fn().mockResolvedValue(refused(0));
    const r = await flushAnswers(send, NOW, "kid-b");
    expect(send).toHaveBeenCalledTimes(1);
    expect(r).toMatchObject({ sent: 0, other: 1, left: 3 });
  });
});
