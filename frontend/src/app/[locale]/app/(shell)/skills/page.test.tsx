import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import SkillsPage from "./page";

vi.mock("next-intl", () => ({ useLocale: () => "en" }));
vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children, ...r }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...r}>
      {children}
    </a>
  ),
}));
vi.mock("@/lib/api/auth", async (orig) => ({ ...(await orig<typeof import("@/lib/api/auth")>()), LIVE: true }));
vi.mock("@/lib/demo/store", () => ({ useDemo: () => ({ profile: { band: "18+" } }) }));
vi.mock("@/lib/learner/useLearnerData", () => ({ useSkills: () => ({ loading: false, error: null, data: { skills: [], subjects: [] } }) }));

afterEach(cleanup);

describe("My skills with nothing tracked yet", () => {
  it("says why once, without promising that answering questions fills it", () => {
    render(<SkillsPage />);
    screen.getByText(/A lesson shows up here when it matches a school skill/);
    expect(screen.queryByText("No skills in this state yet.")).toBeNull();
    expect(screen.queryByText(/once you answer a few questions/)).toBeNull();
  });
});
