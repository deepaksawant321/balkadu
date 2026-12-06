"""Content HTTP routes: public catalogue structure and the staff graph editor."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status

from balkadu.modules.content import library, service
from balkadu.modules.content.library_schemas import (
    JourneyAdminRow,
    JourneyAdminView,
    JourneyCreate,
    JourneyPublish,
    JourneyUnpublish,
    JourneyVersionCreate,
)
from balkadu.modules.content.schemas import (
    BoardOut,
    BoardTag,
    EdgeCreate,
    NodeCreate,
    NodeDetail,
    NodeOut,
    NodeUpdate,
    SubjectOut,
    TopicHit,
)
from balkadu.modules.identity.deps import require_staff
from balkadu.modules.identity.schemas import AuthContext
from balkadu.platform.deps import SessionDep

router = APIRouter(prefix="/api/v1/content", tags=["content"])
admin = APIRouter(prefix="/api/v1/admin/content", tags=["admin:content"])

StaffDep = Annotated[AuthContext, Depends(require_staff("reviewer", "super_admin"))]
_PUBLIC_CACHE = {"Cache-Control": "public, max-age=300"}


@router.get("/subjects", response_model=list[SubjectOut], response_model_by_alias=True)
async def subjects(session: SessionDep, response: Response) -> list[SubjectOut]:
    response.headers.update(_PUBLIC_CACHE)
    return await service.list_subjects(session)


@router.get("/boards", response_model=list[BoardOut], response_model_by_alias=True)
async def boards(session: SessionDep, response: Response) -> list[BoardOut]:
    response.headers.update(_PUBLIC_CACHE)
    return await service.list_boards(session)


@router.get("/nodes", response_model=list[NodeOut], response_model_by_alias=True)
async def nodes(
    session: SessionDep,
    kind: Literal["subject", "chapter", "skill", "topic"] | None = None,
    subject: str | None = Query(default=None, pattern=r"^[a-z_]{2,30}$"),
    parent_id: Annotated[UUID | None, Query(alias="parentId")] = None,
    board: Literal["cbse", "mh_ssc", "icse", "other"] | None = None,
    class_level: Annotated[int | None, Query(alias="classLevel", ge=1, le=12)] = None,
) -> list[NodeOut]:
    return await service.list_nodes(
        session, kind=kind, subject=subject, parent_id=parent_id, board=board, class_level=class_level
    )


@router.get("/nodes/{node_id}", response_model=NodeDetail, response_model_by_alias=True)
async def node(node_id: UUID, session: SessionDep) -> NodeDetail:
    return await service.get_node(session, node_id)


@router.get("/topics/search", response_model=list[TopicHit], response_model_by_alias=True)
async def search(
    session: SessionDep,
    q: str = Query(min_length=2, max_length=80),
    subject: str | None = Query(default=None, pattern=r"^[a-z_]{2,30}$"),
    limit: int = Query(default=20, ge=1, le=50),
) -> list[TopicHit]:
    return await service.search_topics(session, q, subject=subject, limit=limit)


# ---------------------------------------------------------------------------- staff
@admin.get("/nodes", response_model=list[NodeOut], response_model_by_alias=True)
async def admin_nodes(
    ctx: StaffDep,
    session: SessionDep,
    kind: Literal["subject", "chapter", "skill", "topic"] | None = None,
    subject: str | None = Query(default=None, pattern=r"^[a-z_]{2,30}$"),
    parent_id: Annotated[UUID | None, Query(alias="parentId")] = None,
    status_: Annotated[Literal["draft", "active", "retired"] | None, Query(alias="status")] = None,
) -> list[NodeOut]:
    """Like the public list, but drafts and retired nodes are included."""
    rows = await service.list_nodes(
        session, kind=kind, subject=subject, parent_id=parent_id, board=None, class_level=None, include_inactive=True
    )
    return [n for n in rows if status_ is None or n.status == status_]


@admin.get("/nodes/{node_id}", response_model=NodeDetail, response_model_by_alias=True)
async def admin_node(node_id: UUID, ctx: StaffDep, session: SessionDep) -> NodeDetail:
    return await service.get_node(session, node_id, include_inactive=True)


@admin.post("/nodes", status_code=status.HTTP_201_CREATED, response_model=NodeDetail, response_model_by_alias=True)
async def create_node(body: NodeCreate, request: Request, ctx: StaffDep, session: SessionDep) -> NodeDetail:
    n = await service.create_node(session, ctx, body, request.state.request_id)
    return await service.get_node(session, n.id, include_inactive=True)


@admin.patch("/nodes/{node_id}", response_model=NodeDetail, response_model_by_alias=True)
async def update_node(
    node_id: UUID, body: NodeUpdate, request: Request, ctx: StaffDep, session: SessionDep
) -> NodeDetail:
    await service.update_node(session, ctx, node_id, body, request.state.request_id)
    return await service.get_node(session, node_id, include_inactive=True)


@admin.post("/edges", status_code=status.HTTP_204_NO_CONTENT)
async def add_edge(body: EdgeCreate, request: Request, ctx: StaffDep, session: SessionDep) -> Response:
    await service.add_edge(session, ctx, body, request.state.request_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@admin.post("/edges/delete", status_code=status.HTTP_204_NO_CONTENT)
async def remove_edge(body: EdgeCreate, request: Request, ctx: StaffDep, session: SessionDep) -> Response:
    await service.remove_edge(session, ctx, body, request.state.request_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@admin.put("/nodes/{node_id}/board-tags", status_code=status.HTTP_204_NO_CONTENT)
async def board_tags(
    node_id: UUID, body: list[BoardTag], request: Request, ctx: StaffDep, session: SessionDep
) -> Response:
    await service.set_board_tags(session, ctx, node_id, body, request.state.request_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------------------- journey library (staff)
@admin.post(
    "/journeys", status_code=status.HTTP_201_CREATED, response_model=JourneyAdminView, response_model_by_alias=True
)
async def create_journey(body: JourneyCreate, request: Request, ctx: StaffDep, session: SessionDep) -> JourneyAdminView:
    journey = await library.create_journey(session, ctx, body, request.state.request_id)
    return await library.admin_view(session, journey.id)


@admin.get("/journeys", response_model=list[JourneyAdminRow], response_model_by_alias=True)
async def list_journeys(
    ctx: StaffDep,
    session: SessionDep,
    node_id: Annotated[UUID | None, Query(alias="nodeId")] = None,
    status_: Annotated[
        Literal["draft", "in_review", "published", "unpublished", "rejected"] | None, Query(alias="status")
    ] = None,
) -> list[JourneyAdminRow]:
    return await library.admin_list(session, node_id=node_id, status=status_)


@admin.get("/journeys/{journey_id}", response_model=JourneyAdminView, response_model_by_alias=True)
async def get_journey(journey_id: UUID, ctx: StaffDep, session: SessionDep) -> JourneyAdminView:
    return await library.admin_view(session, journey_id)


@admin.post(
    "/journeys/{journey_id}/versions",
    status_code=status.HTTP_201_CREATED,
    response_model=JourneyAdminView,
    response_model_by_alias=True,
)
async def add_journey_version(
    journey_id: UUID, body: JourneyVersionCreate, request: Request, ctx: StaffDep, session: SessionDep
) -> JourneyAdminView:
    await library.add_version(session, ctx, journey_id, body.content, request.state.request_id)
    return await library.admin_view(session, journey_id)


@admin.post("/journeys/{journey_id}/publish", response_model=JourneyAdminView, response_model_by_alias=True)
async def publish_journey(
    journey_id: UUID, body: JourneyPublish, request: Request, ctx: StaffDep, session: SessionDep
) -> JourneyAdminView:
    await library.publish(session, ctx, journey_id, body.version, request.state.request_id)
    return await library.admin_view(session, journey_id)


@admin.post("/journeys/{journey_id}/unpublish", response_model=JourneyAdminView, response_model_by_alias=True)
async def unpublish_journey(
    journey_id: UUID, body: JourneyUnpublish, request: Request, ctx: StaffDep, session: SessionDep
) -> JourneyAdminView:
    await library.unpublish(session, ctx, journey_id, body.reason, request.state.request_id)
    return await library.admin_view(session, journey_id)
