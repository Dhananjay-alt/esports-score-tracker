"""Tests for standings sort + tiebreakers (correctness-critical)."""

from app.standings import TeamStanding, sort_standings

DEFAULT_TB = ["placement_points", "wins", "total_finishes", "best_placement"]


def _team(tid, name, total, pp=0, wins=0, fin=0, best=99):
    return TeamStanding(
        team_id=tid,
        team_name=name,
        total_points=total,
        placement_points=pp,
        total_finishes=fin,
        wins=wins,
        best_placement=best,
    )


def test_primary_sort_is_total_points():
    out = sort_standings([_team(1, "A", 30), _team(2, "B", 50), _team(3, "C", 40)], DEFAULT_TB)
    assert [s.team_id for s in out] == [2, 3, 1]
    assert [s.rank for s in out] == [1, 2, 3]


def test_tie_broken_by_placement_points_first():
    # Same total; B has more placement points -> B on top (user requirement).
    a = _team(1, "A", 50, pp=20, fin=30)
    b = _team(2, "B", 50, pp=35, fin=15)
    out = sort_standings([a, b], DEFAULT_TB)
    assert [s.team_id for s in out] == [2, 1]


def test_placement_points_beats_wins():
    # A has more wins, but B has more placement points; placement_points is first.
    a = _team(1, "A", 50, pp=20, wins=3)
    b = _team(2, "B", 50, pp=30, wins=1)
    out = sort_standings([a, b], DEFAULT_TB)
    assert out[0].team_id == 2


def test_further_ties_use_wins_then_finishes():
    a = _team(1, "A", 50, pp=25, wins=2, fin=10)
    b = _team(2, "B", 50, pp=25, wins=1, fin=40)
    out = sort_standings([a, b], DEFAULT_TB)
    assert out[0].team_id == 1  # equal pp, A has more wins


def test_best_placement_is_lower_is_better():
    a = _team(1, "A", 50, pp=25, wins=1, fin=10, best=3)
    b = _team(2, "B", 50, pp=25, wins=1, fin=10, best=1)
    out = sort_standings([a, b], DEFAULT_TB)
    assert out[0].team_id == 2  # better (lower) placement wins


def test_configurable_tiebreakers_change_order():
    a = _team(1, "A", 50, pp=20, fin=40)
    b = _team(2, "B", 50, pp=30, fin=10)
    # With finishes-first config, A (more finishes) wins despite fewer placement pts
    out = sort_standings([a, b], ["total_finishes", "placement_points"])
    assert out[0].team_id == 1
