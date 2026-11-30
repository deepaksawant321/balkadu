"""Deterministic scoring for MCQ, matching and fill-in; flashcards are never scored
(LEARNING_INTELLIGENCE §6.1; AI_ARCHITECTURE §14.1 `ScoringService.score`). Pure.

The learner saw MCQ options and the matching right-hand column in a stable per-(learner, item)
shuffled order (`library.shuffled_order`). Responses refer to those display positions and are
mapped back to the stored order here, with the same function."""

from __future__ import annotations

from typing import Any, Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic.alias_generators import to_camel

from balkadu.modules.activities.normalise import MAX_ANSWER_CHARS, answers_match
from balkadu.modules.content.library import shuffled_order


class InvalidResponse(ValueError):
    """The response doesn't fit the item (wrong shape, index out of range, incomplete pairs)."""


class ItemLike(Protocol):
    id: UUID
    activity_type: str
    prompt: dict[str, Any]
    answer_key: dict[str, Any] | None


class _Response(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, populate_by_name=True)


class McqResponse(_Response):
    selected_index: int = Field(ge=0, le=3)


class Pair(_Response):
    left: int = Field(ge=0, le=5)
    right: int = Field(ge=0, le=5)


class MatchingResponse(_Response):
    pairs: list[Pair] = Field(min_length=1, max_length=6)


class TextResponse(_Response):
    text: str = Field(max_length=MAX_ANSWER_CHARS)


class ExplainResponse(_Response):
    text: str = Field(max_length=600)  # length rules (20–300 after trimming) are checked by the service


class FlashcardResponse(_Response):
    rating: Literal["again", "hard", "good", "easy"]


RESPONSE_MODELS: dict[str, type[_Response]] = {
    "mcq": McqResponse,
    "matching": MatchingResponse,
    "fill_blank": TextResponse,
    "flashcard": FlashcardResponse,
    "explain_back": ExplainResponse,
}


def parse_response(activity_type: str, response: dict[str, Any]) -> Any:
    try:
        return RESPONSE_MODELS[activity_type].model_validate(response)
    except ValidationError as exc:
        raise InvalidResponse(f"response doesn't fit a {activity_type} item") from exc


def _order(item: ItemLike, profile_id: UUID, n: int) -> list[int]:
    return shuffled_order(profile_id, item.id, n)


def score(item: ItemLike, response: dict[str, Any], profile_id: UUID) -> bool | None:
    """True or False for MCQ, matching and fill-in; None for flashcards (self-rated)."""
    parsed = parse_response(item.activity_type, response)
    key = item.answer_key or {}
    if item.activity_type == "mcq":
        n = len(item.prompt["options"])
        if parsed.selected_index >= n:
            raise InvalidResponse("no option at that position")
        return _order(item, profile_id, n)[parsed.selected_index] == key["correct_index"]
    if item.activity_type == "matching":
        n = len(key["pairs"])
        lefts = [p.left for p in parsed.pairs]
        rights = [p.right for p in parsed.pairs]
        if sorted(lefts) != list(range(n)) or sorted(rights) != list(range(n)):
            raise InvalidResponse("pair every left item with a different right item")
        order = _order(item, profile_id, n)
        # Stored right i belongs to left i; display position d shows stored right order[d].
        return all(order[p.right] == p.left for p in parsed.pairs)
    if item.activity_type == "fill_blank":
        return answers_match(
            parsed.text,
            list(key["accepted"]),
            item.prompt["answer_kind"],
            tolerance=key.get("tolerance"),
            unit=item.prompt.get("unit"),
        )
    if item.activity_type == "flashcard":
        return None
    raise InvalidResponse(f"{item.activity_type} items are not scored here")


def correct_answer(item: ItemLike, profile_id: UUID) -> dict[str, Any] | None:
    """What to show after the final attempt, in the learner's display order."""
    key = item.answer_key or {}
    if item.activity_type == "mcq":
        order = _order(item, profile_id, len(item.prompt["options"]))
        return {"selectedIndex": order.index(key["correct_index"])}
    if item.activity_type == "matching":
        n = len(key["pairs"])
        order = _order(item, profile_id, n)
        return {"pairs": [{"left": i, "right": order.index(i)} for i in range(n)]}
    if item.activity_type == "fill_blank":
        first = next(a for a in key["accepted"] if a != "=equiv")
        unit = item.prompt.get("unit")
        return {"text": f"{first} {unit}" if unit else first}
    return None
