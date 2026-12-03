"""Integration tests: first-party analytics events and the staff summary (DEVELOPMENT_PLAN increment 7)."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from balkadu.modules.identity.sms import CaptureSmsSender
from tests.integration.helpers import patch
from tests.integration.journey_fixtures import make_staff, sql
from tests.integration.test_activities import RIGHT, _attempt, _mcq_answer, _setup

pytestmark = pytest.mark.integration


async def test_starting_and_finishing_a_journey_are_recorded(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _setup(client, sms, notice_id)
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    r = await patch(client, f"/api/v1/studio/sessions/{ctx['session']}", {"status": "completed"})
    assert r.status_code == 200, r.text
    rows = list(
        await sql(
            client,
            "SELECT event_name, profile_id, account_role, age_band, client, props FROM analytics.events "
            "ORDER BY occurred_at",
        )
    )
    assert [e.event_name for e in rows] == ["journey_started", "journey_completed"]
    started, done = rows
    assert str(started.profile_id) == ctx["profile"]["id"] and started.account_role == "child"
    assert (started.age_band, started.client) == ("9-12", "server")
    assert started.props["origin"] == "catalogue" or "origin" in started.props
    assert done.props["items_scored"] >= 0 and "items_correct" in done.props
    assert "title" not in str(started.props) and "question" not in str(done.props)  # no text, ids and counts only


async def test_resuming_a_session_is_not_a_new_start(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    from tests.integration.helpers import post

    ctx = await _setup(client, sms, notice_id)
    r = await post(client, "/api/v1/studio/sessions", {"journeyId": ctx["journey"]["id"]})
    assert r.status_code == 200  # the open session is resumed
    n = (await sql(client, "SELECT count(*) FROM analytics.events WHERE event_name = 'journey_started'")).scalar_one()
    assert n == 1


async def test_summary_counts_events_and_returning_learners(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await make_staff(client, sms)
    await sql(
        client,
        "INSERT INTO identity.staff_roles (account_id, role) "
        "SELECT id, 'super_admin' FROM identity.accounts WHERE is_staff ON CONFLICT DO NOTHING",
    )
    ids = ["00000000-0000-4000-8000-00000000000a", "00000000-0000-4000-8000-00000000000b"]
    for pid, ago, name in [
        (ids[0], 0, "journey_started"),
        (ids[0], 2, "journey_started"),
        (ids[1], 0, "journey_completed"),
    ]:
        await sql(
            client,
            "INSERT INTO analytics.events (occurred_at, received_at, event_name, profile_id) "
            "VALUES (now() - make_interval(days => :d), now() - make_interval(days => :d), :n, :p)",
            d=ago,
            n=name,
            p=pid,
        )
    r = await client.get("/api/v1/admin/analytics/summary", params={"days": 7})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["totals"] == {"journey_started": 2, "journey_completed": 1}
    assert (body["activeLearners"], body["returningLearners"]) == (2, 1)
    assert sum(c["count"] for c in body["events"]["journey_started"]) == 2
    assert (await client.get("/api/v1/admin/analytics/summary", params={"days": 0})).status_code == 422


async def test_summary_is_for_super_admins(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await make_staff(client, sms)  # reviewer only
    assert (await client.get("/api/v1/admin/analytics/summary")).status_code == 403
