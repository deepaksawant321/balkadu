import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LiveNext } from "./LiveNext";

vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children, ...r }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...r}>
      {children}
    </a>
  ),
}));

const me = vi.fn();
const recs = vi.fn();
const catalogue = vi.fn();
vi.mock("@/lib/api/learner", async (orig) => ({
  ...(await orig<typeof import("@/lib/api/learner")>()),
  getMe: () => me(),
  getRecommendations: (...a: unknown[]) => recs(...a),
  listCatalogue: () => catalogue(),
}));

const ok = <T,>(data: T) => ({ ok: true, data });
const lesson = (id: string, title: string) => ({ id, title, estimatedMinutes: 5, aiLabel: "ai", band: "18+" });
const signedIn = () => me.mockResolvedValue(ok({ activeProfileId: "p1" }));

afterEach(() => {
  cleanup();
  me.mockReset();
  recs.mockReset();
  catalogue.mockReset();
});

describe("LiveNext", () => {
  it("shows the server's suggestions with the reason for each", async () => {
    signedIn();
    recs.mockResolvedValue(ok({ recommendations: [{ type: "next", priority: 55, reasonCode: "next_skill", params: { skill: "Equivalent fractions" } }] }));
    render(<LiveNext journeyId="j1" />);
    await screen.findByText("Equivalent fractions");
    screen.getByText("Because you're ready for Equivalent fractions.");
    expect(recs).toHaveBeenCalledWith("p1");
    expect(catalogue).not.toHaveBeenCalled();
  });

  it("offers other ready lessons, not this one, when there is no suggestion yet", async () => {
    signedIn();
    recs.mockResolvedValue(ok({ recommendations: [] }));
    catalogue.mockResolvedValue(ok([lesson("j1", "The one just done"), lesson("j2", "Introduction to Limits")]));
    render(<LiveNext journeyId="j1" />);
    await screen.findByText("Introduction to Limits");
    screen.getByText("Other lessons you can try");
    expect(screen.queryByText("The one just done")).toBeNull();
  });

  it("sends the learner to Learn when there is nothing else", async () => {
    signedIn();
    recs.mockResolvedValue(ok({ recommendations: [] }));
    catalogue.mockResolvedValue(ok([lesson("j1", "The one just done")]));
    render(<LiveNext journeyId="j1" />);
    await screen.findByText(/Nothing to suggest yet/);
    expect(screen.getByRole("link", { name: "Choose a topic" }).getAttribute("href")).toBe("/app/learn");
  });

  it("says so when suggestions can't be loaded", async () => {
    signedIn();
    recs.mockResolvedValue({ ok: false, problem: { type: "x", title: "t", status: 500, code: "x", detail: "Words for you." } });
    render(<LiveNext journeyId="j1" />);
    await screen.findByRole("alert");
    screen.getByRole("link", { name: "Choose a topic" });
  });
});
