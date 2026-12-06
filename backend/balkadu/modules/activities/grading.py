"""Explain-it-back: the deterministic gate around the model's rubric judgement, and the
personal-data check that runs before any model sees the text (LEARNING_INTELLIGENCE §6.3;
PRD FR-M3-05, US-M3-03). Pure."""

from __future__ import annotations

import re
from dataclasses import dataclass

from balkadu.modules.ai_gateway.schemas import RubricJudgement

COUNT_THRESHOLD = 0.7  # [A] calibrate against teacher grades (AI_ARCHITECTURE §12)
DISAGREEMENT_PENALTY = 0.3
FEEDBACK_MAX_WORDS = 80
MIN_CHARS, MAX_CHARS = 20, 300

# Indian mobile numbers (with or without +91 and spaces), and e-mail addresses. A digit run
# this long in an explanation is far more likely contact details than maths (US-M3-03 AC3).
_PHONE_RE = re.compile(r"(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}\b")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def looks_like_personal_data(text: str) -> bool:
    return bool(_PHONE_RE.search(text) or _EMAIL_RE.search(text))


def rubric_score(present: list[bool], misconception: str | None) -> int:
    """The cross-check score: 3 all ideas and no misconception; 2 at least two thirds; 1 any."""
    if not present or not any(present):
        return 0
    share = sum(present) / len(present)
    if share == 1 and not misconception:
        return 3
    if share >= 2 / 3:
        return 2
    return 1


@dataclass(frozen=True)
class GateResult:
    score: int
    confidence: float
    counted: bool
    unsafe: bool
    self_harm: bool
    strengths: str
    improvement: str
    misconception: str | None


def _trim_words(text: str, limit: int) -> str:
    words = text.split()
    return text if len(words) <= limit else " ".join(words[:limit]) + "…"


def gate(j: RubricJudgement) -> GateResult:
    confidence = j.confidence
    if abs(rubric_score(j.key_ideas_present, j.misconception_detected) - j.score) > 1:
        confidence = max(0.0, confidence - DISAGREEMENT_PENALTY)
    counted = confidence >= COUNT_THRESHOLD and not j.off_topic_or_unsafe and not j.self_harm_signal
    strengths = _trim_words(j.strengths.strip(), FEEDBACK_MAX_WORDS // 2)
    improvement = _trim_words(j.one_improvement.strip(), FEEDBACK_MAX_WORDS - len(strengths.split()))
    return GateResult(
        score=j.score,
        confidence=round(confidence, 3),
        counted=counted,
        unsafe=j.off_topic_or_unsafe or j.self_harm_signal,
        self_harm=j.self_harm_signal,
        strengths=strengths,
        improvement=improvement,
        misconception=j.misconception_detected,
    )
