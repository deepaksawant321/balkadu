"""ORM mirror of content reference data and the knowledge graph (database/migrations/0003)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, FetchedValue, Float, Integer, SmallInteger, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TIMESTAMP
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
    categories: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, server_default=FetchedValue())
    own_categories: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, server_default=FetchedValue())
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


class Journey(Base):
    __tablename__ = "journeys"
    __table_args__ = {"schema": "content"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    node_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    title: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(Text)
    age_band: Mapped[str] = mapped_column(Text)
    difficulty: Mapped[int] = mapped_column(SmallInteger)
    source: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default=FetchedValue())
    current_version: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[float | None] = mapped_column(Float)
    estimated_minutes: Mapped[int | None] = mapped_column(SmallInteger)
    request_count: Mapped[int] = mapped_column(Integer, server_default=FetchedValue())
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())
    updated_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue(), server_onupdate=FetchedValue())
    published_at: Mapped[datetime | None] = mapped_column(TZ)
    unpublished_at: Mapped[datetime | None] = mapped_column(TZ)


class JourneyVersion(Base):
    __tablename__ = "journey_versions"
    __table_args__ = {"schema": "content"}

    journey_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    schema_version: Mapped[int] = mapped_column(SmallInteger)
    content: Mapped[dict] = mapped_column(JSONB)
    prompt_task: Mapped[str | None] = mapped_column(Text)
    prompt_version: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    validation_summary: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_by_account: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(TZ, server_default=FetchedValue())


class Item(Base):
    __tablename__ = "items"
    __table_args__ = {"schema": "content"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    journey_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    journey_version: Mapped[int] = mapped_column(Integer)
    position: Mapped[int] = mapped_column(SmallInteger)
    activity_type: Mapped[str] = mapped_column(Text)
    skill_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    difficulty: Mapped[int] = mapped_column(SmallInteger)
    prompt: Mapped[dict] = mapped_column(JSONB)
    answer_key: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    hints: Mapped[list] = mapped_column(JSONB, default=list)
    explanation: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    rubric: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    key_status: Mapped[str] = mapped_column(Text, server_default=FetchedValue())
    verification_method: Mapped[str | None] = mapped_column(Text)
    verified_at: Mapped[datetime | None] = mapped_column(TZ)
    invalidated_at: Mapped[datetime | None] = mapped_column(TZ)


class ReviewTask(Base):
    __tablename__ = "review_tasks"
    __table_args__ = {"schema": "content"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, server_default=FetchedValue())
    journey_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    journey_version: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(Text)
    priority: Mapped[int] = mapped_column(SmallInteger, default=3)
    status: Mapped[str] = mapped_column(Text, server_default=FetchedValue())
