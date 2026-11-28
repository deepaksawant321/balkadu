"""Authentication dependencies used by every module's routers."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from balkadu.modules.identity import service
from balkadu.modules.identity.schemas import AuthContext
from balkadu.platform.deps import SessionDep, SettingsDep
from balkadu.platform.errors import Forbidden, NotFound, Unauthenticated


async def optional_auth(request: Request, session: SessionDep, settings: SettingsDep) -> AuthContext | None:
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        return None
    try:
        return await service.resolve_session(session, settings, token)
    except Unauthenticated:
        return None


async def require_auth(ctx: Annotated[AuthContext | None, Depends(optional_auth)]) -> AuthContext:
    if ctx is None:
        raise Unauthenticated()
    return ctx


async def require_account(ctx: Annotated[AuthContext, Depends(require_auth)]) -> AuthContext:
    """An adult/parent acting as themselves. Blocked in child mode and for learner logins."""
    if ctx.kind != "account" or ctx.account_id is None:
        raise Forbidden("This needs a parent or adult account.", code="account_required")
    if ctx.child_mode:
        raise Forbidden("Exit child mode first.", code="child_mode_active")
    return ctx


def require_staff(*roles: str):  # type: ignore[no-untyped-def]
    """Staff endpoints. Hidden (404) unless the admin API is enabled; staff MFA/IAP is
    an outstanding prerequisite for enabling it in production."""

    async def dep(ctx: Annotated[AuthContext, Depends(require_account)], settings: SettingsDep) -> AuthContext:
        if not settings.admin_api_enabled:
            raise NotFound()
        if not ctx.staff_roles.intersection(roles):
            raise Forbidden("Staff role required.", code="staff_role_required")
        return ctx

    return dep


AuthDep = Annotated[AuthContext, Depends(require_auth)]
AccountDep = Annotated[AuthContext, Depends(require_account)]
OptionalAuthDep = Annotated[AuthContext | None, Depends(optional_auth)]
