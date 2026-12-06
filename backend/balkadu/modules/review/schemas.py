"""Staff review queue and safety case inbox DTOs (FR-P8-02, FR-P8-03)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from balkadu.platform.schema import ApiModel


class ReviewTaskOut(ApiModel):
    id: UUID
    journey_id: UUID
    journey_version: int
    title: str
    band: str
    language: str
    source: str  # library_auto / library_reviewed
    confidence: float | None
    reason: str
    priority: int
    status: str
    assigned_to: UUID | None
    created_at: datetime
    decision_notes: str | None


class ReviewQueue(ApiModel):
    tasks: list[ReviewTaskOut]
    counts: dict[str, int]  # open tasks per reason


class ReviewDecision(ApiModel):
    decision: Literal["approve", "reject"]
    notes: str | None = Field(default=None, max_length=1000)


class CaseOut(ApiModel):
    id: UUID
    source: str
    priority: Literal["P1", "P2", "P3"]
    category: str
    status: Literal["open", "acknowledged", "actioned", "closed"]
    target_type: str | None
    target_id: UUID | None
    description: str | None
    opened_at: datetime
    sla_due_at: datetime
    overdue: bool
    acknowledged_at: datetime | None
    closed_at: datetime | None
    resolution: str | None
    assigned_to: UUID | None


class CaseInbox(ApiModel):
    cases: list[CaseOut]
    counts: dict[str, int]  # open or acknowledged cases per priority
    overdue: int


class CaseClose(ApiModel):
    resolution: Literal[
        "content_unpublished", "policy_updated", "parent_contacted", "no_issue", "escalated_external", "other"
    ]
