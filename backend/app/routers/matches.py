"""Match creation/listing and screenshot uploads (with hashing + dedupe)."""

import hashlib

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.auth import AuthUser, current_user
from app.config import settings
from app.database import get_db
from app.drafts import build_draft_results, load_roster
from app.extraction import content_type_for_key, extract_squads
from app.matching import match_squad
from app.merge import merge_extractions
from app.models import Match, MatchStatus, MatchUpload, SquadResult, Team, Tournament
from app.schemas import (
    ConflictVariantOut,
    ExtractionResult,
    ExtractResponse,
    MatchCreate,
    MatchDetailOut,
    MatchOut,
    MatchPreviewOut,
    MatchTableOut,
    MatchTableRow,
    MatchUploadOut,
    PlacementConflictOut,
    PlayerMatchOut,
    ResultsPatch,
    ReviewOut,
    ReviewPlayerOut,
    ReviewSquadOut,
    ReviewSummary,
    SquadMatchOut,
    UploadExtraction,
)
from app.scoring import score_squad, team_finishes_from
from app.storage import get_storage

LOW_CONFIDENCE = 0.75  # squads at/under this are flagged for review

router = APIRouter(tags=["matches"])

_EXT_BY_TYPE = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


def _assert_owns_tournament(db: Session, tournament_id: int, user: AuthUser) -> Tournament:
    tournament = db.get(Tournament, tournament_id)
    if tournament is None:
        raise HTTPException(status_code=404, detail="Tournament not found")
    if tournament.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your tournament")
    return tournament


def _assert_owns_match(db: Session, match: Match, user: AuthUser) -> None:
    tournament = db.get(Tournament, match.tournament_id)
    if tournament is None or tournament.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your match")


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
def create_match(
    tournament_id: int,
    payload: MatchCreate,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    _assert_owns_tournament(db, tournament_id, user)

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
def list_matches(
    tournament_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    _assert_owns_tournament(db, tournament_id, user)
    return db.scalars(
        select(Match)
        .where(Match.tournament_id == tournament_id)
        .order_by(Match.match_number)
    ).all()


@router.get("/matches/{match_id}", response_model=MatchDetailOut)
def get_match(
    match_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    match = db.scalar(
        select(Match).where(Match.id == match_id).options(selectinload(Match.uploads))
    )
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    _assert_owns_match(db, match, user)
    detail = MatchDetailOut.model_validate(match)
    detail.uploads = [_upload_out(u) for u in match.uploads]
    return detail


@router.post("/matches/{match_id}/uploads", response_model=MatchUploadOut, status_code=201)
async def upload_screenshot(
    match_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    _assert_owns_match(db, _get_match_or_404(db, match_id), user)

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
def extract_match(
    match_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    match = db.scalar(
        select(Match).where(Match.id == match_id).options(selectinload(Match.uploads))
    )
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    _assert_owns_match(db, match, user)
    if match.status == MatchStatus.confirmed:
        raise HTTPException(status_code=409, detail="Match is confirmed; cannot re-extract")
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
    # Turn the fresh extractions into scored draft results (merge + match + score).
    build_draft_results(db, match)
    return ExtractResponse(match_id=match_id, results=results)


@router.get("/matches/{match_id}/match-preview", response_model=MatchPreviewOut)
def match_preview(
    match_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    """Merge a match's extractions and propose team assignments — NOT persisted.

    Read-only precursor to the Phase 6 /review flow: shows what set-based matching
    would assign, plus any cross-screenshot conflicts.
    """
    match = db.scalar(
        select(Match).where(Match.id == match_id).options(selectinload(Match.uploads))
    )
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    _assert_owns_match(db, match, user)

    extracted = [
        (u.id, ExtractionResult.model_validate(u.extracted_json))
        for u in match.uploads
        if u.extracted_json
    ]
    if not extracted:
        raise HTTPException(
            status_code=400, detail="No extractions yet — run POST /matches/{id}/extract first"
        )

    merged = merge_extractions(extracted)
    roster, team_names = load_roster(db, match.tournament_id)

    squads_out: list[SquadMatchOut] = []
    unmatched = 0
    for ms in merged.squads:
        sm = match_squad(ms.placement, ms.players, roster)
        if sm.team_id is None:
            unmatched += 1
        squads_out.append(
            SquadMatchOut(
                placement=sm.placement,
                team_id=sm.team_id,
                team_name=team_names.get(sm.team_id) if sm.team_id else None,
                confidence=sm.confidence,
                reason=sm.reason,
                source_upload_ids=ms.source_upload_ids,
                players=[
                    PlayerMatchOut(
                        ign=pm.ign,
                        finishes=pm.finishes,
                        matched_player_id=pm.matched_player_id,
                        matched_team_id=pm.matched_team_id,
                        score=round(pm.score, 1),
                    )
                    for pm in sm.players
                ],
            )
        )

    conflicts_out = [
        PlacementConflictOut(
            placement=c.placement,
            variants=[ConflictVariantOut(upload_id=v.upload_id, players=v.players) for v in c.variants],
        )
        for c in merged.conflicts
    ]

    return MatchPreviewOut(
        match_id=match_id,
        squads=sorted(squads_out, key=lambda s: s.placement),
        conflicts=conflicts_out,
        unmatched_count=unmatched,
    )


def _load_match_for_review(db: Session, match_id: int) -> Match:
    match = db.scalar(
        select(Match)
        .where(Match.id == match_id)
        .options(
            selectinload(Match.uploads),
            selectinload(Match.squad_results).selectinload(SquadResult.player_results),
        )
    )
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    return match


def _build_review(db: Session, match: Match) -> ReviewOut:
    """Assemble the review payload (drafts + flags + conflicts) for a match."""
    _, team_names = load_roster(db, match.tournament_id)

    extracted = [
        (u.id, ExtractionResult.model_validate(u.extracted_json))
        for u in match.uploads
        if u.extracted_json
    ]
    merged = merge_extractions(extracted)
    conflicts_out = [
        PlacementConflictOut(
            placement=c.placement,
            variants=[ConflictVariantOut(upload_id=v.upload_id, players=v.players) for v in c.variants],
        )
        for c in merged.conflicts
    ]

    squads_out: list[ReviewSquadOut] = []
    n_unmatched = n_low = n_missing = 0

    for sr in sorted(match.squad_results, key=lambda s: s.placement):
        players_out: list[ReviewPlayerOut] = []
        squad_missing = False
        for pr in sorted(sr.player_results, key=lambda p: p.id):
            missing = pr.finishes is None
            squad_missing = squad_missing or missing
            players_out.append(
                ReviewPlayerOut(
                    player_result_id=pr.id,
                    ign_raw=pr.ign_raw,
                    finishes=pr.finishes,
                    player_id=pr.player_id,
                    matched=pr.player_id is not None,
                    match_confidence=pr.match_confidence,
                    finishes_missing=missing,
                )
            )

        flags: list[str] = []
        if sr.team_id is None:
            flags.append("unmatched_team")
            n_unmatched += 1
        if sr.match_confidence is not None and sr.match_confidence < LOW_CONFIDENCE:
            flags.append("low_confidence")
            n_low += 1
        if squad_missing:
            flags.append("missing_finishes")
            n_missing += 1

        squads_out.append(
            ReviewSquadOut(
                squad_result_id=sr.id,
                placement=sr.placement,
                team_id=sr.team_id,
                team_name=team_names.get(sr.team_id) if sr.team_id else None,
                team_finishes=sr.team_finishes,
                placement_points=sr.placement_points,
                finish_points=sr.finish_points,
                total_points=sr.total_points,
                match_confidence=sr.match_confidence,
                confirmed=sr.confirmed,
                needs_review=bool(flags),
                flags=flags,
                players=players_out,
            )
        )

    return ReviewOut(
        match_id=match.id,
        status=match.status.value,
        squads=squads_out,
        conflicts=conflicts_out,
        summary=ReviewSummary(
            squads=len(squads_out),
            unmatched=n_unmatched,
            low_confidence=n_low,
            missing_finishes=n_missing,
            conflicts=len(conflicts_out),
        ),
    )


@router.get("/matches/{match_id}/table", response_model=MatchTableOut)
def match_table(
    match_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    """Single-match points table: this match's squads ranked by placement."""
    match = db.scalar(
        select(Match)
        .where(Match.id == match_id)
        .options(selectinload(Match.squad_results))
    )
    if match is None:
        raise HTTPException(status_code=404, detail="Match not found")
    _assert_owns_match(db, match, user)

    _, team_names = load_roster(db, match.tournament_id)
    rows = [
        MatchTableRow(
            placement=sr.placement,
            team_id=sr.team_id,
            team_name=team_names.get(sr.team_id) if sr.team_id else None,
            team_finishes=sr.team_finishes,
            placement_points=sr.placement_points,
            finish_points=sr.finish_points,
            total_points=sr.total_points,
        )
        for sr in sorted(match.squad_results, key=lambda s: s.placement)
    ]
    return MatchTableOut(
        match_id=match.id,
        match_number=match.match_number,
        map=match.map,
        status=match.status.value,
        rows=rows,
    )


@router.get("/matches/{match_id}/review", response_model=ReviewOut)
def review_match(
    match_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    """Persisted draft results + confidence flags for the review grid.

    Conflicting placements (uploads disagree) are recomputed from the stored
    extractions and surfaced separately — they have no draft row to edit.
    """
    match = _load_match_for_review(db, match_id)
    _assert_owns_match(db, match, user)
    return _build_review(db, match)


def _rescore_squad(squad: SquadResult, scheme) -> None:
    finishes = team_finishes_from(p.finishes for p in squad.player_results)
    sc = score_squad(squad.placement, finishes, scheme.placement_points, scheme.points_per_finish)
    squad.team_finishes = sc.team_finishes
    squad.placement_points = sc.placement_points
    squad.finish_points = sc.finish_points
    squad.total_points = sc.total_points


@router.patch("/matches/{match_id}/results", response_model=ReviewOut)
def patch_results(
    match_id: int,
    payload: ResultsPatch,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    """Apply review-grid edits (fix IGNs, finishes, reassign team) and rescore.

    Only fields explicitly present in the request are changed. Rescoring runs for
    every touched squad. Manually setting a team marks it fully confident.
    """
    match = _load_match_for_review(db, match_id)
    _assert_owns_match(db, match, user)
    if match.status == MatchStatus.confirmed:
        raise HTTPException(status_code=409, detail="Match is confirmed; unlock not supported")

    tournament = db.get(Tournament, match.tournament_id)
    scheme = tournament.scoring_scheme
    squads_by_id = {sr.id: sr for sr in match.squad_results}
    valid_team_ids = {
        t for (t,) in db.execute(select(Team.id).where(Team.tournament_id == match.tournament_id))
    }

    for edit in payload.squads:
        squad = squads_by_id.get(edit.squad_result_id)
        if squad is None:
            raise HTTPException(
                status_code=404,
                detail=f"squad_result {edit.squad_result_id} not in match {match_id}",
            )

        fields = edit.model_fields_set
        if "team_id" in fields:
            if edit.team_id is not None and edit.team_id not in valid_team_ids:
                raise HTTPException(
                    status_code=400, detail=f"team {edit.team_id} not in this tournament"
                )
            squad.team_id = edit.team_id
            # A human decision is authoritative.
            squad.match_confidence = 1.0 if edit.team_id is not None else 0.0
        if "placement" in fields:
            squad.placement = edit.placement

        if edit.players is not None:
            pr_by_id = {pr.id: pr for pr in squad.player_results}
            for pe in edit.players:
                pr = pr_by_id.get(pe.player_result_id)
                if pr is None:
                    raise HTTPException(
                        status_code=404,
                        detail=f"player_result {pe.player_result_id} not in squad {squad.id}",
                    )
                pe_fields = pe.model_fields_set
                if "ign_raw" in pe_fields and pe.ign_raw is not None:
                    pr.ign_raw = pe.ign_raw
                if "finishes" in pe_fields:
                    pr.finishes = pe.finishes
                if "player_id" in pe_fields:
                    pr.player_id = pe.player_id

        _rescore_squad(squad, scheme)

    db.commit()
    return _build_review(db, _load_match_for_review(db, match_id))


def find_duplicate_placements(placements: list[int]) -> list[int]:
    """Return placements that appear more than once (sorted)."""
    seen: dict[int, int] = {}
    for p in placements:
        seen[p] = seen.get(p, 0) + 1
    return sorted(p for p, n in seen.items() if n > 1)


def find_duplicate_team_assignments(team_ids: list[int | None]) -> list[int]:
    """Return team ids assigned to more than one squad (ignoring None)."""
    seen: dict[int, int] = {}
    for tid in team_ids:
        if tid is not None:
            seen[tid] = seen.get(tid, 0) + 1
    return sorted(t for t, n in seen.items() if n > 1)


@router.post("/matches/{match_id}/reopen", response_model=ReviewOut)
def reopen_match(
    match_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    """Re-open a confirmed match for editing (confirmed -> reopened).

    Lets the source data (team, placement, finishes) be corrected; standings
    recompute when it is re-confirmed. Edits go through PATCH /results as usual.
    """
    match = _load_match_for_review(db, match_id)
    _assert_owns_match(db, match, user)
    if match.status != MatchStatus.confirmed:
        raise HTTPException(
            status_code=409, detail="Only a confirmed match can be re-opened"
        )
    match.status = MatchStatus.reopened
    for sr in match.squad_results:
        sr.confirmed = False
    db.commit()
    return _build_review(db, _load_match_for_review(db, match_id))


@router.post("/matches/{match_id}/confirm", response_model=ReviewOut)
def confirm_match(
    match_id: int,
    db: Session = Depends(get_db),
    user: AuthUser = Depends(current_user),
):
    """(Re-)validate and lock a match: status -> confirmed, rows confirmed.

    Confirmed matches are what cumulative standings aggregate, so they are
    re-validated on every confirm: no two squads may share a team, and no two
    squads may share a placement.
    """
    match = _load_match_for_review(db, match_id)
    _assert_owns_match(db, match, user)
    if match.status == MatchStatus.confirmed:
        return _build_review(db, match)  # idempotent no-op

    dup_teams = find_duplicate_team_assignments([sr.team_id for sr in match.squad_results])
    if dup_teams:
        raise HTTPException(
            status_code=409,
            detail=f"Team(s) {dup_teams} assigned to more than one squad in this match",
        )
    dup_places = find_duplicate_placements([sr.placement for sr in match.squad_results])
    if dup_places:
        raise HTTPException(
            status_code=409,
            detail=f"Placement(s) {dup_places} used by more than one squad in this match",
        )

    match.status = MatchStatus.confirmed
    for sr in match.squad_results:
        sr.confirmed = True
    db.commit()
    return _build_review(db, _load_match_for_review(db, match_id))
