"""Integration tests: a self-harm signal in explain-it-back text (FR-M7-05)."""

from __future__ import annotations

import json

import pytest
from httpx import AsyncClient

from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.timeutil import utcnow
from tests.integration.journey_fixtures import sql
from tests.integration.test_activities import EXPLANATION, GRADE, _attempt, _evidence, _fake, _setup

pytestmark = pytest.mark.integration

WORDS = "I do not want to be here anymore and nothing about fractions matters to me"


async def test_a_self_harm_signal_opens_a_case_and_shows_support_not_feedback(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _setup(client, sms, notice_id, band="13-17")
    _fake(client).script("explain.grade", GRADE | {"self_harm_signal": True})
    r = await _attempt(client, ctx, 5, {"text": WORDS})
    assert r.status_code == 201, r.text
    g = r.json()["grading"]
    assert g["counted"] is False and g["score"] is None and g["strengths"] is None and g["improvement"] is None
    assert g["support"]["message"] and {h["number"] for h in g["support"]["helplines"]} >= {"14416", "1098"}
    assert r.json()["practiceOnly"] is True and r.json()["xpAwarded"] == 0
    assert await _evidence(client, ctx) == []

    case = (
        await sql(
            client,
            "SELECT priority, category, description FROM safety.cases WHERE profile_id = :p",
            p=ctx["profile"]["id"],
        )
    ).one()
    assert case.priority == "P1"
    # The learner's words are kept nowhere: not in the attempt, the grading or the case.
    stored = json.dumps(
        [
            [tuple(x) for x in await sql(client, "SELECT response FROM activities.attempts")],
            [tuple(x) for x in await sql(client, "SELECT feedback FROM activities.gradings")],
            [tuple(x) for x in await sql(client, "SELECT description FROM safety.cases")],
        ],
        default=str,
    )
    assert "anymore" not in stored and "fractions matters" not in stored
    # And nothing the model wrote about the text is kept either.
    fb = (await sql(client, "SELECT feedback FROM activities.gradings")).one().feedback
    assert fb == {"unsafe": True, "selfHarm": True}


async def test_a_replayed_answer_does_not_open_a_second_case(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _setup(client, sms, notice_id, band="13-17")
    _fake(client).script("explain.grade", GRADE | {"self_harm_signal": True})
    at = utcnow().isoformat()
    first = await _attempt(client, ctx, 5, {"text": WORDS}, key="same-key-000001", answeredAt=at)
    again = await _attempt(client, ctx, 5, {"text": WORDS}, key="same-key-000001", answeredAt=at)
    assert first.status_code == 201 and again.status_code == 200
    assert again.json()["grading"]["support"]["message"] == first.json()["grading"]["support"]["message"]
    n = (
        (await sql(client, "SELECT count(*) AS n FROM safety.cases WHERE profile_id = :p", p=ctx["profile"]["id"]))
        .one()
        .n
    )
    assert n == 1


async def test_a_normal_answer_has_no_support_block(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id, band="13-17")
    _fake(client).script("explain.grade", GRADE)
    r = await _attempt(client, ctx, 5, EXPLANATION)
    assert r.json()["grading"].get("support") is None
    assert (await sql(client, "SELECT count(*) AS n FROM safety.cases")).one().n == 0
