"""Database engine, ORM base and per-request unit of work."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

import structlog
from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from balkadu.platform.config import Settings

log = structlog.get_logger(__name__)

AfterRequestWrite = Callable[[AsyncSession], Awaitable[None]]
_AFTER_KEY = "balkadu.after_request_writes"


def write_after_request(session: AsyncSession, write: AfterRequestWrite) -> None:
    """Run `write` in its own transaction once the request's transaction has ended, whether
    it committed or rolled back.

    For records that must survive a failed request, such as failed-attempt counters and
    lockouts. Services never commit mid-request (review F12): that would also commit any
    unrelated pending change. `write` must not rely on ORM objects loaded by the request,
    since a rollback expires them; use ids and SQL updates. Only `Database.session` runs these."""
    session.info.setdefault(_AFTER_KEY, []).append(write)


async def _run_after_request_writes(session: AsyncSession) -> None:
    writes: list[AfterRequestWrite] = session.info.pop(_AFTER_KEY, [])
    if not writes:
        return
    try:
        for write in writes:
            await write(session)
        await session.commit()
    except Exception:
        await session.rollback()
        log.exception("after_request_write_failed")


AfterCommit = Callable[[], None]
_COMMIT_KEY = "balkadu.after_commit"


def after_commit(session: AsyncSession, callback: AfterCommit) -> None:
    """Call `callback` only once the request's transaction has committed, e.g. to start work
    that must see the committed rows (a generation job). Not called if the request fails."""
    session.info.setdefault(_COMMIT_KEY, []).append(callback)


def _run_after_commit(session: AsyncSession) -> None:
    for callback in session.info.pop(_COMMIT_KEY, []):
        try:
            callback()
        except Exception:
            log.exception("after_commit_callback_failed")


class Base(DeclarativeBase):
    """ORM base. Tables live in per-module schemas created by SQL migrations (database/migrations);
    the ORM mirrors them and never creates or alters schema."""

    metadata = MetaData()


class Database:
    def __init__(self, settings: Settings, *, engine: AsyncEngine | None = None) -> None:
        self.engine = engine or create_async_engine(
            settings.database_url,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_pre_ping=True,
        )
        self.sessionmaker = async_sessionmaker(self.engine, expire_on_commit=False, autoflush=False)

    @asynccontextmanager
    async def unit(self) -> AsyncIterator[AsyncSession]:
        """One unit of work: commit on success, roll back on any error. Writes registered with
        `write_after_request` then run in a second transaction, and `after_commit` callbacks
        run only after a successful commit. Requests and background jobs both use this."""
        async with self.sessionmaker() as session:
            try:
                yield session
                await session.commit()
            except BaseException:
                session.info.pop(_COMMIT_KEY, None)
                await session.rollback()
                await _run_after_request_writes(session)
                raise
            await _run_after_request_writes(session)
            _run_after_commit(session)

    async def session(self) -> AsyncIterator[AsyncSession]:
        """The per-request unit of work, as a FastAPI dependency."""
        async with self.unit() as session:
            yield session

    async def dispose(self) -> None:
        await self.engine.dispose()
