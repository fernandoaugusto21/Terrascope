"""InfoValue: a value of the info box drawn in a colour of its own (TerrascopeRmsp#75)."""

from __future__ import annotations

import pytest

from terrascope.api import InfoValue, Layer
from terrascope.core.ui import dialogs

GREEN = "#34c759"


class Colors:
    def get_pair(self, color, background=None):
        return {GREEN: 7 << 8}[color]


class Reservoir(Layer):
    name = "reservoir"

    def info_rows(self):
        return [("VOLUME", "77%"), ("CHANGE", InfoValue("up 0.2 points in the day", GREEN)), ("RAIN", "3 mm")]


@pytest.fixture
def drawn(monkeypatch):
    """The texts written with their attributes, by draw_info_box alone (no terminal)."""
    calls = []
    monkeypatch.setattr(dialogs, "safe_addstr",
                        lambda window, y, x, text, attributes=0: calls.append((text.strip(), attributes)))
    monkeypatch.setattr(dialogs, "draw_box", lambda *args, **kwargs: None)
    return calls


def test_it_is_the_text_with_a_colour():
    value = InfoValue("0.2", GREEN)
    assert value == "0.2" and isinstance(value, str) and value.color == GREEN
    assert type(str(value)) is str


def test_only_that_value_has_the_colour_on_every_line_it_wraps_to(drawn):
    dialogs.draw_info_box(None, 0, 0, 12, 36, Reservoir(), colors=Colors())
    coloured = [text for text, attributes in drawn if attributes == 7 << 8]
    assert len(coloured) > 1 and " ".join(coloured) == "up 0.2 points in the day"
    assert ("77%", 0) in drawn and ("3 mm", 0) in drawn and ("CHANGE", 0) in drawn


def test_without_a_colour_manager_it_is_plain_text(drawn):
    dialogs.draw_info_box(None, 0, 0, 12, 60, Reservoir())
    assert ("up 0.2 points in the day", 0) in drawn
