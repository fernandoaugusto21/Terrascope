"""Text drawn over the map (legend, scale bar, slider, credits) keeps the water or land colour
under it as its background, not a colour a layer painted on those cells (a yellow warning area,
heavy rain), so it stays readable. The map cells themselves keep the layer's background."""

from __future__ import annotations

import numpy as np

from terrascope.core.layer import LayerRender
from terrascope.core.ui import map as map_ui
from terrascope.core.world import Frame

WIDTH, HEIGHT = 30, 8   # the map area inside the box
WARNING = "#ffd700"


class _Colors:
    """Records the (foreground, background) asked for each cell put on screen."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str | None]] = []

    def get_pair(self, color, bg):
        self.calls.append((color, bg))
        return 0


class _Window:
    def getmaxyx(self):
        return 100, 200

    def addnstr(self, *args):
        pass


def _area(painted: bool, land: bool = True) -> tuple[map_ui._MapArea, _Colors]:
    cover = np.full((HEIGHT, WIDTH), 1.0 if land else 0.0)
    cells = {(x, y): WARNING for x in range(WIDTH) for y in range(HEIGHT)} if painted else None
    frame = Frame(country_lines=[], layers=[LayerRender(lines=None, line_color="#ffffff", bg_cells=cells)],
                  lon_span=10.0, render_width=WIDTH, land_cover=cover)
    colors = _Colors()
    return map_ui._MapArea(_Window(), 0, 0, HEIGHT + 2, WIDTH + 4, frame, colors), colors


def test_the_legend_keeps_the_land_colour_over_a_painted_area(monkeypatch):
    monkeypatch.setitem(map_ui.MAP_CONFIG["legend"], "background", "")   # no box: the map's colours
    area, colors = _area(painted=True)
    plain, _ = _area(painted=False)
    assert area.bg_at(2, 3) == WARNING   # the map cell keeps the layer's background
    placed = [(2, 3, 5, None, [("Aviso", None, 0)])]
    map_ui.draw_map_legend(area, placed)
    backgrounds = {bg for _, bg in colors.calls}
    assert WARNING not in backgrounds
    assert backgrounds == {plain.bg_at(2, 3)}


def test_the_legend_box_paints_its_own_colour_over_a_painted_area(monkeypatch):
    monkeypatch.setitem(map_ui.MAP_CONFIG["legend"], "background", "#000000")
    area, colors = _area(painted=True)
    map_ui.draw_map_legend(area, [(2, 3, 5, None, [("Aviso", None, 0)])])
    assert {bg for _, bg in colors.calls} == {"#000000"}


def test_overlay_text_keeps_the_water_colour_over_a_painted_area():
    area, colors = _area(painted=True, land=False)
    plain, _ = _area(painted=False, land=False)
    map_ui._put_on_map(area, HEIGHT - 1, 0, "10 km")
    assert {bg for _, bg in colors.calls} == {plain.bg_at(HEIGHT - 1, 0)}
    assert plain.bg_at(HEIGHT - 1, 0) != WARNING


def test_without_a_painted_layer_text_keeps_the_map_background():
    area, _ = _area(painted=False)
    for row in range(HEIGHT):
        for col in range(WIDTH):
            assert area.text_bg_at(row, col) == area.bg_at(row, col)


def test_outside_the_grid_text_takes_the_fallback_like_the_map():
    frame = Frame(country_lines=[], layers=[], lon_span=10.0, render_width=WIDTH)
    area = map_ui._MapArea(_Window(), 0, 0, HEIGHT + 2, WIDTH + 4, frame, _Colors())
    assert area.text_bg_at(0, 0) == area.bg_at(0, 0)
