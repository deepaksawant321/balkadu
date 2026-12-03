"""Follow-up routes: ask in a lesson, read the lesson's questions, parent conversation review."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Request

from balkadu.modules.ai_gateway.service import AIGatewayDep
from balkadu.modules.followups import service
from balkadu.modules.followups.schemas import FollowupList, FollowupRequest, FollowupResult
from balkadu.modules.identity.deps import AuthDep
from balkadu.platform.deps import SessionDep, SettingsDep

router = APIRouter(prefix="/api/v1", tags=["followups"])


@router.post(
    "/studio/sessions/{session_id}/followups",
    response_model=FollowupResult,
    response_model_by_alias=True,
    status_code=201,
)
async def ask(
    session_id: UUID,
    body: FollowupRequest,
    request: Request,
    ctx: AuthDep,
    session: SessionDep,
    settings: SettingsDep,
    gateway: AIGatewayDep,
) -> FollowupResult:
    return await service.ask(session, settings, gateway, ctx, session_id, body, request.state.request_id)


@router.get("/studio/sessions/{session_id}/followups", response_model=FollowupList, response_model_by_alias=True)
async def list_for_session(session_id: UUID, ctx: AuthDep, session: SessionDep) -> FollowupList:
    return await service.for_session(session, ctx, session_id)


@router.get("/profiles/{profile_id}/followups", response_model=FollowupList, response_model_by_alias=True)
async def conversation_review(profile_id: UUID, ctx: AuthDep, session: SessionDep) -> FollowupList:
    return await service.conversation_review(session, ctx, profile_id)
