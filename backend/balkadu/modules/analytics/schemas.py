"""Analytics summary DTOs (staff)."""

from __future__ import annotations

from datetime import date

from balkadu.platform.schema import ApiModel


class DayCount(ApiModel):
    date: date
    count: int


class AnalyticsSummary(ApiModel):
    period_start: date
    period_end: date
    events: dict[str, list[DayCount]]  # per event name, per IST day
    totals: dict[str, int]
    active_learners: int
    returning_learners: int  # seen on two or more different days in the period
