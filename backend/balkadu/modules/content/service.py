"""Content service: subjects, boards and the curriculum knowledge graph
(subject → chapter → skill, plus topics). Graph integrity (single parent,
acyclic prerequisites) is enforced by the database; this layer maps violations
to clean API errors."""

from __future__ import annotations

import re
import unicodedata
from uuid import UUID

from sqlalchemy import Float, and_, cast, delete, func, literal, or_, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.content.models import Board, Node, NodeBoardTag, NodeEdge, Subject
from balkadu.modules.content.schemas import (
    BoardOut,
    BoardTag,
    EdgeCreate,
    I18nText,
    NodeCreate,
    NodeDetail,
    NodeOut,
    NodeUpdate,
    SubjectOut,
    TopicHit,
)
from balkadu.modules.identity.schemas import AuthContext
from balkadu.platform.audit import audit
from balkadu.platform.errors import Conflict, NotFound, Unprocessable

# Which parent kinds each node kind may hang under (part_of)
_ALLOWED_PARENT = {"chapter": {"subject"}, "skill": {"chapter"}, "topic": {"subject", "chapter", "skill"}}


def normalise_label(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).strip().lower()
    return re.sub(r"\s+", " ", text)[:120]


def _i18n(value: dict | None) -> I18nText | None:
    return I18nText.model_validate(value) if value else None


def to_out(node: Node) -> NodeOut:
    return NodeOut(
        id=node.id,
        kind=node.kind,
        code=node.code,
        subject_code=node.subject_code,
        title=I18nText.model_validate(node.title),
        description=_i18n(node.description),
        class_min=node.class_min,
        class_max=node.class_max,
        status=node.status,
        categories=list(node.own_categories or []),
        effective_categories=list(node.categories or []),
    )


# =============================================================================
# Reads (public catalogue structure: no personal data)
# =============================================================================
async def list_subjects(session: AsyncSession) -> list[SubjectOut]:
    rows = (await session.execute(select(Subject).order_by(Subject.sort_order, Subject.code))).scalars()
    return [
        SubjectOut(
            code=s.code, name=I18nText.model_validate(s.name), sort_order=s.sort_order, is_curiosity=s.is_curiosity
        )
        for s in rows
    ]


async def list_boards(session: AsyncSession) -> list[BoardOut]:
    rows = (await session.execute(select(Board).order_by(Board.code))).scalars()
    return [BoardOut(code=b.code, name=I18nText.model_validate(b.name)) for b in rows]


async def list_nodes(
    session: AsyncSession,
    *,
    kind: str | None,
    subject: str | None,
    parent_id: UUID | None,
    board: str | None,
    class_level: int | None,
    include_inactive: bool = False,
    limit: int = 200,
) -> list[NodeOut]:
    stmt = select(Node)
    if not include_inactive:
        stmt = stmt.where(Node.status == "active")
    if kind:
        stmt = stmt.where(Node.kind == kind)
    if subject:
        stmt = stmt.where(Node.subject_code == subject)
    if parent_id:
        children = select(NodeEdge.from_node).where(NodeEdge.to_node == parent_id, NodeEdge.relation == "part_of")
        stmt = stmt.where(Node.id.in_(children))
    if board or class_level:
        tag = select(NodeBoardTag.node_id)
        if board:
            tag = tag.where(NodeBoardTag.board_code == board)
        if class_level:
            tag = tag.where(NodeBoardTag.class_level == class_level)
        stmt = stmt.where(Node.id.in_(tag))
    stmt = stmt.order_by(Node.kind, Node.code, Node.created_at).limit(limit)
    return [to_out(n) for n in (await session.execute(stmt)).scalars()]


async def _get(session: AsyncSession, node_id: UUID) -> Node:
    node = await session.get(Node, node_id)
    if node is None:
        raise NotFound("Topic not found.", code="node_not_found")
    return node


async def get_node(session: AsyncSession, node_id: UUID, *, include_inactive: bool = False) -> NodeDetail:
    node = await _get(session, node_id)
    if node.status != "active" and not include_inactive:
        raise NotFound("Topic not found.", code="node_not_found")
    parent_id = select(NodeEdge.to_node).where(NodeEdge.from_node == node.id, NodeEdge.relation == "part_of")
    parent = (await session.execute(select(Node).where(Node.id.in_(parent_id)))).scalar_one_or_none()
    child_ids = select(NodeEdge.from_node).where(NodeEdge.to_node == node.id, NodeEdge.relation == "part_of")
    child_stmt = select(Node).where(Node.id.in_(child_ids)).order_by(Node.code, Node.created_at)
    if not include_inactive:
        child_stmt = child_stmt.where(Node.status == "active")
    children = (await session.execute(child_stmt)).scalars().all()
    prereq_ids = select(NodeEdge.from_node).where(NodeEdge.to_node == node.id, NodeEdge.relation == "prerequisite")
    prereqs = (await session.execute(select(Node).where(Node.id.in_(prereq_ids)).order_by(Node.code))).scalars().all()
    tags = (
        (
            await session.execute(
                select(NodeBoardTag)
                .where(NodeBoardTag.node_id == node.id)
                .order_by(NodeBoardTag.board_code, NodeBoardTag.class_level)
            )
        )
        .scalars()
        .all()
    )
    base = to_out(node)
    return NodeDetail(
        **base.model_dump(),
        parent=to_out(parent) if parent else None,
        children=[to_out(c) for c in children],
        prerequisites=[to_out(p) for p in prereqs],
        board_tags=[
            BoardTag(board_code=t.board_code, class_level=t.class_level, chapter_ref=t.chapter_ref) for t in tags
        ],
    )


async def search_topics(session: AsyncSession, q: str, *, subject: str | None, limit: int = 20) -> list[TopicHit]:
    """Fuzzy search over node titles in all three languages (pg_trgm)."""
    query = normalise_label(q)
    if len(query) < 2:
        raise Unprocessable("Type at least 2 characters.", code="query_too_short")
    title_en = func.coalesce(Node.title["en"].astext, "")
    title_hi = func.coalesce(Node.title["hi"].astext, "")
    title_mr = func.coalesce(Node.title["mr"].astext, "")
    score = func.greatest(
        func.similarity(func.lower(title_en), query), func.similarity(title_hi, query), func.similarity(title_mr, query)
    )
    pattern = f"%{query.replace('%', '').replace('_', '')}%"
    stmt = (
        select(Node, cast(score, Float).label("score"))
        .where(Node.status == "active", Node.kind.in_(("chapter", "skill", "topic")))
        .where(or_(score > literal(0.2), title_en.ilike(pattern), title_hi.ilike(pattern), title_mr.ilike(pattern)))
    )
    if subject:
        stmt = stmt.where(Node.subject_code == subject)
    stmt = stmt.order_by(score.desc(), Node.code).limit(limit)
    rows = (await session.execute(stmt)).all()
    return [TopicHit(**to_out(n).model_dump(), score=round(float(s or 0), 4)) for n, s in rows]


async def refresh_categories(session: AsyncSession, node: Node) -> None:
    """Recompute the effective categories of a node and everything under it (migration 0021),
    and reload the node so the caller sees them."""
    await session.execute(text("SELECT content.refresh_categories(:n)"), {"n": node.id})
    await session.refresh(node, ["categories"])


# =============================================================================
# Staff writes (admin API; audited)
# =============================================================================
async def create_node(session: AsyncSession, ctx: AuthContext, data: NodeCreate, request_id: str | None) -> Node:
    if data.subject_code and await session.get(Subject, data.subject_code) is None:
        raise Unprocessable("Unknown subject.", code="subject_unknown")
    parent: Node | None = None
    if data.parent_id:
        parent = await _get(session, data.parent_id)
        if parent.kind not in _ALLOWED_PARENT.get(data.kind, set()):
            raise Unprocessable(f"A {data.kind} cannot be placed under a {parent.kind}.", code="parent_kind_invalid")
        if data.subject_code and parent.subject_code and parent.subject_code != data.subject_code:
            raise Unprocessable("Parent belongs to a different subject.", code="parent_subject_mismatch")
    node = Node(
        kind=data.kind,
        code=data.code,
        subject_code=data.subject_code,
        title=data.title.model_dump(exclude_none=True),
        description=data.description.model_dump(exclude_none=True) if data.description else None,
        class_min=data.class_min,
        class_max=data.class_max,
        status=data.status,
        own_categories=list(data.categories),
        categories=list(data.categories),
        normalized_label=normalise_label(data.title.en) if data.kind == "topic" else None,
    )
    session.add(node)
    try:
        await session.flush()
        if parent is not None:
            session.add(NodeEdge(from_node=node.id, to_node=parent.id, relation="part_of", weight=1.0))
            await session.flush()
        await refresh_categories(session, node)
    except IntegrityError as exc:
        raise Conflict("A topic with this code or label already exists.", code="node_exists") from exc
    await audit(
        session,
        actor_type="staff",
        actor_ref=ctx.account_id,
        action="content.node_created",
        resource_type="content_node",
        resource_ref=node.id,
        request_id=request_id,
        metadata={"kind": node.kind, "code": node.code},
    )
    return node


async def update_node(
    session: AsyncSession, ctx: AuthContext, node_id: UUID, patch: NodeUpdate, request_id: str | None
) -> Node:
    node = await _get(session, node_id)
    changes = patch.model_dump(exclude_unset=True)
    if "title" in changes:
        if patch.title is None:
            raise Unprocessable("title cannot be empty.", code="field_required")
        node.title = patch.title.model_dump(exclude_none=True)
        if node.kind == "topic":
            node.normalized_label = normalise_label(patch.title.en)
    if "description" in changes:
        node.description = patch.description.model_dump(exclude_none=True) if patch.description else None
    if "categories" in changes:
        node.own_categories = list(patch.categories or [])
    for f in ("class_min", "class_max", "status"):
        if f in changes:
            if f == "status" and changes[f] is None:
                raise Unprocessable("status cannot be empty.", code="field_required")
            setattr(node, f, changes[f])
    if node.class_min and node.class_max and node.class_min > node.class_max:
        raise Unprocessable("class_min must be ≤ class_max.", code="class_range_invalid")
    try:
        await session.flush()
        if "categories" in changes:
            await refresh_categories(session, node)
    except IntegrityError as exc:
        raise Conflict("A topic with this label already exists.", code="node_exists") from exc
    await audit(
        session,
        actor_type="staff",
        actor_ref=ctx.account_id,
        action="content.node_updated",
        resource_type="content_node",
        resource_ref=node.id,
        request_id=request_id,
        metadata={"fields": sorted(changes)},
    )
    return node


async def add_edge(session: AsyncSession, ctx: AuthContext, data: EdgeCreate, request_id: str | None) -> None:
    src, dst = await _get(session, data.from_node), await _get(session, data.to_node)
    if data.relation == "prerequisite" and (src.kind != "skill" or dst.kind != "skill"):
        raise Unprocessable("Prerequisites link skills to skills.", code="prerequisite_kind_invalid")
    from_node, to_node = data.from_node, data.to_node
    if data.relation == "related" and str(from_node) > str(to_node):
        from_node, to_node = to_node, from_node  # stored once, smaller id first
    if data.relation == "prerequisite" and await _reaches(session, start=to_node, target=from_node):
        # Checked here for a clean error; the DB trigger remains the backstop under races.
        raise Conflict("That prerequisite would create a loop.", code="edge_cycle")
    session.add(NodeEdge(from_node=from_node, to_node=to_node, relation=data.relation, weight=data.weight))
    try:
        await session.flush()
    except IntegrityError as exc:
        raise Conflict("This link already exists.", code="edge_exists") from exc
    except DBAPIError as exc:
        if "would create a cycle" in str(exc.orig):
            raise Conflict("That prerequisite would create a loop.", code="edge_cycle") from exc
        raise
    await audit(
        session,
        actor_type="staff",
        actor_ref=ctx.account_id,
        action="content.edge_added",
        resource_type="content_node",
        resource_ref=to_node,
        request_id=request_id,
        metadata={"relation": data.relation, "from": str(from_node)},
    )


_REACHES = text(
    """
    WITH RECURSIVE reach(node) AS (
      SELECT to_node FROM content.node_edges WHERE from_node = :start AND relation = 'prerequisite'
      UNION
      SELECT e.to_node FROM content.node_edges e JOIN reach r ON e.from_node = r.node
      WHERE e.relation = 'prerequisite'
    )
    SELECT EXISTS (SELECT 1 FROM reach WHERE node = :target)
    """
)


async def _reaches(session: AsyncSession, *, start: UUID, target: UUID) -> bool:
    return bool((await session.execute(_REACHES, {"start": start, "target": target})).scalar_one())


async def remove_edge(session: AsyncSession, ctx: AuthContext, data: EdgeCreate, request_id: str | None) -> None:
    from_node, to_node = data.from_node, data.to_node
    if data.relation == "related" and str(from_node) > str(to_node):
        from_node, to_node = to_node, from_node
    result = await session.execute(
        delete(NodeEdge).where(
            and_(NodeEdge.from_node == from_node, NodeEdge.to_node == to_node, NodeEdge.relation == data.relation)
        )
    )
    if result.rowcount == 0:
        raise NotFound("Link not found.", code="edge_not_found")
    await audit(
        session,
        actor_type="staff",
        actor_ref=ctx.account_id,
        action="content.edge_removed",
        resource_type="content_node",
        resource_ref=to_node,
        request_id=request_id,
        metadata={"relation": data.relation, "from": str(from_node)},
    )


async def set_board_tags(
    session: AsyncSession, ctx: AuthContext, node_id: UUID, tags: list[BoardTag], request_id: str | None
) -> None:
    node = await _get(session, node_id)
    if node.kind not in ("chapter", "skill"):
        raise Unprocessable("Only chapters and skills map to boards.", code="board_tag_kind_invalid")
    await session.execute(delete(NodeBoardTag).where(NodeBoardTag.node_id == node.id))
    seen: set[tuple[str, int]] = set()
    for t in tags:
        if (t.board_code, t.class_level) in seen:
            raise Unprocessable("Duplicate board and class.", code="board_tag_duplicate")
        seen.add((t.board_code, t.class_level))
        session.add(
            NodeBoardTag(node_id=node.id, board_code=t.board_code, class_level=t.class_level, chapter_ref=t.chapter_ref)
        )
    await session.flush()
    await audit(
        session,
        actor_type="staff",
        actor_ref=ctx.account_id,
        action="content.board_tags_set",
        resource_type="content_node",
        resource_ref=node.id,
        request_id=request_id,
        metadata={"count": len(tags)},
    )


async def find_or_create_topic_node(session: AsyncSession, label: str, subject_code: str | None) -> Node:
    """The topic node a generated journey hangs under (AI_ARCHITECTURE §3.5). Topics are
    deduplicated by their normalised label; the label is the classifier's neutral English
    topic phrase, never the learner's own words."""
    normalised = normalise_label(label)[:120]
    existing = (
        await session.execute(
            select(Node).where(Node.kind == "topic", Node.normalized_label == normalised, Node.status == "active")
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing
    subject = await session.get(Subject, subject_code) if subject_code else None
    node = Node(
        kind="topic",
        subject_code=subject.code if subject else None,
        title={"en": label.strip()[:120]},
        normalized_label=normalised,
        status="active",
    )
    session.add(node)
    await session.flush()
    await refresh_categories(session, node)  # inherits the subject's tags
    return node
