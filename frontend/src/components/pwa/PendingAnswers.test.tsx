import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { queueAnswer } from "@/lib/offline/answers";

const submit = vi.fn();
const me = vi.fn();
vi.mock("@/lib/api/auth", async (orig) => ({ ...(await orig<typeof import("@/lib/api/auth")>()), LIVE: true }));
vi.mock("@/lib/api/learner", async (orig) => ({ ...(await orig<typeof import("@/lib/api/learner")>()), getMe: (...a: unknown[]) => me(...a) }));
vi.mock("@/lib/api/studio", async (orig) => ({ ...(await orig<typeof import("@/lib/api/studio")>()), submitAttempt: (...a: unknown[]) => submit(...a) }));

import { PendingAnswers } from "./PendingAnswers";

const kept = (n: number) => ({ key: `k${n}`, sessionId: "s1", itemId: `i${n}`, attemptNo: 1 as const, response: { selectedIndex: 1 }, hintsUsed: 1, timeMs: 900, answeredAt: new Date(Date.now() - 60_000).toISOString() });
const setOnline = (v: boolean) => Object.defineProperty(navigator, "onLine", { value: v, configurable: true });

beforeEach(() => {
  localStorage.clear();
  me.mockResolvedValue({ ok: true, data: { activeProfileId: "kid-a" } });
});
afterEach(() => {
  cleanup();
  submit.mockReset();
  me.mockReset();
  setOnline(true);
});

describe("PendingAnswers", () => {
  it("shows nothing when nothing is waiting", () => {
    const { container } = render(<PendingAnswers />);
    expect(container.textContent).toBe("");
  });

  it("waits quietly while offline", () => {
    setOnline(false);
    queueAnswer(kept(1));
    render(<PendingAnswers />);
    screen.getByText(/1 saved answer on this device will be checked when you're back online/);
    expect(submit).not.toHaveBeenCalled();
  });

  it("sends kept answers when online, as given, and says they were checked", async () => {
    queueAnswer(kept(1));
    queueAnswer(kept(2));
    submit.mockResolvedValue({ ok: true, data: { xpAwarded: 4, badges: [] } });
    render(<PendingAnswers />);
    await screen.findByText(/Your saved answers were checked: \+8 XP/);
    expect(submit).toHaveBeenCalledTimes(2);
    expect(submit.mock.calls[0]![0]).toMatchObject({ sessionId: "s1", itemId: "i1", hintsUsed: 1, answeredAt: expect.any(String) });
    expect(submit.mock.calls[0]![1]).toBe("k1");
    fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    await waitFor(() => expect(screen.queryByRole("status")).toBeNull());
  });

  it("keeps the answers and offers Send now when the server is not reachable", async () => {
    queueAnswer(kept(1));
    submit.mockResolvedValue({ ok: false, problem: { type: "x", title: "t", status: 0, code: "network_error", detail: "d" } });
    render(<PendingAnswers />);
    await waitFor(() => expect(submit).toHaveBeenCalled());
    screen.getByText(/1 saved answer on this device are being sent/);
    screen.getByRole("button", { name: "Send now" });
  });

  it("leaves another learner's answers alone and says who they wait for", async () => {
    queueAnswer({ ...kept(1), profileId: "kid-b" });
    render(<PendingAnswers />);
    await screen.findByText(/wait for the learner who gave it to sign in/);
    expect(submit).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Send now" })).toBeNull();
  });

  it("waits when it can't tell who is signed in", async () => {
    me.mockResolvedValue({ ok: false, problem: { type: "x", title: "t", status: 401, code: "unauthenticated", detail: "d" } });
    queueAnswer({ ...kept(1), profileId: "kid-a" });
    render(<PendingAnswers />);
    await waitFor(() => expect(me).toHaveBeenCalled());
    expect(submit).not.toHaveBeenCalled();
    screen.getByText(/1 saved answer on this device are being sent/);
  });
});
