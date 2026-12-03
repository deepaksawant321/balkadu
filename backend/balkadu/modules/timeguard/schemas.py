"""Time-limit DTOs (S-KID time meter, parent extension)."""

from __future__ import annotations

from pydantic import Field

from balkadu.platform.schema import ApiModel


class TimeStatus(ApiModel):
    limit_minutes: int | None  # null: no daily limit
    used_seconds: int
    extra_seconds: int  # a parent's extension for today
    remaining_seconds: int | None
    wind_down: bool  # five minutes or less left: finish what you are doing
    limit_reached: bool  # no new lessons today


class Heartbeat(ApiModel):
    seconds: int = Field(ge=1, le=60)


class ExtendRequest(ApiModel):
    pin: str = Field(min_length=4, max_length=6, pattern=r"^\d{4,6}$")
    minutes: int = Field(ge=5, le=60)
