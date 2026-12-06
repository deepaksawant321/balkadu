"""Staff routes: review queue (reviewers) and safety case inbox (moderators). Hidden unless the admin API
is enabled (see `require_staff`)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from balkadu.modules.identity.deps import require_staff
from balkadu.modules.identity.schemas import AuthContext
from balkadu.modules.review import service
from balkadu.modules.review.schemas import CaseClose, CaseInbox, CaseOut, ReviewDecision, ReviewQueue, ReviewTaskOut
from balkadu.platform.deps import SessionDep

router = APIRouter(prefix="/api/v1/admin", tags=["admin-review"])

ReviewerDep = Annotated[AuthContext, Depends(require_staff("reviewer", "super_admin"))]
ModeratorDep = Annotated[AuthContext, Depends(require_staff("moderator", "super_admin"))]


@router.get("/review/tasks", response_model=ReviewQueue, response_model_by_alias=True)
async def review_queue(
    ctx: ReviewerDep,
    session: SessionDep,
    status: str = "open",
    reason: str | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> ReviewQueue:
    return await service.queue(session, status=status, reason=reason, limit=limit)


@router.post("/review/tasks/{task_id}/claim", response_model=ReviewTaskOut, response_model_by_alias=True)
async def claim_task(task_id: UUID, request: Request, ctx: ReviewerDep, session: SessionDep) -> ReviewTaskOut:
    return await service.claim(session, ctx, task_id, request.state.request_id)


@router.post("/review/tasks/{task_id}/decision", response_model=ReviewTaskOut, response_model_by_alias=True)
async def decide_task(
    task_id: UUID, body: ReviewDecision, request: Request, ctx: ReviewerDep, session: SessionDep
) -> ReviewTaskOut:
    return await service.decide(session, ctx, task_id, body, request.state.request_id)


@router.get("/cases", response_model=CaseInbox, response_model_by_alias=True)
async def case_inbox(
    ctx: ModeratorDep,
    session: SessionDep,
    closed: bool = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> CaseInbox:
    return await service.inbox(session, closed=closed, limit=limit)


@router.post("/cases/{case_id}/acknowledge", response_model=CaseOut, response_model_by_alias=True)
async def acknowledge_case(case_id: UUID, request: Request, ctx: ModeratorDep, session: SessionDep) -> CaseOut:
    return await service.acknowledge(session, ctx, case_id, request.state.request_id)


@router.post("/cases/{case_id}/close", response_model=CaseOut, response_model_by_alias=True)
async def close_case(
    case_id: UUID, body: CaseClose, request: Request, ctx: ModeratorDep, session: SessionDep
) -> CaseOut:
    return await service.close(session, ctx, case_id, body, request.state.request_id)
