"""Journey content model v1 (PRD §6.2 journey structure; AI_ARCHITECTURE §3.3–§3.5, §5.1).

The same shape is used for staff-authored journeys now and for AI stage 1 + stage 2 output
later. `validate_for_band` applies the per-band rules from AI_ARCHITECTURE §3.3 and the item
rules from §5.2 that don't need a model (lint-level checks)."""

from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

SCHEMA_VERSION = 1
Lang = Literal["en", "hi", "mr"]
Band = Literal["5-8", "9-12", "13-17", "18+"]


class _Strict(BaseModel):
    # camelCase over HTTP like the rest of the API; snake_case accepted too (model output, storage).
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, alias_generator=to_camel, populate_by_name=True
    )


# ----------------------------------------------------------------------------- Understand
class KeyTerm(_Strict):
    term: str = Field(min_length=1, max_length=40)
    definition: str = Field(min_length=1, max_length=160)


class ExplanationCard(_Strict):
    heading: str = Field(min_length=1, max_length=80)
    body: str = Field(min_length=1, max_length=1200)
    example: str | None = Field(default=None, max_length=400)
    key_terms: list[KeyTerm] = Field(default_factory=list, max_length=4)


# ----------------------------------------------------------------------------- Visualise
class NumberLine(_Strict):
    template: Literal["number_line"]
    min: float
    max: float
    step: float = Field(gt=0)
    marks: list[float] = Field(default_factory=list, max_length=12)
    highlight: list[float] = Field(default_factory=list, max_length=4)
    caption: str = Field(max_length=160)

    @model_validator(mode="after")
    def _geometry(self) -> NumberLine:
        if self.min >= self.max:
            raise ValueError("min must be below max")
        if any(not self.min <= v <= self.max for v in [*self.marks, *self.highlight]):
            raise ValueError("marks and highlights must lie on the line")
        return self


class Bar(_Strict):
    label: str = Field(max_length=40)
    parts: int = Field(ge=1, le=12)
    filled: int = Field(ge=0, le=12)

    @model_validator(mode="after")
    def _filled(self) -> Bar:
        if self.filled > self.parts:
            raise ValueError("filled cannot exceed parts")
        return self


class BarModel(_Strict):
    template: Literal["bar_model"]
    bars: list[Bar] = Field(min_length=1, max_length=4)
    caption: str = Field(max_length=160)


class LabelledDiagram(_Strict):
    template: Literal["labelled_diagram"]
    base: Literal[
        "plant", "cell", "water_cycle", "solar_system", "human_heart", "circuit", "food_chain", "generic_boxes"
    ]
    labels: list[str] = Field(min_length=1, max_length=8)
    caption: str = Field(max_length=160)


class Flowchart(_Strict):
    template: Literal["flowchart"]
    steps: list[str] = Field(min_length=2, max_length=7)
    caption: str = Field(max_length=160)


class TimelineEvent(_Strict):
    when: str = Field(max_length=40)
    what: str = Field(max_length=120)


class Timeline(_Strict):
    template: Literal["timeline"]
    events: list[TimelineEvent] = Field(min_length=2, max_length=8)
    caption: str = Field(max_length=160)


class ComparisonTable(_Strict):
    template: Literal["comparison_table"]
    columns: list[str] = Field(min_length=2, max_length=4)
    rows: list[list[str]] = Field(min_length=1, max_length=6)
    caption: str = Field(max_length=160)

    @model_validator(mode="after")
    def _shape(self) -> ComparisonTable:
        if any(len(r) != len(self.columns) for r in self.rows):
            raise ValueError("every row needs one cell per column")
        return self


DiagramSpec = Annotated[
    NumberLine | BarModel | LabelledDiagram | Flowchart | Timeline | ComparisonTable, Field(discriminator="template")
]


class Visual(_Strict):
    spec: DiagramSpec
    notice: list[str] = Field(min_length=1, max_length=3)


# ----------------------------------------------------------------------------- Practise
Option = Annotated[str, Field(min_length=1, max_length=120)]
Hint = Annotated[str, Field(min_length=1, max_length=200)]


class McqItem(_Strict):
    type: Literal["mcq"]
    stem: str = Field(min_length=1, max_length=300)
    options: list[Option] = Field(min_length=2, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    distractor_rationales: list[str] = Field(default_factory=list, max_length=3)
    hints: list[Hint] = Field(default_factory=list, max_length=2)
    explanation: str = Field(min_length=1, max_length=500)
    math_check: str | None = Field(default=None, max_length=200)
    difficulty: int = Field(ge=1, le=5)

    @model_validator(mode="after")
    def _index(self) -> McqItem:
        if self.correct_index >= len(self.options):
            raise ValueError("correct_index points past the options")
        if len({o.casefold() for o in self.options}) != len(self.options):
            raise ValueError("options must differ")
        return self


class MatchingPair(_Strict):
    left: str = Field(min_length=1, max_length=80)
    right: str = Field(min_length=1, max_length=80)


class MatchingItem(_Strict):
    type: Literal["matching"]
    instruction: str = Field(min_length=1, max_length=200)
    pairs: list[MatchingPair] = Field(min_length=2, max_length=6)
    hints: list[Hint] = Field(default_factory=list, max_length=2)
    explanation: str = Field(min_length=1, max_length=500)
    difficulty: int = Field(ge=1, le=5)


class FillBlankItem(_Strict):
    type: Literal["fill_blank"]
    sentence: str = Field(min_length=1, max_length=300)
    answer_kind: Literal["text", "integer", "decimal", "fraction", "expression"]
    accepted: list[str] = Field(min_length=1, max_length=8)
    tolerance: float | None = Field(default=None, ge=0)
    unit: str | None = Field(default=None, max_length=20)
    math_check: str | None = Field(default=None, max_length=200)
    hints: list[Hint] = Field(default_factory=list, max_length=2)
    explanation: str = Field(min_length=1, max_length=500)
    difficulty: int = Field(ge=1, le=5)

    @model_validator(mode="after")
    def _blank(self) -> FillBlankItem:
        if self.sentence.count("___") != 1:
            raise ValueError('the sentence needs exactly one "___"')
        if self.tolerance is not None and self.answer_kind != "decimal":
            raise ValueError("tolerance is for decimal answers only")
        return self


class FlashcardItem(_Strict):
    type: Literal["flashcard"]
    front: str = Field(min_length=1, max_length=160)
    back: str = Field(min_length=1, max_length=300)
    difficulty: int = Field(ge=1, le=5)


Item = Annotated[McqItem | MatchingItem | FillBlankItem | FlashcardItem, Field(discriminator="type")]


# ----------------------------------------------------------------------------- Create
class ExplainBackPrompt(_Strict):
    type: Literal["explain_back"] = "explain_back"
    question: str = Field(min_length=1, max_length=200)
    rubric_key_ideas: list[str] = Field(min_length=2, max_length=4)
    exemplar_answer: str = Field(min_length=1, max_length=400)
    difficulty: int = Field(ge=1, le=5)


# ----------------------------------------------------------------------------- Journey
class JourneyContent(_Strict):
    """Discover (hook) → Understand (cards) → Visualise → Practise (items) → Create (13+),
    then Evaluate and Recommend, which are filled at runtime."""

    title: str = Field(min_length=2, max_length=100)
    learning_objective: str = Field(min_length=1, max_length=200)
    hook: str = Field(min_length=1, max_length=300)
    cards: list[ExplanationCard] = Field(min_length=2, max_length=5)
    visuals: list[Visual] = Field(default_factory=list, max_length=2)
    items: list[Item] = Field(min_length=4, max_length=10)
    create_prompt: ExplainBackPrompt | None = None
    recap: str = Field(min_length=1, max_length=300)
    estimated_minutes: int = Field(ge=3, le=20)


# ----------------------------------------------------------------------------- band rules
_WORD_RE = re.compile(r"\S+")
_SENTENCE_RE = re.compile(r"[^.!?।]+[.!?।]?")


class BandRules(BaseModel):
    max_card_words: int
    min_cards: int
    max_cards: int
    max_sentence_words: int
    max_key_terms: int
    create_prompt: Literal["forbidden", "required"]
    allowed_items: frozenset[str]


BAND_RULES: dict[str, BandRules] = {
    # AI_ARCHITECTURE §3.3 and §5.2; explain-back is for 13+ and adults in the MVP (PRD §6.2).
    "5-8": BandRules(
        max_card_words=60,
        min_cards=2,
        max_cards=3,
        max_sentence_words=12,
        max_key_terms=1,
        create_prompt="forbidden",
        allowed_items=frozenset({"mcq", "matching", "flashcard"}),
    ),
    "9-12": BandRules(
        max_card_words=120,
        min_cards=2,
        max_cards=4,
        max_sentence_words=18,
        max_key_terms=3,
        create_prompt="forbidden",
        allowed_items=frozenset({"mcq", "matching", "fill_blank", "flashcard"}),
    ),
    "13-17": BandRules(
        max_card_words=180,
        min_cards=2,
        max_cards=5,
        max_sentence_words=25,
        max_key_terms=4,
        create_prompt="required",
        allowed_items=frozenset({"mcq", "matching", "fill_blank", "flashcard"}),
    ),
    "18+": BandRules(
        max_card_words=220,
        min_cards=2,
        max_cards=5,
        max_sentence_words=30,
        max_key_terms=4,
        create_prompt="required",
        allowed_items=frozenset({"mcq", "matching", "fill_blank", "flashcard"}),
    ),
}
_BANNED_OPTIONS = {"all of the above", "none of the above"}
_NEGATIVE_STEM = re.compile(r"\b(not|except|never)\b", re.IGNORECASE)


def _words(text: str) -> int:
    return len(_WORD_RE.findall(text))


def validate_cards(cards: list[ExplanationCard], band: str) -> list[str]:
    """The Understand-step rules (§3.3), also used on AI stage 1 before stage 2 starts."""
    rules = BAND_RULES[band]
    problems: list[str] = []
    if not rules.min_cards <= len(cards) <= rules.max_cards:
        problems.append(f"cards: {rules.min_cards}-{rules.max_cards} for band {band}")
    for i, card in enumerate(cards, 1):
        if _words(card.body) > rules.max_card_words:
            problems.append(f"cards[{i}].body: at most {rules.max_card_words} words for band {band}")
        for sentence in _SENTENCE_RE.findall(card.body):
            if _words(sentence) > rules.max_sentence_words:
                problems.append(f"cards[{i}].body: sentences of at most {rules.max_sentence_words} words")
                break
        if len(card.key_terms) > rules.max_key_terms:
            problems.append(f"cards[{i}].key_terms: at most {rules.max_key_terms} for band {band}")
    return problems


_DEVANAGARI = re.compile("[ऀ-ॿ]")  # the Devanagari Unicode block
_LETTER = re.compile(r"[^\W\d_]")


def script_problem(texts: list[str], language: str, min_ratio: float = 0.8) -> str | None:
    """§3.3 language check: Hindi and Marathi must be written in Devanagari (at least 80% of
    letters; digits and short English subject terms are allowed). English must not be."""
    letters = [ch for t in texts for ch in t if _LETTER.match(ch)]
    if not letters:
        return "no text"
    ratio = sum(1 for ch in letters if _DEVANAGARI.match(ch)) / len(letters)
    if language in ("hi", "mr") and ratio < min_ratio:
        return f"write in Devanagari script ({ratio:.0%} of letters are)"
    if language == "en" and ratio > 1 - min_ratio:
        return "write in English"
    return None


def validate_for_band(content: JourneyContent, band: str) -> list[str]:
    """Return every problem found (empty means valid), so an author sees them all at once."""
    rules = BAND_RULES[band]
    problems = validate_cards(content.cards, band)
    if rules.create_prompt == "required" and content.create_prompt is None:
        problems.append(f"create_prompt: required for band {band}")
    if rules.create_prompt == "forbidden" and content.create_prompt is not None:
        problems.append(f"create_prompt: not used for band {band}")
    scored = 0
    for i, item in enumerate(content.items, 1):
        if item.type not in rules.allowed_items:
            problems.append(f"items[{i}]: {item.type} is not used for band {band}")
        if item.type != "flashcard":
            scored += 1
        if isinstance(item, McqItem):
            if any(o.strip().casefold() in _BANNED_OPTIONS for o in item.options):
                problems.append(f'items[{i}]: no "all/none of the above"')
            if band in ("5-8", "9-12") and _NEGATIVE_STEM.search(item.stem):
                problems.append(f"items[{i}]: no negatively worded stems for band {band}")
    if scored < 3:
        problems.append("items: at least 3 scored items (not flashcards)")
    return problems
