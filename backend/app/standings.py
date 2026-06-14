"""Cumulative standings (correctness-critical: scoring + tiebreakers).

Standings are computed, never stored — aggregate confirmed matches' squad_results
grouped by team. Primary sort is total_points (desc); ties are broken by the
scheme's ordered tiebreaker list, applied deterministically.

Supported tiebreaker keys (more is better, except best_placement where lower is
better):
  - placement_points : sum of placement points
  - wins             : number of #1 placements
  - total_finishes   : sum of team finishes
  - best_placement   : best (lowest) single-match placement
"""

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Match, MatchStatus, SquadResult, Team

_NO_PLACEMENT = 10**6  # sentinel so teams with no rows sort last on best_placement


@dataclass
class TeamStanding:
    team_id: int
    team_name: str
    matches_played: int = 0
    total_points: int = 0
    placement_points: int = 0
    finish_points: int = 0
    total_finishes: int = 0
    wins: int = 0
    best_placement: int = _NO_PLACEMENT
    rank: int = 0


# Each entry returns a value where ascending sort = better rank.
_TIEBREAKERS = {
    "placement_points": lambda s: -s.placement_points,
    "wins": lambda s: -s.wins,
    "total_finishes": lambda s: -s.total_finishes,
    "best_placement": lambda s: s.best_placement,
}


def sort_standings(standings: list[TeamStanding], tiebreakers: list[str]) -> list[TeamStanding]:
    def key(s: TeamStanding) -> tuple:
        parts: list[float] = [-s.total_points]
        for tb in tiebreakers:
            fn = _TIEBREAKERS.get(tb)
            if fn is not None:
                parts.append(fn(s))
        # Stable final fallback: team name then id for fully-equal rows.
        return (*parts, s.team_name.casefold(), s.team_id)

    ordered = sorted(standings, key=key)
    for i, s in enumerate(ordered, start=1):
        s.rank = i
    return ordered


def compute_standings(db: Session, tournament_id: int, tiebreakers: list[str]) -> list[TeamStanding]:
    """Aggregate confirmed squad_results by team and apply tiebreakers."""
    rows = db.execute(
        select(SquadResult, Team.name)
        .join(Match, SquadResult.match_id == Match.id)
        .join(Team, SquadResult.team_id == Team.id)
        .where(
            Match.tournament_id == tournament_id,
            Match.status == MatchStatus.confirmed,
            SquadResult.team_id.is_not(None),
        )
    ).all()

    by_team: dict[int, TeamStanding] = {}
    for sr, team_name in rows:
        st = by_team.get(sr.team_id)
        if st is None:
            st = TeamStanding(team_id=sr.team_id, team_name=team_name)
            by_team[sr.team_id] = st
        st.matches_played += 1
        st.total_points += sr.total_points
        st.placement_points += sr.placement_points
        st.finish_points += sr.finish_points
        st.total_finishes += sr.team_finishes
        if sr.placement == 1:
            st.wins += 1
        st.best_placement = min(st.best_placement, sr.placement)

    return sort_standings(list(by_team.values()), tiebreakers)
