"""Text labels of different layers do not run into each other (#41): a later
layer's name that overlaps or touches an earlier layer's name, with no blank cell
between, is left out whole. A layer's own runs (name + icon, radar cells) stay."""

from __future__ import annotations

import types

import pytest

from terrascope.core.layer import LayerRender, Marker
from terrascope.core.ui import map as map_ui


@pytest.fixture
def drawn(monkeypatch):
    cells: dict[tuple[int, int], str] = {}

    def addstr(_window, row, col, text, _attributes):
        for offset, char in enumerate(text):
            cells[(row, col + offset)] = char

    monkeypatch.setattr(map_ui, "safe_addstr", addstr)
    return cells


def _draw(*renders, width=40):
    area = types.SimpleNamespace(
        frame=types.SimpleNamespace(layers=list(renders)), width=width, height=3, top=0, left=0,
        window=None, colors=types.SimpleNamespace(get_pair=lambda *_: 0),
        bg_at=lambda *_: None, shade_at=lambda *_: None,
    )
    map_ui.draw_markers(area)


def _row(cells, row=0, width=40) -> str:
    return "".join(cells.get((row, col), " ") for col in range(width)).rstrip()


def _labels(*markers):
    return LayerRender(None, "#ffffff", markers=list(markers))


def test_a_later_name_that_touches_an_earlier_one_is_left_out(drawn):
    cities = _labels(Marker(0, 0, "#ffffff", label="Embu das Artes"))
    regions = _labels(Marker(14, 0, "#ffffff", label="Campo Limpo"))   # starts right after the "s"
    _draw(cities, regions)
    assert _row(drawn) == "Embu das Artes"


def test_a_later_name_over_an_earlier_one_is_left_out_whole(drawn):
    _draw(_labels(Marker(0, 0, "#ffffff", label="Embu das Artes")),
          _labels(Marker(10, 0, "#ffffff", label="Campo Limpo")))
    assert _row(drawn) == "Embu das Artes"


def test_names_one_blank_cell_apart_are_both_drawn(drawn):
    _draw(_labels(Marker(0, 0, "#ffffff", label="Embu")), _labels(Marker(5, 0, "#ffffff", label="Taboao")))
    assert _row(drawn) == "Embu Taboao"


def test_a_selected_name_is_always_drawn(drawn):
    _draw(_labels(Marker(0, 0, "#ffffff", label="Embu")),
          _labels(Marker(4, 0, "#ffffff", label="Campo", selected=True)))
    assert _row(drawn) == "EmbuCampo"


def test_a_layer_keeps_its_own_runs_and_drops_them_whole(drawn):
    # A name and its icon right after it (one run of one layer): both or neither.
    weather = _labels(Marker(0, 0, "#ffffff", label="Santos 25°"), Marker(10, 0, "#ffffff", label="☀"))
    _draw(weather)
    assert _row(drawn) == "Santos 25°☀"
    drawn.clear()
    _draw(_labels(Marker(11, 0, "#ffffff", label="Guaruja")), weather)
    assert _row(drawn) == " " * 11 + "Guaruja"


def test_cells_and_icons_neither_take_nor_ask_for_room(drawn):
    radar = _labels(*(Marker(col, 0, "#0000ff", bg_color="#0000ff", label=" ") for col in range(6)))
    _draw(radar, _labels(Marker(2, 0, "#ffffff", label="Osasco")))
    assert _row(drawn) == "  Osasco"


def test_other_rows_do_not_collide(drawn):
    _draw(_labels(Marker(0, 0, "#ffffff", label="Embu")), _labels(Marker(0, 1, "#ffffff", label="Cotia")))
    assert _row(drawn) == "Embu" and _row(drawn, 1) == "Cotia"
