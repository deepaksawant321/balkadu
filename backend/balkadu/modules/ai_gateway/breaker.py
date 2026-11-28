"""Circuit breaker per (provider, model) (AI_ARCHITECTURE §1.4 step 4).

Opens after `threshold` consecutive failures; after `cooldown_s` one trial call is let
through (half-open): success closes it, failure re-opens it. Per process, which is enough:
each Cloud Run instance protects itself and learns about outages within a few calls."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class _State:
    failures: int = 0
    opened_at: float | None = None
    trial_in_flight: bool = False


class CircuitBreaker:
    def __init__(self, threshold: int = 5, cooldown_s: float = 30.0, clock: Callable[[], float] = time.monotonic):
        self.threshold = threshold
        self.cooldown_s = cooldown_s
        self._clock = clock
        self._states: dict[tuple[str, str], _State] = {}

    def allow(self, provider: str, model: str) -> bool:
        st = self._states.setdefault((provider, model), _State())
        if st.opened_at is None:
            return True
        if self._clock() - st.opened_at < self.cooldown_s or st.trial_in_flight:
            return False
        st.trial_in_flight = True  # half-open: let exactly one call try
        return True

    def success(self, provider: str, model: str) -> None:
        self._states[(provider, model)] = _State()

    def failure(self, provider: str, model: str) -> None:
        st = self._states.setdefault((provider, model), _State())
        st.failures += 1
        st.trial_in_flight = False
        if st.opened_at is not None or st.failures >= self.threshold:
            st.opened_at = self._clock()

    def is_open(self, provider: str, model: str) -> bool:
        st = self._states.get((provider, model))
        return st is not None and st.opened_at is not None
