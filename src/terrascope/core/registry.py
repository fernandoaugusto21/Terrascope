# registry.py — THE FIXED LIST OF LAYERS
# Responsible for: ALL_LAYER_CLASSES, the list of layer classes the app starts
# with, and build_layers(), which instantiates them in that order and checks
# that no two layers of one tab share a key.
# Edit this file to: add or remove a layer class from the app entirely. To
# add a brand new layer, write its file under terrascope/layers/ first, then list
# its class here. The order of the list is the draw order (first = underneath).
# Not here: which layers are *enabled* at launch (each layer's own `enabled`
# default in its file / --disable-layer in cli.py; see tabs.py for which
# layers a tab switches on).

from __future__ import annotations

from terrascope.core import plugins
from terrascope.core.layer import Layer
from terrascope.layers.basemap import BaseMapLayer
from terrascope.layers.daynight import DayNightLayer
from terrascope.layers.flights import FlightsLayer
from terrascope.layers.weather import WeatherLayer

ALL_LAYER_CLASSES: tuple[type[Layer], ...] = (
    BaseMapLayer,
    DayNightLayer,
    FlightsLayer,
    WeatherLayer,
)

# Layers from installed packages (entry point group "terrascope.layers") come
# after the built-in ones, so they are drawn on top of them. See plugins.py.

def plugin_layer_classes() -> list[tuple[type[Layer], str]]:
    """Plugin layer classes that can be added, as (class, origin). A plugin is
    skipped when its `name` is already used by a built-in layer or by an
    earlier plugin, so --disable-layer and the tab lists stay unambiguous. A
    class whose toggle key is not one character is skipped here as well;
    build_layers() checks the keys of each instance."""
    taken = {layer_class.name for layer_class in ALL_LAYER_CLASSES}
    accepted: list[tuple[type[Layer], str]] = []
    for layer_class, origin in plugins.load_layer_classes():
        if layer_class.name in taken:
            plugins.warn(
                "ignoring layer plugin %s (%s): name %r is already used",
                layer_class.__name__, origin, layer_class.name,
            )
            continue
        problem = plugins.toggle_key_problem(layer_class.toggle_key)
        if problem is not None:
            plugins.warn("ignoring layer plugin %s (%s): %s", layer_class.__name__, origin, problem)
            continue
        taken.add(layer_class.name)
        accepted.append((layer_class, origin))
    return plugins.order_layer_classes(accepted)

def check_toggle_keys(layers: list[Layer]) -> plugins.KeyOwners:
    """Who has each key on each tab. Two built-in layers with one key on the same
    tab are a programming error: stop."""
    owners = plugins.KeyOwners()
    for layer in layers:
        clash = owners.clash(layer)
        if clash is not None and clash[1] is not None:
            key, other, tab = clash
            raise ValueError(f"Layers '{other}' and '{layer.name}' both use key '{key}' on the '{tab}' tab")
        owners.add(layer)
    return owners

def build_layers() -> list[Layer]:
    """One instance of each layer in ALL_LAYER_CLASSES, in order, then one of
    each usable plugin layer. A built-in layer that fails still raises. A plugin
    layer is skipped with a log line when its constructor fails or its toggle key
    is not one visible character. When its key is taken on one of its tabs, by the
    app or by a layer accepted before it, it stays and loses the key, with a log
    line: the legend can still switch it."""
    layers: list[Layer] = []
    for layer_class in ALL_LAYER_CLASSES:
        layer = layer_class()
        layer.origin = plugins.BUILTIN_ORIGIN
        layers.append(layer)
    owners = check_toggle_keys(layers)

    for layer_class, origin in plugin_layer_classes():
        try:
            layer = layer_class()
        except Exception as error:
            plugins.warn(
                "ignoring layer plugin %s (%s): could not start it: %s",
                layer_class.__name__, origin, error,
            )
            continue
        problem = plugins.toggle_key_problem(layer.toggle_key)
        if problem is not None:
            plugins.warn("ignoring layer plugin %s (%s): %s", layer_class.__name__, origin, problem)
            continue
        clash = owners.clash(layer)
        if clash is not None:
            # One of extra_keys stays with the layer drawn first, which reads the key press first.
            plugins.warn("layer %r (%s) loses a key: %s", layer.name, origin, plugins.clash_text(clash))
            if clash[0] == str(layer.toggle_key).lower():
                layer.toggle_key = ""
        owners.add(layer)
        layer.origin = origin
        layers.append(layer)
    return layers
