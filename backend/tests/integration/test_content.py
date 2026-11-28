"""Integration tests: subjects, boards and the knowledge-graph admin API."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from balkadu.main import create_app
from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.db import Database
from balkadu.platform.kv import InMemoryKV
from tests.integration.helpers import login, post, put

from tests.conftest import ORIGIN  # noqa: E402

pytestmark = pytest.mark.integration

STAFF_PHONE = "+919800000001"


async def _make_staff(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await login(client, sms, phone=STAFF_PHONE)
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        await s.execute(text("UPDATE identity.accounts SET is_staff = true WHERE phone_e164 = :p"), {"p": STAFF_PHONE})
        await s.execute(
            text(
                "INSERT INTO identity.staff_roles (account_id, role) "
                "SELECT id, 'reviewer' FROM identity.accounts WHERE phone_e164 = :p"
            ),
            {"p": STAFF_PHONE},
        )
        await s.commit()


async def _create(client: AsyncClient, body: dict) -> dict:
    r = await post(client, "/api/v1/admin/content/nodes", body)
    assert r.status_code == 201, r.text
    return r.json()


async def _fraction_tree(client: AsyncClient) -> tuple[dict, dict, dict]:
    maths = (await client.get("/api/v1/content/nodes", params={"kind": "subject", "subject": "maths"})).json()[0]
    chapter = await _create(
        client,
        {
            "kind": "chapter",
            "code": "MATH.FRAC",
            "subjectCode": "maths",
            "title": {"en": "Fractions", "mr": "अपूर्णांक"},
            "classMin": 4,
            "classMax": 6,
            "parentId": maths["id"],
        },
    )
    unit = await _create(
        client,
        {
            "kind": "skill",
            "code": "MATH.FRAC.UNIT",
            "subjectCode": "maths",
            "title": {"en": "Unit fractions"},
            "parentId": chapter["id"],
        },
    )
    compare = await _create(
        client,
        {
            "kind": "skill",
            "code": "MATH.FRAC.COMPARE_UNIT",
            "subjectCode": "maths",
            "title": {"en": "Comparing unit fractions", "hi": "इकाई भिन्नों की तुलना"},
            "parentId": chapter["id"],
        },
    )
    return chapter, unit, compare


async def test_subjects_and_boards_public(client: AsyncClient) -> None:
    r = await client.get("/api/v1/content/subjects")
    assert r.status_code == 200
    maths = next(s for s in r.json() if s["code"] == "maths")
    assert maths["name"]["mr"] == "गणित" and maths["isCuriosity"] is False
    assert r.headers["cache-control"] == "public, max-age=300"
    boards = {b["code"] for b in (await client.get("/api/v1/content/boards")).json()}
    assert {"cbse", "mh_ssc"} <= boards


async def test_admin_requires_staff_role(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await login(client, sms)
    r = await post(client, "/api/v1/admin/content/nodes", {"kind": "topic", "title": {"en": "Volcanoes"}})
    assert r.status_code == 403 and r.json()["code"] == "staff_role_required"


async def test_admin_api_hidden_when_disabled(settings, engine, sms: CaptureSmsSender, clean_db) -> None:  # type: ignore[no-untyped-def]
    settings.admin_api_enabled = False
    app = create_app(settings, db=Database(settings, engine=engine), kv=InMemoryKV(), sms=sms)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://testserver", headers={"Origin": ORIGIN}) as c:
        c.app = app  # type: ignore[attr-defined]
        await _make_staff(c, sms)
        r = await post(c, "/api/v1/admin/content/nodes", {"kind": "topic", "title": {"en": "Volcanoes"}})
        assert r.status_code == 404


async def test_build_graph_and_browse(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await _make_staff(client, sms)
    chapter, unit, compare = await _fraction_tree(client)
    r = await post(
        client,
        "/api/v1/admin/content/edges",
        {"fromNode": unit["id"], "toNode": compare["id"], "relation": "prerequisite"},
    )
    assert r.status_code == 204
    r = await put(
        client,
        f"/api/v1/admin/content/nodes/{chapter['id']}/board-tags",
        [{"boardCode": "mh_ssc", "classLevel": 5, "chapterRef": "Ch 6"}, {"boardCode": "cbse", "classLevel": 5}],
    )
    assert r.status_code == 204

    detail = (await client.get(f"/api/v1/content/nodes/{compare['id']}")).json()
    assert detail["parent"]["code"] == "MATH.FRAC"
    assert [p["code"] for p in detail["prerequisites"]] == ["MATH.FRAC.UNIT"]
    chapter_detail = (await client.get(f"/api/v1/content/nodes/{chapter['id']}")).json()
    assert {c["code"] for c in chapter_detail["children"]} == {"MATH.FRAC.UNIT", "MATH.FRAC.COMPARE_UNIT"}
    assert {(t["boardCode"], t["classLevel"]) for t in chapter_detail["boardTags"]} == {("mh_ssc", 5), ("cbse", 5)}

    by_parent = (await client.get("/api/v1/content/nodes", params={"parentId": chapter["id"]})).json()
    assert len(by_parent) == 2
    by_board = (await client.get("/api/v1/content/nodes", params={"board": "mh_ssc", "classLevel": 5})).json()
    assert [n["code"] for n in by_board] == ["MATH.FRAC"]
    assert await _count_audit(client, "content.node_created") == 3


async def _count_audit(client: AsyncClient, action: str) -> int:
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        return int(
            (
                await s.execute(text("SELECT count(*) FROM platform.audit_log WHERE action = :a"), {"a": action})
            ).scalar_one()
        )


async def test_prerequisite_cycle_rejected(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await _make_staff(client, sms)
    _, unit, compare = await _fraction_tree(client)
    await post(
        client,
        "/api/v1/admin/content/edges",
        {"fromNode": unit["id"], "toNode": compare["id"], "relation": "prerequisite"},
    )
    r = await post(
        client,
        "/api/v1/admin/content/edges",
        {"fromNode": compare["id"], "toNode": unit["id"], "relation": "prerequisite"},
    )
    assert r.status_code == 409 and r.json()["code"] == "edge_cycle"


async def test_structure_rules(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await _make_staff(client, sms)
    chapter, unit, _ = await _fraction_tree(client)
    # a chapter cannot hang under a skill
    r = await post(
        client,
        "/api/v1/admin/content/nodes",
        {"kind": "chapter", "code": "MATH.BAD", "subjectCode": "maths", "title": {"en": "Bad"}, "parentId": unit["id"]},
    )
    assert r.status_code == 422 and r.json()["code"] == "parent_kind_invalid"
    # duplicate codes
    r = await post(
        client,
        "/api/v1/admin/content/nodes",
        {
            "kind": "skill",
            "code": "MATH.FRAC.UNIT",
            "subjectCode": "maths",
            "title": {"en": "Dup"},
            "parentId": chapter["id"],
        },
    )
    assert r.status_code == 409 and r.json()["code"] == "node_exists"
    # prerequisites link skills only
    r = await post(
        client,
        "/api/v1/admin/content/edges",
        {"fromNode": chapter["id"], "toNode": unit["id"], "relation": "prerequisite"},
    )
    assert r.status_code == 422 and r.json()["code"] == "prerequisite_kind_invalid"
    # skills need a parent (schema validation)
    r = await post(
        client,
        "/api/v1/admin/content/nodes",
        {"kind": "skill", "code": "MATH.ORPHAN", "subjectCode": "maths", "title": {"en": "Orphan"}},
    )
    assert r.status_code == 422


async def test_topic_search_multilingual(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await _make_staff(client, sms)
    await _fraction_tree(client)
    await _create(client, {"kind": "topic", "subjectCode": "science", "title": {"en": "How volcanoes erupt"}})
    hits = (await client.get("/api/v1/content/topics/search", params={"q": "fraction"})).json()
    assert {h["code"] for h in hits} >= {"MATH.FRAC", "MATH.FRAC.UNIT"}
    hits = (await client.get("/api/v1/content/topics/search", params={"q": "अपूर्णांक"})).json()
    assert [h["code"] for h in hits] == ["MATH.FRAC"]
    hits = (await client.get("/api/v1/content/topics/search", params={"q": "volcano", "subject": "science"})).json()
    assert [h["title"]["en"] for h in hits] == ["How volcanoes erupt"]
    r = await client.get("/api/v1/content/topics/search", params={"q": "x"})
    assert r.status_code == 422


async def test_retired_nodes_hidden(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await _make_staff(client, sms)
    _, unit, _ = await _fraction_tree(client)
    r = await client.patch(
        f"/api/v1/admin/content/nodes/{unit['id']}",
        json={"status": "retired"},
        headers={"X-CSRF-Token": client.cookies.get("__Host-bk_csrf")},
    )
    assert r.status_code == 200 and r.json()["status"] == "retired"
    assert (await client.get(f"/api/v1/content/nodes/{unit['id']}")).status_code == 404


@pytest.mark.needs_real_postgres
async def test_database_trigger_blocks_cycles_directly(client: AsyncClient, sms: CaptureSmsSender) -> None:
    """Backstop: even bypassing the API, the DB refuses a prerequisite loop."""
    from sqlalchemy.exc import DBAPIError

    await _make_staff(client, sms)
    _, unit, compare = await _fraction_tree(client)
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        await s.execute(
            text("INSERT INTO content.node_edges (from_node, to_node, relation) VALUES (:a, :b, 'prerequisite')"),
            {"a": unit["id"], "b": compare["id"]},
        )
        with pytest.raises(DBAPIError, match="would create a cycle"):
            await s.execute(
                text("INSERT INTO content.node_edges (from_node, to_node, relation) VALUES (:a, :b, 'prerequisite')"),
                {"a": compare["id"], "b": unit["id"]},
            )
        await s.rollback()
