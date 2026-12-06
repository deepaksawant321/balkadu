"""ORM mirror of family and controls tables (database/migrations/0002, 0003). Private to this module."""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Boolean, Date, FetchedValue, LargeBinary, SmallInteger, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from balkadu.platform.db import Base

TZ = TIMESTAMP(timezone=True)


class LearnerProfile(Base):
    __tablename__ = "learner_profiles"
    __table_args__ = {"schema": "family"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    owner_account_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    kind: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(Text)
    birth_year: Mapped[int] = mapped_column(SmallInteger)
    birth_month: Mapped[int] = mapped_column(SmallInteger)
    birth_corrections: Mapped[int] = mapped_column(SmallInteger, server_default=FetchedValue())
    current_band: Mapped[str] = mapped_column(Text)
    preferred_language: Mapped[str] = mapped_column(Text)
    avatar_key: Mapped[str] = mapped_column(Text, server_default=FetchedValue())
    school_name: Mapped[str | None] = mapped_column(Text)
    class_level: Mapped[int | None] = mapped_column(SmallInteger)
    board: Mapped[str | None] = mapped_column(Text)
    access_mode: Mapped[str] = mapped_column(Text)
    interests: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    status: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue(), server_onupdate=FetchedValue())
    last_active_at: Mapped[datetime | None] = mapped_column(TZ)


class Guardianship(Base):
    __tablename__ = "guardianships"
    __table_args__ = {"schema": "family"}

    profile_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    guardian_account_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    relationship: Mapped[str] = mapped_column(Text, default="parent")
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)


class ConsentNotice(Base):
    __tablename__ = "consent_notices"
    __table_args__ = {"schema": "family"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    version: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(Text)
    purposes: Mapped[list] = mapped_column(JSONB)
    body_sha256: Mapped[bytes] = mapped_column(LargeBinary)
    published_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())
    retired_at: Mapped[datetime | None] = mapped_column(TZ)


class ConsentRecord(Base):
    __tablename__ = "consent_records"
    __table_args__ = {"schema": "family"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    profile_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    subject_ref: Mapped[bytes] = mapped_column(LargeBinary)
    parent_account_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    parent_ref: Mapped[bytes] = mapped_column(LargeBinary)
    ref_key_version: Mapped[int] = mapped_column(SmallInteger)
    notice_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    purposes: Mapped[list[str]] = mapped_column(ARRAY(Text))
    scope_ref: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    method: Mapped[str] = mapped_column(Text)
    verification_ref: Mapped[str | None] = mapped_column(Text)
    ip_hash: Mapped[bytes | None] = mapped_column(LargeBinary)
    device_hash: Mapped[bytes | None] = mapped_column(LargeBinary)
    granted_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())
    withdrawn_at: Mapped[datetime | None] = mapped_column(TZ)
    superseded_by: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    retain_until: Mapped[date] = mapped_column(Date)


class ChildControls(Base):
    __tablename__ = "child_controls"
    __table_args__ = {"schema": "controls"}

    profile_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    daily_time_limit_min: Mapped[int | None] = mapped_column(SmallInteger)
    ai_followups_per_day: Mapped[int] = mapped_column(SmallInteger)
    generations_enabled: Mapped[bool] = mapped_column(Boolean)
    generations_per_day: Mapped[int] = mapped_column(SmallInteger)
    blocked_categories: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    conversation_review: Mapped[bool] = mapped_column(Boolean, default=False)
    weekly_email: Mapped[bool] = mapped_column(Boolean, default=True)
    streaks_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue(), server_onupdate=FetchedValue())
    updated_by: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
