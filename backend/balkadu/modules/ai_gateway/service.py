"""Public interface of the AI gateway module: other modules import from here only."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from balkadu.modules.ai_gateway.contracts import (
    AIConfigError,
    AIError,
    BudgetDenied,
    CallMetadata,
    InputTooLong,
    LLMProvider,
    PolicyDenied,
    ProviderUnavailable,
    SafetyBlocked,
    SchemaFailure,
    StructuredResult,
)
from balkadu.modules.ai_gateway.gateway import AIGateway, sync_prompt_versions
from balkadu.modules.ai_gateway.providers.fake import FakeProvider
from balkadu.platform.config import Settings
from balkadu.platform.kv import KeyValueStore


def build_provider(settings: Settings) -> LLMProvider:
    if settings.ai_provider == "fake":
        return FakeProvider()
    from balkadu.modules.ai_gateway.providers.gemini import build_gemini_provider  # SDK only when used

    return build_gemini_provider(
        vertex=settings.ai_provider == "vertex_gemini",
        project=settings.gcp_project,
        location=settings.gcp_location,
        api_key=settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else None,
        timeout_s=30.0 * settings.ai_timeout_scale,
    )


def build_gateway(settings: Settings, kv: KeyValueStore, provider: LLMProvider | None = None) -> AIGateway:
    return AIGateway(
        provider=provider or build_provider(settings),
        models=settings.ai_models,
        kv=kv,
        timeout_scale=settings.ai_timeout_scale,
    )


def get_ai_gateway(request: Request) -> AIGateway:
    return request.app.state.ai_gateway


AIGatewayDep = Annotated[AIGateway, Depends(get_ai_gateway)]

__all__ = [
    "AIConfigError",
    "AIError",
    "AIGateway",
    "AIGatewayDep",
    "BudgetDenied",
    "CallMetadata",
    "FakeProvider",
    "InputTooLong",
    "PolicyDenied",
    "ProviderUnavailable",
    "SafetyBlocked",
    "SchemaFailure",
    "StructuredResult",
    "build_gateway",
    "build_provider",
    "sync_prompt_versions",
]
