"""Studio HTTP routes (/api/v1/studio/*, AI_ARCHITECTURE §14.2)."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response, status

from balkadu.modules.ai_gateway.service import AIGatewayDep
from balkadu.modules.content.library_schemas import JourneySummary, JourneyView
from balkadu.modules.identity.deps import AuthDep
from balkadu.modules.studio import service
from balkadu.modules.studio.schemas import JourneyRequest, Resolution, SessionOut, SessionStart, SessionUpdate
from balkadu.platform.deps import SessionDep, SettingsDep

router = APIRouter(prefix="/api/v1/studio", tags=["studio"])


@router.post("/journeys", response_model=Resolution, response_model_by_alias=True)
async def request_journey(
    body: JourneyRequest,
    request: Request,
    ctx: AuthDep,
    session: SessionDep,
    settings: SettingsDep,
    gateway: AIGatewayDep,
) -> Resolution:
    return await service.resolve(session, settings, gateway, ctx, body, request.state.request_id)


@router.get("/catalogue", response_model=list[JourneySummary], response_model_by_alias=True)
async def catalogue(
    ctx: AuthDep,
    session: SessionDep,
    node_id: Annotated[UUID | None, Query(alias="nodeId")] = None,
    subject: Annotated[str | None, Query(pattern=r"^[a-z_]{2,30}$")] = None,
) -> list[JourneySummary]:
    return await service.catalogue(session, ctx, node_id=node_id, subject=subject)


@router.get("/journeys/{journey_id}", response_model=JourneyView, response_model_by_alias=True)
async def journey(
    journey_id: UUID, ctx: AuthDep, session: SessionDep, version: Annotated[int | None, Query(ge=1)] = None
) -> JourneyView:
    return await service.journey_view(session, ctx, journey_id, version)


@router.post("/sessions", response_model=SessionOut, response_model_by_alias=True, status_code=status.HTTP_201_CREATED)
async def start_session(body: SessionStart, ctx: AuthDep, session: SessionDep, response: Response) -> SessionOut:
    out, created = await service.start_session(session, ctx, body.journey_id, body.origin)
    if not created:
        response.status_code = status.HTTP_200_OK  # resumed the open session
    return out


@router.get("/sessions", response_model=list[SessionOut], response_model_by_alias=True)
async def list_sessions(
    ctx: AuthDep,
    session: SessionDep,
    status_filter: Annotated[Literal["in_progress", "completed", "abandoned"] | None, Query(alias="status")] = None,
) -> list[SessionOut]:
    return await service.list_sessions(session, ctx, status_filter)


@router.get("/sessions/{session_id}", response_model=SessionOut, response_model_by_alias=True)
async def get_session(session_id: UUID, ctx: AuthDep, session: SessionDep) -> SessionOut:
    return await service.get_session(session, ctx, session_id)


@router.patch("/sessions/{session_id}", response_model=SessionOut, response_model_by_alias=True)
async def update_session(session_id: UUID, body: SessionUpdate, ctx: AuthDep, session: SessionDep) -> SessionOut:
    return await service.update_session(session, ctx, session_id, body)
