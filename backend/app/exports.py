"""Standings exporters: CSV and a rendered PNG image.

The PNG uses Pillow's bundled DejaVuSans (via ImageFont.load_default(size=...)),
so it needs no system fonts and works in a slim container. Team names with
scripts outside DejaVu's coverage (e.g. CJK/Devanagari) may render as boxes.
"""

import csv
import io

from PIL import Image, ImageDraw, ImageFont

from app.standings import TeamStanding

_NO_PLACEMENT = 10**6


def standings_csv(rows: list[TeamStanding]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "rank", "team", "matches_played", "total_points", "placement_points",
            "finish_points", "total_finishes", "wins", "best_placement",
        ]
    )
    for s in rows:
        writer.writerow(
            [
                s.rank, s.team_name, s.matches_played, s.total_points, s.placement_points,
                s.finish_points, s.total_finishes, s.wins,
                s.best_placement if s.best_placement < _NO_PLACEMENT else "",
            ]
        )
    return buf.getvalue()


# --- PNG rendering ---

_BG = (15, 17, 21)
_PANEL = (23, 26, 33)
_ROW_ALT = (26, 30, 39)
_BORDER = (38, 43, 54)
_TEXT = (230, 233, 239)
_MUTED = (154, 163, 178)
_ACCENT = (91, 140, 255)
_GOLD = (224, 179, 65)

_MARGIN = 28
_TITLE_H = 96
_HEADER_H = 44
_ROW_H = 40

# (label, key, align)  align: "l" left, "c" center
_COLUMNS = [
    ("#", "rank", "c", 56),
    ("Team", "team_name", "l", 280),
    ("Played", "matches_played", "c", 84),
    ("Total", "total_points", "c", 84),
    ("Place pts", "placement_points", "c", 96),
    ("Finishes", "total_finishes", "c", 96),
    ("Wins", "wins", "c", 72),
    ("Best", "best_placement", "c", 72),
]


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size=size)


def _cell_text(s: TeamStanding, key: str) -> str:
    if key == "best_placement":
        return f"#{s.best_placement}" if s.best_placement < _NO_PLACEMENT else "—"
    return str(getattr(s, key))


def standings_png(title: str, subtitle: str, rows: list[TeamStanding]) -> bytes:
    width = _MARGIN * 2 + sum(c[3] for c in _COLUMNS)
    height = _TITLE_H + _HEADER_H + max(len(rows), 1) * _ROW_H + _MARGIN

    img = Image.new("RGB", (width, height), _BG)
    d = ImageDraw.Draw(img)

    f_title = _font(30)
    f_sub = _font(15)
    f_head = _font(14)
    f_cell = _font(16)

    d.text((_MARGIN, 26), title, font=f_title, fill=_TEXT)
    d.text((_MARGIN, 64), subtitle, font=f_sub, fill=_MUTED)

    # column x offsets
    xs: list[int] = []
    x = _MARGIN
    for _, _, _, w in _COLUMNS:
        xs.append(x)
        x += w

    # header
    hy = _TITLE_H
    d.rectangle([_MARGIN, hy, width - _MARGIN, hy + _HEADER_H], fill=_PANEL)
    for (label, _, align, w), cx in zip(_COLUMNS, xs):
        if align == "l":
            d.text((cx + 12, hy + _HEADER_H // 2), label, font=f_head, fill=_MUTED, anchor="lm")
        else:
            d.text((cx + w // 2, hy + _HEADER_H // 2), label, font=f_head, fill=_MUTED, anchor="mm")

    # rows
    ry = _TITLE_H + _HEADER_H
    if not rows:
        d.text((_MARGIN + 12, ry + _ROW_H // 2), "No confirmed matches yet.",
               font=f_cell, fill=_MUTED, anchor="lm")
    for i, s in enumerate(rows):
        y = ry + i * _ROW_H
        if i % 2 == 1:
            d.rectangle([_MARGIN, y, width - _MARGIN, y + _ROW_H], fill=_ROW_ALT)
        leader = s.rank == 1
        rank_color = _GOLD if leader else _MUTED
        # rank cell
        d.text((xs[0] + _COLUMNS[0][3] // 2, y + _ROW_H // 2), str(s.rank),
               font=f_cell, fill=rank_color, anchor="mm")
        # remaining cells
        for (label, key, align, w), cx in zip(_COLUMNS[1:], xs[1:]):
            text = _cell_text(s, key)
            color = _ACCENT if key == "total_points" else _TEXT
            if align == "l":
                d.text((cx + 12, y + _ROW_H // 2), text, font=f_cell, fill=color, anchor="lm")
            else:
                d.text((cx + w // 2, y + _ROW_H // 2), text, font=f_cell, fill=color, anchor="mm")

    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()
