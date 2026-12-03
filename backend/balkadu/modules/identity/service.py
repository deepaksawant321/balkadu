"""Identity service: phone OTP, accounts, sessions, parent PIN, learner logins.

Public interface for other modules. Routers and other modules call these
functions; nothing else touches identity tables."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

import phonenumbers
import structlog
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.identity.models import Account, EnrolledDevice, LearnerCredential, ParentPin, Session, StaffRole
from balkadu.modules.identity.schemas import AuthContext, SignupDetails
from balkadu.modules.identity.sms import SmsSender
from balkadu.modules.notifications import service as notifications
from balkadu.platform.ages import is_adult
from balkadu.platform.audit import audit
from balkadu.platform.config import Settings
from balkadu.platform.db import write_after_request
from balkadu.platform.errors import AppError, Conflict, Forbidden, NotFound, TooManyRequests, Unauthenticated
from balkadu.platform.kv import KeyValueStore
from balkadu.platform.models import DeletionRequest
from balkadu.platform.security import (
    constant_time_equal,
    hash_secret,
    hash_secret_async,
    hmac_hex,
    needs_rehash,
    new_otp_code,
    new_session_token,
    sha256,
    verify_secret_async,
)
from balkadu.platform.timeutil import ist_today, utcnow

log = structlog.get_logger(__name__)

# A real Argon2id hash used to equalise timing when a username does not exist.
_DUMMY_HASH = hash_secret("timing-equaliser-not-a-real-secret")

LearnerEligibility = Callable[[AsyncSession, UUID], Awaitable[bool]]
# (session, guardian account id, learner profile id) -> may this account's devices unlock the profile?
DeviceAuthority = Callable[[AsyncSession, UUID, UUID], Awaitable[bool]]


# =============================================================================
# Phone numbers
# =============================================================================
class InvalidPhone(AppError):
    status, code, title = 422, "invalid_phone", "Enter a valid Indian mobile number"


def normalise_phone(raw: str) -> str:
    """Return E.164 for a valid Indian mobile number (+91 6–9xxxxxxxxx)."""
    try:
        parsed = phonenumbers.parse(raw, "IN")
    except phonenumbers.NumberParseException as exc:
        raise InvalidPhone() from exc
    if parsed.country_code != 91 or not phonenumbers.is_valid_number(parsed):
        raise InvalidPhone()
    if phonenumbers.number_type(parsed) not in (
        phonenumbers.PhoneNumberType.MOBILE,
        phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE,
    ):
        raise InvalidPhone()
    e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    if e164[3] not in "6789":
        raise InvalidPhone()
    return e164


def mask_phone(e164: str | None) -> str | None:
    if not e164:
        return None
    return f"{e164[:3]}•••••{e164[-3:]}"


# =============================================================================
# OTP (state in the key-value store; nothing in Postgres)
# =============================================================================
class OtpUnavailable(AppError):
    status, code, title = 503, "otp_unavailable", "Sign-in codes are temporarily unavailable"

    def __init__(self) -> None:
        super().__init__("We can't send sign-in codes right now. Please try again later.")


class OtpService:
    def __init__(self, settings: Settings, kv: KeyValueStore, sms: SmsSender) -> None:
        self.s = settings
        self.kv = kv
        self.sms = sms
        self._key = settings.otp_pepper.get_secret_value()
        self._hash_key = settings.hash_key.get_secret_value()

    def _pk(self, phone: str) -> str:
        return hmac_hex(self._key, f"phone:{phone}")

    async def _check_lock(self, pk: str) -> None:
        if await self.kv.get(f"otp:lock:{pk}"):
            retry = await self.kv.ttl(f"otp:lock:{pk}")
            raise TooManyRequests(
                "Too many attempts. Please wait and try again.", code="otp_locked", extra={"retryAfter": retry}
            )

    async def request(self, phone: str, ip: str, locale: str = "en") -> int:
        pk = self._pk(phone)
        await self._check_lock(pk)
        if not await self.kv.set_if_absent(f"otp:cd:{pk}", "1", self.s.otp_resend_cooldown_s):
            retry = await self.kv.ttl(f"otp:cd:{pk}")
            raise TooManyRequests(
                "Please wait before requesting another code.", code="otp_cooldown", extra={"retryAfter": retry}
            )
        if await self.kv.incr(f"otp:rate:{pk}", 3600) > self.s.otp_max_requests_per_hour:
            raise TooManyRequests(
                "Too many codes requested. Try again later.",
                code="otp_rate_limited",
                extra={"retryAfter": await self.kv.ttl(f"otp:rate:{pk}")},
            )
        ip_key = f"otp:ip:{hmac_hex(self._hash_key, f'ip:{ip}')}"
        if await self.kv.incr(ip_key, 3600) > self.s.otp_max_requests_per_ip_per_hour:
            raise TooManyRequests(
                "Too many codes requested. Try again later.",
                code="otp_rate_limited",
                extra={"retryAfter": await self.kv.ttl(ip_key)},
            )

        # Last check before an SMS costs money: the global daily budget (review F2).
        day_key = f"otp:global:{ist_today().isoformat()}"
        if await self.kv.incr(day_key, 2 * 86400) > self.s.otp_max_sms_per_day:
            log.error("otp_daily_sms_budget_exhausted", budget=self.s.otp_max_sms_per_day)
            raise OtpUnavailable()

        code = new_otp_code()
        record = {"h": hmac_hex(self._key, f"otp:{pk}:{code}")}
        await self.kv.set(f"otp:code:{pk}", json.dumps(record), self.s.otp_ttl_s)
        await self.kv.delete(f"otp:fail:{pk}")
        await self.sms.send_otp(phone, code, locale)
        return self.s.otp_resend_cooldown_s

    async def verify(self, phone: str, code: str) -> None:
        pk = self._pk(phone)
        await self._check_lock(pk)
        raw = await self.kv.get(f"otp:code:{pk}")
        expected = json.loads(raw)["h"] if raw else None
        if expected and constant_time_equal(expected, hmac_hex(self._key, f"otp:{pk}:{code}")):
            await self.kv.delete(f"otp:code:{pk}", f"otp:fail:{pk}")
            return
        fails = await self.kv.incr(f"otp:fail:{pk}", self.s.otp_ttl_s)
        if fails >= self.s.otp_max_attempts:
            await self.kv.set(f"otp:lock:{pk}", "1", self.s.otp_lockout_s)
            await self.kv.delete(f"otp:code:{pk}", f"otp:fail:{pk}")
            raise TooManyRequests(
                "Too many wrong codes. Please wait 15 minutes.",
                code="otp_locked",
                extra={"retryAfter": self.s.otp_lockout_s},
            )
        raise AppError(
            "That code doesn't match or has expired.",
            code="otp_invalid",
            status=400,
            extra={"attemptsLeft": self.s.otp_max_attempts - fails},
        )


# =============================================================================
# Accounts
# =============================================================================
# (session, account id, request id) -> cancel the account's scheduled deletion and restore
# what it suspended. Family owns profiles and deletion requests, so it provides this.
DeletionCanceller = Callable[[AsyncSession, UUID, str | None], Awaitable[None]]


async def login_or_signup(
    session: AsyncSession,
    settings: Settings,
    phone: str,
    signup: SignupDetails | None,
    request_id: str | None,
    *,
    cancel_deletion: bool = False,
    deletion_canceller: DeletionCanceller | None = None,
) -> tuple[Account, bool]:
    now = utcnow()
    account = (await session.execute(select(Account).where(Account.phone_e164 == phone))).scalar_one_or_none()
    if account is not None:
        if account.status == "locked":
            raise Forbidden("This account is locked. Contact support.", code="account_locked")
        if account.status == "pending_deletion":
            # Review F6: no silent sign-in during the grace period. The person must choose to
            # cancel the deletion; until then the account stays unusable.
            if not cancel_deletion or deletion_canceller is None:
                raise Conflict(
                    "This account is scheduled for deletion. To keep it, sign in again and choose to cancel "
                    "the deletion.",
                    code="account_pending_deletion",
                    extra={"deletionScheduledFor": await _deletion_due(session, account.id)},
                )
            await deletion_canceller(session, account.id, request_id)
            account.status = "active"
        account.last_login_at = now
        if account.phone_verified_at is None:
            account.phone_verified_at = now
        return account, False

    if signup is None:
        raise NotFound("No account exists for this number yet.", code="signup_required")
    if not is_adult(signup.birth_year, signup.birth_month, ist_today(now)):
        # BR-ACC-1: no account and no stored data for under-18s.
        raise Forbidden("Ask a parent to set up BALKADU for you.", code="under_18")
    if not signup.accept_terms or signup.terms_version != settings.terms_version:
        raise AppError("Please accept the current terms.", code="terms_required", status=422)

    account = Account(
        phone_e164=phone,
        phone_verified_at=now,
        birth_year=signup.birth_year,
        locale=signup.locale,
        terms_version=settings.terms_version,
        terms_accepted_at=now,
        last_login_at=now,
    )
    session.add(account)
    await session.flush()
    await audit(
        session,
        actor_type="account",
        actor_ref=account.id,
        action="account.created",
        resource_type="account",
        resource_ref=account.id,
        request_id=request_id,
    )
    return account, True


async def _deletion_due(session: AsyncSession, account_id: UUID) -> str | None:
    due = await session.scalar(
        select(DeletionRequest.grace_until).where(
            DeletionRequest.subject_type == "account",
            DeletionRequest.subject_id == account_id,
            DeletionRequest.status == "scheduled",
        )
    )
    return due.isoformat() if due else None


async def mark_account_pending_deletion(session: AsyncSession, account_id: UUID) -> None:
    """Suspend the account for the deletion grace period: its sessions stop resolving and
    signing in requires an explicit cancel (review F6)."""
    await session.execute(update(Account).where(Account.id == account_id).values(status="pending_deletion"))


async def get_account(session: AsyncSession, account_id: UUID) -> Account:
    account = await session.get(Account, account_id)
    if account is None:
        raise NotFound()
    return account


async def staff_roles(session: AsyncSession, account_id: UUID) -> frozenset[str]:
    rows = await session.execute(select(StaffRole.role).where(StaffRole.account_id == account_id))
    return frozenset(rows.scalars().all())


# =============================================================================
# Sessions
# =============================================================================
@dataclass(frozen=True)
class IssuedSession:
    token: str
    max_age_s: int


async def create_session(
    session: AsyncSession,
    settings: Settings,
    *,
    account_id: UUID | None = None,
    learner_profile_id: UUID | None = None,
    user_agent: str | None,
    ip: str,
) -> IssuedSession:
    days = settings.session_ttl_days_adult if account_id else settings.session_ttl_days_teen
    token = new_session_token()
    key = settings.hash_key.get_secret_value()
    session.add(
        Session(
            token_sha256=sha256(token),
            account_id=account_id,
            learner_profile_id=learner_profile_id,
            active_profile_id=learner_profile_id,
            child_mode=False,
            user_agent_hash=bytes.fromhex(hmac_hex(key, f"ua:{user_agent or ''}")),
            ip_hash=bytes.fromhex(hmac_hex(key, f"ip:{ip}")),
            expires_at=utcnow() + timedelta(days=days),
        )
    )
    await session.flush()
    return IssuedSession(token=token, max_age_s=days * 86400)


async def resolve_session(session: AsyncSession, settings: Settings, token: str) -> AuthContext:
    row = (await session.execute(select(Session).where(Session.token_sha256 == sha256(token)))).scalar_one_or_none()
    now = utcnow()
    if row is None or row.revoked_at is not None or row.expires_at <= now:
        raise Unauthenticated()

    roles: frozenset[str] = frozenset()
    if row.account_id is not None:
        account = await session.get(Account, row.account_id)
        if account is None or account.status != "active":
            raise Unauthenticated()
        if account.is_staff:
            roles = await staff_roles(session, account.id)

    if (now - row.last_seen_at).total_seconds() > settings.session_touch_interval_s:
        row.last_seen_at = now

    return AuthContext(
        session_id=row.id,
        kind="account" if row.account_id else "learner",
        account_id=row.account_id,
        learner_profile_id=row.learner_profile_id,
        active_profile_id=row.active_profile_id,
        child_mode=row.child_mode,
        staff_roles=roles,
    )


async def revoke_session(session: AsyncSession, session_id: UUID, reason: str) -> None:
    await session.execute(
        update(Session)
        .where(Session.id == session_id, Session.revoked_at.is_(None))
        .values(revoked_at=utcnow(), revoke_reason=reason)
    )


async def revoke_account_sessions(session: AsyncSession, account_id: UUID, reason: str) -> None:
    await session.execute(
        update(Session)
        .where(Session.account_id == account_id, Session.revoked_at.is_(None))
        .values(revoked_at=utcnow(), revoke_reason=reason)
    )


async def revoke_profile_sessions(session: AsyncSession, profile_id: UUID, reason: str) -> None:
    """Revoke PIN/teen sessions of the profile and drop it from parents' active context."""
    now = utcnow()
    await session.execute(
        update(Session)
        .where(Session.learner_profile_id == profile_id, Session.revoked_at.is_(None))
        .values(revoked_at=now, revoke_reason=reason)
    )
    await session.execute(
        update(Session)
        .where(Session.active_profile_id == profile_id, Session.account_id.is_not(None))
        .values(active_profile_id=None, child_mode=False)
    )


async def set_active_profile(
    session: AsyncSession, session_id: UUID, profile_id: UUID | None, child_mode: bool
) -> None:
    await session.execute(
        update(Session).where(Session.id == session_id).values(active_profile_id=profile_id, child_mode=child_mode)
    )


# =============================================================================
# Parent PIN (exit child mode, FR-M1-10)
# =============================================================================
async def set_parent_pin(session: AsyncSession, account_id: UUID, pin: str) -> None:
    pin_hash = await hash_secret_async(pin)
    existing = await session.get(ParentPin, account_id)
    if existing is None:
        session.add(ParentPin(account_id=account_id, pin_hash=pin_hash, failed_count=0))
    else:
        existing.pin_hash = pin_hash
        existing.failed_count = 0
        existing.locked_until = None


async def has_parent_pin(session: AsyncSession, account_id: UUID) -> bool:
    return await session.get(ParentPin, account_id) is not None


async def verify_parent_pin(session: AsyncSession, settings: Settings, account_id: UUID, pin: str) -> None:
    record = await session.get(ParentPin, account_id, with_for_update=True)
    if record is None:
        raise Conflict("Set a parent PIN first.", code="pin_not_set")
    now = utcnow()
    if record.locked_until and record.locked_until > now:
        raise TooManyRequests(
            "PIN locked. Try again later.",
            code="pin_locked",
            extra={"retryAfter": int((record.locked_until - now).total_seconds())},
        )
    if await verify_secret_async(record.pin_hash, pin):
        record.failed_count = 0
        record.locked_until = None
        if needs_rehash(record.pin_hash):
            record.pin_hash = await hash_secret_async(pin)
        return
    # The request fails, so its transaction rolls back; the counter is written afterwards in
    # its own transaction (review F12). The row lock serialises attempts, so this count is exact.
    failures = record.failed_count + 1
    lock_until = now + timedelta(seconds=settings.pin_lockout_s)

    async def record_failure(s: AsyncSession) -> None:
        count = await s.scalar(
            update(ParentPin)
            .where(ParentPin.account_id == account_id)
            .values(failed_count=ParentPin.failed_count + 1)
            .returning(ParentPin.failed_count)
        )
        if count is not None and count >= settings.pin_max_attempts:
            await s.execute(
                update(ParentPin)
                .where(ParentPin.account_id == account_id)
                .values(failed_count=0, locked_until=lock_until)
            )

    write_after_request(session, record_failure)
    if failures >= settings.pin_max_attempts:
        raise TooManyRequests(
            "Too many wrong PINs. Locked for 10 minutes.",
            code="pin_locked",
            extra={"retryAfter": settings.pin_lockout_s},
        )
    raise AppError(
        "Wrong PIN.",
        code="pin_invalid",
        status=400,
        extra={"attemptsLeft": settings.pin_max_attempts - failures},
    )


# =============================================================================
# Learner credentials (PIN login 9–12, teen password 13–17)
# =============================================================================
async def username_taken(session: AsyncSession, username: str) -> bool:
    row = await session.execute(select(LearnerCredential.profile_id).where(LearnerCredential.username == username))
    return row.first() is not None


async def upsert_learner_credential(
    session: AsyncSession, profile_id: UUID, *, username: str, kind: str, secret: str
) -> None:
    secret_hash = await hash_secret_async(secret)
    existing = await session.get(LearnerCredential, profile_id)
    if existing is None:
        if await username_taken(session, username):
            raise Conflict("That username is taken.", code="username_taken")
        session.add(
            LearnerCredential(
                profile_id=profile_id,
                username=username,
                kind=kind,
                secret_hash=secret_hash,
                must_change=(kind == "password"),
                failed_count=0,
            )
        )
    else:
        existing.kind = kind
        existing.secret_hash = secret_hash
        existing.must_change = kind == "password"
        existing.failed_count = 0
        existing.locked_until = None


async def get_learner_username(session: AsyncSession, profile_id: UUID) -> str | None:
    cred = await session.get(LearnerCredential, profile_id)
    return cred.username if cred else None


# -----------------------------------------------------------------------------
# Enrolled devices (review F3): child PINs only work on devices a guardian approved
# -----------------------------------------------------------------------------
@dataclass
class IssuedDevice:
    device: EnrolledDevice
    token: str | None  # None when the caller's existing device cookie was reused


async def find_device(session: AsyncSession, token: str | None) -> EnrolledDevice | None:
    if not token or len(token) > 128:
        return None
    return (
        await session.execute(
            select(EnrolledDevice).where(
                EnrolledDevice.token_sha256 == sha256(token), EnrolledDevice.revoked_at.is_(None)
            )
        )
    ).scalar_one_or_none()


async def enrol_device(
    session: AsyncSession, settings: Settings, account_id: UUID, current_token: str | None, request_id: str | None
) -> IssuedDevice:
    existing = await find_device(session, current_token)
    if existing is not None and existing.account_id == account_id:
        return IssuedDevice(existing, None)
    active = (
        await session.execute(
            select(EnrolledDevice.id).where(
                EnrolledDevice.account_id == account_id, EnrolledDevice.revoked_at.is_(None)
            )
        )
    ).all()
    if len(active) >= settings.max_devices_per_account:
        raise Conflict("Remove a device before adding another.", code="device_limit")
    token = new_session_token()
    device = EnrolledDevice(account_id=account_id, token_sha256=sha256(token))
    session.add(device)
    await session.flush()
    await audit(
        session,
        actor_type="account",
        actor_ref=account_id,
        action="device.enrolled",
        resource_type="device",
        resource_ref=device.id,
        request_id=request_id,
    )
    return IssuedDevice(device, token)


async def list_devices(session: AsyncSession, account_id: UUID) -> list[EnrolledDevice]:
    rows = await session.execute(
        select(EnrolledDevice)
        .where(EnrolledDevice.account_id == account_id, EnrolledDevice.revoked_at.is_(None))
        .order_by(EnrolledDevice.created_at)
    )
    return list(rows.scalars())


async def revoke_device(session: AsyncSession, account_id: UUID, device_id: UUID, request_id: str | None) -> None:
    device = await session.get(EnrolledDevice, device_id)
    if device is None or device.account_id != account_id or device.revoked_at is not None:
        raise NotFound()
    device.revoked_at = utcnow()
    await audit(
        session,
        actor_type="account",
        actor_ref=account_id,
        action="device.revoked",
        resource_type="device",
        resource_ref=device.id,
        request_id=request_id,
    )


# -----------------------------------------------------------------------------
# Learner login
# -----------------------------------------------------------------------------
@dataclass(frozen=True)
class LoginAttempt:
    username: str
    secret: str
    ip: str
    device_token: str | None


async def learner_login(
    session: AsyncSession,
    settings: Settings,
    kv: KeyValueStore,
    attempt: LoginAttempt,
    eligible: LearnerEligibility,
    device_authority: DeviceAuthority,
) -> LearnerCredential:
    """PIN (digits only, ages 9-12) and teen password logins.

    Defences against guessing many usernames with a few common PINs each (review F3):
    1. a per-IP failure throttle, checked before any hashing;
    2. a PIN only works on a device enrolled by one of the child's guardians, so PINs
       cannot be tried from an attacker's own machine at all;
    3. on the password path, a global failure breaker for devices that are not enrolled;
    4. the per-credential lockout, recorded in the audit log for the parent.
    Teen passwords always contain a non-digit (policy), so digits-only means the PIN path,
    and no username lookup is needed to decide whether a device is required."""
    key = settings.hash_key.get_secret_value()
    bad = AppError("Username or PIN/password is incorrect.", code="login_failed", status=401)
    ip_key = f"login:ipfail:{hmac_hex(key, f'ip:{attempt.ip}')}"
    if int(await kv.get(ip_key) or 0) >= settings.learner_login_max_failures_per_ip:
        raise TooManyRequests(
            "Too many attempts from this network. Try again later.",
            code="login_rate_limited",
            extra={"retryAfter": await kv.ttl(ip_key)},
        )

    is_pin = attempt.secret.isdigit()
    device = await find_device(session, attempt.device_token)
    if is_pin and device is None:
        raise Forbidden("Ask your grown-up to set up this device for PIN login.", code="device_not_enrolled")
    global_key = f"login:globalfail:{int(utcnow().timestamp() // 60)}"
    if device is None and int(await kv.get(global_key) or 0) >= settings.learner_login_max_failures_global_per_min:
        raise TooManyRequests("Sign-in is busy. Try again in a minute.", code="login_busy", extra={"retryAfter": 60})

    async def fail() -> AppError:
        await kv.incr(ip_key, settings.learner_login_ip_window_s)
        if device is None:
            await kv.incr(global_key, 120)
        return bad

    cred = (
        await session.execute(
            select(LearnerCredential).where(LearnerCredential.username == attempt.username).with_for_update()
        )
    ).scalar_one_or_none()
    wrong_path = cred is not None and (cred.kind == "pin") != is_pin
    foreign_device = (
        cred is not None
        and is_pin
        and device is not None
        and not await device_authority(session, device.account_id, cred.profile_id)
    )
    if cred is None or wrong_path or foreign_device:
        # Equalise timing, and never count against the child's own lockout: otherwise anyone
        # could lock a known child out from a device that isn't the family's.
        await verify_secret_async(_DUMMY_HASH, attempt.secret)
        raise await fail()

    now = utcnow()
    if cred.locked_until and cred.locked_until > now:
        raise TooManyRequests(
            "Too many attempts. Try again later.",
            code="login_locked",
            extra={"retryAfter": int((cred.locked_until - now).total_seconds())},
        )
    if not await verify_secret_async(cred.secret_hash, attempt.secret):
        # Written after the failed request's rollback, in its own transaction (review F12).
        profile_id, kind, enrolled = cred.profile_id, cred.kind, device is not None
        lock_until = now + timedelta(seconds=settings.pin_lockout_s)

        async def record_failure(s: AsyncSession) -> None:
            count = await s.scalar(
                update(LearnerCredential)
                .where(LearnerCredential.profile_id == profile_id)
                .values(failed_count=LearnerCredential.failed_count + 1)
                .returning(LearnerCredential.failed_count)
            )
            if count is None or count < settings.pin_max_attempts:
                return
            await s.execute(
                update(LearnerCredential)
                .where(LearnerCredential.profile_id == profile_id)
                .values(failed_count=0, locked_until=lock_until)
            )
            # The audit row is the record; the parent also gets an email.
            await audit(
                s,
                actor_type="system",
                actor_ref=None,
                action="learner.login_locked",
                resource_type="learner_profile",
                resource_ref=profile_id,
                metadata={"kind": kind, "enrolledDevice": enrolled},
            )
            await notifications.enqueue_for_guardians(s, profile_id, "pin_lockout.v1")

        write_after_request(session, record_failure)
        raise await fail()
    if not await eligible(session, cred.profile_id):
        raise Forbidden("Ask your grown-up to open BALKADU.", code="profile_unavailable")
    cred.failed_count = 0
    cred.locked_until = None
    if device is not None:
        device.last_used_at = now
    return cred


async def change_learner_password(session: AsyncSession, profile_id: UUID, current: str, new: str) -> None:
    cred = await session.get(LearnerCredential, profile_id, with_for_update=True)
    if cred is None or cred.kind != "password":
        raise Conflict("Password change is only for teen logins.", code="not_password_login")
    if not await verify_secret_async(cred.secret_hash, current):
        raise AppError("Current password is incorrect.", code="password_invalid", status=400)
    if new.lower() == cred.username.lower() or new == current:
        raise AppError("Choose a different password.", code="password_weak", status=422)
    cred.secret_hash = await hash_secret_async(new)
    cred.must_change = False


__all__ = [
    "DeletionCanceller",
    "DeviceAuthority",
    "IssuedDevice",
    "IssuedSession",
    "LearnerEligibility",
    "LoginAttempt",
    "OtpService",
    "change_learner_password",
    "create_session",
    "enrol_device",
    "find_device",
    "get_account",
    "get_learner_username",
    "has_parent_pin",
    "learner_login",
    "list_devices",
    "login_or_signup",
    "mark_account_pending_deletion",
    "mask_phone",
    "normalise_phone",
    "resolve_session",
    "revoke_account_sessions",
    "revoke_device",
    "revoke_profile_sessions",
    "revoke_session",
    "set_active_profile",
    "set_parent_pin",
    "upsert_learner_credential",
    "username_taken",
    "verify_parent_pin",
]
