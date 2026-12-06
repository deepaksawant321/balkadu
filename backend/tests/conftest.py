"""Shared fixtures.

Integration tests run against a real PostgreSQL engine (PGlite, Postgres compiled
to WebAssembly) with the project's actual SQL migrations applied once per test
session. Tables holding test data are truncated before every integration test."""

from __future__ import annotations

import asyncio
import hashlib
import os
import sys
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

sys.path.insert(0, str(Path(__file__).resolve().parent))

from balkadu.main import create_app
from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.config import Settings
from balkadu.platform.db import Database
from balkadu.platform.kv import InMemoryKV
from balkadu.platform.migrate import apply_all
from tests.integration.helpers import ORIGIN

if sys.platform == "win32":
    # psycopg's async driver cannot use the Proactor loop.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())  # type: ignore[attr-defined]


_TRUNCATE = """
TRUNCATE identity.accounts, identity.sessions, identity.enrolled_devices, identity.parent_pins, identity.staff_roles,
         identity.learner_credentials, family.learner_profiles, family.guardianships,
         family.consent_records, family.consent_notices, controls.child_controls,
         content.node_edges, content.node_board_tags, content.journeys, studio.generation_jobs,
         studio.journey_sessions, safety.cases,
         platform.audit_log, platform.deletion_requests, analytics.events, ai.calls, ai.prompt_versions, ai.model_prices
RESTART IDENTITY CASCADE;
DELETE FROM content.nodes WHERE code IS NULL OR code NOT IN ('MATH', 'SCIENCE');
"""


# Set BALKADU_TEST_DATABASE_URL (postgresql://… to an EMPTY dev/test database with
# pgvector, pg_trgm and citext available) to run against real PostgreSQL instead.
REAL_PG_DSN = os.environ.get("BALKADU_TEST_DATABASE_URL")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """PGlite's socket server crashes when PL/pgSQL raises an exception, so tests
    that deliberately trip database triggers only run against real PostgreSQL."""
    if REAL_PG_DSN:
        return
    skip = pytest.mark.skip(
        reason="needs real PostgreSQL (set BALKADU_TEST_DATABASE_URL): PGlite crashes on PL/pgSQL RAISE"
    )
    for item in items:
        if "needs_real_postgres" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def pg_dsn() -> Iterator[str]:
    if REAL_PG_DSN:
        apply_all(REAL_PG_DSN)
        yield REAL_PG_DSN
        return
    from pg_harness import pglite_server

    with pglite_server() as cfg:
        dsn = f"postgresql://postgres:postgres@127.0.0.1:{cfg.tcp_port}/postgres?sslmode=disable"
        apply_all(dsn)
        yield dsn


@pytest_asyncio.fixture(scope="session")
async def engine(pg_dsn: str) -> AsyncIterator[AsyncEngine]:
    # PGlite serves one connection at a time: one pooled connection for everything.
    eng = create_async_engine(
        pg_dsn.replace("postgresql://", "postgresql+psycopg://"),
        pool_size=1,
        max_overflow=0,
        # PGlite keeps one backend across client connections, so psycopg's
        # auto-prepared statement names can collide after a reconnect.
        connect_args={"prepare_threshold": None},
    )
    yield eng
    await eng.dispose()


@pytest.fixture
def settings(pg_dsn: str) -> Settings:
    return Settings(
        env="test",
        database_url=pg_dsn.replace("postgresql://", "postgresql+psycopg://"),
        sms_provider="capture",
        otp_resend_cooldown_s=0,  # cooldown covered by unit tests
        otp_max_requests_per_hour=50,
        admin_api_enabled=True,
        allowed_origins=[ORIGIN],
        otp_pepper="test-otp-pepper-0123456789-abcdefghijklmnop",  # type: ignore[arg-type]
        hash_key="test-hash-key-0123456789-abcdefghijklmnopqr",  # type: ignore[arg-type]
        ref_keys={1: "test-ref-key-v1-0123456789-abcdefghijklmn"},  # type: ignore[dict-item]
    )


@pytest_asyncio.fixture
async def clean_db(engine: AsyncEngine) -> AsyncIterator[dict[str, str]]:
    """Empty test tables and publish an English consent notice."""
    async with engine.begin() as conn:
        await conn.execute(text(_TRUNCATE))
        row = await conn.execute(
            text(
                """INSERT INTO family.consent_notices (version, language, purposes, body_sha256)
               VALUES ('1.0', 'en', CAST(:p AS jsonb), :h) RETURNING id"""
            ),
            {
                "p": '[{"code":"learning_service","required":true},{"code":"parent_reports","required":true},'
                '{"code":"aggregate_improvement","required":false}]',
                "h": hashlib.sha256(b"test notice").digest(),
            },
        )
        notice_id = str(row.scalar_one())
    yield {"notice_id": notice_id}


@pytest.fixture
def sms() -> CaptureSmsSender:
    return CaptureSmsSender()


@pytest_asyncio.fixture
async def client(
    settings: Settings, engine: AsyncEngine, sms: CaptureSmsSender, clean_db: dict[str, str]
) -> AsyncIterator[AsyncClient]:
    app = create_app(settings, db=Database(settings, engine=engine), kv=InMemoryKV(), sms=sms)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="https://testserver", headers={"Origin": ORIGIN}
    ) as c:
        c.app = app  # type: ignore[attr-defined]
        yield c


@pytest.fixture
def notice_id(clean_db: dict[str, str]) -> str:
    return clean_db["notice_id"]
