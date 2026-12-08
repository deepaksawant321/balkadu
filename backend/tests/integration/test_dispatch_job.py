"""Integration tests: the frequent dispatch job (C8)."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.modules.notifications.dispatch_job import run_dispatch
from balkadu.modules.notifications.email import CaptureEmailSender
from balkadu.modules.notifications.service import MAX_ATTEMPTS
from tests.integration.journey_fixtures import learner, sql

pytestmark = pytest.mark.integration


async def _queue(client: AsyncClient, sms: CaptureSmsSender, notice_id: str, how_many: int = 1) -> None:
    profile = await learner(client, sms, notice_id, band="9-12")
    await sql(client, "UPDATE identity.accounts SET email = 'parent@example.com'")
    for _ in range(how_many):
        await sql(
            client,
            "INSERT INTO notifications.messages (account_id, channel, template, locale, params) "
            "SELECT id, 'email', 'pin_lockout.v1', 'en', jsonb_build_object('profileId', CAST(:p AS text)) "
            "FROM identity.accounts LIMIT 1",
            p=profile["id"],
        )


async def _statuses(client: AsyncClient) -> list[str]:
    return [r.status for r in await sql(client, "SELECT status FROM notifications.messages ORDER BY created_at")]


async def test_queued_alerts_are_sent_once(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, engine: AsyncEngine
) -> None:
    await _queue(client, sms, notice_id, how_many=3)
    sender = CaptureEmailSender()
    first = await run_dispatch(engine, sender)
    again = await run_dispatch(engine, sender)
    assert (first.sent, first.gave_up) == (3, 0) and again.sent == 0
    assert len(sender.sent) == 3 and await _statuses(client) == ["sent"] * 3


async def test_a_failed_send_is_retried_on_later_runs_and_only_the_last_one_gives_up(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, engine: AsyncEngine
) -> None:
    await _queue(client, sms, notice_id)
    sender = CaptureEmailSender(fail=True)
    for attempt in range(1, MAX_ATTEMPTS):
        got = await run_dispatch(engine, sender)
        assert (got.failed, got.gave_up) == (1, 0), attempt  # will be tried again: not yet an alarm
        assert await _statuses(client) == ["queued"]
    last = await run_dispatch(engine, sender)
    assert (last.failed, last.gave_up) == (1, 1)  # the job exits 1 here
    assert await _statuses(client) == ["failed"]
    assert (await run_dispatch(engine, sender)).failed == 0  # nothing left to try


async def test_the_provider_coming_back_sends_what_waited(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, engine: AsyncEngine
) -> None:
    await _queue(client, sms, notice_id, how_many=2)
    sender = CaptureEmailSender(fail=True)
    assert (await run_dispatch(engine, sender)).sent == 0
    sender.fail = False
    assert (await run_dispatch(engine, sender)).sent == 2
    assert await _statuses(client) == ["sent", "sent"]
