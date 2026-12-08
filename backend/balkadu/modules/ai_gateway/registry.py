"""Task registry and prompt rendering (AI_ARCHITECTURE §1.3, §1.4 step 1; PROMPTS.md).

Each task pins a prompt version, its templates, its output schema, a model route and its
limits. Templates live in `balkadu/prompts/` as `<task path>.<version>.system.j2` and
`.user.j2`. The registry is plain typed Python rather than the YAML sketched in PROMPTS.md,
so a wrong schema reference or route fails at import and in tests rather than at runtime.

Rules enforced here:
- learner text only ever enters a prompt through the `learner` filter, inside a
  <learner_input> block in the USER template; the system template never sees it;
- every template variable must be supplied (StrictUndefined);
- the hashes of templates and schema pin what ran (`ai.prompt_versions`)."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, meta
from pydantic import BaseModel

from balkadu.modules.ai_gateway.contracts import AgeBand, Message
from balkadu.modules.ai_gateway.schemas import (
    FollowupAnswer,
    JourneyStage1,
    JourneyStage2,
    ModerationResult,
    RubricJudgement,
    SkillMatches,
    TopicClassification,
    VerifierBatch,
)

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"
ALL_BANDS: frozenset[str] = frozenset({"5-8", "9-12", "13-17", "18+"})
# Under-13s get no AI free text in the MVP (D-012); tasks that take learner text use this.
TEEN_AND_ADULT: frozenset[str] = frozenset({"13-17", "18+"})

_TASK_RE = re.compile(r"^[a-z_]+(\.[a-z_]+)*$")
_VERSION_RE = re.compile(r"^v\d+(\.\d+)?$")


@dataclass(frozen=True)
class RouteEntry:
    """One model to try. `alias` is a tier (flash, flash_lite, ...) resolved from settings."""

    alias: str
    temperature: float
    max_output_tokens: int
    thinking_budget: int | None = 0


# Optional task-specific check after parsing (§1.4 step 6): returns a problem or None.
PostValidator = Callable[[BaseModel, Mapping[str, Any]], str | None]


@dataclass(frozen=True)
class TaskSpec:
    task: str
    version: str
    response_model: type[BaseModel]
    route: tuple[RouteEntry, ...]
    input_tokens_max: int
    timeout_s: float
    allowed_bands: frozenset[str] = ALL_BANDS
    cache_ttl_s: int | None = None  # deterministic tasks only
    interactive: bool = True  # interactive: 2 retries; batch: 5 (§1.4 step 8)
    post_validate: PostValidator | None = None
    learner_fields: frozenset[str] = field(default_factory=frozenset)

    @property
    def template_base(self) -> str:
        return f"{self.task.replace('.', '/')}.{self.version}"

    @property
    def max_retries(self) -> int:
        return 2 if self.interactive else 5


def _rubric_aligned(data: BaseModel, variables: Mapping[str, Any]) -> str | None:
    """explain.grade: one judgement per key idea, in order (LEARNING_INTELLIGENCE §6.3)."""
    assert isinstance(data, RubricJudgement)
    expected = len(variables["key_ideas"])
    if len(data.key_ideas_present) != expected:
        return f"key_ideas_present must have exactly {expected} values"
    return None


TASKS: tuple[TaskSpec, ...] = (
    TaskSpec(
        task="topic.classify",
        version="v1",
        response_model=TopicClassification,
        route=(RouteEntry("flash_lite", temperature=0.0, max_output_tokens=300),),
        input_tokens_max=1200,  # §13.1: ~400 expected; the system prompt is most of it
        timeout_s=5,
        allowed_bands=TEEN_AND_ADULT,
        cache_ttl_s=7 * 86400,
        learner_fields=frozenset({"topic"}),
    ),
    # Journey generation for 13+ and adults only (D-012). Budgets per §13.1, with room for the
    # system prompt; timeouts sized for the full validated journey target of 20s (NFR-03).
    TaskSpec(
        task="journey.outline_understand",
        version="v1",
        response_model=JourneyStage1,
        route=(RouteEntry("flash", temperature=0.4, max_output_tokens=2500),),
        input_tokens_max=3000,
        timeout_s=25,
        allowed_bands=TEEN_AND_ADULT,
        learner_fields=frozenset({"topic"}),
    ),
    TaskSpec(
        task="journey.visualise_practise",
        version="v1",
        response_model=JourneyStage2,
        route=(RouteEntry("flash", temperature=0.4, max_output_tokens=3500),),
        input_tokens_max=5000,
        timeout_s=30,
        allowed_bands=TEEN_AND_ADULT,
        learner_fields=frozenset({"stage1"}),
    ),
    # Verifier ≠ generator (§5.3): a different prompt framed as "solve", no access to the keys.
    # [A] A different model tier where evals show it agrees well enough.
    TaskSpec(
        task="item.verify",
        version="v1",
        response_model=VerifierBatch,
        route=(RouteEntry("flash", temperature=0.0, max_output_tokens=1500),),
        input_tokens_max=4000,
        timeout_s=20,
        allowed_bands=TEEN_AND_ADULT,
        learner_fields=frozenset({"items"}),
    ),
    TaskSpec(
        task="safety.moderate_output",
        version="v1",
        response_model=ModerationResult,
        route=(RouteEntry("flash_lite", temperature=0.0, max_output_tokens=400),),
        input_tokens_max=6000,
        timeout_s=10,
        allowed_bands=TEEN_AND_ADULT,
        learner_fields=frozenset({"content"}),
    ),
    # Tags a new lesson with a reviewed skill so its answers build mastery (FR-M4-02). Optional:
    # the lesson is kept when this fails.
    TaskSpec(
        task="graph.map_topic",
        version="v1",
        response_model=SkillMatches,
        route=(RouteEntry("flash_lite", temperature=0.0, max_output_tokens=300),),
        input_tokens_max=3000,
        timeout_s=8,
        allowed_bands=TEEN_AND_ADULT,
        learner_fields=frozenset({"lesson"}),
    ),
    # Explain-it-back grading (FR-M3-05), 13+ and adults only (D-012). Interactive: the
    # learner waits for the feedback. Not cached: each answer is different.
    TaskSpec(
        task="explain.grade",
        version="v2",  # v2: adds the self-harm flag
        response_model=RubricJudgement,
        route=(RouteEntry("flash_lite", temperature=0.0, max_output_tokens=500),),
        input_tokens_max=1500,
        timeout_s=8,
        allowed_bands=TEEN_AND_ADULT,
        post_validate=_rubric_aligned,
        learner_fields=frozenset({"answer"}),
    ),
    # Follow-up questions and "explain another way" (FR-M2-09…11), 13+ and adults only (D-012).
    # Grounded in the lesson's own text; not cached: each question is different.
    TaskSpec(
        task="tutor.followup",
        version="v1",
        response_model=FollowupAnswer,
        route=(RouteEntry("flash", temperature=0.3, max_output_tokens=700),),
        input_tokens_max=3500,
        timeout_s=12,
        allowed_bands=TEEN_AND_ADULT,
        learner_fields=frozenset({"question"}),
    ),
)


def escape_learner_text(value: object) -> str:
    """Learner text must not be able to close or open tags in the prompt (§11.6)."""
    text = str(value)
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


@dataclass(frozen=True)
class RenderedPrompt:
    system: str
    messages: list[Message]


class PromptRegistry:
    def __init__(self, tasks: tuple[TaskSpec, ...] = TASKS, prompts_dir: Path = PROMPTS_DIR) -> None:
        self._env = Environment(
            loader=FileSystemLoader(str(prompts_dir)),
            undefined=StrictUndefined,
            autoescape=False,  # noqa: S701 - prompts are not HTML; learner text uses the `learner` filter
            keep_trailing_newline=False,
        )
        self._env.filters["learner"] = escape_learner_text
        self._prompts_dir = prompts_dir
        self._tasks = {t.task: t for t in tasks}
        if len(self._tasks) != len(tasks):
            raise ValueError("duplicate task in registry")
        for spec in tasks:
            self._check(spec)

    def _source(self, name: str) -> str:
        return (self._prompts_dir / name).read_text(encoding="utf-8")

    def _check(self, spec: TaskSpec) -> None:
        """Fail at startup, not on a learner's request."""
        if not _TASK_RE.match(spec.task) or not _VERSION_RE.match(spec.version):
            raise ValueError(f"bad task name or version: {spec.task} {spec.version}")
        if not spec.route:
            raise ValueError(f"{spec.task}: empty route")
        if not spec.allowed_bands or not spec.allowed_bands <= ALL_BANDS:
            raise ValueError(f"{spec.task}: bad allowed_bands")
        system_src = self._source(f"{spec.template_base}.system.j2")
        user_src = self._source(f"{spec.template_base}.user.j2")
        system_vars = meta.find_undeclared_variables(self._env.parse(system_src))
        leaked = system_vars & spec.learner_fields
        if leaked:
            raise ValueError(f"{spec.task}: learner fields {sorted(leaked)} used in the system prompt")
        for name in spec.learner_fields:
            if not re.search(r"\{\{\s*" + re.escape(name) + r"\s*\|\s*learner\s*\}\}", user_src):
                raise ValueError(f"{spec.task}: learner field {name!r} must be rendered as {{{{ {name} | learner }}}}")
        if "<learner_input>" not in user_src and spec.learner_fields:
            raise ValueError(f"{spec.task}: learner text must sit inside <learner_input>")

    def get(self, task: str) -> TaskSpec:
        try:
            return self._tasks[task]
        except KeyError:
            raise KeyError(f"unknown AI task {task!r}") from None

    @property
    def tasks(self) -> list[TaskSpec]:
        return list(self._tasks.values())

    def render(self, task: str, variables: Mapping[str, Any]) -> RenderedPrompt:
        spec = self.get(task)
        system_vars = {k: v for k, v in variables.items() if k not in spec.learner_fields}
        system = self._env.get_template(f"{spec.template_base}.system.j2").render(**system_vars).strip()
        user = self._env.get_template(f"{spec.template_base}.user.j2").render(**variables).strip()
        return RenderedPrompt(system=system, messages=[Message(role="user", content=user)])

    def template_sha256(self, task: str) -> bytes:
        spec = self.get(task)
        h = hashlib.sha256()
        for part in ("system", "user"):
            h.update(self._source(f"{spec.template_base}.{part}.j2").encode("utf-8"))
        return h.digest()

    def schema_sha256(self, task: str) -> bytes:
        schema = self.get(task).response_model.model_json_schema()
        return hashlib.sha256(json.dumps(schema, sort_keys=True).encode("utf-8")).digest()


def band_allowed(spec: TaskSpec, band: AgeBand | None) -> bool:
    """Calls without a band are system or batch work on behalf of no learner."""
    return band is None or band in spec.allowed_bands
