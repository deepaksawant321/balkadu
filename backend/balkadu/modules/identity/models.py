"""ORM mirror of the identity schema (database/migrations/0002). Private to this module."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, FetchedValue, LargeBinary, SmallInteger, String, Text
from sqlalchemy.dialects.postgresql import CITEXT, TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from balkadu.platform.db import Base

TZ = TIMESTAMP(timezone=True)


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = {"schema": "identity"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    phone_e164: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(CITEXT)
    phone_verified_at: Mapped[datetime | None] = mapped_column(TZ)
    email_verified_at: Mapped[datetime | None] = mapped_column(TZ)
    birth_year: Mapped[int] = mapped_column(SmallInteger)
    locale: Mapped[str] = mapped_column(Text, server_default=FetchedValue())
    is_staff: Mapped[bool] = mapped_column(Boolean, server_default=FetchedValue())
    status: Mapped[str] = mapped_column(Text, server_default=FetchedValue())
    terms_version: Mapped[str] = mapped_column(Text)
    terms_accepted_at: Mapped[datetime] = mapped_column(TZ)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue(), server_onupdate=FetchedValue())
    last_login_at: Mapped[datetime | None] = mapped_column(TZ)


class StaffRole(Base):
    __tablename__ = "staff_roles"
    __table_args__ = {"schema": "identity"}

    account_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    role: Mapped[str] = mapped_column(Text, primary_key=True)


class ParentPin(Base):
    __tablename__ = "parent_pins"
    __table_args__ = {"schema": "identity"}

    account_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    pin_hash: Mapped[str] = mapped_column(Text)
    failed_count: Mapped[int] = mapped_column(SmallInteger, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(TZ)


class LearnerCredential(Base):
    __tablename__ = "learner_credentials"
    __table_args__ = {"schema": "identity"}

    profile_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    username: Mapped[str] = mapped_column(CITEXT)
    kind: Mapped[str] = mapped_column(String)
    secret_hash: Mapped[str] = mapped_column(Text)
    must_change: Mapped[bool] = mapped_column(Boolean, default=True)
    failed_count: Mapped[int] = mapped_column(SmallInteger, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(TZ)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())


class Session(Base):
    __tablename__ = "sessions"
    __table_args__ = {"schema": "identity"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    token_sha256: Mapped[bytes] = mapped_column(LargeBinary)
    account_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    learner_profile_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    active_profile_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    child_mode: Mapped[bool] = mapped_column(Boolean, default=False)
    user_agent_hash: Mapped[bytes | None] = mapped_column(LargeBinary)
    ip_hash: Mapped[bytes | None] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())
    last_seen_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())
    expires_at: Mapped[datetime] = mapped_column(TZ)
    revoked_at: Mapped[datetime | None] = mapped_column(TZ)
    revoke_reason: Mapped[str | None] = mapped_column(Text)


class EnrolledDevice(Base):
    """A device a parent approved for their children's PIN logins (migration 0011)."""

    __tablename__ = "enrolled_devices"
    __table_args__ = {"schema": "identity"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    account_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    token_sha256: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())
    last_used_at: Mapped[datetime | None] = mapped_column(TZ)
    revoked_at: Mapped[datetime | None] = mapped_column(TZ)
