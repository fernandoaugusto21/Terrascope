# api.py — THE PUBLIC PLUGIN API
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

from terrascope.core import config, i18n
from terrascope.core.config import CFG, get_path
from terrascope.core.layer import (
    CLICK_RADIUS,
    InfoImage,
    InfoValue,
    Layer,
    LayerRender,
    Marker,
    PanelBox,
    SidebarLine,
    SliderSpec,
)
from terrascope.core.mapdata import MapDataError, load_places
from terrascope.core.view import BRAILLE_BIT_WEIGHTS, WRAP_SHIFTS, View
from terrascope.core.weather_types import WeatherFetchError, WeatherProvider, WeatherReading

# (major, minor): a plugin built for (1, n) works with every (1, m) where m >= n.
API_VERSION = (1, 1)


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


def config_dir():
    """The user's Terrascope config folder (where default.yaml is); plugins keep
    their own settings files under a sub-folder of it."""
    return config.USER_CONFIG_DIR


def fetching_enabled() -> bool:
    """False when the app was started with fetching turned off (tests, --offline)."""
    return bool(config.FETCH_NEW_DATA_FROM_API)


def user_agent() -> str:
    """The User-Agent header the core sends; plugins send the same one."""
    return config.USER_AGENT


def language() -> str:
    """The active language code ("en", "pt_BR", ...)."""
    return i18n.language()


def format_number(value: float, decimals: int = 0) -> str:
    """A number in the active regional format ("12,5" in pt_BR, "12.5" in English)."""
    return i18n.format_number(value, decimals)


def translation(domain: str, locale_dir):
    """The gettext catalogue of a plugin's `domain` in `locale_dir` for the active
    language (a NullTranslations when there is none). Call it per message, or cache
    it per language(): the language may change while the app runs."""
    return i18n.translation(domain, locale_dir)


__all__ = [
    "API_VERSION",
    "BRAILLE_BIT_WEIGHTS",
    "CFG",
    "CLICK_RADIUS",
    "InfoImage",
    "InfoValue",
    "Layer",
    "LayerRender",
    "MapDataError",
    "Marker",
    "PanelBox",
    "SidebarLine",
    "SliderSpec",
    "View",
    "WRAP_SHIFTS",
    "WeatherFetchError",
    "WeatherProvider",
    "WeatherReading",
    "cache_dir",
    "concise_error_message",
    "config_dir",
    "fetching_enabled",
    "format_number",
    "get_path",
    "language",
    "load_places",
    "parse_rgba",
    "translation",
    "user_agent",
]
