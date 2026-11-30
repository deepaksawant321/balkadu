"""Studio HTTP routes (/api/v1/studio/*, AI_ARCHITECTURE §14.2)."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response, status
from fastapi.responses import StreamingResponse

from balkadu.modules.ai_gateway.service import AIGatewayDep
from balkadu.modules.content.library_schemas import JourneySummary, JourneyView
from balkadu.modules.identity.deps import AuthDep
from balkadu.modules.studio import service
from balkadu.modules.studio.models import GenerationJob
from balkadu.modules.studio.schemas import (
    GenerationQueued,
    JobOut,
    JourneyRequest,
    Resolution,
    SessionOut,
    SessionStart,
    SessionUpdate,
)
from balkadu.platform.deps import KVDep, SessionDep, SettingsDep

router = APIRouter(prefix="/api/v1/studio", tags=["studio"])


@router.post(
    "/journeys",
    response_model=Resolution | GenerationQueued,
    response_model_by_alias=True,
    responses={202: {"model": GenerationQueued, "description": "No library journey: one is being made"}},
)
async def request_journey(
    body: JourneyRequest,
    request: Request,
    response: Response,
    ctx: AuthDep,
    session: SessionDep,
    settings: SettingsDep,
    gateway: AIGatewayDep,
) -> Resolution | GenerationQueued:
    result = await service.resolve(
        session, settings, gateway, request.app.state.generation_runner, ctx, body, request.state.request_id
    )
    if isinstance(result, GenerationQueued):
        response.status_code = status.HTTP_202_ACCEPTED
    return result


@router.get("/jobs/{job_id}", response_model=JobOut, response_model_by_alias=True)
async def get_job(job_id: UUID, ctx: AuthDep, session: SessionDep, kv: KVDep) -> JobOut:
    job, f = await service.own_job(session, ctx, job_id)
    return await service.job_out(session, kv, job, f)


@router.get("/jobs/{job_id}/events", response_class=StreamingResponse)
async def job_events(job_id: UUID, request: Request, ctx: AuthDep, session: SessionDep) -> StreamingResponse:
    """Server-Sent Events for a generation job (§14.2): `stage`, `step_ready` (the Understand
    cards), then `complete` or `failed`. Polls the job row, so it works across instances."""
    _, f = await service.own_job(session, ctx, job_id)  # ownership checked before streaming
    db, kv = request.app.state.db, request.app.state.kv

    async def events() -> AsyncIterator[bytes]:
        last_status, sent_preview = None, False
        loop = asyncio.get_running_loop()
        deadline = loop.time() + SSE_MAX_S
        while True:
            async with db.unit() as s:
                job = await s.get(GenerationJob, job_id)
                assert job is not None
                out = await service.job_out(s, kv, job, f)
            if out.status != last_status:
                last_status = out.status
                yield _sse("stage", {"status": out.status})
            if out.understand is not None and not sent_preview:
                sent_preview = True
                yield _sse("step_ready", out.understand)
            if out.status == "completed":
                yield _sse("complete", {"journeyId": str(out.journey_id), "guidedMode": out.guided_mode})
                return
            if out.status in ("failed", "blocked", "cancelled"):
                yield _sse(
                    "failed",
                    out.model_dump(by_alias=True, mode="json", include={"failure_code", "message", "suggestions"}),
                )
                return
            if await request.is_disconnected() or loop.time() > deadline:
                return  # the app can reconnect or poll GET /jobs/{id}
            await asyncio.sleep(SSE_POLL_S)

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


SSE_POLL_S = 0.5
SSE_MAX_S = 60.0


def _sse(event: str, data: object) -> bytes:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode()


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
