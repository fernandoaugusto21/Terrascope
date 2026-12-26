# tabs.py — THE TOP-ROW TABS (what each tab shows)
# Responsible for: building the list of tabs shown on the top row from
# default.yaml (tabs: items:). Each tab says which layers are switched on while
# it is active (by Layer.name). Tabs are numbered in the order listed there
# (1-9 select them from the keyboard).
# Edit default.yaml to: add / remove / reorder tabs, rename them, change the
# colours, or change which layers a tab turns on.
# Not here: how the tab bar is drawn (ui.py) or clicked (app.py). The
# "how everything works" guide is a modal (ui.draw_welcome_modal), not a tab
# — app.py shows it at launch and reopens it on the "?" / ABOUT control.

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from terrascope.core.config import CFG, tab_items
from terrascope.core.i18n import _

@dataclass(frozen=True)
class Tab:
    name: str
    label: str  # text on the tab; a number is added in front
    color: str  # "#rrggbb"
    blurb: str  # one line shown in the welcome modal's tab list
    layers: tuple[str, ...] = ()  # Layer.name values switched ON for this tab
    # Full map detail while this tab is active: state / province borders and
    # every city name. Other tabs keep the map clean (country
    # borders, capitals and major cities only).
    detailed: bool = False
    # State / province borders (from map.zoom.province_min). Defaults to the
    # value of `detailed`.
    provinces: bool = False
    # False = the basemap leaves out capital / city names because a layer of this
    # tab labels the cities itself (the WEATHER tab).
    place_names: bool = True
    country_names: bool = True  # False = basemap leaves out country names
    attribution: str = ""  # small credit drawn at the map's bottom-left
    # Home view, (longitude, latitude, zoom), set when the tab is activated.
    # None = keep the view the user had. See `view:` in default.yaml.
    view: tuple[float, float, float] | None = None
    # Most zoomed-in level while this tab is active. None = map.zoom.max.
    zoom_max: float | None = None

def _home_view(value: dict | None) -> tuple[float, float, float] | None:
    """(longitude, latitude, zoom) of a tab's `view:`. It was checked already:
    validate_config() checks the built-in tabs and plugins.normalize_tab() the
    plugin tabs, so only the form is converted here."""
    if value is None:
        return None
    return (float(value["lon"]), float(value["lat"]), float(value["zoom"]))

def _build(item: dict) -> Tab:
    return Tab(
        name=str(item["name"]),
        label=_(str(item["label"])),
        color=str(item["color"]),
        blurb=_(str(item.get("blurb") or "")),
        layers=tuple(item.get("layers") or ()),
        detailed=bool(item.get("detailed", False)),
        provinces=bool(item.get("provinces", item.get("detailed", False))),
        place_names=bool(item.get("place_names", True)),
        country_names=bool(item.get("country_names", True)),
        attribution=str(item.get("attribution") or ""),
        view=_home_view(item.get("view")),
        zoom_max=None if item.get("zoom_max") is None else float(item["zoom_max"]),
    )

class _Tabs(Sequence):
    """The tabs, built on first use, once the plugin tabs are loaded (#46).

    Built at import, a plugin whose tab function imported this module (directly, or
    through terrascope.core.ui) froze the list with only the tabs loaded so far: its
    own tab and every later one were missing from the tab bar and --tab, though
    --list-tabs showed them. Importing is now harmless. Using the list while the tab
    plugins are being called raises, and the core skips that plugin with a warning
    that names it."""

    def __init__(self) -> None:
        self._tabs: tuple[Tab, ...] | None = None

    def _all(self) -> tuple[Tab, ...]:
        if self._tabs is None:
            from terrascope.core import plugins

            if plugins.tabs_loading():
                raise RuntimeError(
                    "the tab list was used while the tab plugins load; "
                    "a tab function must not use terrascope.core.tabs.TABS")
            self._tabs = tuple(_build(item) for item in tab_items())
        return self._tabs

    def __getitem__(self, index):
        return self._all()[index]

    def __len__(self) -> int:
        return len(self._all())

    def __iter__(self):
        return iter(self._all())

    def __eq__(self, other) -> bool:
        return tuple(self) == (tuple(other) if isinstance(other, (_Tabs, tuple, list)) else other)

    __hash__ = None

    def __repr__(self) -> str:
        return f"TABS{self._all()!r}"

TABS: Sequence[Tab] = _Tabs()

def layer_credits(layer) -> tuple[str, ...]:
    """The data sources a layer names in its tab's credits (Layer.credit: one
    text, or a tuple of them)."""
    credit = getattr(layer, "credit", "") or ()
    if isinstance(credit, str):
        credit = (credit,)
    return tuple(text for text in (str(item).strip() for item in credit) if text)

def tab_attribution(tab: Tab, layers) -> str:
    """The tab's credit line: its own `attribution`, or, when it has none, the
    credit of each layer it lists, in the tab's order and each source once."""
    if tab.attribution:
        return tab.attribution
    by_name = {layer.name: layer for layer in layers}
    sources = [source for name in tab.layers if name in by_name for source in layer_credits(by_name[name])]
    return ", ".join(dict.fromkeys(sources))

def start_tab() -> int:
    """Index of the tab shown at launch. Read when asked, not at import: a tab plugin
    can make this module load before --tab is applied (#46)."""
    return int(CFG["tabs"]["start_tab"])

def __getattr__(name: str):
    if name == "START_TAB":   # the old constant, for code that still imports it
        return start_tab()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
