# plugins.py — THIRD-PARTY EXTENSION POINTS (entry points)
# Responsible for: finding the layer and tab plugins that other installed
# packages register under the entry-point groups "terrascope.layers" and
# "terrascope.tabs", normalising and validating them, and skipping (with a log
# line) any plugin or tab that is not usable, so a broken plugin never stops the
# app. Also remembers where each plugin came from ("plugin:<distribution>") for
# --list-layers / --list-tabs.
# Edit this file to: change how plugins are discovered or validated, or which
# keys a plugin layer may not use as its toggle key.
# Not here: the built-in layers (registry.py) or the built-in tabs
# (assets/default.yaml). At import time this module uses only the standard
# library: the CLI imports it before every setting is final, and importing
# layer or tab modules at that point would freeze their constants too early.
# The config module is imported only inside the functions that need it.
# Plugin tabs are kept here, not in the config, so --dump-config never saves them.

from __future__ import annotations

import importlib.metadata
import logging
import re
import sys
from typing import Any

LAYER_GROUP = "terrascope.layers"
TAB_GROUP = "terrascope.tabs"
BUILTIN_ORIGIN = "built-in"

log = logging.getLogger("terrascope.plugins")

# Tab name -> origin, for the tabs that plugins provide.
TAB_ORIGINS: dict[str, str] = {}

# The plugin tabs, normalised. None until first needed: the entry points are read
# once, and only by the commands that show or use tabs or layers.
_PLUGIN_TABS: list[dict] | None = None
# True while the tab plugins are being called (see tabs.TABS).
_TABS_LOADING = False

# Keys a tab may have. Anything else is an error, so a typo is not silently ignored.
TAB_KEYS = frozenset({
    "name", "label", "color", "blurb", "layers", "detailed", "provinces",
    "place_names", "country_names", "attribution", "view", "zoom_max",
})
_COLOUR = re.compile(r"#[0-9a-fA-F]{6}")

# Plugin warnings go to stderr and to the app log file (app.log_file in the cache
# directory). Both handlers are attached on the first warning, which comes after
# the settings are final (see plugin_tab_items). Without a log file only stderr
# is used, so nothing is written twice.
_APP_LOG_MARK = "terrascope_app_log"

class _StderrHandler(logging.StreamHandler):
    """Writes to the current sys.stderr, which the TUI can replace later."""

    @property
    def stream(self):
        return sys.stderr

    @stream.setter
    def stream(self, _value) -> None:
        pass

def _attach_app_log() -> None:
    if any(getattr(handler, _APP_LOG_MARK, False) for handler in log.handlers):
        return
    from terrascope.core import config  # imported late: see module header

    try:
        config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(
            config.CACHE_DIR / config.CFG["app"]["log_file"], encoding="utf-8"
        )
    except OSError:
        return
    file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    for handler in (file_handler, _StderrHandler()):
        setattr(handler, _APP_LOG_MARK, True)
        log.addHandler(handler)

def warn(message: str, *args: Any) -> None:
    """Log a plugin problem to stderr and to the app log file."""
    _attach_app_log()
    log.warning(message, *args)

def discover(group: str) -> list[Any]:
    """Entry points registered under `group`, in discovery order."""
    try:
        return list(importlib.metadata.entry_points(group=group))
    except Exception as error:  # a broken distribution must not stop the app
        warn("could not read %s entry points: %s", group, error)
        return []

def origin_of(entry_point: Any) -> str:
    """'plugin:<distribution name>' for an entry point, or 'plugin:unknown'."""
    name = None
    dist = getattr(entry_point, "dist", None)
    if dist is not None:
        try:
            name = dist.metadata["Name"]
        except Exception:
            name = None
    return f"plugin:{name or 'unknown'}"

def load_layer_classes() -> list[tuple[type, str]]:
    """Layer subclasses from the "terrascope.layers" group, as (class, origin),
    sorted by entry point name: that is their draw order (first = underneath),
    the same whichever installed package registers each one, so plugins split
    over several packages can rely on it. An entry point that fails to load or is
    not a Layer subclass is skipped."""
    from terrascope.core.layer import Layer  # imported late: see module header

    loaded: list[tuple[type, str]] = []
    for entry_point in sorted(discover(LAYER_GROUP), key=lambda entry_point: str(entry_point.name)):
        origin = origin_of(entry_point)
        try:
            layer_class = entry_point.load()
            if not (isinstance(layer_class, type) and issubclass(layer_class, Layer)):
                raise TypeError(f"{layer_class!r} is not a subclass of Layer")
        except Exception as error:
            warn("ignoring layer plugin %s (%s): %s", entry_point.name, origin, error)
            continue
        loaded.append((layer_class, origin))
    return loaded

def order_layer_classes(accepted: list[tuple[type, str]]) -> list[tuple[type, str]]:
    """The plugin layers (in entry point name order) in draw order: each layer
    after the layers its `draw_after` names, otherwise in the order given. A name
    no installed layer has is ignored; a cycle is logged and the layers in it keep
    the order given."""
    names = [layer_class.name for layer_class, _ in accepted]
    present = set(names)
    after: list[set[int]] = []
    for layer_class, origin in accepted:
        wanted = getattr(layer_class, "draw_after", ()) or ()
        if isinstance(wanted, str):
            wanted = (wanted,)
        after.append({names.index(name) for name in wanted if name in present and name != layer_class.name})
    placed: list[int] = []
    done: set[int] = set()
    while len(placed) < len(accepted):
        ready = next((i for i in range(len(accepted)) if i not in done and after[i] <= done), None)
        if ready is None:  # a cycle: take the first one left, in the order given
            ready = next(i for i in range(len(accepted)) if i not in done)
            warn("layer plugin %s: draw_after %s makes a cycle; keeping the entry point order",
                 names[ready], sorted(names[j] for j in after[ready] - done))
        placed.append(ready)
        done.add(ready)
    return [accepted[i] for i in placed]

# Keys of app.keys that the app reads on one tab only (see handle_key() in
# app/input.py), and the fixed letters: y and n answer the border download
# question on the MAP tab, r retries a failed download, x dismisses a status.
TAB_ACTIONS = {"filter": "planes", "timezone": "time"}
_FIXED_KEYS = "0123456789rx"
_FIXED_TAB_KEYS = {"map": "yn"}

def reserved_toggle_keys(tab: str | None = None) -> frozenset[str]:
    """Single characters, in lower case, that a layer on `tab` may not use as its
    key, because the app itself reads them there: the digits (tabs), r, x, the
    settings under app.keys, and the few that only that tab reads. Without a tab,
    those the app reads on every tab."""
    from terrascope.core.config import CFG

    keys = set(_FIXED_KEYS + _FIXED_TAB_KEYS.get(tab or "", ""))
    for action, value in CFG["app"]["keys"].items():
        if TAB_ACTIONS.get(action, tab) != tab:
            continue
        for item in value if isinstance(value, (list, tuple)) else [value]:
            if item:
                keys.update(str(item).lower())
    return frozenset(keys)

def toggle_key_problem(key: Any) -> str | None:
    """Why `key` cannot be a toggle key at all, or None. A key is empty (no key of
    its own) or one visible ASCII character."""
    if key is None or key == "":
        return None
    if not isinstance(key, str):
        return f"toggle key must be one character, got {key!r}"
    if len(key) != 1 or not "!" <= key <= "~":  # one character from ! to ~: visible ASCII
        return f"toggle key must be one visible character, got {key!r}"
    return None

def layer_tabs(name: str) -> list[str]:
    """Names of the tabs that list the layer `name`: its keys work on those only."""
    from terrascope.core import config

    return [str(item["name"]) for item in config.tab_items() if name in (item.get("layers") or ())]

class KeyOwners:
    """Which layer has each key on each tab. Two layers may share a key while no tab
    lists both."""

    def __init__(self) -> None:
        self._taken: dict[tuple[str, str], str] = {}  # (tab, key) -> layer name

    @staticmethod
    def keys_of(layer: Any) -> list[str]:
        """The keys a layer (or its class) reads: toggle_key and extra_keys."""
        keys = (layer.toggle_key, *getattr(layer, "extra_keys", ()))
        return [str(key).lower() for key in keys if key]

    def clash(self, layer: Any) -> tuple[str, str | None, str | None] | None:
        """The first of the layer's keys that is taken, as (key, the layer that has
        it or None for the app, the tab or None for every tab), or None."""
        for key in self.keys_of(layer):
            if key in reserved_toggle_keys():
                return key, None, None
            for tab in layer_tabs(layer.name):
                if key in reserved_toggle_keys(tab):
                    return key, None, tab
                if (tab, key) in self._taken:
                    return key, self._taken[tab, key], tab
        return None

    def add(self, layer: Any) -> None:
        for tab in layer_tabs(layer.name):
            for key in self.keys_of(layer):
                self._taken.setdefault((tab, key), layer.name)

def clash_text(clash: tuple[str, str | None, str | None]) -> str:
    """A KeyOwners.clash() in words: "key 'j' is already used by layer 'rain' on the 'brasil' tab"."""
    key, owner, tab = clash
    by = f"layer {owner!r}" if owner is not None else "the app"
    return f"key {key!r} is already used by {by}" + (f" on the {tab!r} tab" if tab is not None else "")

def _text(item: dict, key: str, required: bool = False) -> str:
    value = item.get(key)
    if value is None:
        if required:
            raise ValueError(f"missing {key}")
        return ""
    if not isinstance(value, str):
        raise TypeError(f"{key} must be text, got {value!r}")
    if required and not value.strip():
        raise ValueError(f"{key} must not be empty")
    return value

def _flag(item: dict, key: str, default: bool) -> bool:
    if key not in item or item[key] is None:
        return default
    if not isinstance(item[key], bool):
        raise TypeError(f"{key} must be true or false, got {item[key]!r}")
    return item[key]

def normalize_tab(item: Any, taken: set[str]) -> dict:
    """A plugin tab checked and rebuilt with the types the core expects, or
    ValueError / TypeError with the reason. `taken` holds the lower-case names
    already used by the built-in tabs and earlier plugin tabs."""
    from terrascope.core.config import ConfigError, parse_tab_view, parse_tab_zoom_max

    if not isinstance(item, dict):
        raise TypeError("a tab must be a mapping of keys to values")
    unknown = sorted(str(key) for key in item if key not in TAB_KEYS)
    if unknown:
        raise ValueError("unknown keys: " + ", ".join(unknown))
    name = _text(item, "name", required=True).strip()
    if name.isdigit():
        raise ValueError(f"tab name {name!r} must not be only digits (digits pick a tab by number)")
    if name.lower() in taken:
        raise ValueError(f"tab name {name!r} is already used")
    label = _text(item, "label", required=True)
    color = item.get("color")
    if not isinstance(color, str) or not _COLOUR.fullmatch(color):
        raise ValueError(f"color must be #rrggbb, got {color!r}")
    layers = item.get("layers")
    if layers is None:
        layers = []
    if not isinstance(layers, (list, tuple)) or not all(isinstance(name_, str) for name_ in layers):
        raise TypeError("layers must be a list of layer names")
    detailed = _flag(item, "detailed", False)
    try:
        zoom_max = parse_tab_zoom_max(item.get("zoom_max"), where=f"tab {name!r} zoom_max")
        view = parse_tab_view(item.get("view"), where=f"tab {name!r} view", zoom_max=zoom_max)
    except ConfigError as error:
        raise ValueError(str(error)) from error
    normalized = {
        "name": name,
        "label": label,
        "color": color,
        "blurb": _text(item, "blurb"),
        "layers": list(layers),
        "detailed": detailed,
        "provinces": _flag(item, "provinces", detailed),
        "place_names": _flag(item, "place_names", True),
        "country_names": _flag(item, "country_names", True),
        "attribution": _text(item, "attribution"),
    }
    if view is not None:
        normalized["view"] = {"lon": view[0], "lat": view[1], "zoom": view[2]}
    if zoom_max is not None:
        normalized["zoom_max"] = zoom_max
    return normalized

def _load_plugin_tabs() -> None:
    from terrascope.core.config import CFG

    taken = {str(item.get("name")).lower() for item in CFG["tabs"]["items"] if isinstance(item, dict)}
    for entry_point in discover(TAB_GROUP):
        origin = origin_of(entry_point)
        try:
            provided = entry_point.load()()
            if not isinstance(provided, (list, tuple)):
                raise TypeError("expected a list of tab dicts")
        except Exception as error:
            warn("ignoring tab plugin %s (%s): %s", entry_point.name, origin, error)
            continue
        for item in provided:
            try:
                tab = normalize_tab(item, taken)
            except Exception as error:  # any bad tab is skipped, never half-added
                warn("ignoring a tab from %s (%s): %s", entry_point.name, origin, error)
                continue
            taken.add(tab["name"].lower())
            _PLUGIN_TABS.append(tab)
            TAB_ORIGINS[tab["name"]] = origin

def tab_entry_point_names() -> list[str]:
    """The names of the "terrascope.tabs" entry points, read without loading them.
    Only --help uses this: the parser is built before the settings are final, so
    the tabs themselves cannot be read yet. The entry point name is taken as the
    tab name (the README convention); --list-tabs shows the real tabs."""
    try:
        return [entry_point.name for entry_point in importlib.metadata.entry_points(group=TAB_GROUP)]
    except Exception:  # a broken distribution must not stop --help
        return []

def plugin_tab_items() -> list[dict]:
    """The normalised tabs of the "terrascope.tabs" plugins. Loaded on first use.
    Plugin modules are imported here, so the first call must come after the
    settings are final (refresh_derived) and the language is active (cli.run)."""
    global _PLUGIN_TABS, _TABS_LOADING
    if _PLUGIN_TABS is None:
        _PLUGIN_TABS = []
        _TABS_LOADING = True
        try:
            _load_plugin_tabs()
        finally:
            _TABS_LOADING = False
    return _PLUGIN_TABS

def tabs_loading() -> bool:
    """True while the tab plugins are being called: the tab list is not complete yet."""
    return _TABS_LOADING

def tab_origin(name: str) -> str:
    plugin_tab_items()  # origins are known once the plugin tabs are loaded
    return TAB_ORIGINS.get(name, BUILTIN_ORIGIN)
