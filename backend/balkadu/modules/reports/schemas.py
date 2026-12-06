"""Dashboard DTOs (PRD FR-M6-01, FR-M6-02, US-M6-02)."""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from balkadu.modules.intelligence.schemas import SkillMastery
from balkadu.modules.rewards.schemas import RewardsOut
from balkadu.platform.schema import ApiModel


class RecentJourney(ApiModel):
    session_id: UUID
    journey_id: UUID
    title: str
    status: str
    started_at: datetime
    completed_at: datetime | None
    items_scored: int
    items_correct: int


class LearnerDashboard(ApiModel):
    """The learner's own home (FR-M6-01): XP and level, weekly goal, skills by state, recent journeys."""

    rewards: RewardsOut
    skills: list[SkillMastery]
    skill_counts: dict[str, int]
    recent_journeys: list[RecentJourney]
    topics_explored: int


class SkillRef(ApiModel):
    skill_id: UUID
    title: dict[str, str]


class DayMinutes(ApiModel):
    date: date
    minutes: int


class NeedsHelp(ApiModel):
    skill_id: UUID
    title: dict[str, str]
    score: float
    sessions: int
    suggested_journey_id: UUID | None  # a published journey on this skill for the child's band


class ChildSummary(ApiModel):
    """One child for one 7-day window ending on `period_end` (FR-M6-02). Educational evidence only:
    no conversation text, and no comparison with anyone else (FR-M6-06)."""

    profile_id: UUID
    display_name: str
    band: str
    period_start: date
    period_end: date
    mastered_this_period: list[SkillRef]
    mastered_total: int
    in_progress: int
    journeys_completed_period: int
    journeys_completed_total: int
    daily_minutes: list[DayMinutes]
    topics_explored: list[str]
    followups_used_period: int
    safety_flags_period: int
    needs_help: list[NeedsHelp]


class WeeklyPreference(ApiModel):
    weekly_report: bool
