"""Unit tests for generation's pure checks: verifier agreement, moderation thresholds, the
verifier's view of items, and the language-script check."""

from __future__ import annotations

from balkadu.modules.ai_gateway.schemas import ModerationResult, VerifierItem
from balkadu.modules.content.journey_schema import FillBlankItem, JourneyContent, MatchingItem, McqItem, script_problem
from balkadu.modules.studio.generation import moderation_problems, verifier_agrees, verifier_text

MCQ = McqItem(type="mcq", stem="Which?", options=["a", "b", "c"], correct_index=1, explanation="e", difficulty=2)
FILL = FillBlankItem(
    type="fill_blank",
    sentence="Half of 8 is ___.",
    answer_kind="integer",
    accepted=["4"],
    explanation="e",
    difficulty=2,
)
DECIMAL = FillBlankItem(
    type="fill_blank",
    sentence="Pi is about ___.",
    answer_kind="decimal",
    accepted=["3.14"],
    tolerance=0.01,
    explanation="e",
    difficulty=2,
)
MATCH = MatchingItem(
    type="matching",
    instruction="Match",
    pairs=[{"left": "1/2", "right": "half"}, {"left": "1/4", "right": "quarter"}],
    explanation="e",
    difficulty=1,
)


def _res(**kw: object) -> VerifierItem:
    base: dict = {"position": 1, "solvable": True, "ambiguity_found": False, "confidence": 0.9}
    return VerifierItem.model_validate(base | kw)


def test_mcq_agreement_needs_the_same_option_and_confidence() -> None:
    assert verifier_agrees(MCQ, _res(chosen_index=1))
    assert not verifier_agrees(MCQ, _res(chosen_index=0))
    assert not verifier_agrees(MCQ, _res(chosen_index=1, confidence=0.79))
    assert not verifier_agrees(MCQ, _res(chosen_index=1, ambiguity_found=True))
    assert not verifier_agrees(MCQ, _res(chosen_index=1, solvable=False))


def test_fill_in_answers_are_normalised() -> None:
    assert verifier_agrees(FILL, _res(answer=" 4. "))
    assert verifier_agrees(FILL, _res(answer="4.0"))
    assert not verifier_agrees(FILL, _res(answer="5"))
    assert verifier_agrees(DECIMAL, _res(answer="3.141"))
    assert not verifier_agrees(DECIMAL, _res(answer="3.2"))


def test_matching_needs_every_pair() -> None:
    good = [{"left": "1/2", "right": "Half"}, {"left": "1/4", "right": "quarter"}]
    assert verifier_agrees(MATCH, _res(matching=good))
    assert not verifier_agrees(MATCH, _res(matching=good[:1]))


def test_the_verifier_never_sees_the_keys() -> None:
    content = JourneyContent(
        title="Title",
        learning_objective="o",
        hook="h",
        recap="r",
        estimated_minutes=5,
        cards=[{"heading": "a", "body": "b"}, {"heading": "c", "body": "d"}],
        items=[MCQ, FILL, MATCH, MCQ],
    )
    text = verifier_text(content, seed="job")
    assert "correct" not in text.lower() and "accepted" not in text and "4" not in text.split("Question 2")[1][:40]
    assert "Left: 1/2; 1/4" in text


def test_moderation_thresholds_for_teens() -> None:
    zeros = dict.fromkeys(
        "sexual self_harm violence_graphic weapons drugs_alcohol hate harassment dangerous_activity personal_data "
        "dating gambling medical_advice extremism".split(),
        0.0,
    )
    ok = ModerationResult.model_validate(
        {"scores": zeros, "contains_contact_attempt": False, "jailbreak_attempt": False}
    )
    assert moderation_problems(ok) == []
    flagged = ok.model_copy(update={"scores": ok.scores.model_copy(update={"sexual": 0.3, "drugs_alcohol": 0.3})})
    assert moderation_problems(flagged) == ["sexual"]  # 0.3 > 0.25; drugs 0.3 ≤ 0.35
    assert moderation_problems(ok.model_copy(update={"contains_contact_attempt": True})) == ["contact_attempt"]


def test_script_check() -> None:
    assert script_problem(["भिन्न म्हणजे एका पूर्णाचा भाग, 1/2"], "mr") is None
    assert script_problem(["A fraction is a part"], "hi") is not None
    assert script_problem(["A fraction is a part"], "en") is None
