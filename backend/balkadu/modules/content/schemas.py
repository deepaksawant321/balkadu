"""Public DTOs of the content module (subjects, boards, knowledge-graph nodes)."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from balkadu.modules.family.policy import BLOCKABLE_CATEGORIES
from balkadu.platform.schema import ApiModel

NodeKind = Literal["subject", "chapter", "skill", "topic"]
Relation = Literal["part_of", "prerequisite", "related"]


def _check_categories(value: list[str] | None) -> list[str] | None:
    """Only codes a parent can block, each once (Q-19)."""
    if value is None:
        return None
    unknown = [c for c in value if c not in BLOCKABLE_CATEGORIES]
    if unknown:
        raise ValueError(f"unknown categories: {', '.join(unknown)}")
    return list(dict.fromkeys(value))


class I18nText(ApiModel):
    en: str = Field(min_length=1, max_length=200)
    hi: str | None = Field(default=None, max_length=200)
    mr: str | None = Field(default=None, max_length=200)


class SubjectOut(ApiModel):
    code: str
    name: I18nText
    sort_order: int
    is_curiosity: bool


class BoardOut(ApiModel):
    code: str
    name: I18nText


class BoardTag(ApiModel):
    board_code: Literal["cbse", "mh_ssc", "icse", "other"]
    class_level: int = Field(ge=1, le=12)
    chapter_ref: str | None = Field(default=None, max_length=80)


class NodeOut(ApiModel):
    id: UUID
    kind: NodeKind
    code: str | None
    subject_code: str | None
    title: I18nText
    description: I18nText | None
    class_min: int | None
    class_max: int | None
    status: Literal["draft", "active", "retired"]
    categories: list[str] = Field(default_factory=list)  # tags staff set on this node (Q-19)
    effective_categories: list[str] = Field(default_factory=list)  # own tags plus those of its ancestors


class NodeDetail(NodeOut):
    parent: NodeOut | None
    children: list[NodeOut]
    prerequisites: list[NodeOut]
    board_tags: list[BoardTag]


class TopicHit(NodeOut):
    score: float


class NodeCreate(ApiModel):
    kind: NodeKind
    code: str | None = Field(default=None, pattern=r"^[A-Z0-9_.]{3,80}$")
    subject_code: str | None = Field(default=None, pattern=r"^[a-z_]{2,30}$")
    title: I18nText
    description: I18nText | None = None
    class_min: int | None = Field(default=None, ge=1, le=12)
    class_max: int | None = Field(default=None, ge=1, le=12)
    parent_id: UUID | None = None
    status: Literal["draft", "active"] = "active"
    categories: list[str] = Field(default_factory=list, max_length=8)

    @field_validator("categories")
    @classmethod
    def _known_categories(cls, v):  # type: ignore[no-untyped-def]
        return _check_categories(v)

    @model_validator(mode="after")
    def _rules(self) -> NodeCreate:
        if self.kind != "topic" and self.code is None:
            raise ValueError("code is required for subject, chapter and skill nodes")
        if self.kind in ("chapter", "skill") and self.subject_code is None:
            raise ValueError("subject_code is required for chapters and skills")
        if self.kind in ("chapter", "skill") and self.parent_id is None:
            raise ValueError("chapters and skills need a parent")
        if self.class_min and self.class_max and self.class_min > self.class_max:
            raise ValueError("class_min must be ≤ class_max")
        return self


class NodeUpdate(ApiModel):
    title: I18nText | None = None
    description: I18nText | None = None
    class_min: int | None = Field(default=None, ge=1, le=12)
    class_max: int | None = Field(default=None, ge=1, le=12)
    status: Literal["draft", "active", "retired"] | None = None
    categories: list[str] | None = Field(default=None, max_length=8)

    @field_validator("categories")
    @classmethod
    def _known_categories(cls, v):  # type: ignore[no-untyped-def]
        return _check_categories(v)


class EdgeCreate(ApiModel):
    from_node: UUID
    to_node: UUID
    relation: Literal["prerequisite", "related"]
    weight: float = Field(default=1.0, gt=0, le=1)

    @field_validator("to_node")
    @classmethod
    def _no_loop(cls, v: UUID, info) -> UUID:  # type: ignore[no-untyped-def]
        if info.data.get("from_node") == v:
            raise ValueError("an edge cannot point to itself")
        return v
