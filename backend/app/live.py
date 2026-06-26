"""Live-session derived state: scoring, ranking, elimination locking, snapshot.

Pure functions (no DB) so the placement-locking and ranking math are unit
testable. ``build_snapshot`` turns ORM rows into the full broadcast payload.

Scoring reuses the tournament scheme — no second scoring path:
    team_kills        = sum(player kills)
    placement_points  = scheme.placement_points[locked_placement]  (0 until eliminated)
    team_total        = base_points + placement_points + team_kills * kill_points
"""

from app.models import LivePlayerState, LivePlayerStatus, LiveSession, LiveTeamState


def placement_points_for(locked_placement: int | None, placement_points: dict[str, int]) -> int:
    if locked_placement is None:
        return 0
    return int(placement_points.get(str(locked_placement), 0))


def team_total(base_points: int, placement_points: int, kills: int, kill_points: int) -> int:
    return base_points + placement_points + kills * kill_points


def is_wiped(player_states: list[LivePlayerState]) -> bool:
    """A squad is wiped when every player is killed (and there is at least one)."""
    return len(player_states) > 0 and all(
        ps.status == LivePlayerStatus.killed for ps in player_states
    )


def next_locked_placement(team_states: list[LiveTeamState]) -> int:
    """Placement to assign to a squad being eliminated right now.

    = number of teams not yet eliminated (including the one being eliminated).
    First wipe in a 16-team lobby locks 16th; the last team standing locks 1st.
    """
    return sum(1 for ts in team_states if not ts.eliminated)


def _team_kills(ts: LiveTeamState) -> int:
    return sum(ps.kills for ps in ts.player_states)


def rank_team_states(
    team_states: list[LiveTeamState], placement_points: dict[str, int], kill_points: int
) -> list[tuple[LiveTeamState, int, int, int]]:
    """Return (team_state, kills, placement_points, total) sorted for display.

    Alive teams above eliminated teams; within each group by total desc, kills desc.
    """
    rows = []
    for ts in team_states:
        kills = _team_kills(ts)
        pp = placement_points_for(ts.locked_placement, placement_points)
        total = team_total(ts.base_points, pp, kills, kill_points)
        rows.append((ts, kills, pp, total))
    rows.sort(key=lambda r: (r[0].eliminated, -r[3], -r[1]))
    return rows


def build_snapshot(session: LiveSession, placement_points: dict[str, int]) -> dict:
    """Full broadcast payload: ranked teams with derived totals + per-player state."""
    ranked = rank_team_states(list(session.team_states), placement_points, session.kill_points)

    teams = []
    for rank, (ts, kills, pp, total) in enumerate(ranked, start=1):
        teams.append(
            {
                "rank": rank,
                "team_id": ts.team_id,
                "name": ts.team.name,
                "tag": ts.team.tag,
                "base_points": ts.base_points,
                "placement_points": pp,
                "kills": kills,
                "total_points": total,
                "in_blue_zone": ts.in_blue_zone and not ts.eliminated,
                "eliminated": ts.eliminated,
                "locked_placement": ts.locked_placement,
                "players": [
                    {
                        "player_id": ps.player_id,
                        "ign": ps.player.ign,
                        "status": ps.status.value,
                        "health": ps.health,
                        "kills": ps.kills,
                    }
                    for ps in sorted(ts.player_states, key=lambda p: p.id)
                ],
            }
        )

    return {
        "session_id": session.id,
        "name": session.name,
        "status": session.status.value,
        "kill_points": session.kill_points,
        "teams": teams,
    }
