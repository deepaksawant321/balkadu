import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import ProfilesPage from "./page";

const push = vi.fn();
vi.mock("@/i18n/navigation", () => ({
  useRouter: () => ({ push }),
  Link: ({ href, children, ...r }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...r}>
      {children}
    </a>
  ),
}));
const choose = vi.fn();
vi.mock("@/lib/api/auth", async (orig) => ({ ...(await orig<typeof import("@/lib/api/auth")>()), LIVE: true, chooseProfile: (...a: unknown[]) => choose(...a) }));
const list = vi.fn();
vi.mock("@/lib/api/parent", async (orig) => ({ ...(await orig<typeof import("@/lib/api/parent")>()), listProfiles: () => list() }));
vi.mock("@/lib/demo/store", () => ({ useDemo: () => ({ signIn: vi.fn(), signOut: vi.fn() }) }));

const profile = (over: object) => ({ id: "p1", kind: "self", displayName: "Deepak", band: "18+", status: "active", ...over });
const ok = (data: unknown) => ({ ok: true, data });

afterEach(() => {
  cleanup();
  push.mockReset();
  choose.mockReset();
  list.mockReset();
});

describe("Who's learning now, signed in for real", () => {
  it("lists this account's profiles, never the demo family", async () => {
    list.mockResolvedValue(ok([profile({}), profile({ id: "c1", kind: "child", displayName: "Anu", band: "9-12" }), profile({ id: "c2", kind: "child", displayName: "Gone", status: "pending_deletion" })]));
    render(<ProfilesPage />);
    await screen.findByText("Deepak (me)");
    screen.getByText("Anu");
    expect(screen.queryByText("Gone")).toBeNull();
    for (const demo of ["Priya (me)", "Aarav", "Meera", "Riya"]) expect(screen.queryByText(demo)).toBeNull();
  });

  it("makes your profile the active one before opening the app", async () => {
    list.mockResolvedValue(ok([profile({})]));
    choose.mockResolvedValue(ok(true));
    render(<ProfilesPage />);
    fireEvent.click(await screen.findByRole("button", { name: /Deepak/ }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/app"));
    expect(choose).toHaveBeenCalledWith("p1", false);
  });

  it("stays put and says why when the profile can't be opened", async () => {
    list.mockResolvedValue(ok([profile({})]));
    choose.mockResolvedValue({ ok: false, problem: { type: "x", title: "t", status: 403, code: "x", detail: "Words for you." } });
    render(<ProfilesPage />);
    fireEvent.click(await screen.findByRole("button", { name: /Deepak/ }));
    await screen.findByText("Words for you.");
    expect(push).not.toHaveBeenCalled();
  });

  it("does not start a child's session, which has no way back yet", async () => {
    list.mockResolvedValue(ok([profile({ id: "c1", kind: "child", displayName: "Anu", band: "9-12" })]));
    render(<ProfilesPage />);
    const card = await screen.findByRole("button", { name: /Anu/ });
    expect((card as HTMLButtonElement).disabled).toBe(true);
    screen.getByText("Child mode is coming soon");
  });
});
