"""Rewards routes (/api/v1/profiles/{id}/rewards, FR-M5-01…08). No leaderboards or comparisons
(BR-RWD-4): every read is about one profile."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Response, status

from balkadu.modules.family import service as family
from balkadu.modules.identity.deps import AuthDep
from balkadu.modules.rewards import service
from balkadu.modules.rewards.schemas import GoalUpdate, RewardsOut
from balkadu.platform.deps import SessionDep

router = APIRouter(prefix="/api/v1/profiles", tags=["rewards"])


@router.get("/{profile_id}/rewards", response_model=RewardsOut, response_model_by_alias=True)
async def rewards(profile_id: UUID, ctx: AuthDep, session: SessionDep) -> RewardsOut:
    p = await family.load_accessible(session, ctx, profile_id)
    return await service.overview(session, p.id, p.current_band, p.preferred_language)


@router.put("/{profile_id}/rewards/goal", status_code=status.HTTP_204_NO_CONTENT)
async def set_goal(profile_id: UUID, body: GoalUpdate, ctx: AuthDep, session: SessionDep) -> Response:
    p = await family.load_accessible(session, ctx, profile_id)
    await service.set_goal(session, p.id, p.current_band, body.target)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{profile_id}/rewards/badges/{code}/seen", status_code=status.HTTP_204_NO_CONTENT)
async def badge_seen(profile_id: UUID, code: str, ctx: AuthDep, session: SessionDep) -> Response:
    p = await family.load_accessible(session, ctx, profile_id)
    await service.mark_badge_seen(session, p.id, code)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
