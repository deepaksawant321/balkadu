"""ORM mirror of content reference data and the knowledge graph (database/migrations/0003)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, FetchedValue, Float, SmallInteger, Text
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from balkadu.platform.db import Base

TZ = TIMESTAMP(timezone=True)


class Subject(Base):
    __tablename__ = "subjects"
    __table_args__ = {"schema": "content"}

    code: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[dict] = mapped_column(JSONB)
    sort_order: Mapped[int] = mapped_column(SmallInteger)
    is_curiosity: Mapped[bool] = mapped_column(Boolean)


class Board(Base):
    __tablename__ = "boards"
    __table_args__ = {"schema": "content"}

    code: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[dict] = mapped_column(JSONB)


class Node(Base):
    __tablename__ = "nodes"
    __table_args__ = {"schema": "content"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    kind: Mapped[str] = mapped_column(Text)
    code: Mapped[str | None] = mapped_column(Text)
    subject_code: Mapped[str | None] = mapped_column(Text)
    title: Mapped[dict] = mapped_column(JSONB)
    description: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    class_min: Mapped[int | None] = mapped_column(SmallInteger)
    class_max: Mapped[int | None] = mapped_column(SmallInteger)
    status: Mapped[str] = mapped_column(Text, server_default=FetchedValue())
    normalized_label: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue(), server_onupdate=FetchedValue())


class NodeEdge(Base):
    __tablename__ = "node_edges"
    __table_args__ = {"schema": "content"}

    from_node: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    to_node: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    relation: Mapped[str] = mapped_column(Text, primary_key=True)
    weight: Mapped[float] = mapped_column(Float, default=1.0)


class NodeBoardTag(Base):
    __tablename__ = "node_board_tags"
    __table_args__ = {"schema": "content"}

    node_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    board_code: Mapped[str] = mapped_column(Text, primary_key=True)
    class_level: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    chapter_ref: Mapped[str | None] = mapped_column(Text)
