"""Integration tests: attempts, scoring, evidence, explain-back grading and wrong-answer reports
(PRD FR-M3-01…05, FR-M3-07, FR-M3-08, US-M3-01…04; LEARNING_INTELLIGENCE §6; AI_ARCHITECTURE §14.2)."""

from __future__ import annotations

from copy import deepcopy
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient, Response

from balkadu.modules.ai_gateway.contracts import ProviderError
from balkadu.modules.ai_gateway.providers.fake import FakeProvider
from balkadu.modules.content.library import shuffled_order
from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.timeutil import utcnow
from tests.integration.helpers import csrf, patch, post
from tests.integration.journey_fixtures import authored_journey, content, learner, make_staff, skill_node, sql

pytestmark = pytest.mark.integration


# ----------------------------------------------------------------------------- helpers
def _fake(client: AsyncClient) -> FakeProvider:
    return client.app.state.ai_gateway.provider  # type: ignore[attr-defined, no-any-return]


async def _setup(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, band: str = "9-12", **content_kw: Any
) -> dict[str, Any]:
    """Staff publish a journey on a skill; a learner of `band` opens it. Returns ids and items."""
    await make_staff(client, sms)
    node = await skill_node(client)
    journey = await authored_journey(client, node, band=band, **content_kw)
    profile = await learner(client, sms, notice_id, band=band)
    r = await post(client, "/api/v1/studio/sessions", {"journeyId": journey["id"]})
    assert r.status_code == 201, r.text
    view = (await client.get(f"/api/v1/studio/journeys/{journey['id']}")).json()
    return {
        "node": node,
        "journey": journey,
        "profile": profile,
        "session": r.json()["id"],
        "items": {it["position"]: it for it in view["items"]},
    }


async def _attempt(
    client: AsyncClient, ctx: dict[str, Any], position: int, response: dict, key: str | None = None, **kw: Any
) -> Response:
    body = {
        "sessionId": ctx["session"],
        "itemId": ctx["items"][position]["id"],
        "attemptNo": 1,
        "response": response,
        "hintsUsed": 0,
        "timeMs": 5000,
        "answeredAt": utcnow().isoformat(),
    } | kw
    headers = csrf(client) | {"Idempotency-Key": key or uuid4().hex}
    return await client.post("/api/v1/activities/attempts", json=body, headers=headers)


def _mcq_answer(ctx: dict[str, Any], position: int, stored_index: int) -> dict:
    """The display position of a stored option, as the learner's screen shows it."""
    item = ctx["items"][position]
    order = shuffled_order(UUID(ctx["profile"]["id"]), UUID(item["id"]), len(item["prompt"]["options"]))
    return {"selectedIndex": order.index(stored_index)}


RIGHT = 0  # the first fixture MCQ: correctIndex 0
WRONG = 1


async def _evidence(client: AsyncClient, ctx: dict[str, Any]) -> list[Any]:
    return list(
        await sql(
            client,
            "SELECT skill_id, source, correct, first_attempt, hints_used, weight, invalidated_at "
            "FROM intelligence.evidence WHERE profile_id = :p ORDER BY recorded_at",
            p=ctx["profile"]["id"],
        )
    )


async def _session(client: AsyncClient, ctx: dict[str, Any]) -> dict:
    return (await client.get(f"/api/v1/studio/sessions/{ctx['session']}")).json()


# ----------------------------------------------------------------------------- scoring and evidence
async def test_correct_first_attempt(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["correct"] is True and body["finished"] and body["reveal"]
    assert body["practiceOnly"] is False and body["triesLeft"] == 0
    assert body["explanation"] == "Sharing among fewer people gives bigger pieces."
    assert body["correctAnswer"] == _mcq_answer(ctx, 1, RIGHT)
    (ev,) = await _evidence(client, ctx)
    assert str(ev.skill_id) == ctx["node"]["id"] and ev.source == "attempt"
    assert ev.correct and ev.first_attempt and ev.hints_used == 0 and float(ev.weight) == 1.0
    s = await _session(client, ctx)
    assert (s["itemsScored"], s["itemsCorrect"], s["currentItem"]) == (1, 1, 1)


async def test_hint_then_second_attempt(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """US-M3-01 AC1/AC2."""
    ctx = await _setup(client, sms, notice_id)
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, WRONG))
    first = r.json()
    assert first["correct"] is False and not first["finished"] and not first["reveal"]
    assert first["triesLeft"] == 1 and first["correctAnswer"] is None and first["explanation"] is None
    assert await _evidence(client, ctx) == []  # nothing until the item is finished
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT), attemptNo=2, hintsUsed=1)
    assert r.status_code == 201, r.text
    assert r.json()["correct"] is True and r.json()["finished"]
    (ev,) = await _evidence(client, ctx)
    assert ev.correct and not ev.first_attempt and ev.hints_used == 1


async def test_two_wrong_attempts_reveal_the_answer(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """US-M3-01 AC3."""
    ctx = await _setup(client, sms, notice_id)
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, WRONG))
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, 2), attemptNo=2)
    body = r.json()
    assert body["correct"] is False and body["reveal"] and body["correctAnswer"] == _mcq_answer(ctx, 1, RIGHT)
    (ev,) = await _evidence(client, ctx)
    assert not ev.correct and not ev.first_attempt
    s = await _session(client, ctx)
    assert (s["itemsScored"], s["itemsCorrect"]) == (1, 0)


async def test_attempt_order_rules(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT), attemptNo=2)
    assert r.status_code == 409 and r.json()["code"] == "attempt_not_allowed"
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    assert r.status_code == 409 and r.json()["code"] == "attempt_exists"
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT), attemptNo=2)
    assert r.status_code == 409 and r.json()["code"] == "attempt_not_allowed"  # already right


async def test_fill_in_and_matching(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    r = await _attempt(client, ctx, 3, {"text": " ४ "})
    assert r.json()["correct"] is True, r.text
    item = ctx["items"][4]
    order = shuffled_order(UUID(ctx["profile"]["id"]), UUID(item["id"]), 2)
    pairs = [{"left": i, "right": order.index(i)} for i in range(2)]
    r = await _attempt(client, ctx, 4, {"pairs": pairs})
    assert r.json()["correct"] is True, r.text
    r = await _attempt(client, ctx, 2, {"pairs": pairs})
    assert r.status_code == 422 and r.json()["code"] == "bad_response"  # MCQ answered like matching


async def test_unverified_items_are_practice(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """US-M3-02 AC1 / BR-CNT-3."""
    ctx = await _setup(client, sms, notice_id)
    await sql(
        client,
        "UPDATE content.items SET key_status = 'unverified', verification_method = NULL, verified_at = NULL "
        "WHERE id = :i",
        i=ctx["items"][1]["id"],
    )
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    body = r.json()
    assert body["correct"] is True and body["practiceOnly"] is True and body["xpAwarded"] == 0
    assert await _evidence(client, ctx) == []
    s = await _session(client, ctx)
    assert (s["itemsScored"], s["itemsCorrect"]) == (0, 0)
    row = (await sql(client, "SELECT key_status_at_attempt, counts_for_mastery FROM activities.attempts")).one()
    assert (row.key_status_at_attempt, row.counts_for_mastery) == ("unverified", False)


async def test_flashcards_never_score(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    items = content("9-12")["items"] + [{"type": "flashcard", "front": "1/2", "back": "half", "difficulty": 1}]
    ctx = await _setup(client, sms, notice_id, items=items)
    r = await _attempt(client, ctx, 5, {"rating": "good"})
    assert r.status_code == 201, r.text
    assert r.json()["correct"] is None and r.json()["practiceOnly"] and r.json()["finished"]
    r = await _attempt(client, ctx, 5, {"rating": "good"}, attemptNo=2)
    assert r.status_code == 422 and r.json()["code"] == "single_attempt_item"
    assert await _evidence(client, ctx) == []


async def test_rapid_guess_weighs_less(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT), timeMs=400)
    (ev,) = await _evidence(client, ctx)
    assert float(ev.weight) == pytest.approx(0.2)


async def test_request_checks(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT), hintsUsed=2)  # the item has 1 hint
    assert r.status_code == 422 and r.json()["code"] == "too_many_hints"
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT), itemId=str(uuid4()))
    assert r.status_code == 404 and r.json()["code"] == "item_not_found"
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT), sessionId=str(uuid4()))
    assert r.status_code == 404 and r.json()["code"] == "session_not_found"
    body = {"sessionId": ctx["session"], "itemId": ctx["items"][1]["id"], "attemptNo": 1, "response": {}}
    r = await client.post("/api/v1/activities/attempts", json=body, headers=csrf(client))
    assert r.status_code == 422  # no Idempotency-Key


async def test_future_answer_time_is_clamped(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    future = (utcnow() + timedelta(days=2)).isoformat()
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT), answeredAt=future)
    assert r.status_code == 201, r.text
    answered = (await sql(client, "SELECT answered_at FROM activities.attempts")).scalar_one()
    assert answered <= utcnow() + timedelta(minutes=5, seconds=5)


async def test_closed_session(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    await patch(client, f"/api/v1/studio/sessions/{ctx['session']}", {"status": "abandoned"})
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    assert r.status_code == 409 and r.json()["code"] == "session_closed"


async def test_other_learners_session(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    await learner(client, sms, notice_id, band="9-12", phone="+919876500000")
    r = await _attempt(client, ctx, 1, {"selectedIndex": 0})
    assert r.status_code == 404 and r.json()["code"] == "session_not_found"


# ----------------------------------------------------------------------------- idempotency (FR-M3-07)
async def test_replay_returns_the_first_result(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    answered = utcnow().isoformat()
    first = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT), key="offline-sync-0001", answeredAt=answered)
    again = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT), key="offline-sync-0001", answeredAt=answered)
    assert again.status_code == 200, again.text
    assert again.headers["Idempotent-Replayed"] == "true"
    assert again.json() == first.json()
    count = (await sql(client, "SELECT count(*) FROM activities.attempts")).scalar_one()
    assert count == 1
    other = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, WRONG), key="offline-sync-0001", answeredAt=answered)
    assert other.status_code == 422 and other.json()["code"] == "idempotency_key_reused"


async def test_bad_idempotency_key(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT), key="short")
    assert r.status_code == 422


# ----------------------------------------------------------------------------- session completion
async def test_completion_closes_unfinished_items(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """A wrong first attempt left without a second try counts as wrong when the session ends,
    so leaving can't hide a mistake."""
    ctx = await _setup(client, sms, notice_id)
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, WRONG))
    await _attempt(client, ctx, 3, {"text": "4"})
    r = await patch(client, f"/api/v1/studio/sessions/{ctx['session']}", {"status": "completed"})
    assert r.status_code == 200, r.text
    assert (r.json()["itemsScored"], r.json()["itemsCorrect"]) == (2, 1)
    evs = await _evidence(client, ctx)
    assert sorted((e.correct, e.first_attempt) for e in evs) == [(False, True), (True, True)]


# ----------------------------------------------------------------------------- explain it back
GRADE = {
    "key_ideas_present": [True, True],
    "misconception_detected": None,
    "score": 3,
    "strengths": "You compared equal parts of the same whole.",
    "one_improvement": "Use a picture to show it.",
    "off_topic_or_unsafe": False,
    "confidence": 0.9,
}
EXPLANATION = {"text": "If one roti is cut into 3 parts each part is bigger than when cut into 4."}


async def test_explain_back_graded_and_counted(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """US-M3-03 AC1."""
    ctx = await _setup(client, sms, notice_id, band="13-17")
    _fake(client).script("explain.grade", GRADE)
    r = await _attempt(client, ctx, 5, EXPLANATION)
    assert r.status_code == 201, r.text
    g = r.json()["grading"]
    assert g == {
        "score": 3,
        "counted": True,
        "label": "graded",
        "strengths": GRADE["strengths"],
        "improvement": GRADE["one_improvement"],
        "support": None,
    }
    assert r.json()["practiceOnly"] is False and r.json()["reveal"] is False
    (ev,) = await _evidence(client, ctx)
    assert ev.source == "explain_back" and ev.correct and float(ev.weight) == pytest.approx(0.9)
    row = (await sql(client, "SELECT rubric_score, counted, prompt_version FROM activities.gradings")).one()
    assert (row.rubric_score, row.counted, row.prompt_version) == (3, True, "v2")
    (req,) = [q for q in _fake(client).requests if q.task == "explain.grade"]
    assert "<learner_input>" in req.messages[0].content and "Split into 3 parts" not in req.messages[0].content


async def test_explain_back_low_confidence(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """US-M3-03 AC2."""
    ctx = await _setup(client, sms, notice_id, band="13-17")
    _fake(client).script("explain.grade", GRADE | {"confidence": 0.5})
    r = await _attempt(client, ctx, 5, EXPLANATION)
    assert r.json()["grading"]["label"] == "practice_feedback" and not r.json()["grading"]["counted"]
    assert r.json()["practiceOnly"] is True
    assert await _evidence(client, ctx) == []


async def test_explain_back_personal_data(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """US-M3-03 AC3: blocked before any model sees it."""
    ctx = await _setup(client, sms, notice_id, band="13-17")
    r = await _attempt(client, ctx, 5, {"text": "Message me at 9876543210 and I will explain fractions"})
    assert r.status_code == 422 and r.json()["code"] == "personal_data"
    assert [q for q in _fake(client).requests if q.task == "explain.grade"] == []


async def test_explain_back_unsafe(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id, band="13-17")
    _fake(client).script("explain.grade", GRADE | {"off_topic_or_unsafe": True})
    r = await _attempt(client, ctx, 5, EXPLANATION)
    g = r.json()["grading"]
    assert g["counted"] is False and g["score"] is None and g["strengths"] is None
    assert await _evidence(client, ctx) == []


async def test_explain_back_length(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id, band="13-17")
    r = await _attempt(client, ctx, 5, {"text": "too short"})
    assert r.status_code == 422 and r.json()["code"] == "explanation_length"


async def test_explain_back_ai_outage_keeps_nothing(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id, band="13-17")
    outage = ProviderError("down", transient=False, code=400)
    _fake(client).script("explain.grade", outage, outage, outage, outage)
    r = await _attempt(client, ctx, 5, EXPLANATION, key="retry-me-00001")
    assert r.status_code == 503, r.text
    assert (await sql(client, "SELECT count(*) FROM activities.attempts")).scalar_one() == 0
    _fake(client)._script.clear()  # whatever the failed call didn't use
    _fake(client).script("explain.grade", GRADE)
    r = await _attempt(client, ctx, 5, EXPLANATION, key="retry-me-00001")
    assert r.status_code == 201, r.text


# ----------------------------------------------------------------------------- reports (FR-M3-08)
async def test_report_wrong_answer(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """US-M3-04 AC1: a content case, and the item stops counting for this learner."""
    ctx = await _setup(client, sms, notice_id)
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    url = f"/api/v1/activities/items/{ctx['items'][1]['id']}/reports"
    r = await post(client, url, {"sessionId": ctx["session"]})
    assert r.status_code == 201, r.text
    case_id = r.json()["caseId"]
    case = (
        await sql(client, "SELECT source, category, priority, target_type, target_id, status FROM safety.cases")
    ).one()
    assert (case.source, case.category, case.priority, case.target_type) == (
        "content_report",
        "wrong_content",
        "P3",
        "item",
    )
    assert str(case.target_id) == ctx["items"][1]["id"]
    (ev,) = await _evidence(client, ctx)
    assert ev.invalidated_at is not None
    again = await post(client, url, {"sessionId": ctx["session"]})
    assert again.status_code == 200 and again.json()["caseId"] == case_id


async def test_reported_item_stops_counting(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    await post(client, f"/api/v1/activities/items/{ctx['items'][1]['id']}/reports", {"sessionId": ctx["session"]})
    r = await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    assert r.json()["practiceOnly"] is True
    assert await _evidence(client, ctx) == []


async def test_report_needs_the_learners_session(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    other = deepcopy(ctx)
    other["session"] = str(uuid4())
    r = await post(client, f"/api/v1/activities/items/{ctx['items'][1]['id']}/reports", {"sessionId": other["session"]})
    assert r.status_code == 404


async def test_session_says_which_items_are_answered(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """A resumed lesson must not ask again for an answer the server already has."""
    ctx = await _setup(client, sms, notice_id)
    assert (await _session(client, ctx))["answered"] == []
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, WRONG))
    item = ctx["items"][1]["id"]
    assert (await _session(client, ctx))["answered"] == [
        {"itemId": item, "attempts": 1, "finished": False, "correct": False}
    ]
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT), attemptNo=2)
    r = await post(client, "/api/v1/studio/sessions", {"journeyId": ctx["journey"]["id"]})  # resume
    assert r.json()["answered"] == [{"itemId": item, "attempts": 2, "finished": True, "correct": True}]
