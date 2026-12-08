"""Journey library (PRD M2; AI_ARCHITECTURE §3.5): storage, staff authoring and publishing,
library lookup and the learner's view.

Storage: `journey_versions.content` holds the learner-safe step structure; practice items
(with their answer keys) are rows in `content.items`. Versions are immutable; publishing
points `journeys.current_version` at one."""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import case, func, or_, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.content.journey_schema import (
    SCHEMA_VERSION,
    ExplainBackPrompt,
    FillBlankItem,
    FlashcardItem,
    JourneyContent,
    MatchingItem,
    McqItem,
    validate_for_band,
)
from balkadu.modules.content.library_schemas import (
    ItemView,
    JourneyAdminRow,
    JourneyAdminView,
    JourneyCreate,
    JourneySummary,
    JourneyVersionInfo,
    JourneyView,
    StepView,
)
from balkadu.modules.content.models import Item, Journey, JourneyVersion, Node, ReviewTask
from balkadu.modules.identity.schemas import AuthContext
from balkadu.platform.audit import audit
from balkadu.platform.errors import Conflict, NotFound, Unprocessable
from balkadu.platform.timeutil import utcnow

UNDER_13 = frozenset({"5-8", "9-12"})
POPULAR_REVIEW_THRESHOLD = 3  # BR-CNT-5


# =============================================================================
# Helpers
# =============================================================================
def _camel(key: str) -> str:
    head, *rest = key.split("_")
    return head + "".join(p.title() for p in rest)


def camelize(value: Any) -> Any:
    if isinstance(value, dict):
        return {_camel(k): camelize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [camelize(v) for v in value]
    return value


def shuffled_order(profile_id: UUID, item_id: UUID, n: int) -> list[int]:
    """A stable per-(learner, item) permutation (§5.2). Scoring must use the same function to
    map a chosen display position back to the stored option."""
    seed = int.from_bytes(hashlib.sha256(f"{profile_id}:{item_id}".encode()).digest()[:8], "big")
    order = list(range(n))
    random.Random(seed).shuffle(order)  # noqa: S311 - presentation order, not security
    return order


def ai_label(source: str, ai_made: bool) -> str | None:
    if not ai_made:
        return None
    return "ai_reviewed" if source == "library_reviewed" else "ai"


# =============================================================================
# Storage: JourneyContent <-> steps + item rows
# =============================================================================
def _steps(content: JourneyContent, item_count: int) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = [
        {"kind": "discover", "hook": content.hook},
        {"kind": "understand", "cards": [c.model_dump(exclude_none=True) for c in content.cards]},
    ]
    if content.visuals:
        steps.append({"kind": "visualise", "visuals": [v.model_dump(exclude_none=True) for v in content.visuals]})
    steps.append({"kind": "practise", "item_positions": list(range(1, len(content.items) + 1))})
    if content.create_prompt is not None:
        steps.append({"kind": "create", "item_positions": [item_count]})
    steps.append({"kind": "evaluate", "recap": content.recap})
    steps.append({"kind": "recommend"})
    return steps


def _item_row(item: Any, position: int) -> dict[str, Any]:
    base = {"position": position, "difficulty": item.difficulty, "hints": list(getattr(item, "hints", []))}
    if isinstance(item, McqItem):
        return base | {
            "activity_type": "mcq",
            "prompt": {"stem": item.stem, "options": item.options},
            "answer_key": {
                "correct_index": item.correct_index,
                "distractor_rationales": item.distractor_rationales,
                "math_check": item.math_check,
            },
            "explanation": {"text": item.explanation},
        }
    if isinstance(item, MatchingItem):
        return base | {
            "activity_type": "matching",
            "prompt": {"instruction": item.instruction, "left": [p.left for p in item.pairs]},
            "answer_key": {"pairs": [[p.left, p.right] for p in item.pairs]},
            "explanation": {"text": item.explanation},
        }
    if isinstance(item, FillBlankItem):
        return base | {
            "activity_type": "fill_blank",
            "prompt": {"sentence": item.sentence, "answer_kind": item.answer_kind, "unit": item.unit},
            "answer_key": {"accepted": item.accepted, "tolerance": item.tolerance, "math_check": item.math_check},
            "explanation": {"text": item.explanation},
        }
    if isinstance(item, FlashcardItem):
        return base | {"activity_type": "flashcard", "prompt": {"front": item.front, "back": item.back}}
    assert isinstance(item, ExplainBackPrompt)
    return base | {
        "activity_type": "explain_back",
        "prompt": {"question": item.question},
        "rubric": {"key_ideas": item.rubric_key_ideas, "exemplar_answer": item.exemplar_answer},
    }


def _content_from_rows(version: JourneyVersion, items: list[Item]) -> JourneyContent:
    """Rebuild the authored document from a stored version (for staff writing the next one)."""
    steps = {s["kind"]: s for s in version.content["steps"]}
    practise: list[dict[str, Any]] = []
    create: dict[str, Any] | None = None
    for it in sorted(items, key=lambda i: i.position):
        p, k = it.prompt, it.answer_key or {}
        common = {"difficulty": it.difficulty}
        expl = {"hints": it.hints, "explanation": (it.explanation or {}).get("text", "")}
        if it.activity_type == "mcq":
            practise.append({"type": "mcq", **p, **k, **expl, **common})
        elif it.activity_type == "matching":
            pairs = [{"left": left, "right": right} for left, right in k["pairs"]]
            practise.append({"type": "matching", "instruction": p["instruction"], "pairs": pairs, **expl, **common})
        elif it.activity_type == "fill_blank":
            practise.append({"type": "fill_blank", **p, **k, **expl, **common})
        elif it.activity_type == "flashcard":
            practise.append({"type": "flashcard", **p, **common})
        else:
            rubric = it.rubric or {}
            create = {
                "type": "explain_back",
                "question": p["question"],
                "rubric_key_ideas": rubric.get("key_ideas", []),
                "exemplar_answer": rubric.get("exemplar_answer", ""),
                **common,
            }
    return JourneyContent.model_validate(
        {
            "title": version.content["title"],
            "learning_objective": version.content["learning_objective"],
            "hook": steps["discover"]["hook"],
            "cards": steps["understand"]["cards"],
            "visuals": steps.get("visualise", {}).get("visuals", []),
            "items": practise,
            "create_prompt": create,
            "recap": steps["evaluate"]["recap"],
            "estimated_minutes": version.content["estimated_minutes"],
        }
    )


async def _store_version(
    session: AsyncSession,
    journey: Journey,
    version: int,
    content: JourneyContent,
    *,
    author: UUID | None,
    prompt_task: str | None = None,
    prompt_version: str | None = None,
    model: str | None = None,
    validation_summary: dict[str, Any] | None = None,
    verified_positions: frozenset[int] = frozenset(),
    skill_id: UUID | None = None,
) -> None:
    all_items: list[Any] = [*content.items]
    if content.create_prompt is not None:
        all_items.append(content.create_prompt)
    session.add(
        JourneyVersion(
            journey_id=journey.id,
            version=version,
            schema_version=SCHEMA_VERSION,
            content={
                "title": content.title,
                "learning_objective": content.learning_objective,
                "estimated_minutes": content.estimated_minutes,
                "steps": _steps(content, len(all_items)),
            },
            prompt_task=prompt_task,
            prompt_version=prompt_version,
            model=model,
            validation_summary=validation_summary or {"band_rules": "passed"},
            created_by_account=author,
        )
    )
    await session.flush()
    now = utcnow()
    for position, item in enumerate(all_items, 1):
        row = Item(journey_id=journey.id, journey_version=version, **_item_row(item, position))
        row.skill_id = skill_id
        if position in verified_positions and row.activity_type in ("mcq", "matching", "fill_blank"):
            row.key_status, row.verification_method, row.verified_at = "verified", "verifier_agreement", now
        session.add(row)
    await session.flush()


def _check_band(content: JourneyContent, band: str) -> None:
    problems = validate_for_band(content, band)
    if problems:
        raise Unprocessable(
            "The journey doesn't meet the rules for this age.", code="journey_invalid", extra={"problems": problems}
        )


# =============================================================================
# Staff authoring (admin API; audited)
# =============================================================================
async def create_journey(
    session: AsyncSession, ctx: AuthContext, data: JourneyCreate, request_id: str | None
) -> Journey:
    node = await session.get(Node, data.node_id)
    if node is None or node.status != "active":
        raise Unprocessable("Choose an active topic.", code="node_invalid")
    _check_band(data.content, data.age_band)
    journey = Journey(
        node_id=node.id,
        title=data.content.title,
        language=data.language,
        age_band=data.age_band,
        difficulty=data.difficulty,
        source="staff_authored",
        estimated_minutes=data.content.estimated_minutes,
    )
    session.add(journey)
    await session.flush()
    await _store_version(session, journey, 1, data.content, author=ctx.account_id)
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action="journey.created",
        resource_type="journey",
        resource_ref=journey.id,
        request_id=request_id,
    )
    return journey


@dataclass(frozen=True)
class Provenance:
    prompt_task: str
    prompt_version: str
    model: str


LOW_CONFIDENCE = 0.8  # [A] generated journeys the verifier was less sure about go to a reviewer


async def queue_review(session: AsyncSession, journey_id: UUID, version: int, reason: str, priority: int) -> None:
    """Put a journey version in front of a reviewer. One open task per version; a second reason
    for the same version leaves the first task as it is."""
    await session.execute(
        text(
            "INSERT INTO content.review_tasks (journey_id, journey_version, reason, priority) "
            "VALUES (:j, :v, :r, :p) ON CONFLICT (journey_id, journey_version) "
            "WHERE status IN ('open','in_progress') DO NOTHING"
        ),
        {"j": journey_id, "v": version, "r": reason, "p": priority},
    )


MATCHABLE_SKILLS = 60  # [A] replace with a nearest-by-embedding shortlist when the graph outgrows it
CLASSES_BY_BAND = {"13-17": (8, 12)}  # adults: any class


async def skills_for_matching(session: AsyncSession, topic_node_id: UUID, band: str) -> list[Node]:
    """Active skills a new lesson under `topic_node_id` may be tagged with: same subject, and a
    class range that fits the learner's age."""
    topic = await session.get(Node, topic_node_id)
    if topic is None:
        return []
    stmt = select(Node).where(Node.kind == "skill", Node.status == "active", Node.subject_code == topic.subject_code)
    if band in CLASSES_BY_BAND:
        lo, hi = CLASSES_BY_BAND[band]
        stmt = stmt.where(
            or_(Node.class_min.is_(None), Node.class_min <= hi), or_(Node.class_max.is_(None), Node.class_max >= lo)
        )
    return list((await session.execute(stmt.order_by(Node.code).limit(MATCHABLE_SKILLS))).scalars())


async def store_generated(
    session: AsyncSession,
    *,
    node_id: UUID,
    band: str,
    language: str,
    difficulty: int,
    content: JourneyContent,
    provenance: Provenance,
    verified_positions: frozenset[int],
    validation_summary: dict[str, Any],
    confidence: float | None,
    skill_id: UUID | None = None,
) -> Journey:
    """Store an AI-generated journey that passed automated validation as `library_auto`,
    published for reuse by later learners of the same band (FR-M2-05). The database refuses
    this for under-13 bands (D-012). Popular ones enter human review (BR-CNT-5)."""
    now = utcnow()
    journey = Journey(
        node_id=node_id,
        title=content.title,
        language=language,
        age_band=band,
        difficulty=difficulty,
        source="library_auto",
        estimated_minutes=content.estimated_minutes,
        confidence=confidence,
    )
    session.add(journey)
    await session.flush()
    await _store_version(
        session,
        journey,
        1,
        content,
        author=None,
        prompt_task=provenance.prompt_task,
        prompt_version=provenance.prompt_version,
        model=provenance.model,
        validation_summary=validation_summary,
        verified_positions=verified_positions,
        skill_id=skill_id,
    )
    journey.current_version = 1
    journey.status = "published"
    journey.published_at = now
    await session.flush()
    if confidence is not None and confidence < LOW_CONFIDENCE:
        await queue_review(session, journey.id, 1, "low_confidence", 2)
    return journey


async def _journey(session: AsyncSession, journey_id: UUID, *, lock: bool = False) -> Journey:
    journey = await session.get(Journey, journey_id, with_for_update=lock)
    if journey is None:
        raise NotFound("Journey not found.", code="journey_not_found")
    return journey


async def add_version(
    session: AsyncSession, ctx: AuthContext, journey_id: UUID, content: JourneyContent, request_id: str | None
) -> int:
    journey = await _journey(session, journey_id, lock=True)
    _check_band(content, journey.age_band)
    latest = await session.scalar(
        select(func.max(JourneyVersion.version)).where(JourneyVersion.journey_id == journey.id)
    )
    version = (latest or 0) + 1
    await _store_version(session, journey, version, content, author=ctx.account_id)
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action="journey.version_added",
        resource_type="journey",
        resource_ref=journey.id,
        request_id=request_id,
        metadata={"version": version},
    )
    return version


async def publish(
    session: AsyncSession, ctx: AuthContext, journey_id: UUID, version: int, request_id: str | None
) -> Journey:
    """A reviewer publishing a version is the human review (BR-CNT-1/2): the journey becomes
    `library_reviewed` and its answer keys are marked verified by a human (BR-CNT-3).
    Explain-back prompts stay unverified (graded by rubric), and flashcards are never scored."""
    journey = await _journey(session, journey_id, lock=True)
    jv = await session.get(JourneyVersion, (journey.id, version))
    if jv is None:
        raise NotFound("Version not found.", code="version_not_found")
    now = utcnow()
    await session.execute(
        update(Item)
        .where(
            Item.journey_id == journey.id,
            Item.journey_version == version,
            Item.activity_type.in_(("mcq", "matching", "fill_blank")),
            Item.key_status == "unverified",
        )
        .values(key_status="verified", verification_method="human", verified_at=now)
    )
    journey.current_version = version
    journey.title = jv.content["title"]
    journey.estimated_minutes = jv.content["estimated_minutes"]
    journey.source = "library_reviewed"
    journey.status = "published"
    journey.published_at = now
    journey.unpublished_at = None
    await session.flush()
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action="journey.published",
        resource_type="journey",
        resource_ref=journey.id,
        request_id=request_id,
        metadata={"version": version},
    )
    return journey


async def unpublish(
    session: AsyncSession, ctx: AuthContext, journey_id: UUID, reason: str, request_id: str | None
) -> Journey:
    """BR-CNT-6: wrong content comes down at once. Open sessions keep their pinned version, so a
    learner mid-journey sees "This lesson is being improved" rather than losing progress."""
    journey = await _journey(session, journey_id, lock=True)
    if journey.status != "published":
        raise Conflict("Only published journeys can be unpublished.", code="not_published")
    journey.status = "unpublished"
    journey.unpublished_at = utcnow()
    await session.flush()
    await audit(
        session,
        actor_type="account",
        actor_ref=ctx.account_id,
        action="journey.unpublished",
        resource_type="journey",
        resource_ref=journey.id,
        request_id=request_id,
        reason_code=reason,
    )
    return journey


async def admin_list(
    session: AsyncSession, *, node_id: UUID | None, status: str | None, limit: int = 100
) -> list[JourneyAdminRow]:
    """Journeys in any state for staff, newest first, optionally for one skill or one status."""
    stmt = select(Journey)
    if node_id:
        stmt = stmt.where(Journey.node_id == node_id)
    if status:
        stmt = stmt.where(Journey.status == status)
    stmt = stmt.order_by(Journey.created_at.desc()).limit(limit)
    return [
        JourneyAdminRow(
            id=j.id,
            node_id=j.node_id,
            title=j.title,
            language=j.language,
            band=j.age_band,
            difficulty=j.difficulty,
            source=j.source,
            status=j.status,
            current_version=j.current_version,
            request_count=j.request_count,
        )
        for j in (await session.execute(stmt)).scalars()
    ]


async def admin_view(session: AsyncSession, journey_id: UUID) -> JourneyAdminView:
    journey = await _journey(session, journey_id)
    versions = list(
        (
            await session.execute(
                select(JourneyVersion).where(JourneyVersion.journey_id == journey.id).order_by(JourneyVersion.version)
            )
        ).scalars()
    )
    latest = versions[-1]
    items = list(
        (
            await session.execute(
                select(Item).where(Item.journey_id == journey.id, Item.journey_version == latest.version)
            )
        ).scalars()
    )
    return JourneyAdminView(
        id=journey.id,
        node_id=journey.node_id,
        title=journey.title,
        language=journey.language,
        band=journey.age_band,
        difficulty=journey.difficulty,
        source=journey.source,
        status=journey.status,
        current_version=journey.current_version,
        request_count=journey.request_count,
        published_at=journey.published_at,
        versions=[
            JourneyVersionInfo(version=v.version, created_at=v.created_at, ai_made=v.model is not None)
            for v in versions
        ],
        latest_content=_content_from_rows(latest, items),
    )


# =============================================================================
# Learner side: lookup, catalogue, view
# =============================================================================
@dataclass(frozen=True)
class LearnerFilter:
    """Who the content is for. Journeys are levelled per band, so the band must match exactly."""

    profile_id: UUID
    band: str
    language: str
    blocked: tuple[str, ...] = ()  # parent-blocked categories (Q-19)


def _blocked_nodes(f: LearnerFilter):  # type: ignore[no-untyped-def]
    return select(Node.id).where(Node.categories.overlap(list(f.blocked)))


def _visible(f: LearnerFilter):  # type: ignore[no-untyped-def]
    conds = [Journey.status == "published", Journey.age_band == f.band, Journey.language.in_((f.language, "en"))]
    if f.band in UNDER_13:  # also enforced by a database CHECK (D-012); belt and braces
        conds.append(Journey.source == "library_reviewed")
    if f.blocked:
        conds.append(Journey.node_id.not_in(_blocked_nodes(f)))
    return conds


async def _ai_made(session: AsyncSession, journeys: list[Journey]) -> dict[UUID, bool]:
    if not journeys:
        return {}
    rows = await session.execute(
        select(JourneyVersion.journey_id, JourneyVersion.model).where(
            JourneyVersion.journey_id.in_([j.id for j in journeys]),
            JourneyVersion.version
            == func.coalesce(
                select(Journey.current_version).where(Journey.id == JourneyVersion.journey_id).scalar_subquery(), 0
            ),
        )
    )
    return {jid: model is not None for jid, model in rows}


def _summary(j: Journey, f: LearnerFilter, ai_made: bool) -> JourneySummary:
    return JourneySummary(
        id=j.id,
        node_id=j.node_id,
        title=j.title,
        language=j.language,
        band=j.age_band,
        difficulty=j.difficulty,
        estimated_minutes=j.estimated_minutes,
        ai_label=ai_label(j.source, ai_made),
        language_fallback=j.language != f.language,
    )


async def find_for_nodes(
    session: AsyncSession,
    f: LearnerFilter,
    node_ids: list[UUID],
    *,
    target_difficulty: int = 2,
    reviewed_only: bool = False,
    limit: int = 5,
) -> list[JourneySummary]:
    """Library-first lookup (FR-M2-03) by topic node. Prefers the learner's language, then the
    difficulty closest to the target (US-M2-02 AC2: ≤ 2 until mastery is known), then
    popularity. The node order given (best match first) wins over everything else."""
    if not node_ids:
        return []
    node_rank = case({nid: i for i, nid in enumerate(node_ids)}, value=Journey.node_id)
    stmt = select(Journey).where(*_visible(f), Journey.node_id.in_(node_ids))
    if reviewed_only:
        stmt = stmt.where(Journey.source == "library_reviewed")
    stmt = stmt.order_by(
        node_rank,
        (Journey.language == f.language).desc(),
        func.abs(Journey.difficulty - target_difficulty),
        Journey.request_count.desc(),
    ).limit(limit)
    journeys = list((await session.execute(stmt)).scalars())
    made = await _ai_made(session, journeys)
    return [_summary(j, f, made.get(j.id, False)) for j in journeys]


async def catalogue(
    session: AsyncSession, f: LearnerFilter, *, node_id: UUID | None, subject: str | None, limit: int = 50
) -> list[JourneySummary]:
    stmt = select(Journey).where(*_visible(f))
    if node_id is not None:
        stmt = stmt.where(Journey.node_id == node_id)
    if subject is not None:
        stmt = stmt.join(Node, Node.id == Journey.node_id).where(Node.subject_code == subject)
    stmt = stmt.order_by((Journey.language == f.language).desc(), Journey.title).limit(limit)
    journeys = list((await session.execute(stmt)).scalars())
    made = await _ai_made(session, journeys)
    # Hide an English copy when the learner's language has the same node covered.
    covered = {j.node_id for j in journeys if j.language == f.language}
    return [
        _summary(j, f, made.get(j.id, False)) for j in journeys if j.language == f.language or j.node_id not in covered
    ]


async def record_request(session: AsyncSession, journey_id: UUID) -> None:
    """Count a request; a popular auto-validated journey enters human review (BR-CNT-5)."""
    count, source, version = (
        await session.execute(
            update(Journey)
            .where(Journey.id == journey_id)
            .values(request_count=Journey.request_count + 1)
            .returning(Journey.request_count, Journey.source, Journey.current_version)
        )
    ).one()
    if source != "library_auto" or count < POPULAR_REVIEW_THRESHOLD or version is None:
        return
    open_task = await session.scalar(
        select(ReviewTask.id).where(ReviewTask.journey_id == journey_id, ReviewTask.status.in_(("open", "in_progress")))
    )
    if open_task is None:
        session.add(ReviewTask(journey_id=journey_id, journey_version=version, reason="popular", priority=2))


async def learner_view(
    session: AsyncSession,
    f: LearnerFilter,
    journey_id: UUID,
    *,
    version: int | None = None,
    pinned_versions: set[int] | None = None,
) -> JourneyView:
    """The current published version, or a version the learner has an open session on (so a
    journey unpublished or revised mid-way still opens where they left it)."""
    journey = await session.get(Journey, journey_id)
    if journey is None:
        raise NotFound("Journey not found.", code="journey_not_found")
    pinned = pinned_versions or set()
    wanted = version or journey.current_version
    visible = (
        journey.status == "published"
        and journey.age_band == f.band
        and journey.language in (f.language, "en")
        and (f.band not in UNDER_13 or journey.source == "library_reviewed")
        and not (f.blocked and journey.node_id in set((await session.execute(_blocked_nodes(f))).scalars()))
    )
    if wanted is None or not ((visible and wanted == journey.current_version) or wanted in pinned):
        raise NotFound("Journey not found.", code="journey_not_found")
    jv = await session.get(JourneyVersion, (journey.id, wanted))
    if jv is None:
        raise NotFound("Journey not found.", code="journey_not_found")
    items = list(
        (
            await session.execute(
                select(Item)
                .where(Item.journey_id == journey.id, Item.journey_version == wanted)
                .order_by(Item.position)
            )
        ).scalars()
    )
    return JourneyView(
        **_summary(journey, f, jv.model is not None).model_dump()
        | {"title": jv.content["title"], "estimated_minutes": jv.content["estimated_minutes"]},
        version=wanted,
        learning_objective=jv.content["learning_objective"],
        steps=[StepView.model_validate(camelize(s)) for s in jv.content["steps"]],
        items=[_item_view(it, f.profile_id) for it in items],
    )


def _item_view(it: Item, profile_id: UUID) -> ItemView:
    prompt = dict(it.prompt)
    if it.activity_type == "mcq":
        order = shuffled_order(profile_id, it.id, len(prompt["options"]))
        prompt["options"] = [prompt["options"][i] for i in order]
    elif it.activity_type == "matching":
        rights = [r for _, r in (it.answer_key or {}).get("pairs", [])]
        order = shuffled_order(profile_id, it.id, len(rights))
        prompt["right"] = [rights[i] for i in order]
    return ItemView(
        id=it.id,
        position=it.position,
        type=it.activity_type,  # type: ignore[arg-type]
        difficulty=it.difficulty,
        prompt=camelize({k: v for k, v in prompt.items() if v is not None}),
        hints=list(it.hints or []),
        scored=it.key_status == "verified" and it.invalidated_at is None and it.activity_type != "flashcard",
    )
