"""Scoring (correctness-critical).

    total_points = placement_points[placement] + points_per_finish * team_finishes
    team_finishes = sum(player finishes)

All values come from the tournament's scoring scheme; nothing is hardcoded.
Unreadable finishes (None) are excluded from the sum rather than guessed — the
review step lets a human fill them in before the match is confirmed.
"""

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass
class SquadScore:
    team_finishes: int
    placement_points: int
    finish_points: int
    total_points: int


def team_finishes_from(finishes: Iterable[int | None]) -> int:
    return sum(f for f in finishes if f is not None)


def score_squad(
    placement: int,
    team_finishes: int,
    placement_points: dict[str, int],
    points_per_finish: int,
) -> SquadScore:
    pp = int(placement_points.get(str(placement), 0))
    fp = int(points_per_finish) * int(team_finishes)
    return SquadScore(
        team_finishes=team_finishes,
        placement_points=pp,
        finish_points=fp,
        total_points=pp + fp,
    )
