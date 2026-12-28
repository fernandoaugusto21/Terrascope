"""Weather panel text: gust units (forecast.py) and the radar age caption that
must fit the slider caption (weather/layer.py)."""

from __future__ import annotations

import time

import pytest

from terrascope.core import config, i18n
from terrascope.core.ui.constants import SLIDER_CAPTION_WIDTH
from terrascope.layers.weather.forecast import (
    _precip_row,
    _wind_row,
    forecast_placeholder,
    forecast_vertical_placeholder,
)
from terrascope.layers.weather.layer import WeatherLayer


@pytest.fixture
def language(monkeypatch):
    """Switch language and units for one test, then restore them."""
    saved_app = dict(config.CFG["app"])
    monkeypatch.setattr(i18n.locale, "getlocale", lambda *args: (None, None))

    def use(lang: str, units: str = "auto") -> None:
        i18n.activate(lang)
        config.set_path("app.units", units, create=True)

    yield use
    config.CFG["app"].clear()
    config.CFG["app"].update(saved_app)
    i18n.activate("en")


def _text(pieces) -> str:
    return "".join(text for text, _color, _style in pieces)


# --- item 5: the gust figure follows the units shown beside it ----------------------

def test_metric_gust_row_keeps_english_text(language):
    language("en", "metric")
    row = _text(_wind_row({"wind": 10.0, "gust": 20.0}))
    assert row == "≈ 10 km/h  gust 20"


def test_imperial_gust_is_in_mph_like_the_wind(language):
    language("en", "imperial")
    row = _text(_wind_row({"wind": 10.0, "gust": 20.0}))
    assert row.startswith("≈ 6 mph")
    assert "gust 12" in row  # 20 km/h is about 12 mph, not a raw 20 next to mph
    assert "gust 20" not in row


def test_gust_row_fits_the_minimum_column(language):
    """The row is cut at 21 columns (forecast._fit): the unit must not be repeated."""
    language("en", "metric")
    assert len(_text(_wind_row({"wind": 10.0, "gust": 20.0}))) <= 21
    language("pt_BR", "imperial")
    assert len(_text(_wind_row({"wind": 45.0, "gust": 80.0}))) <= 21


# --- N3: the dry-day caption is translated like the rest of the forecast ----------

def test_dry_day_caption_is_translated(language):
    language("en")
    assert _text(_precip_row({"precip": 0.0, "pop": 10.0})) == "☂ dry  10%"
    language("pt_BR")
    row = _text(_precip_row({"precip": 0.0, "pop": 10.0}))
    assert row == "☂ sem chuva  10%"
    assert len(row) <= 21


# --- #80: a day without mm or km/h shows what its source gives -------------------

def test_a_day_without_amounts_shows_the_chance_humidity_and_wind_words(language):
    language("en")
    assert _text(_precip_row({"precip": None, "pop": 40.0, "humidity_min": 50, "humidity_max": 100})) == "☂ 40%  RH 50\u2013100%"
    assert _text(_precip_row({"precip": None, "pop": None, "humidity_min": 70, "humidity_max": 70})) == "☂ N/A  RH 70%"
    assert _text(_precip_row({"precip": None, "pop": None})) == "☂ N/A"
    row = _text(_precip_row({"precip": None, "pop": None, "rain_text": "Moderado", "humidity_min": 45, "humidity_max": 95}))
    assert row == "☂ Moderado  RH 45\u201395%" and len(row) <= 21
    assert _text(_wind_row({"wind": None, "wind_text": "Fracos SW-W"})) == "≈ Fracos SW-W"
    assert _text(_wind_row({"wind": None})) == "≈ N/A"
    language("pt_BR")
    row = _text(_precip_row({"precip": None, "pop": None, "humidity_min": 50, "humidity_max": 100}))
    assert row == "☂ N/D  UR 50\u2013100%" and len(row) <= 21


# --- item 6: the radar age caption fits the slider caption -------------------------

def _age(seconds: int) -> str:
    return WeatherLayer._radar_age_caption(int(time.time()) - seconds)


def test_english_age_captions_are_unchanged(language):
    language("en")
    assert _age(5 * 60) == "5m AGO"
    assert _age(23 * 3600 + 59 * 60 + 30) == "23h59m AGO"
    assert _age(3 * 86400 + 60) == "3d AGO"


def test_portuguese_age_caption_fits_the_slider_caption(language):
    language("pt_BR")
    longest = _age(23 * 3600 + 59 * 60 + 30)
    assert longest == "há 23h59m"
    assert len(longest) <= SLIDER_CAPTION_WIDTH
    assert len(_age(3 * 86400 + 60)) <= SLIDER_CAPTION_WIDTH


# --- the condition icon legend goes through gettext -------------------------------
# Both legends: the wide key (no city selected) and the narrow sidebar key.
# Icon lines are checked by their exact text, so a cut label fails the test.

def _line_texts(lines) -> list[str]:
    return ["".join(text for text, _color, _style in line).rstrip() for line in lines]


def _cells(line) -> int:
    return sum(len(text) for text, _color, _style in line)


def test_wide_icon_legend_is_english_by_default(language):
    language("en")
    icons = _line_texts(forecast_placeholder())[3]
    assert icons == "ICONS  ☀ clear   ◑ partly cloudy   ☁ cloudy   ≋ fog   ☂ drizzle   ☂ rain   ❄ snow   ↯ thunder"


def test_wide_icon_legend_is_portuguese_and_no_wider_than_english(language):
    language("en")
    english = forecast_placeholder()[3]
    language("pt_BR")
    portuguese = forecast_placeholder()[3]
    assert _line_texts([portuguese]) == [
        "ÍCONES  ☀ limpo   ◑ parcial   ☁ nublado   ≋ névoa   ☂ garoa   ☂ chuva   ❄ neve   ↯ trovão"
    ]
    assert _cells(portuguese) <= _cells(english)


def test_sidebar_icon_legend_is_english_by_default(language):
    language("en")
    lines = _line_texts(forecast_vertical_placeholder(28, 30))
    assert lines[4:7] == ["☀ clear · ◑ partly", "☁ cloud · ≋ fog", "☂ rain · ❄ snow · ↯ storm"]


def test_sidebar_icon_legend_is_portuguese_and_fits_the_default_sidebar(language):
    """The default sidebar shows 28 cells of text (PANEL_WIDTH 32 less the border)."""
    language("pt_BR")
    lines = _line_texts(forecast_vertical_placeholder(28, 30))
    assert lines[4:7] == ["☀ limpo · ◑ parcial", "☁ nublado · ≋ névoa", "☂ chuva · ❄ neve · ↯ trovão"]
    assert all(len(line) <= 28 for line in lines)


@pytest.mark.parametrize("width", [28, 40])
@pytest.mark.parametrize("lang, labels", [("en", ("TEMP", "RANGE", "CHART")), ("pt_BR", ("TEMP.", "FAIXA", "GRÁFICO"))])
def test_sidebar_key_values_start_in_one_column(language, lang, labels, width):
    """Each key label is followed by a space, and every value starts after the
    same label column, so no label runs into its value."""
    language(lang)
    lines = _line_texts(forecast_vertical_placeholder(width, 30))
    label_width = max(len(label) for label in labels) + 1
    for line, label in zip(lines[7:10], labels):
        assert line[:label_width].rstrip() == label
        assert line[label_width - 1] == " "
        assert line[label_width] != " "


def test_sidebar_key_is_not_cut_in_portuguese_at_the_default_width(language):
    """The temperature bar and both value rows fit the default 28-cell sidebar."""
    language("pt_BR")
    lines = _line_texts(forecast_vertical_placeholder(28, 30))
    assert lines[7] == "TEMP.   FRIO █████ QUENTE"
    assert lines[8] == "FAIXA   ▼ mín → ▲ máx"
    assert lines[9] == "GRÁFICO temperatura por hora"
