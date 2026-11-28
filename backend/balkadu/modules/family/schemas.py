"""Public DTOs of the family module."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from balkadu.platform.schema import ApiModel

Lang = Literal["en", "hi", "mr"]
Band = Literal["5-8", "9-12", "13-17", "18+"]
AccessMode = Literal["self", "child_mode", "pin_login", "teen_login"]
Board = Literal["cbse", "mh_ssc", "icse", "other"]
Purpose = Literal["learning_service", "parent_reports", "aggregate_improvement"]

_INTEREST_MAX = 10


def _clean_interests(values: list[str]) -> list[str]:
    out: list[str] = []
    for v in values:
        v = v.strip().lower()
        if v and v not in out:
            if len(v) > 30:
                raise ValueError("interest too long")
            out.append(v)
    return out[:_INTEREST_MAX]


class SelfProfileCreate(ApiModel):
    display_name: str = Field(min_length=2, max_length=20)
    preferred_language: Lang = "en"
    interests: list[str] = Field(default_factory=list, max_length=_INTEREST_MAX)

    _interests = field_validator("interests")(_clean_interests)


class ConsentGrant(ApiModel):
    notice_id: UUID
    purposes: list[Purpose] = Field(min_length=2)
    declaration: bool  # "I am this child's parent or legal guardian" (pending counsel-approved method)


class ChildProfileCreate(ApiModel):
    display_name: str = Field(min_length=2, max_length=20)
    birth_year: int = Field(ge=1990, le=2100)
    birth_month: int = Field(ge=1, le=12)
    preferred_language: Lang = "en"
    access_mode: Literal["child_mode", "pin_login", "teen_login"] = "child_mode"
    school_name: str | None = Field(default=None, max_length=120)
    class_level: int | None = Field(default=None, ge=1, le=12)
    board: Board | None = None
    avatar_key: str = Field(default="default", pattern=r"^[a-z0-9_-]{1,40}$")
    interests: list[str] = Field(default_factory=list, max_length=_INTEREST_MAX)
    consent: ConsentGrant

    _interests = field_validator("interests")(_clean_interests)


class ProfileUpdate(ApiModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=20)
    preferred_language: Lang | None = None
    avatar_key: str | None = Field(default=None, pattern=r"^[a-z0-9_-]{1,40}$")
    interests: list[str] | None = Field(default=None, max_length=_INTEREST_MAX)
    school_name: str | None = Field(default=None, max_length=120)
    class_level: int | None = Field(default=None, ge=1, le=12)
    board: Board | None = None

    @field_validator("interests")
    @classmethod
    def _interests(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else _clean_interests(v)


class ControlsOut(ApiModel):
    daily_time_limit_min: int | None
    ai_followups_per_day: int
    generations_enabled: bool
    generations_per_day: int
    blocked_categories: list[str]
    conversation_review: bool
    weekly_email: bool


class ProfileOut(ApiModel):
    id: UUID
    kind: Literal["self", "child"]
    display_name: str
    band: Band
    preferred_language: Lang
    avatar_key: str
    access_mode: AccessMode
    status: Literal["pending_consent", "active", "locked", "pending_deletion"]
    school_name: str | None
    class_level: int | None
    board: Board | None
    interests: list[str]
    username: str | None = None
    controls: ControlsOut | None = None
    created_at: datetime


class ConsentNoticeOut(ApiModel):
    id: UUID
    version: str
    language: Lang
    purposes: list[dict]


class LearnerCredentialSet(ApiModel):
    secret: str = Field(min_length=6, max_length=128)  # 6-digit PIN (9–12) or password ≥ 8 (13–17)
    username: str | None = Field(default=None, pattern=r"^[A-Za-z][A-Za-z0-9]{5,23}$")


class LearnerCredentialOut(ApiModel):
    username: str
    kind: Literal["pin", "password"]


class ActiveProfileSet(ApiModel):
    profile_id: UUID
    child_mode: bool = False


class DeletionScheduled(ApiModel):
    subject_id: UUID
    grace_until: datetime
