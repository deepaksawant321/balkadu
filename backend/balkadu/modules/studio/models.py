"""ORM mirror of studio tables (database/migrations/0004)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import FetchedValue, Integer, SmallInteger, Text
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from balkadu.platform.db import Base

TZ = TIMESTAMP(timezone=True)


class JourneySession(Base):
    __tablename__ = "journey_sessions"
    __table_args__ = {"schema": "studio"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    profile_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    journey_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    journey_version: Mapped[int] = mapped_column(Integer)
    origin: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(Text)
    current_step: Mapped[int] = mapped_column(SmallInteger, server_default=FetchedValue())
    current_item: Mapped[int | None] = mapped_column(SmallInteger)
    status: Mapped[str] = mapped_column(Text, server_default=FetchedValue())
    items_scored: Mapped[int] = mapped_column(SmallInteger, server_default=FetchedValue())
    items_correct: Mapped[int] = mapped_column(SmallInteger, server_default=FetchedValue())
    started_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())
    last_activity_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())
    completed_at: Mapped[datetime | None] = mapped_column(TZ)
