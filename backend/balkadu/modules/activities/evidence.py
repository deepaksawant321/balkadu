"""Evidence builder rules (LEARNING_INTELLIGENCE §6.2). Pure.

`intelligence.evidence` stores what happened (correct, first attempt, hints, weight); the
outcome value y is derived from those with `outcome_y` (or `explain_back_y` from the grading)
when mastery is computed (increment 4)."""

from __future__ import annotations

RAPID_GUESS_MS = 1000
RAPID_GUESS_WEIGHT = 0.2


def outcome_y(correct: bool, first_attempt: bool, hints_used: int) -> float:
    if not correct:
        return 0.0
    if first_attempt:
        return round(1.0 - 0.2 * hints_used, 3)
    return round(max(0.3, 0.5 - 0.1 * hints_used), 3)


def weight(time_ms: int | None) -> float:
    """A rapid guess (under 1 s) still counts, but weighs a fifth."""
    if time_ms is not None and time_ms < RAPID_GUESS_MS:
        return RAPID_GUESS_WEIGHT
    return 1.0


def explain_back_y(rubric_score: int) -> float:
    return rubric_score / 3
