"""Family HTTP routes: profiles, consent, child mode, learner credentials, deletion."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import JSONResponse

from balkadu.modules.family import export, service
from balkadu.modules.family.consent import ConsentVerifier
from balkadu.modules.family.schemas import (
    ActiveProfileSet,
    BirthDateCorrected,
    BirthDateCorrection,
    ChildProfileCreate,
    ConsentNoticeOut,
    ControlsUpdate,
    ControlsView,
    DeletionScheduled,
    LearnerCredentialOut,
    LearnerCredentialSet,
    ProfileOut,
    ProfileUpdate,
    SelfProfileCreate,
)
from balkadu.modules.identity.deps import AccountDep, AuthDep
from balkadu.platform.audit import audit
from balkadu.platform.deps import SessionDep, SettingsDep
from balkadu.platform.http import client_ip

router = APIRouter(prefix="/api/v1", tags=["family"])


def get_verifier(request: Request) -> ConsentVerifier:
    return request.app.state.consent_verifier


def _meta(request: Request) -> service.RequestMeta:
    return service.RequestMeta(
        request_id=request.state.request_id,
        ip=client_ip(request, request.app.state.settings),
        user_agent=request.headers.get("user-agent"),
    )


VerifierDep = Annotated[ConsentVerifier, Depends(get_verifier)]


@router.get("/consent/notice", response_model=ConsentNoticeOut, response_model_by_alias=True)
async def consent_notice(session: SessionDep, language: Literal["en", "hi", "mr"] = Query("en")) -> ConsentNoticeOut:
    n = await service.current_notice(session, language)
    return ConsentNoticeOut(id=n.id, version=n.version, language=n.language, purposes=list(n.purposes))


@router.get("/profiles", response_model=list[ProfileOut], response_model_by_alias=True)
async def list_profiles(ctx: AuthDep, session: SessionDep) -> list[ProfileOut]:
    manage = ctx.kind == "account" and not ctx.child_mode
    return [
        await service.to_out(session, p, include_controls=manage) for p in await service.list_profiles(session, ctx)
    ]


@router.post(
    "/profiles/self", status_code=status.HTTP_201_CREATED, response_model=ProfileOut, response_model_by_alias=True
)
async def create_self(body: SelfProfileCreate, request: Request, ctx: AccountDep, session: SessionDep) -> ProfileOut:
    profile = await service.create_self_profile(session, ctx, body, _meta(request))
    return await service.to_out(session, profile, include_controls=False)


@router.post(
    "/profiles/children", status_code=status.HTTP_201_CREATED, response_model=ProfileOut, response_model_by_alias=True
)
async def create_child(
    body: ChildProfileCreate,
    request: Request,
    ctx: AccountDep,
    session: SessionDep,
    settings: SettingsDep,
    verifier: VerifierDep,
) -> ProfileOut:
    profile = await service.create_child_profile(session, settings, verifier, ctx, body, _meta(request))
    return await service.to_out(session, profile, include_controls=True)


@router.get("/profiles/{profile_id}", response_model=ProfileOut, response_model_by_alias=True)
async def get_profile(profile_id: UUID, ctx: AuthDep, session: SessionDep) -> ProfileOut:
    profile = await service.load_accessible(session, ctx, profile_id)
    manage = ctx.kind == "account" and not ctx.child_mode
    return await service.to_out(session, profile, include_controls=manage)


@router.patch("/profiles/{profile_id}", response_model=ProfileOut, response_model_by_alias=True)
async def update_profile(
    profile_id: UUID, body: ProfileUpdate, request: Request, ctx: AccountDep, session: SessionDep
) -> ProfileOut:
    profile = await service.update_profile(session, ctx, profile_id, body, _meta(request))
    return await service.to_out(session, profile, include_controls=True)


@router.get(
    "/profiles/{profile_id}/export",
    response_class=JSONResponse,
    responses={200: {"description": "Everything held about the profile, as a JSON file download."}},
)
async def export_data(profile_id: UUID, request: Request, ctx: AccountDep, session: SessionDep) -> JSONResponse:
    """Download all data held about a profile (DPDP right of access). Owner or guardian only,
    never in child mode. The download is audited; the response is never cached."""
    profile = await service.load_accessible(session, ctx, profile_id, manage=True)
    document = await export.build_export(session, profile)
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action="profile.data_exported",
        resource_type="learner_profile",
        resource_ref=profile.id,
        request_id=request.state.request_id,
    )
    return JSONResponse(
        document,
        headers={"Content-Disposition": f'attachment; filename="{export.filename(profile.id)}"'},
    )


@router.put("/profiles/{profile_id}/birth-date", response_model=BirthDateCorrected, response_model_by_alias=True)
async def correct_birth_date(
    profile_id: UUID, body: BirthDateCorrection, request: Request, ctx: AccountDep, session: SessionDep
) -> BirthDateCorrected:
    profile, changed = await service.correct_birth_date(
        session, ctx, profile_id, body.birth_year, body.birth_month, _meta(request)
    )
    return BirthDateCorrected(
        profile=await service.to_out(session, profile, include_controls=True),
        corrections_left=service.MAX_BIRTH_CORRECTIONS - profile.birth_corrections,
        band_changed=changed,
    )


@router.get("/profiles/{profile_id}/controls", response_model=ControlsView, response_model_by_alias=True)
async def get_controls(profile_id: UUID, ctx: AccountDep, session: SessionDep) -> ControlsView:
    return await service.get_controls(session, ctx, profile_id)


@router.patch("/profiles/{profile_id}/controls", response_model=ControlsView, response_model_by_alias=True)
async def update_controls(
    profile_id: UUID, body: ControlsUpdate, request: Request, ctx: AccountDep, session: SessionDep
) -> ControlsView:
    return await service.update_controls(session, ctx, profile_id, body, _meta(request))


@router.delete(
    "/profiles/{profile_id}",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=DeletionScheduled,
    response_model_by_alias=True,
)
async def delete_profile(
    profile_id: UUID, request: Request, ctx: AccountDep, session: SessionDep, settings: SettingsDep
) -> DeletionScheduled:
    req = await service.schedule_profile_deletion(session, settings, ctx, profile_id, _meta(request))
    return DeletionScheduled(subject_id=req.subject_id, grace_until=req.grace_until)


@router.post("/profiles/{profile_id}/deletion/cancel", response_model=ProfileOut, response_model_by_alias=True)
async def cancel_deletion(profile_id: UUID, request: Request, ctx: AccountDep, session: SessionDep) -> ProfileOut:
    profile = await service.cancel_profile_deletion(session, ctx, profile_id, _meta(request))
    return await service.to_out(session, profile, include_controls=True)


@router.post(
    "/profiles/{profile_id}/consent/withdraw",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=DeletionScheduled,
    response_model_by_alias=True,
)
async def withdraw_consent(
    profile_id: UUID, request: Request, ctx: AccountDep, session: SessionDep, settings: SettingsDep
) -> DeletionScheduled:
    req = await service.withdraw_consent(session, settings, ctx, profile_id, _meta(request))
    return DeletionScheduled(subject_id=req.subject_id, grace_until=req.grace_until)


@router.put("/profiles/{profile_id}/credential", response_model=LearnerCredentialOut, response_model_by_alias=True)
async def set_credential(
    profile_id: UUID, body: LearnerCredentialSet, request: Request, ctx: AccountDep, session: SessionDep
) -> LearnerCredentialOut:
    username, kind = await service.set_learner_credential(
        session, ctx, profile_id, body.secret, body.username, _meta(request)
    )
    return LearnerCredentialOut(username=username, kind=kind)


@router.post("/session/active-profile", status_code=status.HTTP_204_NO_CONTENT)
async def set_active_profile(body: ActiveProfileSet, ctx: AuthDep, session: SessionDep) -> Response:
    await service.set_active_profile(session, ctx, body.profile_id, body.child_mode)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/account", status_code=status.HTTP_202_ACCEPTED, response_model=DeletionScheduled, response_model_by_alias=True
)
async def delete_account(
    request: Request, ctx: AccountDep, session: SessionDep, settings: SettingsDep
) -> DeletionScheduled:
    req = await service.schedule_account_deletion(session, settings, ctx, _meta(request))
    return DeletionScheduled(subject_id=req.subject_id, grace_until=req.grace_until)
