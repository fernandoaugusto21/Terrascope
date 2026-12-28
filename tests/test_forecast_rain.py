"""The forecast box's hourly rain chart, and the parts of the day kept when the hours come from
another provider (TerrascopeRmsp#53)."""

from __future__ import annotations

from terrascope.layers.weather.forecast import (
    FORECAST_ROWS,
    PRECIP_STEPS,
    SPARK_BLOCKS,
    _rain_chart,
    _step_color,
    forecast_lines,
    weather_icon,
)

PERIODS = [{"name": "Morning", "code": 0}, {"name": "Afternoon", "code": 95}, {"name": "Night", "code": 61}]


def _hours(mm=None, pop=None):
    rows = []
    for hour in range(24):
        row = [hour, 20.0 + hour % 6, 3, None if pop is None else pop[hour], 5.0]
        if mm is not None:
            row.append(mm[hour])
        rows.append(row)
    return rows


def _day(**extra):
    day = {"date": "2026-11-21", "code": 3, "tmin": 18.0, "tmax": 29.0, "precip": 2.5, "pop": 90,
           "wind": 10.0, "gust": 30.0, "sunrise": None, "sunset": None, "uv": 9.0, "hours": []}
    day.update(extra)
    return day


def _text(line):
    return "".join(piece[0] for piece in line)


def test_the_rain_chart_is_the_seventh_row_and_follows_the_rain_in_mm():
    mm = [0.0] * 24
    mm[2], mm[3] = 1.8, 0.4
    lines = forecast_lines([_day(hours=_hours(mm=mm, pop=[50] * 24))], 24)
    assert len(lines) == FORECAST_ROWS == 9
    rain = lines[6]
    assert _text(rain)[0] == " " and _text(rain)[2] == SPARK_BLOCKS[-1]   # dry hour blank, the wettest full
    assert rain[2][1] == _step_color(1.8, PRECIP_STEPS) and rain[3][1] == _step_color(0.4, PRECIP_STEPS)


def test_light_rain_is_not_drawn_as_a_full_bar():
    chart = _rain_chart(_hours(mm=[0.2] * 24), 24)
    assert {piece[0] for piece in chart} == {SPARK_BLOCKS[1]}   # 0.2 of the 1 mm full bar


def test_without_mm_the_chart_shows_the_rain_chance_dim():
    chart = _rain_chart(_hours(pop=[0] * 12 + [100] * 12), 24)
    assert _text(chart)[:12] == " " * 12 and _text(chart)[12:] == SPARK_BLOCKS[-1] * 12
    assert chart[12][2] == "dim"


def test_without_hours_the_rain_chart_says_no_data():
    assert _text(forecast_lines([_day()], 24)[6]).strip() == "—"


def test_the_rain_in_mm_titles_the_rain_chart():
    """The rain row sits right above the rain chart, as the range sits above the
    temperature chart (#89)."""
    lines = forecast_lines([_day(hours=_hours(mm=[0.5] * 24))], 24)
    assert "2.5 mm" in _text(lines[5]) and "90%" in _text(lines[5])
    assert _text(lines[4]).strip() == ""                     # the gap between the two groups (#91)
    assert set(_text(lines[6])) <= set(SPARK_BLOCKS) | {" "}
    assert "▼" in _text(lines[2]) and "▲" in _text(lines[2])


def test_with_hours_the_parts_of_the_day_take_the_conditions_row():
    lines = forecast_lines([_day(periods=PERIODS, hours=_hours(mm=[0.0] * 24))], 30)
    assert "Morn" in _text(lines[1]) and weather_icon(95)[0] in _text(lines[1])
    assert "Morn" not in _text(lines[3])                      # the chart keeps the temperatures
    plain = forecast_lines([_day(hours=_hours(mm=[0.0] * 24))], 30)
    assert "Morn" not in _text(plain[1])                      # no periods: the conditions as before
