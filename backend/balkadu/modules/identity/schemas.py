"""Public DTOs of the identity module."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from balkadu.platform.schema import ApiModel

Lang = Literal["en", "hi", "mr"]


@dataclass(frozen=True)
class AuthContext:
    """Who is calling. Resolved from the session cookie on every request."""

    session_id: UUID
    kind: Literal["account", "learner"]
    account_id: UUID | None
    learner_profile_id: UUID | None
    active_profile_id: UUID | None
    child_mode: bool
    staff_roles: frozenset[str] = field(default_factory=frozenset)

    @property
    def is_staff(self) -> bool:
        return bool(self.staff_roles)


class OtpRequest(ApiModel):
    phone: str = Field(min_length=10, max_length=20)


class OtpRequestResult(ApiModel):
    status: Literal["sent"] = "sent"
    resend_after_seconds: int


class SignupDetails(ApiModel):
    birth_year: int = Field(ge=1900, le=2100)
    birth_month: int = Field(ge=1, le=12)  # used for the age gate only; not stored
    locale: Lang = "en"
    accept_terms: bool
    terms_version: str = Field(max_length=20)


class OtpVerify(ApiModel):
    phone: str = Field(min_length=10, max_length=20)
    code: str = Field(pattern=r"^\d{6}$")
    signup: SignupDetails | None = None
    # Sent after a 409 account_pending_deletion to keep the account (review F6).
    cancel_deletion: bool = False


class AccountOut(ApiModel):
    id: UUID
    locale: Lang
    phone_masked: str | None
    is_staff: bool


class LoginResult(ApiModel):
    account: AccountOut
    is_new: bool


class LearnerLogin(ApiModel):
    username: str = Field(min_length=6, max_length=24)
    secret: str = Field(min_length=6, max_length=128)


class LearnerLoginResult(ApiModel):
    profile_id: UUID
    must_change_password: bool


class PasswordChange(ApiModel):
    current: str = Field(min_length=6, max_length=128)
    new: str = Field(min_length=8, max_length=128)


class PinSet(ApiModel):
    pin: str = Field(pattern=r"^\d{4,6}$")


class PinVerify(ApiModel):
    pin: str = Field(pattern=r"^\d{4,6}$")


class MeOut(ApiModel):
    kind: Literal["account", "learner"]
    account: AccountOut | None
    learner_profile_id: UUID | None
    active_profile_id: UUID | None
    child_mode: bool


class DeviceOut(ApiModel):
    id: UUID
    created_at: datetime
    last_used_at: datetime | None
    this_device: bool
