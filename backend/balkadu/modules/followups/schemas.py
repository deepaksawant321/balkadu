"""Follow-up question DTOs (FR-M2-09…11)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from balkadu.platform.schema import ApiModel

FollowupStatus = Literal["answered", "blocked", "redirected", "failed", "safety_protocol"]
FollowupMode = Literal["ask", "explain_another_way"]


class FollowupRequest(ApiModel):
    step: int = Field(ge=1, le=7)  # the journey step the learner is on
    mode: FollowupMode = "ask"
    question: str = Field(default="", max_length=200)  # optional for "explain another way"


class FollowupOut(ApiModel):
    id: UUID
    step: int
    question: str
    answer: str | None
    status: FollowupStatus
    allowance_consumed: bool
    created_at: datetime


class Helpline(ApiModel):
    name: str
    number: str


class FollowupResult(ApiModel):
    followup: FollowupOut
    message: str | None  # fixed text when the status is not "answered"
    helplines: list[Helpline] | None = None  # only with the safety protocol
    used_today: int
    limit: int


class FollowupList(ApiModel):
    followups: list[FollowupOut]
    used_today: int
    limit: int
