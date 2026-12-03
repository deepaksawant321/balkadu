"""Integration tests: report a problem (FR-M7-04, J9)."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

from balkadu.modules.identity.sms import CaptureSmsSender
from tests.integration.helpers import post
from tests.integration.journey_fixtures import learner, sql
from tests.integration.test_activities import _setup

pytestmark = pytest.mark.integration


async def _cases(client: AsyncClient) -> list:
    return list(
        await sql(
            client,
            "SELECT source, priority, category, status, target_type, profile_id, description, "
            "reporter_account_id, sla_due_at - opened_at AS sla FROM safety.cases ORDER BY opened_at",
        )
    )


async def test_a_child_reports_a_lesson_by_category(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)  # a 9-12 child in child mode
    body = {"targetType": "journey", "targetId": ctx["journey"]["id"], "category": "inappropriate_content"}
    r = await post(client, "/api/v1/reports", body)
    assert r.status_code == 201 and r.json()["created"] is True
    (case,) = await _cases(client)
    assert (case.source, case.priority, case.category, case.status) == (
        "learner_report",
        "P2",
        "inappropriate_content",
        "open",
    )
    assert str(case.profile_id) == ctx["profile"]["id"] and case.description is None
    assert round(case.sla.total_seconds()) == 24 * 3600
    again = await post(client, "/api/v1/reports", body)
    assert again.status_code == 200 and again.json() == {"caseId": r.json()["caseId"], "created": False}
    assert len(await _cases(client)) == 1


async def test_under_13s_send_no_free_text(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id, band="9-12")
    body = {"targetType": "item", "targetId": ctx["items"][1]["id"], "category": "wrong_content", "description": "x"}
    r = await post(client, "/api/v1/reports", body)
    assert r.status_code == 422 and r.json()["code"] == "free_text_not_allowed"
    assert await _cases(client) == []


async def test_a_teen_may_add_a_note(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id, band="13-17")
    body = {
        "targetType": "item",
        "targetId": ctx["items"][1]["id"],
        "category": "wrong_content",
        "description": "The second option is also right.",
    }
    r = await post(client, "/api/v1/reports", body)
    assert r.status_code == 201, r.text
    (case,) = await _cases(client)
    assert (case.priority, case.description) == ("P3", "The second option is also right.")
    assert round(case.sla.total_seconds()) == 72 * 3600


async def test_a_parent_reports_about_a_child(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    ctx = await _setup(client, sms, notice_id)
    r = await post(client, "/api/v1/session/exit-child-mode", {"pin": "4829"})
    assert r.status_code == 204
    r = await post(
        client,
        "/api/v1/reports",
        {
            "targetType": "journey",
            "targetId": ctx["journey"]["id"],
            "category": "wrong_content",
            "description": "A fraction is explained wrongly.",
            "profileId": ctx["profile"]["id"],
        },
    )
    assert r.status_code == 201, r.text
    (case,) = await _cases(client)
    assert case.source == "parent_report" and str(case.profile_id) == ctx["profile"]["id"]
    assert case.reporter_account_id is not None


async def test_unknown_target_and_other_family_are_refused(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _setup(client, sms, notice_id)
    missing = await post(
        client,
        "/api/v1/reports",
        {"targetType": "journey", "targetId": "01a23c9b-0000-7000-8000-000000000000", "category": "other"},
    )
    assert missing.status_code == 404 and missing.json()["code"] == "report_target_not_found"
    await learner(client, sms, notice_id, band="18+", phone="+919800000077")
    other = await post(
        client,
        "/api/v1/reports",
        {
            "targetType": "journey",
            "targetId": ctx["journey"]["id"],
            "category": "other",
            "profileId": ctx["profile"]["id"],
        },
    )
    assert other.status_code == 404  # someone else's child: never revealed
