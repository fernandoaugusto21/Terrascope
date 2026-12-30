"""The legend shows a layer's key beside its own switch (#57)."""

from __future__ import annotations

from terrascope.core.layer import Layer, SidebarLine, legend_lines_with_key
from terrascope.core.ui import map as ui


class Rain(Layer):
    name = "rain"
    toggle_key = "j"
    switch_action = "rain.toggle"

    def legend_lines(self):
        return [SidebarLine(text="Rain", bold=True, choices=("on", "off"), action="rain.toggle"),
                SidebarLine(text="look", choices=("a", "b"), action="look")]


def _text(line):
    title, rest = ui._legend_header(line)
    return "".join(text for text, _colour, _attributes in title + rest)


def test_only_the_line_of_the_layers_own_switch_gets_the_key():
    switch, look = legend_lines_with_key(Rain())
    assert _text(switch) == "Rain J [ on  off ]"
    assert "J" not in _text(look)


def test_a_layer_without_a_key_or_a_switch_keeps_its_lines():
    layer = Rain()
    layer.toggle_key = ""
    assert legend_lines_with_key(layer) == layer.legend_lines()
    layer.toggle_key, layer.switch_action = "j", ""
    assert legend_lines_with_key(layer) == layer.legend_lines()
