"""Dashboards and the weekly report data (PRD FR-M6-01…04, US-M6-01, US-M6-02).

Everything here is read from existing tables; nothing is stored. Windows are IST dates."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.family.models import LearnerProfile
from balkadu.modules.intelligence import service as intelligence
from balkadu.modules.reports.schemas import (
    ChildSummary,
    DayMinutes,
    LearnerDashboard,
    NeedsHelp,
    RecentJourney,
    SkillRef,
)
from balkadu.modules.rewards import service as rewards
from balkadu.platform.timeutil import IST, ist_today

RECENT_JOURNEYS = 5
NEEDS_HELP_MIN_SESSIONS = 3  # US-M6-02 AC1
NEEDS_HELP_BELOW = 50
MAX_TOPICS = 10
MAX_NEEDS_HELP = 5


def _bounds(start: date, end: date) -> tuple[datetime, datetime]:
    """[start 00:00, end+1 00:00) in IST."""
    return (
        datetime.combine(start, time.min, tzinfo=IST),
        datetime.combine(end + timedelta(days=1), time.min, tzinfo=IST),
    )


async def learner_dashboard(session: AsyncSession, profile: LearnerProfile) -> LearnerDashboard:
    skills = await intelligence.list_skills(session, profile.id)
    counts: dict[str, int] = {}
    for s in skills:
        counts[s.state] = counts.get(s.state, 0) + 1
    rows = (
        await session.execute(
            text(
                "SELECT s.id, s.journey_id, j.title, s.status, s.started_at, s.completed_at, "
                "s.items_scored, s.items_correct FROM studio.journey_sessions s "
                "JOIN content.journeys j ON j.id = s.journey_id WHERE s.profile_id = :p "
                "ORDER BY s.last_activity_at DESC LIMIT :n"
            ),
            {"p": profile.id, "n": RECENT_JOURNEYS},
        )
    ).all()
    explored = await session.scalar(
        text(
            "SELECT count(DISTINCT j.node_id) FROM studio.journey_sessions s "
            "JOIN content.journeys j ON j.id = s.journey_id WHERE s.profile_id = :p"
        ),
        {"p": profile.id},
    )
    return LearnerDashboard(
        rewards=await rewards.overview(session, profile.id, profile.current_band, profile.preferred_language),
        skills=skills,
        skill_counts=counts,
        recent_journeys=[
            RecentJourney(
                session_id=r.id,
                journey_id=r.journey_id,
                title=r.title,
                status=r.status,
                started_at=r.started_at,
                completed_at=r.completed_at,
                items_scored=r.items_scored,
                items_correct=r.items_correct,
            )
            for r in rows
        ],
        topics_explored=int(explored or 0),
    )


async def child_summary(session: AsyncSession, profile: LearnerProfile, end: date | None = None) -> ChildSummary:
    """The seven IST days ending on `end` (today by default)."""
    end = end or ist_today()
    start = end - timedelta(days=6)
    lo, hi = _bounds(start, end)
    p = {"p": profile.id, "lo": lo, "hi": hi}

    mastered = (
        await session.execute(
            text(
                "SELECT DISTINCT ON (t.skill_id) t.skill_id, n.title FROM intelligence.mastery_transitions t "
                "JOIN content.nodes n ON n.id = t.skill_id "
                "WHERE t.profile_id = :p AND t.to_state = 'mastered' AND t.occurred_at >= :lo AND t.occurred_at < :hi "
                "ORDER BY t.skill_id, t.occurred_at"
            ),
            p,
        )
    ).all()
    totals = (
        await session.execute(
            text(
                "SELECT count(*) FILTER (WHERE state = 'mastered') AS mastered, "
                "count(*) FILTER (WHERE state IN ('learning','practising')) AS in_progress "
                "FROM intelligence.mastery WHERE profile_id = :p AND evidence_count > 0"
            ),
            p,
        )
    ).one()
    journeys = (
        await session.execute(
            text(
                "SELECT count(*) FILTER (WHERE completed_at >= :lo AND completed_at < :hi) AS period, "
                "count(*) AS total FROM studio.journey_sessions WHERE profile_id = :p AND status = 'completed'"
            ),
            p,
        )
    ).one()
    usage = {
        r.usage_date: r
        for r in (
            await session.execute(
                text(
                    "SELECT usage_date, active_seconds, followups_used FROM metering.daily_usage "
                    "WHERE profile_id = :p AND usage_date BETWEEN :s AND :e"
                ),
                {"p": profile.id, "s": start, "e": end},
            )
        ).all()
    }
    topics = list(
        (
            await session.execute(
                text(
                    "SELECT DISTINCT j.title FROM studio.journey_sessions s "
                    "JOIN content.journeys j ON j.id = s.journey_id "
                    "WHERE s.profile_id = :p AND s.started_at >= :lo AND s.started_at < :hi ORDER BY j.title LIMIT :n"
                ),
                p | {"n": MAX_TOPICS},
            )
        ).scalars()
    )
    flags = await session.scalar(
        text("SELECT count(*) FROM safety.cases WHERE profile_id = :p AND opened_at >= :lo AND opened_at < :hi"), p
    )
    days = [start + timedelta(days=i) for i in range(7)]
    return ChildSummary(
        profile_id=profile.id,
        display_name=profile.display_name,
        band=profile.current_band,
        period_start=start,
        period_end=end,
        mastered_this_period=[SkillRef(skill_id=r.skill_id, title=r.title) for r in mastered],
        mastered_total=totals.mastered,
        in_progress=totals.in_progress,
        journeys_completed_period=journeys.period,
        journeys_completed_total=journeys.total,
        daily_minutes=[DayMinutes(date=d, minutes=(usage[d].active_seconds // 60) if d in usage else 0) for d in days],
        topics_explored=topics,
        followups_used_period=sum(u.followups_used for u in usage.values()),
        safety_flags_period=int(flags or 0),
        needs_help=await _needs_help(session, profile),
    )


async def _needs_help(session: AsyncSession, profile: LearnerProfile) -> list[NeedsHelp]:
    """Skills with at least 3 sessions of evidence and a score under 50 (US-M6-02 AC1)."""
    rows = (
        await session.execute(
            text(
                "SELECT m.skill_id, n.title, m.score, count(DISTINCT a.session_id) AS sessions, "
                "(SELECT j.id FROM content.journeys j WHERE j.node_id = m.skill_id AND j.status = 'published' "
                "   AND j.age_band = :band ORDER BY j.difficulty, j.request_count DESC LIMIT 1) AS suggested "
                "FROM intelligence.mastery m JOIN content.nodes n ON n.id = m.skill_id "
                "JOIN intelligence.evidence e ON e.profile_id = m.profile_id AND e.skill_id = m.skill_id "
                "  AND e.invalidated_at IS NULL "
                "JOIN activities.attempts a ON a.id = e.attempt_id AND a.created_at = e.attempt_created_at "
                "WHERE m.profile_id = :p AND m.score < :below AND a.session_id IS NOT NULL "
                "GROUP BY m.skill_id, n.title, m.score HAVING count(DISTINCT a.session_id) >= :min "
                "ORDER BY m.score LIMIT :n"
            ),
            {
                "p": profile.id,
                "band": profile.current_band,
                "below": NEEDS_HELP_BELOW,
                "min": NEEDS_HELP_MIN_SESSIONS,
                "n": MAX_NEEDS_HELP,
            },
        )
    ).all()
    return [
        NeedsHelp(
            skill_id=r.skill_id,
            title=r.title,
            score=float(r.score),
            sessions=r.sessions,
            suggested_journey_id=r.suggested,
        )
        for r in rows
    ]


# =============================================================================
# Weekly report (FR-M6-04)
# =============================================================================
def latest_report_end(now: datetime) -> date:
    """The Sunday this week's report is for: today if it is Sunday after 6 pm IST, else the one before."""
    local = now.astimezone(IST)
    days_back = (local.weekday() + 1) % 7  # Monday=0 … Sunday=6 → 1…0
    if days_back == 0 and local.hour < 18:
        days_back = 7
    return local.date() - timedelta(days=days_back)


async def weekly_recipients(session: AsyncSession) -> list:
    """Accounts that get a weekly report: they own or guard at least one child with the email on,
    and have not turned the weekly report or all email off."""
    return list(
        (
            await session.execute(
                text(
                    "SELECT DISTINCT a.id FROM identity.accounts a "
                    "JOIN family.learner_profiles lp ON lp.kind = 'child' AND lp.status = 'active' "
                    "  AND (lp.owner_account_id = a.id OR EXISTS ("
                    "    SELECT 1 FROM family.guardianships g "
                    "    WHERE g.profile_id = lp.id AND g.guardian_account_id = a.id)) "
                    "JOIN controls.child_controls c ON c.profile_id = lp.id AND c.weekly_email "
                    "LEFT JOIN notifications.preferences np ON np.account_id = a.id "
                    "WHERE a.email IS NOT NULL AND COALESCE(np.weekly_report, true) "
                    "  AND np.unsubscribed_all_at IS NULL"
                )
            )
        ).scalars()
    )


async def enqueue_weekly_reports(session: AsyncSession, now: datetime) -> int:
    """Queue this week's report for every recipient; idempotent by week (the dedupe key)."""
    end = latest_report_end(now)
    rows = (
        await session.execute(
            text(
                "INSERT INTO notifications.messages (account_id, channel, template, locale, params, dedupe_key) "
                "SELECT a.id, 'email', 'weekly_report.v1', COALESCE(a.locale, 'en'), "
                "jsonb_build_object('weekEnd', CAST(:e AS text)), :e "
                "FROM identity.accounts a WHERE a.id = ANY(CAST(:ids AS uuid[])) "
                "ON CONFLICT (account_id, template, dedupe_key) WHERE dedupe_key IS NOT NULL DO NOTHING RETURNING id"
            ),
            {"e": end.isoformat(), "ids": await weekly_recipients(session)},
        )
    ).all()
    return len(rows)


async def children_for_account(session: AsyncSession, account_id) -> list[LearnerProfile]:  # type: ignore[no-untyped-def]
    ids = (
        await session.execute(
            text(
                "SELECT lp.id FROM family.learner_profiles lp JOIN controls.child_controls c ON c.profile_id = lp.id "
                "WHERE lp.kind = 'child' AND lp.status = 'active' AND c.weekly_email AND (lp.owner_account_id = :a "
                "OR EXISTS (SELECT 1 FROM family.guardianships g WHERE g.profile_id = lp.id "
                "AND g.guardian_account_id = :a)) ORDER BY lp.created_at"
            ),
            {"a": account_id},
        )
    ).scalars()
    return [p for i in ids if (p := await session.get(LearnerProfile, i)) is not None]
