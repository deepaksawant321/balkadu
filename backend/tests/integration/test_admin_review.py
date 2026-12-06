"""Integration tests: staff review queue and safety case inbox (PRD FR-P8-02, FR-P8-03, FR-P2-06)."""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

from balkadu.modules.content import library
from balkadu.modules.identity.sms import CaptureSmsSender
from tests.integration.helpers import post
from tests.integration.journey_fixtures import authored_journey, learner, make_staff, skill_node, sql
from tests.integration.test_activities import RIGHT, _attempt, _mcq_answer, _setup

pytestmark = pytest.mark.integration


async def _journey(client: AsyncClient, sms: CaptureSmsSender, band: str = "9-12") -> dict[str, Any]:
    await make_staff(client, sms)
    node = await skill_node(client)
    return await authored_journey(client, node, band=band)


async def _task(client: AsyncClient, journey_id: str, reason: str = "popular", priority: int = 3) -> None:
    await sql(
        client,
        "INSERT INTO content.review_tasks (journey_id, journey_version, reason, priority) VALUES (:j, 1, :r, :p)",
        j=journey_id,
        r=reason,
        p=priority,
    )


async def _audit(client: AsyncClient, action: str) -> int:
    return (await sql(client, "SELECT count(*) FROM platform.audit_log WHERE action = :a", a=action)).scalar_one()


async def test_queue_lists_by_priority_with_counts(client: AsyncClient, sms: CaptureSmsSender) -> None:
    j = await _journey(client, sms)
    await _task(client, j["id"], "popular", 3)
    await sql(client, "UPDATE content.review_tasks SET status = 'approved', decided_at = now()")
    await _task(client, j["id"], "low_confidence", 2)
    r = await client.get("/api/v1/admin/review/tasks")
    assert r.status_code == 200, r.text
    body = r.json()
    (t,) = body["tasks"]
    assert (t["reason"], t["priority"], t["status"], t["title"]) == ("low_confidence", 2, "open", j["title"])
    assert body["counts"] == {"low_confidence": 1}
    assert (await client.get("/api/v1/admin/review/tasks", params={"status": "bogus"})).status_code == 422
    assert (await client.get("/api/v1/admin/review/tasks", params={"reason": "popular"})).json()["tasks"] == []


async def test_a_reviewer_claims_then_approves(client: AsyncClient, sms: CaptureSmsSender) -> None:
    j = await _journey(client, sms, band="13-17")
    await sql(client, "UPDATE content.journeys SET source = 'library_auto'")
    await _task(client, j["id"], "quality_sample", 4)
    (t,) = (await client.get("/api/v1/admin/review/tasks")).json()["tasks"]
    r = await post(client, f"/api/v1/admin/review/tasks/{t['id']}/claim", {})
    assert r.status_code == 200 and r.json()["status"] == "in_progress" and r.json()["assignedTo"]
    assert (await post(client, f"/api/v1/admin/review/tasks/{t['id']}/claim", {})).status_code == 200  # same person
    r = await post(client, f"/api/v1/admin/review/tasks/{t['id']}/decision", {"decision": "approve", "notes": "ok"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "approved" and r.json()["source"] == "library_reviewed"
    assert await _audit(client, "review.approved") == 1
    r = await post(client, f"/api/v1/admin/review/tasks/{t['id']}/decision", {"decision": "approve"})
    assert r.status_code == 409 and r.json()["code"] == "review_task_decided"


async def test_rejecting_takes_the_journey_down_and_needs_notes(client: AsyncClient, sms: CaptureSmsSender) -> None:
    j = await _journey(client, sms)
    await _task(client, j["id"], "learner_report", 2)
    (t,) = (await client.get("/api/v1/admin/review/tasks")).json()["tasks"]
    r = await post(client, f"/api/v1/admin/review/tasks/{t['id']}/decision", {"decision": "reject"})
    assert r.status_code == 422 and r.json()["code"] == "notes_required"
    r = await post(
        client, f"/api/v1/admin/review/tasks/{t['id']}/decision", {"decision": "reject", "notes": "Question 2 is wrong"}
    )
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    assert (await sql(client, "SELECT status FROM content.journeys")).scalar_one() == "unpublished"
    assert await _audit(client, "review.rejected") == 1


async def test_another_reviewers_task_cannot_be_taken(client: AsyncClient, sms: CaptureSmsSender) -> None:
    j = await _journey(client, sms)
    await _task(client, j["id"])
    await sql(
        client,
        "INSERT INTO identity.accounts (phone_e164, birth_year, terms_version, terms_accepted_at) "
        "SELECT '+919800000077', birth_year, terms_version, now() FROM identity.accounts LIMIT 1",
    )
    await sql(
        client,
        "UPDATE content.review_tasks SET status = 'in_progress', "
        "assigned_to = (SELECT id FROM identity.accounts WHERE phone_e164 = '+919800000077')",
    )
    (t,) = (await client.get("/api/v1/admin/review/tasks", params={"status": "in_progress"})).json()["tasks"]
    r = await post(client, f"/api/v1/admin/review/tasks/{t['id']}/claim", {})
    assert r.status_code == 409 and r.json()["code"] == "review_task_not_open"
    r = await post(client, f"/api/v1/admin/review/tasks/{t['id']}/decision", {"decision": "approve"})
    assert r.status_code == 409 and r.json()["code"] == "review_task_assigned"


async def test_a_report_puts_the_lesson_in_front_of_a_reviewer(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _setup(client, sms, notice_id)
    body = {"targetType": "journey", "targetId": ctx["journey"]["id"], "category": "wrong_content"}
    assert (await post(client, "/api/v1/reports", body)).status_code == 201
    await post(client, "/api/v1/reports", body | {"category": "other"})  # a second report: still one open task
    rows = list(await sql(client, "SELECT reason, priority, status FROM content.review_tasks"))
    assert [(r.reason, r.priority, r.status) for r in rows] == [("learner_report", 2, "open")]


async def test_a_wrong_answer_report_queues_the_lesson_too(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    ctx = await _setup(client, sms, notice_id)
    await _attempt(client, ctx, 1, _mcq_answer(ctx, 1, RIGHT))
    r = await post(client, f"/api/v1/activities/items/{ctx['items'][1]['id']}/reports", {"sessionId": ctx["session"]})
    assert r.status_code == 201, r.text
    assert (await sql(client, "SELECT reason FROM content.review_tasks")).scalar_one() == "learner_report"


async def test_low_confidence_generated_journeys_are_queued(client: AsyncClient, sms: CaptureSmsSender) -> None:
    j = await _journey(client, sms)
    sm = client.app.state.db.sessionmaker  # type: ignore[attr-defined]
    from uuid import UUID

    async with sm() as s:
        await library.queue_review(s, UUID(j["id"]), 1, "low_confidence", 2)
        await library.queue_review(s, UUID(j["id"]), 1, "popular", 3)  # same version: the first task stays
        await s.commit()
    rows = list(await sql(client, "SELECT reason FROM content.review_tasks"))
    assert [r.reason for r in rows] == ["low_confidence"]
    assert library.LOW_CONFIDENCE == 0.8


async def test_review_needs_a_reviewer(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await _setup(client, sms, notice_id)  # a child's session
    assert (await client.get("/api/v1/admin/review/tasks")).status_code == 403


# ----------------------------------------------------------------------------- cases
async def _moderator(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await make_staff(client, sms)
    await sql(
        client,
        "INSERT INTO identity.staff_roles (account_id, role) "
        "SELECT id, 'moderator' FROM identity.accounts WHERE is_staff ON CONFLICT DO NOTHING",
    )


async def _case(client: AsyncClient, priority: str, category: str, due: str = "1 hour") -> str:
    return str(
        (
            await sql(
                client,
                "INSERT INTO safety.cases (source, priority, category, sla_due_at) "
                "VALUES ('staff', :p, :c, now() + CAST(:due AS interval)) RETURNING id",
                due=due,
                p=priority,
                c=category,
            )
        ).scalar_one()
    )


async def test_inbox_orders_by_priority_and_flags_overdue(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await _moderator(client, sms)
    await _case(client, "P3", "other", "48 hours")
    p1 = await _case(client, "P1", "self_harm", "-30 minutes")
    await _case(client, "P2", "inappropriate_content", "10 hours")
    r = await client.get("/api/v1/admin/cases")
    assert r.status_code == 200, r.text
    body = r.json()
    assert [c["priority"] for c in body["cases"]] == ["P1", "P2", "P3"]
    assert body["cases"][0]["id"] == p1 and body["cases"][0]["overdue"] is True
    assert body["overdue"] == 1 and body["counts"] == {"P1": 1, "P2": 1, "P3": 1}


async def test_acknowledge_then_close_with_a_resolution(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await _moderator(client, sms)
    case_id = await _case(client, "P2", "inappropriate_content")
    r = await post(client, f"/api/v1/admin/cases/{case_id}/acknowledge", {})
    assert r.status_code == 200 and r.json()["status"] == "acknowledged" and r.json()["acknowledgedAt"]
    assert (await post(client, f"/api/v1/admin/cases/{case_id}/acknowledge", {})).status_code == 200  # idempotent
    assert await _audit(client, "case.acknowledged") == 1
    assert (await post(client, f"/api/v1/admin/cases/{case_id}/close", {"resolution": "nonsense"})).status_code == 422
    r = await post(client, f"/api/v1/admin/cases/{case_id}/close", {"resolution": "content_unpublished"})
    assert r.status_code == 200 and r.json()["status"] == "closed" and r.json()["resolution"] == "content_unpublished"
    assert (await post(client, f"/api/v1/admin/cases/{case_id}/close", {"resolution": "other"})).status_code == 409
    assert (await client.get("/api/v1/admin/cases")).json()["cases"] == []
    assert len((await client.get("/api/v1/admin/cases", params={"closed": True})).json()["cases"]) == 1


async def test_closing_an_unacknowledged_case_records_who_and_when(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await _moderator(client, sms)
    case_id = await _case(client, "P3", "other")
    r = await post(client, f"/api/v1/admin/cases/{case_id}/close", {"resolution": "no_issue"})
    assert r.status_code == 200 and r.json()["acknowledgedAt"] and r.json()["assignedTo"]


async def test_the_inbox_is_for_moderators(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await make_staff(client, sms)  # a reviewer only
    assert (await client.get("/api/v1/admin/cases")).status_code == 403


async def test_a_case_that_does_not_exist(client: AsyncClient, sms: CaptureSmsSender) -> None:
    await _moderator(client, sms)
    r = await post(client, "/api/v1/admin/cases/00000000-0000-4000-8000-000000000000/acknowledge", {})
    assert r.status_code == 404 and r.json()["code"] == "case_not_found"
    assert learner  # imported for fixtures symmetry
