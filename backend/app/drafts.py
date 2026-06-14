"""Draft result building: extraction JSON -> scored draft squad/player results.

Pipeline (Phases 4-6 wired together):
  merge uploads by placement  ->  set-based squad->team matching  ->  scoring

Conflicting placements (uploads disagree) are NOT turned into draft rows; they
are returned so the review layer can surface them. Existing draft rows for the
match are replaced on each run. Nothing here confirms anything — every row is
written with confirmed=False.
"""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.matching import RosterEntry, match_squad
from app.merge import MergeResult, merge_extractions
from app.models import Match, Player, PlayerResult, SquadResult, Team, Tournament
from app.schemas import ExtractionResult
from app.scoring import score_squad, team_finishes_from


def load_roster(db: Session, tournament_id: int) -> tuple[list[RosterEntry], dict[int, str]]:
    rows = db.execute(
        select(Player.id, Player.team_id, Player.ign_normalized, Team.name)
        .join(Team, Player.team_id == Team.id)
        .where(Team.tournament_id == tournament_id)
    ).all()
    roster = [RosterEntry(player_id=r[0], team_id=r[1], ign_normalized=r[2]) for r in rows]
    team_names = {r[1]: r[3] for r in rows}
    return roster, team_names


def build_draft_results(db: Session, match: Match) -> MergeResult:
    """(Re)build draft squad/player results for a match from its extractions."""
    tournament = db.get(Tournament, match.tournament_id)
    scheme = tournament.scoring_scheme

    extracted = [
        (u.id, ExtractionResult.model_validate(u.extracted_json))
        for u in match.uploads
        if u.extracted_json
    ]
    merged = merge_extractions(extracted)
    roster, _ = load_roster(db, match.tournament_id)

    # Replace any prior drafts for this match (cascade removes player_results).
    db.execute(delete(SquadResult).where(SquadResult.match_id == match.id))
    db.flush()

    for ms in merged.squads:
        sm = match_squad(ms.placement, ms.players, roster)
        finishes = team_finishes_from(p.finishes for p in ms.players)
        sc = score_squad(ms.placement, finishes, scheme.placement_points, scheme.points_per_finish)

        squad = SquadResult(
            match_id=match.id,
            team_id=sm.team_id,
            placement=ms.placement,
            team_finishes=sc.team_finishes,
            placement_points=sc.placement_points,
            finish_points=sc.finish_points,
            total_points=sc.total_points,
            match_confidence=sm.confidence,
            confirmed=False,
        )
        squad.player_results = [
            PlayerResult(
                player_id=pm.matched_player_id,
                ign_raw=pm.ign,
                finishes=pm.finishes,
                match_confidence=round(pm.score / 100, 2),
            )
            for pm in sm.players
        ]
        db.add(squad)

    db.commit()
    return merged
