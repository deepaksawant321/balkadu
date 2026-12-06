import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { eventRows, returnRate } from "@/lib/api/admin";
import { AnalyticsPanel } from "./AnalyticsPanel";

const summary = vi.fn();
vi.mock("@/lib/api/admin", async (orig) => ({
  ...(await orig<typeof import("@/lib/api/admin")>()),
  analyticsSummary: (...a: unknown[]) => summary(...a),
}));
afterEach(() => {
  cleanup();
  summary.mockReset();
});

const data = (over: object = {}) => ({
  periodStart: "2026-11-30",
  periodEnd: "2026-12-06",
  activeLearners: 8,
  returningLearners: 3,
  totals: { journey_started: 5, practice_done: 12 },
  events: {
    journey_started: [
      { date: "2026-12-02", count: 2 },
      { date: "2026-12-01", count: 3 },
    ],
    practice_done: [{ date: "2026-12-01", count: 12 }],
  },
  ...over,
});

describe("analytics helpers", () => {
  it("works out the return rate and handles nobody active", () => {
    expect(returnRate({ activeLearners: 8, returningLearners: 3 })).toBe(38);
    expect(returnRate({ activeLearners: 0, returningLearners: 0 })).toBeNull();
  });
  it("orders events by total and days by date", () => {
    const rows = eventRows(data());
    expect(rows.map((r) => r.name)).toEqual(["practice_done", "journey_started"]);
    expect(rows[1]!.days.map((d) => d.date)).toEqual(["2026-12-01", "2026-12-02"]);
  });
});

describe("AnalyticsPanel", () => {
  it("shows the tiles and events, and reloads for another period", async () => {
    summary.mockResolvedValue({ ok: true, data: data() });
    render(<AnalyticsPanel />);
    await screen.findByText("Practice done");
    screen.getByText("38%");
    expect(summary).toHaveBeenCalledWith(7);
    fireEvent.click(screen.getByRole("button", { name: "Last 30 days" }));
    await waitFor(() => expect(summary).toHaveBeenCalledWith(30));
  });

  it("explains when this account may not see analytics", async () => {
    summary.mockResolvedValue({ ok: false, problem: { type: "x", title: "t", status: 403, code: "forbidden", detail: "Only a super admin can see this." } });
    render(<AnalyticsPanel />);
    await screen.findByRole("alert");
  });
});
