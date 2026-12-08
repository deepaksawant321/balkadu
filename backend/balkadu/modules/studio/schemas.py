"""Studio HTTP DTOs (AI_ARCHITECTURE §14.2)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from balkadu.modules.content.library_schemas import JourneySummary
from balkadu.platform.schema import ApiModel

Origin = Literal["catalogue", "search", "recommendation", "free_text", "assignment", "review"]


class JourneyRequest(ApiModel):
    """Ask for a journey by catalogue topic (`nodeId`) or by typing a topic (`topic`)."""

    node_id: UUID | None = None
    topic: str | None = Field(default=None, min_length=2, max_length=300)

    @model_validator(mode="after")
    def _one(self) -> JourneyRequest:
        if (self.node_id is None) == (self.topic is None):
            raise ValueError("send exactly one of nodeId or topic")
        return self


class Resolution(ApiModel):
    resolution: Literal["library"]
    journey: JourneySummary
    alternatives: list[JourneySummary]
    # Homework-copy intent: the journey opens in guided mode (method and hints first).
    guided_mode: bool = False


class GenerationQueued(ApiModel):
    """No library journey: one is being made (US-M2-01 AC2). Follow it at
    `GET /api/v1/studio/jobs/{jobId}/events` (SSE) or poll `GET /api/v1/studio/jobs/{jobId}`."""

    resolution: Literal["generating"]
    job_id: UUID
    status: str
    allowance_remaining: int


JobStatus = Literal["queued", "stage1", "stage2", "validating", "completed", "failed", "blocked", "cancelled"]


class JobOut(ApiModel):
    id: UUID
    status: JobStatus
    journey_id: UUID | None
    guided_mode: bool
    failure_code: str | None
    message: str | None  # what to tell the learner when the job didn't complete
    suggestions: list[JourneySummary]
    understand: dict | None  # the Understand cards, available as soon as stage 1 passes
    allowance_refunded: bool


class SessionStart(ApiModel):
    journey_id: UUID
    origin: Origin = "catalogue"


class SessionUpdate(ApiModel):
    current_step: int | None = Field(default=None, ge=1, le=7)
    current_item: int | None = Field(default=None, ge=1, le=20)
    status: Literal["completed", "abandoned"] | None = None


class AnsweredItem(ApiModel):
    """What the learner has already done with one item, so a resumed lesson carries on from there."""

    item_id: UUID
    attempts: int
    finished: bool  # no more attempts on this item
    correct: bool | None  # of the latest attempt; None where there is no right or wrong


class SessionOut(ApiModel):
    id: UUID
    journey_id: UUID
    journey_version: int
    journey_title: str
    origin: Origin
    current_step: int
    current_item: int | None
    status: Literal["in_progress", "completed", "abandoned"]
    # Finished items with a verified key (FR-M3-01): the session score.
    items_scored: int
    items_correct: int
    started_at: datetime
    last_activity_at: datetime
    completed_at: datetime | None
    # False when the journey was unpublished after this session started: the app shows
    # "This lesson is being improved", keeps progress and offers an alternative.
    journey_available: bool
    answered: list[AnsweredItem] = Field(default_factory=list)
    # Set on the response that completes a session (FR-M5-01); 0 and [] on every other read.
    xp_awarded: int = 0
    badges: list[str] = Field(default_factory=list)
