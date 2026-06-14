"""Tournament + roster (teams / players) endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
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


def _get_tournament_or_404(db: Session, tournament_id: int) -> Tournament:
    tournament = db.get(Tournament, tournament_id)
    if tournament is None:
        raise HTTPException(status_code=404, detail="Tournament not found")
    return tournament


@router.post("", response_model=TournamentDetailOut, status_code=201)
def create_tournament(payload: TournamentCreate, db: Session = Depends(get_db)):
    scheme = db.get(ScoringScheme, payload.scoring_scheme_id)
    if scheme is None:
        raise HTTPException(status_code=404, detail="Scoring scheme not found")

    tournament = Tournament(
        name=payload.name,
        game=payload.game,
        scoring_scheme_id=payload.scoring_scheme_id,
    )
    db.add(tournament)
    db.commit()
    db.refresh(tournament)
    return tournament


@router.get("/{tournament_id}", response_model=TournamentDetailOut)
def get_tournament(tournament_id: int, db: Session = Depends(get_db)):
    return _get_tournament_or_404(db, tournament_id)


@router.post("/{tournament_id}/teams", response_model=TeamOut, status_code=201)
def add_team(tournament_id: int, payload: TeamCreate, db: Session = Depends(get_db)):
    _get_tournament_or_404(db, tournament_id)

    team = Team(tournament_id=tournament_id, name=payload.name, tag=payload.tag)
    team.players = [
        Player(ign=p.ign, ign_normalized=normalize_ign(p.ign)) for p in payload.players
    ]
    db.add(team)
    db.commit()
    db.refresh(team)
    return team


@router.get("/{tournament_id}/roster", response_model=RosterOut)
def get_roster(tournament_id: int, db: Session = Depends(get_db)):
    _get_tournament_or_404(db, tournament_id)
    teams = db.scalars(
        select(Team)
        .where(Team.tournament_id == tournament_id)
        .options(selectinload(Team.players))
        .order_by(Team.id)
    ).all()
    return RosterOut(tournament_id=tournament_id, teams=teams)


@router.get("/{tournament_id}/standings", response_model=StandingsOut)
def get_standings(tournament_id: int, db: Session = Depends(get_db)):
    """Cumulative standings across confirmed matches, tiebreakers applied."""
    tournament = _get_tournament_or_404(db, tournament_id)
    scheme = tournament.scoring_scheme
    standings = compute_standings(db, tournament_id, scheme.tiebreakers)
    matches_counted = db.scalar(
        select(func.count())
        .select_from(Match)
        .where(Match.tournament_id == tournament_id, Match.status == MatchStatus.confirmed)
    )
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
