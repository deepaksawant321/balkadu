import { describe, expect, it, vi } from "vitest";

import { addPrerequisite, addVersion, childKind, classRange, createJourney, i18nFrom, listJourneys, listNodes, parseContent, problemList, publishJourney, removePrerequisite, starterContent, unpublishJourney, updateNode } from "./authoring";
import { apiClient } from "./client";

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
function clientWith(handler: (req: Request) => Response) {
  const calls: Request[] = [];
  const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const req = input instanceof Request ? input : new Request(input, init);
    calls.push(req.clone());
    return handler(req);
  }) as unknown as typeof globalThis.fetch;
  return { client: apiClient({ baseUrl: "http://api.test", fetch }), calls };
}

describe("authoring calls", () => {
  it("lists nodes with the filters given", async () => {
    const { client, calls } = clientWith(() => json(200, []));
    await listNodes({ kind: "skill", subject: "maths", parentId: "c1" }, client);
    expect(new URL(calls[0]!.url).pathname).toBe("/api/v1/admin/content/nodes");
    expect(new URL(calls[0]!.url).search).toBe("?kind=skill&subject=maths&parentId=c1");
  });

  it("lists the journeys of one skill", async () => {
    const { client, calls } = clientWith(() => json(200, []));
    await listJourneys({ nodeId: "n1", status: "draft" }, client);
    expect(new URL(calls[0]!.url).pathname).toBe("/api/v1/admin/content/journeys");
    expect(new URL(calls[0]!.url).search).toBe("?nodeId=n1&status=draft");
  });

  it("links and unlinks prerequisites in the right direction", async () => {
    const { client, calls } = clientWith(() => new Response(null, { status: 204 }));
    await addPrerequisite("base", "gated", client);
    await removePrerequisite("base", "gated", client);
    expect(await calls[0]!.json()).toEqual({ fromNode: "base", toNode: "gated", relation: "prerequisite", weight: 1 });
    expect(new URL(calls[1]!.url).pathname).toBe("/api/v1/admin/content/edges/delete");
  });

  it("returns the server's reason for a loop", async () => {
    const { client } = clientWith(() => json(409, { type: "x", title: "Conflict", status: 409, code: "edge_cycle", detail: "That prerequisite would create a loop." }));
    const out = await addPrerequisite("a", "b", client);
    expect(!out.ok && out.problem.code).toBe("edge_cycle");
  });

  it("sends only the changed fields when updating a node", async () => {
    const { client, calls } = clientWith(() => json(200, { id: "n1" }));
    await updateNode("n1", { status: "active" }, client);
    expect(calls[0]!.method).toBe("PATCH");
    expect(await calls[0]!.json()).toEqual({ status: "active" });
  });

  it("creates a journey, adds a version, publishes and unpublishes", async () => {
    const { client, calls } = clientWith(() => json(200, { id: "j1" }));
    const content = starterContent("Fractions");
    await createJourney({ nodeId: "n1", ageBand: "9-12", language: "en", difficulty: 2, content }, client);
    await addVersion("j1", content, client);
    await publishJourney("j1", 2, client);
    await unpublishJourney("j1", "content_error", client);
    expect((await calls[0]!.json()).ageBand).toBe("9-12");
    expect(new URL(calls[1]!.url).pathname).toBe("/api/v1/admin/content/journeys/j1/versions");
    expect(await calls[2]!.json()).toEqual({ version: 2 });
    expect(await calls[3]!.json()).toEqual({ reason: "content_error" });
  });
});

describe("authoring helpers", () => {
  it("knows what goes under what", () => {
    expect(childKind("subject")).toBe("chapter");
    expect(childKind("chapter")).toBe("skill");
    expect(childKind("skill")).toBeNull();
  });

  it("treats blank translations as not translated", () => {
    expect(i18nFrom(" Fractions ", "", " अंश ")).toEqual({ en: "Fractions", hi: null, mr: "अंश" });
    expect(i18nFrom("  ", "x", "y")).toBeNull();
  });

  it("checks the class range", () => {
    expect(classRange("5", "7")).toEqual({ classMin: 5, classMax: 7 });
    expect(classRange("", "")).toEqual({ classMin: null, classMax: null });
    expect(classRange("8", "5")).toBeNull();
    expect(classRange("0", "5")).toBeNull();
    expect(classRange("5", "13")).toBeNull();
    expect(classRange("2.5", "")).toBeNull();
  });

  it("reads the server's list of problems", () => {
    expect(problemList({ type: "x", title: "t", status: 422, code: "journey_invalid", detail: "d", problems: ["cards: 3-5 for band 9-12", 7] })).toEqual(["cards: 3-5 for band 9-12"]);
    expect(problemList({ type: "x", title: "t", status: 422, code: "other", detail: "d" })).toEqual([]);
  });

  it("parses typed content and names what is missing", () => {
    const ok = parseContent(JSON.stringify(starterContent("Fractions")));
    expect(ok.ok).toBe(true);
    expect(parseContent("{nope")).toMatchObject({ ok: false });
    expect(parseContent("[1]")).toEqual({ ok: false, error: "The content must be one JSON object." });
    expect(parseContent('{"title":"x"}')).toEqual({ ok: false, error: "Missing: learningObjective, hook, cards, items, recap, estimatedMinutes." });
    expect(parseContent('{"title":"x","learningObjective":"a","hook":"b","cards":1,"items":[],"recap":"r","estimatedMinutes":5}')).toEqual({ ok: false, error: "cards and items must be lists." });
  });
});
