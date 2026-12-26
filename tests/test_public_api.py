"""terrascope.api publishes the names plugins may use, and terrascope.testing checks a plugin's pieces."""

import pytest

from terrascope import api, testing
from terrascope.core.layer import Layer, SidebarLine


def test_every_published_name_is_there():
    missing = [name for name in api.__all__ if not hasattr(api, name)]
    assert missing == []
    assert api.Layer is Layer and api.API_VERSION[0] == 1


def test_the_weather_types_are_the_ones_the_weather_modules_use():
    from terrascope.layers.weather import city_weather, providers

    assert providers.WeatherReading is api.WeatherReading
    assert providers.WeatherProvider is api.WeatherProvider
    assert city_weather.WeatherFetchError is api.WeatherFetchError is providers.WeatherFetchError


def test_core_settings_change_the_settings_inside_the_with_only(tmp_path):
    from terrascope.core import config

    cache, fetching, blend = api.cache_dir(), api.fetching_enabled(), api.get_path("map.transparent_blend_color")
    folder = api.config_dir()
    with testing.core_settings(cache_dir=tmp_path, config_dir=tmp_path / "config", fetching=not fetching,
                               values={"map.transparent_blend_color": "#010203", "map.kit_demo": 1}):
        assert api.cache_dir() == tmp_path and api.fetching_enabled() is (not fetching)
        assert api.config_dir() == tmp_path / "config"
        assert api.get_path("map.transparent_blend_color") == "#010203" and api.get_path("map.kit_demo") == 1
    assert (api.cache_dir(), api.fetching_enabled(), api.config_dir()) == (cache, fetching, folder)
    assert api.get_path("map.transparent_blend_color") == blend
    assert "kit_demo" not in config.CFG["map"]


def test_patch_core_changes_the_settings_until_the_test_ends(tmp_path):
    from terrascope.core import config

    cache, fetching, blend = api.cache_dir(), api.fetching_enabled(), api.get_path("map.transparent_blend_color")
    patch = pytest.MonkeyPatch()
    testing.patch_core(patch, cache_dir=tmp_path, fetching=not fetching, config_dir=tmp_path / "config",
                       values={"map.transparent_blend_color": "#010203", "map.kit_demo": 1})
    assert (api.cache_dir(), api.fetching_enabled(), api.config_dir()) == (tmp_path, not fetching, tmp_path / "config")
    assert api.get_path("map.transparent_blend_color") == "#010203" and api.get_path("map.kit_demo") == 1
    patch.undo()
    assert (api.cache_dir(), api.fetching_enabled()) == (cache, fetching)
    assert api.get_path("map.transparent_blend_color") == blend and "kit_demo" not in config.CFG["map"]


def test_entry_points_are_matched_by_the_normalized_distribution_name(monkeypatch):
    import importlib.metadata

    class Dist:
        metadata = {"Name": "Terrascope_Demo"}

    class EntryPoint:
        name, dist = "demo", Dist()

    monkeypatch.setattr(importlib.metadata, "entry_points", lambda group=None, **_: [EntryPoint()])
    assert [e.name for e in testing._entry_points("terrascope.layers", "terrascope-demo")] == ["demo"]
    assert testing._entry_points("terrascope.layers", "terrascope-other") == []


def test_in_language_switches_and_comes_back_to_english():
    with testing.in_language("pt_BR"):
        assert api.language() == "pt_BR" and api.format_number(12.5, 1) == "12,5"
    assert api.format_number(12.5, 1) == "12.5"
    assert api.language() == "en"


def test_layer_order_lists_the_built_in_layers_first():
    from terrascope.core.registry import ALL_LAYER_CLASSES

    order = testing.layer_order()
    assert order[:len(ALL_LAYER_CLASSES)] == [layer.name for layer in ALL_LAYER_CLASSES]


class _Source(Layer):
    name = "kit_demo"
    status = "HTTP 503"
    error = ""
    data_time = None

    def legend_lines(self):
        if self.error:
            return [SidebarLine("Demo", bold=True), SidebarLine(self.status)]
        return [SidebarLine("Demo", bold=True), SidebarLine("key")]


def test_the_source_legend_check_passes_a_conforming_layer_and_names_a_broken_one():
    testing.check_source_legend(_Source(), title="Demo")

    class Long(_Source):
        def legend_lines(self):
            return [SidebarLine("Demo", bold=True)] + [SidebarLine("x")] * 3

    with pytest.raises(AssertionError, match="kit_demo: 4 legend lines"):
        testing.check_source_legend(Long())


def test_the_tab_check_reports_unknown_keys_and_missing_credits():
    tab = {"name": "demo", "label": "DEMO", "color": "#123456", "layers": [], "attribution": "Data: A"}
    testing.check_tab(tab)
    with pytest.raises(AssertionError, match="keys the core does not know"):
        testing.check_tab({**tab, "colour": "#123456"})

    class Credited:
        credit = "B"

    with pytest.raises(AssertionError, match="attribution lacks 'B'"):
        testing.check_tab(tab, [Credited])


def test_importing_the_api_does_not_load_the_ui():
    """A plugin tab may import the API while the core loads the plugin tabs (TerrascopeRmsp#10)."""
    import subprocess
    import sys

    code = ("import sys, terrascope.api; "
            "print(sorted(m for m in sys.modules if m.startswith(('terrascope.core.ui', 'terrascope.layers'))))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"


def test_isolate_removes_its_folder_when_the_process_exits(tmp_path):
    import subprocess
    import sys

    code = ("import os, sys; sys.argv = ['x']; from terrascope import testing; "
            "root = testing.isolate('kit-demo'); import terrascope.core.config; "
            "import logging; logging.getLogger('kit').addHandler(logging.FileHandler(root / 'kit.log')); "
            "print(root)")
    env = {key: value for key, value in __import__("os").environ.items()
           if key not in ("XDG_CONFIG_HOME", "XDG_CACHE_HOME")}
    env["TMP"] = env["TEMP"] = env["TMPDIR"] = str(tmp_path)
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, env=env)
    root = out.stdout.strip().splitlines()[-1]
    assert root.startswith(str(tmp_path)) and not __import__("os").path.exists(root)
