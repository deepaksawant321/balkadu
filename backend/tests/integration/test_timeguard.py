"""Integration tests: time accounting, the daily limit and the PIN extension
(PRD US-M7-01, FR-M7-02; BR-TIM)."""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.timeutil import ist_today
from tests.integration.helpers import patch, post
from tests.integration.journey_fixtures import learner, sql
from tests.integration.test_activities import _setup

pytestmark = pytest.mark.integration


async def _status(client: AsyncClient) -> dict:
    r = await client.get("/api/v1/time/status")
    assert r.status_code == 200, r.text
    return r.json()


async def _use_up(client: AsyncClient, ctx: dict[str, Any], limit_min: int) -> None:
    await sql(
        client,
        "INSERT INTO metering.daily_usage (profile_id, usage_date, active_seconds) VALUES (:p, :d, :s) "
        "ON CONFLICT (profile_id, usage_date) DO UPDATE SET active_seconds = :s",
        p=ctx["profile"]["id"],
        d=ist_today(),
        s=limit_min * 60,
    )


async def test_heartbeat_counts_active_time(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    before = await _status(client)
    assert before["usedSeconds"] == 0 and before["limitMinutes"] is not None
    r = await post(client, "/api/v1/time/heartbeat", {"seconds": 45})
    assert r.status_code == 200 and r.json()["usedSeconds"] == 45
    assert r.json()["remainingSeconds"] == before["limitMinutes"] * 60 - 45
    assert (await post(client, "/api/v1/time/heartbeat", {"seconds": 61})).status_code == 422  # one minute at most
    assert (await _status(client))["usedSeconds"] == 45
    assert ctx["session"]


async def test_wind_down_then_limit_reached_blocks_new_lessons(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _setup(client, sms, notice_id)
    limit = (await _status(client))["limitMinutes"]
    await sql(
        client,
        "INSERT INTO metering.daily_usage (profile_id, usage_date, active_seconds) VALUES (:p, :d, :s)",
        p=ctx["profile"]["id"],
        d=ist_today(),
        s=limit * 60 - 120,
    )
    near = await _status(client)
    assert near["windDown"] is True and near["limitReached"] is False and near["remainingSeconds"] == 120
    await _use_up(client, ctx, limit)
    out = await _status(client)
    assert out["limitReached"] is True and out["remainingSeconds"] == 0 and out["windDown"] is False

    # The open lesson can still be finished and resumed; a new one cannot start.
    resume = await post(client, "/api/v1/studio/sessions", {"journeyId": ctx["journey"]["id"]})
    assert resume.status_code == 200, resume.text
    done = await patch(client, f"/api/v1/studio/sessions/{ctx['session']}", {"status": "completed"})
    assert done.status_code == 200
    blocked = await post(client, "/api/v1/studio/sessions", {"journeyId": ctx["journey"]["id"]})
    assert blocked.status_code == 403 and blocked.json()["code"] == "time_limit_reached"


async def test_parent_pin_extends_today(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    limit = (await _status(client))["limitMinutes"]
    await _use_up(client, ctx, limit)
    wrong = await post(client, "/api/v1/time/extend", {"pin": "1111", "minutes": 10})
    assert wrong.status_code == 400 and wrong.json()["code"] == "pin_invalid"
    assert (await _status(client))["limitReached"] is True
    ok = await post(client, "/api/v1/time/extend", {"pin": "4829", "minutes": 10})
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["extraSeconds"] == 600 and body["remainingSeconds"] == 600 and body["limitReached"] is False
    again = await post(client, "/api/v1/time/extend", {"pin": "4829", "minutes": 5})
    assert again.json()["extraSeconds"] == 900  # extensions add up, for today only
    assert (await post(client, "/api/v1/time/extend", {"pin": "4829", "minutes": 90})).status_code == 422


async def test_changing_the_limit_applies_at_once(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    await _use_up(client, ctx, 20)
    assert (await _status(client))["limitReached"] is False  # default limit is above 20 minutes
    # The parent lowers the limit: exit child mode, patch controls, re-enter.
    r = await post(client, "/api/v1/session/exit-child-mode", {"pin": "4829"})
    assert r.status_code == 204
    r = await patch(client, f"/api/v1/profiles/{ctx['profile']['id']}/controls", {"dailyTimeLimitMin": 20})
    assert r.status_code == 200, r.text
    r = await post(client, "/api/v1/session/active-profile", {"profileId": ctx["profile"]["id"], "childMode": True})
    assert r.status_code == 204
    assert (await _status(client))["limitReached"] is True


async def test_adults_have_no_limit(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await _setup(client, sms, notice_id)
    await learner(client, sms, notice_id, band="18+")
    r = await post(client, "/api/v1/time/heartbeat", {"seconds": 30})
    assert r.json()["limitMinutes"] is None and r.json()["remainingSeconds"] is None
    assert r.json()["limitReached"] is False
    ext = await post(client, "/api/v1/time/extend", {"pin": "4829", "minutes": 5})
    assert ext.status_code == 403 and ext.json()["code"] == "no_time_limit"
