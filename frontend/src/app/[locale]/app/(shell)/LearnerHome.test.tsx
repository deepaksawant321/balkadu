import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LearnerHome } from "./LearnerHome";

vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams() }));
vi.mock("@/i18n/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  Link: ({ href, children, ...r }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...r}>
      {children}
    </a>
  ),
}));
vi.mock("@/lib/api/auth", async (orig) => ({ ...(await orig<typeof import("@/lib/api/auth")>()), LIVE: true }));
vi.mock("@/lib/demo/store", () => ({
  XP_PER_LEVEL: 100,
  levelOf: () => ({ level: 1, into: 0 }),
  useDemo: () => ({ profile: { name: "", band: "18+" }, progress: {}, completed: [], hideGame: true, xp: 0, goalDone: 0 }),
}));

const base = { loading: false, error: null, name: "Deepak", band: "18+", firstRun: false, resume: { title: "Introduction to Limits", journeyId: "j1", sessionId: "s1", step: 0 }, recs: [] as unknown[], level: { level: 1, into: 0, of: 100 }, goal: { done: 1, target: 3 }, skills: [] };
const home = vi.fn();
vi.mock("@/lib/learner/useLearnerHome", () => ({ useLearnerHome: () => home() }));
const lesson = (id: string, title: string) => ({ id, title, subject: "", minutes: 5, source: "ai", bands: ["18+"] });
const items = vi.fn();
vi.mock("@/lib/learner/useCatalogue", () => ({ useCatalogue: () => ({ items: items(), subjects: [], loading: false, error: null }) }));

afterEach(() => {
  cleanup();
  home.mockReset();
  items.mockReset();
});

describe("LearnerHome, up next", () => {
  it("offers other ready lessons when there is no suggestion yet", () => {
    home.mockReturnValue(base);
    items.mockReturnValue([lesson("j1", "Introduction to Limits"), lesson("j2", "REST API Basics")]);
    render(<LearnerHome />);
    screen.getByText("Other lessons you can try");
    screen.getByText("REST API Basics");
    // The one being continued is already at the top, so it is not offered again.
    expect(screen.getAllByText("Introduction to Limits")).toHaveLength(1);
  });

  it("leaves the section out when there is nothing to show", () => {
    home.mockReturnValue(base);
    items.mockReturnValue([lesson("j1", "Introduction to Limits")]);
    render(<LearnerHome />);
    expect(screen.queryByText("Up next for you")).toBeNull();
  });

  it("shows the server's suggestions when there are some", () => {
    home.mockReturnValue({ ...base, recs: [{ type: "next", title: "Equivalent fractions", reason: "Because you're ready for it." }] });
    items.mockReturnValue([lesson("j2", "REST API Basics")]);
    render(<LearnerHome />);
    screen.getByText("Equivalent fractions");
    expect(screen.queryByText("Other lessons you can try")).toBeNull();
  });
});
