"""Integration tests: XP ledger, levels, badges, weekly goal and streaks (PRD M5; US-M5-01, US-M5-02)."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import pytest
from httpx import AsyncClient

from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.timeutil import utcnow
from tests.integration.helpers import patch, post, put
from tests.integration.journey_fixtures import sql
from tests.integration.test_activities import RIGHT, WRONG, _attempt, _mcq_answer, _setup

pytestmark = pytest.mark.integration


async def _rewards(client: AsyncClient, ctx: dict[str, Any]) -> dict:
    r = await client.get(f"/api/v1/profiles/{ctx['profile']['id']}/rewards")
    assert r.status_code == 200, r.text
    return r.json()


async def _complete(client: AsyncClient, ctx: dict[str, Any]) -> dict:
    r = await patch(client, f"/api/v1/studio/sessions/{ctx['session']}", {"status": "completed"})
    assert r.status_code == 200, r.text
    return r.json()


async def test_correct_first_try_earns_five(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    body = r.json()
    assert body["xpAwarded"] == 5 and body["mastery"]["skillId"] == ctx["node"]["id"]
    assert body["mastery"]["state"] in ("learning", "practising")
    out = await _rewards(client, ctx)
    assert out["xpTotal"] == 5 and out["level"]["level"] == 1
    assert out["dailyXp"] == {"earned": 5, "cap": 300}


async def test_second_try_earns_two_and_wrong_earns_nothing(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _setup(client, sms, notice_id)
    first = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, WRONG))
    assert first.json()["xpAwarded"] == 0
    second = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT), attemptNo=2)
    assert second.json()["xpAwarded"] == 2
    wrong = await _attempt(client, ctx, 2, _mcq_answer(ctx, 2, WRONG))
    last = await _attempt(client, ctx, 2, _mcq_answer(ctx, 2, WRONG), attemptNo=2)
    assert wrong.json()["xpAwarded"] == 0 and last.json()["xpAwarded"] == 0
    assert (await _rewards(client, ctx))["xpTotal"] == 2


async def test_rapid_answers_earn_no_xp(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """BR-RWD-3."""
    ctx = await _setup(client, sms, notice_id)
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT), timeMs=400)
    assert r.json()["xpAwarded"] == 0 and (await _rewards(client, ctx))["xpTotal"] == 0


async def test_replay_does_not_pay_twice(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    key, at = uuid4().hex, utcnow().isoformat()
    answer = _mcq_answer(ctx, 1, RIGHT)
    one = await _attempt(client, ctx, 1, answer, key=key, answeredAt=at)
    two = await _attempt(client, ctx, 1, answer, key=key, answeredAt=at)
    assert one.json() == two.json() and two.status_code == 200
    assert (await _rewards(client, ctx))["xpTotal"] == 5


async def test_daily_cap_clips_then_stops(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """US-M5-01 AC3: at the cap nothing more is awarded, but mastery still updates."""
    ctx = await _setup(client, sms, notice_id)
    await sql(client, "UPDATE platform.config SET value = '7'::jsonb WHERE key = 'rewards.daily_xp_cap'")
    try:
        a = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
        b = await _attempt(client, ctx, 2, _mcq_answer(ctx, 2, 2))  # item 2's key is stored option 2
        c = await _attempt(client, ctx, 3, {"text": "4"})
        assert (a.json()["xpAwarded"], b.json()["xpAwarded"], c.json()["xpAwarded"]) == (5, 2, 0)
        out = await _rewards(client, ctx)
        assert out["xpTotal"] == 7 and out["dailyXp"] == {"earned": 7, "cap": 7}
        skills = (await client.get(f"/api/v1/profiles/{ctx['profile']['id']}/skills")).json()["skills"]
        assert skills[0]["evidenceCount"] == 3
    finally:
        await sql(client, "UPDATE platform.config SET value = '300'::jsonb WHERE key = 'rewards.daily_xp_cap'")


async def test_completing_a_journey_pays_twenty_and_a_first_badge(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _setup(client, sms, notice_id)
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    done = await _complete(client, ctx)
    assert done["xpAwarded"] == 20 and "first_journey" in done["badges"]
    out = await _rewards(client, ctx)
    assert out["xpTotal"] == 25
    badge = next(b for b in out["badges"] if b["code"] == "first_journey")
    assert badge["earned"] and badge["awardedAt"] and badge["seen"] is False
    assert out["weeklyGoal"]["achieved"] == 1 and out["weeklyGoal"]["met"] is False
    # An earned badge is celebrated once.
    url = f"/api/v1/profiles/{ctx['profile']['id']}/rewards/badges/first_journey/seen"
    assert (await post(client, url)).status_code == 204
    assert next(b for b in (await _rewards(client, ctx))["badges"] if b["code"] == "first_journey")["seen"] is True
    missing = await post(client, f"/api/v1/profiles/{ctx['profile']['id']}/rewards/badges/skill_builder/seen")
    assert missing.status_code == 404 and missing.json()["code"] == "badge_not_earned"


async def test_no_xp_for_a_journey_with_nothing_scored(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """BR-RWD-1: no XP for unscored activity; opening and closing a journey earns nothing."""
    ctx = await _setup(client, sms, notice_id)
    done = await _complete(client, ctx)
    assert done["xpAwarded"] == 0 and (await _rewards(client, ctx))["xpTotal"] == 0


async def test_reporting_an_item_takes_its_xp_back_but_not_the_level(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _setup(client, sms, notice_id)
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    assert (await _rewards(client, ctx))["xpTotal"] == 5
    r = await post(client, f"/api/v1/activities/items/{ctx['items'][1]['id']}/reports", {"sessionId": ctx["session"]})
    assert r.status_code == 201
    assert (await _rewards(client, ctx))["xpTotal"] == 0
    rows = list(await sql(client, "SELECT amount, reason FROM rewards.xp_ledger ORDER BY occurred_at"))
    assert [(x.amount, x.reason) for x in rows] == [(5, "item_correct_first"), (-5, "correction")]
    # Level floor: even if the ledger had pushed a level up, an under-13 never sees it drop.
    await sql(client, "UPDATE rewards.profile_rewards SET level = 1, level_floor = 3")
    assert (await _rewards(client, ctx))["level"]["level"] == 3


async def test_streaks_are_off_for_under_13s_and_on_for_teens(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    kid = await _setup(client, sms, notice_id, band="9-12")
    await _attempt(client, kid, 1, _mcq_answer(kid, 1, RIGHT))
    assert (await _rewards(client, kid))["streak"] is None  # FR-M5-06
    assert (await sql(client, "SELECT count(*) FROM rewards.streaks")).scalar_one() == 0


async def test_teen_streak_starts(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    teen = await _setup(client, sms, notice_id, band="13-17")
    await _attempt(client, teen, 1, _mcq_answer(teen, 1, RIGHT))
    assert (await _rewards(client, teen))["streak"] == {"currentDays": 1, "longestDays": 1}
    await _attempt(client, teen, 2, _mcq_answer(teen, 2, RIGHT))
    assert (await _rewards(client, teen))["streak"]["currentDays"] == 1  # same day


async def test_weekly_goal_default_edit_and_met(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    assert (await _rewards(client, ctx))["weeklyGoal"]["target"] == 3  # 9-12 default
    url = f"/api/v1/profiles/{ctx['profile']['id']}/rewards/goal"
    assert (await put(client, url, {"target": 1})).status_code == 204
    assert (await put(client, url, {"target": 15})).status_code == 422
    await _complete(client, ctx)
    goal = (await _rewards(client, ctx))["weeklyGoal"]
    assert goal["target"] == 1 and goal["achieved"] == 1 and goal["met"] is True


async def test_badges_are_per_band(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    kid = await _setup(client, sms, notice_id, band="9-12")
    codes = {b["code"] for b in (await _rewards(client, kid))["badges"]}
    assert "explain_it_pro" not in codes and "family_learner" not in codes and "skill_builder" in codes


async def test_rewards_need_access(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    client.cookies.clear()
    assert (await client.get(f"/api/v1/profiles/{ctx['profile']['id']}/rewards")).status_code == 401


async def test_mastering_a_skill_pays_fifty_once(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    from uuid import UUID

    from balkadu.modules.intelligence import service as intelligence

    ctx = await _setup(client, sms, notice_id)
    pid, sid = ctx["profile"]["id"], ctx["node"]["id"]
    for i in range(13):
        days = 3 if i < 12 else 2
        await sql(
            client,
            "INSERT INTO intelligence.evidence (occurred_at, evidence_date, profile_id, skill_id, source, correct, "
            "first_attempt, difficulty, content_version) VALUES (now() - make_interval(days => :d, mins => :m), "
            "(now() AT TIME ZONE 'Asia/Kolkata')::date - :d, :p, :s, 'diagnostic', true, true, 3, 1)",
            d=days,
            m=i,
            p=pid,
            s=sid,
        )
    sessionmaker = client.app.state.db.sessionmaker  # type: ignore[attr-defined]
    async with sessionmaker() as session:
        st = await intelligence.recompute(session, UUID(pid), UUID(sid))
        await intelligence.recompute(session, UUID(pid), UUID(sid))  # no second award
        await session.commit()
    assert st.state == "mastered"
    rows = list(await sql(client, "SELECT amount, reason, source_type FROM rewards.xp_ledger"))
    assert [(r.amount, r.reason, r.source_type) for r in rows] == [(50, "skill_mastered", "mastery")]
    assert (await _rewards(client, ctx))["xpTotal"] == 50
