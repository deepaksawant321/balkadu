"""Integration tests: category tags flow down the knowledge tree (Q-19, US-M4-03, migration 0021)."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from balkadu.modules.content.service import find_or_create_topic_node
from balkadu.modules.identity.sms import CaptureSmsSender
from tests.integration.helpers import patch, post
from tests.integration.journey_fixtures import authored_journey, learner, make_staff, skill_node, sql

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
async def _untag_seeded_nodes(client: AsyncClient):  # type: ignore[no-untyped-def]
    """The seeded subject nodes outlive a test; leave them untagged for the next one."""
    yield
    await sql(client, "UPDATE content.nodes SET own_categories = '{}', categories = '{}'")


WAR = "war_and_conflict"
CRIME = "crime_and_law"


async def _tag(client: AsyncClient, node_id: str, categories: list[str]) -> dict:
    r = await patch(client, f"/api/v1/admin/content/nodes/{node_id}", {"categories": categories})
    assert r.status_code == 200, r.text
    return r.json()


async def _node(client: AsyncClient, node_id: str) -> dict:
    r = await client.get(f"/api/v1/admin/content/nodes/{node_id}")
    assert r.status_code == 200, r.text
    return r.json()


async def _tree(client: AsyncClient, sms: CaptureSmsSender) -> dict:
    await make_staff(client, sms)
    skill = await skill_node(client)
    chapter = (await _node(client, skill["id"]))["parent"]
    subject = (await _node(client, chapter["id"]))["parent"]
    return {"skill": skill, "chapter": chapter, "subject": subject}


async def test_a_chapter_tag_reaches_its_skills_and_can_be_taken_back(
    client: AsyncClient, sms: CaptureSmsSender
) -> None:
    t = await _tree(client, sms)
    await _tag(client, t["chapter"]["id"], [WAR])
    skill = await _node(client, t["skill"]["id"])
    assert skill["categories"] == [] and skill["effectiveCategories"] == [WAR]  # not tagged itself, but covered
    await _tag(client, t["chapter"]["id"], [])
    assert (await _node(client, t["skill"]["id"]))["effectiveCategories"] == []


async def test_a_subject_tag_reaches_every_level_and_tags_add_up(client: AsyncClient, sms: CaptureSmsSender) -> None:
    t = await _tree(client, sms)
    await _tag(client, t["subject"]["id"], [CRIME])
    await _tag(client, t["skill"]["id"], [WAR])
    chapter = await _node(client, t["chapter"]["id"])
    skill = await _node(client, t["skill"]["id"])
    assert chapter["effectiveCategories"] == [CRIME]
    assert skill["categories"] == [WAR] and skill["effectiveCategories"] == [CRIME, WAR]
    # The skill's own tag never flows up.
    assert (await _node(client, t["subject"]["id"]))["effectiveCategories"] == [CRIME]


async def test_a_new_skill_under_a_tagged_chapter_starts_covered(client: AsyncClient, sms: CaptureSmsSender) -> None:
    t = await _tree(client, sms)
    await _tag(client, t["chapter"]["id"], [WAR])
    r = await post(
        client,
        "/api/v1/admin/content/nodes",
        {
            "kind": "skill",
            "code": "MATH.FRAC.NEW",
            "subjectCode": "maths",
            "title": {"en": "New skill"},
            "parentId": t["chapter"]["id"],
        },
    )
    assert r.status_code == 201 and r.json()["effectiveCategories"] == [WAR]


async def test_a_topic_made_on_demand_inherits_its_subjects_tags(client: AsyncClient, sms: CaptureSmsSender) -> None:
    t = await _tree(client, sms)
    await _tag(client, t["subject"]["id"], [WAR])
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        topic = await find_or_create_topic_node(s, "Battle of Panipat", "maths")
        assert topic.categories == [WAR]
        topic_id = str(topic.id)
        await s.commit()
    # Retagging the subject later reaches the topic too.
    await _tag(client, t["subject"]["id"], [CRIME])
    row = (await sql(client, "SELECT categories FROM content.nodes WHERE id = :i", i=topic_id)).one()
    assert list(row.categories) == [CRIME]


async def test_a_blocked_chapter_hides_the_lessons_of_its_skills(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    t = await _tree(client, sms)
    journey = await authored_journey(client, t["skill"], band="9-12")
    await _tag(client, t["chapter"]["id"], [WAR])  # only the chapter is tagged
    await learner(client, sms, notice_id, band="9-12")
    assert [j["id"] for j in (await client.get("/api/v1/studio/catalogue")).json()] == [journey["id"]]
    await sql(client, "UPDATE controls.child_controls SET blocked_categories = :b", b=[WAR])
    assert (await client.get("/api/v1/studio/catalogue")).json() == []
    r = await post(client, "/api/v1/studio/sessions", {"journeyId": journey["id"]})
    assert r.status_code == 404
