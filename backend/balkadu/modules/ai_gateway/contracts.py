"""Public types of the AI gateway (AI_ARCHITECTURE §1.2, §1.5).

Every model call in BALKADU goes through `AIGateway.run` (FR-P1-01). Providers only turn a
request into raw model text plus token counts; routing, budgets, parsing, repair, retries,
caching and cost logging all live in the gateway, so a provider can be swapped without
touching any of that."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel

from balkadu.platform.errors import AppError

SafetyTier = Literal["T1", "T2", "T3", "T4"]
AgeBand = Literal["5-8", "9-12", "13-17", "18+"]
Outcome = Literal[
    "ok",
    "schema_invalid",
    "repaired",
    "safety_blocked",
    "timeout",
    "rate_limited",
    "provider_error",
    "budget_denied",
    "cache_hit",
]

TIER_BY_BAND: dict[str, SafetyTier] = {"5-8": "T1", "9-12": "T2", "13-17": "T3", "18+": "T4"}


@dataclass(frozen=True)
class Message:
    role: Literal["user", "model"]
    content: str  # learner text is always inside <learner_input> blocks (the renderer does this)


@dataclass(frozen=True)
class CallMetadata:
    """Who and what a call is for. Pseudonymous ids only: never names or contact details."""

    request_id: str | None
    profile_id: UUID | None = None
    age_band: AgeBand | None = None
    journey_id: UUID | None = None
    job_id: UUID | None = None

    @property
    def safety_tier(self) -> SafetyTier:
        # No band (system and batch work) uses the strictest tier: fail safe.
        return TIER_BY_BAND.get(self.age_band or "", "T1")


@dataclass(frozen=True)
class ModelSpec:
    provider: str
    model: str
    temperature: float
    max_output_tokens: int
    thinking_budget: int | None = 0  # 0 = off: thinking tokens bill as output (§13.4)


@dataclass(frozen=True)
class ProviderRequest:
    task: str
    system: str  # rendered template; NEVER contains learner text
    messages: list[Message]
    response_model: type[BaseModel]
    model: ModelSpec
    safety_tier: SafetyTier


@dataclass(frozen=True)
class RawGeneration:
    """What a provider returns: model text (expected to be JSON) and billing counts."""

    text: str
    tokens_input: int
    tokens_output: int  # including thinking tokens, which bill as output
    tokens_cached: int = 0
    finish_reason: str | None = None


@dataclass(frozen=True)
class Usage:
    tokens_input: int
    tokens_output: int
    tokens_cached: int
    latency_ms: int
    cost_usd: float


@dataclass(frozen=True)
class StructuredResult[T: BaseModel]:
    data: T
    usage: Usage
    provider: str
    model: str
    prompt_version: str
    outcome: Literal["ok", "repaired", "cache_hit"]
    attempts: int = 1
    finish_reason: str | None = None
    notes: list[str] = field(default_factory=list)


class LLMProvider(Protocol):
    name: str

    async def generate(self, req: ProviderRequest) -> RawGeneration:
        """Raise `SafetyBlocked` when the provider's filters block the request or answer, and
        `ProviderError` for transport and service failures (marked transient or not)."""
        ...


# =============================================================================
# Errors (§1.5). Callers decide the product behaviour; these carry the HTTP mapping.
# =============================================================================
class AIError(AppError):
    status, code, title = 503, "ai_error", "The AI service could not complete this request"


class BudgetDenied(AIError):
    status, code, title = 503, "ai_budget_exhausted", "New AI content is paused"

    def __init__(self, scope: str) -> None:
        super().__init__("New AI content is paused for now. Library journeys are still available.")
        self.scope = scope


class PolicyDenied(AIError):
    status, code, title = 403, "ai_not_allowed", "Not available for this age"

    def __init__(self, task: str, band: str | None) -> None:
        super().__init__("This isn't available for this learner.")
        self.task, self.band = task, band


class InputTooLong(AIError):
    status, code, title = 422, "ai_input_too_long", "Request too long"

    def __init__(self) -> None:
        super().__init__("That request is too long. Try something shorter.")


class SafetyBlocked(AIError):
    status, code, title = 422, "ai_safety_blocked", "Request blocked"

    def __init__(self, reason: str | None = None) -> None:
        super().__init__("We can't help with that here.")
        self.reason = reason


class SchemaFailure(AIError):
    status, code, title = 502, "ai_failed", "The AI answer could not be used"

    def __init__(self) -> None:
        super().__init__("Something went wrong making this. Please try again.")


class ProviderUnavailable(AIError):
    status, code, title = 503, "ai_unavailable", "The AI service is unavailable"

    def __init__(self) -> None:
        super().__init__("New AI content isn't available right now. Library journeys still work.")


class AIConfigError(RuntimeError):
    """A deployment mistake (unknown model alias, no price for a model): never shown to users."""


class ProviderError(Exception):
    """A failed provider call. `transient` errors (429, 5xx, network) are retried."""

    def __init__(self, message: str, *, transient: bool, code: int | None = None) -> None:
        super().__init__(message)
        self.transient = transient
        self.code = code

    @property
    def outcome(self) -> Outcome:
        return "rate_limited" if self.code == 429 else "provider_error"
