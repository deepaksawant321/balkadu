import { afterEach, describe, expect, it } from "vitest";

import { CSRF_COOKIE, CSRF_HEADER, csrfMiddleware, isProblem, readCookie } from "./client";

type OnRequest = NonNullable<typeof csrfMiddleware.onRequest>;
const run = (request: Request) =>
  (csrfMiddleware.onRequest as OnRequest)({ request } as Parameters<OnRequest>[0]) as Request;

afterEach(() => {
  document.cookie = `${CSRF_COOKIE}=; Secure; Path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT`;
});

describe("readCookie", () => {
  it("finds a cookie among others", () => {
    expect(readCookie("a=1; __Host-bk_csrf=tok%3D; b=2", CSRF_COOKIE)).toBe("tok=");
    expect(readCookie("a=1", CSRF_COOKIE)).toBeUndefined();
  });
});

describe("csrfMiddleware", () => {
  it("echoes the CSRF cookie on unsafe requests", () => {
    document.cookie = `${CSRF_COOKIE}=abc123; Secure; Path=/`;
    const out = run(new Request("http://localhost/api/v1/x", { method: "POST" }));
    expect(out.headers.get(CSRF_HEADER)).toBe("abc123");
  });

  it("leaves safe requests alone", () => {
    document.cookie = `${CSRF_COOKIE}=abc123; Secure; Path=/`;
    const out = run(new Request("http://localhost/api/v1/x"));
    expect(out.headers.get(CSRF_HEADER)).toBeNull();
  });

  it("sends nothing before a session exists", () => {
    const out = run(new Request("http://localhost/api/v1/x", { method: "POST" }));
    expect(out.headers.get(CSRF_HEADER)).toBeNull();
  });
});

describe("isProblem", () => {
  it("recognises API problem details", () => {
    expect(isProblem({ code: "session_closed", status: 409, title: "x", detail: "y", type: "z" })).toBe(true);
    expect(isProblem({ message: "nope" })).toBe(false);
    expect(isProblem(null)).toBe(false);
  });
});
