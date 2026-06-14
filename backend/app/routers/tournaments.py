"""Tournament + roster (teams / players) endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.auth import AuthUser, current_user
from app.database import get_db
from app.exports import standings_csv, standings_png
from app.models import Match, MatchStatus, Player, ScoringScheme, Team, Tournament
from app.normalization import normalize_ign
from app.schemas import (
    RosterOut,
    StandingRow,
    StandingsOut,
    TeamCreate,
    TeamOut,
    TournamentCreate,
    TournamentDetailOut,
)
from app.standings import compute_standings

router = APIRouter(prefix="/tournaments", tags=["tournaments"])


def _owned_tournament_or_404(db: Session, tournament_id: int, user: AuthUser) -> Tournament:
    """Return the tournament if it exists and belongs to ``user``, else 404/403."""
    tournament = db.get(Tournament, tournament_id)
    if tournament is None:
        raise HTTPException(status_code=404, detail="Tournament not found")
    if tournament.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your tournament")
    return tournament


@router.post("", response_model=TournamentDetailOut, status_code=201)
def create_tournament(
    payload: TournamentCreate,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    scheme = db.get(ScoringScheme, payload.scoring_scheme_id)
    if scheme is None:
        raise HTTPException(status_code=404, detail="Scoring scheme not found")

    tournament = Tournament(
        name=payload.name,
        game=payload.game,
        scoring_scheme_id=payload.scoring_scheme_id,
        owner_id=user.id,
    )
    db.add(tournament)
    db.commit()
    db.refresh(tournament)
    return tournament


@router.get("/{tournament_id}", response_model=TournamentDetailOut)
def get_tournament(
    tournament_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    return _owned_tournament_or_404(db, tournament_id, user)


@router.post("/{tournament_id}/teams", response_model=TeamOut, status_code=201)
def add_team(
    tournament_id: int,
    payload: TeamCreate,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    _owned_tournament_or_404(db, tournament_id, user)

    team = Team(tournament_id=tournament_id, name=payload.name, tag=payload.tag)
    team.players = [
        Player(ign=p.ign, ign_normalized=normalize_ign(p.ign)) for p in payload.players
    ]
    db.add(team)
    db.commit()
    db.refresh(team)
    return team


@router.get("/{tournament_id}/roster", response_model=RosterOut)
def get_roster(
    tournament_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    _owned_tournament_or_404(db, tournament_id, user)
    teams = db.scalars(
        select(Team)
        .where(Team.tournament_id == tournament_id)
        .options(selectinload(Team.players))
        .order_by(Team.id)
    ).all()
    return RosterOut(tournament_id=tournament_id, teams=teams)


def _standings_for(db: Session, tournament_id: int, user: AuthUser):
    tournament = _owned_tournament_or_404(db, tournament_id, user)
    scheme = tournament.scoring_scheme
    standings = compute_standings(db, tournament_id, scheme.tiebreakers)
    matches_counted = db.scalar(
        select(func.count())
        .select_from(Match)
        .where(Match.tournament_id == tournament_id, Match.status == MatchStatus.confirmed)
    ) or 0
    return tournament, scheme, standings, matches_counted


@router.get("/{tournament_id}/standings", response_model=StandingsOut)
def get_standings(
    tournament_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    """Cumulative standings across confirmed matches, tiebreakers applied."""
    tournament, scheme, standings, matches_counted = _standings_for(db, tournament_id, user)
    return StandingsOut(
        tournament_id=tournament_id,
        scoring_scheme=scheme.name,
        tiebreakers=scheme.tiebreakers,
        matches_counted=matches_counted or 0,
        rows=[
            StandingRow(
                rank=s.rank,
                team_id=s.team_id,
                team_name=s.team_name,
                matches_played=s.matches_played,
                total_points=s.total_points,
                placement_points=s.placement_points,
                finish_points=s.finish_points,
                total_finishes=s.total_finishes,
                wins=s.wins,
                best_placement=s.best_placement,
            )
            for s in standings
        ],
    )


def _safe_filename(name: str) -> str:
    keep = "".join(c if c.isalnum() else "_" for c in name).strip("_")
    return keep or "standings"


@router.get("/{tournament_id}/standings/export.csv")
def export_standings_csv(
    tournament_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    tournament, _, standings, _ = _standings_for(db, tournament_id, user)
    csv_text = standings_csv(standings)
    fname = f"{_safe_filename(tournament.name)}_standings.csv"
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/{tournament_id}/standings/export.png")
def export_standings_png(
    tournament_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    tournament, scheme, standings, matches_counted = _standings_for(db, tournament_id, user)
    subtitle = (
        f"{scheme.name} · {matches_counted} confirmed "
        f"{'match' if matches_counted == 1 else 'matches'} · "
        f"tiebreakers: {' > '.join(scheme.tiebreakers)}"
    )
    png = standings_png(f"Overall Standings · {tournament.name}", subtitle, standings)
    fname = f"{_safe_filename(tournament.name)}_standings.png"
    return Response(
        content=png,
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )
