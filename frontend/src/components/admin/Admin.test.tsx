import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CaseInboxPanel } from "./CaseInboxPanel";
import { ReviewQueuePanel } from "./ReviewQueuePanel";

const queue = vi.fn();
const claim = vi.fn();
const decide = vi.fn();
const inbox = vi.fn();
const journey = vi.fn();
const ack = vi.fn();
const close = vi.fn();
vi.mock("@/lib/api/admin", async (orig) => ({
  ...(await orig<typeof import("@/lib/api/admin")>()),
  reviewQueue: (...a: unknown[]) => queue(...a),
  claimTask: (...a: unknown[]) => claim(...a),
  decideTask: (...a: unknown[]) => decide(...a),
  caseInbox: (...a: unknown[]) => inbox(...a),
  acknowledgeCase: (...a: unknown[]) => ack(...a),
  closeCase: (...a: unknown[]) => close(...a),
  getJourneyForReview: (...a: unknown[]) => journey(...a),
}));

afterEach(() => {
  cleanup();
  [queue, claim, decide, inbox, ack, close, journey].forEach((m) => m.mockReset());
});

const task = (over: object = {}) => ({ id: "t1", title: "Adding fractions", band: "9-12", language: "en", journeyId: "j1", journeyVersion: 2, source: "ai_generated", confidence: 0.82, reason: "low_confidence", priority: 2, status: "open", assignedTo: null, createdAt: "2026-12-05T00:00:00Z", decisionNotes: null, ...over });
const q = (tasks: object[]) => ({ ok: true, data: { tasks, counts: { low_confidence: tasks.length } } });
const problem = (code: string, detail: string) => ({ ok: false, problem: { type: "x", title: "t", status: 409, code, detail } });

describe("ReviewQueuePanel", () => {
  it("claims a task and then shows it ready to decide", async () => {
    queue.mockResolvedValueOnce(q([task()])).mockResolvedValue(q([task({ status: "in_progress" })]));
    claim.mockResolvedValue({ ok: true, data: task({ status: "in_progress" }) });
    render(<ReviewQueuePanel />);
    await screen.findByText("Adding fractions");
    screen.getByText(/confidence 82%/);
    fireEvent.click(screen.getByRole("button", { name: "Claim" }));
    await screen.findByRole("button", { name: "Approve" });
    expect(claim).toHaveBeenCalledWith("t1");
  });

  it("will not reject without a note, and sends the note when there is one", async () => {
    queue.mockResolvedValue(q([task({ status: "in_progress" })]));
    decide.mockResolvedValue({ ok: true, data: task({ status: "rejected" }) });
    render(<ReviewQueuePanel />);
    fireEvent.click(await screen.findByRole("button", { name: "Reject" }));
    await screen.findByText("Say what is wrong, so the author can fix it.");
    expect(decide).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText(/Note for the author/), { target: { value: "Wrong unit in step 3" } });
    fireEvent.click(screen.getByRole("button", { name: "Reject" }));
    await waitFor(() => expect(decide).toHaveBeenCalledWith("t1", "reject", "Wrong unit in step 3"));
  });

  it("shows why a claim failed when someone else got there first", async () => {
    queue.mockResolvedValue(q([task()]));
    claim.mockResolvedValue(problem("review_task_not_open", "Someone already picked this up, or it is decided."));
    render(<ReviewQueuePanel />);
    fireEvent.click(await screen.findByRole("button", { name: "Claim" }));
    await screen.findByText("Someone already picked this up, or it is decided.");
  });

  it("filters by reason", async () => {
    queue.mockResolvedValue(q([task()]));
    render(<ReviewQueuePanel />);
    fireEvent.click(await screen.findByRole("button", { name: /Low confidence · 1/ }));
    await waitFor(() => expect(queue).toHaveBeenLastCalledWith("open", "low_confidence"));
  });
});

const kase = (over: object = {}) => ({ id: "c1", category: "self_harm", source: "followup", priority: "P1", status: "open", overdue: false, slaDueAt: "2099-01-01T00:00:00Z", description: "A learner asked for help.", openedAt: "2026-12-05T00:00:00Z", acknowledgedAt: null, assignedTo: null, closedAt: null, resolution: null, targetId: null, targetType: null, ...over });
const inb = (cases: object[], overdue = 0) => ({ ok: true, data: { cases, counts: {}, overdue } });

describe("CaseInboxPanel", () => {
  it("lists the most urgent first and warns about overdue ones", async () => {
    inbox.mockResolvedValue(inb([kase({ id: "a", category: "other_thing", priority: "P3" }), kase({ id: "b", category: "self_harm", overdue: true, slaDueAt: "2020-01-01T00:00:00Z" })], 1));
    render(<CaseInboxPanel />);
    await screen.findByText("1 overdue");
    const heads = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(heads).toEqual(["Self harm", "Other thing"]);
  });

  it("acknowledges, then closes with the chosen resolution", async () => {
    inbox.mockResolvedValueOnce(inb([kase()])).mockResolvedValue(inb([kase({ status: "acknowledged" })]));
    ack.mockResolvedValue({ ok: true, data: kase({ status: "acknowledged" }) });
    close.mockResolvedValue({ ok: true, data: kase({ status: "closed" }) });
    render(<CaseInboxPanel />);
    fireEvent.click(await screen.findByRole("button", { name: "Acknowledge" }));
    await screen.findByRole("button", { name: "Close case" });
    fireEvent.change(screen.getByLabelText("What was done"), { target: { value: "parent_contacted" } });
    fireEvent.click(screen.getByRole("button", { name: "Close case" }));
    await waitFor(() => expect(close).toHaveBeenCalledWith("c1", "parent_contacted"));
    expect(ack).toHaveBeenCalledWith("c1");
  });

  it("shows closed cases when asked", async () => {
    inbox.mockResolvedValue(inb([]));
    render(<CaseInboxPanel />);
    fireEvent.click(await screen.findByRole("button", { name: "Closed" }));
    await waitFor(() => expect(inbox).toHaveBeenLastCalledWith(true));
  });
});

describe("reading the journey before deciding", () => {
  const content = {
    learningObjective: "Add fractions", hook: "Pizza!", estimatedMinutes: 10, recap: "Same denominator first.",
    cards: [{ heading: "Common denominators", body: "Make the bottoms match.", example: "1/2 = 2/4", keyTerms: [{ term: "denominator", definition: "bottom number" }] }],
    items: [{ type: "mcq", stem: "1/2 + 1/4?", options: ["3/4", "2/6"], correctIndex: 1, difficulty: 2, explanation: "" }],
    createPrompt: { type: "explain_back", question: "Explain it.", exemplarAnswer: "Match the bottoms.", rubricKeyIdeas: ["common denominator"], difficulty: 2 },
    visuals: [{ notice: ["Two bars"], spec: { template: "nope" } }],
  };

  it("shows cards, answers, warnings and the model answer", async () => {
    queue.mockResolvedValue(q([task()]));
    journey.mockResolvedValue({ ok: true, data: { id: "j1", currentVersion: 2, difficulty: 2, latestContent: content } });
    render(<ReviewQueuePanel />);
    fireEvent.click(await screen.findByRole("button", { name: "Read the journey" }));
    await screen.findByText("Common denominators");
    expect(journey).toHaveBeenCalledWith("j1");
    screen.getByText("Right answer:");
    screen.getByText(/Match the bottoms\./);
    screen.getByText("⚠ No explanation.");
    screen.getByText(/can't be drawn/);
    screen.getByText("common denominator");
    fireEvent.click(screen.getByRole("button", { name: "Hide the journey" }));
    expect(screen.queryByText("Common denominators")).toBeNull();
  });

  it("shows the server's reason when the journey can't be read", async () => {
    queue.mockResolvedValue(q([task()]));
    journey.mockResolvedValue(problem("journey_not_found", "Journey not found."));
    render(<ReviewQueuePanel />);
    fireEvent.click(await screen.findByRole("button", { name: "Read the journey" }));
    await screen.findByText("Journey not found.");
  });
});
