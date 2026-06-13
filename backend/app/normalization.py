"""IGN normalization.

Used both when storing roster players (``players.ign_normalized``) and when
matching extracted squad IGNs to the roster (Phase 5). The raw IGN is always
preserved separately; this only produces the matching key.

Algorithm:
  1. Unicode NFKC normalize.
  2. Split on known clan-tag separators (e.g. ``×``, ``丨``, ``·``, ``|``). When
     a separator is present the player name is, by convention, the segment with
     the most alphanumeric characters (clan tags are short) — this strips a tag
     whether it appears as a prefix (``TG·Maverick``) or suffix (``Maverick·TG``).
  3. Keep only letters, digits, and Unicode combining marks; drop punctuation,
     symbols, and whitespace. Combining marks are kept so Devanagari matras and
     similar diacritics are preserved (dropping them corrupts the name).
  4. Casefold (Unicode-correct lowercasing).

IGNs that are *only* a tag fall back to the full form so they never normalize to
an empty string.
"""

import re
import unicodedata

# Characters commonly used to separate a clan tag from a player name.
_CLAN_SEPARATORS = "×丨·・｜|∙•⋅丶／/\\~～"
_SEP_SPLIT = re.compile("[" + "".join(re.escape(c) for c in _CLAN_SEPARATORS) + "]")


def _keep(ch: str) -> bool:
    # Letters/digits across scripts, plus combining marks (e.g. Devanagari matras).
    return ch.isalnum() or unicodedata.category(ch).startswith("M")


def _clean(s: str) -> str:
    return "".join(ch for ch in s if _keep(ch)).casefold()


def normalize_ign(ign: str) -> str:
    """Return the normalized matching key for an in-game name."""
    s = unicodedata.normalize("NFKC", ign or "")

    segments = _SEP_SPLIT.split(s)
    if len(segments) > 1:
        # Pick the segment with the most alphanumeric characters as the name.
        best = max(segments, key=lambda seg: sum(c.isalnum() for c in seg))
        core = _clean(best)
        if core:
            return core

    return _clean(s)
