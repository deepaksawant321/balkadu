"""Report a problem (FR-M7-04, J9): a learner or a parent flags a lesson or a question.

Becomes a `safety.cases` row for staff. Priorities and response times are [A] pending the safety
playbook: inappropriate content P2 (24 h), contact or personal data P2, wrong content and other P3
(72 h). One open case per reporter, target and category, so repeated taps don't flood the queue."""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.content import library
from balkadu.modules.family import policy
from balkadu.modules.family import service as family
from balkadu.modules.identity.schemas import AuthContext
from balkadu.modules.safety.schemas import ProblemReport, ReportAck
from balkadu.platform.config import Settings
from balkadu.platform.errors import NotFound, Unprocessable
from balkadu.platform.security import pseudonymous_ref
from balkadu.platform.timeutil import utcnow

PRIORITY = {
    "inappropriate_content": "P2",
    "contact_attempt": "P2",
    "personal_data": "P2",
    "wrong_content": "P3",
    "other": "P3",
}
SLA = {"P2": timedelta(hours=24), "P3": timedelta(hours=72)}


async def _target_exists(session: AsyncSession, target_type: str, target_id: UUID) -> bool:
    table = {"journey": "content.journeys", "item": "content.items"}[target_type]
    return (await session.execute(text(f"SELECT 1 FROM {table} WHERE id = :i"), {"i": target_id})).first() is not None  # noqa: S608


async def report_problem(session: AsyncSession, settings: Settings, ctx: AuthContext, body: ProblemReport) -> ReportAck:
    # Who is reporting: a learner (own session, or an account in child mode) or an adult.
    acting_child = ctx.kind == "learner" or ctx.child_mode
    if acting_child:
        profile = await family.current_learner(session, ctx)
        source = "learner_report"
        if body.description is not None and profile.current_band in policy.UNDER_13_BANDS:
            raise Unprocessable("Pick what is wrong from the list.", code="free_text_not_allowed")
    else:
        profile = await family.load_accessible(session, ctx, body.profile_id) if body.profile_id else None
        source = "parent_report"
    if not await _target_exists(session, body.target_type, body.target_id):
        raise NotFound("That lesson or question doesn't exist.", code="report_target_not_found")

    reporter = ctx.account_id
    existing = (
        await session.execute(
            text(
                "SELECT id FROM safety.cases WHERE source = :s AND target_type = :t AND target_id = :i "
                "AND category = :c AND status <> 'closed' "
                "AND profile_id IS NOT DISTINCT FROM :p AND reporter_account_id IS NOT DISTINCT FROM :r LIMIT 1"
            ),
            {
                "s": source,
                "t": body.target_type,
                "i": body.target_id,
                "c": body.category,
                "p": profile.id if profile else None,
                "r": reporter,
            },
        )
    ).scalar()
    if existing is not None:
        return ReportAck(case_id=existing, created=False)

    priority = PRIORITY[body.category]
    ref_version, key = settings.ref_key()
    case_id = (
        await session.execute(
            text(
                "INSERT INTO safety.cases (source, priority, category, profile_id, subject_ref, ref_key_version, "
                "reporter_account_id, target_type, target_id, description, sla_due_at) "
                "VALUES (:s, :pr, :c, :p, :ref, :v, :r, :t, :i, :d, :due) RETURNING id"
            ),
            {
                "s": source,
                "pr": priority,
                "c": body.category,
                "p": profile.id if profile else None,
                "ref": pseudonymous_ref(key, "profile", profile.id) if profile else None,
                "v": ref_version if profile else None,
                "r": reporter,
                "t": body.target_type,
                "i": body.target_id,
                "d": body.description,
                "due": utcnow() + SLA[priority],
            },
        )
    ).scalar_one()
    await _queue_content_review(session, body.target_type, body.target_id)
    return ReportAck(case_id=case_id, created=True)


async def _queue_content_review(session: AsyncSession, target_type: str, target_id: UUID) -> None:
    """A reported lesson or question is also in front of a reviewer (FR-P2-06 `learner_report`)."""
    if target_type == "journey":
        row = (
            await session.execute(
                text("SELECT id, current_version FROM content.journeys WHERE id = :i AND current_version IS NOT NULL"),
                {"i": target_id},
            )
        ).first()
    elif target_type == "item":
        row = (
            await session.execute(
                text("SELECT journey_id, journey_version FROM content.items WHERE id = :i"), {"i": target_id}
            )
        ).first()
    else:
        return
    if row is not None:
        await library.queue_review(session, row[0], row[1], "learner_report", 2)
