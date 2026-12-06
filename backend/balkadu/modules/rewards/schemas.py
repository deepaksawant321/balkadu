"""Rewards HTTP DTOs (S-RWD-01…03)."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import Field

from balkadu.platform.schema import ApiModel


class LevelOut(ApiModel):
    level: int
    xp_into_level: int
    xp_for_next: int  # XP this level needs in total; progress = xpIntoLevel / xpForNext


class DailyXp(ApiModel):
    earned: int
    cap: int  # at the cap: "Daily XP max reached, keep learning!" (US-M5-01 AC3)


class WeeklyGoalOut(ApiModel):
    week_start: date
    target: int
    achieved: int
    met: bool


class StreakOut(ApiModel):
    current_days: int
    longest_days: int


class BadgeOut(ApiModel):
    code: str
    title: str
    description: str
    art_key: str
    earned: bool
    awarded_at: datetime | None
    seen: bool  # the celebration has been shown (S-RWD-03)


class RewardsOut(ApiModel):
    xp_total: int
    level: LevelOut
    daily_xp: DailyXp
    weekly_goal: WeeklyGoalOut
    badges: list[BadgeOut]  # every badge for the learner's band, earned or not
    streak: StreakOut | None  # null for under-13s (FR-M5-06)


class GoalUpdate(ApiModel):
    target: int = Field(ge=1, le=14)
