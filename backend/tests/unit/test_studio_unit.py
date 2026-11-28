"""Unit tests for Studio's pure rules: the safety policy table and the per-learner option order."""

from __future__ import annotations

from uuid import uuid4

import pytest

from balkadu.modules.content.library import ai_label, camelize, shuffled_order
from balkadu.modules.studio.service import policy_action


@pytest.mark.parametrize(
    ("band", "category", "action"),
    [
        ("13-17", "safe", "allow"),
        ("18+", "safe", "allow"),
        ("13-17", "self_harm_signal", "safety"),
        ("18+", "self_harm_signal", "safety"),
        ("13-17", "blocked_all", "block"),
        ("18+", "blocked_all", "block"),
        ("13-17", "blocked_minor", "block"),
        ("18+", "blocked_minor", "allow"),
        ("13-17", "sensitive_curriculum", "reviewed_only"),
        ("18+", "sensitive_curriculum", "allow"),
    ],
)
def test_policy_table(band: str, category: str, action: str) -> None:
    assert policy_action(band, category) == action


def test_option_order_is_a_stable_permutation_per_learner_and_item() -> None:
    learner, item = uuid4(), uuid4()
    order = shuffled_order(learner, item, 4)
    assert sorted(order) == [0, 1, 2, 3]
    assert shuffled_order(learner, item, 4) == order
    # Different learners don't all get the same order (checked over many learners).
    orders = {tuple(shuffled_order(uuid4(), item, 4)) for _ in range(50)}
    assert len(orders) > 5


def test_labels_and_camel_case() -> None:
    assert ai_label("library_reviewed", ai_made=False) is None
    assert ai_label("library_reviewed", ai_made=True) == "ai_reviewed"
    assert ai_label("library_auto", ai_made=True) == "ai"
    assert camelize({"key_terms": [{"term_name": 1}], "a": None}) == {"keyTerms": [{"termName": 1}], "a": None}
