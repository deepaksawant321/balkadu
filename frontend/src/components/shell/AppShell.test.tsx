import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import ProfilesPage from "@/app/[locale]/profiles/page";
import { DemoProvider } from "@/lib/demo/store";

import { AppShell } from "./AppShell";

const mode = vi.hoisted(() => ({ live: true }));
const signOut = vi.fn();
const me = vi.fn();
const profile = vi.fn();
const push = vi.fn();

vi.mock("next-intl", () => ({ useTranslations: () => (key: string) => key }));
vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children, ...rest }: React.ComponentProps<"a">) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
  usePathname: () => "/app",
  useRouter: () => ({ push }),
}));
vi.mock("@/lib/api/auth", async (orig) => ({
  ...(await orig<typeof import("@/lib/api/auth")>()),
  get LIVE() {
    return mode.live;
  },
  signOut: () => signOut(),
}));
vi.mock("@/lib/api/learner", () => ({ getMe: () => me(), getProfile: (...a: unknown[]) => profile(...a) }));

afterEach(() => {
  cleanup();
  mode.live = true;
  [signOut, me, profile, push].forEach((m) => m.mockReset());
});

const signedInAs = (displayName: string, band: string) => {
  me.mockResolvedValue({ ok: true, data: { kind: "account", activeProfileId: "p1", learnerProfileId: null } });
  profile.mockResolvedValue({ ok: true, data: { id: "p1", displayName, band } });
};
const refused = { ok: false, problem: { type: "x", title: "t", status: 500, code: "server_error", detail: "Try again." } };

const shell = () =>
  render(
    <DemoProvider>
      <AppShell>page</AppShell>
    </DemoProvider>,
  );
const openMenu = (name: string) => fireEvent.click(screen.getByRole("button", { name: `Profile: ${name}` }));

describe("AppShell in live mode", () => {
  it("shows the signed-in learner, not a demo profile or a made-up allowance", async () => {
    signedInAs("Deepak", "18+");
    shell();
    await screen.findByRole("button", { name: "Profile: Deepak" });
    openMenu("Deepak");
    expect(screen.getByText("Deepak")).toBeTruthy();
    expect(screen.queryByText("Priya")).toBeNull();
    expect(screen.queryByText(/questions left/)).toBeNull();
  });

  it("ends the server session on Sign out, then leaves", async () => {
    signedInAs("Deepak", "18+");
    signOut.mockResolvedValue({ ok: true, data: true });
    shell();
    await screen.findByRole("button", { name: "Profile: Deepak" });
    openMenu("Deepak");
    fireEvent.click(screen.getByRole("menuitem", { name: "signOut" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/"));
    expect(signOut).toHaveBeenCalledTimes(1);
  });

  it("stays and says why when the server did not sign out", async () => {
    signedInAs("Deepak", "18+");
    signOut.mockResolvedValue(refused);
    shell();
    await screen.findByRole("button", { name: "Profile: Deepak" });
    openMenu("Deepak");
    fireEvent.click(screen.getByRole("menuitem", { name: "signOut" }));
    await screen.findByRole("alert");
    expect(push).not.toHaveBeenCalled();
  });

  it("ends the server session from the profiles page too", async () => {
    signOut.mockResolvedValue({ ok: true, data: true });
    render(
      <DemoProvider>
        <ProfilesPage />
      </DemoProvider>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/"));
    expect(signOut).toHaveBeenCalledTimes(1);
  });
});

describe("AppShell in demo mode", () => {
  it("keeps the demo profile and allowance, and never calls the API", async () => {
    mode.live = false;
    shell();
    expect(screen.getByText(/questions left/)).toBeTruthy();
    openMenu("Priya");
    fireEvent.click(screen.getByRole("menuitem", { name: "signOut" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/"));
    expect(signOut).not.toHaveBeenCalled();
    expect(me).not.toHaveBeenCalled();
  });
});
