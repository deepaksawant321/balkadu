"""Learning-intelligence HTTP DTOs."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from balkadu.platform.schema import ApiModel

MasteryState = Literal["not_started", "learning", "practising", "mastered", "fading"]


class SkillMastery(ApiModel):
    skill_id: UUID
    title: dict[str, str]
    subject_code: str | None
    class_min: int | None
    class_max: int | None
    score: float  # 0–100, "based on how many questions of this difficulty you get right"
    state: MasteryState
    evidence_count: int
    distinct_days: int
    mastered_at: datetime | None
    last_evidence_at: datetime | None
    next_review_on: date | None
    target_difficulty: int  # 1–5: what the next journey should aim at (§8.5)


class SkillsOut(ApiModel):
    skills: list[SkillMastery]
    counts: dict[str, int]  # skills per state


class Recommendation(ApiModel):
    type: Literal["continue", "review", "practise", "next"]
    priority: float
    reason_code: str  # rendered from i18n templates with `params`, never from a model (FR-M4-08)
    params: dict[str, Any]
    node_id: UUID | None = None
    journey_id: UUID | None = None
    session_id: UUID | None = None
    subject_code: str | None = None


class RecommendationsOut(ApiModel):
    recommendations: list[Recommendation]
