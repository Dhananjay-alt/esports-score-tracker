"""Pydantic v2 request/response schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# --- Scoring schemes ---


class ScoringSchemeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    game: str = Field(min_length=1, max_length=60)
    # placement rank (as string key) -> points
    placement_points: dict[str, int]
    points_per_finish: int = Field(ge=0)
    tiebreakers: list[str]


class ScoringSchemeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    game: str
    placement_points: dict[str, int]
    points_per_finish: int
    tiebreakers: list[str]
    created_at: datetime


# --- Tournaments ---


class TournamentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    game: str = Field(min_length=1, max_length=60)
    scoring_scheme_id: int


class TournamentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    game: str
    owner_id: str | None
    scoring_scheme_id: int
    created_at: datetime


class TournamentDetailOut(TournamentOut):
    scoring_scheme: ScoringSchemeOut


# --- Roster (teams + players) ---


class PlayerCreate(BaseModel):
    ign: str = Field(min_length=1, max_length=120)


class PlayerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ign: str
    ign_normalized: str


class TeamCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    tag: str | None = Field(default=None, max_length=40)
    players: list[PlayerCreate] = Field(default_factory=list)


class TeamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    tag: str | None
    players: list[PlayerOut]


class RosterOut(BaseModel):
    tournament_id: int
    teams: list[TeamOut]


# --- Matches + uploads ---


class MatchCreate(BaseModel):
    match_number: int = Field(ge=1)
    map: str | None = Field(default=None, max_length=60)


class MatchUploadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    match_id: int
    image_hash: str
    storage_path: str
    created_at: datetime
    url: str | None = None  # resolved per storage backend, not a DB column


class MatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tournament_id: int
    match_number: int
    map: str | None
    status: str
    created_at: datetime


class MatchDetailOut(MatchOut):
    uploads: list[MatchUploadOut]


# --- Extraction contract (validates the model's JSON output) ---


class ExtractedPlayer(BaseModel):
    ign: str = Field(min_length=1)
    finishes: int | None = None  # null when unreadable; never guessed


class ExtractedSquad(BaseModel):
    placement: int = Field(ge=1)
    players: list[ExtractedPlayer]


class ExtractionResult(BaseModel):
    match_screen: str = "ranking"
    squads: list[ExtractedSquad]


class UploadExtraction(BaseModel):
    upload_id: int
    image_hash: str
    squads: list[ExtractedSquad] | None = None
    error: str | None = None


class ExtractResponse(BaseModel):
    match_id: int
    results: list[UploadExtraction]


# --- Match preview (merge + squad->team matching, not persisted) ---


class PlayerMatchOut(BaseModel):
    ign: str
    finishes: int | None
    matched_player_id: int | None
    matched_team_id: int | None
    score: float


class SquadMatchOut(BaseModel):
    placement: int
    team_id: int | None
    team_name: str | None
    confidence: float
    reason: str
    source_upload_ids: list[int]
    players: list[PlayerMatchOut]


class ConflictVariantOut(BaseModel):
    upload_id: int
    players: list[ExtractedPlayer]


class PlacementConflictOut(BaseModel):
    placement: int
    variants: list[ConflictVariantOut]


class MatchPreviewOut(BaseModel):
    match_id: int
    squads: list[SquadMatchOut]
    conflicts: list[PlacementConflictOut]
    unmatched_count: int


# --- Review grid (persisted draft results + flags) ---


class ReviewPlayerOut(BaseModel):
    player_result_id: int
    ign_raw: str
    finishes: int | None
    player_id: int | None
    matched: bool
    match_confidence: float | None
    finishes_missing: bool


class ReviewSquadOut(BaseModel):
    squad_result_id: int
    placement: int
    team_id: int | None
    team_name: str | None
    team_finishes: int
    placement_points: int
    finish_points: int
    total_points: int
    match_confidence: float | None
    confirmed: bool
    needs_review: bool
    flags: list[str]
    players: list[ReviewPlayerOut]


class ReviewSummary(BaseModel):
    squads: int
    unmatched: int
    low_confidence: int
    missing_finishes: int
    conflicts: int


class ReviewOut(BaseModel):
    match_id: int
    status: str
    squads: list[ReviewSquadOut]
    conflicts: list[PlacementConflictOut]
    summary: ReviewSummary


# --- Review edits (PATCH /matches/{id}/results) ---
# All fields optional; only keys explicitly present in the request are applied
# (checked via model_fields_set), so finishes can be set to null deliberately.


class PlayerResultEdit(BaseModel):
    player_result_id: int
    ign_raw: str | None = None
    finishes: int | None = None
    player_id: int | None = None


class SquadResultEdit(BaseModel):
    squad_result_id: int
    team_id: int | None = None
    placement: int | None = None
    players: list[PlayerResultEdit] | None = None


class ResultsPatch(BaseModel):
    squads: list[SquadResultEdit]


# --- Match table (single match points table) ---


class MatchTableRow(BaseModel):
    placement: int
    team_id: int | None
    team_name: str | None
    team_finishes: int
    placement_points: int
    finish_points: int
    total_points: int


class MatchTableOut(BaseModel):
    match_id: int
    match_number: int
    map: str | None
    status: str
    rows: list[MatchTableRow]


# --- Cumulative standings ---


class StandingRow(BaseModel):
    rank: int
    team_id: int
    team_name: str
    matches_played: int
    total_points: int
    placement_points: int
    finish_points: int
    total_finishes: int
    wins: int
    best_placement: int


class StandingsOut(BaseModel):
    tournament_id: int
    scoring_scheme: str
    tiebreakers: list[str]
    matches_counted: int
    rows: list[StandingRow]


# --- Live broadcast (Phase 12) ---


class LiveSessionCreate(BaseModel):
    name: str | None = Field(default=None, max_length=160)
    match_id: int | None = None


class LiveSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tournament_id: int
    match_id: int | None
    name: str
    status: str
    kill_points: int
    overlay_token: str
    created_at: datetime
    ended_at: datetime | None


class LivePlayerSnapshot(BaseModel):
    player_id: int
    ign: str
    status: str
    health: int
    kills: int


class LiveTeamSnapshot(BaseModel):
    rank: int
    team_id: int
    name: str
    tag: str | None
    base_points: int
    placement_points: int
    kills: int
    total_points: int
    in_blue_zone: bool
    eliminated: bool
    locked_placement: int | None
    players: list[LivePlayerSnapshot]


class LiveSnapshot(BaseModel):
    session_id: int
    name: str
    status: str
    kill_points: int
    teams: list[LiveTeamSnapshot]
