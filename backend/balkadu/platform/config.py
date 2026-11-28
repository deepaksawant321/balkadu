"""Runtime configuration (12-factor; values come from environment variables)."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BALKADU_", env_file=".env", extra="ignore")

    env: Literal["development", "test", "production"] = "development"

    # --- infrastructure -----------------------------------------------------------
    database_url: str = "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/balkadu_dev"
    db_pool_size: int = 5
    db_max_overflow: int = 5
    redis_url: str | None = None  # None → in-process store (development/test only)

    # --- secrets -------------------------------------------------------------------
    # HMAC key for OTP hashes and pseudonymous references. Must be ≥ 32 chars.
    secret_key: SecretStr = SecretStr("dev-only-secret-key-change-me-0123456789")

    # --- sessions & cookies ---------------------------------------------------------
    session_cookie_name: str = "__Host-bk_session"
    csrf_cookie_name: str = "__Host-bk_csrf"
    session_ttl_days_adult: int = 30
    session_ttl_days_teen: int = 14
    session_touch_interval_s: int = 300
    allowed_origins: list[str] = Field(default_factory=lambda: ["https://localhost:3000"])
    # How many X-Forwarded-For entries, counted from the RIGHT, were written by our own
    # infrastructure; the client IP is the left-most of those. Entries further left are
    # client-supplied and never trusted (review F2). 0 = ignore the header and use the TCP
    # peer (local development). The Google Cloud external Application Load Balancer appends
    # "<client-ip>,<load-balancer-ip>", so behind it this is 2. Confirm against a real request
    # before launch.
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)

    # --- OTP ------------------------------------------------------------------------
    otp_ttl_s: int = 300
    otp_max_attempts: int = 5
    otp_lockout_s: int = 900
    otp_resend_cooldown_s: int = 30
    otp_max_requests_per_hour: int = 5
    otp_max_requests_per_ip_per_hour: int = 30
    # Global circuit breaker on OTP SMS (all phones and IPs together, per IST day) so a
    # rate-limit bypass or SMS-pumping attack cannot run up an unbounded SMS bill (review F2).
    otp_max_sms_per_day: int = Field(default=2000, ge=1)
    sms_provider: Literal["console", "capture"] = "console"

    # --- PINs and learner credentials -----------------------------------------------
    pin_max_attempts: int = 5
    pin_lockout_s: int = 600
    # Learner-login throttles (review F3), checked before any hashing. Failures per IP are
    # generous because a whole classroom can share one school IP.
    learner_login_max_failures_per_ip: int = Field(default=30, ge=1)
    learner_login_ip_window_s: int = 900
    # Failures per minute across all learners on the password path (devices not enrolled).
    learner_login_max_failures_global_per_min: int = Field(default=600, ge=1)
    # Child PIN logins work only on devices a guardian enrolled (review F3).
    device_cookie_name: str = "__Host-bk_device"
    device_ttl_days: int = 400  # browsers cap cookie lifetime at 400 days
    max_devices_per_account: int = 10

    # --- policy ---------------------------------------------------------------------
    terms_version: str = "2026-11"
    consent_method: Literal["declaration_v0"] = "declaration_v0"
    # Methods counsel has approved for production use (PRD FR-M1-08, Q-6). Empty until approved.
    consent_methods_approved: list[str] = Field(default_factory=list)
    consent_retention_years: int = 7  # [A][L] pending legal advice
    deletion_grace_days: int = 7
    max_child_profiles: int = 6

    # --- features -------------------------------------------------------------------
    admin_api_enabled: bool = False  # staff API stays off until staff MFA/IAP exists

    @model_validator(mode="after")
    def _production_guards(self) -> Settings:
        if len(self.secret_key.get_secret_value()) < 32:
            raise ValueError("BALKADU_SECRET_KEY must be at least 32 characters")
        if self.env == "production":
            problems = []
            if self.redis_url is None:
                problems.append("BALKADU_REDIS_URL is required in production")
            if self.sms_provider in ("console", "capture"):
                problems.append("a real SMS provider is required in production")
            if self.consent_method not in self.consent_methods_approved:
                problems.append(f"consent method {self.consent_method!r} is not approved for production")
            if self.trusted_proxy_hops == 0:
                problems.append(
                    "BALKADU_TRUSTED_PROXY_HOPS must be set in production (2 behind the Google Cloud load balancer); "
                    "otherwise every visitor shares the load balancer's IP for rate limiting"
                )
            if self.secret_key.get_secret_value().startswith("dev-only"):
                problems.append("BALKADU_SECRET_KEY must be set in production")
            if problems:
                raise ValueError("; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
