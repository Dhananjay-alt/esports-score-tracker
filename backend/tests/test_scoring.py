"""Tests for scoring (correctness-critical)."""

import pytest

from app.scoring import score_squad, team_finishes_from

# Standard BGMI scheme used across cases.
PP = {"1": 10, "2": 6, "3": 5, "4": 4, "5": 3, "6": 2, "7": 1, "8": 1}
PER_FINISH = 1


def test_winner_with_finishes():
    s = score_squad(1, team_finishes=10, placement_points=PP, points_per_finish=PER_FINISH)
    assert s.placement_points == 10
    assert s.finish_points == 10
    assert s.total_points == 20


def test_placement_outside_table_scores_zero_placement():
    s = score_squad(11, team_finishes=0, placement_points=PP, points_per_finish=PER_FINISH)
    assert s.placement_points == 0
    assert s.finish_points == 0
    assert s.total_points == 0


def test_points_per_finish_scales():
    s = score_squad(2, team_finishes=4, placement_points=PP, points_per_finish=2)
    assert s.placement_points == 6
    assert s.finish_points == 8  # 2 * 4
    assert s.total_points == 14


def test_scheme_is_not_hardcoded():
    custom = {"1": 15, "2": 12}
    s = score_squad(1, team_finishes=3, placement_points=custom, points_per_finish=3)
    assert s.placement_points == 15
    assert s.total_points == 15 + 9


def test_team_finishes_ignores_unreadable():
    # None (unreadable) finishes are excluded, never guessed
    assert team_finishes_from([1, 9, None, 0]) == 10
    assert team_finishes_from([None, None]) == 0
    assert team_finishes_from([]) == 0


@pytest.mark.parametrize(
    "placement, finishes, expected_total",
    [(1, 0, 10), (1, 5, 15), (8, 2, 3), (3, 7, 12), (99, 99, 99)],
)
def test_total_points_table(placement, finishes, expected_total):
    s = score_squad(placement, finishes, PP, PER_FINISH)
    assert s.total_points == expected_total
