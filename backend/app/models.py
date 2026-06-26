"""SQLAlchemy ORM models for the score tracker.

Schema mirrors the project brief. Notes on a couple of choices:
- Integer autoincrement primary keys throughout.
- ``tournaments.owner_id`` is nullable until auth lands (Phase 10).
- ``player_results.finishes`` is nullable: extraction returns ``null`` for an
  unreadable finish count rather than guessing, and that flows into draft rows.
- ``match_confidence`` columns are nullable so manually entered rows (no AI) are
  representable.
- Standings are NOT a table; they are computed by aggregating ``squad_results``.
"""

import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, TimestampMixin


class MatchStatus(str, enum.Enum):
    draft = "draft"
    confirmed = "confirmed"
    reopened = "reopened"  # was confirmed, now being edited; re-confirm to lock again


class LiveSessionStatus(str, enum.Enum):
    active = "active"
    ended = "ended"


class LivePlayerStatus(str, enum.Enum):
    alive = "alive"
    knocked = "knocked"
    killed = "killed"


class ScoringScheme(TimestampMixin, Base):
    __tablename__ = "scoring_schemes"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    game: Mapped[str] = mapped_column(String(60), nullable=False)
    # e.g. {"1": 10, "2": 6, ...} — placement rank -> points
    placement_points: Mapped[dict] = mapped_column(JSONB, nullable=False)
    points_per_finish: Mapped[int] = mapped_column(Integer, nullable=False)
    # ordered list, e.g. ["wins", "total_finishes", "best_placement"]
    tiebreakers: Mapped[list] = mapped_column(JSONB, nullable=False)

    tournaments: Mapped[list["Tournament"]] = relationship(back_populates="scoring_scheme")


class Tournament(TimestampMixin, Base):
    __tablename__ = "tournaments"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    game: Mapped[str] = mapped_column(String(60), nullable=False)
    scoring_scheme_id: Mapped[int] = mapped_column(
        ForeignKey("scoring_schemes.id"), nullable=False
    )

    scoring_scheme: Mapped["ScoringScheme"] = relationship(back_populates="tournaments")
    teams: Mapped[list["Team"]] = relationship(
        back_populates="tournament", cascade="all, delete-orphan"
    )
    matches: Mapped[list["Match"]] = relationship(
        back_populates="tournament", cascade="all, delete-orphan"
    )


class Team(TimestampMixin, Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(primary_key=True)
    tournament_id: Mapped[int] = mapped_column(
        ForeignKey("tournaments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    tag: Mapped[str | None] = mapped_column(String(40), nullable=True)

    tournament: Mapped["Tournament"] = relationship(back_populates="teams")
    players: Mapped[list["Player"]] = relationship(
        back_populates="team", cascade="all, delete-orphan"
    )
    squad_results: Mapped[list["SquadResult"]] = relationship(back_populates="team")


class Player(TimestampMixin, Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ign: Mapped[str] = mapped_column(String(120), nullable=False)
    # NFKC-normalized, tag-stripped, alnum-only, lowercased — used for matching.
    ign_normalized: Mapped[str] = mapped_column(String(120), nullable=False, index=True)

    team: Mapped["Team"] = relationship(back_populates="players")
    player_results: Mapped[list["PlayerResult"]] = relationship(back_populates="player")


class Match(TimestampMixin, Base):
    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint("tournament_id", "match_number", name="uq_match_number_per_tournament"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tournament_id: Mapped[int] = mapped_column(
        ForeignKey("tournaments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_number: Mapped[int] = mapped_column(Integer, nullable=False)
    map: Mapped[str | None] = mapped_column(String(60), nullable=True)
    status: Mapped[MatchStatus] = mapped_column(
        Enum(MatchStatus, name="match_status"),
        nullable=False,
        default=MatchStatus.draft,
        server_default=MatchStatus.draft.value,
    )

    tournament: Mapped["Tournament"] = relationship(back_populates="matches")
    uploads: Mapped[list["MatchUpload"]] = relationship(
        back_populates="match", cascade="all, delete-orphan"
    )
    squad_results: Mapped[list["SquadResult"]] = relationship(
        back_populates="match", cascade="all, delete-orphan"
    )


class MatchUpload(TimestampMixin, Base):
    __tablename__ = "match_uploads"
    __table_args__ = (
        UniqueConstraint("match_id", "image_hash", name="uq_upload_hash_per_match"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int] = mapped_column(
        ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_hash: Mapped[str] = mapped_column(String(64), nullable=False)  # sha256 hex
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    extracted_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    match: Mapped["Match"] = relationship(back_populates="uploads")


class SquadResult(TimestampMixin, Base):
    __tablename__ = "squad_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int] = mapped_column(
        ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # null = unmatched/unknown squad, flagged for manual assignment in review.
    team_id: Mapped[int | None] = mapped_column(
        ForeignKey("teams.id", ondelete="SET NULL"), nullable=True, index=True
    )
    placement: Mapped[int] = mapped_column(Integer, nullable=False)
    team_finishes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    placement_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    finish_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    match_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    match: Mapped["Match"] = relationship(back_populates="squad_results")
    team: Mapped["Team | None"] = relationship(back_populates="squad_results")
    player_results: Mapped[list["PlayerResult"]] = relationship(
        back_populates="squad_result", cascade="all, delete-orphan"
    )


class PlayerResult(TimestampMixin, Base):
    __tablename__ = "player_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    squad_result_id: Mapped[int] = mapped_column(
        ForeignKey("squad_results.id", ondelete="CASCADE"), nullable=False, index=True
    )
    player_id: Mapped[int | None] = mapped_column(
        ForeignKey("players.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ign_raw: Mapped[str] = mapped_column(String(120), nullable=False)  # exactly as read
    finishes: Mapped[int | None] = mapped_column(Integer, nullable=True)  # null = unreadable
    match_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    squad_result: Mapped["SquadResult"] = relationship(back_populates="player_results")
    player: Mapped["Player | None"] = relationship(back_populates="player_results")


# --- Live broadcast (Phase 12) ---


class LiveSession(TimestampMixin, Base):
    __tablename__ = "live_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    tournament_id: Mapped[int] = mapped_column(
        ForeignKey("tournaments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_id: Mapped[int | None] = mapped_column(
        ForeignKey("matches.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[LiveSessionStatus] = mapped_column(
        Enum(LiveSessionStatus, name="live_session_status"),
        nullable=False,
        default=LiveSessionStatus.active,
        server_default=LiveSessionStatus.active.value,
    )
    kill_points: Mapped[int] = mapped_column(Integer, nullable=False)  # copied from scheme
    overlay_token: Mapped[str] = mapped_column(String(36), nullable=False, unique=True)
    ended_at: Mapped[datetime | None] = mapped_column(nullable=True)

    team_states: Mapped[list["LiveTeamState"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class LiveTeamState(Base):
    __tablename__ = "live_team_state"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("live_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    team_id: Mapped[int] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), nullable=False
    )
    base_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    in_blue_zone: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    eliminated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    locked_placement: Mapped[int | None] = mapped_column(Integer, nullable=True)

    session: Mapped["LiveSession"] = relationship(back_populates="team_states")
    team: Mapped["Team"] = relationship()
    player_states: Mapped[list["LivePlayerState"]] = relationship(
        back_populates="team_state", cascade="all, delete-orphan"
    )


class LivePlayerState(Base):
    __tablename__ = "live_player_state"

    id: Mapped[int] = mapped_column(primary_key=True)
    live_team_state_id: Mapped[int] = mapped_column(
        ForeignKey("live_team_state.id", ondelete="CASCADE"), nullable=False, index=True
    )
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[LivePlayerStatus] = mapped_column(
        Enum(LivePlayerStatus, name="live_player_status"),
        nullable=False,
        default=LivePlayerStatus.alive,
        server_default=LivePlayerStatus.alive.value,
    )
    health: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    kills: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    team_state: Mapped["LiveTeamState"] = relationship(back_populates="player_states")
    player: Mapped["Player"] = relationship()
