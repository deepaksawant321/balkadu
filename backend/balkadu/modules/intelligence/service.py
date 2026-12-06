"""Mastery persistence, the skills read model and rule-based recommendations
(LEARNING_INTELLIGENCE §8, §9; PRD FR-M4-03…08).

Mastery is derived data: `recompute()` replays the learner-skill's non-invalidated evidence
through `mastery.replay` and stores the result, so the same call serves a new answer, an
invalidated item and a model change. Callers add evidence, then recompute in the same
transaction."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.content.models import Journey, Node, NodeEdge
from balkadu.modules.family import service as family
from balkadu.modules.family.models import LearnerProfile
from balkadu.modules.intelligence import mastery as m
from balkadu.modules.intelligence.models import Evidence, Mastery, MasteryTransition
from balkadu.modules.intelligence.schemas import Recommendation, SkillMastery
from balkadu.modules.rewards import service as rewards
from balkadu.modules.studio.models import JourneySession
from balkadu.platform.timeutil import IST, ist_today, utcnow

CONTINUE_WINDOW = timedelta(days=14)
PRACTISE_WINDOW = timedelta(days=30)
MAX_RECOMMENDATIONS = 5
MAX_REVIEW = 2
SUBJECT_PENALTY = 15


def _blocked(codes: list[str]):  # type: ignore[no-untyped-def]
    return select(Node.id).where(Node.categories.overlap(codes))


# =============================================================================
# Recompute
# =============================================================================
def _params(st: m.State) -> dict:
    out: dict = {"theta": round(st.theta, 6)}
    if st.memory is not None:
        out["memory"] = {"stability": round(st.memory.stability, 4), "lastReview": st.memory.last_review.isoformat()}
    return out


def state_from_row(row: Mastery) -> m.State:
    params = row.params or {}
    mem = params.get("memory")
    last = row.last_evidence_at.astimezone(IST).date() if row.last_evidence_at else None
    return m.State(
        theta=float(params.get("theta", m.THETA_0)),
        state=row.state,
        evidence_count=row.evidence_count,
        distinct_days=row.distinct_days,
        first_evidence_at=row.first_evidence_at,
        last_evidence_at=row.last_evidence_at,
        last_evidence_date=last,
        mastered_at=row.mastered_at,
        memory=m.Memory(float(mem["stability"]), date.fromisoformat(mem["lastReview"])) if mem else None,
    )


async def recompute(session: AsyncSession, profile_id: UUID, skill_id: UUID, now: datetime | None = None) -> m.State:
    """Rebuild one learner-skill's mastery from its evidence; record a transition if the state changed."""
    now = now or utcnow()
    await session.flush()  # evidence added in this transaction must be visible to the query below
    rows = (
        await session.execute(
            select(Evidence)
            .where(
                Evidence.profile_id == profile_id,
                Evidence.skill_id == skill_id,
                Evidence.invalidated_at.is_(None),
            )
            .order_by(Evidence.occurred_at)
        )
    ).scalars()
    obs = [
        m.Obs(e.occurred_at, e.evidence_date, e.correct, e.first_attempt, e.hints_used, e.difficulty, float(e.weight))
        for e in rows
    ]
    st = m.with_decay(m.replay(obs), ist_today(now), now)

    row = await session.get(Mastery, (profile_id, skill_id))
    if row is None:
        if st.evidence_count == 0:
            return st
        row = Mastery(profile_id=profile_id, skill_id=skill_id)
        session.add(row)
        previous = "not_started"
    else:
        previous = row.state

    row.score = st.score  # type: ignore[assignment]
    row.state = st.state
    row.evidence_count = st.evidence_count
    row.distinct_days = st.distinct_days
    row.first_evidence_at = st.first_evidence_at
    row.last_evidence_at = st.last_evidence_at
    row.mastered_at = st.mastered_at
    row.model_version = m.MODEL_VERSION
    row.params = _params(st)
    if st.state != previous:
        transition_id = uuid4()
        session.add(
            MasteryTransition(
                id=transition_id,
                profile_id=profile_id,
                skill_id=skill_id,
                from_state=previous,
                to_state=st.state,
                score=st.score,  # type: ignore[arg-type]
                occurred_at=now,
            )
        )
        await session.flush()
        if st.state == "mastered":  # FR-M5-01: +50 for a skill, +15 when a fading skill is brought back
            if previous == "fading":
                await rewards.award(session, profile_id, "review_completed", "review", transition_id, ist_today(now))
            else:
                await rewards.award(session, profile_id, "skill_mastered", "mastery", skill_id, ist_today(now))
    await session.flush()
    return st


async def recompute_many(session: AsyncSession, profile_id: UUID, skill_ids: Iterable[UUID]) -> None:
    for sid in dict.fromkeys(skill_ids):
        await recompute(session, profile_id, sid)


async def refresh_fading(session: AsyncSession, now: datetime | None = None) -> int:
    """Nightly: save the fading state for mastered skills whose time has come (§8.2)."""
    now = now or utcnow()
    today = ist_today(now)
    due = (
        await session.execute(select(Mastery).where(Mastery.state == "mastered", Mastery.last_evidence_at.is_not(None)))
    ).scalars()
    changed = 0
    for row in list(due):
        if m.is_fading(state_from_row(row), today):
            await recompute(session, row.profile_id, row.skill_id, now)
            changed += 1
    return changed


# =============================================================================
# Reads
# =============================================================================
def _view(row: Mastery, node: Node, today: date, now: datetime) -> SkillMastery:
    st = m.with_decay(state_from_row(row), today, now)
    return SkillMastery(
        skill_id=row.skill_id,
        title=node.title,
        subject_code=node.subject_code,
        class_min=node.class_min,
        class_max=node.class_max,
        score=float(row.score),
        state=st.state,  # type: ignore[arg-type]
        evidence_count=row.evidence_count,
        distinct_days=row.distinct_days,
        mastered_at=row.mastered_at,
        last_evidence_at=row.last_evidence_at,
        next_review_on=m.next_review_date(st),
        target_difficulty=m.target_difficulty(float(row.score)),
    )


async def list_skills(session: AsyncSession, profile_id: UUID, now: datetime | None = None) -> list[SkillMastery]:
    now = now or utcnow()
    rows = (
        await session.execute(
            select(Mastery, Node)
            .join(Node, Node.id == Mastery.skill_id)
            .where(Mastery.profile_id == profile_id, Mastery.evidence_count > 0)
            .order_by(Node.subject_code, Node.code)
        )
    ).all()
    today = ist_today(now)
    return [_view(r, n, today, now) for r, n in rows]


async def skill_difficulty(session: AsyncSession, profile_id: UUID, skill_id: UUID) -> int | None:
    """Target difficulty for a learner on a skill, or None before any evidence (§8.5)."""
    row = await session.get(Mastery, (profile_id, skill_id))
    return m.target_difficulty(float(row.score)) if row is not None and row.evidence_count else None


# =============================================================================
# Recommendations (rule-based, §9)
# =============================================================================
async def recommend(
    session: AsyncSession, profile: LearnerProfile, now: datetime | None = None
) -> list[Recommendation]:
    now = now or utcnow()
    today = ist_today(now)
    pool: list[Recommendation] = []
    blocked = list(await family.blocked_categories(session, profile))  # US-M4-03

    # continue: an open journey, active in the last 14 days
    open_sessions = (
        await session.execute(
            select(JourneySession, Journey)
            .join(Journey, Journey.id == JourneySession.journey_id)
            .where(
                JourneySession.profile_id == profile.id,
                JourneySession.status == "in_progress",
                JourneySession.last_activity_at >= now - CONTINUE_WINDOW,
                *([Journey.node_id.not_in(_blocked(blocked))] if blocked else []),
            )
            .order_by(JourneySession.last_activity_at.desc())
            .limit(1)
        )
    ).all()
    for s, j in open_sessions:
        pool.append(
            Recommendation(
                type="continue",
                priority=100,
                reason_code="continue_journey",
                params={"title": j.title},
                journey_id=j.id,
                session_id=s.id,
                node_id=j.node_id,
            )
        )

    rows = (
        await session.execute(
            select(Mastery, Node)
            .join(Node, Node.id == Mastery.skill_id)
            .where(
                Mastery.profile_id == profile.id,
                Mastery.evidence_count > 0,
                Node.status == "active",
                *([~Node.categories.overlap(blocked)] if blocked else []),
            )
        )
    ).all()
    states: dict[UUID, str] = {}
    for row, node in rows:
        st = m.with_decay(state_from_row(row), today, now)
        states[row.skill_id] = st.state
        practised_today = st.last_evidence_date == today
        if st.state in ("mastered", "fading"):
            r = m.recall_now(st, today)
            if r is not None and (st.state == "fading" or r < m.DUE_RECALL) and not practised_today:
                days = (today - (st.last_evidence_date or today)).days
                pool.append(
                    Recommendation(
                        type="review",
                        priority=round(70 + 30 * (m.DUE_RECALL - min(r, m.DUE_RECALL)) / m.DUE_RECALL, 2),
                        reason_code="review_due",
                        params={"skill": node.title, "daysSince": days},
                        node_id=node.id,
                        subject_code=node.subject_code,
                    )
                )
        elif st.last_evidence_at and now - st.last_evidence_at <= PRACTISE_WINDOW and not practised_today:
            pool.append(
                Recommendation(
                    type="practise",
                    priority=round(60 + (80 - float(row.score)) / 4, 2),
                    reason_code="practise_shaky" if row.score < 50 else "practise_nearly",
                    params={"skill": node.title, "score": float(row.score)},
                    node_id=node.id,
                    subject_code=node.subject_code,
                )
            )

    pool.extend(await _next_skills(session, profile, states, blocked))
    return _select(pool)


async def _next_skills(
    session: AsyncSession, profile: LearnerProfile, states: dict[UUID, str], blocked: list[str]
) -> list[Recommendation]:
    """Skills not started whose prerequisites are all mastered or fading, in the class range ±1."""
    query = select(Node).where(Node.kind == "skill", Node.status == "active")
    if blocked:
        query = query.where(~Node.categories.overlap(blocked))
    if profile.class_level is not None:
        lo, hi = profile.class_level - 1, profile.class_level + 1
        query = query.where(
            or_(Node.class_min.is_(None), Node.class_min <= hi), or_(Node.class_max.is_(None), Node.class_max >= lo)
        )
    candidates = [n for n in (await session.execute(query.limit(500))).scalars() if n.id not in states]
    if not candidates:
        return []
    ids = [n.id for n in candidates]
    edges = (
        await session.execute(
            select(NodeEdge.to_node, NodeEdge.from_node).where(
                NodeEdge.relation == "prerequisite", NodeEdge.to_node.in_(ids)
            )
        )
    ).all()
    prereqs: dict[UUID, list[UUID]] = {}
    for to_node, from_node in edges:
        prereqs.setdefault(to_node, []).append(from_node)

    out: list[Recommendation] = []
    for n in candidates:
        needed = prereqs.get(n.id, [])
        done = [p for p in needed if states.get(p) in ("mastered", "fading")]
        if len(done) < len(needed):
            continue
        out.append(
            Recommendation(
                type="next",
                priority=55 + 5 * (len(done) / len(needed) if needed else 1.0),
                reason_code="next_skill",
                params={"skill": n.title, "prerequisites": len(needed)},
                node_id=n.id,
                subject_code=n.subject_code,
            )
        )
    return out


def _select(pool: list[Recommendation]) -> list[Recommendation]:
    """Top 5 by priority with at most 1 `continue` and 2 `review`; a third item from one subject
    in the list loses 15 points (§9.2)."""
    chosen: list[Recommendation] = []
    remaining = list(pool)
    caps = {"continue": 1, "review": MAX_REVIEW}
    while remaining and len(chosen) < MAX_RECOMMENDATIONS:
        per_subject = Counter(c.subject_code for c in chosen if c.subject_code)
        ranked = sorted(
            remaining,
            key=lambda r, seen=per_subject: (
                -(r.priority - (SUBJECT_PENALTY if r.subject_code and seen[r.subject_code] >= 2 else 0)),
                str(r.node_id),
            ),
        )
        pick = next((r for r in ranked if sum(c.type == r.type for c in chosen) < caps.get(r.type, 99)), None)
        if pick is None:
            break
        remaining.remove(pick)
        chosen.append(pick)
    return chosen
