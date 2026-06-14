"""Scoring scheme endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import AuthUser, current_user
from app.database import get_db
from app.models import ScoringScheme
from app.schemas import ScoringSchemeCreate, ScoringSchemeOut

router = APIRouter(prefix="/scoring-schemes", tags=["scoring-schemes"])

# Scoring schemes are shared reference data (not per-user), but require login.


@router.post("", response_model=ScoringSchemeOut, status_code=201)
def create_scoring_scheme(
    payload: ScoringSchemeCreate,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    scheme = ScoringScheme(**payload.model_dump())
    db.add(scheme)
    db.commit()
    db.refresh(scheme)
    return scheme


@router.get("", response_model=list[ScoringSchemeOut])
def list_scoring_schemes(
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    return db.scalars(select(ScoringScheme).order_by(ScoringScheme.id)).all()
