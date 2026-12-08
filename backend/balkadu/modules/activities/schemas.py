"""Activities HTTP DTOs (AI_ARCHITECTURE §14.2 `AttemptRequest` / `AttemptResult`)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field

from balkadu.modules.followups.schemas import Helpline
from balkadu.platform.schema import ApiModel


class AttemptSubmit(ApiModel):
    """One answer to one item. `response` depends on the item type, in the learner's display order:
    mcq `{"selectedIndex": 1}` · matching `{"pairs": [{"left": 0, "right": 2}, ...]}` ·
    fill_blank `{"text": "3/4"}` · flashcard `{"rating": "good"}` · explain_back `{"text": "..."}`."""

    session_id: UUID
    item_id: UUID
    attempt_no: Literal[1, 2]
    response: dict[str, Any]
    hints_used: int = Field(default=0, ge=0, le=2)
    time_ms: int | None = Field(default=None, ge=0, le=3_600_000)
    answered_at: datetime  # client time of the answer (offline sync); clamped to [now − 30 d, now + 5 min]


class Support(ApiModel):
    message: str
    helplines: list[Helpline]


class GradingOut(ApiModel):
    """Explain-it-back feedback (FR-M3-05). `label` "practice_feedback": shown, but the grade
    doesn't count (low confidence or not a gradeable answer)."""

    score: int | None
    counted: bool
    label: Literal["graded", "practice_feedback"]
    strengths: str | None
    improvement: str | None
    # Set only when the text suggests the learner may be in danger: a supportive message with
    # helplines replaces the feedback (FR-M7-05). The words themselves are not kept.
    support: Support | None = None


class AttemptResult(ApiModel):
    attempt_id: UUID
    item_id: UUID
    attempt_no: int
    correct: bool | None  # None: flashcards and explain-back (see `grading`)
    finished: bool  # no more attempts on this item
    tries_left: int
    reveal: bool  # the correct answer and explanation are included (after the final attempt)
    correct_answer: dict[str, Any] | None
    explanation: str | None
    practice_only: bool  # unverified key, reported item, flashcard or uncounted grading: no XP or mastery
    grading: GradingOut | None
    # Filled by mastery (increment 4) and rewards (increment 5); fixed values until then.
    xp_awarded: int = 0
    mastery: dict[str, Any] | None = None
    badges: list[str] = Field(default_factory=list)


class ReportCreate(ApiModel):
    """ "I think this answer is wrong" (FR-M3-08). No free text: little learners can't type
    (PRD §4.1); the case records the learner's own last answer to the item instead."""

    session_id: UUID


class ReportOut(ApiModel):
    case_id: UUID
