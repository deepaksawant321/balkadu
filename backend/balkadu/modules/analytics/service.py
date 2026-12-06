"""First-party product events (PRD §10.2; DEVELOPMENT_PLAN increment 7 item 4).

Pseudonymous and free of text: a profile id, band, language and a few small props, written from the
server in the request's own transaction, so an event exists only if the thing it describes happened.
No third-party SDKs. Rows are deleted with the profile by the erasure job."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from balkadu.modules.analytics.schemas import AnalyticsSummary, DayCount
from balkadu.modules.family.models import LearnerProfile
from balkadu.platform.timeutil import IST, ist_today, utcnow

_ROLE = {"5-8": "child", "9-12": "child", "13-17": "teen", "18+": "adult"}


async def track(session: AsyncSession, name: str, profile: LearnerProfile, **props: Any) -> None:
    await session.execute(
        text(
            "INSERT INTO analytics.events (occurred_at, event_name, profile_id, account_role, age_band, language, "
            "channel, client, props) VALUES (:t, :n, :p, :r, :b, :l, 'consumer', 'server', CAST(:props AS jsonb))"
        ),
        {
            "t": utcnow(),
            "n": name,
            "p": profile.id,
            "r": _ROLE[profile.current_band],
            "b": profile.current_band,
            "l": profile.preferred_language,
            "props": json.dumps({k: v for k, v in props.items() if v is not None}, default=str),
        },
    )


async def summary(session: AsyncSession, days: int) -> AnalyticsSummary:
    """Events per IST day for the last `days` days, active learners, and learners seen on two or more days."""
    end = ist_today()
    start = end - timedelta(days=days - 1)
    lo = datetime.combine(start, datetime.min.time(), tzinfo=IST)
    rows = (
        await session.execute(
            text(
                "SELECT (received_at AT TIME ZONE 'Asia/Kolkata')::date AS day, event_name, count(*) AS n "
                "FROM analytics.events WHERE received_at >= :lo GROUP BY 1, 2 ORDER BY 1, 2"
            ),
            {"lo": lo},
        )
    ).all()
    learners = (
        await session.execute(
            text(
                "SELECT count(DISTINCT profile_id) AS active, count(*) FILTER (WHERE days >= 2) AS returning FROM ("
                "  SELECT profile_id, count(DISTINCT (received_at AT TIME ZONE 'Asia/Kolkata')::date) AS days "
                "  FROM analytics.events WHERE received_at >= :lo AND profile_id IS NOT NULL GROUP BY profile_id) x"
            ),
            {"lo": lo},
        )
    ).one()
    by_event: dict[str, list[DayCount]] = {}
    for day, name, n in rows:
        by_event.setdefault(name, []).append(DayCount(date=day, count=n))
    return AnalyticsSummary(
        period_start=start,
        period_end=end,
        events=by_event,
        totals={k: sum(c.count for c in v) for k, v in by_event.items()},
        active_learners=int(learners.active or 0),
        returning_learners=int(learners.returning or 0),
    )
