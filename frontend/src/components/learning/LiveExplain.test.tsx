import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LiveExplain } from "./LiveExplain";
import type { ItemView } from "@/lib/api/studio";

const submit = vi.fn();
vi.mock("@/lib/api/studio", async (orig) => ({ ...(await orig<typeof import("@/lib/api/studio")>()), submitAttempt: (...a: unknown[]) => submit(...a) }));

afterEach(() => {
  cleanup();
  submit.mockReset();
});

const item: ItemView = { id: "e1", position: 6, type: "explain_back", difficulty: 2, scored: true, hints: [], prompt: { question: "Explain photosynthesis." } };
const graded = { ok: true, data: { attemptId: "a", itemId: "e1", attemptNo: 1, correct: null, finished: true, triesLeft: 0, reveal: false, correctAnswer: null, explanation: null, practiceOnly: false, xpAwarded: 10, badges: [], mastery: null, grading: { score: 2, counted: true, label: "graded", strengths: "You named the sunlight.", improvement: "Mention chlorophyll." } } };

describe("LiveExplain", () => {
  it("needs a real attempt before it will send", () => {
    render(<LiveExplain sessionId="s1" item={item} onDone={vi.fn()} />);
    const button = screen.getByRole("button", { name: /Submit/ }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Your explanation"), { target: { value: "Plants use sunlight to make food." } });
    expect(button.disabled).toBe(false);
  });

  it("sends the text once, shows the server's feedback and passes the result on", async () => {
    submit.mockResolvedValue(graded);
    const done = vi.fn();
    render(<LiveExplain sessionId="s1" item={item} onDone={done} />);
    fireEvent.change(screen.getByLabelText("Your explanation"), { target: { value: "Plants use sunlight to make food." } });
    fireEvent.click(screen.getByRole("button", { name: /Submit/ }));
    await screen.findByText("You named the sunlight.");
    screen.getByText("Mention chlorophyll.");
    expect(submit.mock.calls[0]![0]).toMatchObject({ sessionId: "s1", itemId: "e1", attemptNo: 1, response: { text: "Plants use sunlight to make food." } });
    fireEvent.click(screen.getByRole("button", { name: /Continue/ }));
    expect(done).toHaveBeenCalledWith(graded.data);
  });

  it("says when the feedback does not count", async () => {
    submit.mockResolvedValue({ ok: true, data: { ...graded.data, grading: { score: null, counted: false, label: "practice_feedback", strengths: null, improvement: "Try a full sentence." } } });
    render(<LiveExplain sessionId="s1" item={item} onDone={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Your explanation"), { target: { value: "I do not know this one." } });
    fireEvent.click(screen.getByRole("button", { name: /Submit/ }));
    await waitFor(() => screen.getByText(/practice feedback, doesn't count/));
  });

  it("shows support and helplines, not feedback, when the server flags the text", async () => {
    submit.mockResolvedValue({
      ok: true,
      data: {
        ...graded.data,
        practiceOnly: true,
        grading: {
          score: null,
          counted: false,
          label: "practice_feedback",
          strengths: null,
          improvement: null,
          support: { message: "You are not alone. Please talk to someone you trust.", helplines: [{ name: "Tele-MANAS", number: "14416" }] },
        },
      },
    });
    render(<LiveExplain sessionId="s1" item={item} onDone={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Your explanation"), { target: { value: "I do not want to be here anymore." } });
    fireEvent.click(screen.getByRole("button", { name: /Submit/ }));
    await screen.findByText(/You are not alone/);
    screen.getByText("14416");
    expect(screen.queryByText("Feedback")).toBeNull();
    expect(screen.queryByText(/Made with AI/)).toBeNull();
  });
});
