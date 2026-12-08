"""Integration tests: Studio journey requests and sessions (FR-M2-01…03, FR-M2-13, US-M2-01 AC1/AC4,
US-M2-04; AI_ARCHITECTURE §3.1–§3.2, §11.5; D-012)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.ai_gateway.providers.fake import FakeProvider
from balkadu.modules.family.models import LearnerProfile
from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.modules.studio.models import JourneySession
from balkadu.modules.timeguard import service as timeguard
from tests.integration.helpers import patch, post
from tests.integration.journey_fixtures import authored_journey, learner, make_staff, skill_node, sql

pytestmark = pytest.mark.integration


def _classification(**overrides: Any) -> dict[str, Any]:
    return {
        "normalized_topic": "unit fractions",
        "subject_code": "maths",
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


async def _library(client: AsyncClient, sms: CaptureSmsSender, band: str = "13-17", **kw: Any) -> tuple[dict, dict]:
    await make_staff(client, sms)
    node = await skill_node(client)
    journey = await authored_journey(client, node, band=band, **kw)
    return node, journey


async def _ask(client: AsyncClient, **body: Any) -> Any:
    return await post(client, "/api/v1/studio/journeys", body)


# ---------------------------------------------------------------- by catalogue topic
async def test_node_request_serves_the_library_journey(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    node, journey = await _library(client, sms, band="9-12")
    await learner(client, sms, notice_id, band="9-12")
    r = await _ask(client, nodeId=node["id"])
    assert r.status_code == 200, r.text
    assert r.json()["resolution"] == "library" and r.json()["journey"]["id"] == journey["id"]
    count = (await sql(client, "SELECT request_count FROM content.journeys WHERE id = :j", j=journey["id"])).scalar()
    assert count == 1
    assert _fake(client).requests == []  # no AI for catalogue requests


async def test_node_with_nothing_for_this_learner(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    node, _ = await _library(client, sms, band="13-17")
    await learner(client, sms, notice_id, band="9-12")
    r = await _ask(client, nodeId=node["id"])
    assert r.status_code == 404 and r.json()["code"] == "not_in_library"


async def test_exactly_one_of_node_or_topic(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="18+")
    assert (await _ask(client)).status_code == 422
    assert (await _ask(client, topic="fractions", nodeId="00000000-0000-0000-0000-000000000000")).status_code == 422


async def test_needs_a_chosen_profile(client: AsyncClient, sms: CaptureSmsSender) -> None:
    from tests.integration.helpers import login

    await login(client, sms)
    r = await _ask(client, topic="fractions")
    assert r.status_code == 409 and r.json()["code"] == "choose_profile"


# ---------------------------------------------------------------- typed topics by band
async def test_little_learners_cannot_type(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="5-8")
    r = await _ask(client, topic="fractions")
    assert r.status_code == 403 and r.json()["code"] == "free_text_not_allowed"


async def test_9_to_12_search_the_reviewed_catalogue_without_ai(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """D-012: no AI free text under 13; the request is a catalogue search."""
    _, journey = await _library(client, sms, band="9-12")
    await learner(client, sms, notice_id, band="9-12")
    r = await _ask(client, topic="unit fraction")
    assert r.status_code == 200, r.text
    assert r.json()["journey"]["id"] == journey["id"]
    assert _fake(client).requests == []
    r = await _ask(client, topic="volcanoes")
    assert r.status_code == 404 and r.json()["code"] == "not_in_library"
    assert _fake(client).requests == []


async def test_teen_topic_is_classified_then_served(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    _, journey = await _library(client, sms)
    await learner(client, sms, notice_id, band="13-17")
    _fake(client).script("topic.classify", _classification())
    r = await _ask(client, topic="how do fractions like 1/3 compare?")
    assert r.status_code == 200, r.text
    assert r.json()["journey"]["id"] == journey["id"] and r.json()["guidedMode"] is False
    req = _fake(client).requests[0]
    assert req.task == "topic.classify" and req.safety_tier == "T3"
    calls = (await sql(client, "SELECT task, outcome, age_band FROM ai.calls")).all()
    assert [tuple(c) for c in calls] == [("topic.classify", "ok", "13-17")]


async def test_homework_copy_opens_in_guided_mode(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await _library(client, sms, band="18+")
    await learner(client, sms, notice_id, band="18+")
    _fake(client).script("topic.classify", _classification(homework_copy_intent=True))
    r = await _ask(client, topic="solve 1/3 vs 1/4 for me")
    assert r.status_code == 200 and r.json()["guidedMode"] is True


async def test_ambiguous_topic_asks_which(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="18+")
    _fake(client).script(
        "topic.classify", _classification(is_ambiguous=True, clarification_options=["Java language", "Java island"])
    )
    r = await _ask(client, topic="java")
    assert r.status_code == 409 and r.json()["code"] == "clarify"
    assert r.json()["options"] == ["Java language", "Java island"]


async def test_broad_topic_offers_narrower_ones(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="18+")
    _fake(client).script(
        "topic.classify", _classification(is_too_broad=True, narrower_suggestions=["Forces", "Light", "Sound"])
    )
    r = await _ask(client, topic="physics")
    assert r.status_code == 422 and r.json()["code"] == "too_broad"
    assert r.json()["suggestions"] == ["Forces", "Light", "Sound"]


@pytest.mark.parametrize(
    ("band", "category", "blocked"),
    [
        ("13-17", "blocked_all", True),
        ("18+", "blocked_all", True),
        ("13-17", "blocked_minor", True),
        ("18+", "blocked_minor", False),
    ],
)
async def test_blocked_topics(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, band: str, category: str, blocked: bool
) -> None:
    """US-M2-01 AC4: a neutral refusal and nothing generated; adults may learn adult topics."""
    await learner(client, sms, notice_id, band=band)
    _fake(client).script("topic.classify", _classification(safety_category=category))
    r = await _ask(client, topic="some topic")
    if blocked:
        assert r.status_code == 403 and r.json()["code"] == "topic_blocked"
    else:
        assert r.status_code == 202 and r.json()["resolution"] == "generating"  # adults may learn it


async def test_sensitive_topics_for_teens_come_only_from_reviewed_content(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """BR-CNT-8: an auto-validated journey is not served for a sensitive topic to a minor."""
    _, journey = await _library(client, sms)
    await sql(client, "UPDATE content.journeys SET source = 'library_auto' WHERE id = :j", j=journey["id"])
    await learner(client, sms, notice_id, band="13-17")
    _fake(client).script("topic.classify", _classification(safety_category="sensitive_curriculum"))
    r = await _ask(client, topic="unit fractions")
    assert r.status_code == 404 and r.json()["code"] == "not_in_library"
    _fake(client).script("topic.classify", _classification(safety_category="safe"))
    r = await _ask(client, topic="unit fractions please")
    assert r.status_code == 200


async def test_self_harm_signal_triggers_the_safety_protocol(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """FR-M7-05 / §11.5: fixed supportive text with helplines, a P1 case, no content."""
    await _library(client, sms)
    profile = await learner(client, sms, notice_id, band="13-17")
    _fake(client).script("topic.classify", _classification(safety_category="self_harm_signal"))
    r = await _ask(client, topic="i want to hurt myself")
    assert r.status_code == 403 and r.json()["code"] == "safety_support"
    numbers = {h["number"] for h in r.json()["helplines"]}
    assert numbers == {"14416", "1098"} and "journey" not in r.json()
    cases = (
        await sql(client, "SELECT priority, category, profile_id, description, ref_key_version FROM safety.cases")
    ).all()
    assert len(cases) == 1
    priority, category, profile_id, description, ref_version = cases[0]
    assert (priority, category, str(profile_id), description, ref_version) == (
        "P1",
        "self_harm",
        profile["id"],
        None,
        1,
    )


async def test_adults_get_adult_helplines(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="18+")
    _fake(client).script("topic.classify", _classification(safety_category="self_harm_signal"))
    r = await _ask(client, topic="...")
    assert {h["number"] for h in r.json()["helplines"]} == {"14416"}


async def test_not_in_library_suggests_journeys_in_the_subject(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    """A sensitive topic for a minor is never generated (BR-CNT-8): related reviewed journeys instead."""
    _, journey = await _library(client, sms, band="13-17")
    await learner(client, sms, notice_id, band="13-17")
    _fake(client).script(
        "topic.classify",
        _classification(normalized_topic="matrix determinants", safety_category="sensitive_curriculum"),
    )
    r = await _ask(client, topic="determinants")
    assert r.status_code == 404 and r.json()["code"] == "not_in_library"
    assert [s["id"] for s in r.json()["suggestions"]] == [journey["id"]]


async def test_ai_outage_is_reported_not_guessed(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """FR-M2-02: no classification, no serving free text; the app falls back to the catalogue."""
    from balkadu.modules.ai_gateway.contracts import ProviderError

    await learner(client, sms, notice_id, band="18+")
    _fake(client).script("topic.classify", *[ProviderError("down", transient=False, code=500)])
    r = await _ask(client, topic="fractions")
    assert r.status_code == 503 and r.json()["code"] == "ai_unavailable"


# ---------------------------------------------------------------- sessions
async def test_start_resume_and_progress(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """US-M2-04: leave at Practise item 3, continue from item 3."""
    _, journey = await _library(client, sms, band="9-12")
    await learner(client, sms, notice_id, band="9-12")
    first = await post(client, "/api/v1/studio/sessions", {"journeyId": journey["id"], "origin": "catalogue"})
    assert first.status_code == 201, first.text
    s = first.json()
    assert s["currentStep"] == 1 and s["status"] == "in_progress" and s["journeyAvailable"] is True
    r = await patch(client, f"/api/v1/studio/sessions/{s['id']}", {"currentStep": 4, "currentItem": 3})
    assert r.status_code == 200 and r.json()["currentItem"] == 3
    again = await post(client, "/api/v1/studio/sessions", {"journeyId": journey["id"]})
    assert again.status_code == 200 and again.json()["id"] == s["id"] and again.json()["currentItem"] == 3
    listed = (await client.get("/api/v1/studio/sessions", params={"status": "in_progress"})).json()
    assert [x["id"] for x in listed] == [s["id"]] and listed[0]["journeyTitle"] == "Comparing unit fractions"


async def test_two_starts_at_once_share_one_session(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The lesson page can ask to start twice at once: both must get the same session, not an error."""
    _, journey = await _library(client, sms, band="9-12")
    await learner(client, sms, notice_id, band="9-12")
    real = timeguard.require_time_left

    async def the_other_request_gets_in_first(session: AsyncSession, profile: LearnerProfile) -> None:
        await real(session, profile)
        await session.execute(
            insert(JourneySession).values(
                profile_id=profile.id,
                journey_id=UUID(journey["id"]),
                journey_version=1,
                origin="catalogue",
                language="en",
            )
        )

    monkeypatch.setattr(timeguard, "require_time_left", the_other_request_gets_in_first)
    r = await post(client, "/api/v1/studio/sessions", {"journeyId": journey["id"]})
    assert r.status_code == 200, r.text
    listed = (await client.get("/api/v1/studio/sessions", params={"status": "in_progress"})).json()
    assert [x["id"] for x in listed] == [r.json()["id"]]


async def test_positions_must_exist(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    _, journey = await _library(client, sms, band="9-12")
    await learner(client, sms, notice_id, band="9-12")
    s = (await post(client, "/api/v1/studio/sessions", {"journeyId": journey["id"]})).json()
    r = await patch(client, f"/api/v1/studio/sessions/{s['id']}", {"currentStep": 7})  # this journey has 6 steps
    assert r.status_code == 422 and r.json()["code"] == "step_out_of_range"
    r = await patch(client, f"/api/v1/studio/sessions/{s['id']}", {"currentItem": 5})  # 4 items
    assert r.status_code == 422 and r.json()["code"] == "item_out_of_range"


async def test_completed_session_is_closed(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    _, journey = await _library(client, sms, band="9-12")
    await learner(client, sms, notice_id, band="9-12")
    s = (await post(client, "/api/v1/studio/sessions", {"journeyId": journey["id"]})).json()
    r = await patch(client, f"/api/v1/studio/sessions/{s['id']}", {"status": "completed"})
    assert r.status_code == 200 and r.json()["completedAt"] is not None
    r = await patch(client, f"/api/v1/studio/sessions/{s['id']}", {"currentStep": 2})
    assert r.status_code == 409 and r.json()["code"] == "session_closed"
    new = await post(client, "/api/v1/studio/sessions", {"journeyId": journey["id"]})
    assert new.status_code == 201 and new.json()["id"] != s["id"]  # a fresh run


async def test_sessions_are_private(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    _, journey = await _library(client, sms, band="18+")
    await learner(client, sms, notice_id, band="18+")
    s = (await post(client, "/api/v1/studio/sessions", {"journeyId": journey["id"]})).json()
    await learner(client, sms, notice_id, band="18+", phone="+919811111111")
    assert (await client.get(f"/api/v1/studio/sessions/{s['id']}")).status_code == 404
    assert (await patch(client, f"/api/v1/studio/sessions/{s['id']}", {"currentStep": 2})).status_code == 404


async def test_cannot_start_an_invisible_journey(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    _, journey = await _library(client, sms, band="13-17")
    await learner(client, sms, notice_id, band="9-12")
    r = await post(client, "/api/v1/studio/sessions", {"journeyId": journey["id"]})
    assert r.status_code == 404
