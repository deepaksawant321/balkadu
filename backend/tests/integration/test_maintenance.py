"""Integration tests: the nightly job really executes deletions and retention (review F4)."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.maintenance import run_nightly
from tests.integration.helpers import child_payload, delete, login, post

pytestmark = pytest.mark.integration


async def _scalar(engine: AsyncEngine, sql: str, **params: object) -> object:
    async with engine.connect() as conn:
        return (await conn.execute(text(sql), params)).scalar_one()


async def _child_scheduled_for_deletion(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> str:
    await login(client, sms)
    child = (await post(client, "/api/v1/profiles/children", child_payload(notice_id))).json()
    assert (await delete(client, f"/api/v1/profiles/{child['id']}")).status_code == 202
    return child["id"]


async def _time_travel_past_grace(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE platform.deletion_requests "
                "SET requested_at = now() - interval '8 days', grace_until = now() - interval '1 day'"
            )
        )


async def test_due_deletion_is_executed(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, engine: AsyncEngine
) -> None:
    child_id = await _child_scheduled_for_deletion(client, sms, notice_id)
    await _time_travel_past_grace(engine)

    result = await run_nightly(engine)

    assert result.deletions_completed == 1
    assert result.deletions_still_due == 0
    assert result.ok
    assert await _scalar(engine, "SELECT count(*) FROM family.learner_profiles WHERE id = :p", p=child_id) == 0
    assert await _scalar(engine, "SELECT status FROM platform.deletion_requests") == "completed"
    # Consent evidence survives erasure, pseudonymised.
    assert await _scalar(engine, "SELECT count(*) FROM family.consent_records WHERE profile_id IS NULL") == 1
    # Retention ran and the heartbeat audit row exists for alerting.
    assert "followups_minor" in result.retention
    assert (
        await _scalar(engine, "SELECT count(*) FROM platform.audit_log WHERE action = 'maintenance.nightly_run'") == 1
    )


async def test_deletion_within_grace_period_is_left_alone(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, engine: AsyncEngine
) -> None:
    child_id = await _child_scheduled_for_deletion(client, sms, notice_id)

    result = await run_nightly(engine)

    assert result.deletions_completed == 0
    assert await _scalar(engine, "SELECT count(*) FROM family.learner_profiles WHERE id = :p", p=child_id) == 1
    assert await _scalar(engine, "SELECT status FROM platform.deletion_requests") == "scheduled"


async def test_works_through_more_than_one_batch(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, engine: AsyncEngine
) -> None:
    await login(client, sms)
    for i in range(3):
        child = (
            await post(client, "/api/v1/profiles/children", child_payload(notice_id, displayName=f"Kid{i}"))
        ).json()
        await delete(client, f"/api/v1/profiles/{child['id']}")
    await _time_travel_past_grace(engine)

    result = await run_nightly(engine, batch_size=2)

    assert result.deletions_completed == 3
    assert await _scalar(engine, "SELECT count(*) FROM family.learner_profiles WHERE kind = 'child'") == 0


async def test_old_idempotency_records_are_purged(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, engine: AsyncEngine
) -> None:
    from tests.integration.journey_fixtures import learner, sql

    profile = await learner(client, sms, notice_id, band="9-12")
    for key, age in (("old-key-00001", "31 days"), ("new-key-00001", "1 day")):
        await sql(
            client,
            "INSERT INTO activities.attempt_requests (profile_id, idempotency_key, request_sha256, result, created_at) "
            "VALUES (:p, :k, decode(repeat('ab', 32), 'hex'), '{}'::jsonb, now() - CAST(:age AS interval))",
            p=profile["id"],
            k=key,
            age=age,
        )
    result = await run_nightly(engine)
    assert result.retention["attempt_requests"] == 1
    left = (await sql(client, "SELECT idempotency_key FROM activities.attempt_requests")).scalars().all()
    assert left == ["new-key-00001"]
