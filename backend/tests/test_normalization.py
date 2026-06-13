"""Tests for IGN normalization — the matching key used across the app."""

import pytest

from app.normalization import normalize_ign


@pytest.mark.parametrize(
    "raw, expected",
    [
        # Plain names
        ("Leo Messi", "leomessi"),
        ("DiddyOnROOF", "diddyonroof"),
        # Leading clan tag + separator is stripped
        ("TG·Maverick", "maverick"),
        ("XYZ×ShadowKing", "shadowking"),
        ("ABC丨Sniper", "sniper"),
        ("ABC|Sniper", "sniper"),
        # Trailing clan tag
        ("Sniper·ABC", "sniper"),
        # Case folding + spaces/punctuation dropped
        ("Pro_Gamer 99", "progamer99"),
        # CJK / Devanagari letters are preserved (Unicode-aware alnum)
        ("艾Aakash", "艾aakash"),
        ("नितिन", "नितिन"),
        # Full-width digits normalize via NFKC then survive
        ("Player１２３", "player123"),
        # An IGN that is only a tag falls back rather than going empty
        ("XXX×", "xxx"),
        # Bare leading separator is removed
        ("丨ProGamer", "progamer"),
        # Empty / whitespace
        ("", ""),
        ("   ", ""),
    ],
)
def test_normalize_ign(raw, expected):
    assert normalize_ign(raw) == expected


def test_normalization_is_idempotent():
    for raw in ["TG·Maverick", "艾Aakash", "Leo Messi", "XYZ×ShadowKing"]:
        once = normalize_ign(raw)
        assert normalize_ign(once) == once
