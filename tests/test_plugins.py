"""Entry-point plugins for layers and tabs. The entry points come from the
`entry_points` and `fake_entry_point` fixtures in conftest.py."""

from __future__ import annotations

import pytest

from terrascope.core import cli, config, plugins, registry
from terrascope.core.config import CFG, ConfigError
from terrascope.core.layer import Layer, LayerRender


class DemoLayer(Layer):
    name = "demo"
    toggle_key = "j"

    def build(self, view) -> LayerRender:
        return LayerRender(None, "#000000")


class OtherLayer(Layer):
    name = "other"
    toggle_key = "v"  # "y" is a key the app uses (the welcome dialog)

    def build(self, view) -> LayerRender:
        return LayerRender(None, "#000000")


class BrokenInitLayer(Layer):
    name = "broken"
    toggle_key = "m"

    def __init__(self) -> None:
        raise RuntimeError("no sensor")

    def build(self, view) -> LayerRender:
        return LayerRender(None, "#000000")


class KeyClashLayer(Layer):
    name = "clash"
    toggle_key = "P"  # same key as the built-in planes layer ("p")

    def build(self, view) -> LayerRender:
        return LayerRender(None, "#000000")


class AppKeyLayer(Layer):
    name = "appkey"
    toggle_key = "r"  # radar refresh on the WEATHER tab

    def build(self, view) -> LayerRender:
        return LayerRender(None, "#000000")


class NotALayer:
    name = "not-a-layer"


def tab(**overrides):
    """A valid plugin tab, with some keys replaced."""
    item = {"name": "demo", "label": "DEMO", "color": "#123456", "blurb": "a demo tab",
            "layers": ["basemap", "demo"]}
    item.update(overrides)
    return item


# ---- layers --------------------------------------------------------------

def test_without_plugins_build_layers_is_unchanged(entry_points):
    layers = registry.build_layers()
    assert [layer.name for layer in layers] == [
        layer_class.name for layer_class in registry.ALL_LAYER_CLASSES
    ]
    assert {layer.origin for layer in layers} == {"built-in"}


def test_plugin_layer_is_added_after_built_ins(entry_points, fake_entry_point):
    entry_points[plugins.LAYER_GROUP] = [fake_entry_point("demo", DemoLayer)]
    layers = registry.build_layers()
    assert layers[-1].name == "demo"
    assert layers[-1].origin == "plugin:terrascope-demo"
    assert isinstance(layers[-1], DemoLayer)


def test_plugin_layers_are_drawn_in_entry_point_name_order_across_packages(entry_points, fake_entry_point):
    """Two packages, listed in either order: the draw order is by name, not by package."""
    rain = type("RainDemo", (DemoLayer,), {"name": "b_rain", "toggle_key": "j"})
    radar = type("RadarDemo", (DemoLayer,), {"name": "c_radar", "toggle_key": "v"})
    outlines = type("OutlineDemo", (DemoLayer,), {"name": "a_outlines", "toggle_key": "m"})
    for order in ((0, 1), (1, 0)):
        packages = [
            [fake_entry_point("b_rain", rain, dist="shared"), fake_entry_point("a_outlines", outlines, dist="shared")],
            [fake_entry_point("c_radar", radar, dist="regional")],
        ]
        entry_points[plugins.LAYER_GROUP] = packages[order[0]] + packages[order[1]]
        names = [layer.name for layer in registry.build_layers()]
        assert names[-3:] == ["a_outlines", "b_rain", "c_radar"]


def test_draw_after_puts_a_layer_on_top_of_the_ones_it_names(entry_points, fake_entry_point):
    """The order no longer depends on the name: "a_radar" asks to be drawn over the rain."""
    rain = type("RainDemo", (DemoLayer,), {"name": "b_rain", "toggle_key": "j"})
    radar = type("RadarDemo", (DemoLayer,), {"name": "a_radar", "toggle_key": "v",
                                            "draw_after": ("b_rain", "not_installed")})
    outlines = type("OutlineDemo", (DemoLayer,), {"name": "c_outlines", "toggle_key": "m"})
    entry_points[plugins.LAYER_GROUP] = [fake_entry_point(cls.name, cls) for cls in (outlines, rain, radar)]
    names = [layer.name for layer in registry.build_layers()]
    assert names[-3:] == ["b_rain", "a_radar", "c_outlines"]


def test_a_draw_after_cycle_keeps_the_name_order_and_says_so(entry_points, fake_entry_point, caplog):
    first = type("First", (DemoLayer,), {"name": "a_first", "toggle_key": "j", "draw_after": ("b_second",)})
    second = type("Second", (DemoLayer,), {"name": "b_second", "toggle_key": "v", "draw_after": "a_first"})
    entry_points[plugins.LAYER_GROUP] = [fake_entry_point(cls.name, cls) for cls in (second, first)]
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        names = [layer.name for layer in registry.build_layers()]
    assert names[-2:] == ["a_first", "b_second"]
    assert "makes a cycle" in caplog.text


def test_broken_entry_point_is_skipped(entry_points, fake_entry_point, caplog):
    entry_points[plugins.LAYER_GROUP] = [
        fake_entry_point("broken-import", ImportError("missing module")),
        fake_entry_point("demo", DemoLayer),
    ]
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        layers = registry.build_layers()
    assert layers[-1].name == "demo"
    assert "broken-import" in caplog.text


def test_entry_point_that_is_not_a_layer_is_skipped(entry_points, fake_entry_point):
    entry_points[plugins.LAYER_GROUP] = [fake_entry_point("not-layer", NotALayer)]
    assert len(registry.build_layers()) == len(registry.ALL_LAYER_CLASSES)


def test_plugin_whose_constructor_fails_is_skipped(entry_points, fake_entry_point, caplog):
    entry_points[plugins.LAYER_GROUP] = [fake_entry_point("broken", BrokenInitLayer)]
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        layers = registry.build_layers()
    assert "broken" not in [layer.name for layer in layers]
    assert "could not start" in caplog.text


def test_plugin_cannot_reuse_a_built_in_name(entry_points, fake_entry_point, caplog):
    class Impostor(DemoLayer):
        name = "flights"
        toggle_key = "q"

    entry_points[plugins.LAYER_GROUP] = [fake_entry_point("impostor", Impostor)]
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        layers = registry.build_layers()
    assert [layer.name for layer in layers].count("flights") == 1
    assert "already used" in caplog.text


def on_tab(monkeypatch, name, *layers):
    """The built-in tab `name` lists these layers too, for this test."""
    items = [dict(item, layers=[*item["layers"], *layers]) if item["name"] == name else item
             for item in CFG["tabs"]["items"]]
    monkeypatch.setitem(CFG["tabs"], "items", items)


def built(entry_points, fake_entry_point, *classes):
    """{name: layer} of the app's layers with these plugin classes installed."""
    entry_points[plugins.LAYER_GROUP] = [fake_entry_point(cls.name, cls) for cls in classes]
    return {layer.name: layer for layer in registry.build_layers()}


def test_a_key_the_app_uses_everywhere_is_lost_but_the_layer_stays(entry_points, fake_entry_point, caplog):
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        layers = built(entry_points, fake_entry_point, AppKeyLayer)
    assert layers["appkey"].toggle_key == ""
    assert "layer 'appkey'" in caplog.text and "key 'r' is already used by the app" in caplog.text


def test_a_built_in_layers_key_is_free_on_the_other_tabs(entry_points, fake_entry_point, monkeypatch, caplog):
    on_tab(monkeypatch, "map", "clash")
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        assert built(entry_points, fake_entry_point, KeyClashLayer)["clash"].toggle_key == "P"
    assert not caplog.text
    on_tab(monkeypatch, "planes", "clash")
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        assert built(entry_points, fake_entry_point, KeyClashLayer)["clash"].toggle_key == ""
    assert "key 'p' is already used by layer 'flights' on the 'planes' tab" in caplog.text


def test_two_plugins_share_a_key_until_a_tab_lists_both(entry_points, fake_entry_point, monkeypatch, caplog):
    second = type("SecondDemo", (DemoLayer,), {"name": "second-demo"})
    on_tab(monkeypatch, "map", "demo")
    on_tab(monkeypatch, "time", "second-demo")
    layers = built(entry_points, fake_entry_point, DemoLayer, second)
    assert layers["demo"].toggle_key == layers["second-demo"].toggle_key == "j"
    on_tab(monkeypatch, "time", "demo")
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        layers = built(entry_points, fake_entry_point, DemoLayer, second)
    assert (layers["demo"].toggle_key, layers["second-demo"].toggle_key) == ("j", "")
    assert "layer 'second-demo'" in caplog.text and "layer 'demo' on the 'time' tab" in caplog.text


def test_two_built_in_layers_with_one_key_on_a_tab_are_still_an_error(monkeypatch):
    class SameKeyLayer(Layer):
        name = "same-key"
        toggle_key = "j"

        def build(self, view) -> LayerRender:
            return LayerRender(None, "#000000")

    monkeypatch.setattr(registry, "ALL_LAYER_CLASSES", (DemoLayer, SameKeyLayer))
    on_tab(monkeypatch, "map", "demo", "same-key")
    with pytest.raises(ValueError, match="both use key 'j' on the 'map' tab"):
        registry.build_layers()


@pytest.mark.parametrize("key, tab, owner", [("k", "planes", "flights"), ("c", "weather", "weather"),
                                             ("e", "weather", "weather"), ("l", "time", "night")])
def test_the_other_keys_of_the_built_in_layers_are_theirs_on_their_tab(entry_points, fake_entry_point, monkeypatch,
                                                                       caplog, key, tab, owner):
    """k (airports), c (cities), e (earthquakes) and l (day/night look): extra_keys."""
    clash = type("KeyClash", (DemoLayer,), {"name": "clash-key", "toggle_key": key})
    on_tab(monkeypatch, tab, "clash-key")
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        assert built(entry_points, fake_entry_point, clash)["clash-key"].toggle_key == ""
    assert f"already used by layer {owner!r} on the {tab!r} tab" in caplog.text


@pytest.mark.parametrize("key", [5, b"k", "jk", " ", "\n", "ñ"])
def test_toggle_key_that_is_not_one_visible_ascii_character_is_skipped(entry_points, fake_entry_point, caplog, key):
    odd = type("OddKey", (DemoLayer,), {"name": "odd", "toggle_key": key})
    entry_points[plugins.LAYER_GROUP] = [fake_entry_point("odd", odd)]
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        names = [layer.name for layer in registry.build_layers()]
    assert "odd" not in names
    assert "toggle key must be" in caplog.text


def test_toggle_key_set_in_init_is_checked_as_well(entry_points, fake_entry_point, caplog):
    class InitKey(DemoLayer):
        name = "init-key"

        def __init__(self) -> None:
            super().__init__()
            self.toggle_key = 7  # the class says nothing; the instance sets a number

    entry_points[plugins.LAYER_GROUP] = [fake_entry_point("init", InitKey)]
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        names = [layer.name for layer in registry.build_layers()]
    assert "init-key" not in names
    assert "toggle key must be one character" in caplog.text


def test_reserved_keys_are_the_apps_own_on_each_tab(entry_points):
    everywhere = plugins.reserved_toggle_keys()
    for key in ("q", "h", "w", "a", "s", "d", "0", "1", "9", "r", "x", "+", "[", ";"):
        assert key in everywhere, key
    assert not everywhere & set("vjozyn")
    own = {tab: plugins.reserved_toggle_keys(tab) - everywhere for tab in ("map", "time", "weather", "planes")}
    assert own == {"map": {"y", "n"}, "time": {"z"}, "weather": set(), "planes": {"o"}}


def test_a_key_moved_by_the_user_is_reserved_where_the_app_reads_it(entry_points, monkeypatch):
    monkeypatch.setitem(CFG["app"]["keys"], "timezone", "t")
    monkeypatch.setitem(CFG["app"]["keys"], "quit", ["q", "V"])
    assert "t" in plugins.reserved_toggle_keys("time") and "t" not in plugins.reserved_toggle_keys("map")
    assert "v" in plugins.reserved_toggle_keys()


# ---- tabs ----------------------------------------------------------------

def test_plugin_tab_is_added_with_its_origin(entry_points, fake_entry_point):
    entry_points[plugins.TAB_GROUP] = [fake_entry_point("demo", lambda: [tab()])]
    items = config.tab_items()
    assert items[-1]["name"] == "demo"
    assert items[-1]["blurb"] == "a demo tab"
    assert plugins.tab_origin("demo") == "plugin:terrascope-demo"
    assert plugins.tab_origin("map") == "built-in"


def test_plugin_tabs_are_not_saved_into_the_config(entry_points, fake_entry_point):
    entry_points[plugins.TAB_GROUP] = [fake_entry_point("demo", lambda: [tab()])]
    names_before = [item["name"] for item in CFG["tabs"]["items"]]
    assert "demo" in [item["name"] for item in config.tab_items()]
    assert [item["name"] for item in CFG["tabs"]["items"]] == names_before


def test_tuple_layers_and_null_blurb_are_accepted_and_normalised(entry_points, fake_entry_point):
    provided = [tab(layers=("basemap", "demo"), blurb=None, attribution=None)]
    entry_points[plugins.TAB_GROUP] = [fake_entry_point("demo", lambda: provided)]
    item = config.tab_items()[-1]
    assert item["layers"] == ["basemap", "demo"]
    assert item["blurb"] == "" and item["attribution"] == ""


@pytest.mark.parametrize(
    "bad",
    [
        tab(color="red"),                  # not #rrggbb
        tab(detailed=1),                   # not a bool
        tab(provinces="yes"),
        tab(layers="basemap"),             # text, not a list
        tab(layers=[1, 2]),
        tab(label=""),
        tab(name="MAP"),                   # a built-in name, in any case
        tab(name="3"),                     # digits pick a tab by number
        tab(name="  "),
        tab(unknown_key=True),
        tab(view={"lat": 95, "lon": -52, "zoom": 3}),
        tab(view={"lat": -70, "lon": -52, "zoom": 3}),  # below map.lat_min
        tab(view={"lat": -14, "lon": 10 ** 400, "zoom": 3}),  # a huge integer, not a crash
        "not a tab",
    ],
)
def test_bad_plugin_tabs_are_skipped_not_fatal(entry_points, fake_entry_point, caplog, bad):
    entry_points[plugins.TAB_GROUP] = [fake_entry_point("bad", lambda: [bad, tab(name="good")])]
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        names = [item["name"] for item in config.tab_items()]
    assert "good" in names
    assert names.count("good") == 1
    assert "ignoring a tab from bad" in caplog.text


def test_tab_names_are_compared_without_case(entry_points, fake_entry_point):
    entry_points[plugins.TAB_GROUP] = [fake_entry_point("a", lambda: [tab(name="Demo")]),
                                       fake_entry_point("b", lambda: [tab(name="DEMO")])]
    names = [item["name"] for item in config.tab_items()]
    assert names.count("Demo") + names.count("DEMO") == 1


def test_a_tab_list_made_while_the_plugins_load_gets_every_tab(entry_points, fake_entry_point):
    # #46: a tab function that imports terrascope.core.tabs (directly, or through
    # terrascope.core.ui) used to freeze TABS with the tabs loaded so far. The list
    # made then is now filled on first use, with every tab.
    from terrascope.core import tabs as tabs_module

    made = []

    def provider():
        made.append(tabs_module._Tabs())   # what importing the module does
        return [tab()]

    entry_points[plugins.TAB_GROUP] = [fake_entry_point("demo", provider)]
    names = [item["name"] for item in config.tab_items()]
    assert [entry.name for entry in made[0]] == names
    assert names[-1] == "demo"


def test_a_tab_function_that_uses_the_tab_list_is_skipped_with_a_warning(entry_points, fake_entry_point, caplog):
    from terrascope.core import tabs as tabs_module

    def provider():
        len(tabs_module._Tabs())   # the list cannot be complete yet
        return [tab()]

    entry_points[plugins.TAB_GROUP] = [fake_entry_point("demo", provider)]
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        names = [item["name"] for item in config.tab_items()]
    assert "demo" not in names
    assert [entry.name for entry in tabs_module._Tabs()] == names   # the tab bar and --list-tabs agree
    assert "demo" in caplog.text and "tab plugins load" in caplog.text
    assert not plugins.tabs_loading()


def test_the_start_tab_is_read_when_asked_not_at_import(monkeypatch):
    # #46: a tab plugin can make terrascope.core.tabs load before --tab is applied.
    from terrascope.core import tabs as tabs_module

    monkeypatch.setitem(CFG["tabs"], "start_tab", 3)
    assert tabs_module.start_tab() == 3
    assert tabs_module.START_TAB == 3


def test_tab_provider_that_raises_is_skipped(entry_points, fake_entry_point, caplog):
    def explode():
        raise RuntimeError("boom")

    entry_points[plugins.TAB_GROUP] = [fake_entry_point("explode", explode)]
    before = len(CFG["tabs"]["items"])
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        assert len(config.tab_items()) == before
    assert "boom" in caplog.text


def test_entry_points_are_read_once_and_only_when_needed(entry_points, fake_entry_point):
    calls = []

    def provider():
        calls.append(1)
        return [tab()]

    entry_points[plugins.TAB_GROUP] = [fake_entry_point("demo", provider)]
    config.validate_config()  # the start tab is a built-in one: no plugin is read
    assert calls == []
    config.tab_items()
    config.tab_items()
    plugins.tab_origin("demo")
    assert calls == [1]


# ---- app log -------------------------------------------------------------

@pytest.fixture
def app_log(monkeypatch, tmp_path):
    """The app log file in a temporary cache directory. The plugin log handlers
    are detached before and after the test, so each test attaches its own."""

    def detach():
        for handler in list(plugins.log.handlers):
            if getattr(handler, plugins._APP_LOG_MARK, False):
                plugins.log.removeHandler(handler)
                handler.close()

    detach()
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path / "cache")
    yield tmp_path / "cache" / CFG["app"]["log_file"]
    detach()


def test_plugin_warning_goes_to_the_app_log_and_to_stderr_once(entry_points, fake_entry_point, app_log, capsys):
    entry_points[plugins.LAYER_GROUP] = [fake_entry_point("broken-import", ImportError("missing module"))]
    registry.build_layers()
    text = app_log.read_text(encoding="utf-8")
    assert text.count("broken-import") == 1
    assert "WARNING" in text and "missing module" in text
    assert capsys.readouterr().err.count("broken-import") == 1


def test_app_log_handlers_are_attached_once(entry_points, fake_entry_point, app_log):
    entry_points[plugins.LAYER_GROUP] = [
        fake_entry_point("first", ImportError("a")),
        fake_entry_point("second", ImportError("b")),
    ]
    registry.build_layers()
    marked = [handler for handler in plugins.log.handlers if getattr(handler, plugins._APP_LOG_MARK, False)]
    assert len(marked) == 2  # the file and stderr, once each
    assert app_log.read_text(encoding="utf-8").count("ignoring layer plugin") == 2


def test_without_a_log_file_a_warning_is_not_written_twice(entry_points, fake_entry_point, app_log,
                                                           monkeypatch, tmp_path, caplog):
    blocked = tmp_path / "not-a-folder"
    blocked.write_text("a file is in the way", encoding="utf-8")
    monkeypatch.setattr(config, "CACHE_DIR", blocked / "cache")
    entry_points[plugins.LAYER_GROUP] = [fake_entry_point("broken-import", ImportError("missing module"))]
    with caplog.at_level("WARNING", logger="terrascope.plugins"):
        registry.build_layers()
    assert not [handler for handler in plugins.log.handlers if getattr(handler, plugins._APP_LOG_MARK, False)]
    assert caplog.text.count("broken-import") == 1


# ---- --help lists the plugin tabs -----------------------------------------

def test_help_lists_the_plugin_tabs_after_the_built_in_ones(entry_points, fake_entry_point):
    entry_points[plugins.TAB_GROUP] = [fake_entry_point("demo", lambda: [tab()])]
    assert "4=planes, 5=demo" in cli.build_parser().epilog


def test_building_the_parser_does_not_load_plugin_tabs(entry_points, fake_entry_point):
    calls = []

    def provider():
        calls.append(1)
        return [tab()]

    entry_points[plugins.TAB_GROUP] = [fake_entry_point("demo", provider)]
    cli.build_parser()
    assert calls == []
    assert plugins._PLUGIN_TABS is None


def test_help_skips_entry_point_names_that_would_not_be_tab_names(entry_points, fake_entry_point):
    entry_points[plugins.TAB_GROUP] = [
        fake_entry_point("MAP", lambda: []),  # a built-in name, in any case
        fake_entry_point("3", lambda: []),    # digits pick a tab by number
        fake_entry_point("demo", lambda: [tab()]),
    ]
    epilog = cli.build_parser().epilog
    assert "4=planes, 5=demo" in epilog
    assert "5=3" not in epilog and "MAP" not in epilog
