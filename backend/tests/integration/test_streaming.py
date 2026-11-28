"""Integration test: the HTTP middleware streams responses (review F13).

Studio sends journey steps as Server-Sent Events. Starlette's BaseHTTPMiddleware is known
to buffer or break streaming responses, so the middleware is pure ASGI; this proves each
chunk reaches the client before the next one is produced."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

import pytest
import structlog
from starlette.responses import StreamingResponse

from balkadu.main import create_app
from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.config import Settings
from balkadu.platform.kv import InMemoryKV

pytestmark = pytest.mark.integration


async def test_chunks_stream_through_the_middleware(settings: Settings) -> None:
    first_chunk_delivered = asyncio.Event()
    seen_request_ids: list[str | None] = []

    app = create_app(settings, kv=InMemoryKV(), sms=CaptureSmsSender())

    @app.get("/api/test/stream")
    async def stream() -> StreamingResponse:
        async def events() -> AsyncIterator[bytes]:
            seen_request_ids.append(structlog.contextvars.get_contextvars().get("request_id"))
            yield b"data: step 1\n\n"
            # Only continues once the client has really received chunk 1; a buffering
            # middleware would hold it back and this would time out.
            await asyncio.wait_for(first_chunk_delivered.wait(), timeout=5)
            yield b"data: step 2\n\n"

        return StreamingResponse(events(), media_type="text/event-stream")

    start: dict = {}
    bodies: list[bytes] = []

    async def receive() -> dict:
        await asyncio.sleep(10)  # no request body; never disconnects during the test
        return {"type": "http.disconnect"}

    async def send(message: dict) -> None:
        if message["type"] == "http.response.start":
            start.update(message)
        elif message["type"] == "http.response.body":
            if message.get("body"):
                bodies.append(message["body"])
                if b"step 1" in message["body"]:
                    first_chunk_delivered.set()

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "https",
        "path": "/api/test/stream",
        "raw_path": b"/api/test/stream",
        "query_string": b"",
        "root_path": "",
        "headers": [(b"host", b"testserver"), (b"x-request-id", b"stream-test-1")],
        "client": ("127.0.0.1", 1234),
        "server": ("testserver", 443),
    }
    await asyncio.wait_for(app(scope, receive, send), timeout=10)

    assert start["status"] == 200
    headers = {k.decode().lower(): v.decode() for k, v in start["headers"]}
    assert headers["x-request-id"] == "stream-test-1"
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["cache-control"] == "no-store"
    assert bodies == [b"data: step 1\n\n", b"data: step 2\n\n"]
    assert seen_request_ids == ["stream-test-1"]  # log context reaches the streaming code
