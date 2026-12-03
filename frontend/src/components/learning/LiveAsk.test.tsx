import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LiveAsk } from "./LiveAsk";

const list = vi.fn();
const ask = vi.fn();
vi.mock("@/lib/api/studio", async (orig) => ({
  ...(await orig<typeof import("@/lib/api/studio")>()),
  listFollowups: (...a: unknown[]) => list(...a),
  askFollowup: (...a: unknown[]) => ask(...a),
}));

afterEach(() => {
  cleanup();
  list.mockReset();
  ask.mockReset();
});

const f = (over: object = {}) => ({ id: "f1", step: 2, question: "Why is 1/3 bigger?", answer: "Fewer pieces means each is larger.", status: "answered", allowanceConsumed: true, createdAt: "2026-12-03T10:00:00Z", ...over });
const ok = (followup: object, extra: object = {}) => ({ ok: true, data: { followup: f(followup), message: null, helplines: null, usedToday: 2, limit: 5, ...extra } });
const empty = (used = 1, limit = 5) => ({ ok: true, data: { followups: [], usedToday: used, limit } });

describe("LiveAsk", () => {
  it("shows what is left today and asks on the current step", async () => {
    list.mockResolvedValue(empty());
    ask.mockResolvedValue(ok({}));
    render(<LiveAsk sessionId="s1" step={1} />);
    await screen.findByText("4/5 left today");
    fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "Why is 1/3 bigger?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    await screen.findByText("Fewer pieces means each is larger.");
    expect(ask).toHaveBeenCalledWith("s1", 1, "Why is 1/3 bigger?", "ask");
    screen.getByText("3/5 left today");
    screen.getByText("Made with AI");
  });

  it("shows the server's fixed text when it does not answer, without the AI label", async () => {
    list.mockResolvedValue(empty());
    ask.mockResolvedValue(ok({ status: "redirected", answer: null, question: "Who won the IPL?" }, { message: "That's a different topic." }));
    render(<LiveAsk sessionId="s1" step={0} />);
    await screen.findByText("4/5 left today");
    fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "Who won the IPL?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    await screen.findByText("That's a different topic.");
    expect(screen.queryByText("Made with AI")).toBeNull();
  });

  it("shows helplines for a safety message and no question text", async () => {
    list.mockResolvedValue(empty());
    ask.mockResolvedValue(ok({ status: "safety_protocol", answer: null, question: "—" }, { message: "You matter. Please talk to someone.", helplines: [{ name: "Tele-MANAS", number: "14416" }] }));
    render(<LiveAsk sessionId="s1" step={2} />);
    await screen.findByText("4/5 left today");
    fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "something private" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    await screen.findByText("Tele-MANAS: 14416");
    expect(screen.queryByText(/Q:/)).toBeNull();
  });

  it("locks the box when the day's questions are used, and shows an API error kindly", async () => {
    list.mockResolvedValue(empty(5, 5));
    render(<LiveAsk sessionId="s1" step={0} />);
    await screen.findByText("0/5 left today");
    expect((screen.getByLabelText("Your question") as HTMLTextAreaElement).disabled).toBe(true);
    cleanup();

    list.mockResolvedValue(empty());
    ask.mockResolvedValue({ ok: false, problem: { type: "x", title: "t", status: 429, code: "followup_quota_reached" } });
    render(<LiveAsk sessionId="s1" step={0} />);
    await screen.findByText("4/5 left today");
    fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "One more?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    await waitFor(() => screen.getByRole("alert"));
    expect(screen.getByRole("alert").textContent).toMatch(/used today's questions/);
  });

  it("says so when the profile has questions turned off", async () => {
    list.mockResolvedValue(empty(0, 0));
    render(<LiveAsk sessionId="s1" step={0} />);
    await screen.findByText(/turned off for this profile/);
  });
});
