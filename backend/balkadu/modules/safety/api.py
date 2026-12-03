"""Safety routes: report a problem (/api/v1/reports)."""

from __future__ import annotations

from fastapi import APIRouter, Response, status

from balkadu.modules.identity.deps import AuthDep
from balkadu.modules.safety import service
from balkadu.modules.safety.schemas import ProblemReport, ReportAck
from balkadu.platform.deps import SessionDep, SettingsDep

router = APIRouter(prefix="/api/v1/reports", tags=["safety"])


@router.post(
    "",
    response_model=ReportAck,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
    responses={200: {"model": ReportAck, "description": "Already reported: the open case"}},
)
async def report_problem(
    body: ProblemReport, response: Response, ctx: AuthDep, session: SessionDep, settings: SettingsDep
) -> ReportAck:
    ack = await service.report_problem(session, settings, ctx, body)
    if not ack.created:
        response.status_code = status.HTTP_200_OK
    return ack
