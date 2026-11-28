"""Time helpers. Business dates (quotas, goals, age bands) are India dates."""

from __future__ import annotations

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def utcnow() -> datetime:
    return datetime.now(UTC)


def ist_today(now: datetime | None = None) -> date:
    return (now or utcnow()).astimezone(IST).date()


def add_years(d: date, years: int) -> date:
    """`d` plus whole years. 29 February becomes 28 February in a non-leap target year;
    `date.replace(year=...)` would raise ValueError instead (review F7)."""
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(year=d.year + years, day=28)
