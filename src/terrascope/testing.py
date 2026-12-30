# testing.py — CONFORMANCE KIT FOR PLUGIN PACKAGES
# Responsible for: the checks every plugin package used to write for itself:
# an isolated config/cache folder for the test run (removed at exit), settings
# and a language changed for one test, the order of the layers, the translation catalogue,
# the entry points, the tabs the core accepts and their credits, the toggle keys,
# and the legend's shape. Each check raises AssertionError with a readable
# message, so it works from pytest or from a plain script.
# Edit this file to: add a rule that every plugin must follow.
# Not here: tests of a plugin's own behaviour (parsers, sources); those stay in
# the plugin.
#
# Use from a plugin's tests/conftest.py, before anything imports the settings:
#     from terrascope import testing
#     testing.isolate("terrascope-rmsp")
#     testing.compile_catalogues(LOCALE_DIR, "terrascope_rmsp")

from __future__ import annotations

import atexit
import contextlib
import importlib.metadata
import logging
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Iterable, Iterator

_UNSET = object()


def isolate(prefix: str) -> Path:
    """Point the config and cache folders at a fresh temporary folder, drop the
    environment variables that would load the user's settings or catalogues, and
    start in English (LANGUAGE=en). The
    folder is removed when the process exits: every test session makes one, and
    repeated runs (mutation testing runs one per mutant) would fill the disk."""
    root = Path(tempfile.mkdtemp(prefix=f"{prefix}-tests-"))

    def remove() -> None:
        # Close the log first: on Windows the open terrascope.log keeps the folder,
        # and logging's own exit handler runs after this one.
        logging.shutdown()
        shutil.rmtree(root, ignore_errors=True)

    atexit.register(remove)
    os.environ.setdefault("XDG_CONFIG_HOME", str(root / "config"))
    os.environ.setdefault("XDG_CACHE_HOME", str(root / "cache"))
    os.environ.pop("terrascope_CONFIG", None)
    os.environ.pop("terrascope_LOCALE_DIR", None)
    # English until a test switches (in_language): text computed when a UI module is imported
    # would otherwise come out in the machine's language, the Windows interface language too.
    os.environ["LANGUAGE"] = "en"
    return root


def compile_catalogues(locale_dir: Path, domain: str) -> None:
    """Compile the .po files of `domain` to .mo when missing or older (the .mo files
    are build output, not in git). Without babel, nothing happens."""
    try:
        from babel.messages.mofile import write_mo
        from babel.messages.pofile import read_po
    except ImportError:
        return
    for po in Path(locale_dir).glob(f"*/LC_MESSAGES/{domain}.po"):
        mo = po.with_suffix(".mo")
        if mo.exists() and mo.stat().st_mtime >= po.stat().st_mtime:
            continue
        with open(po, "rb") as source:
            catalog = read_po(source)
        with open(mo, "wb") as target:
            write_mo(target, catalog)


def start_in_english() -> None:
    """Tests read English unless they switch; the machine may be set to pt-BR."""
    from terrascope.core import i18n

    i18n.activate("en")


@contextlib.contextmanager
def core_settings(*, cache_dir: Path | None = None, fetching: bool | None = None,
                  config_dir: Path | None = None, values: dict[str, Any] | None = None) -> Iterator[None]:
    """Change the core's settings for the body of a `with` and put them back after it:
    the cache folder (api.cache_dir()), whether fetching is on (api.fetching_enabled()),
    the user's config folder, and values of the settings by dotted path
    ({"map.transparent_blend_color": "#000000"}). A path that does not exist is
    created for the body and removed after it."""
    from terrascope.core import config

    saved_attributes = []
    for attribute, value in (("CACHE_DIR", cache_dir), ("FETCH_NEW_DATA_FROM_API", fetching),
                             ("USER_CONFIG_DIR", config_dir)):
        if value is not None:
            saved_attributes.append((attribute, getattr(config, attribute)))
            setattr(config, attribute, Path(value) if attribute != "FETCH_NEW_DATA_FROM_API" else bool(value))
    saved_values = []
    try:
        for path, value in (values or {}).items():
            saved_values.append((path, config.get_path(path, _UNSET)))
            config.set_path(path, value, create=True)
        yield
    finally:
        for path, value in reversed(saved_values):
            if value is _UNSET:
                *parents, last = path.split(".")
                node = config.CFG
                for part in parents:
                    node = node[part]
                node.pop(last, None)
            else:
                config.set_path(path, value)
        for attribute, value in reversed(saved_attributes):
            setattr(config, attribute, value)


def patch_core(monkeypatch, *, cache_dir: Path | None = None, fetching: bool | None = None,
               config_dir: Path | None = None, values: dict[str, Any] | None = None) -> None:
    """core_settings() for a pytest test: the same settings, changed through pytest's
    `monkeypatch`, so they are put back when the test ends. It can be called at any
    point of a test or fixture, more than once."""
    from terrascope.core import config

    if cache_dir is not None:
        monkeypatch.setattr(config, "CACHE_DIR", Path(cache_dir))
    if fetching is not None:
        monkeypatch.setattr(config, "FETCH_NEW_DATA_FROM_API", bool(fetching))
    if config_dir is not None:
        monkeypatch.setattr(config, "USER_CONFIG_DIR", Path(config_dir))
    for path, value in (values or {}).items():
        *parents, last = path.split(".")
        node = config.CFG
        for part in parents:
            node = node[part]
        monkeypatch.setitem(node, last, value)


@contextlib.contextmanager
def in_language(language: str) -> Iterator[None]:
    """Run the body of a `with` in `language` ("pt_BR"), then go back to English."""
    from terrascope.core import i18n

    try:
        i18n.activate(language)
        yield
    finally:
        i18n.activate("en")


def layer_order() -> list[str]:
    """The names of the layers as the app builds them (built-in first, then the
    installed plugins), in drawing order: a later layer is drawn on top."""
    from terrascope.core.registry import build_layers

    return [layer.name for layer in build_layers()]


def check_catalogue(locale_dir: Path, domain: str, languages: Iterable[str] = ("pt_BR",)) -> None:
    """Every message marked in the .pot is in each language's .po, translated, and
    the .po has no message the .pot dropped."""
    from babel.messages.pofile import read_po

    locale_dir = Path(locale_dir)
    with open(locale_dir / f"{domain}.pot", "rb") as source:
        wanted = {message.id for message in read_po(source) if message.id}
    for language in languages:
        with open(locale_dir / language / "LC_MESSAGES" / f"{domain}.po", "rb") as source:
            catalog = read_po(source)
        have = {message.id for message in catalog if message.id}
        empty = sorted(str(message.id) for message in catalog if message.id and not message.string)
        assert not empty, f"{language}: untranslated: {empty}"
        assert have == wanted, (
            f"{language}: missing {sorted(map(str, wanted - have))}, stale {sorted(map(str, have - wanted))}"
        )


def check_translation_switches(text, english: str, translated_prefix: str, language: str = "pt_BR") -> None:
    """`text` (the package's gettext function) follows the active language."""
    with in_language(language):
        assert text(english).startswith(translated_prefix), text(english)
    assert text(english) == english


def _normalized(name: str) -> str:
    """A distribution name as PEP 503 compares them: "terrascope_br_core" is "terrascope-br-core"."""
    return re.sub(r"[-_.]+", "-", str(name)).lower()


def _entry_points(group: str, distribution: str) -> list:
    wanted = _normalized(distribution)
    return [
        entry_point for entry_point in importlib.metadata.entry_points(group=group)
        if entry_point.dist is not None and _normalized(entry_point.dist.metadata["Name"]) == wanted
    ]


def check_entry_points(distribution: str, layers: Iterable[str] = (), tabs: Iterable[str] = (),
                       weather_providers: Iterable[str] = ()) -> None:
    """The installed distribution registers exactly these names. Needs the package
    installed (pip install -e), so plugins call it from a test the CI runs."""
    from terrascope.core import plugins

    for group, wanted in ((plugins.LAYER_GROUP, layers), (plugins.TAB_GROUP, tabs),
                          ("terrascope.weather_providers", weather_providers)):
        have = {entry_point.name for entry_point in _entry_points(group, distribution)}
        assert have == set(wanted), f"{group}: registered {sorted(have)}, expected {sorted(wanted)}"


def check_toggle_keys(*distributions: str) -> None:
    """The core accepts the keys of every layer these distributions register, checked
    in order after the built-in layers. A key has to be free on each installed tab
    that lists the layer; two layers may share one while no tab lists both."""
    from terrascope.core import plugins, registry

    owners = plugins.KeyOwners()
    for built_in in registry.ALL_LAYER_CLASSES:
        owners.add(built_in)
    for distribution in distributions:
        for entry_point in _entry_points(plugins.LAYER_GROUP, distribution):
            layer = entry_point.load()
            problem = plugins.toggle_key_problem(layer.toggle_key)
            assert problem is None, f"{entry_point.name}: {problem}"
            clash = owners.clash(layer)
            assert clash is None, f"{entry_point.name}: {plugins.clash_text(clash)}"
            owners.add(layer)


def check_tab(tab: dict, credited: Iterable[type] = ()) -> None:
    """The core accepts the tab as it is (keys, zoom limit), and its attribution line
    names the credit of each layer class in `credited`."""
    from terrascope.core import config, plugins

    unknown = set(tab) - set(plugins.TAB_KEYS)
    assert not unknown, f"tab {tab.get('name')}: keys the core does not know: {sorted(unknown)}"
    plugins.normalize_tab(dict(tab), set())   # raises when the core would skip it
    if "zoom_max" in tab:
        assert tab["zoom_max"] <= config.TAB_ZOOM_MAX_LIMIT
    attribution = tab.get("attribution", "")
    if not attribution:
        return  # the core derives the line from the layers' credit
    for layer in credited:
        credit = getattr(layer, "credit", "")
        assert credit and credit in attribution, f"tab {tab['name']}: attribution lacks {credit!r}"


def tab_credit_line(name: str) -> str:
    """The credit line the core shows for the tab `name`: the tab's own attribution,
    or the line derived from the credits of its layers, each source once (#78)."""
    from terrascope.core import tabs
    from terrascope.core.registry import build_layers

    tab = next((tab for tab in tabs.TABS if tab.name == name), None)
    assert tab is not None, f"no tab named {name!r}"
    return tabs.tab_attribution(tab, build_layers())


def check_legend_shape(layer, max_lines: int = 2) -> None:
    """The legend starts with a bold heading and stays within `max_lines` lines."""
    lines = layer.legend_lines()
    assert lines, f"{layer.name}: empty legend"
    assert len(lines) <= max_lines, f"{layer.name}: {len(lines)} legend lines"
    assert lines[0].bold, f"{layer.name}: the first legend line is not a heading"


def check_source_legend(layer, title: str | None = None) -> None:
    """For a data-source layer (error, status and data_time attributes, as in
    TerrascopeBrCore's SourceLayer): fresh data shows the heading and at most one key
    line, without repeating "updated"; a fetch error replaces the key with the status."""
    import time

    layer.data_time, layer.error = time.time(), ""
    lines = layer.legend_lines()
    check_legend_shape(layer)
    if title is not None:
        assert lines[0].text == title
    assert all(line.text != "updated" for line in lines)
    layer.data_time, layer.error = None, "HTTP 503"
    lines = layer.legend_lines()
    assert len(lines) == 2 and lines[1].text == layer.status, [line.text for line in lines]
