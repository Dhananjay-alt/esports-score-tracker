"""Tournament + roster (teams / players) endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Player, ScoringScheme, Team, Tournament
from app.normalization import normalize_ign
from app.schemas import (
    RosterOut,
    TeamCreate,
    TeamOut,
    TournamentCreate,
    TournamentDetailOut,
)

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
