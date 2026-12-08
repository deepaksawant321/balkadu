"""Activities service: submitting attempts, scoring, explain-back grading, evidence, and
wrong-answer reports (PRD M3: FR-M3-01…05, FR-M3-07, FR-M3-08; LEARNING_INTELLIGENCE §6).

Rules worth knowing:
- Only a `verified`, not invalidated key counts (BR-CNT-3). Other items are practice: scored for
  the learner's feedback, with no evidence and no session score.
- Up to 2 attempts per MCQ, matching and fill-in item; one for flashcards and explain-back. An item
  is finished when it is right or after the second attempt; only then are the answer and the
  explanation revealed and evidence written. A wrong first attempt left alone is closed as wrong
  when the session completes (`close_unfinished`).
- Explain-back (13+ and adults) is graded by `explain.grade` behind a deterministic gate. Its
  attempt row never has `counts_for_mastery` (the key isn't a verified answer key); evidence comes
  from a counted grading instead.
- A learner's open wrong-answer report on an item stops that item counting for them and
  invalidates their earlier evidence on it (US-M3-04).
- Attempts are serialised per session by locking the session row; a repeat with the same
  Idempotency-Key returns the stored result (FR-M3-07)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID

import structlog
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.activities import evidence as ev_rules
from balkadu.modules.activities import grading, scoring
from balkadu.modules.activities.models import Attempt, AttemptRequest, Grading
from balkadu.modules.activities.schemas import AttemptResult, AttemptSubmit, GradingOut, Support
from balkadu.modules.ai_gateway.registry import TEEN_AND_ADULT
from balkadu.modules.ai_gateway.service import AIGateway, CallMetadata
from balkadu.modules.content import library
from balkadu.modules.content.models import Item, Journey, Node
from balkadu.modules.family import service as family
from balkadu.modules.family.models import LearnerProfile
from balkadu.modules.followups.schemas import Helpline
from balkadu.modules.identity.schemas import AuthContext
from balkadu.modules.intelligence import service as intelligence
from balkadu.modules.intelligence.models import Evidence
from balkadu.modules.rewards import rules as reward_rules
from balkadu.modules.rewards import service as rewards
from balkadu.modules.studio.models import JourneySession
from balkadu.platform.config import Settings
from balkadu.platform.errors import Conflict, Forbidden, NotFound, Unprocessable
from balkadu.platform.security import pseudonymous_ref
from balkadu.platform.timeutil import ist_today, utcnow

log = structlog.get_logger(__name__)

SCORED_TYPES = frozenset({"mcq", "matching", "fill_blank"})
MAX_ATTEMPTS = {"mcq": 2, "matching": 2, "fill_blank": 2, "flashcard": 1, "explain_back": 1}
ANSWERED_AT_PAST = timedelta(days=30)
ANSWERED_AT_FUTURE = timedelta(minutes=5)
CONTENT_CASE_SLA = timedelta(hours=72)  # [A] P3 target; confirm in the safety playbook
LANGUAGE_NAMES = {"en": "English", "hi": "Hindi", "mr": "Marathi"}


# =============================================================================
# Helpers
# =============================================================================
async def _own_session(
    session: AsyncSession, profile: LearnerProfile, session_id: UUID, *, lock: bool = False
) -> JourneySession:
    row = await session.get(JourneySession, session_id, with_for_update=lock)
    if row is None or row.profile_id != profile.id:
        raise NotFound("Session not found.", code="session_not_found")
    return row


async def _session_item(session: AsyncSession, row: JourneySession, item_id: UUID) -> Item:
    item = await session.get(Item, item_id)
    if item is None or (item.journey_id, item.journey_version) != (row.journey_id, row.journey_version):
        raise NotFound("Item not found in this journey.", code="item_not_found")
    return item


async def _skill_for(session: AsyncSession, item: Item) -> UUID | None:
    """The item's own skill, else the journey's topic node when that is a skill."""
    if item.skill_id is not None:
        return item.skill_id
    journey = await session.get(Journey, item.journey_id)
    assert journey is not None
    node = await session.get(Node, journey.node_id)
    return node.id if node is not None and node.kind == "skill" else None


async def _reported(session: AsyncSession, profile_id: UUID, item_id: UUID) -> bool:
    row = await session.execute(
        text(
            """SELECT 1 FROM safety.cases
               WHERE source = 'content_report' AND target_type = 'item' AND target_id = :i
                 AND profile_id = :p AND status <> 'closed' LIMIT 1"""
        ),
        {"i": item_id, "p": profile_id},
    )
    return row.first() is not None


def _key_verified(item: Item) -> bool:
    return item.key_status == "verified" and item.invalidated_at is None


def _request_hash(body: AttemptSubmit) -> bytes:
    return hashlib.sha256(json.dumps(body.model_dump(mode="json"), sort_keys=True).encode()).digest()


def _clamp(answered_at: datetime, now: datetime) -> datetime:
    return min(max(answered_at, now - ANSWERED_AT_PAST), now + ANSWERED_AT_FUTURE)


def _add_evidence(
    session: AsyncSession,
    attempt: Attempt,
    skill_id: UUID,
    item: Item,
    *,
    source: str,
    correct: bool,
    first_attempt: bool,
    weight: float,
    now: datetime,
) -> None:
    session.add(
        Evidence(
            recorded_at=now,
            occurred_at=attempt.answered_at,
            evidence_date=ist_today(attempt.answered_at),
            profile_id=attempt.profile_id,
            skill_id=skill_id,
            source=source,
            attempt_id=attempt.id,
            attempt_created_at=attempt.created_at,
            correct=correct,
            first_attempt=first_attempt,
            hints_used=attempt.hints_used,
            time_ms=attempt.time_ms,
            difficulty=item.difficulty,
            weight=Decimal(str(round(weight, 3))),
            content_version=attempt.content_version,
        )
    )


# =============================================================================
# Attempts
# =============================================================================
async def submit_attempt(
    session: AsyncSession,
    settings: Settings,
    gateway: AIGateway,
    ctx: AuthContext,
    idempotency_key: str,
    body: AttemptSubmit,
    request_id: str | None,
) -> tuple[AttemptResult, bool]:
    """Returns (result, replayed)."""
    profile = await family.current_learner(session, ctx)
    row = await _own_session(session, profile, body.session_id, lock=True)  # serialises attempts

    digest = _request_hash(body)
    previous = await session.get(AttemptRequest, (profile.id, idempotency_key))
    if previous is not None:
        if previous.request_sha256 != digest:
            raise Unprocessable("This Idempotency-Key was used for a different answer.", code="idempotency_key_reused")
        return AttemptResult.model_validate(previous.result), True

    if row.status != "in_progress":
        raise Conflict("This session has ended.", code="session_closed")
    item = await _session_item(session, row, body.item_id)
    kind = item.activity_type

    if body.attempt_no > MAX_ATTEMPTS[kind]:
        raise Unprocessable("This item takes one answer.", code="single_attempt_item")
    earlier = list(
        (
            await session.execute(select(Attempt).where(Attempt.session_id == row.id, Attempt.item_id == item.id))
        ).scalars()
    )
    by_no = {a.attempt_no: a for a in earlier}
    if body.attempt_no in by_no:
        raise Conflict("This attempt was already answered.", code="attempt_exists")
    if body.attempt_no == 2 and (1 not in by_no or by_no[1].is_correct is not False):
        raise Conflict("A second try follows only a wrong first answer.", code="attempt_not_allowed")
    if body.hints_used > len(item.hints or []):
        raise Unprocessable("More hints than this item has.", code="too_many_hints")

    now = utcnow()
    try:
        parsed = scoring.parse_response(kind, body.response)
    except scoring.InvalidResponse as exc:
        raise Unprocessable(str(exc), code="bad_response") from exc

    reported = await _reported(session, profile.id, item.id)
    attempt = Attempt(
        created_at=now,
        answered_at=_clamp(body.answered_at, now),
        profile_id=profile.id,
        session_id=row.id,
        item_id=item.id,
        attempt_no=body.attempt_no,
        hints_used=body.hints_used,
        time_ms=body.time_ms,
        key_status_at_attempt=item.key_status if item.invalidated_at is None else "rejected",
        content_version=row.journey_version,
        counts_for_mastery=False,
        response={},
    )

    grading_out: GradingOut | None = None
    gate: grading.GateResult | None = None
    if kind == "explain_back":
        answer = parsed.text.strip()
        gate, model, prompt_version = await _grade(session, gateway, profile, row, item, answer, request_id)
        # A learner's words are never kept in a safety case (as for the topic classifier and Ask).
        attempt.response = {"text": "—" if gate.self_harm else answer}
        attempt.score = gate.score if not gate.unsafe else None
        attempt.is_correct = (gate.score >= 2) if gate.counted else None
        support: Support | None = None
        if gate.self_harm:
            from balkadu.modules.studio import service as studio  # studio imports this module

            message, lines = studio.support_message(row.language, profile.current_band)
            support = Support(message=message, helplines=[Helpline(**h) for h in lines])
            await studio.open_safety_case(session, settings, profile.id, profile.current_band, row.language)
        grading_out = GradingOut(
            score=None if gate.unsafe else gate.score,
            counted=gate.counted and not reported,
            label="graded" if gate.counted and not reported else "practice_feedback",
            strengths=None if gate.unsafe else gate.strengths,
            improvement=None if gate.self_harm else (gate.improvement if not gate.unsafe else UNSAFE_FEEDBACK),
            support=support,
        )
    else:
        try:
            attempt.is_correct = scoring.score(item, body.response, profile.id)
        except scoring.InvalidResponse as exc:
            raise Unprocessable(str(exc), code="bad_response") from exc
        attempt.response = parsed.model_dump(mode="json")
        attempt.counts_for_mastery = kind in SCORED_TYPES and _key_verified(item) and not reported

    session.add(attempt)
    await session.flush()

    if gate is not None:
        session.add(
            Grading(
                attempt_id=attempt.id,
                attempt_created_at=attempt.created_at,
                rubric_score=0 if gate.unsafe else gate.score,
                confidence=Decimal(str(gate.confidence)),
                counted=gate.counted,
                feedback=(
                    {"unsafe": True, "selfHarm": True}  # nothing the model wrote about this text is kept
                    if gate.self_harm
                    else {
                        "strengths": gate.strengths,
                        "improvement": gate.improvement,
                        "misconception": gate.misconception,
                        "unsafe": gate.unsafe,
                    }
                ),
                prompt_version=prompt_version,
                model=model,
            )
        )

    # Finished items: reveal, evidence, session score.
    scored_kind = kind in SCORED_TYPES
    finished = (not scored_kind) or attempt.is_correct is True or body.attempt_no == 2
    skill_id = await _skill_for(session, item)
    if scored_kind and finished and attempt.counts_for_mastery:
        row.items_scored += 1
        row.items_correct += 1 if attempt.is_correct else 0
        if skill_id is not None:
            _add_evidence(
                session,
                attempt,
                skill_id,
                item,
                source="attempt",
                correct=bool(attempt.is_correct),
                first_attempt=body.attempt_no == 1,
                weight=ev_rules.weight(body.time_ms),
                now=now,
            )
        answered = ist_today(attempt.answered_at)
        rapid = body.time_ms is not None and body.time_ms < reward_rules.RAPID_ANSWER_MS  # BR-RWD-3
        if attempt.is_correct and not rapid:
            reason = "item_correct_first" if body.attempt_no == 1 else "item_correct_second"
            await rewards.award(session, profile.id, reason, "attempt", attempt.id, answered)
    if gate is not None and gate.counted and not reported and skill_id is not None:
        _add_evidence(
            session,
            attempt,
            skill_id,
            item,
            source="explain_back",
            correct=gate.score >= 2,
            first_attempt=True,
            weight=gate.confidence,
            now=now,
        )
    if gate is not None and gate.counted and not reported and gate.score >= 2:
        await rewards.award(session, profile.id, "explain_back", "attempt", attempt.id, ist_today(attempt.answered_at))
    mastery_view = None
    if skill_id is not None and any(isinstance(o, Evidence) for o in session.new):
        st = await intelligence.recompute(session, profile.id, skill_id, now)
        mastery_view = {"skillId": str(skill_id), "score": st.score, "state": st.state}
    learned = mastery_view is not None
    new_badges = (
        await rewards.settle(session, profile.id, profile.current_band, ist_today(attempt.answered_at))
        if learned
        else []
    )
    row.current_item = item.position
    row.last_activity_at = now

    reveal = scored_kind and finished
    if kind == "explain_back":
        practice_only = not (grading_out is not None and grading_out.counted)
    else:
        practice_only = not attempt.counts_for_mastery
    result = AttemptResult(
        attempt_id=attempt.id,
        item_id=item.id,
        attempt_no=body.attempt_no,
        correct=attempt.is_correct if kind != "explain_back" else None,
        finished=finished,
        tries_left=0 if finished else MAX_ATTEMPTS[kind] - body.attempt_no,
        reveal=reveal,
        correct_answer=scoring.correct_answer(item, profile.id) if reveal else None,
        explanation=(item.explanation or {}).get("text") if reveal else None,
        practice_only=practice_only,
        grading=grading_out,
        xp_awarded=rewards.take_xp(session),
        mastery=mastery_view,
        badges=new_badges + [b for b in rewards.take_badges(session) if b not in new_badges],
    )
    session.add(
        AttemptRequest(
            profile_id=profile.id,
            idempotency_key=idempotency_key,
            request_sha256=digest,
            result=result.model_dump(mode="json"),
        )
    )
    await session.flush()
    return result, False


# Fixed text when the grader marked the answer off-topic or unsafe: nothing of the model's
# reaction to that text is shown.
UNSAFE_FEEDBACK = "Try explaining the idea in your own words, using what you learned in this lesson."


async def _grade(
    session: AsyncSession,
    gateway: AIGateway,
    profile: LearnerProfile,
    row: JourneySession,
    item: Item,
    answer: str,
    request_id: str | None,
) -> tuple[grading.GateResult, str, str]:
    if profile.current_band not in TEEN_AND_ADULT:
        raise Forbidden("Explain-it-back is for learners 13 and older.", code="free_text_not_allowed")
    if not grading.MIN_CHARS <= len(answer) <= grading.MAX_CHARS:
        raise Unprocessable(
            f"Write between {grading.MIN_CHARS} and {grading.MAX_CHARS} characters.",
            code="explanation_length",
            extra={"min": grading.MIN_CHARS, "max": grading.MAX_CHARS},
        )
    if grading.looks_like_personal_data(answer):
        raise Unprocessable("Please don't share phone numbers or e-mail addresses.", code="personal_data")
    rubric = item.rubric or {}
    result = await gateway.run(
        session,
        "explain.grade",
        {
            "band": profile.current_band,
            "language_name": LANGUAGE_NAMES.get(row.language, "English"),
            "question": item.prompt["question"],
            "key_ideas": list(rubric["key_ideas"]),
            "exemplar": rubric["exemplar_answer"],
            "answer": answer,
        },
        CallMetadata(
            request_id=request_id,
            profile_id=profile.id,
            age_band=profile.current_band,  # type: ignore[arg-type]
            journey_id=row.journey_id,
        ),
    )
    return grading.gate(result.data), result.model, result.prompt_version


async def answered_items(session: AsyncSession, session_id: UUID) -> list[tuple[UUID, int, bool, bool | None]]:
    """(item, attempts made, finished, latest correctness) for each item answered in this session."""
    rows = await session.execute(
        select(Attempt, Item.activity_type)
        .join(Item, Item.id == Attempt.item_id)
        .where(Attempt.session_id == session_id)
        .order_by(Item.position, Attempt.attempt_no)
    )
    latest = {a.item_id: (a, kind) for a, kind in rows}
    return [
        (
            item_id,
            a.attempt_no,
            a.is_correct is True or a.attempt_no >= MAX_ATTEMPTS[kind] or kind not in SCORED_TYPES,
            a.is_correct,
        )
        for item_id, (a, kind) in latest.items()
    ]


async def close_unfinished(session: AsyncSession, row: JourneySession) -> None:
    """On completion: an item left after a wrong first attempt is finished as wrong."""
    attempts = list((await session.execute(select(Attempt).where(Attempt.session_id == row.id))).scalars())
    seconds = {a.item_id for a in attempts if a.attempt_no == 2}
    now = utcnow()
    touched: list[UUID] = []
    for a in attempts:
        if a.attempt_no != 1 or a.is_correct is not False or a.item_id in seconds or not a.counts_for_mastery:
            continue
        row.items_scored += 1
        item = await session.get(Item, a.item_id)
        assert item is not None
        skill_id = await _skill_for(session, item)
        if skill_id is not None:
            _add_evidence(
                session,
                a,
                skill_id,
                item,
                source="attempt",
                correct=False,
                first_attempt=True,
                weight=ev_rules.weight(a.time_ms),
                now=now,
            )
            touched.append(skill_id)
    await intelligence.recompute_many(session, row.profile_id, touched)


# =============================================================================
# Wrong-answer reports (FR-M3-08, US-M3-04)
# =============================================================================
async def report_item(
    session: AsyncSession, settings: Settings, ctx: AuthContext, item_id: UUID, session_id: UUID
) -> tuple[UUID, bool]:
    """Returns (case id, created). One open report per learner per item."""
    profile = await family.current_learner(session, ctx)
    row = await _own_session(session, profile, session_id)
    item = await _session_item(session, row, item_id)
    existing = (
        await session.execute(
            text(
                """SELECT id FROM safety.cases
                   WHERE source = 'content_report' AND target_type = 'item' AND target_id = :i
                     AND profile_id = :p AND status <> 'closed' LIMIT 1"""
            ),
            {"i": item.id, "p": profile.id},
        )
    ).scalar()
    if existing is not None:
        return existing, False

    last = (
        await session.execute(
            select(Attempt.response)
            .where(Attempt.profile_id == profile.id, Attempt.item_id == item.id)
            .order_by(Attempt.created_at.desc())
            .limit(1)
        )
    ).scalar()
    description = json.dumps({"lastResponse": last}, ensure_ascii=False)[:1000] if last else None
    version, key = settings.ref_key()
    now = utcnow()
    case_id = (
        await session.execute(
            text(
                """INSERT INTO safety.cases (source, priority, category, profile_id, subject_ref, ref_key_version,
                                             target_type, target_id, description, sla_due_at)
                   VALUES ('content_report', 'P3', 'wrong_content', :p, :ref, :v, 'item', :i, :d, :due)
                   RETURNING id"""
            ),
            {
                "p": profile.id,
                "ref": pseudonymous_ref(key, "profile", profile.id),
                "v": version,
                "i": item.id,
                "d": description,
                "due": now + CONTENT_CASE_SLA,
            },
        )
    ).scalar_one()
    await library.queue_review(session, row.journey_id, row.journey_version, "learner_report", 2)
    mine = select(Attempt.id).where(Attempt.profile_id == profile.id, Attempt.item_id == item.id)
    affected = list(
        (
            await session.execute(
                select(Evidence.skill_id)
                .where(
                    Evidence.profile_id == profile.id, Evidence.invalidated_at.is_(None), Evidence.attempt_id.in_(mine)
                )
                .distinct()
            )
        ).scalars()
    )
    await session.execute(
        update(Evidence)
        .where(Evidence.profile_id == profile.id, Evidence.invalidated_at.is_(None), Evidence.attempt_id.in_(mine))
        .values(invalidated_at=now)
    )
    await rewards.reverse_item_xp(session, profile.id, list((await session.execute(mine)).scalars()))
    await intelligence.recompute_many(session, profile.id, affected)
    log.info("content_report_opened", item_id=str(item.id))
    return case_id, True
