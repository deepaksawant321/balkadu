import { describe, expect, it, vi } from "vitest";

import { apiClient } from "./client";
import { chooseProfile, createSelfProfile, problemMessage, requestOtp, signOut, toPhone, verifyOtp } from "./auth";

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": status >= 400 ? "application/problem+json" : "application/json" } });

function clientWith(handler: (req: Request) => Response | Promise<Response>) {
  const calls: Request[] = [];
  const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const req = input instanceof Request ? input : new Request(input, init);
    calls.push(req.clone());
    return handler(req);
  }) as unknown as typeof globalThis.fetch;
  return { client: apiClient({ baseUrl: "http://api.test", fetch }), calls };
}

describe("toPhone", () => {
  it("normalises common ways of typing an Indian mobile number", () => {
    expect(toPhone("98765 43210")).toBe("+919876543210");
    expect(toPhone("+91 98765-43210")).toBe("+919876543210");
    expect(toPhone("09876543210")).toBe("+919876543210");
  });
});

describe("requestOtp", () => {
  it("posts the E.164 number and returns the resend delay", async () => {
    const { client, calls } = clientWith(() => json(200, { status: "sent", resendAfterSeconds: 30 }));
    const out = await requestOtp("+919876543210", client);
    expect(out).toEqual({ ok: true, data: { status: "sent", resendAfterSeconds: 30 } });
    expect(new URL(calls[0]!.url).pathname).toBe("/api/v1/auth/otp/request");
    expect(await calls[0]!.json()).toEqual({ phone: "+919876543210" });
  });

  it("returns the problem, not a throw, when the API refuses", async () => {
    const { client } = clientWith(() => json(429, { type: "x", title: "t", status: 429, code: "otp_cooldown", detail: "wait" }));
    const out = await requestOtp("+919876543210", client);
    expect(out.ok).toBe(false);
    if (!out.ok) expect(problemMessage(out.problem)).toMatch(/wait a moment/);
  });

  it("reports a network failure kindly", async () => {
    const client = apiClient({ baseUrl: "http://api.test", fetch: (async () => { throw new TypeError("offline"); }) as unknown as typeof fetch });
    const out = await requestOtp("+919876543210", client);
    expect(out.ok).toBe(false);
    if (!out.ok) expect(out.problem.code).toBe("network_error");
  });
});

describe("verifyOtp", () => {
  it("sends the signup details with the terms version when creating an account", async () => {
    const { client, calls } = clientWith(() => json(200, { account: { id: "a", locale: "en", phoneMasked: "+91 ••••3210", isStaff: false }, isNew: true }));
    const out = await verifyOtp("+919876543210", "123456", { birthYear: 1990, birthMonth: 5, locale: "hi" }, client);
    expect(out.ok && out.data.isNew).toBe(true);
    const body = await calls[0]!.json();
    expect(body.signup).toMatchObject({ birthYear: 1990, birthMonth: 5, locale: "hi", acceptTerms: true });
    expect(typeof body.signup.termsVersion).toBe("string");
  });

  it("sends no signup for a returning user, and surfaces signup_required", async () => {
    const { client, calls } = clientWith(() => json(422, { type: "x", title: "t", status: 422, code: "signup_required", detail: "d" }));
    const out = await verifyOtp("+919876543210", "123456", undefined, client);
    expect((await calls[0]!.json()).signup).toBeNull();
    expect(!out.ok && out.problem.code).toBe("signup_required");
  });
});

describe("profiles", () => {
  it("creates the self profile and then chooses it", async () => {
    const { client, calls } = clientWith((req) =>
      new URL(req.url).pathname.endsWith("/self") ? json(201, { id: "p1" }) : new Response(null, { status: 204 }),
    );
    const made = await createSelfProfile("Priya", "en", ["Maths"], client);
    expect(made.ok).toBe(true);
    const chosen = await chooseProfile("p1", false, client);
    expect(chosen.ok).toBe(true);
    expect(await calls[1]!.json()).toEqual({ profileId: "p1", childMode: false });
  });
});

describe("problemMessage", () => {
  it("falls back to the API's own text for unknown codes", () => {
    expect(problemMessage({ type: "", title: "", status: 400, code: "weird", detail: "Custom." })).toBe("Custom.");
  });
});

describe("signOut", () => {
  it("ends the server session", async () => {
    const { client, calls } = clientWith(() => new Response(null, { status: 204 }));
    expect((await signOut(client)).ok).toBe(true);
    expect(calls[0]!.method).toBe("POST");
    expect(new URL(calls[0]!.url).pathname).toBe("/api/v1/auth/logout");
  });

  it("counts an already ended session as signed out", async () => {
    const { client } = clientWith(() => json(401, { type: "x", title: "t", status: 401, code: "not_authenticated", detail: "d" }));
    expect((await signOut(client)).ok).toBe(true);
  });

  it("reports a refusal, so the app never claims a sign-out that did not happen", async () => {
    const { client } = clientWith(() => json(500, { type: "x", title: "t", status: 500, code: "server_error", detail: "d" }));
    expect((await signOut(client)).ok).toBe(false);
  });
});
