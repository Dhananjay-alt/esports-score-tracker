"""Seed reference data — the default BGMI scoring scheme.

Idempotent: running it twice will not create duplicates. Invoke with:

    python -m app.seed
"""

from sqlalchemy import select

from app.database import SessionLocal
from app.models import ScoringScheme

# Standard BGMI points: placement rank -> points, plus 1 point per finish.
DEFAULT_BGMI_SCHEME = {
    "name": "BGMI Standard",
    "game": "BGMI",
    "placement_points": {
        "1": 10,
        "2": 6,
        "3": 5,
        "4": 4,
        "5": 3,
        "6": 2,
        "7": 1,
        "8": 1,
    },
    "points_per_finish": 1,
    # Tiebreakers (applied in order after total_points). placement_points first:
    # a team that reached its total via better placements ranks above one that
    # got there via finishes.
    "tiebreakers": ["placement_points", "wins", "total_finishes", "best_placement"],
}


def seed_default_scheme() -> ScoringScheme:
    with SessionLocal() as db:
        existing = db.scalar(
            select(ScoringScheme).where(
                ScoringScheme.name == DEFAULT_BGMI_SCHEME["name"],
                ScoringScheme.game == DEFAULT_BGMI_SCHEME["game"],
            )
        )
        if existing:
            print(f"Scoring scheme already present (id={existing.id}): {existing.name}")
            return existing

        scheme = ScoringScheme(**DEFAULT_BGMI_SCHEME)
        db.add(scheme)
        db.commit()
        db.refresh(scheme)
        print(f"Seeded scoring scheme (id={scheme.id}): {scheme.name}")
        return scheme


if __name__ == "__main__":
    seed_default_scheme()
