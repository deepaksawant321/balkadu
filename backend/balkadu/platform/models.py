"""ORM mirror of platform tables used by the application."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import FetchedValue, Text
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from balkadu.platform.db import Base

TZ = TIMESTAMP(timezone=True)


class DeletionRequest(Base):
    __tablename__ = "deletion_requests"
    __table_args__ = {"schema": "platform"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    subject_type: Mapped[str] = mapped_column(Text)
    subject_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    reason: Mapped[str] = mapped_column(Text)
    requested_by: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    requested_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())
    grace_until: Mapped[datetime] = mapped_column(TZ)
    status: Mapped[str] = mapped_column(Text, server_default=FetchedValue())
    executed_at: Mapped[datetime | None] = mapped_column(TZ)
