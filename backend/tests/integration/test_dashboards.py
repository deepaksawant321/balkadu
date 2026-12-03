"""Integration tests: learner and parent dashboards, opt-out, and the weekly report (PRD FR-M6-01…04, US-M6-01/02)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from httpx import AsyncClient

from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.modules.notifications import service as notifications
from balkadu.modules.notifications.email import CaptureEmailSender
from balkadu.modules.reports import service as reports
from tests.integration.helpers import patch, post, put
from tests.integration.journey_fixtures import sql
from tests.integration.test_activities import RIGHT, WRONG, _attempt, _mcq_answer, _setup

pytestmark = pytest.mark.integration


async def _complete(client: AsyncClient, session_id: str) -> None:
    r = await patch(client, f"/api/v1/studio/sessions/{session_id}", {"status": "completed"})
    assert r.status_code == 200, r.text


async def _parent(client: AsyncClient) -> None:
    r = await post(client, "/api/v1/session/exit-child-mode", {"pin": "4829"})
    assert r.status_code == 204, r.text


async def test_learner_dashboard(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    r = await client.get(f"/api/v1/profiles/{ctx['profile']['id']}/dashboard")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["rewards"]["xpTotal"] > 0 and d["rewards"]["weeklyGoal"]["target"] >= 1
    assert len(d["skills"]) == 1 and sum(d["skillCounts"].values()) == 1
    (recent,) = d["recentJourneys"]
    assert recent["sessionId"] == ctx["session"] and recent["status"] == "in_progress"
    assert d["topicsExplored"] == 1


async def test_dashboard_needs_a_session(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    client.cookies.clear()
    assert (await client.get(f"/api/v1/profiles/{ctx['profile']['id']}/dashboard")).status_code == 401


async def test_parent_summary_for_a_week(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    pid = ctx["profile"]["id"]
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    await _complete(client, ctx["session"])
    await sql(
        client,
        "INSERT INTO metering.daily_usage (profile_id, usage_date, active_seconds) "
        "VALUES (:p, (now() AT TIME ZONE 'Asia/Kolkata')::date, 905) "
        "ON CONFLICT (profile_id, usage_date) DO UPDATE SET active_seconds = 905",
        p=pid,
    )
    # Child mode is not the parent's view (FR-M6-06 framing: the parent reads it as an adult).
    assert (await client.get(f"/api/v1/profiles/{pid}/summary")).status_code == 403
    await _parent(client)
    r = await client.get(f"/api/v1/profiles/{pid}/summary")
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["displayName"] == ctx["profile"]["displayName"] and s["band"] == "9-12"
    assert (s["journeysCompletedPeriod"], s["journeysCompletedTotal"]) == (1, 1)
    assert len(s["dailyMinutes"]) == 7 and s["dailyMinutes"][-1]["minutes"] == 15
    assert s["topicsExplored"] == [ctx["journey"]["title"]]
    assert s["inProgress"] == 1 and s["masteredTotal"] == 0 and s["needsHelp"] == []
    assert (s["followupsUsedPeriod"], s["safetyFlagsPeriod"]) == (0, 0)
    assert "conversation" not in str(s).lower()


async def test_needs_help_after_three_struggling_sessions(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """US-M6-02 AC1: a skill with at least 3 sessions and a score under 50."""
    ctx = await _setup(client, sms, notice_id)
    pid = ctx["profile"]["id"]
    for i in range(3):
        if i:
            r = await post(client, "/api/v1/studio/sessions", {"journeyId": ctx["journey"]["id"]})
            assert r.status_code == 201, r.text
            ctx = ctx | {"session": r.json()["id"]}
        await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, WRONG))
        await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, WRONG), attemptNo=2)
        await _complete(client, ctx["session"])
    await _parent(client)
    (help_,) = (await client.get(f"/api/v1/profiles/{pid}/summary")).json()["needsHelp"]
    assert help_["sessions"] == 3 and help_["score"] < 50
    assert help_["suggestedJourneyId"] == ctx["journey"]["id"]


async def test_summary_end_date_cannot_be_in_the_future(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _setup(client, sms, notice_id)
    await _parent(client)
    r = await client.get(f"/api/v1/profiles/{ctx['profile']['id']}/summary", params={"end": "2999-01-01"})
    assert r.status_code == 422 and r.json()["code"] == "date_in_future"


async def test_weekly_preference_opt_out(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    assert (await client.get("/api/v1/notifications/preferences")).status_code == 403  # a child's session
    await _parent(client)
    assert (await client.get("/api/v1/notifications/preferences")).json() == {"weeklyReport": True}
    assert (await put(client, "/api/v1/notifications/preferences", {"weeklyReport": False})).status_code == 200
    assert (await client.get("/api/v1/notifications/preferences")).json() == {"weeklyReport": False}
    assert ctx  # the dashboard stays available after opting out (US-M6-01 AC3)
    assert (await client.get(f"/api/v1/profiles/{ctx['profile']['id']}/summary")).status_code == 200


def test_the_report_week_ends_on_sunday_evening() -> None:
    # Sunday 6 Dec 2026, 19:00 IST = 13:30 UTC; 10:00 IST = 04:30 UTC.
    assert str(reports.latest_report_end(datetime(2026, 12, 6, 13, 30, tzinfo=UTC))) == "2026-12-06"
    assert str(reports.latest_report_end(datetime(2026, 12, 6, 4, 30, tzinfo=UTC))) == "2026-11-29"
    assert str(reports.latest_report_end(datetime(2026, 12, 9, 9, 0, tzinfo=UTC))) == "2026-12-06"


async def _weekly_setup(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> dict[str, Any]:
    ctx = await _setup(client, sms, notice_id)
    await sql(client, "UPDATE identity.accounts SET email = 'parent@example.com' WHERE phone_e164 = '+919876543210'")
    return ctx


def _sm(client: AsyncClient) -> Any:
    return client.app.state.db.sessionmaker  # type: ignore[attr-defined]


async def _enqueue(client: AsyncClient, when: datetime) -> int:
    async with _sm(client)() as s, s.begin():
        return await reports.enqueue_weekly_reports(s, when)


SUNDAY_EVENING = datetime(2026, 12, 6, 13, 30, tzinfo=UTC)


async def test_weekly_report_is_queued_once_a_week_and_sent_kindly(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _weekly_setup(client, sms, notice_id)
    assert await _enqueue(client, SUNDAY_EVENING) == 1
    assert await _enqueue(client, SUNDAY_EVENING) == 0  # idempotent by week
    (msg,) = await sql(
        client, "SELECT template, params FROM notifications.messages WHERE template = 'weekly_report.v1'"
    )
    assert msg.params == {"weekEnd": "2026-12-06"}  # a date only: the text is built at send time
    sender = CaptureEmailSender()
    done = await notifications.dispatch_pending(_sm(client), sender)
    assert done.sent == 1
    (mail,) = sender.sent
    name = ctx["profile"]["displayName"]
    assert mail.to == "parent@example.com" and name in mail.subject
    assert "No lessons this week, and that is completely fine" in mail.body  # no guilt framing (AC2)
    assert "Settings" in mail.body and "turn this email off" in mail.body
    assert await _enqueue(client, datetime(2026, 12, 13, 13, 30, tzinfo=UTC)) == 1  # next Sunday


async def test_weekly_report_shows_what_happened(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _weekly_setup(client, sms, notice_id)
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    await _complete(client, ctx["session"])
    # A window that includes today (the scheduler's own window ends on the last Sunday).
    await sql(
        client,
        "INSERT INTO notifications.messages (account_id, channel, template, locale, params, dedupe_key) "
        "SELECT id, 'email', 'weekly_report.v1', 'en', "
        "jsonb_build_object('weekEnd', ((now() AT TIME ZONE 'Asia/Kolkata')::date)::text), 'today' "
        "FROM identity.accounts WHERE phone_e164 = '+919876543210'",
    )
    sender = CaptureEmailSender()
    await notifications.dispatch_pending(_sm(client), sender)
    (mail,) = sender.sent
    assert "Finished 1 lesson " in mail.body and ctx["journey"]["title"] in mail.body


async def test_weekly_report_respects_opt_outs(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _weekly_setup(client, sms, notice_id)
    await sql(client, "UPDATE controls.child_controls SET weekly_email = false")
    assert await _enqueue(client, SUNDAY_EVENING) == 0
    await sql(client, "UPDATE controls.child_controls SET weekly_email = true")
    await _parent(client)
    await put(client, "/api/v1/notifications/preferences", {"weeklyReport": False})
    assert await _enqueue(client, SUNDAY_EVENING) == 0
    await put(client, "/api/v1/notifications/preferences", {"weeklyReport": True})
    assert await _enqueue(client, SUNDAY_EVENING) == 1
    assert ctx


async def test_phone_only_parents_get_no_weekly_email(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    await _setup(client, sms, notice_id)  # no email on the parent account
    assert await _enqueue(client, SUNDAY_EVENING) == 0
