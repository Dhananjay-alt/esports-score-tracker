"""Live broadcast session endpoints (Phase 12).

Owner-only session lifecycle (create snapshots the tournament roster) plus a
read-only snapshot endpoint so state is inspectable before the WebSocket layer.
"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth import AuthUser, current_user
from app.database import get_db
from app.live import build_snapshot
from app.models import (
    LivePlayerState,
    LivePlayerStatus,
    LiveSession,
    LiveSessionStatus,
    LiveTeamState,
    Team,
    Tournament,
)
from app.schemas import LiveSessionCreate, LiveSessionOut, LiveSnapshot
from app.standings import compute_standings

router = APIRouter(tags=["live"])

_SNAPSHOT_LOADERS = (
    selectinload(LiveSession.team_states).selectinload(LiveTeamState.player_states).selectinload(
        LivePlayerState.player
    ),
    selectinload(LiveSession.team_states).selectinload(LiveTeamState.team),
)


def _owned_tournament(db: Session, tournament_id: int, user: AuthUser) -> Tournament:
    t = db.get(Tournament, tournament_id)
    if t is None:
        raise HTTPException(status_code=404, detail="Tournament not found")
    if t.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your tournament")
    return t


def _load_session(db: Session, session_id: int) -> LiveSession:
    s = db.scalar(
        select(LiveSession).where(LiveSession.id == session_id).options(*_SNAPSHOT_LOADERS)
    )
    if s is None:
        raise HTTPException(status_code=404, detail="Live session not found")
    return s


def _owned_session(db: Session, session_id: int, user: AuthUser) -> LiveSession:
    s = _load_session(db, session_id)
    _owned_tournament(db, s.tournament_id, user)
    return s


def _placement_points(db: Session, tournament_id: int) -> dict:
    t = db.get(Tournament, tournament_id)
    return t.scoring_scheme.placement_points


@router.post("/tournaments/{tournament_id}/live", response_model=LiveSessionOut, status_code=201)
def create_live_session(
    tournament_id: int,
    payload: LiveSessionCreate,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    """Snapshot the tournament roster into a new live session."""
    tournament = _owned_tournament(db, tournament_id, user)
    scheme = tournament.scoring_scheme

    teams = db.scalars(
        select(Team)
        .where(Team.tournament_id == tournament_id)
        .options(selectinload(Team.players))
        .order_by(Team.id)
    ).all()
    if not teams:
        raise HTTPException(status_code=400, detail="Tournament has no teams to snapshot")

    # Carry each team's current cumulative standing into the session as base_points.
    standings = compute_standings(db, tournament_id, scheme.tiebreakers)
    base_by_team = {s.team_id: s.total_points for s in standings}

    session = LiveSession(
        tournament_id=tournament_id,
        match_id=payload.match_id,
        name=payload.name or f"Live — {tournament.name}",
        status=LiveSessionStatus.active,
        kill_points=scheme.points_per_finish,
        overlay_token=uuid.uuid4().hex,
    )
    for team in teams:
        ts = LiveTeamState(team_id=team.id, base_points=base_by_team.get(team.id, 0))
        ts.player_states = [LivePlayerState(player_id=p.id) for p in team.players]
        session.team_states.append(ts)

    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.get("/tournaments/{tournament_id}/live", response_model=list[LiveSessionOut])
def list_live_sessions(
    tournament_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    _owned_tournament(db, tournament_id, user)
    return db.scalars(
        select(LiveSession)
        .where(LiveSession.tournament_id == tournament_id)
        .order_by(LiveSession.id.desc())
    ).all()


@router.get("/live/{session_id}", response_model=LiveSnapshot)
def get_live_snapshot(
    session_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    session = _owned_session(db, session_id, user)
    return build_snapshot(session, _placement_points(db, session.tournament_id))


@router.post("/live/{session_id}/end", response_model=LiveSessionOut)
def end_live_session(
    session_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    session = _owned_session(db, session_id, user)
    session.status = LiveSessionStatus.ended
    session.ended_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(session)
    return session


@router.post("/live/{session_id}/reset", response_model=LiveSnapshot)
def reset_live_session(
    session_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    """Reset all transient state: players alive/100/0 kills, clear zones + elimination."""
    session = _owned_session(db, session_id, user)
    for ts in session.team_states:
        ts.in_blue_zone = False
        ts.eliminated = False
        ts.locked_placement = None
        for ps in ts.player_states:
            ps.status = LivePlayerStatus.alive
            ps.health = 100
            ps.kills = 0
    db.commit()
    db.refresh(session)
    return build_snapshot(session, _placement_points(db, session.tournament_id))
