"""Family service: learner profiles, guardianship, consent, child mode, learner
credentials and deletion scheduling (PRD M1, M7; DPDP consent)."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.family import bands, policy
from balkadu.modules.family.consent import OPTIONAL_PURPOSES, REQUIRED_PURPOSES, ConsentVerifier
from balkadu.modules.family.models import ChildControls, ConsentNotice, ConsentRecord, Guardianship, LearnerProfile
from balkadu.modules.family.schemas import (
    ChildProfileCreate,
    ControlCaps,
    ControlsOut,
    ControlsUpdate,
    ControlsView,
    ProfileOut,
    ProfileUpdate,
    SelfProfileCreate,
    TimeLimitRange,
)
from balkadu.modules.identity import service as identity
from balkadu.modules.identity.schemas import AuthContext
from balkadu.platform.ages import age_band_for
from balkadu.platform.audit import audit
from balkadu.platform.config import Settings
from balkadu.platform.errors import AppError, Conflict, Forbidden, NotFound, Unprocessable
from balkadu.platform.models import DeletionRequest
from balkadu.platform.security import hmac_hex, pseudonymous_ref
from balkadu.platform.timeutil import add_years, ist_today, utcnow


@dataclass(frozen=True)
class RequestMeta:
    request_id: str | None
    ip: str
    user_agent: str | None


# =============================================================================
# Reads and access control
# =============================================================================
async def _guardian_ids(session: AsyncSession, profile_id: UUID) -> set[UUID]:
    rows = await session.execute(select(Guardianship.guardian_account_id).where(Guardianship.profile_id == profile_id))
    return set(rows.scalars().all())


async def load_accessible(
    session: AsyncSession, ctx: AuthContext, profile_id: UUID, *, manage: bool = False
) -> LearnerProfile:
    """Return the profile if the caller may access it.

    manage=False: owner, a guardian, or the learner's own PIN/teen session.
    manage=True:  owner or guardian acting as an adult (not in child mode)."""
    profile = await session.get(LearnerProfile, profile_id)
    if profile is None:
        raise NotFound("Profile not found.", code="profile_not_found")
    if ctx.kind == "learner":
        if manage or ctx.learner_profile_id != profile.id:
            raise NotFound("Profile not found.", code="profile_not_found")
        return profile
    if ctx.child_mode and manage:
        raise Forbidden("Exit child mode first.", code="child_mode_active")
    if ctx.account_id == profile.owner_account_id or ctx.account_id in await _guardian_ids(session, profile.id):
        if ctx.child_mode and ctx.active_profile_id != profile.id:
            raise NotFound("Profile not found.", code="profile_not_found")
        return profile
    raise NotFound("Profile not found.", code="profile_not_found")  # never reveal existence


async def has_active_consent(session: AsyncSession, profile_id: UUID, purpose: str = "learning_service") -> bool:
    row = await session.execute(
        select(ConsentRecord.id)
        .where(
            ConsentRecord.profile_id == profile_id,
            ConsentRecord.withdrawn_at.is_(None),
            ConsentRecord.superseded_by.is_(None),
            ConsentRecord.purposes.any(purpose),
        )
        .limit(1)
    )
    return row.first() is not None


async def is_learner_eligible(session: AsyncSession, profile_id: UUID) -> bool:
    """Consent gate (architecture §7.4): a profile may be used for learning only if
    active, and — for children — backed by active parental consent."""
    profile = await session.get(LearnerProfile, profile_id)
    if profile is None or profile.status != "active":
        return False
    if profile.kind == "self":
        return True
    return await has_active_consent(session, profile_id, "learning_service")


async def is_guardian(session: AsyncSession, account_id: UUID, profile_id: UUID) -> bool:
    """Whether the account owns or guards the profile. Identity uses this to decide whether a
    device that account enrolled may unlock the child's PIN login (review F3)."""
    profile = await session.get(LearnerProfile, profile_id)
    if profile is None:
        return False
    return account_id == profile.owner_account_id or account_id in await _guardian_ids(session, profile_id)


async def require_eligible(session: AsyncSession, profile_id: UUID) -> None:
    if not await is_learner_eligible(session, profile_id):
        raise Forbidden("Ask your grown-up to open BALKADU.", code="profile_unavailable")


async def to_out(session: AsyncSession, profile: LearnerProfile, *, include_controls: bool) -> ProfileOut:
    controls = None
    if include_controls and profile.kind == "child":
        c = await session.get(ChildControls, profile.id)
        if c is not None:
            controls = _controls_out(c)
    return ProfileOut(
        id=profile.id,
        kind=profile.kind,
        display_name=profile.display_name,
        band=profile.current_band,
        preferred_language=profile.preferred_language,
        avatar_key=profile.avatar_key,
        access_mode=profile.access_mode,
        status=profile.status,
        school_name=profile.school_name,
        class_level=profile.class_level,
        board=profile.board,
        interests=list(profile.interests or []),
        username=await identity.get_learner_username(session, profile.id) if profile.kind == "child" else None,
        controls=controls,
        created_at=profile.created_at,
    )


async def list_profiles(session: AsyncSession, ctx: AuthContext) -> list[LearnerProfile]:
    if ctx.kind == "learner":
        assert ctx.learner_profile_id is not None
        p = await session.get(LearnerProfile, ctx.learner_profile_id)
        return [p] if p else []
    guarded = select(Guardianship.profile_id).where(Guardianship.guardian_account_id == ctx.account_id)
    stmt = (
        select(LearnerProfile)
        .where((LearnerProfile.owner_account_id == ctx.account_id) | LearnerProfile.id.in_(guarded))
        .order_by(LearnerProfile.kind.desc(), LearnerProfile.created_at)
    )  # 'self' first
    profiles = list((await session.execute(stmt)).scalars().all())
    if ctx.child_mode:
        profiles = [p for p in profiles if p.id == ctx.active_profile_id]
    return profiles


# =============================================================================
# Creation
# =============================================================================
async def create_self_profile(
    session: AsyncSession, ctx: AuthContext, data: SelfProfileCreate, meta: RequestMeta
) -> LearnerProfile:
    assert ctx.account_id is not None
    account = await identity.get_account(session, ctx.account_id)
    existing = (
        await session.execute(
            select(LearnerProfile).where(LearnerProfile.owner_account_id == account.id, LearnerProfile.kind == "self")
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise Conflict("You already have a learner profile.", code="self_profile_exists")
    profile = LearnerProfile(
        owner_account_id=account.id,
        kind="self",
        display_name=data.display_name,
        birth_year=account.birth_year,
        birth_month=12,  # month unknown for adults; December is conservative
        current_band="18+",
        preferred_language=data.preferred_language,
        access_mode="self",
        interests=data.interests,
        status="active",
    )
    session.add(profile)
    await session.flush()
    await audit(
        session,
        actor_type="account",
        actor_ref=account.id,
        action="profile.created",
        resource_type="learner_profile",
        resource_ref=profile.id,
        request_id=meta.request_id,
        metadata={"kind": "self"},
    )
    return profile


async def current_notice(session: AsyncSession, language: str) -> ConsentNotice:
    notice = (
        await session.execute(
            select(ConsentNotice)
            .where(ConsentNotice.language == language, ConsentNotice.retired_at.is_(None))
            .order_by(ConsentNotice.published_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if notice is None:
        raise NotFound("No consent notice is published for this language.", code="consent_notice_missing")
    return notice


async def create_child_profile(
    session: AsyncSession,
    settings: Settings,
    verifier: ConsentVerifier,
    ctx: AuthContext,
    data: ChildProfileCreate,
    meta: RequestMeta,
) -> LearnerProfile:
    assert ctx.account_id is not None
    account = await identity.get_account(session, ctx.account_id)
    today = ist_today()

    band = age_band_for(data.birth_year, data.birth_month, today)
    if band == "under-5":
        raise Unprocessable("BALKADU is for learners aged 5 and up.", code="too_young")
    if band == "18+":
        raise Unprocessable("This person can create their own account.", code="is_adult")
    if data.access_mode not in policy.ACCESS_MODES_BY_BAND[band]:
        raise Unprocessable(
            "That sign-in option isn't available for this age.",
            code="access_mode_not_allowed",
            extra={"allowed": sorted(policy.ACCESS_MODES_BY_BAND[band])},
        )

    children = await session.scalar(
        select(func.count())
        .select_from(LearnerProfile)
        .where(LearnerProfile.owner_account_id == account.id, LearnerProfile.kind == "child")
    )
    if (children or 0) >= settings.max_child_profiles:
        raise Conflict("You can add up to 6 children.", code="child_limit_reached")

    # --- consent -----------------------------------------------------------------
    purposes = set(data.consent.purposes)
    if not REQUIRED_PURPOSES.issubset(purposes):
        raise Unprocessable("Learning and parent reports consent are required.", code="consent_purposes_required")
    if not purposes.issubset(REQUIRED_PURPOSES | OPTIONAL_PURPOSES):
        raise Unprocessable("Unknown consent purpose.", code="consent_purpose_invalid")
    notice = await session.get(ConsentNotice, data.consent.notice_id)
    if notice is None or notice.retired_at is not None:
        raise Unprocessable("Please review the current consent notice.", code="consent_notice_invalid")
    result = await verifier.verify(
        account_id=account.id,
        phone_verified=account.phone_verified_at is not None,
        declaration=data.consent.declaration,
    )

    profile = LearnerProfile(
        owner_account_id=account.id,
        kind="child",
        display_name=data.display_name,
        birth_year=data.birth_year,
        birth_month=data.birth_month,
        current_band=band,
        preferred_language=data.preferred_language,
        avatar_key=data.avatar_key,
        school_name=data.school_name,
        class_level=data.class_level,
        board=data.board,
        access_mode=data.access_mode,
        interests=data.interests,
        status="active" if result.verified else "pending_consent",
    )
    session.add(profile)
    try:
        await session.flush()
    except IntegrityError as exc:  # DB trigger enforces the child limit under races
        raise Conflict("You can add up to 6 children.", code="child_limit_reached") from exc

    session.add(
        Guardianship(profile_id=profile.id, guardian_account_id=account.id, relationship="parent", is_primary=True)
    )
    d = policy.DEFAULT_CONTROLS[band]
    session.add(
        ChildControls(
            profile_id=profile.id,
            daily_time_limit_min=d.daily_time_limit_min,
            ai_followups_per_day=d.ai_followups_per_day,
            generations_enabled=d.generations_enabled,
            generations_per_day=d.generations_per_day,
            blocked_categories=[],
            updated_by=account.id,
        )
    )

    ref_version, ref_key = settings.ref_key()
    key = settings.hash_key.get_secret_value()
    if result.verified:
        session.add(
            ConsentRecord(
                profile_id=profile.id,
                subject_ref=pseudonymous_ref(ref_key, "profile", profile.id),
                parent_account_id=account.id,
                parent_ref=pseudonymous_ref(ref_key, "account", account.id),
                ref_key_version=ref_version,
                notice_id=notice.id,
                purposes=sorted(purposes),
                method=result.method,
                verification_ref=result.reference,
                ip_hash=bytes.fromhex(hmac_hex(key, f"ip:{meta.ip}")),
                device_hash=bytes.fromhex(hmac_hex(key, f"ua:{meta.user_agent or ''}")),
                retain_until=add_years(today, settings.consent_retention_years),
            )
        )
    await session.flush()
    await audit(
        session,
        actor_type="account",
        actor_ref=account.id,
        action="profile.created",
        resource_type="learner_profile",
        resource_ref=profile.id,
        request_id=meta.request_id,
        metadata={"kind": "child", "band": band},
    )
    await audit(
        session,
        actor_type="account",
        actor_ref=account.id,
        action="consent.granted" if result.verified else "consent.pending",
        resource_type="learner_profile",
        resource_ref=profile.id,
        request_id=meta.request_id,
        metadata={"method": result.method, "notice_version": notice.version, "purposes": sorted(purposes)},
    )
    return profile


# =============================================================================
# Updates
# =============================================================================
async def update_profile(
    session: AsyncSession, ctx: AuthContext, profile_id: UUID, patch: ProfileUpdate, meta: RequestMeta
) -> LearnerProfile:
    profile = await load_accessible(session, ctx, profile_id, manage=True)
    if profile.status == "pending_deletion":
        raise Conflict("This profile is scheduled for deletion.", code="profile_pending_deletion")
    changes = patch.model_dump(exclude_unset=True)
    if profile.kind == "self":
        for school_field in ("school_name", "class_level", "board"):
            changes.pop(school_field, None)
    for field_name, value in changes.items():
        if field_name in {"display_name", "preferred_language", "avatar_key"} and value is None:
            raise Unprocessable(f"{field_name} cannot be empty.", code="field_required")
        setattr(profile, field_name, value)
    await session.flush()
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action="profile.updated",
        resource_type="learner_profile",
        resource_ref=profile.id,
        request_id=meta.request_id,
        metadata={"fields": sorted(changes)},
    )
    return profile


MAX_BIRTH_CORRECTIONS = 2


async def correct_birth_date(
    session: AsyncSession, ctx: AuthContext, profile_id: UUID, year: int, month: int, meta: RequestMeta
) -> tuple[LearnerProfile, bool]:
    """A guardian corrects a child's birth year and month (BR-ACC-3): at most 2 times, each audited.
    The band is derived again; if it changes, the controls and sign-in option follow the new band.
    Returns the profile and whether the band changed."""
    profile = await load_accessible(session, ctx, profile_id, manage=True)
    if profile.kind != "child":
        raise Conflict("Only a child's birth date can be corrected here.", code="not_child_profile")
    if profile.status == "pending_deletion":
        raise Conflict("This profile is scheduled for deletion.", code="profile_pending_deletion")
    if (year, month) == (profile.birth_year, profile.birth_month):
        raise Unprocessable("That is already the birth date on the profile.", code="birth_date_unchanged")
    if profile.birth_corrections >= MAX_BIRTH_CORRECTIONS:
        raise Conflict(
            "The birth date has already been corrected twice. Please contact support.",
            code="birth_correction_limit",
        )
    new_band = age_band_for(year, month, ist_today())
    if new_band == "under-5":
        raise Unprocessable("BALKADU is for learners aged 5 and up.", code="too_young")
    if new_band == "18+":
        raise Unprocessable("This person can create their own account.", code="is_adult")

    old_band = profile.current_band
    old_year, old_month = profile.birth_year, profile.birth_month
    profile.birth_year, profile.birth_month = year, month
    profile.birth_corrections = profile.birth_corrections + 1
    await session.flush()
    changed = new_band != old_band
    if changed:
        await bands.change_band(
            session,
            profile.id,
            old_band,
            new_band,
            profile.access_mode,
            actor_type="account",
            actor_ref=ctx.account_id,
            request_id=meta.request_id,
            reason="birth_date_correction",
        )
        await session.refresh(profile)
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action="profile.birth_date_corrected",
        resource_type="learner_profile",
        resource_ref=profile.id,
        request_id=meta.request_id,
        metadata={
            "from": f"{old_year}-{old_month:02d}",
            "to": f"{year}-{month:02d}",
            "band_from": old_band,
            "band_to": new_band,
            "correction_number": profile.birth_corrections,
        },
    )
    return profile, changed


# =============================================================================
# Child mode and active profile (FR-M1-10, US-M1-04)
# =============================================================================
async def set_active_profile(session: AsyncSession, ctx: AuthContext, profile_id: UUID, child_mode: bool) -> None:
    if ctx.kind != "account":
        raise Forbidden("Not available for this login.", code="account_required")
    if ctx.child_mode:
        raise Forbidden("Exit child mode with your PIN first.", code="child_mode_active")
    profile = await load_accessible(session, ctx, profile_id)
    await require_eligible(session, profile.id)
    if child_mode:
        if profile.kind != "child":
            raise Unprocessable("Child mode is only for children's profiles.", code="child_mode_invalid")
        assert ctx.account_id is not None
        if not await identity.has_parent_pin(session, ctx.account_id):
            raise Conflict("Set a parent PIN before using child mode.", code="pin_not_set")
    elif profile.kind == "child":
        # On a parent's device a child's profile is only used in locked child mode;
        # teens with their own login sign in separately.
        raise Unprocessable("Use child mode for this profile.", code="child_mode_required")
    await identity.set_active_profile(session, ctx.session_id, profile.id, child_mode)


# =============================================================================
# Learner credentials (PIN login 9–12, teen login 13–17)
# =============================================================================
_ADJ = ["Blue", "Brave", "Bright", "Calm", "Clever", "Happy", "Kind", "Lucky", "Quick", "Sunny", "Swift", "Wise"]
_NOUN = ["Tiger", "Peacock", "Elephant", "Falcon", "Dolphin", "Lotus", "Comet", "Kite", "Mango", "River", "Banyan"]


# Unambiguous characters only (no 0/O, 1/I/L), so a child can copy the username reliably.
_SUFFIX_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
_SUFFIX_LEN = 4


def suggest_username() -> str:
    """e.g. BraveTiger7KQ2: 12 x 11 x 31^4, about 122 million combinations (was about 119,000,
    review F3). Guessing usernames matters less now that PINs need an enrolled device."""
    suffix = "".join(secrets.choice(_SUFFIX_ALPHABET) for _ in range(_SUFFIX_LEN))
    return f"{secrets.choice(_ADJ)}{secrets.choice(_NOUN)}{suffix}"


async def set_learner_credential(
    session: AsyncSession, ctx: AuthContext, profile_id: UUID, secret: str, username: str | None, meta: RequestMeta
) -> tuple[str, str]:
    profile = await load_accessible(session, ctx, profile_id, manage=True)
    kind = policy.CREDENTIAL_KIND_BY_MODE.get(profile.access_mode)
    if profile.kind != "child" or kind is None:
        raise Conflict("This profile uses child mode, not its own login.", code="access_mode_mismatch")
    await require_eligible(session, profile.id)
    problem = policy.validate_secret_for_kind(kind, secret)
    if problem:
        raise Unprocessable("Choose a stronger PIN or password.", code=problem)

    current = await identity.get_learner_username(session, profile.id)
    if username is None:
        username = current
    if username is None:
        for _ in range(10):
            candidate = suggest_username()
            if not await identity.username_taken(session, candidate):
                username = candidate
                break
        else:  # pragma: no cover - astronomically unlikely
            raise AppError("Could not create a username. Try again.", code="username_unavailable", status=503)
    if profile.display_name.lower() in username.lower():
        raise Unprocessable("Usernames must not contain the child's name.", code="username_contains_name")
    if current is not None and username != current:
        raise Conflict("Usernames cannot be changed.", code="username_fixed")
    await identity.upsert_learner_credential(session, profile.id, username=username, kind=kind, secret=secret)
    await identity.revoke_profile_sessions(session, profile.id, "password_change")
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action="credential.set",
        resource_type="learner_profile",
        resource_ref=profile.id,
        request_id=meta.request_id,
        metadata={"kind": kind},
    )
    return username, kind


# =============================================================================
# Deletion and consent withdrawal (J10, US-M7-03, BR-PRV-3)
# =============================================================================
async def _schedule(
    session: AsyncSession, settings: Settings, subject_type: str, subject_id: UUID, reason: str, actor: UUID | None
) -> DeletionRequest:
    existing = (
        await session.execute(
            select(DeletionRequest).where(
                DeletionRequest.subject_type == subject_type,
                DeletionRequest.subject_id == subject_id,
                DeletionRequest.status.in_(("scheduled", "executing")),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing
    req = DeletionRequest(
        subject_type=subject_type,
        subject_id=subject_id,
        reason=reason,
        requested_by=actor,
        grace_until=utcnow() + timedelta(days=settings.deletion_grace_days),
    )
    session.add(req)
    await session.flush()
    return req


async def schedule_profile_deletion(
    session: AsyncSession,
    settings: Settings,
    ctx: AuthContext,
    profile_id: UUID,
    meta: RequestMeta,
    reason: str = "user_request",
) -> DeletionRequest:
    profile = await load_accessible(session, ctx, profile_id, manage=True)
    profile.status = "pending_deletion"
    req = await _schedule(session, settings, "profile", profile.id, reason, ctx.account_id)
    await identity.revoke_profile_sessions(session, profile.id, "profile_deleted")
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action="profile.deletion_scheduled",
        resource_type="learner_profile",
        resource_ref=profile.id,
        reason_code=reason,
        request_id=meta.request_id,
    )
    return req


async def cancel_profile_deletion(
    session: AsyncSession, ctx: AuthContext, profile_id: UUID, meta: RequestMeta
) -> LearnerProfile:
    profile = await load_accessible(session, ctx, profile_id, manage=True)
    req = (
        await session.execute(
            select(DeletionRequest).where(
                DeletionRequest.subject_type == "profile",
                DeletionRequest.subject_id == profile.id,
                DeletionRequest.status == "scheduled",
            )
        )
    ).scalar_one_or_none()
    if req is None:
        raise Conflict("No deletion is scheduled.", code="no_deletion_scheduled")
    if req.reason == "consent_withdrawn":
        raise Conflict("Consent was withdrawn; add the child again to give consent.", code="consent_withdrawn")
    req.status = "cancelled"
    profile.status = "active"
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action="profile.deletion_cancelled",
        resource_type="learner_profile",
        resource_ref=profile.id,
        request_id=meta.request_id,
    )
    return profile


async def withdraw_consent(
    session: AsyncSession, settings: Settings, ctx: AuthContext, profile_id: UUID, meta: RequestMeta
) -> DeletionRequest:
    profile = await load_accessible(session, ctx, profile_id, manage=True)
    if profile.kind != "child":
        raise Conflict("Consent applies to children's profiles.", code="not_child_profile")
    await session.execute(
        update(ConsentRecord)
        .where(ConsentRecord.profile_id == profile.id, ConsentRecord.withdrawn_at.is_(None))
        .values(withdrawn_at=utcnow())
    )
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action="consent.withdrawn",
        resource_type="learner_profile",
        resource_ref=profile.id,
        request_id=meta.request_id,
    )
    return await schedule_profile_deletion(session, settings, ctx, profile.id, meta, reason="consent_withdrawn")


async def schedule_account_deletion(
    session: AsyncSession, settings: Settings, ctx: AuthContext, meta: RequestMeta
) -> DeletionRequest:
    assert ctx.account_id is not None
    children = await session.scalar(
        select(func.count())
        .select_from(LearnerProfile)
        .where(
            LearnerProfile.owner_account_id == ctx.account_id,
            LearnerProfile.kind == "child",
            LearnerProfile.status != "pending_deletion",
        )
    )
    if children:
        raise Conflict("Delete your children's profiles first.", code="children_exist")
    await session.execute(
        update(LearnerProfile)
        .where(LearnerProfile.owner_account_id == ctx.account_id, LearnerProfile.kind == "self")
        .values(status="pending_deletion")
    )
    req = await _schedule(session, settings, "account", ctx.account_id, "user_request", ctx.account_id)
    await identity.mark_account_pending_deletion(session, ctx.account_id)
    await identity.revoke_account_sessions(session, ctx.account_id, "logout_all")
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action="account.deletion_scheduled",
        resource_type="account",
        resource_ref=ctx.account_id,
        request_id=meta.request_id,
    )
    return req


async def cancel_account_deletion(session: AsyncSession, account_id: UUID, request_id: str | None) -> None:
    """Undo `schedule_account_deletion` when the owner signs in during the grace period and
    chooses to keep the account (review F6). Identity reactivates the account itself."""
    req = (
        await session.execute(
            select(DeletionRequest).where(
                DeletionRequest.subject_type == "account",
                DeletionRequest.subject_id == account_id,
                DeletionRequest.status == "scheduled",
            )
        )
    ).scalar_one_or_none()
    if req is not None:
        req.status = "cancelled"
    self_profile = (
        await session.execute(
            select(LearnerProfile).where(LearnerProfile.owner_account_id == account_id, LearnerProfile.kind == "self")
        )
    ).scalar_one_or_none()
    if self_profile is not None and self_profile.status == "pending_deletion":
        own_request = await session.scalar(
            select(DeletionRequest.id).where(
                DeletionRequest.subject_type == "profile",
                DeletionRequest.subject_id == self_profile.id,
                DeletionRequest.status == "scheduled",
            )
        )
        if own_request is None:  # suspended only because of the account deletion
            self_profile.status = "active"
    await audit(
        session,
        actor_type="account",
        actor_ref=account_id,
        action="account.deletion_cancelled",
        resource_type="account",
        resource_ref=account_id,
        request_id=request_id,
    )


# =============================================================================
# Parent controls (FR-M7-01, FR-M7-02, US-M7-01)
# =============================================================================
_CONTROL_FIELDS = (
    "daily_time_limit_min",
    "ai_followups_per_day",
    "generations_enabled",
    "generations_per_day",
    "blocked_categories",
    "conversation_review",
    "weekly_email",
)


def _controls_out(c: ChildControls) -> ControlsOut:
    return ControlsOut(
        daily_time_limit_min=c.daily_time_limit_min,
        ai_followups_per_day=c.ai_followups_per_day,
        generations_enabled=c.generations_enabled,
        generations_per_day=c.generations_per_day,
        blocked_categories=list(c.blocked_categories or []),
        conversation_review=c.conversation_review,
        weekly_email=c.weekly_email,
    )


def _caps_out(band: str) -> ControlCaps:
    caps = policy.BAND_CAPS[band]
    return ControlCaps(
        band=band,
        time_limit=TimeLimitRange(
            min=caps.min_time_limit_min, max=caps.max_time_limit_min, required=caps.time_limit_required
        ),
        max_followups_per_day=caps.max_followups_per_day,
        generations_allowed=caps.generations_allowed,
        max_generations_per_day=caps.max_generations_per_day,
        conversation_review_available=band in policy.CONVERSATION_REVIEW_BANDS,
        blockable_categories=list(policy.BLOCKABLE_CATEGORIES),
    )


async def _load_child_controls(
    session: AsyncSession, ctx: AuthContext, profile_id: UUID, *, for_update: bool = False
) -> tuple[LearnerProfile, ChildControls]:
    profile = await load_accessible(session, ctx, profile_id, manage=True)
    if profile.kind != "child":
        raise Conflict("Controls apply to children's profiles.", code="not_child_profile")
    controls = await session.get(ChildControls, profile.id, with_for_update=for_update)
    if controls is None:  # every child gets a row at creation; a missing one is a data error
        raise NotFound("Controls not found.", code="controls_not_found")
    return profile, controls


async def get_controls(session: AsyncSession, ctx: AuthContext, profile_id: UUID) -> ControlsView:
    profile, controls = await _load_child_controls(session, ctx, profile_id)
    return ControlsView(
        controls=_controls_out(controls), caps=_caps_out(profile.current_band), updated_at=controls.updated_at
    )


async def update_controls(
    session: AsyncSession, ctx: AuthContext, profile_id: UUID, patch: ControlsUpdate, meta: RequestMeta
) -> ControlsView:
    """Change a child's controls within the band's caps. The row is read on every request
    that enforces it (no cache), so a change applies to the child's next request (FR-M7-02)."""
    profile, controls = await _load_child_controls(session, ctx, profile_id, for_update=True)
    if profile.status == "pending_deletion":
        raise Conflict("This profile is scheduled for deletion.", code="profile_pending_deletion")
    changes = patch.model_dump(exclude_unset=True)
    for required in (
        "ai_followups_per_day",
        "generations_enabled",
        "generations_per_day",
        "blocked_categories",
        "conversation_review",
        "weekly_email",
    ):
        if required in changes and changes[required] is None:
            raise Unprocessable(f"{required} cannot be empty.", code="field_required")

    merged = {f: getattr(controls, f) for f in _CONTROL_FIELDS} | changes
    problem = policy.validate_controls(
        profile.current_band,
        daily_time_limit_min=merged["daily_time_limit_min"],
        ai_followups_per_day=merged["ai_followups_per_day"],
        generations_enabled=merged["generations_enabled"],
        generations_per_day=merged["generations_per_day"],
        blocked_categories=list(merged["blocked_categories"] or []),
        conversation_review=merged["conversation_review"],
    )
    if problem:
        raise Unprocessable(
            "That setting isn't available for this age.",
            code=problem,
            extra={"caps": _caps_out(profile.current_band).model_dump(by_alias=True)},
        )

    changed = sorted(f for f, v in changes.items() if getattr(controls, f) != v)
    review_turned = None
    if "conversation_review" in changed:
        review_turned = "on" if changes["conversation_review"] else "off"
    for field_name in changed:
        setattr(controls, field_name, changes[field_name])
    if changed:
        controls.updated_by = ctx.account_id
        await session.flush()
        await session.refresh(controls, ["updated_at"])
        await audit(
            session,
            actor_type="account",
            actor_ref=ctx.account_id,
            action="controls.updated",
            resource_type="learner_profile",
            resource_ref=profile.id,
            request_id=meta.request_id,
            metadata={"fields": changed},
        )
    if review_turned is not None:
        # The teen must be told when a parent can read their conversations (FR-M6-03). This row
        # is the notification source until the notifications module exists.
        await audit(
            session,
            actor_type="account",
            actor_ref=ctx.account_id,
            action=f"controls.conversation_review_{review_turned}",
            resource_type="learner_profile",
            resource_ref=profile.id,
            request_id=meta.request_id,
        )
    return ControlsView(
        controls=_controls_out(controls), caps=_caps_out(profile.current_band), updated_at=controls.updated_at
    )


# =============================================================================
# The learner a request acts for (Studio, activities)
# =============================================================================
async def current_learner(session: AsyncSession, ctx: AuthContext) -> LearnerProfile:
    """A PIN/teen login acts for its own profile; an account acts for its active profile (its
    own self-profile, or a child in child mode). Consent is checked on every call (§7.4)."""
    profile_id = ctx.learner_profile_id if ctx.kind == "learner" else ctx.active_profile_id
    if profile_id is None:
        raise Conflict("Choose a learner profile first.", code="choose_profile")
    profile = await load_accessible(session, ctx, profile_id)
    await require_eligible(session, profile.id)
    return profile


async def blocked_categories(session: AsyncSession, profile: LearnerProfile) -> tuple[str, ...]:
    """Content categories this learner's parent has blocked (US-M4-03); adults block none."""
    if profile.kind == "self":
        return ()
    controls = await session.get(ChildControls, profile.id)
    return tuple(controls.blocked_categories or ()) if controls is not None else ()


async def generation_allowance(session: AsyncSession, profile: LearnerProfile) -> tuple[bool, int]:
    """(enabled, journeys per IST day) for AI journey generation: the parent's controls for a
    child (FR-M7-01, within band caps), the adult quota for a self-profile."""
    if profile.kind == "self":
        return True, policy.ADULT_QUOTAS.generations_per_day
    controls = await session.get(ChildControls, profile.id)
    if controls is None or not policy.ai_free_text_allowed(profile.current_band):
        return False, 0
    return controls.generations_enabled, controls.generations_per_day if controls.generations_enabled else 0
