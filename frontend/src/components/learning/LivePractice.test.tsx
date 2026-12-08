import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { pendingCount } from "@/lib/offline/answers";
import { LivePractice } from "./LivePractice";
import type { ItemView } from "@/lib/api/studio";

const submit = vi.fn();
const report = vi.fn();
const me = vi.fn(async () => ({ ok: true, data: { activeProfileId: "kid-a" } }));
vi.mock("@/lib/api/learner", async (orig) => ({ ...(await orig<typeof import("@/lib/api/learner")>()), getMe: () => me() }));
vi.mock("@/lib/api/studio", async (orig) => ({ ...(await orig<typeof import("@/lib/api/studio")>()), submitAttempt: (...a: unknown[]) => submit(...a), reportItem: (...a: unknown[]) => report(...a) }));

afterEach(() => {
  localStorage.clear();
  cleanup();
  submit.mockReset();
  report.mockReset();
});

const mcq: ItemView = { id: "i1", position: 1, type: "mcq", difficulty: 2, scored: true, hints: ["Think about the bigger piece."], prompt: { stem: "Which is bigger?", options: ["1/3", "1/4"] } };
const result = (over: object) => ({ ok: true, data: { attemptId: "a", itemId: "i1", attemptNo: 1, correct: false, finished: false, triesLeft: 1, reveal: false, correctAnswer: null, explanation: null, practiceOnly: false, grading: null, xpAwarded: 0, badges: [], mastery: null, ...over } });

describe("LivePractice", () => {
  it("keeps Check off until an answer is chosen, then sends it", async () => {
    submit.mockResolvedValue(result({ correct: true, finished: true, explanation: "Fewer pieces means bigger ones.", xpAwarded: 5 }));
    const done = vi.fn();
    render(<LivePractice sessionId="s1" items={[mcq]} onDone={done} />);
    const check = screen.getByRole("button", { name: "Check" }) as HTMLButtonElement;
    expect(check.disabled).toBe(true);
    fireEvent.click(screen.getByRole("radio", { name: /1\/3/ }));
    fireEvent.click(check);
    await screen.findByText("Correct!");
    expect(submit.mock.calls[0]![0]).toMatchObject({ sessionId: "s1", itemId: "i1", attemptNo: 1, response: { selectedIndex: 0 } });
    fireEvent.click(screen.getByRole("button", { name: "Finish practice" }));
    expect(done).toHaveBeenCalledWith([{ itemId: "i1", correct: true, scored: true, xp: 5, badges: [], mastery: null }]);
  });

  it("offers a second try after a wrong answer, as attempt 2", async () => {
    submit.mockResolvedValueOnce(result({})).mockResolvedValueOnce(result({ attemptNo: 2, correct: true, finished: true }));
    render(<LivePractice sessionId="s1" items={[mcq]} onDone={vi.fn()} />);
    fireEvent.click(screen.getByRole("radio", { name: /1\/4/ }));
    fireEvent.click(screen.getByRole("button", { name: "Check" }));
    fireEvent.click(await screen.findByRole("button", { name: "Try again" }));
    fireEvent.click(screen.getByRole("radio", { name: /1\/3/ }));
    fireEvent.click(screen.getByRole("button", { name: "Check" }));
    await waitFor(() => expect(submit).toHaveBeenCalledTimes(2));
    expect(submit.mock.calls[1]![0]).toMatchObject({ attemptNo: 2 });
  });

  it("counts a hint and shows the server's error without losing the answer", async () => {
    submit.mockResolvedValue({ ok: false, problem: { type: "x", title: "t", status: 429, code: "login_rate_limited" } });
    render(<LivePractice sessionId="s1" items={[mcq]} onDone={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: /Hint/ }));
    screen.getByText("Think about the bigger piece.");
    fireEvent.click(screen.getByRole("radio", { name: /1\/3/ }));
    fireEvent.click(screen.getByRole("button", { name: "Check" }));
    await screen.findByRole("alert");
    expect(submit.mock.calls[0]![0]).toMatchObject({ hintsUsed: 1 });
    expect((screen.getByRole("button", { name: "Check" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("lets the learner say an answer looks wrong, once, with no typing", async () => {
    submit.mockResolvedValue(result({ correct: false, finished: true, reveal: true, explanation: "It is 1/3." }));
    report.mockResolvedValue({ ok: true, data: { caseId: "c1" } });
    render(<LivePractice sessionId="s1" items={[mcq]} onDone={vi.fn()} />);
    expect(screen.queryByText(/I think this answer is wrong/)).toBeNull();
    fireEvent.click(screen.getByRole("radio", { name: /1\/4/ }));
    fireEvent.click(screen.getByRole("button", { name: "Check" }));
    fireEvent.click(await screen.findByText(/I think this answer is wrong/));
    await screen.findByText(/We'll check this question/);
    expect(report).toHaveBeenCalledWith("i1", "s1");
    expect(screen.queryByText(/I think this answer is wrong/)).toBeNull();
  });

  it("keeps an answer given offline, lets the learner carry on, and does not count it as scored", async () => {
    submit.mockResolvedValue({ ok: false, problem: { type: "about:blank", title: "Network error", status: 0, code: "network_error", detail: "x" } });
    const done = vi.fn();
    render(<LivePractice sessionId="s1" items={[mcq]} onDone={done} />);
    fireEvent.click(screen.getByRole("radio", { name: /1\/4/ }));
    fireEvent.click(screen.getByRole("button", { name: "Check" }));
    await screen.findByText("Saved on this device.");
    expect(pendingCount()).toBe(1);
    // It remembers who gave the answer, so it is only sent for them.
    expect(JSON.parse(localStorage.getItem("balkadu.pendingAnswers.v1")!)[0].profileId).toBe("kid-a");
    expect(screen.queryByRole("alert")).toBeNull();
    expect((screen.getByRole("radio", { name: /1\/4/ }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Finish practice" }));
    expect(done).toHaveBeenCalledWith([{ itemId: "i1", correct: false, scored: false, xp: 0, badges: [], mastery: null }]);
  });

  it("does not keep an answer the server refused, and shows why", async () => {
    submit.mockResolvedValue({ ok: false, problem: { type: "x", title: "t", status: 422, code: "unexpected_error", detail: "No." } });
    render(<LivePractice sessionId="s1" items={[mcq]} onDone={vi.fn()} />);
    fireEvent.click(screen.getByRole("radio", { name: /1\/4/ }));
    fireEvent.click(screen.getByRole("button", { name: "Check" }));
    await screen.findByRole("alert");
    expect(pendingCount()).toBe(0);
  });
});

describe("LivePractice on a resumed lesson", () => {
  const second: ItemView = { ...mcq, id: "i2", position: 2, prompt: { stem: "Which is smaller?", options: ["1/3", "1/4"] } };
  const answered = (over: object) => ({ itemId: "i1", attempts: 1, finished: true, correct: true, ...over });
  const choose = () => {
    fireEvent.click(screen.getByRole("radio", { name: /1\/3/ }));
    fireEvent.click(screen.getByRole("button", { name: "Check" }));
  };

  it("starts at the first question still open", () => {
    render(<LivePractice sessionId="s1" items={[mcq, second]} answered={[answered({})]} onDone={vi.fn()} />);
    screen.getByText("Which is smaller?");
    screen.getByText("2 of 2");
  });

  it("sends the second try when the first one was wrong", async () => {
    submit.mockResolvedValue(result({ attemptNo: 2, correct: true, finished: true }));
    render(<LivePractice sessionId="s1" items={[mcq]} answered={[answered({ finished: false, correct: false })]} onDone={vi.fn()} />);
    choose();
    await waitFor(() => expect(submit).toHaveBeenCalled());
    expect(submit.mock.calls[0]![0]).toMatchObject({ itemId: "i1", attemptNo: 2 });
  });

  it("lets the learner carry on when every question is already answered", () => {
    const done = vi.fn();
    render(<LivePractice sessionId="s1" items={[mcq]} answered={[answered({})]} onDone={done} />);
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(done).toHaveBeenCalledWith([{ itemId: "i1", correct: true, scored: true, xp: 0, badges: [], mastery: null }]);
    expect(submit).not.toHaveBeenCalled();
  });
});
