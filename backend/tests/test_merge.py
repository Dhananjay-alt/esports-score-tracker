"""Tests for multi-screenshot merge & dedupe by placement."""

from app.merge import merge_extractions
from app.schemas import ExtractedPlayer, ExtractedSquad, ExtractionResult


def _squad(placement: int, players: list[tuple[str, int | None]]) -> ExtractedSquad:
    return ExtractedSquad(
        placement=placement,
        players=[ExtractedPlayer(ign=i, finishes=f) for i, f in players],
    )


def _result(*squads: ExtractedSquad) -> ExtractionResult:
    return ExtractionResult(squads=list(squads))


def test_single_upload_merges_trivially():
    r = _result(_squad(1, [("A", 1), ("B", 0)]), _squad(2, [("C", 3)]))
    out = merge_extractions([(10, r)])
    assert {s.placement for s in out.squads} == {1, 2}
    assert out.conflicts == []
    assert out.squads[0].source_upload_ids == [10]


def test_disjoint_placements_across_uploads_combine():
    r1 = _result(_squad(1, [("A", 1)]))
    r2 = _result(_squad(2, [("B", 2)]))
    out = merge_extractions([(10, r1), (11, r2)])
    assert {s.placement for s in out.squads} == {1, 2}
    assert not out.conflicts


def test_identical_overlap_dedupes_and_tracks_sources():
    sq = _squad(1, [("A", 1), ("B", 0)])
    out = merge_extractions([(10, _result(sq)), (11, _result(sq))])
    assert len(out.squads) == 1
    assert sorted(out.squads[0].source_upload_ids) == [10, 11]
    assert not out.conflicts


def test_identical_is_order_independent():
    r1 = _result(_squad(1, [("A", 1), ("B", 0)]))
    r2 = _result(_squad(1, [("B", 0), ("A", 1)]))  # same players, different order
    out = merge_extractions([(10, r1), (11, r2)])
    assert len(out.squads) == 1
    assert not out.conflicts


def test_conflicting_placement_is_surfaced_not_picked():
    r1 = _result(_squad(1, [("A", 1), ("B", 0)]))
    r2 = _result(_squad(1, [("A", 9), ("B", 0)]))  # disagree on A's finishes
    out = merge_extractions([(10, r1), (11, r2)])
    assert out.squads == []
    assert len(out.conflicts) == 1
    conflict = out.conflicts[0]
    assert conflict.placement == 1
    assert {v.upload_id for v in conflict.variants} == {10, 11}


def test_mixed_agree_and_conflict():
    r1 = _result(_squad(1, [("A", 1)]), _squad(2, [("C", 0)]))
    r2 = _result(_squad(1, [("A", 1)]), _squad(2, [("C", 5)]))  # placement 2 conflicts
    out = merge_extractions([(10, r1), (11, r2)])
    assert [s.placement for s in out.squads] == [1]
    assert [c.placement for c in out.conflicts] == [2]
