"""HTTP DTOs for the journey library (learner views and the staff authoring API)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field

from balkadu.modules.content.journey_schema import JourneyContent
from balkadu.platform.schema import ApiModel

Lang = Literal["en", "hi", "mr"]
Band = Literal["5-8", "9-12", "13-17", "18+"]
# FR-M2-12 / BR-CNT-4: what the learner is told about how the journey was made.
AiLabel = Literal["ai", "ai_reviewed"] | None


class ItemView(ApiModel):
    """A practice item as the learner sees it: no answer key, no explanation (that comes back
    after an answer), options in a stable per-learner shuffled order (§5.2)."""

    id: UUID
    position: int
    type: Literal["mcq", "matching", "fill_blank", "flashcard", "explain_back"]
    difficulty: int
    prompt: dict[str, Any]
    hints: list[str]
    scored: bool  # False: "Practice (unscored)" because the key isn't verified (FR-M3-01)


class StepView(ApiModel):
    kind: Literal["discover", "understand", "visualise", "practise", "create", "evaluate", "recommend"]
    hook: str | None = None
    cards: list[dict[str, Any]] | None = None
    visuals: list[dict[str, Any]] | None = None
    item_positions: list[int] | None = None
    recap: str | None = None


class JourneySummary(ApiModel):
    id: UUID
    node_id: UUID
    title: str
    language: Lang
    band: Band
    difficulty: int
    estimated_minutes: int | None
    ai_label: AiLabel
    language_fallback: bool = False  # True when shown in English because the learner's language has none


class JourneyView(JourneySummary):
    version: int
    learning_objective: str
    steps: list[StepView]
    items: list[ItemView]


# ----------------------------------------------------------------------------- staff
class JourneyCreate(ApiModel):
    node_id: UUID
    language: Lang
    age_band: Band
    difficulty: int = Field(ge=1, le=5)
    content: JourneyContent


class JourneyVersionCreate(ApiModel):
    content: JourneyContent


class JourneyPublish(ApiModel):
    version: int = Field(ge=1)


class JourneyUnpublish(ApiModel):
    reason: Literal["content_error", "outdated", "safety", "duplicate", "other"]


class JourneyVersionInfo(ApiModel):
    version: int
    created_at: datetime
    ai_made: bool


class JourneyAdminView(ApiModel):
    id: UUID
    node_id: UUID
    title: str
    language: Lang
    band: Band
    difficulty: int
    source: str
    status: str
    current_version: int | None
    request_count: int
    published_at: datetime | None
    versions: list[JourneyVersionInfo]
    latest_content: JourneyContent


class JourneyAdminRow(ApiModel):
    """One line of the staff list of journeys."""

    id: UUID
    node_id: UUID
    title: str
    language: Lang
    band: Band
    difficulty: int
    source: str
    status: str
    current_version: int | None
    request_count: int
