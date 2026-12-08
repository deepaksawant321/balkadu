"""Integration tests: the AI gateway lifecycle against the real schema (AI_ARCHITECTURE §1.4, §13)."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator
from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from balkadu.modules.ai_gateway.breaker import CircuitBreaker
from balkadu.modules.ai_gateway.contracts import (
    AIConfigError,
    BudgetDenied,
    CallMetadata,
    InputTooLong,
    PolicyDenied,
    ProviderError,
    ProviderRequest,
    ProviderUnavailable,
    RawGeneration,
    SafetyBlocked,
    SchemaFailure,
)
from balkadu.modules.ai_gateway.gateway import AIGateway, sync_prompt_versions
from balkadu.modules.ai_gateway.ledger import PromptVersionConflict
from balkadu.modules.ai_gateway.providers.fake import FakeProvider
from balkadu.modules.ai_gateway.registry import TASKS, PromptRegistry
from balkadu.platform.config import Settings
from balkadu.platform.db import Database
from balkadu.platform.kv import InMemoryKV

pytestmark = pytest.mark.integration

TASK = "topic.classify"
VARS = {"topic": "photosynthesis", "band": "13-17", "language": "en"}
META = CallMetadata(request_id="req-1", age_band="13-17")
MODELS = {"flash": "model-flash", "flash_lite": "model-lite"}
GOOD = {
    "normalized_topic": "photosynthesis",
    "subject_code": "science",
    "is_ambiguous": False,
    "clarification_options": [],
    "is_too_broad": False,
    "narrower_suggestions": [],
    "safety_category": "safe",
    "homework_copy_intent": False,
    "curriculum_hint": "Class 7 plants",
    "confidence": 0.95,
}


async def _no_sleep(_: float) -> None:
    return None


@pytest_asyncio.fixture
async def db(settings: Settings, engine: AsyncEngine, clean_db: dict[str, str]) -> AsyncIterator[Database]:
    database = Database(settings, engine=engine)
    yield database
    async with engine.begin() as conn:  # budgets are seed data; drop only what tests add
        await conn.execute(text("DELETE FROM metering.budgets WHERE scope <> 'global'"))


def _gateway(provider: Any, **kw: Any) -> AIGateway:
    return AIGateway(provider=provider, models=MODELS, kv=kw.pop("kv", InMemoryKV()), sleep=_no_sleep, **kw)


async def _in_request(db: Database, work: Any) -> Any:
    """Run `work(session)` the way FastAPI drives the session dependency: commit after success,
    roll back on error, and in both cases run the after-request writes (ai.calls records)."""
    agen = db.session()
    session = await anext(agen)
    try:
        result = await work(session)
    except BaseException as exc:
        with contextlib.suppress(type(exc)):
            await agen.athrow(exc)
        raise
    with contextlib.suppress(StopAsyncIteration):
        await anext(agen)
    return result


async def _run(db: Database, gw: AIGateway, variables: dict | None = None, meta: CallMetadata = META) -> Any:
    return await _in_request(db, lambda s: gw.run(s, TASK, variables or VARS, meta))


async def _calls(engine: AsyncEngine) -> list[dict]:
    async with engine.connect() as conn:
        rows = await conn.execute(
            text(
                "SELECT outcome, attempt, model, provider, tokens_input, tokens_output, cost_usd, cost_inr, "
                "age_band, request_id, error_code FROM ai.calls ORDER BY created_at, attempt"
            )
        )
        return [dict(r._mapping) for r in rows]


# ---------------------------------------------------------------- happy path
async def test_ok_call_is_parsed_and_logged(db: Database, engine: AsyncEngine) -> None:
    fake = FakeProvider().script(TASK, GOOD)
    result = await _run(db, _gateway(fake))
    assert result.outcome == "ok" and result.data.normalized_topic == "photosynthesis"
    assert result.model == "model-lite" and result.prompt_version == "v1"
    req = fake.requests[0]
    assert req.safety_tier == "T3" and req.model.temperature == 0.0
    assert "photosynthesis" not in req.system  # learner text only in the user turn
    calls = await _calls(engine)
    assert len(calls) == 1
    c = calls[0]
    assert c["outcome"] == "ok" and c["provider"] == "fake" and c["age_band"] == "13-17"
    assert c["request_id"] == "req-1" and c["tokens_input"] > 0 and c["cost_usd"] == 0


async def test_cost_comes_from_the_price_book(db: Database, engine: AsyncEngine) -> None:
    class Priced(FakeProvider):
        name = "gemini_api"

    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO ai.model_prices (provider, model, effective_from, usd_per_mtok_input, usd_per_mtok_output) "
                "VALUES ('gemini_api', 'model-lite', now() - interval '1 day', 1000, 2000)"
            )
        )
    result = await _run(db, _gateway(Priced().script(TASK, GOOD)))
    c = (await _calls(engine))[0]
    expected = Decimal(c["tokens_input"] * 1000 + c["tokens_output"] * 2000) / Decimal(1_000_000)
    assert c["cost_usd"] == expected.quantize(Decimal("0.000001")) > 0
    assert c["cost_inr"] == (c["cost_usd"] * 85).quantize(Decimal("0.0001"))  # fx from platform.config
    assert result.usage.cost_usd == float(c["cost_usd"])


async def test_real_provider_without_a_price_fails_closed(db: Database, engine: AsyncEngine) -> None:
    """A model with no price would make every budget blind, so no call is made."""

    class Unpriced(FakeProvider):
        name = "vertex_gemini"

    fake = Unpriced().script(TASK, GOOD)
    with pytest.raises(AIConfigError, match="model_prices"):
        await _run(db, _gateway(fake))
    assert fake.requests == []


# ---------------------------------------------------------------- policy and limits
async def test_under_13s_are_refused_before_any_call(db: Database, engine: AsyncEngine) -> None:
    fake = FakeProvider()
    with pytest.raises(PolicyDenied):
        await _run(db, _gateway(fake), meta=CallMetadata(request_id=None, age_band="9-12"))
    assert fake.requests == [] and await _calls(engine) == []


async def test_input_over_the_token_ceiling(db: Database, engine: AsyncEngine) -> None:
    fake = FakeProvider()
    with pytest.raises(InputTooLong):
        await _run(db, _gateway(fake), {**VARS, "topic": "x" * 10_000})
    assert fake.requests == []


async def test_budget_exhausted_switches_to_library_only(db: Database, engine: AsyncEngine) -> None:
    """BR-AI-4: at 100% of a budget, no provider call; the denial is logged."""
    async with engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO metering.budgets (scope, scope_key, period, limit_inr) VALUES ('task', :t, 'day', 1)"),
            {"t": TASK},
        )
        await conn.execute(
            text(
                "INSERT INTO ai.calls (task, provider, model, outcome, cost_usd, fx_usd_inr) "
                "VALUES (:t, 'fake', 'm', 'ok', 0.02, 85)"  # ₹1.70 already spent today
            ),
            {"t": TASK},
        )
    fake = FakeProvider().script(TASK, GOOD)
    with pytest.raises(BudgetDenied) as exc:
        await _run(db, _gateway(fake))
    assert exc.value.scope == "task" and fake.requests == []
    assert [c["outcome"] for c in await _calls(engine)] == ["ok", "budget_denied"]


async def test_other_tasks_budget_does_not_apply(db: Database, engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO metering.budgets (scope, scope_key, period, limit_inr) VALUES ('task', 'other.task', 'day', 1)"
            )
        )
        await conn.execute(
            text(
                "INSERT INTO ai.calls (task, provider, model, outcome, cost_usd, fx_usd_inr) "
                "VALUES ('other.task', 'fake', 'm', 'ok', 1, 85)"
            )
        )
    assert (await _run(db, _gateway(FakeProvider().script(TASK, GOOD)))).outcome == "ok"


# ---------------------------------------------------------------- cache
async def test_deterministic_task_is_cached(db: Database, engine: AsyncEngine) -> None:
    fake = FakeProvider().script(TASK, GOOD)
    gw = _gateway(fake)
    first = await _run(db, gw)
    second = await _run(db, gw)
    assert first.outcome == "ok" and second.outcome == "cache_hit"
    assert second.data == first.data and len(fake.requests) == 1
    assert [c["outcome"] for c in await _calls(engine)] == ["ok", "cache_hit"]
    # A different band or language is a different prompt, so a different cache entry.
    third = await _run(db, gw, {**VARS, "language": "hi"})
    assert third.outcome == "ok" and len(fake.requests) == 2


# ---------------------------------------------------------------- parsing and repair
async def test_invalid_json_is_repaired_once(db: Database, engine: AsyncEngine) -> None:
    fake = FakeProvider().script(TASK, '{"normalized_topic": "photo', GOOD)
    result = await _run(db, _gateway(fake))
    assert result.outcome == "repaired" and result.attempts == 2
    repair = fake.requests[1]
    assert "<invalid_json>" in repair.messages[0].content and repair.model.temperature == 0.0
    calls = await _calls(engine)
    assert [c["outcome"] for c in calls] == ["schema_invalid", "repaired"]
    assert calls[0]["error_code"]


async def test_unrepairable_output_fails_and_is_still_billed(db: Database, engine: AsyncEngine) -> None:
    """The provider was paid for both calls, so both are recorded even though the request fails."""
    fake = FakeProvider().script(TASK, {**GOOD, "confidence": 7}, "not json")
    with pytest.raises(SchemaFailure):
        await _run(db, _gateway(fake))
    assert [c["outcome"] for c in await _calls(engine)] == ["schema_invalid", "schema_invalid"]


async def test_fenced_json_is_accepted(db: Database) -> None:
    import json

    fake = FakeProvider().script(TASK, "```json\n" + json.dumps(GOOD) + "\n```")
    assert (await _run(db, _gateway(fake))).outcome == "ok"


async def test_post_validator_problems_take_the_repair_path(db: Database, engine: AsyncEngine) -> None:
    def no_empty_topic(data: Any, variables: Any) -> str | None:
        return "topic must mention the request" if variables["topic"] not in data.normalized_topic else None

    registry = PromptRegistry(tasks=(replace(TASKS[0], post_validate=no_empty_topic),))
    fake = FakeProvider().script(TASK, {**GOOD, "normalized_topic": "plants"}, GOOD)
    result = await _run(db, _gateway(fake, registry=registry))
    assert result.outcome == "repaired"
    assert (await _calls(engine))[0]["error_code"] == "topic must mention the request"


# ---------------------------------------------------------------- failures, retries, breaker
async def test_transient_errors_are_retried(db: Database, engine: AsyncEngine) -> None:
    fake = FakeProvider().script(
        TASK, ProviderError("busy", transient=True, code=429), ProviderError("down", transient=True, code=503), GOOD
    )
    result = await _run(db, _gateway(fake))
    assert result.outcome == "ok" and result.attempts == 3
    assert [(c["outcome"], c["attempt"]) for c in await _calls(engine)] == [
        ("rate_limited", 1),
        ("provider_error", 2),
        ("ok", 3),
    ]


async def test_non_transient_error_is_not_retried(db: Database, engine: AsyncEngine) -> None:
    fake = FakeProvider().script(TASK, ProviderError("bad request", transient=False, code=400))
    with pytest.raises(ProviderUnavailable):
        await _run(db, _gateway(fake))
    assert len(fake.requests) == 1


async def test_retries_are_bounded(db: Database, engine: AsyncEngine) -> None:
    fake = FakeProvider().script(TASK, *[ProviderError("down", transient=True, code=503)] * 10)
    with pytest.raises(ProviderUnavailable):
        await _run(db, _gateway(fake))
    assert len(fake.requests) == 3  # interactive task: 1 try + 2 retries


async def test_breaker_skips_a_failing_model(db: Database, engine: AsyncEngine) -> None:
    breaker = CircuitBreaker(threshold=3, cooldown_s=60)
    fake = FakeProvider().script(TASK, *[ProviderError("down", transient=True, code=503)] * 3, GOOD)
    gw = _gateway(fake, breaker=breaker)
    with pytest.raises(ProviderUnavailable):
        await _run(db, gw)
    assert breaker.is_open("fake", "model-lite")
    with pytest.raises(ProviderUnavailable):
        await _run(db, gw)  # open: the provider is not called at all
    assert len(fake.requests) == 3


async def test_falls_back_to_the_next_route_entry(db: Database, engine: AsyncEngine) -> None:
    from balkadu.modules.ai_gateway.registry import RouteEntry

    spec = replace(
        TASKS[0], route=(RouteEntry("flash", 0.0, 300), RouteEntry("flash_lite", 0.0, 300)), cache_ttl_s=None
    )
    fake = FakeProvider().script(TASK, ProviderError("no", transient=False, code=404), GOOD)
    result = await _run(db, _gateway(fake, registry=PromptRegistry(tasks=(spec,))))
    assert result.model == "model-lite"
    assert [(c["model"], c["outcome"]) for c in await _calls(engine)] == [
        ("model-flash", "provider_error"),
        ("model-lite", "ok"),
    ]


async def test_timeout(db: Database, engine: AsyncEngine) -> None:
    class Slow(FakeProvider):
        async def generate(self, req: ProviderRequest) -> RawGeneration:
            await asyncio.sleep(1)
            return await super().generate(req)

    spec = replace(TASKS[0], timeout_s=0.05)
    with pytest.raises(ProviderUnavailable):
        await _run(db, _gateway(Slow(), registry=PromptRegistry(tasks=(spec,))))
    assert {c["outcome"] for c in await _calls(engine)} == {"timeout"}


async def test_timeout_scale_allows_a_slow_provider(db: Database) -> None:
    class Slow(FakeProvider):
        async def generate(self, req: ProviderRequest) -> RawGeneration:
            await asyncio.sleep(0.3)
            return await super().generate(req)

    spec = replace(TASKS[0], timeout_s=0.05)
    gw = _gateway(Slow().script(TASK, GOOD), registry=PromptRegistry(tasks=(spec,)), timeout_scale=40)
    await _run(db, gw)


async def test_safety_block_is_not_retried(db: Database, engine: AsyncEngine) -> None:
    breaker = CircuitBreaker(threshold=1)
    fake = FakeProvider().script(TASK, SafetyBlocked("finish:SAFETY"))
    with pytest.raises(SafetyBlocked):
        await _run(db, _gateway(fake, breaker=breaker))
    assert len(fake.requests) == 1 and not breaker.is_open("fake", "model-lite")
    calls = await _calls(engine)
    assert calls[0]["outcome"] == "safety_blocked" and calls[0]["error_code"] == "finish:SAFETY"


def test_unknown_model_alias_fails_at_startup() -> None:
    with pytest.raises(AIConfigError, match="flash_lite"):
        AIGateway(provider=FakeProvider(), models={"flash": "x"}, kv=InMemoryKV())


# ---------------------------------------------------------------- prompt versions
async def test_prompt_versions_are_recorded_and_pinned(db: Database, engine: AsyncEngine) -> None:
    registry = PromptRegistry()

    async def sync() -> list[str]:
        return await _in_request(db, lambda s: sync_prompt_versions(s, registry))

    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM ai.prompt_versions"))
    added = await sync()
    assert added == [f"{t.task}.{t.version}" for t in TASKS]
    assert await sync() == []  # idempotent
    async with engine.begin() as conn:
        status = await conn.scalar(text("SELECT status FROM ai.prompt_versions WHERE task = :t"), {"t": TASK})
        assert status == "candidate"  # activation waits on the eval gate
        await conn.execute(text("UPDATE ai.prompt_versions SET template_sha256 = '\\x00'::bytea"))
    with pytest.raises(PromptVersionConflict):
        await sync()


async def test_app_wires_the_gateway(client: Any) -> None:
    gw = client.app.state.ai_gateway
    assert isinstance(gw, AIGateway) and gw.provider.name == "fake"
