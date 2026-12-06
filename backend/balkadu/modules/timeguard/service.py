"""Time accounting and the daily limit (PRD US-M7-01, FR-M7-02; BR-TIM).

Active time is reported by the app's heartbeat (a few seconds at a time while a lesson is open)
and stored per IST day in `metering.daily_usage`. The parent's limit comes from
`controls.child_controls` on every call, so a change applies on the child's next request.
At the limit no new lesson can start ("wind-down": a lesson already open may be finished); a parent
can extend that day with their PIN. Adults and profiles without a limit are never blocked."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.family.models import ChildControls, LearnerProfile
from balkadu.modules.identity import service as identity
from balkadu.modules.identity.schemas import AuthContext
from balkadu.modules.timeguard.schemas import TimeStatus
from balkadu.platform.config import Settings
from balkadu.platform.errors import Forbidden
from balkadu.platform.timeutil import ist_today

WIND_DOWN_SECONDS = 300  # the app starts winding down five minutes before the limit
MAX_HEARTBEAT_SECONDS = 60
MAX_EXTENSION_MINUTES = 60
MAX_EXTRA_SECONDS = 4 * 3600


@dataclass(frozen=True)
class Usage:
    active_seconds: int = 0
    extra_seconds: int = 0


def status_from(limit_min: int | None, usage: Usage) -> TimeStatus:
    if limit_min is None:
        return TimeStatus(
            limit_minutes=None,
            used_seconds=usage.active_seconds,
            extra_seconds=0,
            remaining_seconds=None,
            wind_down=False,
            limit_reached=False,
        )
    remaining = max(0, limit_min * 60 + usage.extra_seconds - usage.active_seconds)
    return TimeStatus(
        limit_minutes=limit_min,
        used_seconds=usage.active_seconds,
        extra_seconds=usage.extra_seconds,
        remaining_seconds=remaining,
        wind_down=0 < remaining <= WIND_DOWN_SECONDS,
        limit_reached=remaining == 0,
    )


async def _usage(session: AsyncSession, profile_id: UUID, day: date) -> Usage:
    row = (
        await session.execute(
            text(
                "SELECT active_seconds, extra_seconds FROM metering.daily_usage "
                "WHERE profile_id = :p AND usage_date = :d"
            ),
            {"p": profile_id, "d": day},
        )
    ).first()
    return Usage(row.active_seconds, row.extra_seconds) if row else Usage()


async def _limit(session: AsyncSession, profile: LearnerProfile) -> int | None:
    if profile.kind == "self":
        return None
    controls = await session.get(ChildControls, profile.id)
    return controls.daily_time_limit_min if controls is not None else None


async def status(session: AsyncSession, profile: LearnerProfile) -> TimeStatus:
    day = ist_today()
    return status_from(await _limit(session, profile), await _usage(session, profile.id, day))


async def heartbeat(session: AsyncSession, profile: LearnerProfile, seconds: int) -> TimeStatus:
    """Add `seconds` of active time (at most one minute per report) and return the new status."""
    day = ist_today()
    await session.execute(
        text(
            "INSERT INTO metering.daily_usage (profile_id, usage_date, active_seconds) VALUES (:p, :d, :s) "
            "ON CONFLICT (profile_id, usage_date) DO UPDATE "
            "SET active_seconds = LEAST(86400, metering.daily_usage.active_seconds + :s), updated_at = now()"
        ),
        {"p": profile.id, "d": day, "s": min(max(seconds, 0), MAX_HEARTBEAT_SECONDS)},
    )
    return status_from(await _limit(session, profile), await _usage(session, profile.id, day))


async def require_time_left(session: AsyncSession, profile: LearnerProfile) -> None:
    """Called before a new lesson starts; a lesson already open is never cut off."""
    st = await status(session, profile)
    if st.limit_reached:
        raise Forbidden(
            "Today's learning time is used up. Ask a parent to extend it, or come back tomorrow.",
            code="time_limit_reached",
        )


async def extend_today(
    session: AsyncSession, settings: Settings, ctx: AuthContext, profile: LearnerProfile, pin: str, minutes: int
) -> TimeStatus:
    """A guardian's PIN adds `minutes` to today's limit (US-M7-01 AC1). Not for adults or profiles
    without a limit: there is nothing to extend."""
    if await _limit(session, profile) is None:
        raise Forbidden("There is no daily limit to extend.", code="no_time_limit")
    account_id = ctx.account_id if ctx.kind == "account" else profile.owner_account_id
    assert account_id is not None
    await identity.verify_parent_pin(session, settings, account_id, pin)
    day = ist_today()
    await session.execute(
        text(
            "INSERT INTO metering.daily_usage (profile_id, usage_date, extra_seconds) VALUES (:p, :d, :s) "
            "ON CONFLICT (profile_id, usage_date) DO UPDATE "
            "SET extra_seconds = LEAST(:cap, metering.daily_usage.extra_seconds + :s), updated_at = now()"
        ),
        {"p": profile.id, "d": day, "s": minutes * 60, "cap": MAX_EXTRA_SECONDS},
    )
    return await status(session, profile)
