"""Tests for confirm-time validation helpers (Phase 11 Part A)."""

from app.routers.matches import (
    find_duplicate_placements,
    find_duplicate_team_assignments,
)


def test_no_duplicate_placements():
    assert find_duplicate_placements([1, 2, 3, 4]) == []


def test_duplicate_placements_detected():
    assert find_duplicate_placements([1, 3, 3, 2, 1]) == [1, 3]


def test_no_duplicate_team_assignments():
    assert find_duplicate_team_assignments([1, 2, 3, None, None]) == []


def test_duplicate_team_assignments_detected():
    assert find_duplicate_team_assignments([5, 5, 7, None]) == [5]


def test_none_team_ids_are_not_duplicates():
    # multiple unassigned squads are fine
    assert find_duplicate_team_assignments([None, None, None]) == []
