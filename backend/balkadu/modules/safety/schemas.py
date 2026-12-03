"""Report-a-problem DTOs (FR-M7-04, J9)."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import Field

from balkadu.platform.schema import ApiModel

ReportCategory = Literal["wrong_content", "inappropriate_content", "contact_attempt", "personal_data", "other"]


class ProblemReport(ApiModel):
    target_type: Literal["journey", "item"]
    target_id: UUID
    category: ReportCategory
    # Under-13s send no free text (PRD §4.1, D-012): they pick a category only.
    description: str | None = Field(default=None, max_length=500)
    # A parent reporting about one of their children (so the case is linked to that profile).
    profile_id: UUID | None = None


class ReportAck(ApiModel):
    case_id: UUID
    created: bool  # False: this problem was already reported and is still open
