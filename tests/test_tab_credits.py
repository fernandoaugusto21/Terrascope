"""A tab without its own attribution names the sources of the layers it lists (Layer.credit)."""

from __future__ import annotations

from terrascope import testing
from terrascope.core.tabs import Tab, layer_credits, tab_attribution
from terrascope.core.ui.constants import OSM_CREDIT
from terrascope.core.ui.map import attribution_lines


class _Layer:
    def __init__(self, name, credit=""):
        self.name, self.credit = name, credit


LAYERS = [_Layer("outlines", "IBGE"), _Layer("rain", ("RainViewer", " Open-Meteo ", "")),
          _Layer("fires", "INPE"), _Layer("roads", "OpenStreetMap"), _Layer("gauges", "IBGE"), _Layer("plain")]


def test_a_credit_is_one_text_or_a_tuple():
    assert layer_credits(_Layer("a", "IBGE")) == ("IBGE",)
    assert layer_credits(_Layer("b", ("RainViewer", " Open-Meteo ", ""))) == ("RainViewer", "Open-Meteo")
    assert layer_credits(_Layer("c")) == () and layer_credits(object()) == ()


def test_the_line_follows_the_tab_order_and_names_each_source_once():
    tab = Tab(name="br", label="BR", color="#000000", blurb="",
              layers=("fires", "plain", "gauges", "rain", "not_installed", "outlines", "roads"))
    assert tab_attribution(tab, LAYERS) == "INPE, IBGE, RainViewer, Open-Meteo, OpenStreetMap"
    # OpenStreetMap is left to the fixed credit line (#53), the rest is kept.
    assert attribution_lines(tab_attribution(tab, LAYERS)) == ["INPE, IBGE, RainViewer, Open-Meteo", OSM_CREDIT]


def test_a_tab_with_its_own_attribution_keeps_it():
    tab = Tab(name="br", label="BR", color="#000000", blurb="", layers=("fires",), attribution="Data: by hand")
    assert tab_attribution(tab, LAYERS) == "Data: by hand"


def test_a_tab_without_layers_with_a_credit_has_no_line():
    assert tab_attribution(Tab(name="x", label="X", color="#000000", blurb="", layers=("plain",)), LAYERS) == ""


def test_the_kit_does_not_ask_a_derived_tab_for_credits():
    class Credited:
        credit = "B"

    testing.check_tab({"name": "demo", "label": "DEMO", "color": "#123456", "layers": []}, [Credited])


def test_the_kit_gives_the_line_the_core_shows():
    from terrascope.core import tabs
    from terrascope.core.registry import build_layers

    layers = build_layers()
    for tab in tabs.TABS:
        assert testing.tab_credit_line(tab.name) == tab_attribution(tab, layers)
    try:
        testing.tab_credit_line("no_such_tab")
    except AssertionError as error:
        assert "no_such_tab" in str(error)
    else:
        raise AssertionError("an unknown tab must fail")
