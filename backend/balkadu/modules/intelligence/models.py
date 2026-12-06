"""ORM mirror of intelligence tables (database/migrations/0005)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Boolean, Date, FetchedValue, Integer, Numeric, SmallInteger, Text
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from balkadu.platform.db import Base

TZ = TIMESTAMP(timezone=True)


class Evidence(Base):
    """One mastery-eligible observation (FR-M4-03). Append-only, partitioned by `recorded_at`;
    invalidation sets `invalidated_at` instead of deleting."""

    __tablename__ = "evidence"
    __table_args__ = {"schema": "intelligence"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    recorded_at: Mapped[datetime] = mapped_column(TZ, primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(TZ)
    evidence_date: Mapped[date] = mapped_column(Date)
    profile_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    skill_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    source: Mapped[str] = mapped_column(Text)
    attempt_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    attempt_created_at: Mapped[datetime | None] = mapped_column(TZ)
    correct: Mapped[bool] = mapped_column(Boolean)
    first_attempt: Mapped[bool] = mapped_column(Boolean)
    hints_used: Mapped[int] = mapped_column(SmallInteger)
    time_ms: Mapped[int | None] = mapped_column(Integer)
    difficulty: Mapped[int] = mapped_column(SmallInteger)
    weight: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    content_version: Mapped[int] = mapped_column(Integer)
    invalidated_at: Mapped[datetime | None] = mapped_column(TZ)


class Mastery(Base):
    """Current mastery per learner and skill. Derived: always recomputable from evidence."""

    __tablename__ = "mastery"
    __table_args__ = {"schema": "intelligence"}

    profile_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    skill_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    state: Mapped[str] = mapped_column(Text)
    evidence_count: Mapped[int] = mapped_column(Integer)
    distinct_days: Mapped[int] = mapped_column(SmallInteger)
    first_evidence_at: Mapped[datetime | None] = mapped_column(TZ)
    last_evidence_at: Mapped[datetime | None] = mapped_column(TZ)
    mastered_at: Mapped[datetime | None] = mapped_column(TZ)
    model_version: Mapped[str] = mapped_column(Text)
    params: Mapped[dict] = mapped_column(JSONB)


class MasteryTransition(Base):
    __tablename__ = "mastery_transitions"
    __table_args__ = {"schema": "intelligence"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    profile_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    skill_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    from_state: Mapped[str] = mapped_column(Text)
    to_state: Mapped[str] = mapped_column(Text)
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    occurred_at: Mapped[datetime] = mapped_column(TZ)
