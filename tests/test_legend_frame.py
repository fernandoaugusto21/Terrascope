"""The legend's frame and its two groups (#61): the side panel's border around the
box, with the title on the top edge at the right; the layers switched on above those
switched off with their own switch, split by a line across the frame."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from terrascope.core.config import CFG
from terrascope.core.layer import SidebarLine, switched_on
from terrascope.core.ui.constants import LEGEND_BOX_TITLE, MAP_EDGE_PAD_X, MAP_EDGE_PAD_Y, _BOX
from terrascope.core.ui.map import legend_placements
from test_legend_layout import _draw_layers
from test_map_overlap import _StubLayer


@pytest.fixture(autouse=True)
def _framed_look(monkeypatch):
    """The default look, set here so that a change of default.yaml does not move these tests."""
    legend = CFG["map"]["legend"]
    for key, value in dict(title_style="plain", entry_gap="line", background="#000000",
                           padding=1, frame=True).items():
        monkeypatch.setitem(legend, key, value)


def _area(width: int = 120, height: int = 30):
    return SimpleNamespace(width=width, height=height)


def _text(segments) -> str:
    return "".join(text for text, _, _ in segments)


def _rows(placed) -> list[str]:
    return [_text(segments) for *_rest, segments in placed]


def _layer_lines(name: str) -> list[SidebarLine]:
    return [
        SidebarLine(text=name, bold=True, choices=("on", "off"), action=f"{name}.toggle"),
        SidebarLine(text="", legend_items=(("■", "#00ff00", f"{name} key"),)),
    ]


def test_the_frame_has_the_panel_corners_and_the_title_on_the_right():
    rows = _rows(legend_placements(_area(), _layer_lines("radar")))
    top, bottom = rows[0], rows[-1]
    assert top[0] == _BOX["top_left"] and top[-1] == _BOX["top_right"]
    assert bottom == _BOX["bottom_left"] + _BOX["horizontal"] * (len(bottom) - 2) + _BOX["bottom_right"]
    title = f" {LEGEND_BOX_TITLE} "
    assert top.endswith(title + _BOX["horizontal"] + _BOX["top_right"]), "the title sits at the right"
    assert top[1] == _BOX["horizontal"]
    assert all(row[0] == _BOX["vertical"] and row[-1] == _BOX["vertical"] for row in rows[1:-1])


def test_the_frame_sits_outside_the_padding_and_keeps_the_map_edge_gap():
    width = 120
    placed = legend_placements(_area(width), _layer_lines("radar"))
    assert {col + total for _row, col, total, _a, _s in placed} == {width - MAP_EDGE_PAD_X}
    rows = _rows(placed)
    assert rows[1].strip(_BOX["vertical"]).strip() == "", "the padding row, inside the frame"
    assert rows[2][1] == " " and rows[2][-2] == " ", "a padding column on each side of the text"


def test_the_entries_keep_their_place_or_move_away_from_the_edge(monkeypatch):
    framed = legend_placements(_area(), _layer_lines("radar"))
    monkeypatch.setitem(CFG["map"]["legend"], "frame", False)
    plain = legend_placements(_area(), _layer_lines("radar"))
    def text_end(placed):
        row = next(segments for *_r, segments in placed if "radar key" in _text(segments))
        line = _text(row)
        return line.index("radar key") + len("radar key") - len(line)   # cells left of the right end
    assert text_end(framed) <= text_end(plain)
    bottom = max(row for row, *_ in framed)
    assert bottom == _area().height - 2 - MAP_EDGE_PAD_Y, "the frame takes the bottom padding's row"


def test_the_room_check_counts_the_frame():
    lines = [SidebarLine(text=f"LAYER {index}", bold=True) for index in range(20)]
    height = 16
    placed = legend_placements(_area(120, height), lines)
    assert placed and min(row for row, *_ in placed) >= 1
    assert max(row for row, *_ in placed) <= height - 2 - MAP_EDGE_PAD_Y
    kept = [row for row in _rows(placed) if "LAYER" in row]
    assert 0 < len(kept) < 20


def test_without_a_box_there_is_no_frame(monkeypatch):
    monkeypatch.setitem(CFG["map"]["legend"], "background", "")
    rows = _rows(legend_placements(_area(), _layer_lines("radar")))
    assert not any(_BOX["top_left"] in row or _BOX["vertical"] in row for row in rows)


def test_a_title_too_wide_for_the_top_edge_is_left_out():
    placed = legend_placements(_area(14, 30), [SidebarLine(text="ab")])
    assert placed
    top = _rows(placed)[0]
    assert LEGEND_BOX_TITLE not in top and set(top[1:-1]) == {_BOX["horizontal"]}


# ---- the "on" and "off" groups -------------------------------------------------

def test_the_off_group_goes_below_the_on_group_after_a_line_across_the_frame():
    rows = _rows(legend_placements(_area(), _layer_lines("radar"), off_lines=_layer_lines("roads")))
    radar = next(i for i, row in enumerate(rows) if "radar key" in row)
    roads = next(i for i, row in enumerate(rows) if "roads" in row)
    assert radar < roads
    divider = rows[roads - 1]
    assert divider == _BOX["left_tee"] + _BOX["horizontal"] * (len(divider) - 2) + _BOX["right_tee"]
    assert sum(row.startswith(_BOX["left_tee"]) for row in rows) == 1


@pytest.mark.parametrize("group", ["on", "off"])
def test_one_group_alone_has_no_dividing_line(group):
    lines = _layer_lines("radar") + _layer_lines("roads")
    kwargs = {"lines": lines} if group == "on" else {"lines": [], "off_lines": lines}
    rows = _rows(legend_placements(_area(), **kwargs))
    assert "radar" in rows[2] and not any(row.startswith(_BOX["left_tee"]) for row in rows)


def test_the_off_group_is_the_first_to_go_when_the_rows_run_out():
    on = [SidebarLine(text=f"ON {index}", bold=True, swatches=("#ffffff",)) for index in range(4)]
    off = [SidebarLine(text=f"OFF {index}", bold=True, swatches=("#ffffff",)) for index in range(4)]
    full = _rows(legend_placements(_area(120, 40), on, off_lines=off))
    assert sum("OFF" in row for row in full) == 4
    short = _rows(legend_placements(_area(120, 16), on, off_lines=off))
    assert sum("ON" in row for row in short) == 4, "every on line stays"
    assert sum("OFF" in row for row in short) < 4


def test_an_off_group_left_out_takes_its_line_with_it():
    on = [SidebarLine(text=f"ON {index}", bold=True, swatches=("#ffffff",)) for index in range(5)]
    off = [SidebarLine(text="OFF", bold=True, swatches=("#ffffff",))]
    rows = _rows(legend_placements(_area(120, 16), on, off_lines=off))
    assert not any("OFF" in row for row in rows), "the setup must leave no room for the off line"
    assert not any(row.startswith(_BOX["left_tee"]) for row in rows)


def test_without_tee_glyphs_the_line_meets_plain_sides(monkeypatch):
    box = dict(_BOX)
    del box["left_tee"], box["right_tee"]
    monkeypatch.setattr("terrascope.core.ui.map._BOX", box)
    rows = _rows(legend_placements(_area(), _layer_lines("radar"), off_lines=_layer_lines("roads")))
    divider = next(row for row in rows if set(row[1:-1]) == {box["horizontal"]} and row[0] == box["vertical"])
    assert divider[-1] == box["vertical"]


# ---- the app: a layer's switch moves its block ----------------------------------

class _Switchable(_StubLayer):
    switch_action = "radar.toggle"
    shown = True


def test_switched_on_reads_the_layers_own_switch():
    layer = _Switchable([])
    assert switched_on(layer)
    layer.shown = False
    assert not switched_on(layer)
    assert switched_on(object()), "a layer without a switch counts as on"


def test_a_switched_off_layer_moves_below_the_others_at_the_next_redraw():
    first = _Switchable([SidebarLine(text="FIRST KEY LINE", swatches=("#ffffff",))], name="first")
    second = _StubLayer([SidebarLine(text="SECOND KEY LINE", swatches=("#ffffff",))], name="second")
    screen = _draw_layers([first, second], height=40)
    assert screen.find("FIRST KEY LINE")[0] < screen.find("SECOND KEY LINE")[0]
    first.shown = False
    screen = _draw_layers([first, second], height=40)
    first_row, second_row = screen.find("FIRST KEY LINE")[0], screen.find("SECOND KEY LINE")[0]
    assert second_row < first_row
    assert screen.find(_BOX["left_tee"] + _BOX["horizontal"]) is not None


def _off_test_lines(prefix: str, count: int) -> list[SidebarLine]:
    return [SidebarLine(text=f"{prefix} {index}", bold=True, swatches=("#ffffff",)) for index in range(count)]


@pytest.mark.parametrize("gap", ["line", "blank"])
def test_the_entry_gap_separates_only_the_on_entries(monkeypatch, gap):
    monkeypatch.setitem(CFG["map"]["legend"], "entry_gap", gap)
    rows = _rows(legend_placements(_area(120, 40), _off_test_lines("ON", 3), off_lines=_off_test_lines("OFF", 3)))
    inner = [row[1:-1] for row in rows[1:-1]]   # inside the frame
    on = [i for i, row in enumerate(inner) if "ON " in row]
    off = [i for i, row in enumerate(inner) if "OFF " in row]
    filler = "\u254c" if gap == "line" else " "
    for first, second in zip(on, on[1:]):
        assert second - first == 2 and set(inner[first + 1].strip(" ") or " ") == {filler}
    assert [second - first for first, second in zip(off, off[1:])] == [1, 1], "no gap row between the off entries"
    assert sum(row.startswith(_BOX["left_tee"]) for row in rows) == 1
    assert rows[[i for i, row in enumerate(rows) if "OFF 0" in row][0] - 1].startswith(_BOX["left_tee"])


def test_the_off_group_saves_rows_when_the_legend_is_cut():
    # Each off line costs one row (no gap row before it): one row less in the map
    # leaves out exactly one off line.
    on, off = _off_test_lines("ON", 3), _off_test_lines("OFF", 4)

    def kept(height: int) -> int:
        return sum("OFF" in row for row in _rows(legend_placements(_area(120, height), on, off_lines=off)))

    full = next(height for height in range(10, 60) if kept(height) == 4)
    assert [kept(full - drop) for drop in range(4)] == [4, 3, 2, 1]
