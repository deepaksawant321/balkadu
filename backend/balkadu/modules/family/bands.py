"""Nightly band refresh: children cross age-band boundaries as they grow (BR-ACC-4).

`current_band` is set at creation, so this job moves it. What changes with the band:
- the access mode: a 9-12 PIN login ends at 13 (teens use a password, set by the parent), so the
  PIN credential and the child's sessions are removed and the parent sets up a teen login;
- the controls: the daily limit is clamped into the new band's range; entering 13-17 turns on that
  band's AI defaults (they were off under D-012); a parent's blocked categories are kept;
- 18th birthday: not handled here (BR-ACC-5 conversion workflow is not built). The profile keeps
  its band and is counted, so it is visible rather than silently wrong."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from uuid import UUID

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.family import policy
from balkadu.modules.family.models import ChildControls
from balkadu.platform.audit import audit
from balkadu.platform.timeutil import ist_today

log = structlog.get_logger(__name__)


@dataclass
class BandRefresh:
    moved: int = 0
    needs_adult_conversion: int = 0
    changes: list[tuple[UUID, str, str]] = field(default_factory=list)


def clamp_time_limit(band: str, limit: int | None) -> int | None:
    caps = policy.BAND_CAPS[band]
    if limit is None:
        return policy.DEFAULT_CONTROLS[band].daily_time_limit_min if caps.time_limit_required else None
    return min(max(limit, caps.min_time_limit_min), caps.max_time_limit_min)


async def refresh_bands(session: AsyncSession, today: date | None = None) -> BandRefresh:
    today = today or ist_today()
    result = BandRefresh()
    rows = (
        await session.execute(
            text(
                "SELECT id, current_band, access_mode, family.age_band_for(birth_year, birth_month, :d) AS band "
                "FROM family.learner_profiles WHERE kind = 'child' "
                "AND current_band <> family.age_band_for(birth_year, birth_month, :d) ORDER BY id"
            ),
            {"d": today},
        )
    ).all()
    for row in rows:
        if row.band == "18+":
            result.needs_adult_conversion += 1
            log.warning("child_turned_18_needs_conversion", profile_id=str(row.id))
            continue
        if row.band not in policy.BAND_CAPS:  # under-5 cannot happen as time moves forward
            continue
        await _move(session, row.id, row.current_band, row.band, row.access_mode)
        result.moved += 1
        result.changes.append((row.id, row.current_band, row.band))
    return result


async def _move(session: AsyncSession, profile_id: UUID, old: str, new: str, access_mode: str) -> None:
    mode = access_mode
    if new == "13-17" and access_mode == "pin_login":
        mode = "child_mode"
        await session.execute(text("DELETE FROM identity.learner_credentials WHERE profile_id = :p"), {"p": profile_id})
        await session.execute(
            text(
                "UPDATE identity.sessions SET revoked_at = now(), revoke_reason = 'admin' "
                "WHERE learner_profile_id = :p AND revoked_at IS NULL"
            ),
            {"p": profile_id},
        )
    await session.execute(
        text("UPDATE family.learner_profiles SET current_band = :b, access_mode = :m WHERE id = :p"),
        {"b": new, "m": mode, "p": profile_id},
    )
    controls = await session.get(ChildControls, profile_id)
    if controls is not None:
        controls.daily_time_limit_min = clamp_time_limit(new, controls.daily_time_limit_min)
        if new == "13-17":
            d = policy.DEFAULT_CONTROLS["13-17"]
            controls.ai_followups_per_day = d.ai_followups_per_day
            controls.generations_enabled = d.generations_enabled
            controls.generations_per_day = d.generations_per_day
    await audit(
        session,
        actor_type="job",
        actor_ref=None,
        action="profile.band_changed",
        resource_type="learner_profile",
        resource_ref=profile_id,
        metadata={"from": old, "to": new},
    )
    log.info("profile_band_changed", profile_id=str(profile_id), old=old, new=new)
