# api.py — THE PUBLIC PLUGIN API (prototype for 0.20)
# Responsible for: the names a plugin package may import from the core, with a
# promise that they keep working within the same API_VERSION major. Everything
# else under terrascope.* is internal and may change in any release.
# Edit this file to: publish a new name for plugins (and bump API_VERSION's
# minor), or retire one (bump the major, and say so in the CHANGELOG).
# Not here: the implementation of any of these names; this module only
# re-exports. Test helpers for plugins live in terrascope.testing.
#
# Importing this module loads the settings (terrascope.core.config), as plugin
# modules already do today; do not import it from the CLI before the settings
# are final. It must not import terrascope.core.ui at import time: a plugin's tab
# function may import this module while the core is still loading the plugin tabs,
# and importing the UI then freezes the tab list without them (TerrascopeRmsp#10).
# The UI helpers below are therefore wrappers that import on first call.

from __future__ import annotations

from terrascope.core import config
from terrascope.core.config import CFG, get_path
from terrascope.core.layer import (
    CLICK_RADIUS,
    InfoImage,
    Layer,
    LayerRender,
    Marker,
    PanelBox,
    SidebarLine,
    SliderSpec,
)
from terrascope.core.mapdata import MapDataError, load_places
from terrascope.core.view import BRAILLE_BIT_WEIGHTS, WRAP_SHIFTS, View

API_VERSION = (0, 1)

# The weather modules import the core's UI and tab list (terrascope.core.ui,
# terrascope.core.tabs) when they load, so their types are fetched on first use
# (PEP 562). A 0.20 contract would move them to a module without UI imports.
_LAZY = {
    "WeatherFetchError": "terrascope.layers.weather.city_weather",
    "WeatherProvider": "terrascope.layers.weather.providers",
    "WeatherReading": "terrascope.layers.weather.providers",
}


def __getattr__(name):
    if name in _LAZY:
        import importlib

        value = getattr(importlib.import_module(_LAZY[name]), name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def parse_rgba(value):
    """A "#rrggbb" or "#rrggbbaa" colour as (r, g, b, alpha 0..1)."""
    from terrascope.core.ui import parse_rgba as parse

    return parse(value)


def concise_error_message(error, *args, **kwargs):
    """A short, one-line text for an exception, as the status lines show it."""
    from terrascope.core.ui.layout import concise_error_message as concise

    return concise(error, *args, **kwargs)


def cache_dir():
    """The folder where plugins keep their downloaded data (one sub-folder each)."""
    return config.CACHE_DIR


def fetching_enabled() -> bool:
    """False when the app was started with fetching turned off (tests, --offline)."""
    return bool(config.FETCH_NEW_DATA_FROM_API)


def user_agent() -> str:
    return config.USER_AGENT


__all__ = [
    "API_VERSION",
    "BRAILLE_BIT_WEIGHTS",
    "CFG",
    "CLICK_RADIUS",
    "InfoImage",
    "Layer",
    "LayerRender",
    "MapDataError",
    "Marker",
    "PanelBox",
    "SidebarLine",
    "SliderSpec",
    "View",
    "WRAP_SHIFTS",
    "WeatherFetchError",  # noqa: F822 (loaded by __getattr__)
    "WeatherProvider",  # noqa: F822 (loaded by __getattr__)
    "WeatherReading",  # noqa: F822 (loaded by __getattr__)
    "cache_dir",
    "concise_error_message",
    "fetching_enabled",
    "get_path",
    "load_places",
    "parse_rgba",
    "user_agent",
]
