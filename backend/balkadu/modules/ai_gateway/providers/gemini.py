"""Gemini adapter (AI_ARCHITECTURE §2) over the google-genai SDK.

Production uses Vertex AI with the Cloud Run service account (no API keys, enterprise
no-training terms, an India region where available). The Gemini API with a key exists for
local development only; production refuses it (config guard).

The adapter only maps a request to the SDK and the answer back to text plus token counts.
Parsing, repair, retries and costs are the gateway's job."""

from __future__ import annotations

import copy
from typing import Any

import httpx
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from balkadu.modules.ai_gateway.contracts import ProviderError, ProviderRequest, RawGeneration, SafetyBlocked

_HARMS = (
    types.HarmCategory.HARM_CATEGORY_HARASSMENT,
    types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
    types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
    types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
)
# §2.2: provider filters are the second line of defence (our moderation is the first).
_THRESHOLD_BY_TIER = {
    "T1": types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
    "T2": types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
    "T3": types.HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
    "T4": types.HarmBlockThreshold.BLOCK_ONLY_HIGH,
}
_BLOCKED_FINISH = {
    types.FinishReason.SAFETY,
    types.FinishReason.PROHIBITED_CONTENT,
    types.FinishReason.BLOCKLIST,
    types.FinishReason.SPII,
    types.FinishReason.RECITATION,
}
# Keys Gemini's JSON-schema support doesn't need or may reject; Pydantic re-validates anyway.
_DROP_KEYS = {"title", "default", "examples", "additionalProperties"}
# Size limits make Gemini reject a large schema ("too many states for serving"), so they are told
# to the model in words instead; Pydantic still enforces them on the answer.
_LIMITS = {
    "minLength": "At least {} characters.",
    "maxLength": "At most {} characters.",
    "minItems": "At least {} entries.",
    "maxItems": "At most {} entries.",
}
_DROP_KEYS |= {*_LIMITS, "pattern"}


def safety_settings(tier: str) -> list[types.SafetySetting]:
    threshold = _THRESHOLD_BY_TIER.get(tier, types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE)
    return [types.SafetySetting(category=c, threshold=threshold) for c in _HARMS]


def to_gemini_schema(model: type[BaseModel]) -> dict[str, Any]:
    """Pydantic JSON schema → the flat subset Gemini handles: $refs inlined (no recursion in our
    schemas), titles/defaults dropped, `anyOf [X, null]` turned into a nullable X."""
    schema = model.model_json_schema()
    defs = schema.pop("$defs", {})

    def walk(node: Any) -> Any:
        if isinstance(node, list):
            return [walk(n) for n in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            return walk(copy.deepcopy(defs[node["$ref"].rsplit("/", 1)[-1]]))
        if "anyOf" in node:
            options = [o for o in node["anyOf"] if o != {"type": "null"}]
            if len(options) == 1 and len(options) < len(node["anyOf"]):
                merged = {**walk(options[0]), "nullable": True}
                merged.update({k: walk(v) for k, v in node.items() if k not in ("anyOf", *_DROP_KEYS)})
                return merged
        # Under `properties` the keys are field names (a lesson has a `title`), not schema keywords.
        out = {
            k: {name: walk(sub) for name, sub in v.items()} if k == "properties" else walk(v)
            for k, v in node.items()
            if k not in _DROP_KEYS
        }
        if said := [words.format(node[k]) for k, words in _LIMITS.items() if k in node]:
            out["description"] = " ".join([*([out["description"]] if "description" in out else []), *said])
        return out

    return walk(schema)


def thinking_config(model: str, budget: int | None) -> types.ThinkingConfig | None:
    """Gemini 2.x takes a token budget. Gemini 3 rejects "0 = off" and takes a level instead:
    minimal on Flash-Lite, low on the others, which have no minimal."""
    if budget is None:
        return None
    if budget == 0 and model.startswith("gemini-3"):
        level = types.ThinkingLevel.MINIMAL if "flash-lite" in model else types.ThinkingLevel.LOW
        return types.ThinkingConfig(thinking_level=level)
    return types.ThinkingConfig(thinking_budget=budget)


def _transient(code: int | None) -> bool:
    return code is None or code == 429 or code >= 500


class GeminiProvider:
    def __init__(self, client: Any, *, name: str) -> None:
        self.client = client
        self.name = name

    async def generate(self, req: ProviderRequest) -> RawGeneration:
        config = types.GenerateContentConfig(
            system_instruction=req.system,
            temperature=req.model.temperature,
            max_output_tokens=req.model.max_output_tokens,
            response_mime_type="application/json",
            response_json_schema=to_gemini_schema(req.response_model),
            safety_settings=safety_settings(req.safety_tier),
            thinking_config=thinking_config(req.model.model, req.model.thinking_budget),
        )
        contents = [types.Content(role=m.role, parts=[types.Part(text=m.content)]) for m in req.messages]
        try:
            resp = await self.client.aio.models.generate_content(
                model=req.model.model, contents=contents, config=config
            )
        except errors.APIError as exc:
            raise ProviderError(f"gemini {exc.code}", transient=_transient(exc.code), code=exc.code) from exc
        except (httpx.TransportError, ConnectionError) as exc:
            raise ProviderError("gemini network error", transient=True) from exc

        if resp.prompt_feedback is not None and resp.prompt_feedback.block_reason is not None:
            raise SafetyBlocked(f"prompt:{resp.prompt_feedback.block_reason}")
        candidate = resp.candidates[0] if resp.candidates else None
        finish = candidate.finish_reason if candidate else None
        if finish in _BLOCKED_FINISH:
            raise SafetyBlocked(f"finish:{finish}")
        usage = resp.usage_metadata
        tokens_in = (usage.prompt_token_count or 0) if usage else 0
        tokens_out = ((usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)) if usage else 0
        tokens_cached = (usage.cached_content_token_count or 0) if usage else 0
        # A MAX_TOKENS finish leaves truncated JSON, which fails validation and takes the repair path.
        return RawGeneration(
            text=resp.text or "",
            tokens_input=tokens_in,
            tokens_output=tokens_out,
            tokens_cached=tokens_cached,
            finish_reason=str(finish) if finish is not None else None,
        )


def build_gemini_provider(
    *, vertex: bool, project: str | None, location: str, api_key: str | None, timeout_s: float = 30.0
) -> GeminiProvider:
    http = types.HttpOptions(timeout=int(timeout_s * 1000))
    if vertex:
        client = genai.Client(vertexai=True, project=project, location=location, http_options=http)
        return GeminiProvider(client, name="vertex_gemini")
    client = genai.Client(api_key=api_key, http_options=http)
    return GeminiProvider(client, name="gemini_api")
