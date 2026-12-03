"""Dashboard routes and the weekly-report opt-out (FR-M6-01, FR-M6-02, FR-M6-04)."""

from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import text

from balkadu.modules.family import service as family
from balkadu.modules.identity.deps import AuthDep
from balkadu.modules.reports import service
from balkadu.modules.reports.schemas import ChildSummary, LearnerDashboard, WeeklyPreference
from balkadu.platform.deps import SessionDep
from balkadu.platform.errors import Forbidden, Unprocessable
from balkadu.platform.timeutil import ist_today

router = APIRouter(prefix="/api/v1", tags=["reports"])


@router.get("/profiles/{profile_id}/dashboard", response_model=LearnerDashboard, response_model_by_alias=True)
async def dashboard(profile_id: UUID, ctx: AuthDep, session: SessionDep) -> LearnerDashboard:
    """The learner's own home; a guardian may read it too."""
    profile = await family.load_accessible(session, ctx, profile_id)
    return await service.learner_dashboard(session, profile)


@router.get("/profiles/{profile_id}/summary", response_model=ChildSummary, response_model_by_alias=True)
async def child_summary(
    profile_id: UUID,
    ctx: AuthDep,
    session: SessionDep,
    end: Annotated[date | None, Query(description="Last day of the seven-day window (IST); default today")] = None,
) -> ChildSummary:
    """The parent's view of one child over seven days: guardians and the owner only (not child mode)."""
    profile = await family.load_accessible(session, ctx, profile_id, manage=True)
    if end is not None and end > ist_today():
        raise Unprocessable("The end date cannot be in the future.", code="date_in_future")
    return await service.child_summary(session, profile, end)


@router.get("/notifications/preferences", response_model=WeeklyPreference, response_model_by_alias=True)
async def get_preferences(ctx: AuthDep, session: SessionDep) -> WeeklyPreference:
    _account_only(ctx)
    on = await session.scalar(
        text(
            "SELECT weekly_report AND unsubscribed_all_at IS NULL FROM notifications.preferences WHERE account_id = :a"
        ),
        {"a": ctx.account_id},
    )
    return WeeklyPreference(weekly_report=True if on is None else bool(on))


@router.put("/notifications/preferences", response_model=WeeklyPreference, response_model_by_alias=True)
async def set_preferences(body: WeeklyPreference, ctx: AuthDep, session: SessionDep) -> WeeklyPreference:
    """Turn the weekly report on or off; the dashboard stays available either way (US-M6-01 AC3)."""
    _account_only(ctx)
    await session.execute(
        text(
            "INSERT INTO notifications.preferences (account_id, weekly_report) VALUES (:a, :w) "
            "ON CONFLICT (account_id) DO UPDATE SET weekly_report = :w, unsubscribed_all_at = NULL"
        ),
        {"a": ctx.account_id, "w": body.weekly_report},
    )
    return body


def _account_only(ctx) -> None:  # type: ignore[no-untyped-def]
    if ctx.kind == "learner" or ctx.child_mode:
        raise Forbidden("Only a parent or adult account can change this.", code="account_required")
