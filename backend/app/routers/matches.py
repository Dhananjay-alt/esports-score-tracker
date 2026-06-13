"""Match creation/listing and screenshot uploads (with hashing + dedupe)."""

import hashlib

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.database import get_db
from app.extraction import content_type_for_key, extract_squads
from app.models import Match, MatchUpload, Tournament
from app.schemas import (
    ExtractResponse,
    MatchCreate,
    MatchDetailOut,
    MatchOut,
    MatchUploadOut,
    UploadExtraction,
)
from app.storage import get_storage

router = APIRouter(tags=["matches"])

_EXT_BY_TYPE = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


def _get_match_or_404(db: Session, match_id: int) -> Match:
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    return match


def _upload_out(upload: MatchUpload) -> MatchUploadOut:
    out = MatchUploadOut.model_validate(upload)
    out.url = get_storage().url_for(upload.storage_path)
    return out


@router.post("/tournaments/{tournament_id}/matches", response_model=MatchOut, status_code=201)
def create_match(tournament_id: int, payload: MatchCreate, db: Session = Depends(get_db)):
    if db.get(Tournament, tournament_id) is None:
        raise HTTPException(status_code=404, detail="Tournament not found")

    match = Match(
        tournament_id=tournament_id,
        match_number=payload.match_number,
        map=payload.map,
    )
    db.add(match)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=f"Match number {payload.match_number} already exists in this tournament",
        )
    db.refresh(match)
    return match


@router.get("/tournaments/{tournament_id}/matches", response_model=list[MatchOut])
def list_matches(tournament_id: int, db: Session = Depends(get_db)):
    if db.get(Tournament, tournament_id) is None:
        raise HTTPException(status_code=404, detail="Tournament not found")
    return db.scalars(
        select(Match)
        .where(Match.tournament_id == tournament_id)
        .order_by(Match.match_number)
    ).all()


@router.get("/matches/{match_id}", response_model=MatchDetailOut)
def get_match(match_id: int, db: Session = Depends(get_db)):
    match = db.scalar(
        select(Match).where(Match.id == match_id).options(selectinload(Match.uploads))
    )
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    detail = MatchDetailOut.model_validate(match)
    detail.uploads = [_upload_out(u) for u in match.uploads]
    return detail


@router.post("/matches/{match_id}/uploads", response_model=MatchUploadOut, status_code=201)
async def upload_screenshot(
    match_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)
):
    _get_match_or_404(db, match_id)

    content_type = (file.content_type or "").lower()
    if content_type not in settings.allowed_image_types_set:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported type '{content_type}'. Allowed: {sorted(settings.allowed_image_types_set)}",
        )

    data = await file.read()
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({len(data)} bytes); max {settings.max_upload_bytes}",
        )

    image_hash = hashlib.sha256(data).hexdigest()

    # Dedupe: identical image already uploaded to this match -> reject.
    existing = db.scalar(
        select(MatchUpload).where(
            MatchUpload.match_id == match_id, MatchUpload.image_hash == image_hash
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail="Duplicate image: this screenshot was already uploaded to this match",
        )

    ext = _EXT_BY_TYPE.get(content_type, "bin")
    key = f"match_{match_id}/{image_hash}.{ext}"
    stored = get_storage().save(key, data, content_type)

    upload = MatchUpload(
        match_id=match_id,
        image_hash=image_hash,
        storage_path=stored.storage_path,
    )
    db.add(upload)
    try:
        db.commit()
    except IntegrityError:
        # Concurrent upload of the same image hit the unique constraint.
        db.rollback()
        raise HTTPException(status_code=409, detail="Duplicate image (already uploaded)")
    db.refresh(upload)
    return _upload_out(upload)


@router.post("/matches/{match_id}/extract", response_model=ExtractResponse)
def extract_match(match_id: int, db: Session = Depends(get_db)):
    match = db.scalar(
        select(Match).where(Match.id == match_id).options(selectinload(Match.uploads))
    )
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    if not match.uploads:
        raise HTTPException(status_code=400, detail="No screenshots uploaded for this match")

    storage = get_storage()
    results: list[UploadExtraction] = []

    for upload in match.uploads:
        try:
            image_bytes = storage.read(upload.storage_path)
            result = extract_squads(image_bytes, content_type_for_key(upload.storage_path))
            # Persist raw extraction on the upload (matching/scoring use it later).
            upload.extracted_json = result.model_dump()
            results.append(
                UploadExtraction(
                    upload_id=upload.id, image_hash=upload.image_hash, squads=result.squads
                )
            )
        except Exception as e:  # noqa: BLE001 - one bad image must not fail the batch
            results.append(
                UploadExtraction(
                    upload_id=upload.id, image_hash=upload.image_hash, error=str(e)
                )
            )

    db.commit()
    return ExtractResponse(match_id=match_id, results=results)
