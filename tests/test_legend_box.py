"""The map legend's look (map.legend in default.yaml): headings in capitals with the
switch not bold (#54), a thin row between two layers' entries (#55), an opaque box
around the rows, and the ; key and its button that show and hide it (#56)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from terrascope.core.app.shared import KEYS
from terrascope.core.config import CFG
from terrascope.core.layer import SidebarLine
from terrascope.core.ui.constants import (
    LEGEND_BUTTON_HIDE, LEGEND_BUTTON_SHOW, MAP_EDGE_PAD_X, MAP_EDGE_PAD_Y, curses,
)
from terrascope.core.ui.map import (
    LEGEND_GAP_GLYPH,
    legend_button_slot,
    legend_placements,
    panel_button_slot,
)
from test_map_overlap import _draw, _tab


@pytest.fixture
def look(monkeypatch):
    """Set map.legend's look for one test: look(title_style=..., entry_gap=..., ...)."""
    legend = CFG["map"]["legend"]

    def apply(**settings):
        for key, value in settings.items():
            monkeypatch.setitem(legend, key, value)
    return apply


def _area(width: int = 120, height: int = 30):
    return SimpleNamespace(width=width, height=height)


def _text(segments) -> str:
    return "".join(text for text, _, _ in segments)


def _entries():
    """Two layers' entries: a heading with its switch and a key line, then another heading."""
    return [
        SidebarLine(text="radar Chuva Online", bold=True, choices=("on", "off"), action="radar"),
        SidebarLine(text="", legend_items=(("■", "#00ff00", "10 dBZ"),)),
        SidebarLine(text="Monitoramento CGE-PMSP", bold=True),
    ]


def test_the_default_look_is_capitals_a_thin_line_and_a_black_box():
    legend = CFG["map"]["legend"]
    assert (legend["title_style"], legend["entry_gap"], legend["background"], legend["padding"],
            legend["frame"]) == ("upper", "line", "#000000", 1, True)


def test_headings_are_in_capitals_and_the_lit_switch_is_not_bold(look):
    look(title_style="upper", entry_gap="none", background="")
    rows = legend_placements(_area(), _entries())
    texts = [_text(segments) for *_rest, segments in rows]
    assert texts[0].startswith("RADAR CHUVA ONLINE")
    assert texts[-1] == "MONITORAMENTO CGE-PMSP"
    assert "10 dBZ" in texts[1]   # a key's labels keep their case
    lit = [extra for text, _, extra in rows[0][4] if text == " on "]
    assert lit and not lit[0] & curses.A_BOLD


def test_plain_titles_keep_the_layers_own_text(look):
    look(title_style="plain", entry_gap="none", background="")
    rows = legend_placements(_area(), _entries())
    assert _text(rows[0][4]).startswith("radar Chuva Online")


@pytest.mark.parametrize(("gap", "row_text"), [("line", LEGEND_GAP_GLYPH), ("blank", " ")])
def test_a_gap_row_comes_before_each_heading_but_the_first(look, gap, row_text):
    look(title_style="plain", entry_gap=gap, background="")
    rows = legend_placements(_area(), _entries())
    texts = [_text(segments) for *_rest, segments in rows]
    assert len(rows) == 4
    assert set(texts[2]) == {row_text}   # between the key line and the second heading
    assert texts[0].startswith("radar") and texts[3] == "Monitoramento CGE-PMSP"
    assert [row for row, *_ in rows] == list(range(rows[0][0], rows[0][0] + 4))


def test_no_gap_rows_with_entry_gap_none(look):
    look(title_style="plain", entry_gap="none", background="")
    assert len(legend_placements(_area(), _entries())) == 3


def test_the_box_is_one_rectangle_padded_on_every_side(look):
    look(title_style="plain", entry_gap="line", background="#000000", padding=1, frame=False)
    width = 120
    rows = legend_placements(_area(width), _entries())
    lefts = {col for _row, col, _width, _action, _segments in rows}
    widths = {total for _row, _col, total, _action, _segments in rows}
    assert len(lefts) == 1 and len(widths) == 1, "every row spans the box"
    (left,), (total,) = lefts, widths
    assert left + total == width - MAP_EDGE_PAD_X   # the box keeps the map's edge gap
    assert all(len(_text(segments)) == total for *_rest, segments in rows)
    assert _text(rows[0][4]).strip() == "" and _text(rows[-1][4]).strip() == "", "padding rows"
    assert len(rows) == 4 + 2
    switch = [row for row in rows if row[3] == "radar"]
    assert len(switch) == 1 and switch[0][0] == rows[1][0]


def test_the_box_and_the_gaps_count_when_the_rows_run_out(look):
    look(title_style="plain", entry_gap="line", background="#000000", padding=1, frame=False)
    lines = [SidebarLine(text=f"LAYER {index}", bold=True) for index in range(20)]
    height = 16
    rows = legend_placements(_area(120, height), lines)
    assert rows and min(row for row, *_ in rows) >= 1
    assert max(row for row, *_ in rows) == height - 2 - MAP_EDGE_PAD_Y   # the bottom padding row: where the last text row was


def test_the_legend_button_sits_after_the_panel_button():
    rect = (0, 0, 30, 120)
    panel = panel_button_slot(rect, True)
    row, x, text = legend_button_slot(rect, True)
    assert row == panel[0] and x == panel[1] + len(panel[2]) + 1
    assert text.strip() == LEGEND_BUTTON_HIDE and LEGEND_BUTTON_HIDE.startswith("[;] ")   # translated at import
    assert legend_button_slot(rect, True, legend_visible=False)[2].strip() == LEGEND_BUTTON_SHOW


def test_without_a_panel_button_the_legend_button_takes_its_place():
    rect = (0, 0, 30, 120)
    assert legend_button_slot(rect, True, panel_button=False)[1] == 2


def test_the_legend_key_is_the_semicolon():
    assert KEYS["toggle_legend"] == {ord(";")}


def test_the_key_hides_the_legend_and_shows_it_again():
    legend = [SidebarLine(text="KEY LINE", swatches=("#ffffff",))]
    app, screen = _draw(_tab("weather"), 30, legend=legend)
    assert screen.find("KEY LINE") is not None and screen.find(LEGEND_BUTTON_HIDE) is not None
    app.handle_key(ord(";"))
    assert app.legend_visible is False
    app.stdscr.erase()
    app.draw()
    assert app.stdscr.find("KEY LINE") is None
    assert app.stdscr.find(LEGEND_BUTTON_SHOW) is not None
    app.handle_key(ord(";"))
    app.stdscr.erase()
    app.draw()
    assert app.stdscr.find("KEY LINE") is not None
