"""Multi-screenshot merge & dedupe.

A single lobby spans several scrolled screenshots, so a match can have multiple
uploads. A given placement appears once per match, so we merge extracted squads
keyed by placement:

- placement seen in one upload (or identical across uploads) -> merged squad
- placement seen with DIFFERING data across uploads          -> conflict, both
  variants surfaced for the review grid (never silently picked)

Identical-image dedupe already happens at upload time via the sha256 unique
constraint; this handles *overlapping* (different) screenshots of the same lobby.
"""

from dataclasses import dataclass

from app.schemas import ExtractedPlayer, ExtractedSquad, ExtractionResult


@dataclass
class MergedSquad:
    placement: int
    players: list[ExtractedPlayer]
    source_upload_ids: list[int]


@dataclass
class SquadVariant:
    upload_id: int
    players: list[ExtractedPlayer]


@dataclass
class PlacementConflict:
    placement: int
    variants: list[SquadVariant]


@dataclass
class MergeResult:
    squads: list[MergedSquad]
    conflicts: list[PlacementConflict]


def _signature(players: list[ExtractedPlayer]) -> tuple:
    """Order-independent identity of a squad's reading (ign + finishes)."""
    return tuple(sorted((p.ign, p.finishes if p.finishes is not None else -1) for p in players))


def merge_extractions(items: list[tuple[int, ExtractionResult]]) -> MergeResult:
    """Merge per-upload extractions into one set of squads, flagging conflicts."""
    by_placement: dict[int, list[tuple[int, ExtractedSquad]]] = {}
    for upload_id, result in items:
        for squad in result.squads:
            by_placement.setdefault(squad.placement, []).append((upload_id, squad))

    squads: list[MergedSquad] = []
    conflicts: list[PlacementConflict] = []

    for placement in sorted(by_placement):
        entries = by_placement[placement]
        signatures = {_signature(sq.players) for _, sq in entries}
        if len(signatures) == 1:
            squads.append(
                MergedSquad(
                    placement=placement,
                    players=entries[0][1].players,
                    source_upload_ids=[uid for uid, _ in entries],
                )
            )
        else:
            conflicts.append(
                PlacementConflict(
                    placement=placement,
                    variants=[SquadVariant(upload_id=uid, players=sq.players) for uid, sq in entries],
                )
            )

    return MergeResult(squads=squads, conflicts=conflicts)
