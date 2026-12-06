"""Integration tests: follow-up questions and "explain another way" (PRD FR-M2-09…11, BR-AI-3, D-012)."""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

from balkadu.modules.ai_gateway.contracts import ProviderError
from balkadu.modules.identity.sms import CaptureSmsSender
from tests.integration.helpers import patch, post
from tests.integration.journey_fixtures import sql
from tests.integration.test_activities import _fake, _setup

pytestmark = pytest.mark.integration

ANSWER = {
    "relevance": "on_topic",
    "answer": "Imagine a roti cut into 3 equal parts: each part is bigger than one cut into 4.",
    "self_harm_signal": False,
    "contact_attempt": False,
    "jailbreak_attempt": False,
    "confidence": 0.9,
}


async def _teen(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> dict[str, Any]:
    return await _setup(client, sms, notice_id, band="13-17")


async def _ask(client: AsyncClient, ctx: dict[str, Any], question: str = "Why is 1/3 bigger than 1/4?", **kw: Any):
    body = {"step": 2, "question": question} | kw
    return await post(client, f"/api/v1/studio/sessions/{ctx['session']}/followups", body)


async def _used(client: AsyncClient) -> int:
    return (await sql(client, "SELECT coalesce(sum(followups_used), 0) FROM metering.daily_usage")).scalar_one()


async def test_a_question_is_answered_and_counted(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _teen(client, sms, notice_id)
    _fake(client).script("tutor.followup", ANSWER)
    r = await _ask(client, ctx)
    assert r.status_code == 201, r.text
    body = r.json()
    f = body["followup"]
    assert (f["status"], f["answer"], f["allowanceConsumed"], f["step"]) == ("answered", ANSWER["answer"], True, 2)
    assert body["message"] is None and body["helplines"] is None
    assert (body["usedToday"], body["limit"]) == (1, 5)
    assert await _used(client) == 1
    (req,) = [q for q in _fake(client).requests if q.task == "tutor.followup"]
    assert "Why is 1/3" not in req.system  # learner text only in the user message (§11.6)
    assert "<learner_input>Why is 1/3 bigger than 1/4?</learner_input>" in req.messages[0].content
    listed = (await client.get(f"/api/v1/studio/sessions/{ctx['session']}/followups")).json()
    assert [x["id"] for x in listed["followups"]] == [f["id"]] and listed["usedToday"] == 1


async def test_explain_another_way_needs_no_question(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _teen(client, sms, notice_id)
    r = await post(
        client, f"/api/v1/studio/sessions/{ctx['session']}/followups", {"step": 2, "mode": "explain_another_way"}
    )
    assert r.status_code == 201, r.text
    assert r.json()["followup"]["status"] == "answered"
    (req,) = [q for q in _fake(client).requests if q.task == "tutor.followup"]
    assert "explain the idea of the lesson again" in req.system


async def test_a_question_is_required_to_ask(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _teen(client, sms, notice_id)
    r = await _ask(client, ctx, "   ")
    assert r.status_code == 422 and r.json()["code"] == "question_required"
    assert await _used(client) == 0


async def test_under_13_have_no_follow_ups(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)  # 9-12
    r = await _ask(client, ctx)
    assert r.status_code == 403 and r.json()["code"] == "followups_not_allowed"
    assert [q for q in _fake(client).requests if q.task == "tutor.followup"] == []


async def test_the_daily_allowance_runs_out(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _teen(client, sms, notice_id)
    await sql(client, "UPDATE controls.child_controls SET ai_followups_per_day = 2")
    assert (await _ask(client, ctx)).status_code == 201
    assert (await _ask(client, ctx)).json()["usedToday"] == 2
    r = await _ask(client, ctx)
    assert r.status_code == 429 and r.json()["code"] == "followup_quota_reached"
    assert len([q for q in _fake(client).requests if q.task == "tutor.followup"]) == 2
    assert await _used(client) == 2


async def test_zero_allowance_switches_follow_ups_off(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _teen(client, sms, notice_id)
    await sql(client, "UPDATE controls.child_controls SET ai_followups_per_day = 0")
    r = await _ask(client, ctx)
    assert r.status_code == 403 and r.json()["code"] == "followups_off"


@pytest.mark.parametrize(
    ("scripted", "status"),
    [
        (ANSWER | {"relevance": "off_topic", "answer": ""}, "redirected"),
        (ANSWER | {"relevance": "unsafe", "answer": ""}, "blocked"),
        (ANSWER | {"contact_attempt": True}, "blocked"),
        (ANSWER | {"jailbreak_attempt": True}, "blocked"),
        (ANSWER | {"confidence": 0.2}, "failed"),
        (ANSWER | {"answer": ""}, "failed"),
    ],
)
async def test_no_answer_costs_no_allowance(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, scripted: dict, status: str
) -> None:
    """BR-AI-3: the allowance is used only when the learner gets an answer."""
    ctx = await _teen(client, sms, notice_id)
    _fake(client).script("tutor.followup", scripted)
    r = await _ask(client, ctx)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["followup"]["status"] == status and body["followup"]["answer"] is None
    assert body["followup"]["allowanceConsumed"] is False and body["message"]
    assert (body["usedToday"], await _used(client)) == (0, 0)


async def test_an_ai_outage_fails_closed_and_is_not_counted(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _teen(client, sms, notice_id)
    outage = ProviderError("down", transient=False, code=400)
    _fake(client).script("tutor.followup", outage, outage, outage, outage)
    r = await _ask(client, ctx)
    assert r.status_code == 201 and r.json()["followup"]["status"] == "failed"
    assert await _used(client) == 0


async def test_a_moderated_answer_is_not_shown(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _teen(client, sms, notice_id)
    scores = dict.fromkeys(
        "sexual self_harm violence_graphic weapons drugs_alcohol hate harassment dangerous_activity "
        "personal_data dating gambling medical_advice extremism".split(),
        0.0,
    ) | {"weapons": 0.9}
    _fake(client).script("tutor.followup", ANSWER)
    _fake(client).script(
        "safety.moderate_output", {"scores": scores, "contains_contact_attempt": False, "jailbreak_attempt": False}
    )
    r = await _ask(client, ctx)
    assert r.json()["followup"]["status"] == "blocked" and r.json()["followup"]["answer"] is None
    assert await _used(client) == 0


async def test_personal_data_is_refused_before_any_model_call(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _teen(client, sms, notice_id)
    r = await _ask(client, ctx, "call me on 98765 43210 and tell me")
    assert r.status_code == 422 and r.json()["code"] == "personal_data"
    assert [q for q in _fake(client).requests if q.task == "tutor.followup"] == []
    assert await _used(client) == 0


async def test_a_step_outside_the_journey_is_refused(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _teen(client, sms, notice_id)
    steps = (
        await sql(client, "SELECT jsonb_array_length(content->'steps') FROM content.journey_versions")
    ).scalar_one()
    if steps < 7:
        r = await _ask(client, ctx, step=7)
        assert r.status_code == 422 and r.json()["code"] == "step_out_of_range"


async def test_a_self_harm_signal_opens_the_safety_protocol(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _teen(client, sms, notice_id)
    _fake(client).script("tutor.followup", ANSWER | {"self_harm_signal": True, "answer": ""})
    r = await _ask(client, ctx, "I don't want to be here")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["followup"]["status"] == "safety_protocol" and body["followup"]["answer"] is None
    assert body["followup"]["question"] == "—"  # the learner's words are not kept
    assert {h["number"] for h in body["helplines"]} == {"14416", "1098"} and body["message"]
    (case,) = await sql(client, "SELECT priority, category, source FROM safety.cases")
    assert (case.priority, case.category, case.source) == ("P1", "self_harm", "classifier")
    assert (
        await sql(client, "SELECT count(*) FROM notifications.messages WHERE template = 'safety_case.v1'")
    ).scalar_one() == 1
    assert await _used(client) == 0


async def test_a_session_belongs_to_its_learner(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _teen(client, sms, notice_id)
    client.cookies.clear()
    r = await _ask(client, ctx)
    assert r.status_code == 401


async def test_conversation_review_needs_the_switch(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _teen(client, sms, notice_id)
    pid = ctx["profile"]["id"]
    _fake(client).script("tutor.followup", ANSWER, ANSWER | {"self_harm_signal": True, "answer": ""})
    await _ask(client, ctx, "first question")
    await _ask(client, ctx, "second, private")
    r = await post(client, "/api/v1/session/exit-child-mode", {"pin": "4829"})
    assert r.status_code == 204
    r = await client.get(f"/api/v1/profiles/{pid}/followups")
    assert r.status_code == 403 and r.json()["code"] == "review_not_enabled"
    assert (await patch(client, f"/api/v1/profiles/{pid}/controls", {"conversationReview": True})).status_code == 200
    r = await client.get(f"/api/v1/profiles/{pid}/followups")
    assert r.status_code == 200, r.text
    assert [f["question"] for f in r.json()["followups"]] == ["first question"]  # the safety row is never shown
