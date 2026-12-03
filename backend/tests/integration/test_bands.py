"""Integration tests: the nightly age-band refresh (BR-ACC-4, BR-ACC-5 gap)."""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient

from balkadu.modules.family.bands import clamp_time_limit, refresh_bands
from balkadu.modules.identity.sms import CaptureSmsSender
from balkadu.platform.timeutil import ist_today
from tests.integration.journey_fixtures import learner, sql
from tests.integration.test_learner_login_security import _pin_child

pytestmark = pytest.mark.integration


def _years_on(years: int) -> date:
    t = ist_today()
    return date(t.year + years, 6, 15)


async def _refresh(client: AsyncClient, today: date) -> Any:
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        result = await refresh_bands(s, today)
        await s.commit()
    return result


def test_time_limit_is_clamped_into_the_new_band() -> None:
    assert clamp_time_limit("13-17", None) is None  # teens may have no limit
    assert clamp_time_limit("9-12", None) == 60  # younger bands need one
    assert clamp_time_limit("9-12", 5) == 15 and clamp_time_limit("9-12", 500) == 180
    assert clamp_time_limit("13-17", 10) == 10


async def test_nothing_moves_when_nothing_changed(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    await learner(client, sms, notice_id, band="9-12")
    result = await _refresh(client, ist_today())
    assert result.moved == 0 and result.needs_adult_conversion == 0


async def test_child_moves_up_a_band_and_gets_the_new_defaults(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    child = await learner(client, sms, notice_id, band="9-12")
    result = await _refresh(client, _years_on(3))  # aged 13
    assert [(str(i), a, b) for i, a, b in result.changes] == [(child["id"], "9-12", "13-17")]
    row = (await sql(client, "SELECT current_band, access_mode FROM family.learner_profiles")).one()
    assert (row.current_band, row.access_mode) == ("13-17", "child_mode")
    ctl = (
        await sql(
            client,
            "SELECT ai_followups_per_day, generations_enabled, generations_per_day, daily_time_limit_min "
            "FROM controls.child_controls",
        )
    ).one()
    assert (ctl.ai_followups_per_day, ctl.generations_enabled, ctl.generations_per_day) == (5, True, 3)
    assert ctl.daily_time_limit_min == 60  # kept, within the new range
    audit = (
        await sql(client, "SELECT count(*) FROM platform.audit_log WHERE action = 'profile.band_changed'")
    ).scalar_one()
    assert audit == 1
    assert (await _refresh(client, _years_on(3))).moved == 0  # idempotent


async def test_pin_login_ends_at_thirteen(client: AsyncClient, sms: CaptureSmsSender, notice_id: str) -> None:
    child = await _pin_child(client, sms, notice_id)
    assert (await sql(client, "SELECT count(*) FROM identity.learner_credentials")).scalar_one() == 1
    await _refresh(client, _years_on(3))
    row = (
        await sql(client, "SELECT current_band, access_mode FROM family.learner_profiles WHERE id = :p", p=child["id"])
    ).one()
    assert (row.current_band, row.access_mode) == ("13-17", "child_mode")
    assert (await sql(client, "SELECT count(*) FROM identity.learner_credentials")).scalar_one() == 0


async def test_turning_eighteen_is_counted_not_converted(
    client: AsyncClient, sms: CaptureSmsSender, notice_id: str
) -> None:
    child = await learner(client, sms, notice_id, band="13-17")
    result = await _refresh(client, _years_on(5))  # aged 20
    assert result.moved == 0 and result.needs_adult_conversion == 1
    band = (
        await sql(client, "SELECT current_band FROM family.learner_profiles WHERE id = :p", p=UUID(child["id"]))
    ).scalar_one()
    assert band == "13-17"
