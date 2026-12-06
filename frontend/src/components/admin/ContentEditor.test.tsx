import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { JourneyEditor, NewJourney } from "./JourneyEditor";
import { NodeEditor, SkillMap } from "./NodeEditor";

const NODE = "11111111-1111-4111-8111-111111111111";
const JID = "22222222-2222-4222-8222-222222222222";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams(`nodeId=${NODE}`) }));
vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
  useRouter: () => ({ push }),
  usePathname: () => "/admin/content",
}));

const list = vi.fn();
const detail = vi.fn();
const update = vi.fn();
const create = vi.fn();
const addPre = vi.fn();
const rmPre = vi.fn();
const tags = vi.fn();
const mkJourney = vi.fn();
const addVer = vi.fn();
const publish = vi.fn();
const unpublish = vi.fn();
const view = vi.fn();
const journeys = vi.fn();
vi.mock("@/lib/api/authoring", async (orig) => ({
  ...(await orig<typeof import("@/lib/api/authoring")>()),
  listNodes: (...a: unknown[]) => list(...a),
  getNodeDetail: (...a: unknown[]) => detail(...a),
  updateNode: (...a: unknown[]) => update(...a),
  createNode: (...a: unknown[]) => create(...a),
  addPrerequisite: (...a: unknown[]) => addPre(...a),
  removePrerequisite: (...a: unknown[]) => rmPre(...a),
  setBoardTags: (...a: unknown[]) => tags(...a),
  createJourney: (...a: unknown[]) => mkJourney(...a),
  addVersion: (...a: unknown[]) => addVer(...a),
  publishJourney: (...a: unknown[]) => publish(...a),
  unpublishJourney: (...a: unknown[]) => unpublish(...a),
  listJourneys: (...a: unknown[]) => journeys(...a),
}));
vi.mock("@/lib/api/admin", async (orig) => ({
  ...(await orig<typeof import("@/lib/api/admin")>()),
  getJourneyForReview: (...a: unknown[]) => view(...a),
}));

afterEach(() => {
  cleanup();
  [list, detail, update, create, addPre, rmPre, tags, mkJourney, addVer, publish, unpublish, view, journeys, push].forEach((m) => m.mockReset());
});

const ok = <T,>(data: T) => ({ ok: true as const, data });
const bad = (code: string, detail: string, extra: object = {}) => ({ ok: false as const, problem: { type: "x", title: "t", status: 422, code, detail, ...extra } });
const out = (id: string, kind: string, en: string, over: object = {}) => ({ id, kind, status: "active", title: { en, hi: null, mr: null }, classMin: 6, classMax: 7, code: null, description: null, subjectCode: "maths", categories: [], ...over });
const skill = (over: object = {}) => ({ ...out(NODE, "skill", "Adding fractions"), parent: out("c1", "chapter", "Fractions"), children: [], prerequisites: [], boardTags: [], ...over });

const row = (over: object = {}) => ({ id: JID, nodeId: NODE, title: "Adding fractions", language: "en", band: "9-12", difficulty: 2, source: "staff_authored", status: "draft", currentVersion: null, requestCount: 0, ...over });

describe("SkillMap", () => {
  it("shows recent journeys so a draft can be found without its id", async () => {
    list.mockResolvedValue(ok([]));
    journeys.mockResolvedValue(ok([row()]));
    render(<SkillMap />);
    const link = await screen.findByRole("link", { name: /Adding fractions/ });
    expect(link.getAttribute("href")).toBe(`/admin/content/journeys/${JID}`);
  });

  it("lists the subjects as links to their pages", async () => {
    journeys.mockResolvedValue(ok([]));
    list.mockResolvedValue(ok([out("s1", "subject", "Maths")]));
    render(<SkillMap />);
    const link = await screen.findByRole("link", { name: /Maths/ });
    expect(link.getAttribute("href")).toBe("/admin/content/nodes/s1");
    expect(list).toHaveBeenCalledWith({ kind: "subject" });
  });
});

describe("NodeEditor", () => {
  beforeEach(() => journeys.mockResolvedValue(ok([])));

  it("lists the journeys already written for a skill", async () => {
    detail.mockResolvedValue(ok(skill()));
    list.mockResolvedValue(ok([]));
    journeys.mockResolvedValue(ok([row({ status: "published", currentVersion: 2 })]));
    render(<NodeEditor nodeId={NODE} />);
    await screen.findByText(/live v2/);
    expect(journeys).toHaveBeenCalledWith({ nodeId: NODE });
  });

  it("sends only the fields that changed", async () => {
    detail.mockResolvedValue(ok(skill()));
    list.mockResolvedValue(ok([]));
    update.mockResolvedValue(ok(skill()));
    render(<NodeEditor nodeId={NODE} />);
    const title = await screen.findByLabelText("Title (English)", { selector: "form[aria-label='Edit details'] input" });
    fireEvent.change(title, { target: { value: "Adding like fractions" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(update).toHaveBeenCalledWith(NODE, { title: { en: "Adding like fractions", hi: null, mr: null } }));
  });

  it("refuses an empty title or a bad class range without calling the server", async () => {
    detail.mockResolvedValue(ok(skill()));
    list.mockResolvedValue(ok([]));
    render(<NodeEditor nodeId={NODE} />);
    fireEvent.change(await screen.findByLabelText("First class"), { target: { value: "9" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await screen.findByText(/first can't be above the last/);
    expect(update).not.toHaveBeenCalled();
  });

  it("adds a prerequisite, and shows the server's reason when it would make a loop", async () => {
    detail.mockResolvedValue(ok(skill()));
    list.mockResolvedValue(ok([out(NODE, "skill", "Adding fractions"), out("p1", "skill", "What is a fraction")]));
    addPre.mockResolvedValue(bad("edge_cycle", "That would make a loop."));
    render(<NodeEditor nodeId={NODE} />);
    const pick = await screen.findByLabelText("Add a skill to learn first");
    await screen.findByRole("option", { name: "What is a fraction" });
    expect(screen.queryByRole("option", { name: "Adding fractions" })).toBeNull();
    fireEvent.change(pick, { target: { value: "p1" } });
    fireEvent.click(screen.getByRole("button", { name: "Add" }));
    await waitFor(() => expect(addPre).toHaveBeenCalledWith("p1", NODE));
    await screen.findByRole("alert");
  });

  it("removes a prerequisite in the right direction", async () => {
    detail.mockResolvedValue(ok(skill({ prerequisites: [out("p1", "skill", "What is a fraction")] })));
    list.mockResolvedValue(ok([]));
    rmPre.mockResolvedValue(ok(null));
    render(<NodeEditor nodeId={NODE} />);
    fireEvent.click(await screen.findByRole("button", { name: "Remove What is a fraction" }));
    await waitFor(() => expect(rmPre).toHaveBeenCalledWith("p1", NODE));
  });

  it("adds a child chapter as a draft under the subject", async () => {
    detail.mockResolvedValue(ok({ ...out("s1", "subject", "Maths"), parent: null, children: [], prerequisites: [], boardTags: [] }));
    create.mockResolvedValue(ok(out("c9", "chapter", "Fractions")));
    render(<NodeEditor nodeId="s1" />);
    const form = await screen.findByRole("form", { name: "Add a chapter" });
    fireEvent.change(form.querySelector("input")!, { target: { value: "Fractions" } });
    fireEvent.click(screen.getByRole("button", { name: "Add as draft" }));
    await waitFor(() => expect(create).toHaveBeenCalledWith({ kind: "chapter", parentId: "s1", subjectCode: "maths", title: { en: "Fractions", hi: null, mr: null }, status: "draft" }));
  });

  it("saves the whole list of board tags", async () => {
    detail.mockResolvedValue(ok(skill()));
    list.mockResolvedValue(ok([]));
    tags.mockResolvedValue(ok(null));
    render(<NodeEditor nodeId={NODE} />);
    fireEvent.click(await screen.findByRole("button", { name: "Add a board" }));
    fireEvent.click(screen.getByRole("button", { name: "Save boards" }));
    await waitFor(() => expect(tags).toHaveBeenCalledWith(NODE, [{ boardCode: "cbse", classLevel: 6, chapterRef: null }]));
  });

  it("links a skill to the new-journey form", async () => {
    detail.mockResolvedValue(ok(skill()));
    list.mockResolvedValue(ok([]));
    render(<NodeEditor nodeId={NODE} />);
    const link = await screen.findByRole("link", { name: "Write a journey for this skill" });
    expect(link.getAttribute("href")).toBe(`/admin/content/journeys/new?nodeId=${NODE}`);
  });
});

const content = { title: "Adding fractions", learningObjective: "o", hook: "h", estimatedMinutes: 10, cards: [{ heading: "a", body: "b" }], items: [], recap: "r" };
const adminView = (over: object = {}) => ({
  id: JID,
  nodeId: NODE,
  title: "Adding fractions",
  language: "en",
  band: "9-12",
  difficulty: 2,
  source: "authored",
  status: "draft",
  currentVersion: null,
  requestCount: 0,
  publishedAt: null,
  versions: [
    { version: 1, aiMade: false, createdAt: "2026-12-01T00:00:00Z" },
    { version: 2, aiMade: true, createdAt: "2026-12-02T00:00:00Z" },
  ],
  latestContent: content,
  ...over,
});

describe("JourneyEditor", () => {
  it("publishes the chosen version", async () => {
    view.mockResolvedValue(ok(adminView()));
    publish.mockResolvedValue(ok({}));
    render(<JourneyEditor journeyId={JID} />);
    const pick = await screen.findByLabelText("Version to publish");
    fireEvent.change(pick, { target: { value: "1" } });
    fireEvent.click(screen.getByRole("button", { name: "Publish" }));
    await waitFor(() => expect(publish).toHaveBeenCalledWith(JID, 1));
  });

  it("offers to take a live journey down, with a reason", async () => {
    view.mockResolvedValue(ok(adminView({ status: "published", currentVersion: 2 })));
    unpublish.mockResolvedValue(ok({}));
    render(<JourneyEditor journeyId={JID} />);
    fireEvent.change(await screen.findByLabelText("Why take it down"), { target: { value: "safety" } });
    fireEvent.click(screen.getByRole("button", { name: "Take down" }));
    await waitFor(() => expect(unpublish).toHaveBeenCalledWith(JID, "safety"));
  });

  it("does not show take-down for a journey that is not live", async () => {
    view.mockResolvedValue(ok(adminView()));
    render(<JourneyEditor journeyId={JID} />);
    await screen.findByLabelText("Version to publish");
    expect(screen.queryByRole("button", { name: "Take down" })).toBeNull();
  });

  it("lists what the server found wrong with a new version", async () => {
    view.mockResolvedValue(ok(adminView()));
    addVer.mockResolvedValue(bad("journey_invalid", "This journey did not pass its checks.", { problems: ["cards: 3-5 for band 9-12"] }));
    render(<JourneyEditor journeyId={JID} />);
    fireEvent.click(await screen.findByRole("button", { name: "Save as a new version" }));
    await screen.findByText("cards: 3-5 for band 9-12");
    expect(addVer).toHaveBeenCalledWith(JID, content);
  });

  it("catches broken JSON before it reaches the server", async () => {
    view.mockResolvedValue(ok(adminView()));
    render(<JourneyEditor journeyId={JID} />);
    fireEvent.change(await screen.findByLabelText("Journey content (JSON)"), { target: { value: "{ nope" } });
    fireEvent.click(screen.getByRole("button", { name: "Save as a new version" }));
    await screen.findByText(/isn't valid JSON/);
    expect(addVer).not.toHaveBeenCalled();
  });

  it("rejects an id that is not a journey id without calling the server", () => {
    render(<JourneyEditor journeyId="nope" />);
    screen.getByText("That isn't a journey id.");
    expect(view).not.toHaveBeenCalled();
  });
});

describe("NewJourney", () => {
  it("creates the journey for the skill and opens it", async () => {
    detail.mockResolvedValue(ok(skill()));
    mkJourney.mockResolvedValue(ok({ id: JID }));
    render(<NewJourney />);
    await screen.findByRole("link", { name: "Adding fractions" });
    fireEvent.change(screen.getByLabelText("Age band"), { target: { value: "13-17" } });
    fireEvent.click(screen.getByRole("button", { name: "Create the journey" }));
    await waitFor(() => expect(mkJourney).toHaveBeenCalled());
    const body = mkJourney.mock.calls[0]![0];
    expect(body).toMatchObject({ nodeId: NODE, ageBand: "13-17", language: "en", difficulty: 2 });
    expect(body.content.title).toBe("Adding fractions");
    await waitFor(() => expect(push).toHaveBeenCalledWith(`/admin/content/journeys/${JID}`));
  });

  it("shows the problems the server lists and stays on the form", async () => {
    detail.mockResolvedValue(ok(skill()));
    mkJourney.mockResolvedValue(bad("journey_invalid", "Did not pass.", { problems: ["items: at least 4"] }));
    render(<NewJourney />);
    await screen.findByRole("link", { name: "Adding fractions" });
    fireEvent.click(screen.getByRole("button", { name: "Create the journey" }));
    await screen.findByText("items: at least 4");
    expect(push).not.toHaveBeenCalled();
  });
});
