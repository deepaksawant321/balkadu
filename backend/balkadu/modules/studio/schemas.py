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


class SessionStart(ApiModel):
    journey_id: UUID
    origin: Origin = "catalogue"


class SessionUpdate(ApiModel):
    current_step: int | None = Field(default=None, ge=1, le=7)
    current_item: int | None = Field(default=None, ge=1, le=20)
    status: Literal["completed", "abandoned"] | None = None


class SessionOut(ApiModel):
    id: UUID
    journey_id: UUID
    journey_version: int
    journey_title: str
    origin: Origin
    current_step: int
    current_item: int | None
    status: Literal["in_progress", "completed", "abandoned"]
    started_at: datetime
    last_activity_at: datetime
    completed_at: datetime | None
    # False when the journey was unpublished after this session started: the app shows
    # "This lesson is being improved", keeps progress and offers an alternative.
    journey_available: bool
