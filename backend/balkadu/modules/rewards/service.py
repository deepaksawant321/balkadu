"""Rewards: the XP ledger, levels, badges, weekly goal and streak (PRD M5).

Rules worth knowing:
- XP is awarded once per (profile, reason, source), only for learning events, clipped to the daily
  cap (BR-RWD-2). The database trigger enforces the cap too, but PGlite cannot survive its RAISE,
  so the service checks first and the trigger stays the backstop.
- Awards lock the profile's `profile_rewards` row, which serialises them per profile.
- When an item is reported wrong, its XP is reversed with correction rows; the ledger is never
  updated. Under-13s keep their level floor (the displayed level never drops).
- Awards and badge grants are collected on the request's session (`take_xp`, `take_badges`) so the
  caller can report them in its response."""

from __future__ import annotations

from datetime import date
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.rewards import rules
from balkadu.modules.rewards.schemas import (
    BadgeOut,
    DailyXp,
    LevelOut,
    RewardsOut,
    StreakOut,
    WeeklyGoalOut,
)
from balkadu.platform.errors import NotFound, Unprocessable
from balkadu.platform.timeutil import ist_today

_XP_KEY = "rewards.xp"
_BADGE_KEY = "rewards.badges"


def take_xp(session: AsyncSession) -> int:
    return int(session.info.pop(_XP_KEY, 0))


def take_badges(session: AsyncSession) -> list[str]:
    return list(session.info.pop(_BADGE_KEY, []))


async def _lock(session: AsyncSession, profile_id: UUID) -> None:
    await session.execute(
        text("INSERT INTO rewards.profile_rewards (profile_id) VALUES (:p) ON CONFLICT (profile_id) DO NOTHING"),
        {"p": profile_id},
    )
    await session.execute(
        text("SELECT 1 FROM rewards.profile_rewards WHERE profile_id = :p FOR UPDATE"), {"p": profile_id}
    )


async def _daily_cap(session: AsyncSession) -> int:
    value = (
        await session.execute(text("SELECT value #>> '{}' FROM platform.config WHERE key = 'rewards.daily_xp_cap'"))
    ).scalar()
    return int(value) if value is not None else rules.DAILY_XP_CAP_DEFAULT


# =============================================================================
# XP
# =============================================================================
async def award(
    session: AsyncSession,
    profile_id: UUID,
    reason: str,
    source_type: str,
    source_id: UUID,
    ist_date: date,
) -> int:
    """Award XP for a learning event; returns the XP actually added (0 if already awarded or capped)."""
    amount = rules.XP_AMOUNTS[reason]
    await _lock(session, profile_id)
    done = (
        await session.execute(
            text("SELECT 1 FROM rewards.xp_ledger WHERE profile_id = :p AND reason = :r AND source_id = :s"),
            {"p": profile_id, "r": reason, "s": source_id},
        )
    ).first()
    if done is not None:
        return 0
    earned = (
        await session.execute(
            text(
                "SELECT COALESCE(sum(amount), 0) FROM rewards.xp_ledger "
                "WHERE profile_id = :p AND ist_date = :d AND amount > 0"
            ),
            {"p": profile_id, "d": ist_date},
        )
    ).scalar_one()
    granted = min(amount, await _daily_cap(session) - int(earned))
    if granted <= 0:
        return 0
    await session.execute(
        text(
            "INSERT INTO rewards.xp_ledger (profile_id, ist_date, amount, reason, source_type, source_id) "
            "VALUES (:p, :d, :a, :r, :st, :s)"
        ),
        {"p": profile_id, "d": ist_date, "a": granted, "r": reason, "st": source_type, "s": source_id},
    )
    session.info[_XP_KEY] = session.info.get(_XP_KEY, 0) + granted
    return granted


async def reverse_item_xp(session: AsyncSession, profile_id: UUID, attempt_ids: list[UUID]) -> int:
    """XP for these attempts is taken back with correction rows (an invalidated item, US-M3-04)."""
    if not attempt_ids:
        return 0
    await _lock(session, profile_id)
    rows = (
        await session.execute(
            text(
                "SELECT l.id, l.amount, l.ist_date FROM rewards.xp_ledger l "
                "WHERE l.profile_id = :p AND l.source_id = ANY(:ids) "
                "AND l.reason IN ('item_correct_first', 'item_correct_second', 'explain_back') "
                "AND NOT EXISTS (SELECT 1 FROM rewards.xp_ledger c WHERE c.reverses_id = l.id)"
            ),
            {"p": profile_id, "ids": attempt_ids},
        )
    ).all()
    total = 0
    for row in rows:
        await session.execute(
            text(
                "INSERT INTO rewards.xp_ledger (profile_id, ist_date, amount, reason, source_type, source_id, "
                "reverses_id) VALUES (:p, :d, :a, 'correction', 'ledger', :s, :r)"
            ),
            {"p": profile_id, "d": row.ist_date, "a": -row.amount, "s": uuid4(), "r": row.id},
        )
        total += row.amount
    return total


# =============================================================================
# Settling a learning event: streak, weekly goal, badges
# =============================================================================
async def _step_streak(session: AsyncSession, profile_id: UUID, today: date) -> None:
    await session.execute(
        text("INSERT INTO rewards.streaks (profile_id) VALUES (:p) ON CONFLICT (profile_id) DO NOTHING"),
        {"p": profile_id},
    )
    row = (
        await session.execute(
            text(
                "SELECT current_days, longest_days, last_active_date, freezes_available "
                "FROM rewards.streaks WHERE profile_id = :p FOR UPDATE"
            ),
            {"p": profile_id},
        )
    ).one()
    s = rules.step_streak(
        rules.Streak(row.current_days, row.longest_days, row.last_active_date, row.freezes_available), today
    )
    await session.execute(
        text(
            "UPDATE rewards.streaks SET current_days = :c, longest_days = :l, last_active_date = :d, "
            "freezes_available = :f WHERE profile_id = :p"
        ),
        {"c": s.current, "l": s.longest, "d": s.last_active, "f": s.freezes, "p": profile_id},
    )


async def _goal_row(session: AsyncSession, profile_id: UUID, band: str, week: date) -> tuple[int, int]:
    """(target, achieved) for the week, created on first use; the target carries over from the last week."""
    existing = (
        await session.execute(
            text("SELECT target, achieved FROM rewards.weekly_goals WHERE profile_id = :p AND week_start = :w"),
            {"p": profile_id, "w": week},
        )
    ).first()
    if existing is not None:
        return existing.target, existing.achieved
    last = (
        await session.execute(
            text("SELECT target FROM rewards.weekly_goals WHERE profile_id = :p ORDER BY week_start DESC LIMIT 1"),
            {"p": profile_id},
        )
    ).scalar()
    target = int(last) if last is not None else rules.GOAL_DEFAULT[band]
    await session.execute(
        text("INSERT INTO rewards.weekly_goals (profile_id, week_start, target) VALUES (:p, :w, :t)"),
        {"p": profile_id, "w": week, "t": target},
    )
    return target, 0


async def journey_completed(session: AsyncSession, profile_id: UUID, band: str, today: date) -> None:
    """Count a completed journey toward this week's goal (FR-M5-05)."""
    week = rules.week_start(today)
    target, achieved = await _goal_row(session, profile_id, band, week)
    achieved += 1
    await session.execute(
        text(
            "UPDATE rewards.weekly_goals SET achieved = :a, "
            "achieved_at = CASE WHEN achieved_at IS NULL AND :a >= :t THEN now() ELSE achieved_at END "
            "WHERE profile_id = :p AND week_start = :w"
        ),
        {"a": achieved, "t": target, "p": profile_id, "w": week},
    )


async def settle(session: AsyncSession, profile_id: UUID, band: str, today: date) -> list[str]:
    """After a learning event: advance the streak (13+ only) and grant any badges now earned."""
    if band in rules.STREAK_BANDS:
        await _step_streak(session, profile_id, today)
    return await evaluate_badges(session, profile_id, band)


# =============================================================================
# Badges
# =============================================================================
_METRICS = {
    "journeys_completed": (
        "SELECT count(*) FROM studio.journey_sessions WHERE profile_id = :p AND status = 'completed'"
    ),
    "skills_mastered": (
        "SELECT count(*) FROM intelligence.mastery m JOIN content.nodes n ON n.id = m.skill_id "
        "WHERE m.profile_id = :p AND m.mastered_at IS NOT NULL "
        "AND (CAST(:subject AS text) IS NULL OR n.subject_code = :subject)"
    ),
    "distinct_subjects": (
        "SELECT count(DISTINCT n.subject_code) FROM studio.journey_sessions s "
        "JOIN content.journeys j ON j.id = s.journey_id JOIN content.nodes n ON n.id = j.node_id "
        "WHERE s.profile_id = :p AND s.status = 'completed' AND n.subject_code IS NOT NULL"
    ),
    "reviews_completed": (
        "SELECT count(*) FROM rewards.xp_ledger WHERE profile_id = :p AND reason = 'review_completed'"
    ),
    "explain_back_score": (
        "SELECT count(*) FROM activities.gradings g JOIN activities.attempts a "
        "ON a.id = g.attempt_id AND a.created_at = g.attempt_created_at "
        "WHERE a.profile_id = :p AND g.counted AND g.rubric_score >= :score"
    ),
    "distinct_languages": (
        "SELECT count(DISTINCT language) FROM studio.journey_sessions WHERE profile_id = :p AND status = 'completed'"
    ),
    "weekly_goals_met": ("SELECT count(*) FROM rewards.weekly_goals WHERE profile_id = :p AND achieved_at IS NOT NULL"),
    "perfect_journey": (
        "SELECT count(*) FROM studio.journey_sessions s WHERE s.profile_id = :p AND s.status = 'completed' "
        "AND s.items_scored >= 3 AND s.items_correct = s.items_scored AND NOT EXISTS "
        "(SELECT 1 FROM activities.attempts a WHERE a.session_id = s.id AND a.attempt_no = 2)"
    ),
    "parent_journey": (
        "SELECT CASE WHEN EXISTS (SELECT 1 FROM family.guardianships g WHERE g.guardian_account_id = "
        "(SELECT owner_account_id FROM family.learner_profiles WHERE id = :p)) THEN "
        "(SELECT count(*) FROM studio.journey_sessions WHERE profile_id = :p AND status = 'completed') ELSE 0 END"
    ),
}


async def _metric(session: AsyncSession, profile_id: UUID, criteria: dict) -> int:
    sql = _METRICS.get(criteria["type"])
    if sql is None:
        return 0  # an unknown criterion never awards
    params: dict = {"p": profile_id}
    if criteria["type"] == "skills_mastered":
        params["subject"] = criteria.get("subject")
    if criteria["type"] == "explain_back_score":
        params["score"] = criteria.get("score", 3)
    return int((await session.execute(text(sql), params)).scalar_one())


async def evaluate_badges(session: AsyncSession, profile_id: UUID, band: str) -> list[str]:
    catalogue = (
        await session.execute(
            text(
                "SELECT b.code, b.criteria FROM rewards.badges b WHERE b.active AND :band = ANY(b.bands) "
                "AND NOT EXISTS (SELECT 1 FROM rewards.profile_badges pb "
                "WHERE pb.profile_id = :p AND pb.badge_code = b.code) ORDER BY b.sort_order"
            ),
            {"band": band, "p": profile_id},
        )
    ).all()
    granted: list[str] = []
    for code, criteria in catalogue:
        if await _metric(session, profile_id, criteria) >= criteria.get("count", 1):
            inserted = (
                await session.execute(
                    text(
                        "INSERT INTO rewards.profile_badges (profile_id, badge_code) VALUES (:p, :c) "
                        "ON CONFLICT DO NOTHING RETURNING badge_code"
                    ),
                    {"p": profile_id, "c": code},
                )
            ).first()
            if inserted is not None:
                granted.append(code)
    if granted:
        session.info[_BADGE_KEY] = [*session.info.get(_BADGE_KEY, []), *granted]
    return granted


async def mark_badge_seen(session: AsyncSession, profile_id: UUID, code: str) -> None:
    done = await session.execute(
        text(
            "UPDATE rewards.profile_badges SET seen_at = COALESCE(seen_at, now()) "
            "WHERE profile_id = :p AND badge_code = :c RETURNING 1"
        ),
        {"p": profile_id, "c": code},
    )
    if done.first() is None:
        raise NotFound("You haven't earned that badge.", code="badge_not_earned")


# =============================================================================
# Reads and goal editing
# =============================================================================
async def overview(session: AsyncSession, profile_id: UUID, band: str, language: str) -> RewardsOut:
    today = ist_today()
    bal = (
        await session.execute(
            text("SELECT xp_total, level, level_floor FROM rewards.profile_rewards WHERE profile_id = :p"),
            {"p": profile_id},
        )
    ).first()
    xp, level, floor = (bal.xp_total, bal.level, bal.level_floor) if bal else (0, 1, 1)
    shown = rules.displayed_level(band, level, floor)
    prog = rules.progress(xp)
    earned_today = (
        await session.execute(
            text(
                "SELECT COALESCE(sum(amount), 0) FROM rewards.xp_ledger "
                "WHERE profile_id = :p AND ist_date = :d AND amount > 0"
            ),
            {"p": profile_id, "d": today},
        )
    ).scalar_one()

    week = rules.week_start(today)
    row = (
        await session.execute(
            text(
                "SELECT target, achieved, achieved_at FROM rewards.weekly_goals "
                "WHERE profile_id = :p AND week_start = :w"
            ),
            {"p": profile_id, "w": week},
        )
    ).first()
    if row is None:
        last = (
            await session.execute(
                text("SELECT target FROM rewards.weekly_goals WHERE profile_id = :p ORDER BY week_start DESC LIMIT 1"),
                {"p": profile_id},
            )
        ).scalar()
        goal = WeeklyGoalOut(week_start=week, target=int(last or rules.GOAL_DEFAULT[band]), achieved=0, met=False)
    else:
        goal = WeeklyGoalOut(week_start=week, target=row.target, achieved=row.achieved, met=row.achieved_at is not None)

    badges = (
        await session.execute(
            text(
                "SELECT b.code, b.title, b.description, b.art_key, pb.awarded_at, pb.seen_at "
                "FROM rewards.badges b LEFT JOIN rewards.profile_badges pb "
                "ON pb.badge_code = b.code AND pb.profile_id = :p "
                "WHERE b.active AND :band = ANY(b.bands) ORDER BY b.sort_order"
            ),
            {"p": profile_id, "band": band},
        )
    ).all()

    streak = None
    if band in rules.STREAK_BANDS:
        s = (
            await session.execute(
                text("SELECT current_days, longest_days FROM rewards.streaks WHERE profile_id = :p"), {"p": profile_id}
            )
        ).first()
        streak = StreakOut(current_days=s.current_days if s else 0, longest_days=s.longest_days if s else 0)

    def pick(d: dict) -> str:
        return d.get(language) or d["en"]

    return RewardsOut(
        xp_total=xp,
        level=LevelOut(level=shown, xp_into_level=prog.xp_into_level, xp_for_next=prog.xp_for_next),
        daily_xp=DailyXp(earned=int(earned_today), cap=await _daily_cap(session)),
        weekly_goal=goal,
        badges=[
            BadgeOut(
                code=b.code,
                title=pick(b.title),
                description=pick(b.description),
                art_key=b.art_key,
                earned=b.awarded_at is not None,
                awarded_at=b.awarded_at,
                seen=b.seen_at is not None,
            )
            for b in badges
        ],
        streak=streak,
    )


async def set_goal(session: AsyncSession, profile_id: UUID, band: str, target: int) -> None:
    if not rules.GOAL_MIN <= target <= rules.GOAL_MAX:
        raise Unprocessable("Choose between 1 and 14 journeys a week.", code="goal_out_of_range")
    week = rules.week_start(ist_today())
    await _goal_row(session, profile_id, band, week)
    await session.execute(
        text(
            "UPDATE rewards.weekly_goals SET target = :t, "
            "achieved_at = CASE WHEN achieved >= :t THEN COALESCE(achieved_at, now()) ELSE NULL END "
            "WHERE profile_id = :p AND week_start = :w"
        ),
        {"t": target, "p": profile_id, "w": week},
    )
