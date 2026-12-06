"""Time-limit routes (/api/v1/time/*): the learner's own meter, and a parent's PIN extension."""

from __future__ import annotations

from fastapi import APIRouter

from balkadu.modules.family import service as family
from balkadu.modules.identity.deps import AuthDep
from balkadu.modules.timeguard import service
from balkadu.modules.timeguard.schemas import ExtendRequest, Heartbeat, TimeStatus
from balkadu.platform.deps import SessionDep, SettingsDep

router = APIRouter(prefix="/api/v1/time", tags=["time"])


@router.get("/status", response_model=TimeStatus, response_model_by_alias=True)
async def time_status(ctx: AuthDep, session: SessionDep) -> TimeStatus:
    return await service.status(session, await family.current_learner(session, ctx))


@router.post("/heartbeat", response_model=TimeStatus, response_model_by_alias=True)
async def heartbeat(body: Heartbeat, ctx: AuthDep, session: SessionDep) -> TimeStatus:
    return await service.heartbeat(session, await family.current_learner(session, ctx), body.seconds)


@router.post("/extend", response_model=TimeStatus, response_model_by_alias=True)
async def extend(body: ExtendRequest, ctx: AuthDep, session: SessionDep, settings: SettingsDep) -> TimeStatus:
    profile = await family.current_learner(session, ctx)
    return await service.extend_today(session, settings, ctx, profile, body.pin, body.minutes)
