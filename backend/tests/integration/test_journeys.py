"""Integration tests: journey library, staff authoring and the learner's journey view
(PRD §6.2, FR-M2-12/13, BR-CNT-1…6; AI_ARCHITECTURE §3.3–§3.5, §5.1–§5.2)."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from balkadu.modules.identity.sms import CaptureSmsSender
from tests.integration.helpers import post
from tests.integration.journey_fixtures import (
    authored_journey,
    content,
    learner,
    make_staff,
    skill_node,
    sql,
)

pytestmark = pytest.mark.integration


async def _setup(client: AsyncClient, sms: CaptureSmsSender, band: str = "9-12", **kw: object) -> tuple[dict, dict]:
    await make_staff(client, sms)
    node = await skill_node(client)
    journey = await authored_journey(client, node, band=band, **kw)  # type: ignore[arg-type]
    return node, journey


# ---------------------------------------------------------------- authoring and band rules
async def test_draft_is_invisible_until_published(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await make_staff(client, sms)
    node = await skill_node(client)
    draft = await authored_journey(client, node, publish=False)
    assert draft["status"] == "draft" and draft["source"] == "staff_authored" and draft["currentVersion"] is None
    await learner(client, sms, notice_id)
    assert (await client.get("/api/v1/studio/catalogue")).json() == []
    assert (await client.get(f"/api/v1/studio/journeys/{draft['id']}")).status_code == 404


async def test_publishing_is_the_human_review(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """BR-CNT-1/3: a reviewer's publish makes the journey library_reviewed and verifies its keys."""
    _, journey = await _setup(client, sms, band="13-17")
    assert journey["status"] == "published" and journey["source"] == "library_reviewed"
    keys = {
        r[0]: r[1]
        for r in await sql(
            client, "SELECT activity_type, key_status FROM content.items WHERE journey_id = :j", j=journey["id"]
        )
    }
    assert keys["mcq"] == keys["fill_blank"] == keys["matching"] == "verified"
    assert keys["explain_back"] == "unverified"  # graded by rubric, not an answer key


@pytest.mark.parametrize(
    ("band", "change", "problem"),
    [
        (
            "9-12",
            {"cards": [{"heading": "Long", "body": "word " * 130}, {"heading": "b", "body": "short."}]},
            "120 words",
        ),
        ("13-17", {"createPrompt": None}, "create_prompt: required"),
        (
            "9-12",
            {
                "createPrompt": {
                    "type": "explain_back",
                    "question": "Why?",
                    "rubricKeyIdeas": ["a", "b"],
                    "exemplarAnswer": "Because.",
                    "difficulty": 2,
                }
            },
            "create_prompt: not used",
        ),
        (
            "5-8",
            {
                "cards": [
                    {
                        "heading": "a",
                        "body": "One two three four five six seven eight nine ten eleven twelve thirteen.",
                    },
                    {"heading": "b", "body": "Short."},
                ]
            },
            "sentences",
        ),
    ],
)
async def test_band_rules_are_enforced(
    client: AsyncClient, sms: CaptureSmsSender, band: str, change: dict, problem: str
) -> None:
    await make_staff(client, sms)
    node = await skill_node(client)
    body = content(band) | change
    r = await post(
        client,
        "/api/v1/admin/content/journeys",
        {"nodeId": node["id"], "language": "en", "ageBand": band, "difficulty": 2, "content": body},
    )
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "journey_invalid"
    assert any(problem in p for p in r.json()["problems"]), r.json()["problems"]


async def test_fill_blank_not_for_little_learners(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await make_staff(client, sms)
    node = await skill_node(client)
    body = content("5-8")
    body["items"][2] = content("9-12")["items"][2]  # a fill-in item
    r = await post(
        client,
        "/api/v1/admin/content/journeys",
        {"nodeId": node["id"], "language": "en", "ageBand": "5-8", "difficulty": 1, "content": body},
    )
    assert r.status_code == 422 and any("fill_blank" in p for p in r.json()["problems"])


@pytest.mark.parametrize(
    "item",
    [
        {"type": "mcq", "stem": "x", "options": ["a", "b"], "correctIndex": 3, "explanation": "e", "difficulty": 1},
        {
            "type": "fill_blank",
            "sentence": "No blank here",
            "answerKind": "text",
            "accepted": ["a"],
            "explanation": "e",
            "difficulty": 1,
        },
        {"type": "mcq", "stem": "x", "options": ["a", "A"], "correctIndex": 0, "explanation": "e", "difficulty": 1},
    ],
)
async def test_broken_items_rejected(client: AsyncClient, sms: CaptureSmsSender, item: dict) -> None:
    await make_staff(client, sms)
    node = await skill_node(client)
    body = content()
    body["items"][0] = item
    r = await post(
        client,
        "/api/v1/admin/content/journeys",
        {"nodeId": node["id"], "language": "en", "ageBand": "9-12", "difficulty": 2, "content": body},
    )
    assert r.status_code == 422


async def test_invalid_diagram_geometry_rejected(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await make_staff(client, sms)
    node = await skill_node(client)
    body = content()
    body["visuals"][0]["spec"]["bars"][0]["filled"] = 5  # more filled than parts (3)
    r = await post(
        client,
        "/api/v1/admin/content/journeys",
        {"nodeId": node["id"], "language": "en", "ageBand": "9-12", "difficulty": 2, "content": body},
    )
    assert r.status_code == 422


async def test_admin_view_round_trips_the_authored_content(client: AsyncClient, sms: CaptureSmsSender) -> None:
    _, journey = await _setup(client, sms, band="13-17")
    latest = journey["latestContent"]
    authored = content("13-17")
    assert latest["title"] == authored["title"] and latest["hook"] == authored["hook"]
    assert [i["type"] for i in latest["items"]] == [i["type"] for i in authored["items"]]
    assert latest["items"][0]["correctIndex"] == 0 and latest["createPrompt"]["rubricKeyIdeas"]
    assert latest["visuals"][0]["spec"]["template"] == "bar_model"


async def test_admin_routes_need_staff(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="18+", phone="+919811111111")
    r = await post(client, "/api/v1/admin/content/journeys", {})
    assert r.status_code == 403 and r.json()["code"] == "staff_role_required"


# ---------------------------------------------------------------- the learner's view
async def test_learner_view_hides_answer_keys(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    _, journey = await _setup(client, sms)
    profile = await learner(client, sms, notice_id)
    r = await client.get(f"/api/v1/studio/journeys/{journey['id']}")
    assert r.status_code == 200, r.text
    view = r.json()
    assert [s["kind"] for s in view["steps"]] == [
        "discover",
        "understand",
        "visualise",
        "practise",
        "evaluate",
        "recommend",
    ]
    assert view["steps"][1]["cards"][0]["keyTerms"][0]["term"] == "fraction"
    flat = str(view["items"])
    for secret in ("correctIndex", "accepted", "distractorRationales", "explanation", "pairs"):
        assert secret not in flat
    mcq = view["items"][0]
    assert sorted(mcq["prompt"]["options"]) == ["1/3", "1/4", "1/5"] and mcq["scored"] is True
    matching = next(i for i in view["items"] if i["type"] == "matching")
    assert sorted(matching["prompt"]["right"]) == ["half", "quarter"] and "left" in matching["prompt"]
    assert view["aiLabel"] is None  # written by staff, not a model
    # The shuffle is stable for this learner (scoring maps answers back with the same order).
    again = (await client.get(f"/api/v1/studio/journeys/{journey['id']}")).json()
    assert again["items"][0]["prompt"]["options"] == mcq["prompt"]["options"]
    assert profile["band"] == "9-12"


async def test_other_bands_cannot_open_it(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """Journeys are levelled per band (PRD §4.1)."""
    _, journey = await _setup(client, sms)
    await learner(client, sms, notice_id, band="18+", phone="+919811111111")
    assert (await client.get(f"/api/v1/studio/journeys/{journey['id']}")).status_code == 404
    assert (await client.get("/api/v1/studio/catalogue")).json() == []


async def test_english_fallback_is_labelled(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await _setup(client, sms)
    await learner(client, sms, notice_id, language="mr")
    items = (await client.get("/api/v1/studio/catalogue")).json()
    assert len(items) == 1 and items[0]["languageFallback"] is True


async def test_ai_labels(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """FR-M2-12: "Made with AI · reviewed" for reviewed AI content, "Made with AI" otherwise."""
    _, journey = await _setup(client, sms, band="13-17")
    await sql(client, "UPDATE content.journey_versions SET model = 'gemini-x' WHERE journey_id = :j", j=journey["id"])
    await learner(client, sms, notice_id, band="13-17")
    assert (await client.get(f"/api/v1/studio/journeys/{journey['id']}")).json()["aiLabel"] == "ai_reviewed"
    await sql(client, "UPDATE content.journeys SET source = 'library_auto' WHERE id = :j", j=journey["id"])
    assert (await client.get(f"/api/v1/studio/journeys/{journey['id']}")).json()["aiLabel"] == "ai"


async def test_under_13s_never_see_auto_content(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """BR-CNT-1 / D-012, checked in the API as well as by the database CHECK."""
    _, journey = await _setup(client, sms, band="13-17")
    await learner(client, sms, notice_id, band="9-12")
    assert (await client.get(f"/api/v1/studio/journeys/{journey['id']}")).status_code == 404


# ---------------------------------------------------------------- versions and unpublishing
async def test_new_version_keeps_open_sessions_on_theirs(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    _node, journey = await _setup(client, sms)
    staff_cookies = dict(client.cookies)
    await learner(client, sms, notice_id)
    started = await post(client, "/api/v1/studio/sessions", {"journeyId": journey["id"]})
    assert started.status_code == 201 and started.json()["journeyVersion"] == 1
    learner_cookies = dict(client.cookies)

    client.cookies.clear()
    client.cookies.update(staff_cookies)
    r = await post(
        client,
        f"/api/v1/admin/content/journeys/{journey['id']}/versions",
        {"content": content(title="Comparing unit fractions (revised)")},
    )
    assert r.status_code == 201, r.text
    assert [v["version"] for v in r.json()["versions"]] == [1, 2]
    assert (
        await post(client, f"/api/v1/admin/content/journeys/{journey['id']}/publish", {"version": 2})
    ).status_code == 200

    client.cookies.clear()
    client.cookies.update(learner_cookies)
    assert (await client.get(f"/api/v1/studio/journeys/{journey['id']}")).json()["version"] == 2
    pinned = await client.get(f"/api/v1/studio/journeys/{journey['id']}", params={"version": 1})
    assert pinned.status_code == 200 and pinned.json()["title"] == "Comparing unit fractions"
    resumed = await post(client, "/api/v1/studio/sessions", {"journeyId": journey["id"]})
    assert resumed.status_code == 200 and resumed.json()["journeyVersion"] == 1


async def test_unpublished_journey_keeps_progress(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """Edge case: "Library journey unpublished mid-journey" → progress saved, flagged unavailable."""
    _, journey = await _setup(client, sms)
    staff_cookies = dict(client.cookies)
    await learner(client, sms, notice_id)
    s = (await post(client, "/api/v1/studio/sessions", {"journeyId": journey["id"]})).json()
    learner_cookies = dict(client.cookies)

    client.cookies.clear()
    client.cookies.update(staff_cookies)
    r = await post(client, f"/api/v1/admin/content/journeys/{journey['id']}/unpublish", {"reason": "content_error"})
    assert r.status_code == 200 and r.json()["status"] == "unpublished"

    client.cookies.clear()
    client.cookies.update(learner_cookies)
    assert (await client.get("/api/v1/studio/catalogue")).json() == []
    assert (await client.get(f"/api/v1/studio/sessions/{s['id']}")).json()["journeyAvailable"] is False
    assert (await client.get(f"/api/v1/studio/journeys/{journey['id']}", params={"version": 1})).status_code == 200


async def test_popular_auto_journey_enters_review(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    """BR-CNT-5: requested 3 times → human review queue (once)."""
    node, journey = await _setup(client, sms, band="13-17")
    await sql(client, "UPDATE content.journeys SET source = 'library_auto' WHERE id = :j", j=journey["id"])
    await learner(client, sms, notice_id, band="13-17")
    for _ in range(4):
        r = await post(client, "/api/v1/studio/journeys", {"nodeId": node["id"]})
        assert r.status_code == 200, r.text
    tasks = (await sql(client, "SELECT reason FROM content.review_tasks WHERE journey_id = :j", j=journey["id"])).all()
    assert [t[0] for t in tasks] == ["popular"]


# ---------------------------------------------------------------- staff lists
async def test_staff_can_list_journeys_and_draft_nodes(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await make_staff(client, sms)
    node = await skill_node(client)
    draft = await authored_journey(client, node, publish=False)
    live = await authored_journey(client, node, band="13-17")

    everything = (await client.get("/api/v1/admin/content/journeys")).json()
    assert {j["id"] for j in everything} == {draft["id"], live["id"]}
    mine = (await client.get("/api/v1/admin/content/journeys", params={"nodeId": node["id"], "status": "draft"})).json()
    assert [j["id"] for j in mine] == [draft["id"]]
    assert {"id", "nodeId", "title", "band", "status", "currentVersion", "requestCount"} <= set(mine[0])

    r = await post(
        client, "/api/v1/admin/content/nodes", {"kind": "topic", "title": {"en": "Volcanoes"}, "status": "draft"}
    )
    assert r.status_code == 201
    topic_id = r.json()["id"]
    public = (await client.get("/api/v1/content/nodes", params={"kind": "topic"})).json()
    assert topic_id not in {n["id"] for n in public}
    staff = (await client.get("/api/v1/admin/content/nodes", params={"kind": "topic", "status": "draft"})).json()
    assert topic_id in {n["id"] for n in staff}
    assert (await client.get(f"/api/v1/admin/content/nodes/{topic_id}")).status_code == 200
    assert (await client.get(f"/api/v1/content/nodes/{topic_id}")).status_code == 404


async def test_staff_lists_are_not_for_learners(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id)
    for path in ("/api/v1/admin/content/journeys", "/api/v1/admin/content/nodes"):
        assert (await client.get(path)).status_code in (401, 403)
