"""A layer's state: enabled (the tab), shown (the user's own switch), drawn (the last render)."""

from __future__ import annotations

from terrascope.core.layer import Layer, LayerRender, Marker


class _Points(Layer):
    name = "state_demo"
    toggle_key = "j"

    def __init__(self, markers=1) -> None:
        super().__init__()
        self.count = markers
        self.reloads = 0

    def reload(self) -> None:
        self.reloads += 1

    def build(self, view) -> LayerRender:
        return LayerRender(None, "#000000", markers=[Marker(0, 0, "#ff0000")] * self.count)


class _Switched(_Points):
    switch_action = "state_demo.toggle"


def test_a_layer_without_its_own_switch_leaves_the_tab_with_its_key():
    layer = _Points()
    assert layer.is_on() and layer.handle_key(ord("J"))
    assert (layer.enabled, layer.shown, layer.is_on()) == (False, True, False)


def test_a_layer_with_its_own_switch_stays_on_the_tab_and_hides():
    layer = _Switched()
    layer.selected = object()
    assert layer.handle_key(ord("j"))
    assert (layer.enabled, layer.shown, layer.is_on(), layer.selected) == (True, False, False, None)
    assert layer.render(None).markers == [] and layer.drawn is False and layer.last_markers == []
    layer.press_legend("other.toggle")
    assert layer.shown is False
    layer.press_legend("state_demo.toggle")
    assert layer.shown is True and len(layer.render(None).markers) == 1 and layer.drawn is True


def test_drawn_says_whether_the_last_render_drew_anything():
    layer = _Points(markers=0)
    assert layer.drawn is False
    layer.render(None)
    assert layer.drawn is False
    layer.count = 2
    layer.render(None)
    assert layer.drawn is True


def test_a_layer_switched_off_by_the_user_does_not_refresh(monkeypatch):
    from terrascope.core import layer as layer_module

    monkeypatch.setattr(layer_module, "FETCH_NEW_DATA_FROM_API", True)
    started = []
    layer = _Switched()
    monkeypatch.setattr(layer, "is_due", lambda: True)
    monkeypatch.setattr(layer, "refresh_async", lambda: started.append(True))
    layer.tick()
    layer.toggle_shown()
    layer.tick()
    assert started == [True]


def test_a_subclass_that_skips_the_base_init_is_still_on():
    class Bare(_Points):
        def __init__(self) -> None:  # an older plugin: no super().__init__()
            self.count = 1

    layer = Bare()
    assert layer.is_on()
