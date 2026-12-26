"""Terminal colors and curses color-pair allocation."""

from __future__ import annotations

import os
from contextlib import contextmanager

from .constants import (
    DIM_ATTR,
    TERMINAL_CONFIG,
    _XTERM_BASIC_16_RGB,
    _XTERM_CUBE_LEVELS,
    curses,
    sys
)

def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    text = hex_color.strip().lstrip("#")
    if len(text) == 3:
        text = "".join(character * 2 for character in text)
    if len(text) != 6:
        raise ValueError(f"Invalid hex color: {hex_color!r}")
    red = int(text[0:2], 16)
    green = int(text[2:4], 16)
    blue = int(text[4:6], 16)
    return red, green, blue

def xterm_256_index_to_rgb(index: int) -> tuple[int, int, int]:
    if index < 16:
        return _XTERM_BASIC_16_RGB[index]
    if index < 232:
        index -= 16
        red = index // 36
        green = (index % 36) // 6
        blue = index % 6
        return (
            _XTERM_CUBE_LEVELS[red],
            _XTERM_CUBE_LEVELS[green],
            _XTERM_CUBE_LEVELS[blue]
        )
    level = 8 + (index - 232) * 10
    return (level, level, level)

def _nearest_by_distance(target: tuple[int, int, int], candidates) -> int:
    red, green, blue = target
    best_index = 0
    best_distance = None
    for index, (candidate_r, candidate_g, candidate_b) in candidates:
        distance = (
            (candidate_r - red) ** 2
            + (candidate_g - green) ** 2
            + (candidate_b - blue) ** 2
        )
        if best_distance is None or distance < best_distance:
            best_distance = distance
            best_index = index
    return best_index

def rgb_to_nearest_xterm_256(rgb: tuple[int, int, int], exclude=()) -> int:
    """Nearest standard xterm colour, skipping slots the app redefined itself."""
    candidates = (
        (index, xterm_256_index_to_rgb(index))
        for index in range(256)
        if index not in exclude
    )
    return _nearest_by_distance(rgb, candidates)

def rgb_to_nearest_basic(rgb: tuple[int, int, int], bright: bool = False) -> int:
    """Nearest of the eight basic colours, or of the sixteen when bright is set.
    The bright set has the grey at index 8, the only grey a 16-colour terminal
    offers; without it a dimmed white quantises back to white."""
    candidates = (
        (color, _XTERM_BASIC_16_RGB[color])
        for color in range(16 if bright else 8)
    )
    return _nearest_by_distance(rgb, candidates)

def osc_palette_reset_works(platform: str = sys.platform, environ=os.environ) -> bool:
    """OSC 104 (reset palette) is written everywhere except the classic Windows
    console, which has no escape-sequence parser and would print it. Windows
    Terminal (WT_SESSION set) honours it."""
    return platform != "win32" or bool(environ.get("WT_SESSION"))

def pair_id_limit(a_color: int) -> int:
    """Number of colour pair ids the A_COLOR field can hold (ids 0 .. n-1).
    ncurses keeps the pair in 0xff00, so 256; PDCurses keeps it in the top byte
    (A_COLOR = -0x1000000), which gives the same 256. The field's lowest set bit
    is its shift. A mask with no bits in the low 32 bits (a 64-bit chtype)
    falls back to 256 instead of a negative shift."""
    mask = a_color & 0xFFFFFFFF
    if not mask:
        return 256
    shift = (mask & -mask).bit_length() - 1
    return (mask >> shift) + 1

# The ColorManager of the running app, for drawing helpers that only see attributes.
ACTIVE = None

# TERRASCOPE_COLOR_DEBUG=1 writes the colour budget to stderr (the app log file while the
# TUI runs): the terminal's limits at start, and each time the pairs or the palette slots
# run out, which colour was asked for and which one it got instead.
COLOR_DEBUG_ENV = "TERRASCOPE_COLOR_DEBUG"
# Substitutions reported per pair cycle (between resets) and for the palette slots.
COLOR_DEBUG_MAX_LINES = 20

def terminal_name(environ=os.environ) -> str:
    """The terminal the app runs in, as far as its environment tells, for the
    colour debug lines (TerrascopeRmsp#26: a wrong colour may depend on it):
    Windows Terminal sets WT_SESSION, VS Code and VSCodium set TERM_PROGRAM=vscode;
    TERM_PROGRAM and TERM name the others. "unknown" when nothing does (the
    classic Windows console)."""
    parts = []
    if environ.get("WT_SESSION"):
        parts.append("Windows Terminal")
    program = environ.get("TERM_PROGRAM", "")
    if program:
        version = environ.get("TERM_PROGRAM_VERSION", "")
        parts.append(f"{program} {version}".strip())
    term = environ.get("TERM", "")
    if term:
        parts.append(f"TERM={term}")
    return ", ".join(parts) or "unknown"

def color_debug_enabled(environ=os.environ) -> bool:
    return environ.get(COLOR_DEBUG_ENV, "").strip() not in {"", "0"}

def _rgb_distance(a: tuple[int, int, int], b: tuple[int, int, int]) -> int:
    return sum((x - y) ** 2 for x, y in zip(a, b))

class ColorManager:
    """Hex colours -> curses colour pairs.

    Curses keeps the pair number in only 8 bits of each screen cell's
    attributes, so pair ids above 255 spill into the reverse / dim / blink bits
    (the white and green blocks, reversed letters). The number of pairs handed
    out is therefore capped, and once the budget is used up a new colour
    combination reuses the closest existing pair instead of a bogus id.
    """

    FIRST_FREE_SLOT = 16
    # Pair ids kept back for the interface (legend, tabs, panels, statuses): the
    # map, drawn first, may not use them, so a busy map cannot leave the legend
    # with a "closest" colour. At most a quarter of the pair budget.
    RESERVED_UI_PAIRS = 48

    def __init__(self, background: str | None = None) -> None:
        # Dim text fades towards this colour when the cell has no background of
        # its own: black on a dark terminal, white on a light one.
        background = background or TERMINAL_CONFIG.get("background", "dark")
        self.dim_target = (255, 255, 255) if background == "light" else (0, 0, 0)
        self.enabled = False
        self.supports_exact_color = False
        # True once a colour pair or palette slot had to be reused because the
        # budget ran out (cells then get a "closest" colour, often with a wrong
        # background). The app calls reset() to start from a clean slate.
        self.exhausted = False
        self._pair_by_hex: dict[str, int] = {}
        self._pair_colors: dict[str, tuple] = {}  # key -> (fg rgb, bg rgb or None)
        self._key_by_pair: dict[int, str] = {}  # colour-pair attribute -> "fg|bg" key
        # (fg slot, bg slot) -> pair attribute: colours that resolve to the same
        # palette slots share one pair id instead of spending another.
        self._pair_by_slots: dict[tuple[int, int], int] = {}
        self._dimmed_by_attr: dict[int, int] = {}  # attributes -> dimmed attributes
        self._slot_by_hex: dict[str, int] = {}
        self._redefined: set[int] = set()  # palette slots this app changed
        self._next_pair_id = 1
        self._pair_limit = 256  # pair ids 1 .. limit-1 may be used
        self._reserved_pairs = self._reserved_for(self._pair_limit)
        self._map_depth = 0   # > 0 inside map_cells(): may not use the reserved ids
        self._approximate: set[str] = set()   # keys cached with a closest pair
        self._next_color_slot = self.FIRST_FREE_SLOT
        self.debug = color_debug_enabled()
        self._pair_misses: set[str] = set()   # keys given a closest pair in this cycle
        self._slot_misses: set[str] = set()   # colours given an unchanged slot

    def setup(self) -> None:
        if not curses.has_colors():
            return
        curses.start_color()
        try:
            curses.use_default_colors()
        except curses.error:
            pass
        self.enabled = True
        global ACTIVE
        ACTIVE = self
        wanted = bool(TERMINAL_CONFIG.get("redefine_palette", True))
        self.supports_exact_color = (
            wanted and curses.can_change_color() and curses.COLORS > self.FIRST_FREE_SLOT
        )
        limit = min(curses.COLOR_PAIRS, pair_id_limit(curses.A_COLOR))
        configured = TERMINAL_CONFIG.get("max_color_pairs")
        if configured:
            limit = min(limit, int(configured) + 1)
        self._pair_limit = max(2, limit)
        self._reserved_pairs = self._reserved_for(self._pair_limit)
        self._debug(
            "setup: COLORS=%d COLOR_PAIRS=%d A_COLOR ids=%d max_color_pairs=%s pair limit=%d "
            "can_change_color=%s exact colour=%s reserved for the interface=%d terminal=%s",
            curses.COLORS, curses.COLOR_PAIRS, pair_id_limit(curses.A_COLOR), configured,
            self._pair_limit, curses.can_change_color(), self.supports_exact_color,
            self._reserved_pairs, terminal_name(),
        )

    @classmethod
    def _reserved_for(cls, pair_limit: int) -> int:
        return min(cls.RESERVED_UI_PAIRS, (pair_limit - 1) // 4)

    @contextmanager
    def map_cells(self):
        """Pairs asked for inside this block (the map's own cells: background,
        layer symbols, markers) may not use the ids kept back for the interface.
        Outside it (legend, tabs, panels, statuses) they may, and a colour that
        got a closest pair before gets its exact pair if there is room now."""
        self._map_depth += 1
        try:
            yield self
        finally:
            self._map_depth -= 1

    def _debug(self, message: str, *args) -> None:
        if not self.debug:
            return
        try:
            sys.stderr.write("terrascope colors: " + (message % args) + "\n")
        except (OSError, ValueError, TypeError):
            pass

    def budget(self) -> str:
        """Pairs and palette slots in use, for the debug lines."""
        slots = self._next_color_slot - self.FIRST_FREE_SLOT
        return (f"pairs {self._next_pair_id - 1}/{self._pair_limit - 1}, "
                f"palette slots {slots}/{max(0, curses.COLORS - self.FIRST_FREE_SLOT)}")

    def reset(self) -> None:
        """Forget every colour PAIR handed out so far, so the pair budget is free
        again for whatever is on screen now. ncurses repaints the cells of a
        redefined pair on the next refresh, so no forced repaint is needed.

        Palette SLOTS are deliberately kept: redefining a slot (init_color) is
        applied by the terminal immediately, which recolours everything still on
        screen for a moment (the glitch seen when switching tabs). There are ~240
        slots, far more than the distinct colours the app uses; the scarce
        resource is the ~255 pairs."""
        self._pair_by_hex.clear()
        self._pair_colors.clear()
        self._key_by_pair.clear()
        self._pair_by_slots.clear()
        self._dimmed_by_attr.clear()
        self._approximate.clear()
        if self._pair_misses:
            self._debug("reset after %d colours got a closest pair (%s)",
                        len(self._pair_misses), self.budget())
        self._pair_misses.clear()
        self._next_pair_id = 1
        self.exhausted = False

    def restore(self) -> None:
        """Put the terminal's palette back if it was redefined (xterm OSC 104)."""
        if self._redefined and sys.stdout.isatty() and osc_palette_reset_works():
            try:
                sys.stdout.write("\033]104\007")
                sys.stdout.flush()
            except OSError:
                pass
        self._redefined.clear()

    def get_pair(self, hex_color: str, background: str | None = None) -> int:
        if not self.enabled:
            return 0
        fg = hex_color.strip().lower()
        bg = background.strip().lower() if background else None
        key = f"{fg}|{bg}"
        cached = self._pair_by_hex.get(key)
        if cached is not None and (self._map_depth or key not in self._approximate):
            return cached
        attribute = self._create_pair(key, fg, bg)
        self._pair_by_hex[key] = attribute
        self._key_by_pair.setdefault(attribute, key)
        return attribute

    def dimmed(self, attributes: int) -> int:
        """DIM_ATTR drawn as a colour: the cell's colour pair with the foreground
        halfway to its background (black, or white on a light terminal, when the
        cell has none). PDCurses (windows-curses) ignores A_DIM on coloured text,
        which left inactive tabs and hints at full brightness."""
        cached = self._dimmed_by_attr.get(attributes)
        if cached is not None:
            return cached
        result = self._dimmed(attributes)
        self._dimmed_by_attr[attributes] = result
        return result

    def _dimmed(self, attributes: int) -> int:
        key = self._key_by_pair.get(attributes & curses.A_COLOR)
        if key is None:
            return attributes
        fg, bg = key.split("|", 1)
        bg = None if bg == "None" else bg
        try:
            fg_rgb = hex_to_rgb(fg)
            base = hex_to_rgb(bg) if bg else self.dim_target
        except ValueError:
            return attributes
        mixed = "#{:02x}{:02x}{:02x}".format(*((a + b) // 2 for a, b in zip(fg_rgb, base)))
        return (attributes & ~curses.A_COLOR & ~DIM_ATTR) | self.get_pair(mixed, bg)

    def _slot_for_hex(self, hex_color: str) -> int | None:
        """Resolve a hex colour to a terminal colour slot (cached per colour)."""
        cached = self._slot_by_hex.get(hex_color)
        if cached is not None:
            return cached
        try:
            rgb = hex_to_rgb(hex_color)
        except ValueError:
            return None
        slot = self._resolve_color_slot(rgb)
        self._slot_by_hex[hex_color] = slot
        return slot

    def _create_pair(self, key: str, hex_color: str, background: str | None = None) -> int:
        try:
            fg_rgb = hex_to_rgb(hex_color)
            bg_rgb = hex_to_rgb(background) if background else None
        except ValueError:
            return 0
        foreground = self._slot_for_hex(hex_color)
        if foreground is None:
            return 0
        bg_slot = -1
        if background:
            resolved = self._slot_for_hex(background)
            if resolved is not None:
                bg_slot = resolved
        slots = (foreground, bg_slot)
        shared = self._pair_by_slots.get(slots)
        if shared is not None:
            # Same palette slots, so the same pair looks identical on screen.
            self._pair_colors[key] = (fg_rgb, bg_rgb)
            self._approximate.discard(key)
            return shared
        limit = self._pair_limit - self._reserved_pairs if self._map_depth else self._pair_limit
        if self._next_pair_id >= limit:
            self.exhausted = True
            self._approximate.add(key)
            return self._closest_pair(fg_rgb, bg_rgb, key)
        pair_id = self._next_pair_id
        self._next_pair_id += 1
        try:
            curses.init_pair(pair_id, foreground, bg_slot)
        except curses.error:
            try:
                curses.init_pair(pair_id, foreground, curses.COLOR_BLACK)
            except curses.error:
                return 0
        attribute = curses.color_pair(pair_id)
        self._approximate.discard(key)
        self._pair_colors[key] = (fg_rgb, bg_rgb)
        self._pair_by_hex[key] = attribute
        self._pair_by_slots[slots] = attribute
        return attribute

    def _closest_pair(self, fg_rgb, bg_rgb, wanted: str = "") -> int:
        """Pair budget used up: reuse the existing pair that looks most alike.
        The background matters most: a wrong cell colour (a black hole in the
        rain, a label box changing colour mid-word) shows far more than a wrong
        glyph colour, so a pair with the asked background wins whenever one is
        close in foreground (#62). `wanted` is the key asked for, named in the
        debug lines."""
        best_key = None
        best_distance = None
        for key, (fg, bg) in self._pair_colors.items():
            distance = _rgb_distance(fg, fg_rgb)
            if bg is None and bg_rgb is None:
                pass
            elif bg is None or bg_rgb is None:
                distance += 4 * 30000
            else:
                distance += 4 * _rgb_distance(bg, bg_rgb)
            if best_distance is None or distance < best_distance:
                best_key, best_distance = key, distance
        if self.debug and wanted not in self._pair_misses:
            self._pair_misses.add(wanted)
            if len(self._pair_misses) == 1:
                self._debug("colour pairs exhausted (%s)", self.budget())
            if len(self._pair_misses) <= COLOR_DEBUG_MAX_LINES:
                self._debug("closest pair%s: asked %s, got %s (distance %s)",
                            "" if self._map_depth else " for the interface",
                            wanted, best_key, best_distance)
        return self._pair_by_hex.get(best_key, 0) if best_key is not None else 0

    def _resolve_color_slot(self, rgb: tuple[int, int, int]) -> int:
        if self.supports_exact_color and self._next_color_slot < curses.COLORS:
            slot = self._next_color_slot
            red, green, blue = rgb
            try:
                curses.init_color(
                    slot,
                    round(red / 255 * 1000),
                    round(green / 255 * 1000),
                    round(blue / 255 * 1000)
                )
                self._next_color_slot += 1
                self._redefined.add(slot)
                return slot
            except curses.error:
                pass
        if curses.COLORS >= 256:
            slot = rgb_to_nearest_xterm_256(rgb, self._redefined)
            if self.supports_exact_color:
                self._report_slot_miss(rgb, slot)
            return slot
        return rgb_to_nearest_basic(rgb, bright=curses.COLORS >= 16)

    def _report_slot_miss(self, rgb: tuple[int, int, int], slot: int) -> None:
        """Debug line for a colour that got an unchanged palette slot: the
        redefinable slots are used up (they are never freed, see reset()) or the
        terminal refused init_color."""
        if not self.debug:
            return
        wanted = "#{:02x}{:02x}{:02x}".format(*rgb)
        if wanted in self._slot_misses:
            return
        self._slot_misses.add(wanted)
        if len(self._slot_misses) == 1:
            reason = ("used up" if self._next_color_slot >= curses.COLORS
                      else "init_color refused")
            self._debug("palette slots %s (%s); %d unchanged slots left", reason,
                        self.budget(), max(0, min(curses.COLORS, 256) - len(self._redefined)))
        if len(self._slot_misses) <= COLOR_DEBUG_MAX_LINES:
            got = xterm_256_index_to_rgb(slot) if slot < 256 else None
            shown = "#{:02x}{:02x}{:02x}".format(*got) if got else "?"
            self._debug("unchanged slot: asked %s, got slot %d (%s by xterm default, "
                        "the terminal's theme may differ for 0-15)", wanted, slot, shown)
