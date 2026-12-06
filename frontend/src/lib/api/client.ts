import createClient, { type Middleware } from "openapi-fetch";

import type { paths } from "./schema";

/** RFC 7807 problem details as the API returns them (platform/errors.py). `code` is stable and
 * doubles as the i18n key for the message the app shows. */
export interface Problem {
  type: string;
  title: string;
  status: number;
  code: string;
  detail: string;
  requestId?: string;
  [extra: string]: unknown;
}

export const CSRF_COOKIE = "__Host-bk_csrf";
export const CSRF_HEADER = "X-CSRF-Token";
const UNSAFE = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export function readCookie(cookieHeader: string, name: string): string | undefined {
  for (const part of cookieHeader.split(";")) {
    const [k, ...v] = part.trim().split("=");
    if (k === name) return decodeURIComponent(v.join("="));
  }
  return undefined;
}

/** Double-submit CSRF: echo the CSRF cookie in a header on unsafe requests (browser only). */
export const csrfMiddleware: Middleware = {
  onRequest({ request }) {
    if (typeof document === "undefined" || !UNSAFE.has(request.method)) return request;
    const token = readCookie(document.cookie, CSRF_COOKIE);
    if (token) request.headers.set(CSRF_HEADER, token);
    return request;
  },
};

export function isProblem(value: unknown): value is Problem {
  return typeof value === "object" && value !== null && "code" in value && "status" in value;
}

/**
 * Typed client for the FastAPI backend. In the browser it calls the same origin (`/api/...`),
 * which Next rewrites to the API in development and the load balancer routes in production;
 * the session cookie travels with it. Server components pass the API origin and forward the
 * learner's cookie themselves (F2).
 */
export function apiClient(options: { baseUrl?: string; headers?: HeadersInit; fetch?: typeof fetch } = {}) {
  const client = createClient<paths>({
    baseUrl: options.baseUrl ?? "",
    credentials: "include",
    headers: options.headers,
    ...(options.fetch ? { fetch: options.fetch } : {}),
  });
  client.use(csrfMiddleware);
  return client;
}

export const api = apiClient();
