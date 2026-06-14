"""Set-based squad -> team matching.

We match the *cluster*, never player-by-player as the primary mechanism. For each
extracted squad we fuzzy-match every IGN against the whole roster, tally which
roster team the matched players belong to, and assign the team by majority vote:

- >= 3 matched players agree on a team  -> assign (high confidence)
- exactly 2 agree, both strong, no rival -> assign (medium confidence)
- otherwise                              -> leave unassigned, flag for review

Fuzzy comparison uses RapidFuzz on the normalized IGNs (see normalization.py).
Because normalization collapses an IGN to a single alphanumeric token,
``fuzz.ratio`` (Levenshtein-based) is the right metric.
"""

from dataclasses import dataclass

from rapidfuzz import fuzz

from app.normalization import normalize_ign
from app.schemas import ExtractedPlayer

FUZZY_THRESHOLD = 80.0  # min score to count an IGN as matching a roster player
STRONG_SCORE = 90.0  # avg score required to accept a 2-vote assignment


@dataclass
class RosterEntry:
    player_id: int
    team_id: int
    ign_normalized: str


@dataclass
class PlayerMatch:
    ign: str
    finishes: int | None
    matched_player_id: int | None
    matched_team_id: int | None
    score: float


@dataclass
class SquadMatch:
    placement: int
    team_id: int | None
    confidence: float
    reason: str
    players: list[PlayerMatch]


def _best_match(normalized: str, roster: list[RosterEntry]) -> tuple[RosterEntry | None, float]:
    best: RosterEntry | None = None
    best_score = 0.0
    for entry in roster:
        score = fuzz.ratio(normalized, entry.ign_normalized)
        if score > best_score:
            best_score, best = score, entry
    return best, best_score


def match_squad(
    placement: int,
    players: list[ExtractedPlayer],
    roster: list[RosterEntry],
    *,
    threshold: float = FUZZY_THRESHOLD,
    strong: float = STRONG_SCORE,
) -> SquadMatch:
    player_matches: list[PlayerMatch] = []
    votes: dict[int, list[float]] = {}

    for p in players:
        normalized = normalize_ign(p.ign)
        entry, score = _best_match(normalized, roster) if roster else (None, 0.0)
        if entry is not None and score >= threshold:
            player_matches.append(
                PlayerMatch(p.ign, p.finishes, entry.player_id, entry.team_id, score)
            )
            votes.setdefault(entry.team_id, []).append(score)
        else:
            player_matches.append(PlayerMatch(p.ign, p.finishes, None, None, score))

    n = len(players)
    if not votes:
        return SquadMatch(placement, None, 0.0, "no roster players matched", player_matches)

    # Rank teams by (vote count, then total score).
    ranked = sorted(votes.items(), key=lambda kv: (len(kv[1]), sum(kv[1])), reverse=True)
    top_team, top_scores = ranked[0]
    top_votes = len(top_scores)
    avg = sum(top_scores) / top_votes
    second_votes = len(ranked[1][1]) if len(ranked) > 1 else 0
    confidence = round(top_votes / n, 2) if n else 0.0

    if top_votes >= 3:
        return SquadMatch(
            placement, top_team, confidence,
            f"{top_votes}/{n} players matched team {top_team}", player_matches,
        )
    if top_votes == 2 and avg >= strong and second_votes < 2:
        return SquadMatch(
            placement, top_team, confidence,
            f"2/{n} strong matches (avg {avg:.0f}), no conflict", player_matches,
        )

    if second_votes == top_votes:
        reason = f"conflict: {top_votes} vs {second_votes} votes across teams — needs manual assignment"
    else:
        reason = f"only {top_votes}/{n} matched (low confidence) — needs manual assignment"
    return SquadMatch(placement, None, confidence, reason, player_matches)
