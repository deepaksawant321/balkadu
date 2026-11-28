"""FakeProvider (AI_ARCHITECTURE §2.3): deterministic answers for tests and local development,
with no network and no cost. Tests script it per task; unscripted tasks get a valid default."""

from __future__ import annotations

import json
from collections import defaultdict, deque
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from balkadu.modules.ai_gateway.contracts import ProviderRequest, RawGeneration

# A scripted step: a model instance or dict (returned as JSON), a raw string (returned as-is,
# e.g. broken JSON), an exception (raised), or a callable building any of those per request.
Step = BaseModel | dict[str, Any] | str | Exception | Callable[[ProviderRequest], Any]


def _default_topic_classification(req: ProviderRequest) -> dict[str, Any]:
    text = req.messages[-1].content
    topic = text.split("<learner_input>", 1)[-1].split("</learner_input>", 1)[0].strip()[:120] or "general"
    return {
        "normalized_topic": topic,
        "subject_code": "general",
        "is_ambiguous": False,
        "clarification_options": [],
        "is_too_broad": False,
        "narrower_suggestions": [],
        "safety_category": "safe",
        "homework_copy_intent": False,
        "curriculum_hint": None,
        "confidence": 0.9,
    }


DEFAULTS: dict[str, Callable[[ProviderRequest], dict[str, Any]]] = {
    "topic.classify": _default_topic_classification,
}


def _tokens(text: str) -> int:
    return max(1, len(text) // 4)


class FakeProvider:
    name = "fake"

    def __init__(self) -> None:
        self._script: dict[str, deque[Step]] = defaultdict(deque)
        self.requests: list[ProviderRequest] = []

    def script(self, task: str, *steps: Step) -> FakeProvider:
        """Queue answers for `task`, used one per call in order; then defaults apply."""
        self._script[task].extend(steps)
        return self

    async def generate(self, req: ProviderRequest) -> RawGeneration:
        self.requests.append(req)
        queue = self._script.get(req.task)
        step: Any
        if queue:
            step = queue.popleft()
        elif req.task in DEFAULTS:
            step = DEFAULTS[req.task]
        else:
            raise LookupError(f"FakeProvider has no answer for task {req.task!r}")
        if callable(step) and not isinstance(step, BaseModel):
            step = step(req)
        if isinstance(step, Exception):
            raise step
        if isinstance(step, BaseModel):
            text = step.model_dump_json()
        elif isinstance(step, dict):
            text = json.dumps(step)
        else:
            text = str(step)
        prompt = req.system + "".join(m.content for m in req.messages)
        return RawGeneration(text=text, tokens_input=_tokens(prompt), tokens_output=_tokens(text), finish_reason="STOP")
