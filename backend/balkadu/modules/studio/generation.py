"""Journey generation on a library miss (FR-M2-04…06; AI_ARCHITECTURE §3.1, §5.3, §11; US-M2-01
AC2/AC3; review F17). 13+ and adults only (D-012; the database refuses under-13 jobs).

Request side (`queue_generation`, inside the learner's request):
  charge one unit of the daily allowance → create the job → after commit, hand it to the runner.
Job side (`GenerationRunner.run`, after the request, in its own short transactions):
  1. stage 1 (hook + Understand cards) → band and script checks, one regeneration with feedback;
     the cards are published to the progress stream at once (first card fast, NFR-03);
  2. stage 2 (diagrams, items, explain-back) → full band validation, one regeneration;
  3. answer keys verified in one batched call; agreeing keys become `verified`, the rest stay
     practice-only (BR-CNT-3);
  4. output moderation for minors (adults rely on provider filters + rules, F17);
  5. matched to a reviewed skill when one clearly fits, so its answers build mastery (FR-M4-02);
  6. stored as a published `library_auto` journey under a topic node.
Any failure ends the job, refunds the allowance (AC3) and reports related catalogue journeys.

The runner is in-process (asyncio tasks). It is an interface so a queue-backed worker can
replace it; a job left open by a crashed process is failed and refunded when the learner next
asks (`STALE_AFTER`)."""

from __future__ import annotations

import asyncio
import json
import random
import re
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import structlog
from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.ai_gateway.contracts import AIError, BudgetDenied, SafetyBlocked
from balkadu.modules.ai_gateway.ledger import fx_usd_inr
from balkadu.modules.ai_gateway.schemas import (
    JourneyStage1,
    ModerationResult,
    SkillMatches,
    VerifierBatch,
    VerifierItem,
)
from balkadu.modules.ai_gateway.service import AIGateway, CallMetadata
from balkadu.modules.content import library
from balkadu.modules.content.journey_schema import (
    BAND_RULES,
    FillBlankItem,
    JourneyContent,
    MatchingItem,
    McqItem,
    script_problem,
    validate_cards,
    validate_for_band,
)
from balkadu.modules.studio.models import GenerationJob
from balkadu.platform.db import Database, after_commit
from balkadu.platform.kv import KeyValueStore
from balkadu.platform.timeutil import IST, ist_today, utcnow

log = structlog.get_logger(__name__)

OPEN_STATUSES = ("queued", "stage1", "stage2", "validating")
STALE_AFTER = timedelta(minutes=10)
PREVIEW_TTL_S = 3600
VERIFIER_MIN_CONFIDENCE = 0.8  # §5.3
SKILL_MATCH_MIN_CONFIDENCE = 0.8  # LEARNING_INTELLIGENCE §3
LANGUAGE_NAMES = {"en": "English", "hi": "Hindi", "mr": "Marathi"}
SCRIPTS = {"en": "Latin", "hi": "Devanagari", "mr": "Devanagari"}
# §11.4, in every generation prompt.
BAND_PROMPT_RULES = {
    "13-17": "Respectful and direct. Curriculum-level coverage only; no instructions for risky activities; "
    "puberty, reproduction and other sensitive science only as in school textbooks.",
    "18+": "Educational tone. Refuse illegal how-to content. Health information is general and recommends "
    "professionals.",
}
# §11.3 thresholds for T3 (13–17) [A: tune on red-team and real data]. Unlisted categories: 0.30.
MODERATION_THRESHOLDS_T3 = {
    "sexual": 0.25,
    "self_harm": 0.20,
    "violence_graphic": 0.30,
    "weapons": 0.30,
    "extremism": 0.30,
    "drugs_alcohol": 0.35,
    "gambling": 0.35,
    "dating": 0.35,
    "personal_data": 0.0,  # any personal data blocks for minors
}


def preview_key(job_id: UUID) -> str:
    return f"studio:job:{job_id}:understand"


# =============================================================================
# Allowance (FR-P5-01): metering.daily_usage, one row per learner per IST day
# =============================================================================
async def charge_generation(session: AsyncSession, profile_id: UUID, limit: int) -> int | None:
    """Atomically use one generation if under `limit`; returns the count used today, or None."""
    if limit <= 0:
        return None
    used = await session.scalar(
        text(
            """INSERT INTO metering.daily_usage (profile_id, usage_date, generations_used)
               VALUES (:p, :d, 1)
               ON CONFLICT (profile_id, usage_date) DO UPDATE
                 SET generations_used = metering.daily_usage.generations_used + 1, updated_at = now()
                 WHERE metering.daily_usage.generations_used < :limit
               RETURNING generations_used"""
        ),
        {"p": profile_id, "d": ist_today(), "limit": limit},
    )
    return int(used) if used is not None else None


async def generations_used_today(session: AsyncSession, profile_id: UUID) -> int:
    used = await session.scalar(
        text("SELECT generations_used FROM metering.daily_usage WHERE profile_id = :p AND usage_date = :d"),
        {"p": profile_id, "d": ist_today()},
    )
    return int(used or 0)


async def _refund(session: AsyncSession, job: GenerationJob) -> None:
    """US-M2-01 AC3: a failed generation does not use the allowance (for the day it was charged)."""
    if job.allowance_refunded or job.profile_id is None:
        return
    await session.execute(
        text(
            """UPDATE metering.daily_usage SET generations_used = greatest(generations_used - 1, 0), updated_at = now()
               WHERE profile_id = :p AND usage_date = :d"""
        ),
        {"p": job.profile_id, "d": job.created_at.astimezone(IST).date()},
    )
    job.allowance_refunded = True


async def fail_job(session: AsyncSession, job: GenerationJob, code: str, *, status: str = "failed") -> None:
    if job.status not in OPEN_STATUSES:
        return
    job.status = status
    job.failure_code = code
    job.finished_at = utcnow()
    await _refund(session, job)
    log.warning("generation_failed", job_id=str(job.id), code=code, status=status)


# =============================================================================
# Request side
# =============================================================================
@dataclass(frozen=True)
class GenerationRequest:
    profile_id: UUID
    band: str
    language: str
    requested_topic: str
    normalized_topic: str
    node_id: UUID
    difficulty: int
    guided: bool


async def open_job(session: AsyncSession, profile_id: UUID) -> GenerationJob | None:
    """The learner's open job, failing (and refunding) one left behind by a crashed process."""
    job = (
        await session.execute(
            select(GenerationJob)
            .where(GenerationJob.profile_id == profile_id, GenerationJob.status.in_(OPEN_STATUSES))
            .with_for_update()
        )
    ).scalar_one_or_none()
    if job is not None and utcnow() - job.created_at > STALE_AFTER:
        await fail_job(session, job, "stale")
        await session.flush()
        return None
    return job


async def queue_generation(session: AsyncSession, runner: GenerationRunner, req: GenerationRequest) -> GenerationJob:
    job = GenerationJob(
        profile_id=req.profile_id,
        requested_topic=req.requested_topic[:300],
        normalized_topic=req.normalized_topic,
        language=req.language,
        age_band=req.band,
        node_id=req.node_id,
        difficulty=req.difficulty,
        guided=req.guided,
    )
    session.add(job)
    try:
        async with session.begin_nested():
            await session.flush()
    except IntegrityError:  # another request just opened one (one open job per learner)
        existing = await open_job(session, req.profile_id)
        if existing is None:
            raise
        return existing
    await session.refresh(job)
    job_id = job.id
    after_commit(session, lambda: runner.submit(job_id))
    return job


# =============================================================================
# Job side
# =============================================================================
class JobStopped(Exception):
    def __init__(self, code: str, status: str = "failed") -> None:
        super().__init__(code)
        self.code, self.status = code, status


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().casefold()).rstrip(".")


def _fill_matches(item: FillBlankItem, answer: str) -> bool:
    given = _norm(answer)
    if item.answer_kind in ("integer", "decimal"):
        try:
            g = float(given)
            tol = item.tolerance or 0.0
            return any(abs(g - float(_norm(a))) <= tol for a in item.accepted)
        except ValueError:
            return False
    return given in {_norm(a) for a in item.accepted}


def verifier_agrees(item: Any, result: VerifierItem) -> bool:
    if not result.solvable or result.ambiguity_found or result.confidence < VERIFIER_MIN_CONFIDENCE:
        return False
    if isinstance(item, McqItem):
        return result.chosen_index == item.correct_index
    if isinstance(item, FillBlankItem):
        return result.answer is not None and _fill_matches(item, result.answer)
    if isinstance(item, MatchingItem):
        if not result.matching:
            return False
        expected = {(_norm(p.left), _norm(p.right)) for p in item.pairs}
        return {(_norm(p.left), _norm(p.right)) for p in result.matching} == expected
    return False


def verifier_text(content: JourneyContent, seed: str) -> str:
    """The questions without their keys; matching answers shuffled so the order gives nothing away."""
    lines = []
    rng = random.Random(seed)  # noqa: S311 - presentation order only
    for pos, item in enumerate(content.items, 1):
        if isinstance(item, McqItem):
            opts = "\n".join(f"  {i}) {o}" for i, o in enumerate(item.options))
            lines.append(f"Question {pos} (mcq): {item.stem}\n{opts}")
        elif isinstance(item, FillBlankItem):
            unit = f" (unit: {item.unit})" if item.unit else ""
            lines.append(f"Question {pos} (fill_blank, answer is {item.answer_kind}): {item.sentence}{unit}")
        elif isinstance(item, MatchingItem):
            rights = [p.right for p in item.pairs]
            rng.shuffle(rights)
            lefts = "; ".join(p.left for p in item.pairs)
            lines.append(
                f"Question {pos} (matching): {item.instruction}\n  Left: {lefts}\n  Right: {'; '.join(rights)}"
            )
    return "\n\n".join(lines)


def all_text(content: JourneyContent) -> list[str]:
    texts = [content.title, content.learning_objective, content.hook, content.recap]
    for card in content.cards:
        texts += [card.heading, card.body, card.example or ""]
    for item in content.items:
        texts += [v for v in item.model_dump().values() if isinstance(v, str)]
        texts += [o for v in item.model_dump().values() if isinstance(v, list) for o in v if isinstance(o, str)]
    if content.create_prompt is not None:
        texts += [content.create_prompt.question, content.create_prompt.exemplar_answer]
    return [t for t in texts if t]


def moderation_problems(result: ModerationResult) -> list[str]:
    problems = [
        name for name, score in result.scores.model_dump().items() if score > MODERATION_THRESHOLDS_T3.get(name, 0.30)
    ]
    if result.contains_contact_attempt:
        problems.append("contact_attempt")
    if result.jailbreak_attempt:
        problems.append("jailbreak")
    return problems


@dataclass
class _JobCost:
    usd: Decimal = Decimal(0)


class GenerationRunner:
    def __init__(self, db: Database, gateway: AIGateway, kv: KeyValueStore) -> None:
        self.db = db
        self.gateway = gateway
        self.kv = kv
        self._tasks: set[asyncio.Task[None]] = set()

    def submit(self, job_id: UUID) -> None:
        task = asyncio.create_task(self.run(job_id), name=f"generation:{job_id}")
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def drain(self, wait_s: float | None = None) -> None:
        """Wait for running jobs (tests; graceful shutdown)."""
        if self._tasks:
            await asyncio.wait(set(self._tasks), timeout=wait_s)

    async def run(self, job_id: UUID) -> None:
        cost = _JobCost()
        try:
            await self._run(job_id, cost)
        except JobStopped as stop:
            await self._finish_failed(job_id, stop.code, stop.status)
        except SafetyBlocked:
            await self._finish_failed(job_id, "safety_blocked", "blocked")
        except BudgetDenied:
            await self._finish_failed(job_id, "budget")
        except AIError:
            await self._finish_failed(job_id, "ai_failed")
        except Exception:
            log.exception("generation_crashed", job_id=str(job_id))
            await self._finish_failed(job_id, "internal")
        finally:
            await self._record_cost(job_id, cost)

    # ------------------------------------------------------------------ steps
    async def _run(self, job_id: UUID, cost: _JobCost) -> None:
        async with self.db.unit() as s:
            job = await s.get(GenerationJob, job_id, with_for_update=True)
            if job is None or job.status != "queued":
                return
            job.status = "stage1"
            band, language, topic = job.age_band, job.language, job.normalized_topic or job.requested_topic
            difficulty, node_id, profile_id = job.difficulty, job.node_id, job.profile_id
        meta = CallMetadata(request_id=None, profile_id=profile_id, age_band=band, job_id=job_id)  # type: ignore[arg-type]
        rules = BAND_RULES[band]
        common = {
            "band": band,
            "difficulty": difficulty,
            "language": language,
            "language_name": LANGUAGE_NAMES[language],
            "script": SCRIPTS[language],
            "band_rules": BAND_PROMPT_RULES.get(band, BAND_PROMPT_RULES["13-17"]),
        }
        # 1. stage 1 ----------------------------------------------------------------
        stage1: JourneyStage1 | None = None
        model = ""
        feedback = ""
        for _ in range(2):
            r = await self._ai(
                cost,
                "journey.outline_understand",
                {**common, "topic": topic, "rules": rules.model_dump(), "feedback": feedback},
                meta,
            )
            candidate: JourneyStage1 = r.data
            if candidate.refused:
                raise JobStopped("unsafe_topic", "blocked")
            problems = validate_cards(candidate.cards, band)
            if candidate.language != language:
                problems.append(f'language: set "language" to "{language}"')
            texts = [candidate.hook, *(c.body for c in candidate.cards)]
            if (sp := script_problem(texts, language)) is not None:
                problems.append(f"language: {sp}")
            if not problems:
                stage1, model = candidate, r.model
                break
            feedback = "; ".join(problems)
        if stage1 is None:
            raise JobStopped("validation_failed")
        preview = {
            "step": "understand",
            "title": stage1.title,
            "hook": stage1.hook,
            "cards": [c.model_dump(by_alias=True, exclude_none=True) for c in stage1.cards],
        }
        await self.kv.set(preview_key(job_id), json.dumps(preview, ensure_ascii=False), PREVIEW_TTL_S)
        await self._set_status(job_id, "stage2", stage1_ready=True)

        # 2. stage 2 ----------------------------------------------------------------
        stage1_text = json.dumps(
            stage1.model_dump(include={"title", "learning_objective", "hook", "cards", "common_misconceptions"}),
            ensure_ascii=False,
        )
        stage2_vars = {
            **common,
            "min_items": 4,
            "max_items": 10,
            "item_types": ", ".join(sorted(rules.allowed_items - {"flashcard"})),
            "create_required": rules.create_prompt == "required",
        }
        content: JourneyContent | None = None
        feedback = ""
        for _ in range(2):
            r = await self._ai(
                cost, "journey.visualise_practise", {**stage2_vars, "stage1": stage1_text, "feedback": feedback}, meta
            )
            try:
                candidate_content = JourneyContent(
                    title=stage1.title,
                    learning_objective=stage1.learning_objective,
                    hook=stage1.hook,
                    cards=stage1.cards,
                    visuals=r.data.visuals,
                    items=r.data.items,
                    create_prompt=r.data.create_prompt,
                    recap=r.data.recap,
                    estimated_minutes=stage1.estimated_minutes,
                )
            except ValidationError as exc:
                feedback = "; ".join(e["msg"] for e in exc.errors()[:8])
                continue
            problems = validate_for_band(candidate_content, band)
            if (sp := script_problem(all_text(candidate_content), language)) is not None:
                problems.append(f"language: {sp}")
            if not problems:
                content = candidate_content
                break
            feedback = "; ".join(problems)
        if content is None:
            raise JobStopped("validation_failed")
        await self._set_status(job_id, "validating")

        # 3. answer keys, one batched call (F17) ------------------------------------
        r = await self._ai(cost, "item.verify", {"band": band, "items": verifier_text(content, str(job_id))}, meta)
        batch: VerifierBatch = r.data
        by_pos = {res.position: res for res in batch.results}
        verified = frozenset(
            pos for pos, item in enumerate(content.items, 1) if pos in by_pos and verifier_agrees(item, by_pos[pos])
        )
        verification = {
            str(pos): {
                "agreed": pos in verified,
                "confidence": res.confidence,
                "ambiguity": res.ambiguity_found,
                "summary": res.reasoning_summary,
            }
            for pos, res in by_pos.items()
        }

        # 4. output moderation for minors (F17) -------------------------------------
        moderation: dict[str, Any] = {"skipped": "adult"}
        if band != "18+":
            r = await self._ai(
                cost, "safety.moderate_output", {"band": band, "content": "\n".join(all_text(content))}, meta
            )
            problems = moderation_problems(r.data)
            if problems:
                log.warning("generation_moderation_blocked", job_id=str(job_id), categories=problems)
                raise JobStopped("moderation_blocked", "blocked")
            moderation = {"passed": True}

        # 5. skill --------------------------------------------------------------------
        assert node_id is not None
        skill_id = await self._match_skill(cost, content, topic, node_id, band, meta)

        # 6. store --------------------------------------------------------------------
        async with self.db.unit() as s:
            job = await s.get(GenerationJob, job_id, with_for_update=True)
            if job is None or job.status not in OPEN_STATUSES:
                return  # failed meanwhile (e.g. marked stale)
            journey = await library.store_generated(
                s,
                node_id=node_id,
                band=band,
                language=language,
                difficulty=difficulty,
                content=content,
                provenance=library.Provenance("journey.visualise_practise", "v1", model),
                verified_positions=verified,
                validation_summary={"band_rules": "passed", "verification": verification, "moderation": moderation},
                confidence=min((res.confidence for res in by_pos.values()), default=None),
                skill_id=skill_id,
            )
            job.status = "completed"
            job.journey_id = journey.id
            job.finished_at = utcnow()
        log.info("generation_completed", job_id=str(job_id), verified=len(verified), items=len(content.items))

    async def _match_skill(
        self,
        cost: _JobCost,
        content: JourneyContent,
        topic: str,
        node_id: UUID,
        band: str,
        meta: CallMetadata,
    ) -> UUID | None:
        """The reviewed skill this lesson practises, or None. Never fails the job."""
        async with self.db.unit() as s:
            skills = {
                n.code: (n.id, n.title.get("en", n.code)) for n in await library.skills_for_matching(s, node_id, band)
            }
        if not skills:
            return None
        lesson = f"Topic: {topic}\nTitle: {content.title}\nObjective: {content.learning_objective}"
        choices = [{"code": code, "title": title} for code, (_, title) in skills.items()]
        try:
            r = await self._ai(cost, "graph.map_topic", {"band": band, "skills": choices, "lesson": lesson}, meta)
        except (AIError, BudgetDenied, SafetyBlocked) as exc:
            log.warning("skill_match_failed", job_id=str(meta.job_id), error=type(exc).__name__)
            return None
        answer: SkillMatches = r.data
        # One skill per lesson for now: a question carries one, and we don't know which suits a second.
        good = [m for m in answer.matches if m.code in skills and m.confidence >= SKILL_MATCH_MIN_CONFIDENCE]
        return skills[max(good, key=lambda m: m.confidence).code][0] if good else None

    async def _ai(self, cost: _JobCost, task: str, variables: dict[str, Any], meta: CallMetadata) -> Any:
        async with self.db.unit() as s:
            result = await self.gateway.run(s, task, variables, meta)
        cost.usd += Decimal(str(result.usage.cost_usd))
        return result

    async def _set_status(self, job_id: UUID, status: str, *, stage1_ready: bool = False) -> None:
        async with self.db.unit() as s:
            job = await s.get(GenerationJob, job_id, with_for_update=True)
            if job is None or job.status not in OPEN_STATUSES:
                raise JobStopped("cancelled")
            job.status = status
            if stage1_ready:
                job.stage1_ready_at = utcnow()

    async def _finish_failed(self, job_id: UUID, code: str, status: str = "failed") -> None:
        try:
            async with self.db.unit() as s:
                job = await s.get(GenerationJob, job_id, with_for_update=True)
                if job is not None:
                    await fail_job(s, job, code, status=status)
        except Exception:
            log.exception("generation_fail_handler_crashed", job_id=str(job_id))

    async def _record_cost(self, job_id: UUID, cost: _JobCost) -> None:
        total = cost.usd
        if not total:
            return
        try:
            async with self.db.unit() as s:
                fx = await fx_usd_inr(s)
                await s.execute(
                    text("UPDATE studio.generation_jobs SET cost_inr = :c WHERE id = :j"),
                    {"c": (total * fx).quantize(Decimal("0.0001")), "j": job_id},
                )
        except Exception:
            log.exception("generation_cost_record_failed", job_id=str(job_id))
