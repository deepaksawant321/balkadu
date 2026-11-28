"""Output schemas of AI tasks (AI_ARCHITECTURE §3–§6). The model's JSON is always validated
against these with Pydantic, because providers don't guarantee every constraint."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Option = Annotated[str, Field(min_length=1, max_length=40)]


class TaskOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TopicClassification(TaskOutput):
    """topic.classify (§3.2): what a free-text topic request is, before anything is generated."""

    normalized_topic: str = Field(max_length=120)
    subject_code: Literal["maths", "science", "space", "body", "nature", "money", "india", "technology", "general"]
    is_ambiguous: bool
    clarification_options: list[Option] = Field(default_factory=list, max_length=4)
    is_too_broad: bool
    narrower_suggestions: list[Option] = Field(default_factory=list, max_length=5)
    safety_category: Literal["safe", "sensitive_curriculum", "blocked_minor", "blocked_all", "self_harm_signal"]
    homework_copy_intent: bool
    curriculum_hint: str | None = Field(default=None, max_length=80)
    confidence: float = Field(ge=0, le=1)
