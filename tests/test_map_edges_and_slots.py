"""Exact values of three layout helpers of the map: the coast fade cells
(_edge_cells), the slider track (slider_track) and the buttons on the map box's
bottom border (border_button_slots). Each threshold is pinned on both sides,
with the default configuration of the test sandbox."""

from __future__ import annotations

from terrascope.core.layer import SliderSpec
from terrascope.core.ui import map as map_ui
from terrascope.core.ui.constants import SHADE_GLYPHS

LIGHT, MEDIUM, DARK = SHADE_GLYPHS


# -- coast fade --------------------------------------------------------------

def test_opaque_water_and_land_fade_through_colours_without_glyphs():
    cells, shade = map_ui._edge_cells("#000000ff", "#336699ff")
    assert shade is None
    assert cells == [("#000000", None), ("#060d13", None), ("#0d1a26", None), ("#132639", None),
                     ("#1a334c", None), ("#204060", None), ("#264c73", None), ("#2d5986", None),
                     ("#336699", None)]


def test_land_over_clear_water_fades_with_shade_glyphs():
    # Density k/8 for k = 0..8: below 0.12 nothing, then light, medium, dark, and solid from 0.87.
    cells, shade = map_ui._edge_cells("#00000000", "#336699ff")
    assert shade == "#336699"
    assert cells == [(None, None), (None, LIGHT), (None, LIGHT), (None, MEDIUM), (None, MEDIUM),
                     (None, DARK), (None, DARK), ("#336699", None), ("#336699", None)]


def test_half_clear_water_over_clear_land_fades_the_other_way():
    cells, shade = map_ui._edge_cells("#33669980", "#00000000")
    assert shade == "#1a334d"     # the water's colour at its own alpha over the black stand-in
    assert cells == [("#1a334d", None), ("#1a334d", None), (None, DARK), (None, DARK), (None, MEDIUM),
                     (None, MEDIUM), (None, LIGHT), (None, LIGHT), (None, None)]


def test_both_sides_clear_is_clear_everywhere():
    cells, shade = map_ui._edge_cells("#00000000", "#00000000")
    assert shade is None and cells == [(None, None)] * 9


def test_the_shade_colour_is_blended_over_the_configured_stand_in(monkeypatch):
    monkeypatch.setitem(map_ui.MAP_CONFIG, "transparent_blend_color", "#ffffff")
    _cells, shade = map_ui._edge_cells("#33669980", "#00000000")
    assert shade == "#99b2cc"


# -- slider track ------------------------------------------------------------

def _wide(steps: int) -> SliderSpec:
    return SliderSpec("RADAR", steps, 0, wide=True)


def test_a_wide_track_takes_one_column_per_step_left_of_the_caption_and_the_scale_bar():
    assert map_ui.slider_track(_wide(7), 120, None, 0.0) == (66, 7)
    assert map_ui.slider_track(_wide(8), 120, None, 0.0) == (65, 8)


def test_a_wide_track_with_more_steps_than_room_fills_the_room():
    assert map_ui.slider_track(_wide(200), 120, None, 0.0) == (8, 65)
    assert map_ui.slider_track(_wide(8), 60, None, 0.0) == (8, 5)


def test_an_odd_number_of_steps_keeps_an_odd_track_so_the_middle_is_a_column():
    assert map_ui.slider_track(_wide(8), 57, None, 0.0) == (8, 2)
    assert map_ui.slider_track(_wide(7), 57, None, 0.0) == (9, 1)
    assert map_ui.slider_track(_wide(7), 58, None, 0.0) == (8, 3)


def test_a_wide_track_needs_one_column_of_room():
    assert map_ui.slider_track(_wide(7), 56, None, 0.0) == (8, 1)
    assert map_ui.slider_track(_wide(7), 55, None, 0.0) is None


def test_a_narrow_track_has_a_fixed_length_and_needs_room_for_its_label():
    long_label = SliderSpec("LONGLABEL", 7, 0)
    assert map_ui.slider_track(long_label, 120, None, 0.0) == (59, 14)
    assert map_ui.slider_track(long_label, 73, None, 0.0) == (12, 14)
    assert map_ui.slider_track(long_label, 72, None, 0.0) is None
    short_label = SliderSpec("RAIN", 7, 0)       # labels shorter than 5 take 5 columns
    assert map_ui.slider_track(short_label, 69, None, 0.0) == (8, 14)
    assert map_ui.slider_track(short_label, 68, None, 0.0) is None


# -- buttons on the bottom border --------------------------------------------
# The panel and legend button texts depend on the language and the keys: the layer
# buttons are measured from where those two end.

def _after(slot) -> int:
    return slot[1] + len(slot[2]) + 1


def test_layer_buttons_follow_the_panel_button_one_column_apart():
    rect = (5, 3, 30, 120)
    x = _after(map_ui.panel_button_slot(rect, True))
    assert map_ui.border_button_slots(rect, True, ["A", "BB", "CCC"]) == [
        (34, x, " A "), (34, x + 4, " BB "), (34, x + 9, " CCC ")]


def test_layer_buttons_follow_the_legend_button_when_it_is_shown():
    rect = (0, 0, 30, 120)
    x = _after(map_ui.legend_button_slot(rect, True))
    assert x > _after(map_ui.panel_button_slot(rect, True))
    assert map_ui.border_button_slots(rect, True, ["A", "BB"], legend_button=True) == [
        (29, x, " A "), (29, x + 4, " BB ")]


def test_without_the_panel_button_the_layer_buttons_start_at_the_corner():
    assert map_ui.border_button_slots((0, 4, 30, 120), True, ["A"], panel_button=False) == [(29, 6, " A ")]


def test_a_button_that_does_not_fit_is_left_out_with_the_ones_after_it():
    # From x = left + 2, " A " needs its 3 columns and 2 more before the right edge.
    assert map_ui.border_button_slots((0, 0, 30, 7), True, ["A"], panel_button=False) == [(29, 2, " A ")]
    assert map_ui.border_button_slots((0, 0, 30, 6), True, ["A"], panel_button=False) == []
    assert map_ui.border_button_slots((0, 0, 30, 11), True, ["A", "B", "C"], panel_button=False) == [
        (29, 2, " A "), (29, 6, " B ")]
    assert map_ui.border_button_slots((0, 0, 30, 11), True, ["A", "BBBB", "C"], panel_button=False) == [
        (29, 2, " A ")]


def test_a_box_of_one_row_has_no_buttons():
    assert map_ui.border_button_slots((0, 0, 1, 120), True, ["A"], panel_button=False) == []
    assert map_ui.border_button_slots((0, 0, 2, 120), True, ["A"], panel_button=False) == [(1, 2, " A ")]
