"""Learning-intelligence routes: mastery and recommendations per learner profile (FR-M4-04…08).

Read with `family.load_accessible`: the learner's own session, the owner or a guardian; anyone
else gets 404. Framing for parents is "educational evidence" (Q-8), not monitoring."""

from __future__ import annotations

from collections import Counter
from uuid import UUID

from fastapi import APIRouter

from balkadu.modules.family import service as family
from balkadu.modules.identity.deps import AuthDep
from balkadu.modules.intelligence import service
from balkadu.modules.intelligence.schemas import RecommendationsOut, SkillsOut
from balkadu.platform.deps import SessionDep

router = APIRouter(prefix="/api/v1/profiles", tags=["intelligence"])


@router.get("/{profile_id}/skills", response_model=SkillsOut, response_model_by_alias=True)
async def skills(profile_id: UUID, ctx: AuthDep, session: SessionDep) -> SkillsOut:
    profile = await family.load_accessible(session, ctx, profile_id)
    items = await service.list_skills(session, profile.id)
    return SkillsOut(skills=items, counts=dict(Counter(s.state for s in items)))


@router.get("/{profile_id}/recommendations", response_model=RecommendationsOut, response_model_by_alias=True)
async def recommendations(profile_id: UUID, ctx: AuthDep, session: SessionDep) -> RecommendationsOut:
    profile = await family.load_accessible(session, ctx, profile_id)
    return RecommendationsOut(recommendations=await service.recommend(session, profile))
