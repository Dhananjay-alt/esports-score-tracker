"""Tests for standings exporters."""

from app.exports import standings_csv, standings_png
from app.standings import TeamStanding


def _rows():
    return [
        TeamStanding(team_id=1, team_name="Team Godlike", matches_played=2, total_points=45,
                     placement_points=20, finish_points=25, total_finishes=25, wins=2,
                     best_placement=1, rank=1),
        TeamStanding(team_id=2, team_name="Team Rivals", matches_played=2, total_points=20,
                     placement_points=12, finish_points=8, total_finishes=8, wins=0,
                     best_placement=2, rank=2),
    ]


def test_csv_has_header_and_rows():
    csv_text = standings_csv(_rows())
    lines = csv_text.strip().splitlines()
    assert lines[0].startswith("rank,team,matches_played,total_points")
    assert "Team Godlike" in lines[1]
    assert lines[1].split(",")[0] == "1"
    assert len(lines) == 3  # header + 2 teams


def test_csv_blanks_unset_best_placement():
    s = TeamStanding(team_id=9, team_name="Empty", rank=1)  # best_placement defaults to sentinel
    csv_text = standings_csv([s])
    assert csv_text.strip().splitlines()[1].endswith(",")  # best_placement column blank


def test_png_returns_png_bytes():
    png = standings_png("Overall Standings — Test", "BGMI Standard · 2 matches", _rows())
    assert png[:8] == b"\x89PNG\r\n\x1a\n"  # PNG signature
    assert len(png) > 1000


def test_png_handles_empty_rows():
    png = standings_png("Overall Standings — Empty", "no matches", [])
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
