"""The API and the database must agree on age bands (consent and safety tiers depend on it)."""

from __future__ import annotations

from datetime import date

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from balkadu.platform.ages import age_band_for

pytestmark = pytest.mark.integration


async def test_python_and_sql_age_bands_match(client: AsyncClient) -> None:
    on_dates = [date(2026, 1, 1), date(2026, 6, 30), date(2026, 11, 28), date(2026, 12, 31)]
    cases = [(year, month, d) for year in range(2004, 2024) for month in (1, 6, 11, 12) for d in on_dates]
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        for year, month, d in cases:
            sql = (
                await s.execute(text("SELECT family.age_band_for(:y, :m, :d)"), {"y": year, "m": month, "d": d})
            ).scalar_one()
            assert sql == age_band_for(year, month, d), (year, month, d)


async def test_uuid_v7_is_time_ordered(client: AsyncClient) -> None:
    async with client.app.state.db.sessionmaker() as s:  # type: ignore[attr-defined]
        ids = (await s.execute(text("SELECT platform.uuid_generate_v7() FROM generate_series(1, 50)"))).scalars().all()
    assert all(str(u)[14] == "7" for u in ids)  # version nibble
    assert len(set(ids)) == 50
    prefixes = [str(u)[:13] for u in ids]  # 48-bit millisecond timestamp
    assert prefixes == sorted(prefixes)
