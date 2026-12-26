"""Colour pair allocation, quantising, dim drawing and palette reset."""

from __future__ import annotations

import curses
import random
import sys

import pytest

from terrascope.core.ui.colors import (
    ColorManager,
    osc_palette_reset_works,
    pair_id_limit,
    rgb_to_nearest_basic,
)
from terrascope.core.ui import colors
from terrascope.core.ui.constants import DIM_ATTR


def test_pair_limit_on_ncurses_layout():
    # ncurses keeps the pair id in 0xff00.
    assert pair_id_limit(0xFF00) == 256


def test_pair_limit_on_pdcurses_layout():
    # PDCurses keeps it in the top byte and reports A_COLOR as a negative number.
    assert pair_id_limit(-0x1000000) == 256


def test_pair_limit_survives_a_64_bit_chtype_without_low_bits():
    # The field sits above bit 31, so masking to 32 bits leaves nothing.
    # This used to give a negative shift and a ValueError at setup.
    assert pair_id_limit(0xFF << 40) == 256
    assert pair_id_limit(0) == 256


def test_basic_quantiser_keeps_the_eight_colours_by_default():
    assert rgb_to_nearest_basic((127, 127, 127)) != 8
    assert rgb_to_nearest_basic((0, 0, 0)) == 0
    assert rgb_to_nearest_basic((255, 255, 255)) == 7


def test_bright_quantiser_reaches_the_grey():
    assert rgb_to_nearest_basic((127, 127, 127), bright=True) == 8
    assert rgb_to_nearest_basic((255, 255, 255), bright=True) == 15


def test_dimmed_white_stays_visible_on_a_16_colour_terminal(monkeypatch):
    monkeypatch.setattr(curses, "COLORS", 16, raising=False)
    manager = ColorManager()
    manager.enabled = True
    # White dimmed on a black background is mid grey: it must not quantise
    # back to white, which is what made dim text vanish on 16-colour consoles.
    assert manager._resolve_color_slot((127, 127, 127)) == 8


def test_palette_reset_is_skipped_on_the_classic_windows_console():
    assert osc_palette_reset_works("win32", {}) is False
    assert osc_palette_reset_works("win32", {"WT_SESSION": "abc"}) is True
    assert osc_palette_reset_works("linux", {}) is True
    assert osc_palette_reset_works("darwin", {}) is True


def test_dim_attr_is_terrascope_own_and_curses_is_not_patched():
    assert DIM_ATTR
    if sys.platform == "win32":
        # windows-curses has no dim bit; the blink bit stands in, and the
        # module-level curses attribute must stay as the library ships it.
        assert DIM_ATTR == curses.A_BLINK
        assert curses.A_DIM == 0


class _FakeCurses:
    """Records colour pair and palette calls instead of drawing anything."""

    def __init__(self):
        self.pairs = {}
        self.init_pair_calls = 0

    def init_pair(self, pair_id, fg, bg):
        self.init_pair_calls += 1
        self.pairs[pair_id] = (fg, bg)

    def init_color(self, slot, r, g, b):
        raise curses.error("no palette changes in this test")

    @staticmethod
    def color_pair(pair_id):
        # Place the pair id in the real A_COLOR field of this platform.
        mask = curses.A_COLOR & 0xFFFFFFFF
        return pair_id << ((mask & -mask).bit_length() - 1)


@pytest.fixture
def fake_curses(monkeypatch):
    fake = _FakeCurses()
    monkeypatch.setattr(curses, "init_pair", fake.init_pair, raising=False)
    monkeypatch.setattr(curses, "init_color", fake.init_color, raising=False)
    monkeypatch.setattr(curses, "color_pair", fake.color_pair, raising=False)
    monkeypatch.setattr(curses, "COLORS", 256, raising=False)
    return fake


def _manager():
    manager = ColorManager()
    manager.enabled = True
    manager._pair_limit = 256
    return manager


def test_colours_on_the_same_slots_share_one_pair(fake_curses):
    manager = _manager()
    # Both resolve to palette slot 0 (black): the 256-colour quantiser takes
    # the nearest slot, and #000000 is exact.
    assert manager._slot_for_hex("#000000") == manager._slot_for_hex("#010000") == 0
    first = manager.get_pair("#000000")
    assert manager.get_pair("#010000") == first
    assert fake_curses.init_pair_calls == 1


def test_many_distinct_colours_do_not_exhaust_the_pair_budget(fake_curses):
    # 300 distinct colours land on at most 256 palette slots, so with pairs
    # shared by slot the 255-pair budget is never used up. Before pairs were
    # shared by slot, the budget ran out and every new colour was reused.
    manager = _manager()
    rng = random.Random(7)
    for _ in range(300):
        rgb = tuple(rng.randrange(256) for _ in range(3))
        manager.get_pair("#{:02x}{:02x}{:02x}".format(*rgb))
    assert manager.exhausted is False
    assert fake_curses.init_pair_calls < 255


def test_dimmed_attributes_are_cached_per_attribute(fake_curses):
    manager = _manager()
    attribute = manager.get_pair("#ffffff")
    calls_before = fake_curses.init_pair_calls
    first = manager.dimmed(attribute | DIM_ATTR)
    second = manager.dimmed(attribute | DIM_ATTR)
    assert first == second
    # The dimmed colour is one new pair; asking again creates nothing.
    assert fake_curses.init_pair_calls == calls_before + 1
    assert manager.dimmed(attribute | DIM_ATTR) == first
    assert fake_curses.init_pair_calls == calls_before + 1


def test_reset_forgets_shared_pairs_and_dim_cache(fake_curses):
    manager = _manager()
    manager.get_pair("#ffffff")
    manager.dimmed(manager.get_pair("#ffffff") | DIM_ATTR)
    manager.reset()
    assert manager._pair_by_slots == {}
    assert manager._dimmed_by_attr == {}
    assert manager._pair_by_hex == {}


def test_colour_debug_is_off_unless_the_variable_is_set():
    assert colors.color_debug_enabled({}) is False
    assert colors.color_debug_enabled({"TERRASCOPE_COLOR_DEBUG": "0"}) is False
    assert colors.color_debug_enabled({"TERRASCOPE_COLOR_DEBUG": "1"}) is True


def _fill_pairs(manager, count):
    # Grey levels land on distinct palette slots (232..255) and the cube, one pair each.
    rng = random.Random(3)
    for _ in range(count):
        rgb = tuple(rng.randrange(256) for _ in range(3))
        manager.get_pair("#{:02x}{:02x}{:02x}".format(*rgb), "#000000")


def test_a_closest_pair_keeps_the_asked_background(fake_curses):
    """#62, seen live: "asked #ffda17|#500d10, got #ffda17|#000000" left black holes in
    the rain. A pair with the asked background and a near foreground wins now."""
    manager = _manager()
    manager._pair_limit = 3                              # two pairs, then closest ones
    black = manager.get_pair("#ffda17", "#000000")       # the exact foreground on black
    tinted = manager.get_pair("#c9a000", "#500d10")      # a near foreground on the tint
    assert black != tinted
    assert manager.get_pair("#ffda17", "#500d10") == tinted
    assert manager.exhausted


def test_a_closest_pair_still_prefers_the_exact_pair_when_the_background_differs_little(fake_curses):
    manager = _manager()
    manager._pair_limit = 3
    near = manager.get_pair("#ffffff", "#101010")
    manager.get_pair("#000000", "#111111")
    assert manager.get_pair("#ffffff", "#111111") == near   # a white glyph stays white


def test_exhausted_pairs_write_nothing_without_the_debug_switch(fake_curses, capsys):
    manager = _manager()
    manager._pair_limit = 4
    _fill_pairs(manager, 40)
    assert manager.exhausted is True
    assert capsys.readouterr().err == ""


def test_exhausted_pairs_name_the_colour_asked_and_the_one_given(fake_curses, capsys):
    manager = _manager()
    manager.debug = True
    manager._pair_limit = 4
    _fill_pairs(manager, 10)                 # 3 pairs, then 7 colours get a closest one
    manager.get_pair("#9aa5b1")
    err = capsys.readouterr().err
    assert err.count("colour pairs exhausted (pairs 3/3") == 1
    assert "closest pair for the interface: asked #9aa5b1|None, got " in err
    _fill_pairs(manager, 60)                 # lines stop at the cap
    lines = [line for line in capsys.readouterr().err.splitlines() if "closest pair" in line]
    assert len(lines) == colors.COLOR_DEBUG_MAX_LINES - 8
    manager.reset()
    assert "reset after " in capsys.readouterr().err
    assert manager._pair_misses == set()


def test_refused_palette_slots_are_reported_once_per_colour(fake_curses, capsys):
    manager = _manager()
    manager.debug = True
    manager.supports_exact_color = True     # the fake refuses init_color
    manager._slot_for_hex("#ff0000")
    manager._slot_for_hex("#ff0000")
    manager._resolve_color_slot((255, 0, 0))
    err = capsys.readouterr().err
    assert err.count("palette slots init_color refused") == 1
    assert err.count("unchanged slot: asked #ff0000") == 1


def test_used_up_palette_slots_are_named_as_such(fake_curses, monkeypatch, capsys):
    monkeypatch.setattr(curses, "init_color", lambda *args: None, raising=False)
    manager = _manager()
    manager.debug = True
    manager.supports_exact_color = True
    assert manager._resolve_color_slot((1, 2, 3)) == 16
    manager._next_color_slot = 256            # as if 240 colours had taken the slots
    manager._resolve_color_slot((200, 0, 0))
    err = capsys.readouterr().err
    assert "palette slots used up (pairs 0/255, palette slots 240/240)" in err
    assert "unchanged slot: asked #c80000" in err

def _pair_slots(fake, attribute):
    """The (fg slot, bg slot) a colour-pair attribute was given."""
    for pair_id, slots in fake.pairs.items():
        if fake.color_pair(pair_id) == attribute:
            return slots
    return None


def test_map_cells_leave_the_reserved_pairs_for_the_legend(fake_curses, capsys):
    manager = _manager()
    manager._pair_limit = 40
    manager._reserved_pairs = 8
    manager.debug = True
    with manager.map_cells():
        _fill_pairs(manager, 200)            # far more colours than the map may take
    assert manager.exhausted is True
    assert fake_curses.init_pair_calls == 40 - 1 - 8
    legend = manager.get_pair("#9aa5b1", "#000000")
    err = capsys.readouterr().err
    assert "closest pair: asked " in err and "for the interface" not in err
    assert _pair_slots(fake_curses, legend) == (
        manager._slot_for_hex("#9aa5b1"), manager._slot_for_hex("#000000"))


def test_a_legend_colour_the_map_got_close_gets_its_exact_pair(fake_curses):
    manager = _manager()
    manager._pair_limit = 40
    manager._reserved_pairs = 8
    with manager.map_cells():
        _fill_pairs(manager, 200)
        near = manager.get_pair("#508cff", "#000000")    # closest pair, cached
        assert manager.get_pair("#508cff", "#000000") == near
    exact = manager.get_pair("#508cff", "#000000")
    assert _pair_slots(fake_curses, exact) == (
        manager._slot_for_hex("#508cff"), manager._slot_for_hex("#000000"))
    assert manager.get_pair("#508cff", "#000000") == exact   # cached from now on


def test_the_interface_pair_reserve_is_a_quarter_at_most():
    assert ColorManager._reserved_for(256) == ColorManager.RESERVED_UI_PAIRS
    assert ColorManager._reserved_for(17) == 4
    assert ColorManager._reserved_for(2) == 0


# ---- a legend swatch and the map cells of its colour (TerrascopeRmsp#26) ------

def _exact_curses(monkeypatch, fake, colours):
    """A terminal that lets the app redefine `colours` palette slots."""
    monkeypatch.setattr(curses, "init_color", lambda *args: None, raising=False)
    monkeypatch.setattr(curses, "COLORS", colours, raising=False)


def _swatch_and_cells(manager, fake, colour, background="#000000"):
    with manager.map_cells():
        cells = manager.get_pair(colour, background)
    swatch = manager.get_pair(colour, background)
    return _pair_slots(fake, cells), _pair_slots(fake, swatch)


@pytest.mark.parametrize("colour", ["#ff3b30", "#ffd60a", "#ff9500"])
def test_a_swatch_gets_the_slot_of_the_map_cells_of_its_colour(fake_curses, monkeypatch, colour):
    _exact_curses(monkeypatch, fake_curses, 768)
    manager = _manager()
    manager.supports_exact_color = True
    cells, swatch = _swatch_and_cells(manager, fake_curses, colour)
    assert cells == swatch and cells[0] >= ColorManager.FIRST_FREE_SLOT


def test_a_swatch_keeps_the_slot_of_its_colour_after_the_palette_slots_run_out(fake_curses, monkeypatch):
    _exact_curses(monkeypatch, fake_curses, 40)          # 24 redefinable slots
    manager = _manager()
    manager.supports_exact_color = True
    manager._pair_limit = 1000                           # only the slots run out, not the pairs
    red = manager._slot_for_hex("#ff3b30")
    with manager.map_cells():
        _fill_pairs(manager, 100)                        # far more colours than slots
    assert manager._next_color_slot == 40, "the redefinable slots are used up"
    cells, swatch = _swatch_and_cells(manager, fake_curses, "#ff3b30")
    assert cells[0] == swatch[0] == red, "the colour keeps the slot it was given first"


def test_a_colour_first_asked_after_the_slots_run_out_avoids_the_redefined_ones(fake_curses, monkeypatch):
    _exact_curses(monkeypatch, fake_curses, 256)         # slots 16..255 all get redefined
    manager = _manager()
    manager.supports_exact_color = True
    manager._pair_limit = 1000                           # only the slots run out, not the pairs
    with manager.map_cells():
        _fill_pairs(manager, 400)
    assert manager._redefined == set(range(16, 256))
    cells, swatch = _swatch_and_cells(manager, fake_curses, "#ff3b30")
    assert cells == swatch
    assert cells[0] < 16, "a redefined slot shows another colour: only the 16 basic ones are left"
    red, green, _blue = colors.xterm_256_index_to_rgb(cells[0])
    assert red > 150 and green < 100, "still a red"


def test_a_swatch_after_the_pairs_run_out_has_the_slots_of_its_colour(fake_curses, monkeypatch):
    _exact_curses(monkeypatch, fake_curses, 768)
    manager = _manager()
    manager.supports_exact_color = True
    manager._pair_limit = 40
    manager._reserved_pairs = 8
    with manager.map_cells():
        _fill_pairs(manager, 200)
        manager.get_pair("#ff3b30", "#000000")           # the map's cells: a closest pair
    swatch = manager.get_pair("#ff3b30", "#000000")
    assert _pair_slots(fake_curses, swatch) == (
        manager._slot_for_hex("#ff3b30"), manager._slot_for_hex("#000000"))


def test_the_terminal_is_named_from_its_environment():
    assert colors.terminal_name({}) == "unknown"
    assert colors.terminal_name({"WT_SESSION": "x"}) == "Windows Terminal"
    named = colors.terminal_name({"TERM_PROGRAM": "vscode", "TERM_PROGRAM_VERSION": "1.107", "TERM": "xterm-256color"})
    assert named == "vscode 1.107, TERM=xterm-256color"
