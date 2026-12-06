import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LiveAccount } from "./LiveAccount";

const me = vi.fn();
const profile = vi.fn();
const weekly = vi.fn();
const setWeekly = vi.fn();
const update = vi.fn();
const del = vi.fn();
vi.mock("@/lib/api/learner", () => ({ getMe: () => me(), getProfile: (...a: unknown[]) => profile(...a) }));
vi.mock("@/lib/api/account", async (orig) => ({
  ...(await orig<typeof import("@/lib/api/account")>()),
  getWeeklyReport: () => weekly(),
  setWeeklyReport: (...a: unknown[]) => setWeekly(...a),
  updateProfile: (...a: unknown[]) => update(...a),
  deleteAccount: () => del(),
}));

afterEach(() => {
  cleanup();
  [me, profile, weekly, setWeekly, update, del].forEach((m) => m.mockReset());
});

const P = { id: "p1", displayName: "Asha", preferredLanguage: "en" };
const setup = (kind = "account") => {
  me.mockResolvedValue({ ok: true, data: { kind, activeProfileId: "p1" } });
  profile.mockResolvedValue({ ok: true, data: P });
  weekly.mockResolvedValue({ ok: true, data: { weeklyReport: true } });
};

describe("LiveAccount", () => {
  it("saves a changed name and a lesson language", async () => {
    setup();
    update.mockImplementation(async (_id, body) => ({ ok: true, data: { ...P, ...body } }));
    render(<LiveAccount />);
    const input = await screen.findByLabelText("Your name");
    expect((screen.getByRole("button", { name: "Save name" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(input, { target: { value: "  Asha  Rao " } });
    fireEvent.click(screen.getByRole("button", { name: "Save name" }));
    await waitFor(() => expect(update).toHaveBeenCalledWith("p1", { displayName: "Asha Rao" }));
    fireEvent.click(screen.getByRole("button", { name: "मराठी" }));
    await waitFor(() => expect(update).toHaveBeenCalledWith("p1", { preferredLanguage: "mr" }));
  });

  it("puts the weekly report back when saving it fails", async () => {
    setup();
    setWeekly.mockResolvedValue({ ok: false, problem: { type: "x", title: "t", status: 500, code: "server_error" } });
    render(<LiveAccount />);
    const sw = await screen.findByRole("switch");
    expect((sw as HTMLInputElement).checked).toBe(true);
    fireEvent.click(sw);
    await waitFor(() => expect(setWeekly).toHaveBeenCalledWith(false));
    await waitFor(() => expect((screen.getByRole("switch") as HTMLInputElement).checked).toBe(true));
  });

  it("asks before deleting, then shows the last day", async () => {
    setup();
    del.mockResolvedValue({ ok: true, data: { graceUntil: "2026-12-13T10:00:00Z", subjectId: "a" } });
    render(<LiveAccount />);
    fireEvent.click(await screen.findByRole("button", { name: "Delete my account" }));
    expect(del).not.toHaveBeenCalled();
    fireEvent.click(await screen.findByRole("button", { name: "Yes, delete my account" }));
    await screen.findByText(/13 December 2026/);
  });

  it("offers no account actions to a learner session", async () => {
    setup("learner");
    render(<LiveAccount />);
    await screen.findByLabelText("Your name");
    expect(screen.queryByRole("switch")).toBeNull();
    expect(screen.queryByRole("button", { name: "Delete my account" })).toBeNull();
    expect(weekly).not.toHaveBeenCalled();
  });
});
