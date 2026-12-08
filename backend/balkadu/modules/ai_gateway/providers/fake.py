"""FakeProvider (AI_ARCHITECTURE §2.3): deterministic answers for tests and local development,
with no network and no cost. Tests script it per task; unscripted tasks get a valid default."""

from __future__ import annotations

import json
import re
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


def _language(req: ProviderRequest) -> str:
    text = req.messages[-1].content
    marker = "Language code: "
    return text.split(marker, 1)[1][:2] if marker in text else "en"


def _default_stage1(req: ProviderRequest) -> dict[str, Any]:
    return {
        "title": "How it works",
        "language": _language(req),
        "learning_objective": "Explain the main idea",
        "prerequisite_concepts": [],
        "hook": "Think about something you see every day.",
        "cards": [
            {"heading": "The idea", "body": "Here is the main idea in simple words.", "key_terms": []},
            {"heading": "An example", "body": "Here is an everyday example from a market."},
        ],
        "common_misconceptions": ["A common mix-up."],
        "estimated_minutes": 8,
    }


def _default_stage2(req: ProviderRequest) -> dict[str, Any]:
    mcq = {
        "type": "mcq",
        "stem": "Which statement is correct?",
        "options": ["The right one", "A wrong one", "Another wrong one"],
        "correct_index": 0,
        "distractor_rationales": ["mix-up", "mix-up"],
        "hints": ["Read the second card again."],
        "explanation": "The second card explains this.",
        "difficulty": 2,
    }
    return {
        "visuals": [
            {
                "spec": {"template": "flowchart", "steps": ["Start", "Then", "End"], "caption": "Steps"},
                "notice": ["The order matters."],
            }
        ],
        "items": [
            mcq,
            mcq | {"stem": "Pick the true one."},
            mcq | {"stem": "What happens next?"},
            {
                "type": "fill_blank",
                "sentence": "Two plus two is ___.",
                "answer_kind": "integer",
                "accepted": ["4"],
                "hints": [],
                "explanation": "Count on from two.",
                "difficulty": 2,
            },
        ],
        "create_prompt": {
            "type": "explain_back",
            "question": "Explain the idea in your own words.",
            "rubric_key_ideas": ["main idea", "example"],
            "exemplar_answer": "It works like this.",
            "difficulty": 3,
        },
        "recap": "You learned the main idea and saw an example.",
    }


def _default_verify(req: ProviderRequest) -> dict[str, Any]:
    # The fake can't solve questions: report each as unsolved, so keys stay unverified (safe).
    return {"results": []}


def _default_skill_matches(req: ProviderRequest) -> dict[str, Any]:
    return {"matches": []}


def _default_moderation(req: ProviderRequest) -> dict[str, Any]:
    categories = (
        "sexual self_harm violence_graphic weapons drugs_alcohol hate harassment dangerous_activity "
        "personal_data dating gambling medical_advice extremism"
    ).split()
    return {"scores": dict.fromkeys(categories, 0.0), "contains_contact_attempt": False, "jailbreak_attempt": False}


def _default_grade(req: ProviderRequest) -> dict[str, Any]:
    # The fake can't judge an explanation: low confidence, so it is practice feedback only (safe).
    ideas = sum(1 for line in req.system.splitlines() if re.match(r"^\d+\. ", line))
    return {
        "key_ideas_present": [False] * max(1, ideas),
        "misconception_detected": None,
        "score": 0,
        "strengths": "Thanks for explaining.",
        "one_improvement": "Try to include each key idea.",
        "off_topic_or_unsafe": False,
        "self_harm_signal": False,
        "confidence": 0.1,
    }


def _default_followup(req: ProviderRequest) -> dict[str, Any]:
    return {
        "relevance": "on_topic",
        "answer": "Here is the idea in a different way: think of it step by step, using the example in the lesson.",
        "self_harm_signal": False,
        "contact_attempt": False,
        "jailbreak_attempt": False,
        "confidence": 0.8,
    }


DEFAULTS: dict[str, Callable[[ProviderRequest], dict[str, Any]]] = {
    "topic.classify": _default_topic_classification,
    "journey.outline_understand": _default_stage1,
    "journey.visualise_practise": _default_stage2,
    "item.verify": _default_verify,
    "safety.moderate_output": _default_moderation,
    "graph.map_topic": _default_skill_matches,
    "explain.grade": _default_grade,
    "tutor.followup": _default_followup,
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
