"""Integration tests: notification outbox, parent alerts and the dispatcher (P9)."""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.modules.notifications import service as notifications
from balkadu.modules.notifications.email import CaptureEmailSender
from tests.integration.journey_fixtures import learner, sql
from tests.integration.test_learner_login_security import LOGIN, PIN, _pin_child, enrol_device, sign_out_keep_device
from tests.integration.test_studio import _ask, _classification, _fake, _library

pytestmark = pytest.mark.integration


async def _messages(client: AsyncClient) -> list[Any]:
    return list(
        await sql(
            client,
            "SELECT template, status, error_code, attempts, params FROM notifications.messages ORDER BY created_at",
        )
    )


def _sessionmaker(client: AsyncClient) -> Any:
    return client.app.state.db.sessionmaker  # type: ignore[attr-defined, no-any-return]


async def test_safety_case_alerts_the_parent_without_the_childs_words(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    await _library(client, sms)
    profile = await learner(client, sms, notice_id, band="13-17")
    _fake(client).script("topic.classify", _classification(safety_category="self_harm_signal"))
    r = await _ask(client, topic="i want to hurt myself badly")
    assert r.status_code == 403
    (msg,) = await _messages(client)
    assert (msg.template, msg.status) == ("safety_case.v1", "queued")
    assert msg.params == {"profileId": profile["id"]}  # identifiers only: no text, no name

    # The parent signed up by phone: nothing to send to, said plainly rather than lost.
    sender = CaptureEmailSender()
    done = await notifications.dispatch_pending(_sessionmaker(client), sender)
    assert (done.sent, done.suppressed) == (0, 1) and sender.sent == []
    assert (await _messages(client))[0].error_code == "no_email"


async def test_dispatch_sends_once_with_helplines(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await _library(client, sms)
    profile = await learner(client, sms, notice_id, band="13-17")
    await sql(client, "UPDATE identity.accounts SET email = 'parent@example.com' WHERE phone_e164 = '+919876543210'")
    _fake(client).script("topic.classify", _classification(safety_category="self_harm_signal"))
    await _ask(client, topic="i want to hurt myself badly")
    sender = CaptureEmailSender()
    first = await notifications.dispatch_pending(_sessionmaker(client), sender)
    again = await notifications.dispatch_pending(_sessionmaker(client), sender)
    assert (first.sent, again.sent) == (1, 0)
    (email,) = sender.sent
    assert email.to == "parent@example.com" and profile["displayName"] in email.subject
    assert "14416" in email.body and "1098" in email.body
    assert "hurt" not in email.body and "hurt" not in email.subject
    assert (await _messages(client))[0].status == "sent"


async def test_pin_lockout_alerts_the_parent_once(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _pin_child(client, sms, notice_id)
    await enrol_device(client)
    sign_out_keep_device(client)
    for _ in range(8):
        await client.post(LOGIN, json={"username": child["username"], "secret": "000999"})
    await client.post(LOGIN, json={"username": child["username"], "secret": PIN})
    assert [m.template for m in await _messages(client)] == ["pin_lockout.v1"]


async def test_enqueue_is_idempotent_with_a_dedupe_key(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    profile = await learner(client, sms, notice_id, band="13-17")
    from uuid import UUID

    async with _sessionmaker(client)() as s:
        a = await notifications.enqueue_for_guardians(s, UUID(profile["id"]), "safety_case.v1", dedupe_key="case-1")
        b = await notifications.enqueue_for_guardians(s, UUID(profile["id"]), "safety_case.v1", dedupe_key="case-1")
        c = await notifications.enqueue_for_guardians(s, UUID(profile["id"]), "safety_case.v1", dedupe_key="case-2")
        await s.commit()
    assert (a, b, c) == (1, 0, 1)


async def test_provider_failure_retries_then_gives_up(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    profile = await learner(client, sms, notice_id, band="13-17")
    await sql(client, "UPDATE identity.accounts SET email = 'parent@example.com' WHERE phone_e164 = '+919876543210'")
    from uuid import UUID

    async with _sessionmaker(client)() as s:
        await notifications.enqueue_for_guardians(s, UUID(profile["id"]), "pin_lockout.v1")
        await s.commit()
    sender = CaptureEmailSender(fail=True)
    for attempt in range(1, notifications.MAX_ATTEMPTS + 1):
        result = await notifications.dispatch_pending(_sessionmaker(client), sender)
        assert result.failed == 1
        (msg,) = await _messages(client)
        assert msg.attempts == attempt
        assert msg.status == ("failed" if attempt == notifications.MAX_ATTEMPTS else "queued")
    assert (await notifications.dispatch_pending(_sessionmaker(client), sender)).failed == 0  # given up
    sender.fail = False
    assert (await notifications.dispatch_pending(_sessionmaker(client), sender)).sent == 0


async def test_nightly_job_dispatches_alerts(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, engine: Any
) -> None:
    from balkadu.platform.maintenance import run_nightly

    profile = await learner(client, sms, notice_id, band="13-17")
    await sql(client, "UPDATE identity.accounts SET email = 'parent@example.com' WHERE phone_e164 = '+919876543210'")
    from uuid import UUID

    async with _sessionmaker(client)() as s:
        await notifications.enqueue_for_guardians(s, UUID(profile["id"]), "pin_lockout.v1")
        await s.commit()
    sender = CaptureEmailSender()
    result = await run_nightly(engine, email_sender=sender)
    # The alert, and this week's report queued by the same run (FR-M6-04).
    assert result.weekly_reports_queued == 1
    assert result.notifications_sent == 2 and sorted(m.template for m in sender.sent) == [
        "pin_lockout.v1",
        "weekly_report.v1",
    ]
