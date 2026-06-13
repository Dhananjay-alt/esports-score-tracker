"""Tests for the extraction parser/validator (no network)."""

import json

import pytest
from pydantic import ValidationError

from app.extraction import _parse_and_validate, _strip_fences, content_type_for_key

VALID = (
    '{"match_screen":"ranking","squads":[{"placement":1,'
    '"players":[{"ign":"TG·Maverick","finishes":9},{"ign":"नितिन","finishes":null}]}]}'
)


def test_parses_plain_json():
    r = _parse_and_validate(VALID)
    assert r.squads[0].placement == 1
    assert r.squads[0].players[0].ign == "TG·Maverick"
    assert r.squads[0].players[1].finishes is None  # null preserved, not guessed


def test_strips_markdown_fences():
    fenced = f"```json\n{VALID}\n```"
    r = _parse_and_validate(fenced)
    assert r.squads[0].players[1].ign == "नितिन"  # Unicode survives


def test_strips_prose_around_json():
    noisy = f"Here is the result:\n{VALID}\nLet me know if you need anything else."
    r = _parse_and_validate(noisy)
    assert r.match_screen == "ranking"


def test_partial_squad_allowed():
    partial = '{"squads":[{"placement":10,"players":[{"ign":"OnlyOne","finishes":2}]}]}'
    r = _parse_and_validate(partial)
    assert len(r.squads[0].players) == 1


def test_invalid_json_raises():
    with pytest.raises(json.JSONDecodeError):
        _parse_and_validate("not json at all")


def test_missing_required_field_raises():
    with pytest.raises(ValidationError):
        _parse_and_validate('{"squads":[{"players":[{"ign":"X","finishes":1}]}]}')


@pytest.mark.parametrize(
    "key, expected",
    [
        ("match_1/abc.png", "image/png"),
        ("match_1/abc.jpg", "image/jpeg"),
        ("match_1/abc.jpeg", "image/jpeg"),
        ("match_1/abc.webp", "image/webp"),
        ("noext", "image/png"),
    ],
)
def test_content_type_for_key(key, expected):
    assert content_type_for_key(key) == expected


def test_strip_fences_idempotent_on_clean():
    assert _strip_fences(VALID) == VALID
