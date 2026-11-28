"""HTTP middleware and request helpers: request IDs, security headers, CSRF and
origin checks, client IP."""

from __future__ import annotations

import ipaddress
import uuid
from urllib.parse import urlsplit

import structlog
from fastapi import Request
from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import cookie_parser
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from balkadu.platform.config import Settings
from balkadu.platform.security import constant_time_equal

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CSRF_HEADER = "X-CSRF-Token"


def client_ip(request: Request, settings: Settings) -> str:
    """The visitor's IP for rate limiting.

    Proxies APPEND to X-Forwarded-For, so only the right-most `trusted_proxy_hops` entries
    were written by our infrastructure; anything to their left came from the client and can
    be forged. The client IP is therefore the entry `trusted_proxy_hops` places from the right.
    If the header is missing, too short or malformed, the request did not come through the
    expected proxies and the TCP peer address is used instead."""
    peer = request.client.host if request.client else "unknown"
    hops = settings.trusted_proxy_hops
    if hops == 0:
        return peer
    # Several X-Forwarded-For headers are equivalent to one comma-joined header.
    entries = [e.strip() for h in request.headers.getlist("x-forwarded-for") for e in h.split(",")]
    entries = [e for e in entries if e]
    if len(entries) < hops:
        return peer
    candidate = entries[-hops]
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return peer


def _forbidden(code: str, detail: str, request_id: str) -> JSONResponse:
    return JSONResponse(
        {
            "type": f"https://balkadu.app/problems/{code}",
            "title": "Not allowed",
            "status": 403,
            "code": code,
            "detail": detail,
            "requestId": request_id,
        },
        status_code=403,
        media_type="application/problem+json",
    )


def _origin_of(url: str) -> str | None:
    parts = urlsplit(url)
    if not parts.scheme or not parts.netloc:
        return None
    return f"{parts.scheme}://{parts.netloc}"


def same_origin_request(headers: Headers, settings: Settings) -> bool:
    """Whether an unsafe request provably comes from our own web app (review F10).

    The web app is same-origin by design (ADR-005), so every unsafe request must prove it:
    1. `Origin`, when sent, must be in the allow-list (decisive either way);
    2. otherwise `Sec-Fetch-Site` must be `same-origin`;
    3. otherwise the origin of `Referer` must be in the allow-list.
    A request with none of the three is rejected. This also covers the login endpoints,
    which run before any session (and so any CSRF cookie) exists."""
    origin = headers.get("origin")
    if origin is not None:
        return origin in settings.allowed_origins
    fetch_site = headers.get("sec-fetch-site")
    if fetch_site is not None:
        return fetch_site == "same-origin"
    referer = headers.get("referer")
    if referer:
        return _origin_of(referer) in settings.allowed_origins
    return False


_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Cross-Origin-Opener-Policy": "same-origin",
}


class RequestContextMiddleware:
    """Assigns a request ID, binds it to logs, enforces origin + CSRF for unsafe requests,
    and sets security headers.

    Pure ASGI rather than Starlette's BaseHTTPMiddleware, which buffers or breaks streaming
    responses (Studio's Server-Sent Events) and background tasks (review F13). It only
    touches the response-start message, so bodies pass through untouched as they stream."""

    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        request_id = headers.get("x-request-id") or uuid.uuid4().hex
        if len(request_id) > 64 or not request_id.replace("-", "").isalnum():
            request_id = uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        path: str = scope["path"]
        method: str = scope["method"]
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id, path=path, method=method)

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                out = MutableHeaders(scope=message)
                out["X-Request-Id"] = request_id
                for name, value in _SECURITY_HEADERS.items():
                    out[name] = value
                if path.startswith("/api/") and "cache-control" not in out:
                    out["Cache-Control"] = "no-store"  # child data must not sit in caches
            await send(message)

        if method in UNSAFE_METHODS:
            rejection = self._check_unsafe(headers, request_id)
            if rejection is not None:
                await rejection(scope, receive, send_with_headers)
                return

        await self.app(scope, receive, send_with_headers)

    def _check_unsafe(self, headers: Headers, request_id: str) -> JSONResponse | None:
        if not same_origin_request(headers, self.settings):
            return _forbidden("bad_origin", "Cross-origin request rejected", request_id)
        # Double-submit CSRF check whenever the browser sends a session cookie.
        cookies = cookie_parser(headers.get("cookie", ""))
        if cookies.get(self.settings.session_cookie_name):
            cookie = cookies.get(self.settings.csrf_cookie_name, "")
            header = headers.get(CSRF_HEADER, "")
            if not cookie or not header or not constant_time_equal(cookie, header):
                return _forbidden("csrf_failed", "Missing or invalid CSRF token", request_id)
        return None
