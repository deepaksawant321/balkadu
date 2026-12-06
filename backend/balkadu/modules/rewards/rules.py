"""Reward rules (PRD M5: FR-M5-01…08, BR-RWD-1…5). Pure.

XP is paid only for learning events (BR-RWD-1). Amounts are assumptions [A] to tune in the pilot.
The level curve is the one in the database (`rewards.level_for_xp`): total XP to reach level L is
50·L·(L−1), so each level needs 100·(L−1) more than the one before."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta

XP_AMOUNTS = {
    "journey_completed": 20,
    "item_correct_first": 5,
    "item_correct_second": 2,
    "explain_back": 10,
    "skill_mastered": 50,
    "review_completed": 15,
}
DAILY_XP_CAP_DEFAULT = 300  # BR-RWD-2; the live value is `rewards.daily_xp_cap` in platform.config
RAPID_ANSWER_MS = 1000  # BR-RWD-3: answered in under a second earns no XP
UNDER_13 = frozenset({"5-8", "9-12"})
STREAK_BANDS = frozenset({"13-17", "18+"})  # FR-M5-06: off for under-13s
GOAL_DEFAULT = {"5-8": 2, "9-12": 3, "13-17": 3, "18+": 3}  # FR-M5-05, journeys a week
GOAL_MIN, GOAL_MAX = 1, 14


def level_for_xp(xp: int) -> int:
    return max(1, math.floor((1 + math.sqrt(1 + 0.08 * max(xp, 0))) / 2))


def xp_for_level(level: int) -> int:
    return 50 * level * (level - 1)


@dataclass(frozen=True)
class LevelProgress:
    level: int
    xp_into_level: int
    xp_for_next: int  # XP the level needs in total


def progress(xp: int) -> LevelProgress:
    level = level_for_xp(xp)
    return LevelProgress(level, xp - xp_for_level(level), xp_for_level(level + 1) - xp_for_level(level))


def displayed_level(band: str, level: int, level_floor: int) -> int:
    """Under-13s never see their level drop when XP is corrected (spec edge case, [R])."""
    return max(level, level_floor) if band in UNDER_13 else level


def week_start(d: date) -> date:
    """Weeks start on Monday (IST dates)."""
    return d - timedelta(days=d.weekday())


@dataclass(frozen=True)
class Streak:
    current: int
    longest: int
    last_active: date | None
    freezes: int


def step_streak(s: Streak, today: date) -> Streak:
    """Count `today` as a learning day. One missed day is covered by the weekly freeze, which
    renews each Monday; a longer gap restarts the streak at 1."""
    freezes = s.freezes
    if s.last_active is not None and week_start(today) != week_start(s.last_active):
        freezes = 1
    if s.last_active is None:
        current = 1
    else:
        gap = (today - s.last_active).days
        if gap <= 0:
            return Streak(s.current, s.longest, s.last_active, freezes)
        if gap == 1:
            current = s.current + 1
        elif gap == 2 and freezes > 0:
            current, freezes = s.current + 1, freezes - 1
        else:
            current = 1
    return Streak(current, max(s.longest, current), today, freezes)
