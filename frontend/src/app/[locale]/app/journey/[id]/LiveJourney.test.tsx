import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, it, vi } from "vitest";

import { LiveJourney } from "./LiveJourney";

vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children, ...r }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...r}>
      {children}
    </a>
  ),
}));
vi.mock("@/components/shell/AppShell", () => ({ SkinRoot: ({ children }: { children: React.ReactNode }) => <div>{children}</div> }));
vi.mock("@/components/learning/LiveNext", () => ({ LiveNext: ({ journeyId }: { journeyId: string }) => <p>Suggestions after {journeyId}</p> }));

const session = { id: "s1", journeyId: "j1", currentStep: 4, itemsScored: 0, itemsCorrect: 0, xpAwarded: 20, badges: [], answered: [] };
const journey = { id: "j1", title: "REST API Basics", band: "18+", learningObjective: "x", steps: [], items: [] };
vi.mock("@/lib/api/studio", async (orig) => ({
  ...(await orig<typeof import("@/lib/api/studio")>()),
  getJourney: () => Promise.resolve({ ok: true, data: journey }),
  openSession: () => Promise.resolve({ ok: true, data: session }),
  completeSession: () => Promise.resolve({ ok: true, data: session }),
}));

afterEach(cleanup);

describe("LiveJourney", () => {
  it("goes from the results to step 7, what to learn next", async () => {
    window.scrollTo = vi.fn();
    render(<LiveJourney id="j1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Finish" }));
    fireEvent.click(await screen.findByRole("button", { name: /What's next/ }));
    screen.getByText("Step 7 of 7 · Recommend");
    screen.getByText("Suggestions after j1");
  });
});
