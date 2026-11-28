"""Prices, budgets and the call ledger (AI_ARCHITECTURE §13.4–§13.5; FR-P1-03, FR-P5-02).

`ai.calls` is the record of truth for AI cost. No prompts or outputs are stored there."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from decimal import Decimal
from uuid import UUID

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.ai_gateway.contracts import AIConfigError, Outcome
from balkadu.platform.db import write_after_request
from balkadu.platform.kv import KeyValueStore
from balkadu.platform.timeutil import IST, ist_today

log = structlog.get_logger(__name__)


@dataclass(frozen=True)
class Price:
    input: Decimal
    output: Decimal
    cached: Decimal

    def cost_usd(self, tokens_input: int, tokens_output: int, tokens_cached: int) -> Decimal:
        """§13.5: cached input tokens are billed at the cached rate, the rest at the input rate."""
        uncached = max(0, tokens_input - tokens_cached)
        total = uncached * self.input + tokens_cached * self.cached + tokens_output * self.output
        return (total / Decimal(1_000_000)).quantize(Decimal("0.000001"))


FREE = Price(Decimal(0), Decimal(0), Decimal(0))


async def price_for(session: AsyncSession, provider: str, model: str) -> Price:
    """The price in effect now. A model with no price would make budgets blind, so a real
    provider without one fails closed (no call is made); only the fake provider is free."""
    row = (
        await session.execute(
            text(
                """SELECT usd_per_mtok_input, usd_per_mtok_output, usd_per_mtok_cached
                     FROM ai.model_prices
                    WHERE provider = :p AND model = :m AND effective_from <= now()
                      AND (effective_to IS NULL OR effective_to > now())
                 ORDER BY effective_from DESC LIMIT 1"""
            ),
            {"p": provider, "m": model},
        )
    ).first()
    if row is None:
        if provider == "fake":
            return FREE
        raise AIConfigError(f"no ai.model_prices row in effect for {provider}/{model}")
    return Price(Decimal(row[0]), Decimal(row[1]), Decimal(row[2]))


async def fx_usd_inr(session: AsyncSession) -> Decimal:
    value = await session.scalar(
        text("SELECT (value #>> '{}')::numeric FROM platform.config WHERE key = 'ai.fx_usd_inr'")
    )
    if value is None:
        raise AIConfigError("platform.config ai.fx_usd_inr is missing")
    return Decimal(value)


# -----------------------------------------------------------------------------
# Budgets (metering.budgets): global, per task and per band; per IST day or month
# -----------------------------------------------------------------------------
@dataclass(frozen=True)
class BudgetState:
    scope: str
    scope_key: str
    period: str
    limit_inr: Decimal
    spent_inr: Decimal
    action_at_limit: str
    alert_ratios: tuple[Decimal, ...]

    @property
    def exhausted(self) -> bool:
        return self.spent_inr >= self.limit_inr


def _period_start(period: str) -> datetime:
    today = ist_today()
    day = today if period == "day" else today.replace(day=1)
    return datetime.combine(day, time.min, tzinfo=IST)


async def budget_states(session: AsyncSession, task: str, band: str | None) -> list[BudgetState]:
    budgets = (
        await session.execute(
            text(
                """SELECT scope, scope_key, period, limit_inr, action_at_limit, alert_ratios
                     FROM metering.budgets
                    WHERE (scope = 'global' AND scope_key = '*')
                       OR (scope = 'task' AND scope_key = :task)
                       OR (scope = 'band' AND scope_key = :band)"""
            ),
            {"task": task, "band": band or "n/a"},
        )
    ).all()
    states = []
    for scope, key, period, limit_inr, action, ratios in budgets:
        where = "created_at >= :start"
        params: dict[str, object] = {"start": _period_start(period)}
        if scope == "task":
            where += " AND task = :key"
            params["key"] = key
        elif scope == "band":
            where += " AND age_band = :key"
            params["key"] = key
        sql = f"SELECT coalesce(sum(cost_inr), 0) FROM ai.calls WHERE {where}"  # noqa: S608 - fixed fragments only
        spent = await session.scalar(text(sql), params)
        ratios_dec = tuple(Decimal(r) for r in ratios)
        states.append(BudgetState(scope, key, period, Decimal(limit_inr), Decimal(spent), action, ratios_dec))
    return states


async def alert_once(kv: KeyValueStore, state: BudgetState) -> None:
    """Log each alert threshold once per budget period (50/80/100% by default, §13.4)."""
    if state.limit_inr <= 0:
        return
    used = state.spent_inr / state.limit_inr
    for ratio in sorted(state.alert_ratios):
        if used < ratio:
            break
        since = _period_start(state.period).date()
        key = f"ai:budget_alert:{state.scope}:{state.scope_key}:{state.period}:{since}:{ratio}"
        if await kv.set_if_absent(key, "1", 40 * 86400):
            log.warning(
                "ai_budget_threshold",
                scope=state.scope,
                scope_key=state.scope_key,
                period=state.period,
                ratio=float(ratio),
                spent_inr=float(state.spent_inr),
                limit_inr=float(state.limit_inr),
            )


# -----------------------------------------------------------------------------
# Call records
# -----------------------------------------------------------------------------
@dataclass(frozen=True)
class CallRecord:
    task: str
    prompt_version: str | None
    provider: str
    model: str
    outcome: Outcome
    attempt: int
    fx_usd_inr: Decimal
    profile_id: UUID | None = None
    age_band: str | None = None
    journey_id: UUID | None = None
    job_id: UUID | None = None
    request_id: str | None = None
    tokens_input: int = 0
    tokens_output: int = 0
    tokens_cached: int = 0
    latency_ms: int | None = None
    cost_usd: Decimal = Decimal(0)
    error_code: str | None = None


_INSERT = text(
    """INSERT INTO ai.calls (task, prompt_version, provider, model, profile_id, age_band, journey_id, job_id,
                            request_id, tokens_input, tokens_output, tokens_cached, latency_ms, outcome,
                            attempt, cost_usd, fx_usd_inr, error_code)
       VALUES (:task, :prompt_version, :provider, :model, :profile_id, :age_band, :journey_id, :job_id,
               :request_id, :tokens_input, :tokens_output, :tokens_cached, :latency_ms, :outcome,
               :attempt, :cost_usd, :fx_usd_inr, :error_code)"""
)


def record_calls(session: AsyncSession, records: list[CallRecord]) -> None:
    """Write the call records after the request's transaction ends, even if it failed: the
    provider has already been paid, so the cost must be counted against budgets."""
    if not records:
        return
    rows = [{**r.__dict__, "attempt": min(r.attempt, 5)} for r in records]

    async def write(s: AsyncSession) -> None:
        await s.execute(_INSERT, rows)

    write_after_request(session, write)


# -----------------------------------------------------------------------------
# Prompt versions (§1.3)
# -----------------------------------------------------------------------------
class PromptVersionConflict(RuntimeError):
    """A template or schema changed without a new version: what ran would be ambiguous."""
