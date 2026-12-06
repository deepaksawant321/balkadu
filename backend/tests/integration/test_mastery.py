"""Integration tests: mastery from evidence, the skills read model and recommendations
(PRD FR-M4-03…08; LEARNING_INTELLIGENCE §8, §9)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from httpx import AsyncClient

from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.timeutil import utcnow
from tests.integration.helpers import post
from tests.integration.journey_fixtures import make_staff, skill_node, sql
from tests.integration.test_activities import RIGHT, WRONG, _attempt, _mcq_answer, _setup

pytestmark = pytest.mark.integration


async def _skills(client: AsyncClient, ctx: dict[str, Any]) -> dict:
    r = await client.get(f"/api/v1/profiles/{ctx['profile']['id']}/skills")
    assert r.status_code == 200, r.text
    return r.json()


async def _recs(client: AsyncClient, ctx: dict[str, Any]) -> list[dict]:
    r = await client.get(f"/api/v1/profiles/{ctx['profile']['id']}/recommendations")
    assert r.status_code == 200, r.text
    return r.json()["recommendations"]


async def test_no_evidence_no_skills(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    assert await _skills(client, ctx) == {"skills": [], "counts": {}}


async def test_an_answer_creates_mastery(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    assert (await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))).status_code == 201
    body = await _skills(client, ctx)
    (skill,) = body["skills"]
    assert skill["skillId"] == ctx["node"]["id"]
    assert skill["evidenceCount"] == 1 and skill["distinctDays"] == 1
    assert skill["state"] in ("learning", "practising")
    assert 0 < skill["score"] < 100 and 1 <= skill["targetDifficulty"] <= 5
    assert body["counts"] == {skill["state"]: 1}
    row = (await sql(client, "SELECT state, evidence_count, model_version, params FROM intelligence.mastery")).one()
    assert (row.state, row.evidence_count, row.model_version) == (skill["state"], 1, "elo-v1")
    assert "theta" in row.params
    moved = list(await sql(client, "SELECT from_state, to_state FROM intelligence.mastery_transitions"))
    assert [(t.from_state, t.to_state) for t in moved] == [("not_started", skill["state"])]


async def test_wrong_answer_lowers_the_score(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    right = (await _skills(client, ctx))["skills"][0]["score"]
    await _attempt(client, ctx, 2, _mcq_answer(ctx, 2, WRONG))
    await _attempt(client, ctx, 2, _mcq_answer(ctx, 2, WRONG), attemptNo=2)
    (skill,) = (await _skills(client, ctx))["skills"]
    assert skill["evidenceCount"] == 2 and skill["score"] < right


async def test_reporting_an_item_removes_its_effect(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """BR-CNT-6 / US-M3-04: invalidated evidence triggers a recompute."""
    ctx = await _setup(client, sms, notice_id)
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    assert len((await _skills(client, ctx))["skills"]) == 1
    r = await post(client, f"/api/v1/activities/items/{ctx['items'][1]['id']}/reports", {"sessionId": ctx["session"]})
    assert r.status_code == 201, r.text
    assert (await _skills(client, ctx))["skills"] == []
    row = (await sql(client, "SELECT state, evidence_count FROM intelligence.mastery")).one()
    assert (row.state, row.evidence_count) == ("not_started", 0)


async def test_replayed_attempt_does_not_double_count(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _setup(client, sms, notice_id)
    key = uuid4().hex
    answer = _mcq_answer(ctx, 1, RIGHT)
    at = utcnow().isoformat()
    assert (await _attempt(client, ctx, 1, answer, key=key, answeredAt=at)).status_code == 201
    assert (await _attempt(client, ctx, 1, answer, key=key, answeredAt=at)).status_code == 200
    assert (await _skills(client, ctx))["skills"][0]["evidenceCount"] == 1


async def test_a_mastered_skill_fades_in_the_nightly_job(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """§8.2: 21 days without evidence. Old evidence is inserted directly; the skill is first
    saved as mastered as of 38 days ago, then the nightly refresh saves the fade."""
    from balkadu.modules.intelligence import service as intelligence

    ctx = await _setup(client, sms, notice_id)
    pid, sid = ctx["profile"]["id"], ctx["node"]["id"]
    for i in range(13):
        days = 40 if i < 12 else 39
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
    from uuid import UUID

    sessionmaker = client.app.state.db.sessionmaker  # type: ignore[attr-defined]
    async with sessionmaker() as session:
        st = await intelligence.recompute(session, UUID(pid), UUID(sid), now=utcnow() - timedelta(days=38))
        await session.commit()
    assert st.state == "mastered"
    saved = (await sql(client, "SELECT state FROM intelligence.mastery")).one()
    assert saved.state == "mastered"

    async with sessionmaker() as session:
        assert await intelligence.refresh_fading(session) == 1
        assert await intelligence.refresh_fading(session) == 0  # idempotent
        await session.commit()
    row = (await sql(client, "SELECT state, mastered_at FROM intelligence.mastery")).one()
    assert row.state == "fading" and row.mastered_at is not None
    moves = [
        (t.from_state, t.to_state)
        for t in await sql(client, "SELECT * FROM intelligence.mastery_transitions ORDER BY occurred_at")
    ]
    assert moves[-1] == ("mastered", "fading")
    (skill,) = (await _skills(client, ctx))["skills"]
    assert skill["state"] == "fading"
    review = [x for x in await _recs(client, ctx) if x["type"] == "review"]
    assert review and review[0]["reasonCode"] == "review_due" and review[0]["priority"] > 70


async def test_recommendations_continue_open_journey(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _setup(client, sms, notice_id)
    recs = await _recs(client, ctx)
    first = recs[0]
    assert first["type"] == "continue" and first["reasonCode"] == "continue_journey"
    assert first["sessionId"] == ctx["session"] and first["journeyId"] == ctx["journey"]["id"]


async def test_recommendations_next_skill_and_prerequisites(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    await make_staff(client, sms)
    base = await skill_node(client, "MATH.FRAC.ORDER", "Ordering fractions")
    gated = await skill_node(client, "MATH.FRAC.ADD", "Adding fractions")
    r = await post(
        client,
        "/api/v1/admin/content/edges",
        {"fromNode": base["id"], "toNode": gated["id"], "relation": "prerequisite"},
    )
    assert r.status_code in (200, 201, 204), r.text
    ctx = await _setup(client, sms, notice_id)  # a learner enters child mode
    recs = await _recs(client, ctx)
    nexts = {x["nodeId"] for x in recs if x["type"] == "next"}
    assert base["id"] in nexts and gated["id"] not in nexts  # the gated skill waits for its prerequisite


async def test_recommendations_practise_shaky_skill(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, WRONG))
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, WRONG), attemptNo=2)
    # Answered today, so it is not offered for practice again today.
    assert all(x["type"] != "practise" for x in await _recs(client, ctx))
    await sql(
        client,
        "UPDATE intelligence.mastery SET last_evidence_at = now() - interval '2 days'",
    )
    practise = [x for x in await _recs(client, ctx) if x["type"] == "practise"]
    assert practise and practise[0]["nodeId"] == ctx["node"]["id"]
    assert practise[0]["reasonCode"] == "practise_shaky" and practise[0]["priority"] > 60


async def test_skills_need_a_session(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    client.cookies.clear()
    r = await client.get(f"/api/v1/profiles/{ctx['profile']['id']}/skills")
    assert r.status_code == 401
