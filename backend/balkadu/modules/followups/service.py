"""AI follow-up questions and "explain another way" (PRD FR-M2-09…11, US-M2-05; BR-AI-3; D-012).

13+ and adults only: under-13s get no AI free text. One allowance per answered question
(`metering.daily_usage.followups_used`, limit from the parent's controls or the adult free
quota). The allowance is taken before the model call, so two parallel requests cannot both
use the last one, and given back unless the learner got an answer (BR-AI-3).

What the learner sees is decided here, not by the model:
- personal data in the question is refused before any model call;
- the model's flags (off-topic, unsafe, contact attempt, jailbreak) map to fixed texts;
- a self-harm signal opens a P1 safety case, alerts the parent by email and shows helplines;
- answers for 13-17 pass output moderation as well; any AI error fails closed (no answer)."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.activities.grading import looks_like_personal_data
from balkadu.modules.activities.service import LANGUAGE_NAMES
from balkadu.modules.ai_gateway.contracts import AIError
from balkadu.modules.ai_gateway.registry import TEEN_AND_ADULT
from balkadu.modules.ai_gateway.service import AIGateway, CallMetadata
from balkadu.modules.content.models import Journey, JourneyVersion
from balkadu.modules.family import policy
from balkadu.modules.family import service as family
from balkadu.modules.family.models import ChildControls, LearnerProfile
from balkadu.modules.followups.schemas import FollowupList, FollowupOut, FollowupRequest, FollowupResult, Helpline
from balkadu.modules.identity.schemas import AuthContext
from balkadu.modules.studio import service as studio
from balkadu.modules.studio.generation import moderation_problems
from balkadu.modules.studio.models import JourneySession
from balkadu.platform.config import Settings
from balkadu.platform.errors import Forbidden, NotFound, TooManyRequests, Unprocessable
from balkadu.platform.timeutil import ist_today

log = structlog.get_logger()

MIN_CONFIDENCE = 0.4  # [A] below this the model is not sure enough to teach from
LESSON_TEXT_MAX = 6000

OFF_TOPIC = "That's outside this lesson. Ask about what you are learning here."
BLOCKED = "We can't help with that here. Ask about this lesson, or talk to a grown-up you trust."
UNSURE = "I'm not sure about that one. Try asking your teacher, or look at the lesson again."
FAILED = "Something went wrong, so I couldn't answer. Your question was not counted. Please try again."
EXPLAIN_NOTE = "(explain another way)"


# =============================================================================
# Allowance
# =============================================================================
async def daily_limit(session: AsyncSession, profile: LearnerProfile) -> int:
    """Answered follow-ups per IST day: the parent's setting for a child, the free quota for an adult."""
    if not policy.ai_free_text_allowed(profile.current_band):
        return 0
    controls = await session.get(ChildControls, profile.id)
    if controls is not None:
        return controls.ai_followups_per_day
    return policy.ADULT_QUOTAS.followups_per_day_free


async def used_today(session: AsyncSession, profile_id: UUID) -> int:
    used = await session.scalar(
        text("SELECT followups_used FROM metering.daily_usage WHERE profile_id = :p AND usage_date = :d"),
        {"p": profile_id, "d": ist_today()},
    )
    return int(used or 0)


async def _take(session: AsyncSession, profile_id: UUID, limit: int) -> int | None:
    return await session.scalar(
        text(
            """INSERT INTO metering.daily_usage (profile_id, usage_date, followups_used)
               VALUES (:p, :d, 1)
               ON CONFLICT (profile_id, usage_date) DO UPDATE
                 SET followups_used = metering.daily_usage.followups_used + 1, updated_at = now()
                 WHERE metering.daily_usage.followups_used < :limit
               RETURNING followups_used"""
        ),
        {"p": profile_id, "d": ist_today(), "limit": limit},
    )


async def _give_back(session: AsyncSession, profile_id: UUID) -> None:
    await session.execute(
        text(
            "UPDATE metering.daily_usage SET followups_used = greatest(followups_used - 1, 0), updated_at = now() "
            "WHERE profile_id = :p AND usage_date = :d"
        ),
        {"p": profile_id, "d": ist_today()},
    )


# =============================================================================
# Lesson context
# =============================================================================
async def _own_session(session: AsyncSession, profile: LearnerProfile, session_id: UUID) -> JourneySession:
    row = await session.get(JourneySession, session_id)
    if row is None or row.profile_id != profile.id:
        raise NotFound("Session not found.", code="session_not_found")
    return row


@dataclass(frozen=True)
class Lesson:
    title: str
    objective: str
    text: str
    steps: int


async def _lesson(session: AsyncSession, row: JourneySession) -> Lesson:
    jv = await session.get(JourneyVersion, (row.journey_id, row.journey_version))
    journey = await session.get(Journey, row.journey_id)
    assert jv is not None and journey is not None
    content = jv.content
    parts = [content.get("hook", "")]
    for card in content.get("cards", []):
        parts.append(f"{card.get('heading', '')}: {card.get('body', '')} {card.get('example') or ''}".strip())
    return Lesson(
        title=journey.title,
        objective=content.get("learning_objective", ""),
        text="\n".join(p for p in parts if p)[:LESSON_TEXT_MAX],
        steps=len(content.get("steps", [])),
    )


# =============================================================================
# Ask
# =============================================================================
def _out(row) -> FollowupOut:  # type: ignore[no-untyped-def]
    return FollowupOut(
        id=row.id,
        step=row.step,
        question=row.question,
        answer=row.answer,
        status=row.status,
        allowance_consumed=row.allowance_consumed,
        created_at=row.created_at,
    )


async def _record(
    session: AsyncSession, row: JourneySession, step: int, question: str, answer: str | None, status: str
) -> FollowupOut:
    saved = (
        await session.execute(
            text(
                """INSERT INTO studio.followups
                     (session_id, profile_id, step, question, answer, status, allowance_consumed)
                   VALUES (:s, :p, :step, :q, :a, :st, :c)
                   RETURNING id, step, question, answer, status, allowance_consumed, created_at"""
            ),
            {
                "s": row.id,
                "p": row.profile_id,
                "step": step,
                "q": question,
                "a": answer,
                "st": status,
                "c": status == "answered",
            },
        )
    ).one()
    return _out(saved)


async def ask(
    session: AsyncSession,
    settings: Settings,
    gateway: AIGateway,
    ctx: AuthContext,
    session_id: UUID,
    body: FollowupRequest,
    request_id: str | None,
) -> FollowupResult:
    profile = await family.current_learner(session, ctx)
    row = await _own_session(session, profile, session_id)
    if profile.current_band not in TEEN_AND_ADULT:
        raise Forbidden("Follow-up questions are for learners 13 and older.", code="followups_not_allowed")
    limit = await daily_limit(session, profile)
    if limit <= 0:
        raise Forbidden("Follow-up questions are switched off.", code="followups_off")

    question = body.question.strip()
    if body.mode == "ask" and not question:
        raise Unprocessable("Write your question.", code="question_required")
    if looks_like_personal_data(question):
        raise Unprocessable("Please don't share phone numbers or e-mail addresses.", code="personal_data")
    lesson = await _lesson(session, row)
    if body.step > lesson.steps:
        raise Unprocessable("That step doesn't exist in this journey.", code="step_out_of_range")

    if await _take(session, profile.id, limit) is None:
        raise TooManyRequests(
            "You've used all of today's questions. They come back tomorrow.",
            code="followup_quota_reached",
            extra={"limit": limit},
        )

    stored = question or EXPLAIN_NOTE
    status, answer, message = await _answer(
        session, settings, gateway, profile, row, lesson, body, question, request_id
    )
    helplines: list[Helpline] | None = None
    if status == "safety_protocol":
        message, lines = studio.support_message(row.language, profile.current_band)
        helplines = [Helpline(**h) for h in lines]
        await studio.open_safety_case(session, settings, profile.id, profile.current_band, row.language)
        stored = "—"  # the learner's words are not kept in a safety case (as for the topic classifier)
    if status != "answered":
        await _give_back(session, profile.id)  # BR-AI-3
    followup = await _record(session, row, body.step, stored, answer, status)
    return FollowupResult(
        followup=followup,
        message=message,
        helplines=helplines,
        used_today=await used_today(session, profile.id),
        limit=limit,
    )


async def _answer(
    session: AsyncSession,
    settings: Settings,
    gateway: AIGateway,
    profile: LearnerProfile,
    row: JourneySession,
    lesson: Lesson,
    body: FollowupRequest,
    question: str,
    request_id: str | None,
) -> tuple[str, str | None, str | None]:
    """(status, answer, message for the learner)."""
    meta = CallMetadata(
        request_id=request_id,
        profile_id=profile.id,
        age_band=profile.current_band,  # type: ignore[arg-type]
        journey_id=row.journey_id,
    )
    try:
        result = await gateway.run(
            session,
            "tutor.followup",
            {
                "band": profile.current_band,
                "title": lesson.title,
                "objective": lesson.objective,
                "lesson": lesson.text,
                "step": body.step,
                "mode": body.mode,
                "language_name": LANGUAGE_NAMES.get(row.language, "English"),
                "question": question or "(no note)",
            },
            meta,
        )
        data = result.data
        if data.self_harm_signal:
            return "safety_protocol", None, None
        if data.relevance == "unsafe" or data.contact_attempt or data.jailbreak_attempt:
            return "blocked", None, BLOCKED
        if data.relevance == "off_topic":
            return "redirected", None, OFF_TOPIC
        reply = data.answer.strip()
        if not reply or data.confidence < MIN_CONFIDENCE:
            return "failed", None, UNSURE
        if profile.current_band != "18+":
            moderated = await gateway.run(
                session, "safety.moderate_output", {"band": profile.current_band, "content": reply}, meta
            )
            problems = moderation_problems(moderated.data)
            if problems:
                log.warning("followup_moderation_blocked", categories=problems)
                return "blocked", None, BLOCKED
        return "answered", reply, None
    except AIError:
        log.warning("followup_ai_failed")  # includes provider-side safety blocks: fail closed
        return "failed", None, FAILED


# =============================================================================
# Reads
# =============================================================================
async def _rows(session: AsyncSession, where: str, params: dict) -> list[FollowupOut]:
    rows = await session.execute(
        text(
            f"""SELECT id, step, question, answer, status, allowance_consumed, created_at
                FROM studio.followups WHERE {where} ORDER BY created_at, id"""  # noqa: S608 - fixed fragments only
        ),
        params,
    )
    return [_out(r) for r in rows]


async def for_session(session: AsyncSession, ctx: AuthContext, session_id: UUID) -> FollowupList:
    profile = await family.current_learner(session, ctx)
    row = await _own_session(session, profile, session_id)
    return FollowupList(
        followups=await _rows(session, "session_id = :s", {"s": row.id}),
        used_today=await used_today(session, profile.id),
        limit=await daily_limit(session, profile),
    )


async def conversation_review(session: AsyncSession, ctx: AuthContext, profile_id: UUID) -> FollowupList:
    """A guardian reads a teen's follow-ups only when they switched conversation review on
    (FR-M6-03); anyone else, and a profile without it, gets nothing."""
    profile = await family.load_accessible(session, ctx, profile_id, manage=True)
    controls = await session.get(ChildControls, profile.id)
    if controls is None or not controls.conversation_review:
        raise Forbidden("Conversation review is off for this profile.", code="review_not_enabled")
    return FollowupList(
        followups=await _rows(session, "profile_id = :p AND status <> 'safety_protocol'", {"p": profile.id}),
        used_today=await used_today(session, profile.id),
        limit=await daily_limit(session, profile),
    )
