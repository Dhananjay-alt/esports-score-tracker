"""Tests for live-session derived logic (Phase 12): scoring, locking, ranking."""

from app.live import (
    build_snapshot,
    is_wiped,
    next_locked_placement,
    placement_points_for,
    rank_team_states,
    team_total,
)
from app.models import (
    LivePlayerState,
    LivePlayerStatus,
    LiveSession,
    LiveSessionStatus,
    LiveTeamState,
    Player,
    Team,
)

PP = {"1": 10, "2": 6, "3": 5, "4": 4, "5": 3, "6": 2, "7": 1, "8": 1}


def _player(kills=0, status=LivePlayerStatus.alive, pid=1, ign="P"):
    return LivePlayerState(player_id=pid, status=status, health=100, kills=kills)


def _team(eliminated=False, locked=None, base=0, players=None, blue=False, tid=1, name="T", tag=None):
    ts = LiveTeamState(
        team_id=tid, base_points=base, in_blue_zone=blue, eliminated=eliminated,
        locked_placement=locked,
    )
    ts.player_states = players if players is not None else [_player() for _ in range(4)]
    return ts


# --- scoring ---

def test_placement_points_zero_until_eliminated():
    assert placement_points_for(None, PP) == 0
    assert placement_points_for(1, PP) == 10
    assert placement_points_for(99, PP) == 0  # outside table


def test_team_total_formula():
    # base 20 + placement 10 + 7 kills * 2 = 44
    assert team_total(20, 10, 7, 2) == 44


def test_is_wiped():
    assert is_wiped([_player(status=LivePlayerStatus.killed) for _ in range(4)])
    assert not is_wiped([_player(status=LivePlayerStatus.killed), _player()])
    assert not is_wiped([])


# --- elimination placement locking ---

def test_locked_placement_sequence_16_teams():
    teams = [_team(tid=i) for i in range(16)]
    expected = list(range(16, 0, -1))  # 16, 15, ..., 1
    for exp in expected:
        assert next_locked_placement(teams) == exp
        # eliminate the next team (simulate a wipe)
        next(t for t in teams if not t.eliminated).eliminated = True


def test_last_team_standing_locks_first():
    teams = [_team(tid=i, eliminated=(i != 0)) for i in range(8)]  # only team 0 alive
    assert next_locked_placement(teams) == 1


# --- ranking ---

def test_alive_teams_rank_above_eliminated():
    alive = _team(tid=1, base=0, players=[_player(kills=1)])  # total 0+0+1*2=2
    elim = _team(tid=2, eliminated=True, locked=1, base=0,
                 players=[_player(status=LivePlayerStatus.killed)])  # total 10
    ranked = rank_team_states([elim, alive], PP, kill_points=2)
    assert [r[0].team_id for r in ranked] == [1, 2]  # alive first despite lower total


def test_within_group_sort_by_total_then_kills():
    a = _team(tid=1, base=10, players=[_player(kills=0)])   # total 10
    b = _team(tid=2, base=0, players=[_player(kills=10)])   # total 20
    c = _team(tid=3, base=18, players=[_player(kills=1)])   # total 20, fewer kills than b
    ranked = rank_team_states([a, b, c], PP, kill_points=2)
    assert [r[0].team_id for r in ranked] == [2, 3, 1]  # 20(10k), 20(1k), 10


# --- snapshot ---

def _session_with(teams):
    s = LiveSession(name="S", status=LiveSessionStatus.active, kill_points=2, overlay_token="t")
    for i, ts in enumerate(teams):
        ts.team = Team(name=f"Team{ts.team_id}", tag=f"T{ts.team_id}")
        for ps in ts.player_states:
            ps.player = Player(ign=f"ign{ps.player_id}")
    s.team_states = teams
    return s


def test_build_snapshot_shape_and_ranks():
    a = _team(tid=1, base=0, players=[_player(pid=1, kills=2)])
    b = _team(tid=2, base=0, eliminated=True, locked=2,
              players=[_player(pid=2, status=LivePlayerStatus.killed)])
    snap = build_snapshot(_session_with([b, a]), PP)
    assert snap["kill_points"] == 2
    assert [t["rank"] for t in snap["teams"]] == [1, 2]
    assert snap["teams"][0]["team_id"] == 1  # alive on top
    assert snap["teams"][1]["placement_points"] == 6  # locked 2nd -> 6
    assert snap["teams"][0]["total_points"] == 4  # 2 kills * 2


def test_snapshot_hides_zone_on_eliminated():
    elim = _team(tid=1, eliminated=True, locked=1, blue=True,
                 players=[_player(status=LivePlayerStatus.killed)])
    snap = build_snapshot(_session_with([elim]), PP)
    assert snap["teams"][0]["in_blue_zone"] is False
