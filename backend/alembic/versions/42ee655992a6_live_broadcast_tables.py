"""live broadcast tables

Revision ID: 42ee655992a6
Revises: f8eb6a2b510a
Create Date: 2026-06-26 07:54:37.431068

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '42ee655992a6'
down_revision: Union[str, None] = 'f8eb6a2b510a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    session_status = postgresql.ENUM("active", "ended", name="live_session_status")
    player_status = postgresql.ENUM("alive", "knocked", "killed", name="live_player_status")
    session_status.create(bind, checkfirst=True)
    player_status.create(bind, checkfirst=True)

    op.create_table(
        "live_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("tournament_id", sa.Integer(), nullable=False),
        sa.Column("match_id", sa.Integer(), nullable=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column(
            "status",
            postgresql.ENUM("active", "ended", name="live_session_status", create_type=False),
            server_default="active",
            nullable=False,
        ),
        sa.Column("kill_points", sa.Integer(), nullable=False),
        sa.Column("overlay_token", sa.String(length=36), nullable=False),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tournament_id"], ["tournaments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("overlay_token", name="uq_live_sessions_overlay_token"),
    )
    op.create_index("ix_live_sessions_tournament_id", "live_sessions", ["tournament_id"])

    op.create_table(
        "live_team_state",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("base_points", sa.Integer(), nullable=False),
        sa.Column("in_blue_zone", sa.Boolean(), nullable=False),
        sa.Column("eliminated", sa.Boolean(), nullable=False),
        sa.Column("locked_placement", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["session_id"], ["live_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_live_team_state_session_id", "live_team_state", ["session_id"])

    op.create_table(
        "live_player_state",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("live_team_state_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            postgresql.ENUM("alive", "knocked", "killed", name="live_player_status", create_type=False),
            server_default="alive",
            nullable=False,
        ),
        sa.Column("health", sa.Integer(), nullable=False),
        sa.Column("kills", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["live_team_state_id"], ["live_team_state.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_live_player_state_live_team_state_id", "live_player_state", ["live_team_state_id"]
    )


def downgrade() -> None:
    op.drop_table("live_player_state")
    op.drop_table("live_team_state")
    op.drop_table("live_sessions")
    op.execute("DROP TYPE IF EXISTS live_player_status")
    op.execute("DROP TYPE IF EXISTS live_session_status")
