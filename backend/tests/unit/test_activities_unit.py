"""Unit tests: answer normalisation, deterministic scoring, the evidence builder and the
explain-back gate (LEARNING_INTELLIGENCE §6.1–§6.3; PRD FR-M3-03…05; AI_ARCHITECTURE §15.1)."""

from __future__ import annotations

from fractions import Fraction
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from balkadu.modules.activities import evidence, grading, scoring
from balkadu.modules.activities.normalise import answers_match, normalise, parse_number
from balkadu.modules.ai_gateway.schemas import RubricJudgement
from balkadu.modules.content.library import shuffled_order

PROFILE = UUID("01900000-0000-7000-8000-000000000001")


# ----------------------------------------------------------------------------- normaliser
@pytest.mark.parametrize(
    ("raw", "unit", "expected"),
    [
        ("  Four  ", None, "four"),
        ("a   b\tc", None, "a b c"),
        ("६", None, "6"),
        ("१२", None, "12"),
        ("6 cm", "cm", "6"),
        ("6cm", "cm", "6"),
        ("6 CM", "cm", "6"),
        ("6 m", "cm", "6 m"),
        ("½", None, "1/2"),
        ("1½", None, "1 1/2"),
    ],
)
def test_normalise(raw: str, unit: str | None, expected: str) -> None:
    assert normalise(raw, unit) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("4", Fraction(4)),
        ("-3", Fraction(-3)),
        ("0.5", Fraction(1, 2)),
        (".5", Fraction(1, 2)),
        ("1,000", Fraction(1000)),
        ("1,00,000", Fraction(100000)),
        ("3/4", Fraction(3, 4)),
        ("1 1/2", Fraction(3, 2)),
        ("1/0", None),
        ("abc", None),
        ("1,0", None),
        ("", None),
    ],
)
def test_parse_number(raw: str, expected: Fraction | None) -> None:
    assert parse_number(raw) == expected


def test_integer_answers() -> None:
    assert answers_match("४", ["4"], "integer")
    assert answers_match(" 4 ", ["4"], "integer")
    assert answers_match("4.0", ["4"], "integer")
    assert not answers_match("4.5", ["4"], "integer")
    assert not answers_match("four", ["4"], "integer")


def test_decimal_tolerance() -> None:
    assert answers_match("3.14", ["3.1416"], "decimal", tolerance=0.01)
    assert not answers_match("3.2", ["3.1416"], "decimal", tolerance=0.01)
    assert answers_match("2.5", ["2.5"], "decimal")
    assert not answers_match("2.50001", ["2.5"], "decimal")


def test_units_and_thousands() -> None:
    assert answers_match("1,200 cm", ["1200"], "integer", unit="cm")
    assert not answers_match("1200 m", ["1200"], "integer", unit="cm")


def test_fractions_need_the_equivalence_marker() -> None:
    assert answers_match("1 / 2", ["1/2"], "fraction")
    assert not answers_match("2/4", ["1/2"], "fraction")
    assert answers_match("2/4", ["1/2", "=equiv"], "fraction")
    assert answers_match("0.5", ["1/2", "=equiv"], "fraction")
    assert answers_match("½", ["1/2"], "fraction")


def test_text_answers_any_listed_form() -> None:
    assert answers_match("Photosynthesis", ["photosynthesis", "प्रकाशसंश्लेषण"], "text")
    assert answers_match("प्रकाशसंश्लेषण", ["photosynthesis", "प्रकाशसंश्लेषण"], "text")
    assert not answers_match("respiration", ["photosynthesis"], "text")
    assert not answers_match("=equiv", ["photosynthesis", "=equiv"], "text")


def test_expression_compares_without_spaces() -> None:
    assert answers_match("2x + 3", ["2x+3"], "expression")
    assert not answers_match("3+2x", ["2x+3"], "expression")  # SymPy equivalence is not built yet


# ----------------------------------------------------------------------------- scoring
def _item(kind: str, **kw: object) -> SimpleNamespace:
    return SimpleNamespace(id=kw.pop("id", uuid4()), activity_type=kind, **kw)


def test_mcq_unshuffles_the_display_position() -> None:
    item = _item("mcq", prompt={"options": ["a", "b", "c", "d"]}, answer_key={"correct_index": 2})
    order = shuffled_order(PROFILE, item.id, 4)
    shown_at = order.index(2)
    assert scoring.score(item, {"selected_index": shown_at}, PROFILE) is True
    wrong = (shown_at + 1) % 4
    assert scoring.score(item, {"selected_index": wrong}, PROFILE) is False
    assert scoring.correct_answer(item, PROFILE) == {"selectedIndex": shown_at}


def test_mcq_index_out_of_range() -> None:
    item = _item("mcq", prompt={"options": ["a", "b"]}, answer_key={"correct_index": 0})
    with pytest.raises(scoring.InvalidResponse):
        scoring.score(item, {"selected_index": 2}, PROFILE)


def _matching() -> SimpleNamespace:
    return _item(
        "matching",
        prompt={"left": ["1/2", "1/4", "1/3"]},
        answer_key={"pairs": [["1/2", "half"], ["1/4", "quarter"], ["1/3", "third"]]},
    )


def test_matching_all_or_nothing() -> None:
    item = _matching()
    order = shuffled_order(PROFILE, item.id, 3)
    right_pairs = [{"left": i, "right": order.index(i)} for i in range(3)]
    assert scoring.score(item, {"pairs": right_pairs}, PROFILE) is True
    swapped = [dict(p) for p in right_pairs]
    swapped[0]["right"], swapped[1]["right"] = swapped[1]["right"], swapped[0]["right"]
    assert scoring.score(item, {"pairs": swapped}, PROFILE) is False
    assert scoring.correct_answer(item, PROFILE) == {"pairs": right_pairs}


@pytest.mark.parametrize(
    "pairs",
    [
        [{"left": 0, "right": 0}, {"left": 1, "right": 1}],  # one left missing
        [{"left": 0, "right": 0}, {"left": 0, "right": 1}, {"left": 2, "right": 2}],  # left twice
        [{"left": 0, "right": 0}, {"left": 1, "right": 0}, {"left": 2, "right": 2}],  # right twice
        [{"left": 0, "right": 0}, {"left": 1, "right": 1}, {"left": 2, "right": 3}],  # right out of range
    ],
)
def test_matching_needs_every_left_once(pairs: list[dict]) -> None:
    with pytest.raises(scoring.InvalidResponse):
        scoring.score(_matching(), {"pairs": pairs}, PROFILE)


def test_fill_blank_uses_the_normaliser() -> None:
    item = _item(
        "fill_blank",
        prompt={"answer_kind": "integer", "unit": "cm"},
        answer_key={"accepted": ["6"], "tolerance": None},
    )
    assert scoring.score(item, {"text": "६ cm"}, PROFILE) is True
    assert scoring.score(item, {"text": "7"}, PROFILE) is False
    assert scoring.correct_answer(item, PROFILE) == {"text": "6 cm"}


def test_flashcards_are_never_scored() -> None:
    item = _item("flashcard", prompt={"front": "x", "back": "y"}, answer_key=None)
    assert scoring.score(item, {"rating": "good"}, PROFILE) is None
    with pytest.raises(scoring.InvalidResponse):
        scoring.score(item, {"rating": "brilliant"}, PROFILE)


def test_wrong_response_shape() -> None:
    item = _item("mcq", prompt={"options": ["a", "b"]}, answer_key={"correct_index": 0})
    with pytest.raises(scoring.InvalidResponse):
        scoring.score(item, {"text": "a"}, PROFILE)


# ----------------------------------------------------------------------------- evidence builder
@pytest.mark.parametrize(
    ("correct", "first", "hints", "y"),
    [
        (True, True, 0, 1.0),
        (True, True, 1, 0.8),
        (True, True, 2, 0.6),
        (True, False, 0, 0.5),
        (True, False, 1, 0.4),
        (True, False, 2, 0.3),
        (False, False, 0, 0.0),
        (False, True, 2, 0.0),
    ],
)
def test_outcome_y(correct: bool, first: bool, hints: int, y: float) -> None:
    assert evidence.outcome_y(correct, first, hints) == pytest.approx(y)


def test_rapid_guesses_weigh_less() -> None:
    assert evidence.weight(999) == pytest.approx(0.2)
    assert evidence.weight(1000) == 1.0
    assert evidence.weight(None) == 1.0


def test_explain_back_y() -> None:
    assert evidence.explain_back_y(3) == 1.0
    assert evidence.explain_back_y(0) == 0.0


# ----------------------------------------------------------------------------- explain-back gate
def _judgement(**kw: object) -> RubricJudgement:
    base: dict = {
        "key_ideas_present": [True, True],
        "misconception_detected": None,
        "score": 3,
        "strengths": "You said the whole stays the same.",
        "one_improvement": "Say why fewer parts are bigger.",
        "off_topic_or_unsafe": False,
        "confidence": 0.9,
    }
    return RubricJudgement.model_validate(base | kw)


def test_gate_counts_a_confident_consistent_grade() -> None:
    g = grading.gate(_judgement())
    assert (g.score, g.counted) == (3, True)
    assert g.confidence == pytest.approx(0.9)


def test_gate_lowers_confidence_when_the_score_disagrees_with_the_ideas() -> None:
    g = grading.gate(_judgement(key_ideas_present=[False, False], score=3))
    assert g.confidence == pytest.approx(0.6)
    assert not g.counted


def test_gate_cross_check_scores() -> None:
    assert grading.rubric_score([True, True, True], None) == 3
    assert grading.rubric_score([True, True, True], "thinks bigger denominator is bigger") == 2
    assert grading.rubric_score([True, True, False], None) == 2
    assert grading.rubric_score([True, False, False], None) == 1
    assert grading.rubric_score([False, False], None) == 0


def test_gate_never_counts_low_confidence_or_unsafe() -> None:
    assert not grading.gate(_judgement(confidence=0.69)).counted
    unsafe = grading.gate(_judgement(off_topic_or_unsafe=True))
    assert not unsafe.counted


def test_feedback_is_at_most_80_words() -> None:
    long = " ".join(["word"] * 60)
    g = grading.gate(_judgement(strengths=long[:240], one_improvement=long[:240]))
    assert len(f"{g.strengths} {g.improvement}".split()) <= grading.FEEDBACK_MAX_WORDS


@pytest.mark.parametrize(
    "text",
    ["call me on 9876543210 ok", "my email is a.b@example.com", "+91 98765 43210 is mine"],
)
def test_personal_data_is_caught_before_grading(text: str) -> None:
    assert grading.looks_like_personal_data(text)


def test_maths_is_not_personal_data() -> None:
    assert not grading.looks_like_personal_data("1/3 is bigger than 1/4 because 3 < 4 parts")
