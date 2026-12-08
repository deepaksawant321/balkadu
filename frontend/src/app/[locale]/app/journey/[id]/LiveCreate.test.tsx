import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LiveCreate } from "./LiveCreate";

const replace = vi.fn();
let topic = "photosynthesis";
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams({ topic }) }));
vi.mock("@/i18n/navigation", () => ({
  useRouter: () => ({ replace }),
  Link: ({ href, children, ...r }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...r}>
      {children}
    </a>
  ),
}));
vi.mock("@/components/shell/AppShell", () => ({ SkinRoot: ({ children }: { children: React.ReactNode }) => <div>{children}</div> }));
vi.mock("@/lib/demo/store", () => ({ useDemo: () => ({ profile: { band: "13-17" } }) }));

const request = vi.fn();
const job = vi.fn();
vi.mock("@/lib/api/studio", async (orig) => ({
  ...(await orig<typeof import("@/lib/api/studio")>()),
  requestJourney: (...a: unknown[]) => request(...a),
  getJob: (...a: unknown[]) => job(...a),
}));

afterEach(() => {
  cleanup();
  replace.mockReset();
  request.mockReset();
  job.mockReset();
  topic = "photosynthesis";
});

const problem = (code: string, extra: object = {}) => ({ ok: false, problem: { type: "x", title: "t", status: 403, code, detail: "Words for you.", ...extra } });

describe("LiveCreate", () => {
  it("opens a ready lesson straight away", async () => {
    request.mockResolvedValue({ ok: true, data: { resolution: "library", journey: { id: "j-1" }, alternatives: [] } });
    render(<LiveCreate />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/app/journey/j-1"));
    expect(request).toHaveBeenCalledWith("photosynthesis");
  });

  it("follows a job and opens the journey when it completes", async () => {
    request.mockResolvedValue({ ok: true, data: { resolution: "generating", jobId: "job-1", status: "queued", allowanceRemaining: 1 } });
    job.mockResolvedValue({ ok: true, data: { id: "job-1", status: "completed", journeyId: "j-2", suggestions: [] } });
    render(<LiveCreate />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/app/journey/j-2"));
    expect(job).toHaveBeenCalledWith("job-1");
  });

  it("explains a failed job and says the allowance came back", async () => {
    request.mockResolvedValue({ ok: true, data: { resolution: "generating", jobId: "job-1", status: "queued", allowanceRemaining: 1 } });
    job.mockResolvedValue({ ok: true, data: { id: "job-1", status: "failed", journeyId: null, message: "It didn't pass our checks.", suggestions: [], allowanceRefunded: true } });
    render(<LiveCreate />);
    await screen.findByText("It didn't pass our checks.");
    screen.getByText(/given back/);
    expect(replace).not.toHaveBeenCalled();
  });

  it("shows helplines for a safety stop and never repeats what was typed", async () => {
    topic = "something private";
    request.mockResolvedValue(problem("safety_support", { helplines: [{ name: "Tele-MANAS", number: "14416" }] }));
    render(<LiveCreate />);
    await screen.findByText("Tele-MANAS");
    screen.getByText("14416");
    expect(screen.queryByText("something private")).toBeNull();
  });

  it("lets the learner pick one of the clarifying options", async () => {
    request.mockResolvedValue(problem("clarify", { status: 409, options: ["Mercury the planet", "Mercury the metal"] }));
    render(<LiveCreate />);
    fireEvent.click(await screen.findByRole("button", { name: "Mercury the metal" }));
    expect(replace).toHaveBeenCalledWith("/app/journey/new?topic=Mercury%20the%20metal");
  });

  it("shows it is working as soon as another topic is picked", async () => {
    topic = "Mercury";
    request.mockResolvedValueOnce(problem("clarify", { status: 409, options: ["Mercury the metal"] }));
    request.mockReturnValue(new Promise(() => {})); // the next answer takes a while
    const view = render(<LiveCreate />);
    await screen.findByRole("button", { name: "Mercury the metal" });

    topic = "Mercury the metal";
    view.rerender(<LiveCreate />);

    screen.getByText("Looking for your topic…");
    expect(screen.queryByRole("button", { name: "Mercury the metal" })).toBeNull();
  });

  it("shows the server's reason when the day's allowance is used", async () => {
    request.mockResolvedValue(problem("generation_allowance_used"));
    render(<LiveCreate />);
    await screen.findByText("Words for you.");
  });
});
