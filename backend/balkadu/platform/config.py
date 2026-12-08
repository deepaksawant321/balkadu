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
    public_app_url: str = "http://localhost:3000"  # links in emails
    database_url: str = "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/balkadu_dev"
    db_pool_size: int = 5
    db_max_overflow: int = 5
    redis_url: str | None = None  # None → in-process store (development/test only)

    # --- secrets -------------------------------------------------------------------
    # One key per purpose (review F9), each ≥ 32 characters, from Secret Manager in production.
    # A leak of one does not expose the others, and each can be rotated on its own schedule.
    # OTP code and phone-number hashing. Rotating it only invalidates codes in flight.
    otp_pepper: SecretStr = SecretStr("dev-only-otp-pepper-change-me-0123456789")
    # IP and user-agent hashing (sessions, consent evidence, rate-limit keys).
    hash_key: SecretStr = SecretStr("dev-only-hash-key-change-me-0123456789ab")
    # Pseudonymous references kept after erasure (consent evidence, safety cases). Versioned:
    # every reference stores the version that made it, so a new key can be introduced
    # (BALKADU_REF_KEYS='{"1": "...", "2": "..."}', BALKADU_REF_KEY_VERSION=2) while old
    # evidence stays linkable with the old key. Never delete a version still referenced.
    ref_keys: dict[int, SecretStr] = Field(
        default_factory=lambda: {1: SecretStr("dev-only-ref-key-v1-change-me-0123456789")}
    )
    ref_key_version: int = Field(default=1, ge=1)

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
    email_provider: Literal["console", "capture"] = "console"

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

    # --- AI gateway -------------------------------------------------------------------
    # fake: deterministic answers, no network (tests, local work). vertex_gemini: production,
    # authenticated by the service account. gemini_api: an API key, local development only.
    ai_provider: Literal["fake", "vertex_gemini", "gemini_api"] = "fake"
    # Tier aliases used by the task registry → concrete model IDs. [A] The final IDs are chosen
    # by the evals (AI_ARCHITECTURE §12); production must set this explicitly.
    ai_models: dict[str, str] = Field(
        default_factory=lambda: {"flash": "gemini-2.5-flash", "flash_lite": "gemini-2.5-flash-lite"}
    )
    gcp_project: str | None = None
    gcp_location: str = "asia-south1"  # [A][L] India region where the models are offered (Q-12)
    gemini_api_key: SecretStr | None = None
    # Multiplies every AI time limit. 1 keeps the designed limits; raise it for local work on a slow
    # or busy model (free-tier Gemini answers can take longer than the 5 s topic check allows).
    ai_timeout_scale: float = Field(default=1.0, ge=1.0, le=6.0)

    # --- features -------------------------------------------------------------------
    admin_api_enabled: bool = False  # staff API stays off until staff MFA/IAP exists

    def ref_key(self, version: int | None = None) -> tuple[int, str]:
        """(version, key) for pseudonymous references: the current key by default."""
        v = self.ref_key_version if version is None else version
        return v, self.ref_keys[v].get_secret_value()

    def _secrets(self) -> dict[str, str]:
        named = {"BALKADU_OTP_PEPPER": self.otp_pepper, "BALKADU_HASH_KEY": self.hash_key}
        named |= {f"BALKADU_REF_KEYS[{v}]": k for v, k in self.ref_keys.items()}
        return {name: key.get_secret_value() for name, key in named.items()}

    @model_validator(mode="after")
    def _production_guards(self) -> Settings:
        secrets = self._secrets()
        for name, value in secrets.items():
            if len(value) < 32:
                raise ValueError(f"{name} must be at least 32 characters")
        if len(set(secrets.values())) != len(secrets):
            raise ValueError("BALKADU_OTP_PEPPER, BALKADU_HASH_KEY and each BALKADU_REF_KEYS entry must all differ")
        if self.ai_provider == "gemini_api" and self.gemini_api_key is None:
            raise ValueError("BALKADU_GEMINI_API_KEY is required when BALKADU_AI_PROVIDER=gemini_api")
        if self.ref_key_version not in self.ref_keys:
            raise ValueError(f"BALKADU_REF_KEY_VERSION {self.ref_key_version} has no key in BALKADU_REF_KEYS")
        if self.env == "production":
            problems = []
            if self.redis_url is None:
                problems.append("BALKADU_REDIS_URL is required in production")
            if self.sms_provider in ("console", "capture"):
                problems.append("a real SMS provider is required in production")
            if self.email_provider in ("console", "capture"):
                problems.append("a real email provider is required in production")
            if self.consent_method not in self.consent_methods_approved:
                problems.append(f"consent method {self.consent_method!r} is not approved for production")
            if self.trusted_proxy_hops == 0:
                problems.append(
                    "BALKADU_TRUSTED_PROXY_HOPS must be set in production (2 behind the Google Cloud load balancer); "
                    "otherwise every visitor shares the load balancer's IP for rate limiting"
                )
            if self.ai_provider != "vertex_gemini":
                problems.append("BALKADU_AI_PROVIDER must be vertex_gemini in production (no fake, no API keys)")
            elif not self.gcp_project:
                problems.append("BALKADU_GCP_PROJECT is required for Vertex AI")
            if "ai_models" not in self.model_fields_set:
                problems.append("BALKADU_AI_MODELS must be set explicitly in production (model IDs chosen by evals)")
            unset = [name for name, value in secrets.items() if value.startswith("dev-only")]
            if unset:
                problems.append(f"{', '.join(unset)} must be set in production")
            if problems:
                raise ValueError("; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
