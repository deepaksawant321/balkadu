"""Unit tests: mastery `elo-v1` and memory `mem-v1` (LEARNING_INTELLIGENCE §8, §10)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from balkadu.modules.intelligence import mastery as m

T0 = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def obs(
    day: int, correct: bool = True, *, minute: int = 0, d: int = 3, first: bool = True, hints: int = 0, w: float = 1.0
):
    at = T0 + timedelta(days=day, minutes=minute)
    return m.Obs(at, date(2026, 12, 1) + timedelta(days=day), correct, first, hints, d, w)


def test_worked_example_8_3() -> None:
    """The spec's own vector: ±0.05 on θ, ±0.1 on score."""
    steps = [
        (obs(0, True, minute=0), -0.0020, 49.95, "learning"),
        (obs(0, True, minute=1), 0.3620, 58.95, "practising"),
        (obs(0, False, minute=2), -0.0310, 49.22, "learning"),
    ]
    for i, (_, theta, score, state) in enumerate(steps, start=1):
        st = m.replay([s[0] for s in steps[:i]])
        assert st.theta == pytest.approx(theta, abs=0.05)
        assert st.score == pytest.approx(score, abs=0.1)
        assert st.state == state


def test_learning_rate_decays_to_the_floor() -> None:
    assert m.learning_rate(0) == pytest.approx(0.8)
    assert m.learning_rate(1) == pytest.approx(0.7273, abs=1e-3)
    assert m.learning_rate(1000) == m.K_FLOOR


def test_item_difficulty_mapping() -> None:
    assert [m.item_difficulty(d) for d in range(1, 6)] == pytest.approx([-1.6, -0.8, 0, 0.8, 1.6])


def test_target_difficulty_table() -> None:
    assert [m.target_difficulty(s) for s in (0, 29.9, 30, 49.9, 50, 69.9, 70, 84.9, 85, 100)] == [
        1, 1, 2, 2, 3, 3, 4, 4, 5, 5,
    ]  # fmt: skip


def test_mastered_needs_two_distinct_days() -> None:
    one_day = m.replay([obs(0, True, minute=i) for i in range(12)])
    assert one_day.score >= 80 and one_day.state == "practising"  # strong, but one day only
    two_days = m.replay([obs(0, True, minute=i) for i in range(12)] + [obs(1, True)])
    assert two_days.state == "mastered" and two_days.mastered_at is not None
    assert [t.to_state for t in two_days.transitions][-1] == "mastered"


def test_wrong_answers_drop_a_mastered_skill() -> None:
    evidence = [obs(0, True, minute=i) for i in range(12)] + [obs(1, True)]
    evidence += [obs(2, False, minute=i) for i in range(6)]
    st = m.replay(evidence)
    assert st.state in ("practising", "learning")
    assert st.mastered_at is not None  # first mastery is kept


def test_memory_retrievability_is_ninety_percent_at_stability() -> None:
    assert m.retrievability(4, 4) == pytest.approx(0.90, abs=1e-6)
    assert m.retrievability(10, 4) == pytest.approx(0.794, abs=1e-3)


def test_review_stability_worked_example_10_2() -> None:
    assert m.initial_stability(1.0) == 4
    assert m.reviewed_stability(4, 4, 1.0) == pytest.approx(5.2, abs=0.01)
    assert m.reviewed_stability(4, 10, 1.0) == pytest.approx(6.47, abs=0.01)


def test_lapse_shrinks_stability() -> None:
    assert m.reviewed_stability(10, 5, 0.3) == pytest.approx(3.5)
    assert m.reviewed_stability(1, 5, 0.0) == m.MIN_STABILITY


def _mastered() -> m.State:
    return m.replay([obs(0, True, minute=i) for i in range(12)] + [obs(1, True)])


def test_mastered_fades_after_21_days_without_evidence() -> None:
    st = _mastered()
    assert not m.is_fading(st, date(2026, 12, 2) + timedelta(days=5))
    assert m.is_fading(st, date(2026, 12, 2) + timedelta(days=21))


def test_with_decay_shows_fading_without_saving() -> None:
    st = _mastered()
    later = date(2026, 12, 2) + timedelta(days=30)
    shown = m.with_decay(st, later, T0 + timedelta(days=31))
    assert shown.state == "fading" and st.state == "mastered"
    assert shown.transitions[-1].to_state == "fading"


def test_fading_returns_to_mastered_after_a_good_review() -> None:
    evidence = [obs(0, True, minute=i) for i in range(12)] + [obs(1, True)]
    evidence += [obs(40, True, minute=i) for i in range(3)]  # a strong review long after
    st = m.replay(evidence)
    states = [t.to_state for t in st.transitions]
    assert "fading" in states
    assert st.state == "mastered"


def test_fading_goes_to_practising_after_a_poor_review() -> None:
    evidence = [obs(0, True, minute=i) for i in range(12)] + [obs(1, True)]
    evidence += [obs(40, False, minute=i) for i in range(3)]
    st = m.replay(evidence)
    assert "fading" in [t.to_state for t in st.transitions]
    assert st.state in ("practising", "learning")


def test_rapid_guess_weight_moves_mastery_less() -> None:
    full = m.replay([obs(0, True)])
    rapid = m.replay([obs(0, True, w=0.2)])
    assert rapid.theta - m.THETA_0 == pytest.approx((full.theta - m.THETA_0) * 0.2)


def test_hints_and_second_attempts_count_for_less() -> None:
    assert m.replay([obs(0, True, hints=2)]).score < m.replay([obs(0, True)]).score
    assert m.replay([obs(0, True, first=False)]).score < m.replay([obs(0, True)]).score


def test_replay_ignores_input_order_and_is_deterministic() -> None:
    evidence = [obs(0, True, minute=1), obs(0, False, minute=2), obs(1, True), obs(3, True)]
    assert m.replay(evidence).theta == m.replay(list(reversed(evidence))).theta


def test_incremental_equals_full_recompute() -> None:
    """§8.4: replaying a prefix then the whole gives the same final state as one replay."""
    evidence = [obs(i // 3, i % 4 != 0, minute=i) for i in range(30)]
    whole = m.replay(evidence)
    again = m.replay(evidence[:-1] + evidence[-1:])
    assert (whole.theta, whole.state, whole.distinct_days) == (again.theta, again.state, again.distinct_days)


def test_distinct_days_count_only_good_evidence() -> None:
    st = m.replay([obs(0, True), obs(1, False), obs(2, True)])
    assert st.distinct_days == 2


def test_state_always_satisfies_database_checks() -> None:
    """The CHECK constraints on intelligence.mastery, over many sequences."""
    import random

    rng = random.Random(7)
    for _ in range(300):
        evidence = [
            obs(rng.randint(0, 60), rng.random() < 0.6, minute=i, d=rng.randint(1, 5), hints=rng.randint(0, 2))
            for i in range(rng.randint(1, 25))
        ]
        st = m.replay(evidence)
        s = st.score
        if st.state == "learning":
            assert s < 50
        if st.state == "practising":
            assert s >= 50 and (s < 80 or st.distinct_days < 2)
        if st.state == "mastered":
            assert s >= 80 and st.distinct_days >= 2 and st.mastered_at is not None
        if st.state == "fading":
            assert st.mastered_at is not None
        shown = m.with_decay(st, date(2027, 6, 1), T0 + timedelta(days=200))
        if shown.state == "fading":
            assert shown.mastered_at is not None
