"""Application factory for the BALKADU API (modular monolith, ADR-001)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from balkadu.modules.activities import api as activities_api
from balkadu.modules.ai_gateway import service as ai_gateway
from balkadu.modules.ai_gateway.contracts import LLMProvider
from balkadu.modules.analytics import api as analytics_api
from balkadu.modules.content import api as content_api
from balkadu.modules.family import api as family_api
from balkadu.modules.family import service as family_service
from balkadu.modules.family.consent import ConsentVerifier, build_verifier
from balkadu.modules.followups import api as followups_api
from balkadu.modules.identity import api as identity_api
from balkadu.modules.identity.sms import SmsSender, build_sms_sender
from balkadu.modules.intelligence import api as intelligence_api
from balkadu.modules.notifications.email import EmailSender, build_email_sender
from balkadu.modules.reports import api as reports_api
from balkadu.modules.review import api as review_api
from balkadu.modules.rewards import api as rewards_api
from balkadu.modules.safety import api as safety_api
from balkadu.modules.studio import api as studio_api
from balkadu.modules.studio.generation import GenerationRunner
from balkadu.modules.timeguard import api as timeguard_api
from balkadu.platform.config import Settings, get_settings
from balkadu.platform.db import Database
from balkadu.platform.errors import install_error_handlers
from balkadu.platform.http import RequestContextMiddleware
from balkadu.platform.kv import InMemoryKV, KeyValueStore, RedisKV
from balkadu.platform.logging import configure_logging


def create_app(
    settings: Settings | None = None,
    *,
    db: Database | None = None,
    kv: KeyValueStore | None = None,
    sms: SmsSender | None = None,
    email: EmailSender | None = None,
    consent_verifier: ConsentVerifier | None = None,
    ai_provider: LLMProvider | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(json=settings.env != "development")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Record prompt versions; refuses to start if a prompt changed without a new version.
        async for session in app.state.db.session():
            await ai_gateway.sync_prompt_versions(session, app.state.ai_gateway.registry)
        yield
        await app.state.generation_runner.drain(wait_s=30)
        await app.state.kv.close()
        await app.state.db.dispose()

    app = FastAPI(
        title="BALKADU API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/api/docs" if settings.env != "production" else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.env != "production" else None,
    )
    app.state.settings = settings
    app.state.db = db or Database(settings)
    app.state.kv = kv or (RedisKV(settings.redis_url) if settings.redis_url else InMemoryKV())
    app.state.sms = sms or build_sms_sender(settings.sms_provider, env=settings.env)
    app.state.email = email or build_email_sender(settings.email_provider)
    app.state.consent_verifier = consent_verifier or build_verifier(settings.consent_method)
    # Every model call goes through this one gateway (FR-P1-01).
    app.state.ai_gateway = ai_gateway.build_gateway(settings, app.state.kv, ai_provider)
    # Journey generation jobs run after the request that queued them (in-process for now).
    app.state.generation_runner = GenerationRunner(app.state.db, app.state.ai_gateway, app.state.kv)
    # Dependency inversion: identity asks family whether a learner may sign in.
    app.state.learner_eligibility = family_service.is_learner_eligible
    # ...and whether a device a given account enrolled may unlock a child's PIN login.
    app.state.device_authority = family_service.is_guardian
    # ...and to cancel a scheduled account deletion when its owner signs in and asks to (F6).
    app.state.account_deletion_canceller = family_service.cancel_account_deletion

    app.add_middleware(RequestContextMiddleware, settings=settings)
    install_error_handlers(app)

    app.include_router(identity_api.router)
    app.include_router(family_api.router)
    app.include_router(content_api.router)
    app.include_router(content_api.admin)
    app.include_router(studio_api.router)
    app.include_router(activities_api.router)
    app.include_router(intelligence_api.router)
    app.include_router(rewards_api.router)
    app.include_router(followups_api.router)
    app.include_router(reports_api.router)
    app.include_router(review_api.router)
    app.include_router(analytics_api.router)
    app.include_router(timeguard_api.router)
    app.include_router(safety_api.router)

    @app.get("/api/health", tags=["platform"])
    async def health() -> dict[str, str]:
        async with app.state.db.sessionmaker() as s:
            await s.execute(text("SELECT 1"))
        return {"status": "ok"}

    return app
