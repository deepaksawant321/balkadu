"""Integration tests: "Download my data" (the profile export)."""

from __future__ import annotations

import json
import re

import pytest
from httpx import AsyncClient

from balkadu.modules.family.export import EXCLUDED, SECTIONS
from balkadu.modules.identity.sms import CaptureSmsSender
from tests.integration.helpers import child_payload, login, post
from tests.integration.journey_fixtures import sql
from tests.integration.test_activities import RIGHT, _attempt, _mcq_answer, _setup

pytestmark = pytest.mark.integration

SECRET_WORDS = ("secret_hash", "pin_hash", "ip_hash", "device_hash", "token_hash", "subject_ref", "parent_ref")


async def _parent_with_data(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> dict:
    ctx = await _setup(client, sms, notice_id)
    assert (await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))).status_code == 201
    r = await post(client, "/api/v1/session/exit-child-mode", {"pin": "4829"})
    assert r.status_code == 204, r.text
    return ctx


async def test_export_holds_the_learners_data_and_no_secrets(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _parent_with_data(client, sms, notice_id)
    r = await client.get(f"/api/v1/profiles/{ctx['profile']['id']}/export")
    assert r.status_code == 200, r.text
    assert r.headers["content-disposition"].startswith('attachment; filename="balkadu-data-')
    assert "no-store" in r.headers["cache-control"]
    doc = r.json()
    assert doc["export"]["format"] == "balkadu.export.v1"
    assert doc["profile"]["display_name"] == ctx["profile"]["displayName"]
    assert doc["controls"]["profile_id"] == ctx["profile"]["id"]
    assert len(doc["consent"]) == 1 and "purposes" in doc["consent"][0]
    assert len(doc["lessonSessions"]) == 1
    assert len(doc["answers"]) == 1 and doc["answers"][0]["is_correct"] is True
    assert doc["evidence"] and doc["xp"] and doc["rewards"]["xp_total"] == 5
    assert "account" not in doc  # a child's export does not carry the parent's account
    text = json.dumps(doc)
    assert not [w for w in SECRET_WORDS if w in text]


async def test_export_is_audited(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _parent_with_data(client, sms, notice_id)
    await client.get(f"/api/v1/profiles/{ctx['profile']['id']}/export")
    n = (
        (await sql(client, "SELECT count(*) AS n FROM platform.audit_log WHERE action = 'profile.data_exported'"))
        .one()
        .n
    )
    assert n == 1


async def test_adult_export_includes_the_account_but_not_its_phone_or_staff_flags(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    await login(client, sms)
    me = (await post(client, "/api/v1/profiles/self", {"displayName": "Deepa", "preferredLanguage": "en"})).json()
    doc = (await client.get(f"/api/v1/profiles/{me['id']}/export")).json()
    assert doc["profile"]["kind"] == "self"
    assert set(doc["account"]) >= {"birth_year", "terms_version"}
    assert "is_staff" not in doc["account"] and "phone_hash" not in json.dumps(doc)


async def test_child_mode_and_other_parents_cannot_export(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    await login(client, sms)
    child = (await post(client, "/api/v1/profiles/children", child_payload(notice_id))).json()
    from tests.integration.helpers import put

    await put(client, "/api/v1/account/pin", {"pin": "4829"})
    await post(client, "/api/v1/session/active-profile", {"profileId": child["id"], "childMode": True})
    assert (await client.get(f"/api/v1/profiles/{child['id']}/export")).status_code == 403
    client.cookies.clear()
    await login(client, sms, phone="+919812345678")
    assert (await client.get(f"/api/v1/profiles/{child['id']}/export")).status_code == 404


async def test_every_table_that_names_a_profile_is_exported_or_excused(client: AsyncClient) -> None:
    """A new table with a profile column must be added to the export or excused with a reason."""
    rows = (
        await sql(
            client,
            "SELECT DISTINCT c.table_schema || '.' || c.table_name AS tbl FROM information_schema.columns c "
            "JOIN information_schema.tables x ON x.table_schema = c.table_schema AND x.table_name = c.table_name "
            "WHERE x.table_type = 'BASE TABLE' AND c.table_schema NOT IN ('pg_catalog','information_schema') "
            "AND c.column_name IN ('profile_id','learner_profile_id','active_profile_id')",
        )
    ).all()
    tables = {r.tbl for r in rows if not re.search(r"_(\d{6}|default|p\d+)$", r.tbl)}
    known = {s.table for s in SECTIONS} | set(EXCLUDED)
    # these are covered through the profile section or are not data about the learner
    known |= {"family.learner_profiles"}
    assert not (tables - known), f"add to the export or EXCLUDED: {sorted(tables - known)}"
