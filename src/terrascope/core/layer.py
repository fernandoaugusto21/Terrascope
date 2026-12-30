# layer.py — BASE CLASS FOR MAP LAYERS (flights, earthquakes, cities, ships, night)
# Responsible for: the Layer base class every data layer inherits from —
# enable/disable via its toggle key, background data refresh (threads, tick(),
# is_due), click hit-testing, selection, info-box rows, search/filter hooks —
# plus the Marker, LayerRender and SidebarLine data classes layers return.
# Edit this file to: change behaviour shared by ALL layers (refresh timing,
# click radius, toggling). To change one specific layer or add a new one, edit
# or create its file under terrascope/layers/ instead.

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING
from PIL import Image
from terrascope.core import config
from terrascope.core.config import CFG
from terrascope.core.i18n import _

# Shared layer settings (hardcoded; edit here).
DEFAULT_INFO_TITLE = _("INFO")  # info-box title for layers that don't set their own
CLICK_RADIUS = CFG["layer_defaults"]["click_radius"]  # how close a click must be to hit a marker
RETRY_BASE_SECONDS = CFG["layer_defaults"]["retry_base_seconds"]  # failed refresh: wait this long, then double...
RETRY_MAX_SECONDS = CFG["layer_defaults"]["retry_max_seconds"]  # ...up to this cap

if TYPE_CHECKING:
    from terrascope.core.view import View

@dataclass(frozen=True)
class InfoImage:
    """A picture drawn to the right of an info box's values. `lines` run top to
    bottom; each line is a sequence of (text, fg "#rrggbb" or None,
    bg "#rrggbb" or None) segments. `width` is the picture's width in columns."""

    width: int
    lines: tuple[tuple[tuple[str, str | None, str | None], ...], ...]

class InfoValue(str):
    """A value of Layer.info_rows() drawn in its own colour ("#rrggbb"): the text as
    any other value, which is also all that a core without this class would draw."""

    color: str

    def __new__(cls, text: str, color: str) -> InfoValue:
        value = super().__new__(cls, text)
        value.color = color
        return value

@dataclass
class Marker:
    x: int
    y: int
    color: str
    glyph: str | None = None
    label: str | None = None
    item: object = None
    selected: bool = False
    dim: bool = False  # draw faded (e.g. old earthquakes)
    # Explicit background colour for this one marker (e.g. a half-block cell
    # whose top and bottom half are different readings). None = the map's own
    # background (water/land/coastline fade) at that cell, as before.
    bg_color: str | None = None

@dataclass
class LayerRender:
    lines: list[str] | None
    line_color: str
    markers: list[Marker] = field(default_factory=list)
    # Background colour overrides, {(x, y): "#rrggbb"}: the map's own background
    # at these cells is replaced, so borders, labels and markers drawn there all
    # sit on that colour (e.g. the day / night tint of the land).
    bg_cells: dict[tuple[int, int], str] | None = None
    # More braille lines, each set in its own colour: [(lines, "#rrggbb"), ...], drawn
    # in the layer's turn, in this order, before `lines`. A layer drawn later still
    # covers them, as it covers `lines` (e.g. roads in one colour per class, under
    # the outlines of a layer listed after them).
    line_layers: list[tuple[list[str], str]] | None = None

@dataclass(frozen=True)
class PanelBox:
    """One box of the bottom row. A layer lists these in panel_layout.

    kind  "info":   details of the selected marker
          "search": shows / edits the search text (the / key)
          "filter": shows / edits the filter value (the O key)
          "live":   rows from the layer's live_rows(title), redrawn every frame
          "rich":   coloured text lines from the layer's rich_lines(title, width, height)
    ratio share of the row width (the last box takes whatever is left)
    title box title; for "live" boxes it is also passed to live_rows()
    """

    kind: str
    ratio: float
    title: str | None = None
    hint: str | None = None  # placeholder text of "search" / "filter" boxes

@dataclass(frozen=True)
class SliderSpec:
    """A slider drawn on the bottom row, left of the scale bar.

    label   short text in front of the track
    steps   number of positions (index 0 .. steps-1)
    index   current position
    caption short text after the track (e.g. "x60 +12m")
    marker  index of a special position (e.g. LIVE), drawn as a "|" on the track
    wide    True = give the track one column per step (if there is room), so
            every step can be hit with the mouse
    playing None = no play button; False = a play button after the caption
            (the frames stand still); True = a pause button (the frames play).
            The button and the slider_play key call Layer.toggle_slider_play().
    """

    label: str
    steps: int
    index: int
    caption: str = ""
    marker: int | None = None
    wide: bool = False
    status: str = ""  # short text drawn to the left of the label (e.g. "loading radar...")
    loaded_steps: tuple[int, ...] | None = None  # completed data frames, used to brighten radar ticks
    disabled: bool = False  # shown dimmed until history is available
    playing: bool | None = None  # see the docstring

@dataclass(frozen=True)
class SidebarLine:
    """One line of the map legend, right-aligned: the text, then one colour
    swatch (drawn with `swatch_glyph`) at the right end, so the swatches of
    consecutive lines form a column.  bold = a heading line."""

    text: str = ""
    swatches: tuple[str, ...] = ()
    legend_items: tuple[tuple[str, str, str], ...] = ()
    swatch_glyph: str = "\u25a0"
    bold: bool = False
    # A clickable toggle line: `choices` are drawn as "[ A | B ]" with the
    # choice at `choice_index` lit. Clicking the line calls the owning layer's
    # press_legend(action).
    choices: tuple[str, ...] = ()
    choice_index: int = 0
    action: str | None = None
    key: str = ""  # the key that does the same as a click, shown beside the choices

def switched_on(layer) -> bool:
    """Whether a layer's own switch (Layer.shown) is on. A layer without one, or
    not a Layer (an older plugin), counts as on."""
    return bool(getattr(layer, "shown", True))

def legend_lines_with_key(layer) -> list[SidebarLine]:
    """The layer's legend lines, with its toggle key on the line of its own switch."""
    key = str(getattr(layer, "toggle_key", "") or "")
    action = getattr(layer, "switch_action", None)
    lines = layer.legend_lines()
    if not key or not action:
        return lines
    return [replace(line, key=key.upper()) if line.choices and line.action == action and not line.key else line
            for line in lines]

def legend_shown(layer) -> bool:
    """Whether a layer's legend lines go into the map's legend this frame. A layer
    without legend_visible() (not a Layer, or an older plugin) is always shown."""
    check = getattr(layer, "legend_visible", None)
    return bool(check()) if callable(check) else True

class Layer:
    name = "layer"
    toggle_key = ""  # works on the tabs that list the layer; unique on each of them
    # Other keys that handle_key() reads, so that no layer of the same tab takes them.
    extra_keys: tuple[str, ...] = ()
    info_title = DEFAULT_INFO_TITLE
    enabled = True
    # Names of plugin layers this one is drawn on top of (plugins only: the
    # built-in layers are always underneath). Without it, plugin layers are drawn
    # in entry point name order; with it, a layer can be renamed without moving.
    draw_after: tuple[str, ...] = ()
    # Set True on a layer whose render_with_land() takes a third argument: the
    # country-outline image (border pixels), so it can tell borders from land.
    wants_country_image = False
    # Set by WorldMap.render() from the active tab: True = show full map detail
    # (the MAP tab), False = keep it minimal. Layers that have optional detail read it.
    detailed = True
    # Also set by WorldMap.render(): False = the basemap leaves out capital / city
    # names (the WEATHER tab labels cities itself).
    show_places = True
    # Also set by WorldMap.render(): False = no country names (WEATHER tab).
    show_countries = True
    # Also set by WorldMap.render(): the name of the active tab (Tab.name), for a
    # layer shown on several tabs that draws differently on one of them. "" before
    # the first tab is selected.
    tab = ""
    # Layout of the bottom row while this layer is the tab's panel owner (the
    # first enabled layer of the tab that sets one). None = the default
    # (a single info box) from ui.py.
    panel_layout: tuple[PanelBox, ...] | None = None

    # "built-in", or "plugin:<distribution>" for a layer from an entry point.
    # Set per instance by registry.build_layers().
    origin = "built-in"

    # A layer's state, from the outside in:
    #   enabled  the active tab lists the layer and --disable-layer does not name
    #            it. The app sets it on every tab change; the toggle key of a
    #            layer without its own switch flips it too.
    #   shown    the user's own switch, kept across tabs (per instance, True by
    #            default). Only a layer that sets switch_action has one: its toggle
    #            key and the legend line with that action flip it (toggle_shown()).
    #   drawn    the last render() drew something in the view (per instance).
    # The layer draws and refreshes while is_on(): enabled and shown.
    switch_action = ""

    # The data source(s) the tab's credit line names while the tab lists the
    # layer: one text or a tuple ("IBGE", or ("RainViewer", "Open-Meteo")). A tab
    # without its own `attribution` gets its line from these (tabs.tab_attribution).
    credit: str | tuple[str, ...] = ""

    def __init__(self) -> None:
        self.shown = True
        self.drawn = False
        self.dirty = True
        self.selected = None
        self.last_markers: list[Marker] = []
        self.lock = threading.Lock()
        self.refresh_in_progress = False
        self.refresh_completed = False
        # A failed background refresh keeps the last good data and retries
        # with backoff.
        self._failures = 0
        self._retry_at = 0.0

    def startup(self) -> None:
        # Load stale-but-useful cache immediately. Network refreshes begin from
        # tick() after the UI is live, so a slow API cannot hold up startup.
        self.reload()

    def prefetch(self) -> None:
        """Start optional live-data warming while the initial map is loading."""
        return

    def tick(self) -> None:
        with self.lock:
            completed = self.refresh_completed
            self.refresh_completed = False
        if completed:
            # Apply snapshots on the UI thread. Rendering never observes a
            # worker halfway through replacing layer state.
            self.reload()
        if (
            self.is_on()
            and not getattr(self, "_ordered_startup", False)
            and config.FETCH_NEW_DATA_FROM_API  # read now: --offline and the tests change it
            and time.monotonic() >= self._retry_at
            and self.is_due()
        ):
            self.refresh_async()

    def is_due(self) -> bool:
        return False

    def refresh_if_due(self, force: bool = False) -> bool:
        return False

    def reload(self) -> None:
        pass

    def clear(self) -> None:
        pass

    def refresh_async(self) -> None:
        with self.lock:
            if self.refresh_in_progress:
                return
            self.refresh_in_progress = True
        thread = threading.Thread(target=self._refresh_worker, daemon=True)
        thread.start()

    def _refresh_worker(self) -> None:
        try:
            if self.refresh_if_due():
                with self.lock:
                    self.refresh_completed = True
            self._failures = 0
            self._retry_at = 0.0
        except Exception as error:
            # Swallow: an uncaught exception in a worker thread would print a
            # traceback straight onto the curses screen. Retry with backoff
            # (base, 2x base, 4x base ... capped; see RETRY_* above)
            # instead of every 50 ms.
            self._failures += 1
            self._retry_at = time.monotonic() + min(
                RETRY_MAX_SECONDS,
                RETRY_BASE_SECONDS * 2 ** (self._failures - 1),
            )
        finally:
            with self.lock:
                self.refresh_in_progress = False

    def toggle(self) -> None:
        self.enabled = not self.enabled
        if self.enabled:
            self.reload()
        else:
            self.clear()
        self.dirty = True

    def is_on(self) -> bool:
        """The tab shows the layer and the user has not switched it off."""
        return bool(self.enabled and getattr(self, "shown", True))

    def toggle_shown(self) -> None:
        """Flip the layer's own switch (see switch_action). Switched off, it drops
        its selection: the info box must not keep a marker that is gone."""
        self.shown = not getattr(self, "shown", True)
        if not self.shown:
            self.selected = None
        self.dirty = True

    def handle_key(self, key: int) -> bool:
        if (
            self.toggle_key
            and 0 <= key < 256
            and chr(key).lower() == self.toggle_key.lower()
        ):
            if self.switch_action:
                self.toggle_shown()
            else:
                self.toggle()
            return True
        return False

    def render(self, view: View) -> LayerRender:
        self.dirty = False
        if not getattr(self, "shown", True):
            self.last_markers = []
            self.drawn = False
            return LayerRender(None, "#000000")
        result = self.build(view)
        self.last_markers = result.markers
        self.drawn = bool(result.markers or result.bg_cells or result.lines or result.line_layers)
        return result

    def render_with_land(self, view: View, land_mask: Image.Image) -> LayerRender:
        return self.render(view)

    def build(self, view: View) -> LayerRender:
        raise NotImplementedError

    def hit_test_all(
        self, x: int, y: int, radius: float | None = None
    ) -> list[tuple[float, object]]:
        """Return all markers close enough to a click, nearest first."""
        if radius is None:
            radius = CLICK_RADIUS
        hits = []
        for marker in self.last_markers:
            distance = math.hypot(marker.x - x, marker.y - y)
            if distance <= radius:
                hits.append((distance, marker.item))
        return sorted(hits, key=lambda hit: hit[0])

    def click_at(self, x: int, y: int) -> bool:
        """A click on map cell (x, y) before marker selection. Return True if
        the layer used it (e.g. toggling a label); the click then selects nothing."""
        return False

    def select(self, item) -> None:
        self.selected = item
        self.dirty = True

    def linked_selection(self, item) -> list[tuple[str, object]]:
        """Items of other layers that selecting `item` here selects as well, as
        (layer name, item) pairs: for example a district that also selects its
        city in a city-weather layer. A linked item is drawn selected and fills
        the boxes its layer owns (such as the forecast), while the info box and
        the selection cycle keep `item`. A layer that is off, or a name that no
        layer has, is skipped."""
        return []

    def info_rows(self) -> list[tuple[str, str]]:
        """(label, value) rows of the info box for `selected`. A value may be an
        InfoValue, to draw it in a colour of its own."""
        return []

    def info_image(self, rows: int, max_cols: int) -> InfoImage | None:
        """Picture to draw to the right of info_rows(), at most `rows` rows and
        `max_cols` columns. None = no picture."""
        return None

    def live_rows(self, title: str | None) -> list[tuple[str, str]]:
        """(label, value) rows for the "live" panel box called `title`."""
        return []

    def rich_title(self, title: str | None) -> str:
        """Title of the "rich" panel box called `title` (override to add to it)."""
        return title or ""

    def rich_lines(
        self, title: str | None, width: int, height: int,
        vertical: bool = False, scroll: int = 0,
    ) -> list[list[tuple]]:
        """Lines of the "rich" panel box called `title`; `width` x `height` is
        the room inside its border. Each line is a list of (text, "#rrggbb" or
        None, style) pieces, style being "", "bold" or "dim". `vertical`
        indicates that the panel is in a left-side column; `scroll` is its
        vertical content offset."""
        return []

    def border_buttons(self) -> list[str]:
        """Labels of clickable buttons drawn on the map box's bottom border, next
        to the panel button, while this layer is on."""
        return []

    def press_border_button(self, index: int) -> None:
        """Called when button `index` of border_buttons() is clicked."""

    def press_legend(self, action: str) -> None:
        """Called when a legend line with this `action` (see SidebarLine) is clicked.
        The line of the layer's own switch (switch_action) flips it."""
        if self.switch_action and action == self.switch_action:
            self.toggle_shown()

    def slider(self) -> SliderSpec | None:
        """Return a SliderSpec to show a slider while this layer is on."""
        return None

    def loading_messages(self) -> list[str]:
        """Short loading notices to show in the map's upper-left corner."""
        return []

    def set_slider(self, index: int) -> None:
        """Called when the user moves the slider (mouse, [ and ] keys)."""

    def toggle_slider_play(self) -> None:
        """Called when the user presses the slider's play / pause button (or the
        slider_play key) of a SliderSpec with `playing` set."""

    def apply_search(self, text: str) -> None:
        pass

    def apply_filter(self, value: str | None) -> None:
        pass

    def filter_options(self) -> list[str]:
        return []

    def filter_label(self, option: str) -> str:
        """The text shown for a filter option. Filtering always uses the option itself."""
        return option

    def legend_lines(self) -> list[SidebarLine]:
        return []

    def legend_visible(self) -> bool:
        """False = this layer draws nothing in the current view, so its legend
        lines are left out of the map's legend. Asked once per frame, after the
        layer's render for that frame, so it can use what the render drew. Layers
        that do not override it (and older plugin layers that lack it) are always
        shown."""
        return True

    def credits(self) -> list[str]:
        """Credit lines this layer adds to the map's bottom-left while it shows
        data whose source must be named there, e.g. the provider of the selected
        city's weather. Drawn above the tab's own credits, as given (one line
        each); [] for none."""
        return []
