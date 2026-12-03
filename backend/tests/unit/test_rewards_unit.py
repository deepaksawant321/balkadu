"""Unit tests: reward rules (PRD M5)."""

from __future__ import annotations

from datetime import date

import pytest

from balkadu.modules.rewards import rules


def test_level_curve_matches_the_database_comment() -> None:
    # L1 = 0, L2 = 100, L3 = 300, L4 = 600
    assert [rules.level_for_xp(x) for x in (0, 99, 100, 299, 300, 599, 600)] == [1, 1, 2, 2, 3, 3, 4]
    assert [rules.xp_for_level(n) for n in (1, 2, 3, 4)] == [0, 100, 300, 600]
    assert rules.level_for_xp(-5) == 1


@pytest.mark.parametrize("xp", [0, 1, 50, 100, 250, 1234, 99999])
def test_progress_is_consistent(xp: int) -> None:
    p = rules.progress(xp)
    assert 0 <= p.xp_into_level < p.xp_for_next
    assert rules.xp_for_level(p.level) + p.xp_into_level == xp


def test_under_13s_keep_their_level_floor() -> None:
    assert rules.displayed_level("9-12", level=2, level_floor=3) == 3
    assert rules.displayed_level("13-17", level=2, level_floor=3) == 2


def test_amounts_follow_fr_m5_01() -> None:
    assert rules.XP_AMOUNTS == {
        "journey_completed": 20,
        "item_correct_first": 5,
        "item_correct_second": 2,
        "explain_back": 10,
        "skill_mastered": 50,
        "review_completed": 15,
    }
    assert "time_spent" not in rules.XP_AMOUNTS and "login" not in rules.XP_AMOUNTS  # BR-RWD-1


def test_weeks_start_on_monday() -> None:
    assert rules.week_start(date(2026, 12, 3)) == date(2026, 11, 30)  # a Thursday
    assert rules.week_start(date(2026, 11, 30)) == date(2026, 11, 30)
    assert rules.week_start(date(2026, 12, 6)) == date(2026, 11, 30)  # Sunday


def test_streak_grows_day_by_day() -> None:
    s = rules.Streak(0, 0, None, 1)
    for day in (1, 2, 3):
        s = rules.step_streak(s, date(2026, 12, day))
    assert (s.current, s.longest) == (3, 3)
    assert rules.step_streak(s, date(2026, 12, 3)) == s  # same day: no change


def test_one_missed_day_uses_the_weekly_freeze() -> None:
    s = rules.step_streak(rules.Streak(3, 3, date(2026, 12, 1), 1), date(2026, 12, 3))
    assert (s.current, s.freezes) == (4, 0)


def test_a_second_miss_in_a_week_restarts() -> None:
    s = rules.step_streak(rules.Streak(4, 4, date(2026, 12, 1), 0), date(2026, 12, 3))
    assert (s.current, s.longest) == (1, 4)


def test_long_gap_restarts_and_freeze_renews_on_monday() -> None:
    assert rules.step_streak(rules.Streak(9, 9, date(2026, 11, 20), 1), date(2026, 12, 3)).current == 1
    s = rules.step_streak(rules.Streak(3, 3, date(2026, 12, 6), 0), date(2026, 12, 7))  # Sunday to Monday
    assert (s.current, s.freezes) == (4, 1)


def test_goal_defaults_and_streak_bands() -> None:
    assert rules.GOAL_DEFAULT["13-17"] == 3
    assert rules.STREAK_BANDS == {"13-17", "18+"}  # off for under-13s
