"""ORM mirror of activities tables (database/migrations/0004, 0016)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Boolean, FetchedValue, Integer, LargeBinary, Numeric, SmallInteger, Text
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from balkadu.platform.db import Base

TZ = TIMESTAMP(timezone=True)


class Attempt(Base):
    """Append-only, partitioned by `created_at`; set it explicitly so the composite key is known."""

    __tablename__ = "attempts"
    __table_args__ = {"schema": "activities"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    created_at: Mapped[datetime] = mapped_column(TZ, primary_key=True)
    answered_at: Mapped[datetime] = mapped_column(TZ)
    profile_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    session_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    attempt_no: Mapped[int] = mapped_column(SmallInteger)
    response: Mapped[dict] = mapped_column(JSONB)
    is_correct: Mapped[bool | None] = mapped_column(Boolean)
    score: Mapped[int | None] = mapped_column(SmallInteger)
    hints_used: Mapped[int] = mapped_column(SmallInteger)
    time_ms: Mapped[int | None] = mapped_column(Integer)
    key_status_at_attempt: Mapped[str] = mapped_column(Text)
    counts_for_mastery: Mapped[bool] = mapped_column(Boolean)
    content_version: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(Text, server_default=FetchedValue())
    excluded_at: Mapped[datetime | None] = mapped_column(TZ)


class Grading(Base):
    __tablename__ = "gradings"
    __table_args__ = {"schema": "activities"}

    attempt_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    attempt_created_at: Mapped[datetime] = mapped_column(TZ, primary_key=True)
    rubric_score: Mapped[int] = mapped_column(SmallInteger)
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    counted: Mapped[bool] = mapped_column(Boolean)
    feedback: Mapped[dict] = mapped_column(JSONB)
    prompt_version: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(Text)
    ai_call_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())


class AttemptRequest(Base):
    __tablename__ = "attempt_requests"
    __table_args__ = {"schema": "activities"}

    profile_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(Text, primary_key=True)
    request_sha256: Mapped[bytes] = mapped_column(LargeBinary)
    result: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())
