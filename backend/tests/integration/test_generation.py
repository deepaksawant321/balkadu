"""Integration tests: journey generation on a library miss (FR-M2-04…06, US-M2-01 AC2/AC3,
FR-P5-01; AI_ARCHITECTURE §3.1, §5.3, §11; review F17)."""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

from balkadu.modules.ai_gateway.contracts import ProviderError
from balkadu.modules.ai_gateway.providers.fake import FakeProvider
from balkadu.modules.identity.sms import CaptureSmsSender
from tests.integration.helpers import patch, post
from tests.integration.journey_fixtures import learner, make_staff, skill_node, sql

pytestmark = pytest.mark.integration

AGREE = {
    "results": [
        *[
            {"position": p, "solvable": True, "chosen_index": 0, "ambiguity_found": False, "confidence": 0.95}
            for p in (1, 2, 3)
        ],
        {"position": 4, "solvable": True, "answer": "4", "ambiguity_found": False, "confidence": 0.9},
    ]
}


def _classification(topic: str = "photosynthesis", **overrides: Any) -> dict[str, Any]:
    return {
        "normalized_topic": topic,
        "subject_code": "science",
        "is_ambiguous": False,
        "clarification_options": [],
        "is_too_broad": False,
        "narrower_suggestions": [],
        "safety_category": "safe",
        "homework_copy_intent": False,
        "curriculum_hint": None,
        "confidence": 0.9,
    } | overrides


def _fake(client: AsyncClient) -> FakeProvider:
    return client.app.state.ai_gateway.provider  # type: ignore[attr-defined, no-any-return]


async def _drain(client: AsyncClient) -> None:
    await client.app.state.generation_runner.drain(wait_s=30)  # type: ignore[attr-defined]


async def _request(client: AsyncClient, topic: str = "photosynthesis", **classification: Any) -> Any:
    _fake(client).script("topic.classify", _classification(topic, **classification))
    return await post(client, "/api/v1/studio/journeys", {"topic": f"how does {topic} work"})


async def _used_today(client: AsyncClient) -> int:
    row = (await sql(client, "SELECT generations_used FROM metering.daily_usage")).first()
    return int(row[0]) if row else 0


async def _job(client: AsyncClient, job_id: str) -> dict:
    r = await client.get(f"/api/v1/studio/jobs/{job_id}")
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- the happy path
async def test_adult_miss_generates_a_reusable_journey(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    await learner(client, sms, notice_id, band="18+")
    _fake(client).script("item.verify", AGREE)
    r = await _request(client)
    assert r.status_code == 202, r.text
    queued = r.json()
    assert queued["resolution"] == "generating" and queued["allowanceRemaining"] == 2  # adults: 3 a day
    await _drain(client)

    job = await _job(client, queued["jobId"])
    assert job["status"] == "completed" and job["journeyId"] and job["allowanceRefunded"] is False
    assert job["understand"]["cards"][0]["heading"] == "The idea"  # stage 1 preview (NFR-03)

    view = (await client.get(f"/api/v1/studio/journeys/{job['journeyId']}")).json()
    assert view["aiLabel"] == "ai"  # FR-M2-12: "Made with AI"
    assert [i["scored"] for i in view["items"]] == [True, True, True, True, False]  # explain-back unscored
    assert [s["kind"] for s in view["steps"]][-3:] == ["create", "evaluate", "recommend"]

    stored = (
        await sql(
            client,
            "SELECT j.source, j.status, n.kind, n.title->>'en', v.prompt_task, v.model "
            "FROM content.journeys j JOIN content.nodes n ON n.id = j.node_id "
            "JOIN content.journey_versions v ON v.journey_id = j.id",
        )
    ).one()
    flash = client.app.state.settings.ai_models["flash"]  # type: ignore[attr-defined]
    assert tuple(stored) == (
        "library_auto",
        "published",
        "topic",
        "photosynthesis",
        "journey.visualise_practise",
        flash,
    )
    tasks = [r[0] for r in (await sql(client, "SELECT task FROM ai.calls ORDER BY created_at")).all()]
    assert tasks == ["topic.classify", "journey.outline_understand", "journey.visualise_practise", "item.verify"]
    assert await _used_today(client) == 1


async def test_next_learner_gets_it_from_the_library(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """Generated journeys are shared: the next request for the topic is a library hit."""
    await learner(client, sms, notice_id, band="18+")
    queued = (await _request(client)).json()
    await _drain(client)
    journey_id = (await _job(client, queued["jobId"]))["journeyId"]
    await learner(client, sms, notice_id, band="18+", phone="+919811111111")
    r = await _request(client)
    assert r.status_code == 200 and r.json()["journey"]["id"] == journey_id


async def test_a_similar_topic_is_not_a_match(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """Library-first needs a close match: "respiration" must not be served the "photosynthesis" lesson."""
    await learner(client, sms, notice_id, band="18+")
    await _request(client, "plant photosynthesis")
    await _drain(client)
    r = await _request(client, "plant respiration")
    assert r.status_code == 202 and r.json()["resolution"] == "generating"


async def test_teen_content_is_moderated(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="13-17")
    queued = (await _request(client)).json()
    await _drain(client)
    assert (await _job(client, queued["jobId"]))["status"] == "completed"
    tasks = [r[0] for r in (await sql(client, "SELECT task FROM ai.calls ORDER BY created_at")).all()]
    assert tasks[-1] == "safety.moderate_output"


async def test_disagreeing_verifier_leaves_items_practice_only(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """BR-CNT-3: a key the verifier doesn't confirm stays unverified (practice only)."""
    await learner(client, sms, notice_id, band="18+")
    results = [dict(r) for r in AGREE["results"]]
    results[0]["chosen_index"] = 2  # disagrees
    results[1]["confidence"] = 0.5  # too unsure
    results[2]["ambiguity_found"] = True
    results[3]["answer"] = "5"
    _fake(client).script("item.verify", {"results": results})
    queued = (await _request(client)).json()
    await _drain(client)
    job = await _job(client, queued["jobId"])
    view = (await client.get(f"/api/v1/studio/journeys/{job['journeyId']}")).json()
    assert [i["scored"] for i in view["items"]] == [False] * 5
    summary = (await sql(client, "SELECT validation_summary FROM content.journey_versions")).scalar()
    assert summary["verification"]["1"]["agreed"] is False and summary["moderation"] == {"skipped": "adult"}


# ---------------------------------------------------------------- failures and refunds
async def _assert_refunded(client: AsyncClient, job_id: str, status: str, code: str) -> dict:
    job = await _job(client, job_id)
    assert (job["status"], job["failureCode"]) == (status, code)
    assert job["allowanceRefunded"] is True and job["message"]
    assert await _used_today(client) == 0
    assert (await sql(client, "SELECT count(*) FROM content.journeys")).scalar() == 0
    return job


async def test_model_refusal_blocks_and_refunds(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="18+")
    _fake(client).script(
        "journey.outline_understand",
        {
            "title": "UNSAFE",
            "language": "en",
            "learning_objective": "-",
            "hook": "-",
            "cards": [],
            "estimated_minutes": 3,
        },
    )
    queued = (await _request(client)).json()
    await _drain(client)
    await _assert_refunded(client, queued["jobId"], "blocked", "unsafe_topic")


async def test_stage1_gets_one_regeneration_with_feedback(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    await learner(client, sms, notice_id, band="18+")
    bad = {
        "title": "Title",
        "language": "en",
        "learning_objective": "o",
        "hook": "h",
        "estimated_minutes": 5,
        "cards": [{"heading": "only one", "body": "One card is not enough."}],
    }
    _fake(client).script("journey.outline_understand", bad)
    queued = (await _request(client)).json()
    await _drain(client)
    assert (await _job(client, queued["jobId"]))["status"] == "completed"
    stage1 = [r for r in _fake(client).requests if r.task == "journey.outline_understand"]
    assert len(stage1) == 2 and "fix all of them" in stage1[1].messages[0].content


async def test_validation_failing_twice_fails_and_refunds(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """US-M2-01 AC3: two failed attempts → graceful failure, allowance not consumed."""
    await learner(client, sms, notice_id, band="18+", language="mr")
    queued = (await _request(client)).json()  # the fake writes English: fails the Devanagari check
    await _drain(client)
    job = await _assert_refunded(client, queued["jobId"], "failed", "validation_failed")
    assert job["message"] == "We couldn't build a reliable lesson on this yet."


async def test_stage2_missing_explain_back_fails(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="18+")
    from balkadu.modules.ai_gateway.providers.fake import DEFAULTS

    def no_create(req: Any) -> dict:
        return DEFAULTS["journey.visualise_practise"](req) | {"create_prompt": None}

    _fake(client).script("journey.visualise_practise", no_create, no_create)
    queued = (await _request(client)).json()
    await _drain(client)
    await _assert_refunded(client, queued["jobId"], "failed", "validation_failed")


async def test_teen_moderation_block(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="13-17")
    from balkadu.modules.ai_gateway.providers.fake import DEFAULTS

    flagged = DEFAULTS["safety.moderate_output"](None)  # type: ignore[arg-type]
    flagged["scores"]["violence_graphic"] = 0.6
    _fake(client).script("safety.moderate_output", flagged)
    queued = (await _request(client)).json()
    await _drain(client)
    await _assert_refunded(client, queued["jobId"], "blocked", "moderation_blocked")


async def test_ai_outage_fails_and_refunds(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="18+")
    _fake(client).script("journey.outline_understand", ProviderError("bad", transient=False, code=400))
    queued = (await _request(client)).json()
    await _drain(client)
    await _assert_refunded(client, queued["jobId"], "failed", "ai_failed")


# ---------------------------------------------------------------- allowance
async def test_daily_allowance(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """FR-P5-01: adults get 3 a day; then 429 with the reset time and library suggestions."""
    await learner(client, sms, notice_id, band="18+")
    for n, topic in enumerate(["topic one", "topic two", "topic three"], 1):
        r = await _request(client, topic)
        assert r.status_code == 202 and r.json()["allowanceRemaining"] == 3 - n
        await _drain(client)
    r = await _request(client, "topic four")
    assert r.status_code == 429 and r.json()["code"] == "generation_allowance_used"
    assert r.json()["limit"] == 3 and r.json()["resetsAt"].endswith("+05:30")


async def test_failed_generations_dont_count(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="18+")
    for topic in ["one", "two", "three", "four"]:
        _fake(client).script("journey.outline_understand", ProviderError("bad", transient=False, code=400))
        assert (await _request(client, topic)).status_code == 202
        await _drain(client)
    assert await _used_today(client) == 0


async def test_parent_controls_limit_teens(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    profile = await learner(client, sms, notice_id, band="13-17")
    # Leave child mode to change controls, then come back (the PIN exits child mode).
    r = await post(client, "/api/v1/session/exit-child-mode", {"pin": "4829"})
    assert r.status_code == 204, r.text
    r = await patch(client, f"/api/v1/profiles/{profile['id']}/controls", {"generationsPerDay": 1})
    assert r.status_code == 200, r.text
    await post(client, "/api/v1/session/active-profile", {"profileId": profile["id"], "childMode": True})
    assert (await _request(client, "first")).status_code == 202
    await _drain(client)
    r = await _request(client, "second")
    assert r.status_code == 429

    await post(client, "/api/v1/session/exit-child-mode", {"pin": "4829"})
    await patch(
        client, f"/api/v1/profiles/{profile['id']}/controls", {"generationsEnabled": False, "generationsPerDay": 0}
    )
    await post(client, "/api/v1/session/active-profile", {"profileId": profile["id"], "childMode": True})
    r = await _request(client, "third")
    assert r.status_code == 403 and r.json()["code"] == "generation_off"


async def test_one_open_job_at_a_time(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="18+")
    runner = client.app.state.generation_runner  # type: ignore[attr-defined]
    real_submit = runner.submit
    runner.submit = lambda job_id: None  # keep the job queued
    try:
        first = (await _request(client, "alpha")).json()
        second = (await _request(client, "beta")).json()
    finally:
        runner.submit = real_submit
    assert second["jobId"] == first["jobId"] and await _used_today(client) == 1


async def test_stale_job_is_failed_and_refunded(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="18+")
    runner = client.app.state.generation_runner  # type: ignore[attr-defined]
    real_submit = runner.submit
    runner.submit = lambda job_id: None
    try:
        first = (await _request(client, "alpha")).json()
    finally:
        runner.submit = real_submit
    await sql(client, "UPDATE studio.generation_jobs SET created_at = now() - interval '11 minutes'")
    second = (await _request(client, "beta")).json()
    assert second["jobId"] != first["jobId"]
    assert (await _job(client, first["jobId"]))["failureCode"] == "stale"
    await _drain(client)
    assert await _used_today(client) == 1  # the stale one was refunded


# ---------------------------------------------------------------- progress
async def test_progress_stream(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="18+")
    queued = (await _request(client)).json()
    await _drain(client)
    async with client.stream("GET", f"/api/v1/studio/jobs/{queued['jobId']}/events") as r:
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
        body = (await r.aread()).decode()
    assert "event: stage" in body and "event: step_ready" in body and "event: complete" in body
    assert '"journeyId"' in body


async def test_progress_stream_reports_failure(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="18+")
    _fake(client).script("journey.outline_understand", ProviderError("bad", transient=False, code=400))
    queued = (await _request(client)).json()
    await _drain(client)
    async with client.stream("GET", f"/api/v1/studio/jobs/{queued['jobId']}/events") as r:
        body = (await r.aread()).decode()
    assert "event: failed" in body and "ai_failed" in body and "reliable lesson" in body


async def test_jobs_are_private(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="18+")
    queued = (await _request(client)).json()
    await _drain(client)
    await learner(client, sms, notice_id, band="18+", phone="+919811111111")
    assert (await client.get(f"/api/v1/studio/jobs/{queued['jobId']}")).status_code == 404
    assert (await client.get(f"/api/v1/studio/jobs/{queued['jobId']}/events")).status_code == 404


# ---------------------------------------------------------------- matching a new lesson to a skill
def _match(code: str = "MATH.FRAC.UNIT", confidence: float = 0.9) -> dict[str, Any]:
    return {"matches": [{"code": code, "confidence": confidence}]}


async def _generate_maths(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, *steps: Any, band: str = "18+", **node: Any
) -> tuple[str | None, str]:
    """A maths skill exists; a learner asks for a new maths lesson. Returns (the skill its
    questions are tagged with, the skill's id)."""
    await make_staff(client, sms)
    skill = await skill_node(client)
    if node:
        r = await patch(client, f"/api/v1/admin/content/nodes/{skill['id']}", node)
        assert r.status_code == 200, r.text
    await learner(client, sms, notice_id, band=band)
    _fake(client).script("item.verify", AGREE)
    if steps:
        _fake(client).script("graph.map_topic", *steps)
    queued = (await _request(client, "unit fractions", subject_code="maths")).json()
    await _drain(client)
    job = await _job(client, queued["jobId"])
    assert job["status"] == "completed", job
    rows = (
        await sql(client, "SELECT DISTINCT skill_id FROM content.items WHERE journey_id = :j", j=job["journeyId"])
    ).all()
    assert len(rows) == 1  # every question is tagged alike
    return (str(rows[0][0]) if rows[0][0] else None), skill["id"]


def _mapping_calls(client: AsyncClient) -> list[Any]:
    return [r for r in _fake(client).requests if r.task == "graph.map_topic"]


async def test_new_lesson_is_matched_to_a_skill(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    tagged, skill_id = await _generate_maths(client, sms, notice_id, _match())
    assert tagged == skill_id
    (req,) = _mapping_calls(client)
    assert "MATH.FRAC.UNIT" in req.system and "Unit fractions" in req.system


@pytest.mark.parametrize("answer", [_match(confidence=0.79), _match(code="MATH.MADE.UP"), {"matches": []}])
async def test_unsure_or_unknown_matches_are_ignored(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, answer: dict[str, Any]
) -> None:
    tagged, _ = await _generate_maths(client, sms, notice_id, answer)
    assert tagged is None


async def test_the_lesson_still_arrives_when_matching_fails(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    tagged, _ = await _generate_maths(client, sms, notice_id, ProviderError("down", transient=False))
    assert tagged is None


async def test_skills_outside_the_learners_classes_are_not_offered(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    tagged, _ = await _generate_maths(client, sms, notice_id, band="13-17", classMin=3, classMax=5)
    assert tagged is None and _mapping_calls(client) == []  # nothing to choose from: no AI call


async def test_no_skills_in_the_subject_means_no_ai_call(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    await learner(client, sms, notice_id, band="18+")
    await _request(client)
    await _drain(client)
    assert _mapping_calls(client) == []
