import { describe, expect, it, vi } from "vitest";

import { apiClient } from "./client";
import { problemMessage } from "./auth";
import { createChild, getConsentNotice, setLearnerCredential, setParentPin } from "./family";

const json = (status: number, body?: unknown) =>
  new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: body === undefined ? {} : { "content-type": status >= 400 ? "application/problem+json" : "application/json" },
  });

function clientWith(handler: (req: Request) => Response) {
  const calls: Request[] = [];
  const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const req = input instanceof Request ? input : new Request(input, init);
    calls.push(req.clone());
    return handler(req);
  }) as unknown as typeof globalThis.fetch;
  return { client: apiClient({ baseUrl: "http://api.test", fetch }), calls };
}

const child = {
  displayName: "Aarav",
  birthYear: 2016,
  birthMonth: 6,
  preferredLanguage: "mr" as const,
  avatarKey: "avatar_2",
  accessMode: "child_mode" as const,
  noticeId: "4b0f0f6e-7a3e-4a53-9d2f-0c4f6d8d2a11",
  shareWithSchool: false,
};

describe("getConsentNotice", () => {
  it("asks for the notice in the parent's language", async () => {
    const { client, calls } = clientWith(() => json(200, { id: child.noticeId, version: "v1", language: "hi", purposes: [] }));
    const out = await getConsentNotice("hi", client);
    expect(out.ok && out.data.id).toBe(child.noticeId);
    expect(new URL(calls[0]!.url).searchParams.get("language")).toBe("hi");
  });
});

describe("createChild", () => {
  it("sends the two required purposes and the declaration", async () => {
    const { client, calls } = clientWith(() => json(201, { id: "p1", status: "active" }));
    const out = await createChild(child, client);
    expect(out.ok).toBe(true);
    const body = await calls[0]!.json();
    expect(body.consent).toEqual({ noticeId: child.noticeId, purposes: ["learning_service", "parent_reports"], declaration: true });
    expect(body).toMatchObject({ displayName: "Aarav", birthMonth: 6, accessMode: "child_mode", preferredLanguage: "mr" });
  });

  it("adds the optional purpose only when the parent chose it", async () => {
    const { client, calls } = clientWith(() => json(201, { id: "p1" }));
    await createChild({ ...child, shareWithSchool: true }, client);
    expect((await calls[0]!.json()).consent.purposes).toContain("aggregate_improvement");
  });

  it("returns a readable problem for a child who is too young", async () => {
    const { client } = clientWith(() => json(422, { type: "x", title: "t", status: 422, code: "too_young" }));
    const out = await createChild(child, client);
    expect(!out.ok && problemMessage(out.problem)).toMatch(/aged 5/);
  });
});

describe("setParentPin / setLearnerCredential", () => {
  it("puts the PIN and treats 204 as success", async () => {
    const { client, calls } = clientWith(() => json(204));
    expect(await setParentPin("4821", client)).toEqual({ ok: true, data: true });
    expect(calls[0]!.method).toBe("PUT");
    expect(await calls[0]!.json()).toEqual({ pin: "4821" });
  });

  it("reports a refused PIN as a problem", async () => {
    const { client } = clientWith(() => json(422, { type: "x", title: "t", status: 422, code: "pin_too_easy" }));
    expect((await setParentPin("1234", client)).ok).toBe(false);
  });

  it("sets the child's secret and returns the generated username", async () => {
    const { client, calls } = clientWith(() => json(200, { kind: "pin", username: "tiger4821" }));
    const out = await setLearnerCredential("p1", "482916", client);
    expect(out.ok && out.data.username).toBe("tiger4821");
    expect(new URL(calls[0]!.url).pathname).toBe("/api/v1/profiles/p1/credential");
  });
});
