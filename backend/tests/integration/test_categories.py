"""Integration tests: blocked content categories (PRD US-M4-03, Q-19)."""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

from balkadu.modules.identity.sms import CaptureSmsSender
from tests.integration.helpers import patch, post
from tests.integration.journey_fixtures import authored_journey, learner, make_staff, skill_node, sql

pytestmark = pytest.mark.integration


async def _tagged(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str, categories: list[str], *, block: list[str]
) -> dict[str, Any]:
    """Staff tag a skill and publish a 9-12 journey on it; a child whose parent blocked `block` enters child mode."""
    await make_staff(client, sms)
    node = await skill_node(client)
    r = await patch(client, f"/api/v1/admin/content/nodes/{node['id']}", {"categories": categories})
    assert r.status_code == 200, r.text
    journey = await authored_journey(client, node, band="9-12")
    profile = await learner(client, sms, notice_id, band="9-12")
    await sql(client, "UPDATE controls.child_controls SET blocked_categories = :b", b=block)
    return {"node": node, "journey": journey, "profile": profile}


async def test_staff_tag_nodes_with_known_categories(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await make_staff(client, sms)
    node = await skill_node(client)
    assert node["categories"] == []
    r = await patch(
        client,
        f"/api/v1/admin/content/nodes/{node['id']}",
        {"categories": ["war_and_conflict", "war_and_conflict", "crime_and_law"]},
    )
    assert r.status_code == 200 and r.json()["categories"] == ["war_and_conflict", "crime_and_law"]
    r = await patch(client, f"/api/v1/admin/content/nodes/{node['id']}", {"categories": ["not_a_category"]})
    assert r.status_code == 422
    r = await patch(client, f"/api/v1/admin/content/nodes/{node['id']}", {"categories": []})
    assert r.status_code == 200 and r.json()["categories"] == []


async def test_a_blocked_category_leaves_the_catalogue(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _tagged(client, sms, notice_id, ["war_and_conflict"], block=["war_and_conflict"])
    assert (await client.get("/api/v1/studio/catalogue")).json() == []
    assert (await client.get(f"/api/v1/studio/journeys/{ctx['journey']['id']}")).status_code == 404
    r = await post(client, "/api/v1/studio/sessions", {"journeyId": ctx["journey"]["id"]})
    assert r.status_code == 404
    r = await post(client, "/api/v1/studio/journeys", {"nodeId": ctx["node"]["id"]})
    assert r.status_code == 404 and r.json()["code"] == "not_in_library"


async def test_an_unrelated_block_changes_nothing(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _tagged(client, sms, notice_id, ["war_and_conflict"], block=["crime_and_law"])
    assert [j["id"] for j in (await client.get("/api/v1/studio/catalogue")).json()] == [ctx["journey"]["id"]]
    r = await post(client, "/api/v1/studio/sessions", {"journeyId": ctx["journey"]["id"]})
    assert r.status_code == 201


async def test_untagged_content_is_never_hidden(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _tagged(client, sms, notice_id, [], block=["war_and_conflict", "crime_and_law"])
    assert [j["id"] for j in (await client.get("/api/v1/studio/catalogue")).json()] == [ctx["journey"]["id"]]


async def test_blocked_skills_are_not_recommended(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _tagged(client, sms, notice_id, ["war_and_conflict"], block=[])
    url = f"/api/v1/profiles/{ctx['profile']['id']}/recommendations"
    shown = {x["nodeId"] for x in (await client.get(url)).json()["recommendations"] if x["type"] == "next"}
    assert ctx["node"]["id"] in shown
    await sql(client, "UPDATE controls.child_controls SET blocked_categories = :b", b=["war_and_conflict"])
    shown = {x["nodeId"] for x in (await client.get(url)).json()["recommendations"] if x["type"] == "next"}
    assert ctx["node"]["id"] not in shown


async def test_a_blocked_open_lesson_is_not_recommended_to_continue(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _tagged(client, sms, notice_id, ["war_and_conflict"], block=[])
    assert (await post(client, "/api/v1/studio/sessions", {"journeyId": ctx["journey"]["id"]})).status_code == 201
    url = f"/api/v1/profiles/{ctx['profile']['id']}/recommendations"
    assert any(x["type"] == "continue" for x in (await client.get(url)).json()["recommendations"])
    await sql(client, "UPDATE controls.child_controls SET blocked_categories = :b", b=["war_and_conflict"])
    assert not any(x["type"] == "continue" for x in (await client.get(url)).json()["recommendations"])
