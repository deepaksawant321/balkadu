"""Identity HTTP routes: /api/v1/auth/*, /api/v1/account/pin, /api/v1/session/exit-child-mode."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status

from balkadu.modules.identity import service
from balkadu.modules.identity.deps import AccountDep, AuthDep
from balkadu.modules.identity.schemas import (
    AccountOut,
    DeviceOut,
    LearnerLogin,
    LearnerLoginResult,
    LoginResult,
    MeOut,
    OtpRequest,
    OtpRequestResult,
    OtpVerify,
    PasswordChange,
    PinSet,
    PinVerify,
)
from balkadu.modules.identity.sms import SmsSender
from balkadu.platform.config import Settings
from balkadu.platform.deps import KVDep, SessionDep, SettingsDep
from balkadu.platform.errors import Forbidden
from balkadu.platform.http import client_ip
from balkadu.platform.security import new_csrf_token

router = APIRouter(prefix="/api/v1", tags=["identity"])


def get_sms(request: Request) -> SmsSender:
    return request.app.state.sms


def get_eligibility(request: Request) -> service.LearnerEligibility:
    return request.app.state.learner_eligibility


def get_device_authority(request: Request) -> service.DeviceAuthority:
    return request.app.state.device_authority


def _set_session_cookies(response: Response, settings: Settings, issued: service.IssuedSession) -> None:
    response.set_cookie(
        settings.session_cookie_name,
        issued.token,
        max_age=issued.max_age_s,
        secure=True,
        httponly=True,
        samesite="lax",
        path="/",
    )
    # Double-submit CSRF token: readable by the web app, echoed in X-CSRF-Token.
    response.set_cookie(
        settings.csrf_cookie_name,
        new_csrf_token(),
        max_age=issued.max_age_s,
        secure=True,
        httponly=False,
        samesite="lax",
        path="/",
    )


def _clear_session_cookies(response: Response, settings: Settings) -> None:
    for name in (settings.session_cookie_name, settings.csrf_cookie_name):
        response.delete_cookie(name, path="/", secure=True, samesite="lax")


def _account_out(account) -> AccountOut:  # type: ignore[no-untyped-def]
    return AccountOut(
        id=account.id,
        locale=account.locale,
        phone_masked=service.mask_phone(account.phone_e164),
        is_staff=account.is_staff,
    )


@router.post(
    "/auth/otp/request",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=OtpRequestResult,
    response_model_by_alias=True,
)
async def request_otp(
    body: OtpRequest, request: Request, settings: SettingsDep, kv: KVDep, sms: Annotated[SmsSender, Depends(get_sms)]
) -> OtpRequestResult:
    phone = service.normalise_phone(body.phone)
    otp = service.OtpService(settings, kv, sms)
    cooldown = await otp.request(phone, client_ip(request, settings))
    # Same response whether or not an account exists (no account enumeration).
    return OtpRequestResult(resend_after_seconds=cooldown)


@router.post("/auth/otp/verify", response_model=LoginResult, response_model_by_alias=True)
async def verify_otp(
    body: OtpVerify,
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    kv: KVDep,
    sms: Annotated[SmsSender, Depends(get_sms)],
) -> LoginResult:
    phone = service.normalise_phone(body.phone)
    await service.OtpService(settings, kv, sms).verify(phone, body.code)
    account, is_new = await service.login_or_signup(
        session,
        settings,
        phone,
        body.signup,
        request.state.request_id,
        cancel_deletion=body.cancel_deletion,
        deletion_canceller=request.app.state.account_deletion_canceller,
    )
    issued = await service.create_session(
        session,
        settings,
        account_id=account.id,
        user_agent=request.headers.get("user-agent"),
        ip=client_ip(request, settings),
    )
    _set_session_cookies(response, settings, issued)
    return LoginResult(account=_account_out(account), is_new=is_new)


@router.post("/auth/learner/login", response_model=LearnerLoginResult, response_model_by_alias=True)
async def learner_login(
    body: LearnerLogin,
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    kv: KVDep,
    eligible: Annotated[service.LearnerEligibility, Depends(get_eligibility)],
    device_authority: Annotated[service.DeviceAuthority, Depends(get_device_authority)],
) -> LearnerLoginResult:
    attempt = service.LoginAttempt(
        username=body.username,
        secret=body.secret,
        ip=client_ip(request, settings),
        device_token=request.cookies.get(settings.device_cookie_name),
    )
    cred = await service.learner_login(session, settings, kv, attempt, eligible, device_authority)
    issued = await service.create_session(
        session,
        settings,
        learner_profile_id=cred.profile_id,
        user_agent=request.headers.get("user-agent"),
        ip=client_ip(request, settings),
    )
    _set_session_cookies(response, settings, issued)
    return LearnerLoginResult(profile_id=cred.profile_id, must_change_password=cred.must_change)


@router.post("/auth/learner/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(body: PasswordChange, ctx: AuthDep, session: SessionDep) -> Response:
    if ctx.kind != "learner" or ctx.learner_profile_id is None:
        raise Forbidden("Only for teen logins.", code="learner_session_required")
    await service.change_learner_password(session, ctx.learner_profile_id, body.current, body.new)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(ctx: AuthDep, session: SessionDep, settings: SettingsDep) -> Response:
    await service.revoke_session(session, ctx.session_id, "logout")
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_session_cookies(response, settings)
    return response


@router.post("/auth/logout-all", status_code=status.HTTP_204_NO_CONTENT)
async def logout_all(ctx: AccountDep, session: SessionDep, settings: SettingsDep) -> Response:
    assert ctx.account_id is not None
    await service.revoke_account_sessions(session, ctx.account_id, "logout_all")
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_session_cookies(response, settings)
    return response


@router.get("/auth/me", response_model=MeOut, response_model_by_alias=True)
async def me(ctx: AuthDep, session: SessionDep) -> MeOut:
    account = await service.get_account(session, ctx.account_id) if ctx.account_id else None
    return MeOut(
        kind=ctx.kind,
        account=_account_out(account) if account else None,
        learner_profile_id=ctx.learner_profile_id,
        active_profile_id=ctx.active_profile_id,
        child_mode=ctx.child_mode,
    )


@router.put("/account/pin", status_code=status.HTTP_204_NO_CONTENT)
async def set_pin(body: PinSet, ctx: AccountDep, session: SessionDep) -> Response:
    assert ctx.account_id is not None
    await service.set_parent_pin(session, ctx.account_id, body.pin)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/session/exit-child-mode", status_code=status.HTTP_204_NO_CONTENT)
async def exit_child_mode(body: PinVerify, ctx: AuthDep, session: SessionDep, settings: SettingsDep) -> Response:
    if ctx.kind != "account" or ctx.account_id is None:
        raise Forbidden("Not available for this login.", code="account_required")
    await service.verify_parent_pin(session, settings, ctx.account_id, body.pin)
    await service.set_active_profile(session, ctx.session_id, None, False)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------- enrolled devices (review F3)
@router.post("/devices", status_code=status.HTTP_201_CREATED, response_model=DeviceOut, response_model_by_alias=True)
async def enrol_device(
    request: Request, response: Response, ctx: AccountDep, session: SessionDep, settings: SettingsDep
) -> DeviceOut:
    """Approve the device making this request for the parent's children's PIN logins.
    Idempotent: a device this account already enrolled is returned unchanged."""
    assert ctx.account_id is not None
    issued = await service.enrol_device(
        session,
        settings,
        ctx.account_id,
        request.cookies.get(settings.device_cookie_name),
        request.state.request_id,
    )
    if issued.token is not None:
        response.set_cookie(
            settings.device_cookie_name,
            issued.token,
            max_age=settings.device_ttl_days * 86400,
            secure=True,
            httponly=True,
            samesite="lax",
            path="/",
        )
    d = issued.device
    return DeviceOut(id=d.id, created_at=d.created_at, last_used_at=d.last_used_at, this_device=True)


@router.get("/devices", response_model=list[DeviceOut], response_model_by_alias=True)
async def list_devices(
    request: Request, ctx: AccountDep, session: SessionDep, settings: SettingsDep
) -> list[DeviceOut]:
    assert ctx.account_id is not None
    current = await service.find_device(session, request.cookies.get(settings.device_cookie_name))
    return [
        DeviceOut(
            id=d.id,
            created_at=d.created_at,
            last_used_at=d.last_used_at,
            this_device=current is not None and current.id == d.id,
        )
        for d in await service.list_devices(session, ctx.account_id)
    ]


@router.delete("/devices/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_device(device_id: UUID, request: Request, ctx: AccountDep, session: SessionDep) -> Response:
    assert ctx.account_id is not None
    await service.revoke_device(session, ctx.account_id, device_id, request.state.request_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
