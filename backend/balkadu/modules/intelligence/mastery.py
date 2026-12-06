"""Mastery model `elo-v1` and memory model `mem-v1` (LEARNING_INTELLIGENCE §8, §10). Pure.

`replay()` folds a learner-skill's non-invalidated evidence (in `occurred_at` order) into the
current state. It is the only way state is computed: incremental updates and full recomputes
(item invalidation, model change) are the same call, so they cannot disagree (§8.4).

State machine (§8.2), checked against the CHECK constraints on `intelligence.mastery`:
learning < 50 ≤ practising; mastered needs score ≥ 80 and evidence on ≥ 2 distinct days;
mastered becomes fading after 21 days without evidence or when recall R < 0.80, and returns to
mastered only after a review day with quality ≥ 0.6 and score ≥ 80."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from balkadu.modules.activities.evidence import outcome_y

MODEL_VERSION = "elo-v1"
THETA_0 = -0.5
DIFFICULTY_STEP = 0.8
K_FLOOR = 0.15
K_BASE = 0.8
K_HALF = 10
LEARNING_BELOW = 50.0
MASTERED_AT = 80.0
MASTERED_MIN_DAYS = 2
FADING_DAYS = 21
FADING_RECALL = 0.80
DUE_RECALL = 0.90
REVIEW_SUCCESS_Q = 0.6
MIN_STABILITY = 0.5


@dataclass(frozen=True)
class Obs:
    """One piece of evidence, as stored."""

    occurred_at: datetime
    evidence_date: date
    correct: bool
    first_attempt: bool
    hints_used: int
    difficulty: int
    weight: float

    @property
    def y(self) -> float:
        return outcome_y(self.correct, self.first_attempt, self.hints_used)


@dataclass
class Transition:
    from_state: str
    to_state: str
    score: float
    at: datetime


@dataclass
class Memory:
    stability: float  # days until recall falls to 90%
    last_review: date


@dataclass
class State:
    theta: float = THETA_0
    state: str = "not_started"
    evidence_count: int = 0
    distinct_days: int = 0
    first_evidence_at: datetime | None = None
    last_evidence_at: datetime | None = None
    last_evidence_date: date | None = None
    mastered_at: datetime | None = None
    memory: Memory | None = None
    transitions: list[Transition] = field(default_factory=list)

    @property
    def score(self) -> float:
        return round(100 * sigmoid(self.theta), 2)


def sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def item_difficulty(d: int) -> float:
    return DIFFICULTY_STEP * (d - 3)


def learning_rate(n: int) -> float:
    return max(K_FLOOR, K_BASE / (1 + n / K_HALF))


def retrievability(days: float, stability: float) -> float:
    """R(t) = (1 + (19/81)·t/S)^−0.5: exactly 0.90 at t = S."""
    return (1 + (19 / 81) * days / stability) ** -0.5


def target_difficulty(score: float) -> int:
    """§8.5: the difficulty to serve at this mastery score."""
    for limit, d in ((30, 1), (50, 2), (70, 3), (85, 4)):
        if score < limit:
            return d
    return 5


def initial_stability(accuracy: float) -> float:
    return 1 + 3 * accuracy


def reviewed_stability(stability: float, days: float, q: float) -> float:
    r = retrievability(days, stability)
    if q >= REVIEW_SUCCESS_Q:
        return stability * max(1.2, 1 + 2 * (1 - r) * (0.5 + q))
    return max(MIN_STABILITY, 0.35 * stability)


def _base_state(score: float, distinct_days: int) -> str:
    if score >= MASTERED_AT and distinct_days >= MASTERED_MIN_DAYS:
        return "mastered"
    return "practising" if score >= LEARNING_BELOW else "learning"


def is_fading(st: State, today: date) -> bool:
    """§8.2: a mastered skill fades after 21 days without evidence, or when recall < 0.80."""
    if st.state != "mastered" or st.last_evidence_date is None:
        return False
    idle = (today - st.last_evidence_date).days
    if idle >= FADING_DAYS:
        return True
    if st.memory is None:
        return False
    return retrievability((today - st.memory.last_review).days, st.memory.stability) < FADING_RECALL


def recall_now(st: State, today: date) -> float | None:
    if st.memory is None:
        return None
    return retrievability(max(0, (today - st.memory.last_review).days), st.memory.stability)


def next_review_date(st: State) -> date | None:
    """When R reaches 0.90 again, i.e. `stability` days after the last review."""
    if st.memory is None or st.state not in ("practising", "mastered", "fading"):
        return None
    return st.memory.last_review + timedelta(days=math.ceil(st.memory.stability))


def with_decay(st: State, today: date, at: datetime) -> State:
    """The state as it reads on `today`: a due fade is shown even before the nightly job saves it."""
    if not is_fading(st, today):
        return st
    out = State(**{**st.__dict__, "transitions": list(st.transitions)})
    out.state = "fading"
    out.transitions.append(Transition("mastered", "fading", st.score, at))
    return out


def _move(st: State, to: str, at: datetime) -> None:
    if to != st.state:
        st.transitions.append(Transition(st.state, to, st.score, at))
        st.state = to
        if to == "mastered" and st.mastered_at is None:
            st.mastered_at = at


def replay(evidence: Sequence[Obs]) -> State:
    st = State()
    by_day: dict[date, list[Obs]] = {}
    for o in sorted(evidence, key=lambda o: o.occurred_at):
        by_day.setdefault(o.evidence_date, []).append(o)

    good_days: set[date] = set()
    for day in sorted(by_day):
        obs = by_day[day]
        # Time since the previous evidence may have faded a mastered skill before today's answers.
        if is_fading(st, day):
            _move(st, "fading", obs[0].occurred_at)

        for o in obs:
            p = sigmoid(st.theta - item_difficulty(o.difficulty))
            st.theta += learning_rate(st.evidence_count) * o.weight * (o.y - p)
            st.evidence_count += 1
            st.first_evidence_at = st.first_evidence_at or o.occurred_at
            st.last_evidence_at = o.occurred_at
            st.last_evidence_date = day
            if o.y >= 0.5:
                good_days.add(day)
            st.distinct_days = len(good_days)

            target = _base_state(st.score, st.distinct_days)
            if st.state == "fading":
                q = _quality(obs[: obs.index(o) + 1])
                target = (
                    "mastered"
                    if target == "mastered" and q >= REVIEW_SUCCESS_Q
                    else ("learning" if st.score < LEARNING_BELOW else "practising")
                )
            elif st.state == "mastered" and target != "mastered":
                target = "learning" if st.score < LEARNING_BELOW else "practising"
            _move(st, target, o.occurred_at)

        _update_memory(st, day, obs)
    return st


def _quality(obs: Sequence[Obs]) -> float:
    firsts = [o.y for o in obs if o.first_attempt]
    return sum(firsts) / len(firsts) if firsts else 0.0


def _update_memory(st: State, day: date, obs: Sequence[Obs]) -> None:
    """End of an evidence day: start the memory once the skill is practised, then update it."""
    q = _quality(obs)
    if st.memory is None:
        if st.state in ("practising", "mastered"):
            st.memory = Memory(initial_stability(q), day)
        return
    days = (day - st.memory.last_review).days
    if days >= 1:  # a second session on the same day isn't a new review
        st.memory = Memory(reviewed_stability(st.memory.stability, days, q), day)
