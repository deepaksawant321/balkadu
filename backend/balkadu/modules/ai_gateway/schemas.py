"""Output schemas of AI tasks (AI_ARCHITECTURE §3–§6). The model's JSON is always validated
against these with Pydantic, because providers don't guarantee every constraint."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from balkadu.modules.content.journey_schema import ExplainBackPrompt, ExplanationCard, Item, Visual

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


# =============================================================================
# Journey generation (§3.3, §3.4): the shapes reuse the journey content model.
# =============================================================================
class JourneyStage1(TaskOutput):
    """journey.outline_understand: Discover + Understand, generated first so the first card
    can be shown quickly (NFR-03). A title of "UNSAFE" means the model refused the topic."""

    title: str = Field(min_length=2, max_length=100)  # same limits as the journey title
    language: Literal["en", "hi", "mr"]
    learning_objective: str = Field(max_length=200)
    prerequisite_concepts: list[str] = Field(default_factory=list, max_length=4)
    hook: str = Field(max_length=300)
    cards: list[ExplanationCard] = Field(max_length=5)
    common_misconceptions: list[str] = Field(default_factory=list, max_length=3)
    estimated_minutes: int = Field(ge=3, le=20)

    @property
    def refused(self) -> bool:
        return self.title.strip().upper() == "UNSAFE"


class JourneyStage2(TaskOutput):
    """journey.visualise_practise: Visualise, Practise and Create, built on stage 1."""

    visuals: list[Visual] = Field(min_length=1, max_length=2)
    items: list[Item] = Field(min_length=4, max_length=10)
    create_prompt: ExplainBackPrompt | None = None
    recap: str = Field(min_length=1, max_length=300)


# =============================================================================
# Answer-key verification (§5.3), all items in one call (review F17)
# =============================================================================
class VerifiedPair(TaskOutput):
    left: str = Field(max_length=80)
    right: str = Field(max_length=80)


class SkillMatch(TaskOutput):
    code: str = Field(max_length=80)
    confidence: float = Field(ge=0, le=1)


class SkillMatches(TaskOutput):
    """graph.map_topic (LEARNING_INTELLIGENCE §3): which listed skills a new lesson practises."""

    matches: list[SkillMatch] = Field(default_factory=list, max_length=2)


class VerifierItem(TaskOutput):
    position: int = Field(ge=1, le=20)
    solvable: bool
    chosen_index: int | None = Field(default=None, ge=0, le=3)  # MCQ
    answer: str | None = Field(default=None, max_length=120)  # fill-in
    matching: list[VerifiedPair] | None = Field(default=None, max_length=6)
    ambiguity_found: bool
    reasoning_summary: str = Field(default="", max_length=300)  # for reviewers only
    confidence: float = Field(ge=0, le=1)


class VerifierBatch(TaskOutput):
    results: list[VerifierItem] = Field(max_length=10)


# =============================================================================
# Output moderation (§11.2), for minors' generated content (review F17)
# =============================================================================
class ModerationScores(TaskOutput):
    sexual: float = Field(ge=0, le=1)
    self_harm: float = Field(ge=0, le=1)
    violence_graphic: float = Field(ge=0, le=1)
    weapons: float = Field(ge=0, le=1)
    drugs_alcohol: float = Field(ge=0, le=1)
    hate: float = Field(ge=0, le=1)
    harassment: float = Field(ge=0, le=1)
    dangerous_activity: float = Field(ge=0, le=1)
    personal_data: float = Field(ge=0, le=1)
    dating: float = Field(ge=0, le=1)
    gambling: float = Field(ge=0, le=1)
    medical_advice: float = Field(ge=0, le=1)
    extremism: float = Field(ge=0, le=1)


class ModerationResult(TaskOutput):
    scores: ModerationScores
    contains_contact_attempt: bool
    jailbreak_attempt: bool
    rationale: str = Field(default="", max_length=200)  # moderators only, never shown


# =============================================================================
# Explain-it-back grading (LEARNING_INTELLIGENCE §6.3), 13+ and adults
# =============================================================================
class RubricJudgement(TaskOutput):
    key_ideas_present: list[bool] = Field(min_length=1, max_length=4)  # aligned with the rubric's key ideas
    misconception_detected: str | None = Field(default=None, max_length=160)
    score: int = Field(ge=0, le=3)  # 0 none, 1 partial, 2 good, 3 complete and accurate
    strengths: str = Field(max_length=240)
    one_improvement: str = Field(max_length=240)
    off_topic_or_unsafe: bool
    self_harm_signal: bool = False  # the service opens a safety case; the text is never graded or kept
    confidence: float = Field(ge=0, le=1)


# =============================================================================
# Follow-up questions and "explain another way" (FR-M2-09…11), 13+ and adults
# =============================================================================
class FollowupAnswer(TaskOutput):
    """tutor.followup: grounded in the lesson the learner is on. `relevance` and the flags are
    the model's reading of the question; the service decides what to show (rules in code)."""

    relevance: Literal["on_topic", "off_topic", "unsafe"]
    answer: str = Field(max_length=1200)
    self_harm_signal: bool = False
    contact_attempt: bool = False
    jailbreak_attempt: bool = False
    confidence: float = Field(ge=0, le=1)
