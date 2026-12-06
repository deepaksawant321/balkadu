"""Review queue and safety case inbox for staff (PRD FR-P8-02, FR-P8-03, FR-P2-06).

Every action is audited with the actor. A decision on a task is the human review
(`content.library.publish` makes the journey `library_reviewed` and verifies its keys)."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.content import library
from balkadu.modules.identity.schemas import AuthContext
from balkadu.modules.review.schemas import (
    CaseClose,
    CaseInbox,
    CaseOut,
    ReviewDecision,
    ReviewQueue,
    ReviewTaskOut,
)
from balkadu.platform.audit import audit
from balkadu.platform.errors import Conflict, NotFound, Unprocessable
from balkadu.platform.timeutil import utcnow

TASK_STATUSES = ("open", "in_progress", "approved", "edited", "rejected")


# =============================================================================
# Review tasks
# =============================================================================
_TASK_SELECT = (
    "SELECT t.id, t.journey_id, t.journey_version, j.title, j.age_band AS band, j.language, j.source, j.confidence, "
    "t.reason, t.priority, t.status, t.assigned_to, t.created_at, t.decision_notes "
    "FROM content.review_tasks t JOIN content.journeys j ON j.id = t.journey_id"
)


def _task(r) -> ReviewTaskOut:  # type: ignore[no-untyped-def]
    return ReviewTaskOut(
        id=r.id,
        journey_id=r.journey_id,
        journey_version=r.journey_version,
        title=r.title,
        band=r.band,
        language=r.language,
        source=r.source,
        confidence=float(r.confidence) if r.confidence is not None else None,
        reason=r.reason,
        priority=r.priority,
        status=r.status,
        assigned_to=r.assigned_to,
        created_at=r.created_at,
        decision_notes=r.decision_notes,
    )


async def queue(session: AsyncSession, *, status: str, reason: str | None, limit: int) -> ReviewQueue:
    if status not in TASK_STATUSES:
        raise Unprocessable("Unknown status.", code="status_unknown")
    rows = (
        await session.execute(
            text(
                f"{_TASK_SELECT} WHERE t.status = :s AND (CAST(:r AS text) IS NULL OR t.reason = CAST(:r AS text)) "
                "ORDER BY t.priority, t.created_at LIMIT :n"
            ),
            {"s": status, "r": reason, "n": limit},
        )
    ).all()
    counts = (
        await session.execute(
            text("SELECT reason, count(*) FROM content.review_tasks WHERE status = 'open' GROUP BY reason")
        )
    ).all()
    return ReviewQueue(tasks=[_task(r) for r in rows], counts={r[0]: r[1] for r in counts})


async def _locked_task(session: AsyncSession, task_id: UUID):  # type: ignore[no-untyped-def]
    row = (
        await session.execute(
            text(
                "SELECT id, journey_id, journey_version, status, assigned_to FROM content.review_tasks "
                "WHERE id = :i FOR UPDATE"
            ),
            {"i": task_id},
        )
    ).first()
    if row is None:
        raise NotFound("Review task not found.", code="review_task_not_found")
    return row


async def _one(session: AsyncSession, task_id: UUID) -> ReviewTaskOut:
    r = (await session.execute(text(f"{_TASK_SELECT} WHERE t.id = :i"), {"i": task_id})).one()
    return _task(r)


async def claim(session: AsyncSession, ctx: AuthContext, task_id: UUID, request_id: str | None) -> ReviewTaskOut:
    t = await _locked_task(session, task_id)
    if t.status == "in_progress" and t.assigned_to == ctx.account_id:
        return await _one(session, task_id)
    if t.status != "open":
        raise Conflict("Someone already picked this up, or it is decided.", code="review_task_not_open")
    await session.execute(
        text("UPDATE content.review_tasks SET status = 'in_progress', assigned_to = :a WHERE id = :i"),
        {"a": ctx.account_id, "i": task_id},
    )
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action="review.claimed",
        resource_type="review_task",
        resource_ref=task_id,
        request_id=request_id,
    )
    return await _one(session, task_id)


async def decide(
    session: AsyncSession, ctx: AuthContext, task_id: UUID, body: ReviewDecision, request_id: str | None
) -> ReviewTaskOut:
    t = await _locked_task(session, task_id)
    if t.status not in ("open", "in_progress"):
        raise Conflict("This task is already decided.", code="review_task_decided")
    if t.status == "in_progress" and t.assigned_to not in (None, ctx.account_id):
        raise Conflict("Another reviewer has this task.", code="review_task_assigned")
    if body.decision == "reject" and not (body.notes or "").strip():
        raise Unprocessable("Say what is wrong, so the author can fix it.", code="notes_required")
    if body.decision == "approve":
        await library.publish(session, ctx, t.journey_id, t.journey_version, request_id)
        status = "approved"
    else:
        journey = await session.execute(
            text("SELECT status, current_version FROM content.journeys WHERE id = :i"), {"i": t.journey_id}
        )
        state, current = journey.one()
        if state == "published" and current == t.journey_version:
            await library.unpublish(session, ctx, t.journey_id, "review_rejected", request_id)
        status = "rejected"
    await session.execute(
        text(
            "UPDATE content.review_tasks SET status = :s, decided_by = :a, decided_at = :now, decision_notes = :n "
            "WHERE id = :i"
        ),
        {"s": status, "a": ctx.account_id, "now": utcnow(), "n": body.notes, "i": task_id},
    )
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action=f"review.{status}",
        resource_type="review_task",
        resource_ref=task_id,
        request_id=request_id,
    )
    return await _one(session, task_id)


# =============================================================================
# Safety cases
# =============================================================================
_CASE_SELECT = (
    "SELECT id, source, priority, category, status, target_type, target_id, description, opened_at, sla_due_at, "
    "acknowledged_at, closed_at, resolution, assigned_to FROM safety.cases"
)


def _case(r, now) -> CaseOut:  # type: ignore[no-untyped-def]
    return CaseOut(
        id=r.id,
        source=r.source,
        priority=r.priority,
        category=r.category,
        status=r.status,
        target_type=r.target_type,
        target_id=r.target_id,
        description=r.description,
        opened_at=r.opened_at,
        sla_due_at=r.sla_due_at,
        overdue=r.status in ("open", "acknowledged") and r.sla_due_at < now,
        acknowledged_at=r.acknowledged_at,
        closed_at=r.closed_at,
        resolution=r.resolution,
        assigned_to=r.assigned_to,
    )


async def inbox(session: AsyncSession, *, closed: bool, limit: int) -> CaseInbox:
    now = utcnow()
    where = "status = 'closed'" if closed else "status <> 'closed'"
    order = "closed_at DESC" if closed else "priority, sla_due_at"
    rows = (await session.execute(text(f"{_CASE_SELECT} WHERE {where} ORDER BY {order} LIMIT :n"), {"n": limit})).all()
    counts = (
        await session.execute(text("SELECT priority, count(*) FROM safety.cases WHERE status <> 'closed' GROUP BY 1"))
    ).all()
    cases = [_case(r, now) for r in rows]
    return CaseInbox(
        cases=cases,
        counts={r[0]: r[1] for r in counts},
        overdue=sum(c.overdue for c in cases),
    )


async def _locked_case(session: AsyncSession, case_id: UUID):  # type: ignore[no-untyped-def]
    row = (await session.execute(text(f"{_CASE_SELECT} WHERE id = :i FOR UPDATE"), {"i": case_id})).first()
    if row is None:
        raise NotFound("Case not found.", code="case_not_found")
    return row


async def acknowledge(session: AsyncSession, ctx: AuthContext, case_id: UUID, request_id: str | None) -> CaseOut:
    row = await _locked_case(session, case_id)
    if row.status == "closed":
        raise Conflict("This case is closed.", code="case_closed")
    if row.status == "open":
        await session.execute(
            text(
                "UPDATE safety.cases SET status = 'acknowledged', acknowledged_at = now(), assigned_to = :a "
                "WHERE id = :i"
            ),
            {"a": ctx.account_id, "i": case_id},
        )
        await audit(
            session,
            actor_type="account",
            actor_ref=ctx.account_id,
            action="case.acknowledged",
            resource_type="safety_case",
            resource_ref=case_id,
            request_id=request_id,
        )
    return _case(await _locked_case(session, case_id), utcnow())


async def close(
    session: AsyncSession, ctx: AuthContext, case_id: UUID, body: CaseClose, request_id: str | None
) -> CaseOut:
    row = await _locked_case(session, case_id)
    if row.status == "closed":
        raise Conflict("This case is already closed.", code="case_closed")
    await session.execute(
        text(
            "UPDATE safety.cases SET status = 'closed', closed_at = now(), resolution = :r, "
            "acknowledged_at = COALESCE(acknowledged_at, now()), assigned_to = COALESCE(assigned_to, :a) "
            "WHERE id = :i"
        ),
        {"r": body.resolution, "a": ctx.account_id, "i": case_id},
    )
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action="case.closed",
        resource_type="safety_case",
        resource_ref=case_id,
        request_id=request_id,
        reason_code=body.resolution,
    )
    return _case(await _locked_case(session, case_id), utcnow())
