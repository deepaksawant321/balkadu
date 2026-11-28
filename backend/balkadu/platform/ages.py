"""Age and age-band rules. Mirrors family.age_years / family.age_band_for in SQL
(database/migrations/0002) so the API and the database agree.

Birth dates are known to month precision. The birthday is treated as the LAST
day of the birth month, so nobody is placed in an older band early
(conservative for consent and safety tiers)."""

from __future__ import annotations

from datetime import date
from typing import Literal

AgeBand = Literal["5-8", "9-12", "13-17", "18+"]
BandOrUnder5 = Literal["under-5", "5-8", "9-12", "13-17", "18+"]


def age_years(birth_year: int, birth_month: int, on: date) -> int:
    months = (on.year * 12 + on.month) - (birth_year * 12 + birth_month) - 1
    return months // 12


def age_band_for(birth_year: int, birth_month: int, on: date) -> BandOrUnder5:
    age = age_years(birth_year, birth_month, on)
    if age < 5:
        return "under-5"
    if age <= 8:
        return "5-8"
    if age <= 12:
        return "9-12"
    if age <= 17:
        return "13-17"
    return "18+"


def is_adult(birth_year: int, birth_month: int, on: date) -> bool:
    return age_years(birth_year, birth_month, on) >= 18
