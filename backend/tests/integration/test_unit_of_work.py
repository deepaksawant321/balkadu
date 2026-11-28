"""Integration tests: the request's database commit happens before the response (review F1)."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from balkadu.main import create_app
from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.config import Settings
from balkadu.platform.db import Database
from balkadu.platform.deps import SessionDep
from balkadu.platform.kv import InMemoryKV
from tests.integration.helpers import ORIGIN

pytestmark = pytest.mark.integration


class CommitFails(RuntimeError):
    pass


class FailingCommitDatabase(Database):
    """Hands out sessions whose commit raises, like a deadlock or dropped connection would."""

    async def session(self) -> AsyncIterator[AsyncSession]:
        async for s in super().session():

            async def broken_commit() -> None:
                raise CommitFails("simulated commit failure")

            s.commit = broken_commit  # type: ignore[method-assign]
            yield s


def _app(settings: Settings, db: Database):  # type: ignore[no-untyped-def]
    app = create_app(settings, db=db, kv=InMemoryKV(), sms=CaptureSmsSender())

    @app.post("/api/test/write", status_code=201)
    async def write(session: SessionDep) -> dict[str, str]:
        await session.execute(
            text(
                "INSERT INTO platform.audit_log (actor_type, action, resource_type) "
                "VALUES ('system', 'test.write', 'test')"
            )
        )
        return {"status": "saved"}

    return app


async def _count(engine: AsyncEngine) -> int:
    async with engine.connect() as conn:
        return (
            await conn.execute(text("SELECT count(*) FROM platform.audit_log WHERE action = 'test.write'"))
        ).scalar_one()


async def test_failed_commit_is_not_reported_as_success(
    settings: Settings, engine: AsyncEngine, clean_db: dict[str, str]
) -> None:
    app = _app(settings, FailingCommitDatabase(settings, engine=engine))
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="https://t", headers={"Origin": ORIGIN}
    ) as c:
        r = await c.post("/api/test/write")
    assert r.status_code == 500, r.text
    assert r.json()["code"] == "internal_error"
    assert await _count(engine) == 0


async def test_successful_commit_is_visible_when_the_response_arrives(
    settings: Settings, engine: AsyncEngine, clean_db: dict[str, str]
) -> None:
    app = _app(settings, Database(settings, engine=engine))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://t", headers={"Origin": ORIGIN}) as c:
        r = await c.post("/api/test/write")
    assert r.status_code == 201, r.text
    assert await _count(engine) == 1


async def test_after_request_writes_survive_a_failed_request(
    settings: Settings, engine: AsyncEngine, clean_db: dict[str, str]
) -> None:
    """Review F12: a failing request rolls back its own changes, but writes registered with
    write_after_request (failed-attempt counters, lockouts) are still saved."""
    from balkadu.platform.db import write_after_request
    from balkadu.platform.errors import AppError

    app = create_app(settings, db=Database(settings, engine=engine), kv=InMemoryKV(), sms=CaptureSmsSender())

    @app.post("/api/test/fail")
    async def fail(session: SessionDep) -> None:
        await session.execute(
            text(
                "INSERT INTO platform.audit_log (actor_type, action, resource_type) "
                "VALUES ('system', 'test.write', 'test')"
            )
        )

        async def counter(s: AsyncSession) -> None:
            await s.execute(
                text(
                    "INSERT INTO platform.audit_log (actor_type, action, resource_type) "
                    "VALUES ('system', 'test.counter', 'test')"
                )
            )

        write_after_request(session, counter)
        raise AppError("nope", code="test_failure", status=400)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://t", headers={"Origin": ORIGIN}) as c:
        r = await c.post("/api/test/fail")
    assert r.status_code == 400, r.text
    assert await _count(engine) == 0  # the request's own write was rolled back
    async with engine.connect() as conn:
        counted = await conn.execute(text("SELECT count(*) FROM platform.audit_log WHERE action = 'test.counter'"))
        assert counted.scalar_one() == 1
