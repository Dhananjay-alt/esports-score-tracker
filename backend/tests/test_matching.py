"""Tests for set-based squad -> team matching (correctness-critical)."""

from app.matching import RosterEntry, match_squad
from app.normalization import normalize_ign
from app.schemas import ExtractedPlayer

# Two teams. team_id 1 = Godlike, team_id 2 = Rivals.
GODLIKE = ["LEGEND艾Aakash", "TG·Maverick", "Leo Messi", "DiddyOnROOF"]
RIVALS = ["H2O×ATHENA", "INV×ZEUS", "A7 NuTriNO", "Mystc么MadMax"]


def _roster() -> list[RosterEntry]:
    roster: list[RosterEntry] = []
    pid = 1
    for team_id, igns in ((1, GODLIKE), (2, RIVALS)):
        for ign in igns:
            roster.append(RosterEntry(player_id=pid, team_id=team_id, ign_normalized=normalize_ign(ign)))
            pid += 1
    return roster


def _squad(*igns: str) -> list[ExtractedPlayer]:
    return [ExtractedPlayer(ign=i, finishes=0) for i in igns]


def test_exact_four_of_four_assigns_high_confidence():
    m = match_squad(1, _squad(*GODLIKE), _roster())
    assert m.team_id == 1
    assert m.confidence == 1.0


def test_three_of_four_still_assigns():
    # one IGN badly misread (the Devanagari-style failure mode from real data)
    squad = _squad("LEGEND艾Aakash", "TG·Maverick", "Leo Messi", "TotallyWrongName")
    m = match_squad(1, squad, _roster())
    assert m.team_id == 1
    assert m.confidence == 0.75


def test_two_strong_no_conflict_assigns_medium():
    squad = _squad("LEGEND艾Aakash", "TG·Maverick", "nobody1", "nobody2")
    m = match_squad(1, squad, _roster())
    assert m.team_id == 1
    assert m.confidence == 0.5


def test_two_vs_two_conflict_is_unassigned():
    squad = _squad("LEGEND艾Aakash", "TG·Maverick", "H2O×ATHENA", "INV×ZEUS")
    m = match_squad(1, squad, _roster())
    assert m.team_id is None
    assert "conflict" in m.reason.lower()


def test_one_match_is_unassigned():
    squad = _squad("TG·Maverick", "x1", "x2", "x3")
    m = match_squad(1, squad, _roster())
    assert m.team_id is None


def test_empty_roster_is_unassigned():
    m = match_squad(1, _squad(*GODLIKE), [])
    assert m.team_id is None
    assert m.confidence == 0.0


def test_partial_squad_all_matching_assigns():
    # only 3 players visible (cut off by scroll), all match -> assign
    m = match_squad(9, _squad("LEGEND艾Aakash", "TG·Maverick", "Leo Messi"), _roster())
    assert m.team_id == 1
    assert m.confidence == 1.0


def test_fuzzy_tolerates_minor_misreads():
    # symbol/char slips like the real extraction produced still match
    squad = _squad("LEGEND艾Aakash", "TG Maverick", "Leo Messi", "DiddyOnR00F")
    m = match_squad(1, squad, _roster())
    assert m.team_id == 1


def test_player_matches_carry_finishes_and_scores():
    squad = [ExtractedPlayer(ign="TG·Maverick", finishes=9)] + _squad("a", "b", "c")
    m = match_squad(1, squad, _roster())
    mav = m.players[0]
    assert mav.finishes == 9
    assert mav.matched_team_id == 1
    assert mav.score >= 90
