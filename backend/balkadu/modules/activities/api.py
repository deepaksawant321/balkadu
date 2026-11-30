"""Activities HTTP routes (/api/v1/activities/*, AI_ARCHITECTURE §14.2)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Request, Response, status

from balkadu.modules.activities import service
from balkadu.modules.activities.schemas import AttemptResult, AttemptSubmit, ReportCreate, ReportOut
from balkadu.modules.ai_gateway.service import AIGatewayDep
from balkadu.modules.identity.deps import AuthDep
from balkadu.platform.deps import SessionDep, SettingsDep

router = APIRouter(prefix="/api/v1/activities", tags=["activities"])

IdempotencyKey = Annotated[
    str,
    Header(
        alias="Idempotency-Key",
        pattern=r"^[A-Za-z0-9_-]{8,64}$",
        description="Chosen by the app per answer; a repeat returns the first result (offline sync, FR-M3-07).",
    ),
]


@router.post(
    "/attempts",
    response_model=AttemptResult,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
    responses={200: {"model": AttemptResult, "description": "A repeat of an earlier submission (Idempotent-Replayed)"}},
)
async def submit_attempt(
    body: AttemptSubmit,
    idempotency_key: IdempotencyKey,
    request: Request,
    response: Response,
    ctx: AuthDep,
    session: SessionDep,
    settings: SettingsDep,
    gateway: AIGatewayDep,
) -> AttemptResult:
    result, replayed = await service.submit_attempt(
        session, settings, gateway, ctx, idempotency_key, body, request.state.request_id
    )
    if replayed:
        response.status_code = status.HTTP_200_OK
        response.headers["Idempotent-Replayed"] = "true"
    return result


@router.post(
    "/items/{item_id}/reports",
    response_model=ReportOut,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
    responses={200: {"model": ReportOut, "description": "Already reported: the open case"}},
)
async def report_item(
    item_id: UUID, body: ReportCreate, response: Response, ctx: AuthDep, session: SessionDep, settings: SettingsDep
) -> ReportOut:
    case_id, created = await service.report_item(session, settings, ctx, item_id, body.session_id)
    if not created:
        response.status_code = status.HTTP_200_OK
    return ReportOut(case_id=case_id)
