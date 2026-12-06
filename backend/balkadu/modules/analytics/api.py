"""Staff analytics summary (super admin only)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from balkadu.modules.analytics import service
from balkadu.modules.analytics.schemas import AnalyticsSummary
from balkadu.modules.identity.deps import require_staff
from balkadu.modules.identity.schemas import AuthContext
from balkadu.platform.deps import SessionDep

router = APIRouter(prefix="/api/v1/admin/analytics", tags=["admin-analytics"])

SuperAdminDep = Annotated[AuthContext, Depends(require_staff("super_admin"))]


@router.get("/summary", response_model=AnalyticsSummary, response_model_by_alias=True)
async def summary(
    ctx: SuperAdminDep, session: SessionDep, days: Annotated[int, Query(ge=1, le=90)] = 7
) -> AnalyticsSummary:
    return await service.summary(session, days)
