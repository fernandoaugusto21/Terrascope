"""City selection helpers and rich forecast-panel formatting."""

from __future__ import annotations

import math
from datetime import date
from terrascope.core.i18n import N_, _, format_month_day, format_number, format_speed, format_temperature, speed_value
from terrascope.layers.weather.city_weather import describe_conditions, temperature_to_color
from terrascope.layers.weather.config import (
    CITY_CONFIG,
    CITY_LEVELS,
    FORECAST_COLD_C,
    FORECAST_HOT_C,
    FORECAST_MIN_COLUMN_WIDTH,
    FORECAST_TODAY_COLOR,
    FORECAST_WEEKEND_COLOR,
    WEATHER_ICONS,
    _CITY_TEXT,
)

def city_population_floor(zoom: float) -> int | None:
    """Smallest non-capital city population shown at this zoom (None = none yet)."""
    floor = None
    for min_zoom, population in CITY_LEVELS:
        if zoom >= min_zoom:
            floor = population
    return floor

def city_key(name: str, latitude: float, longitude: float) -> str:
    """Cache key of a city. Names alone are not unique (there are several
    Victorias), so the position is part of it."""
    return f"{name}|{latitude:.2f}|{longitude:.2f}"

def item_kind(item) -> str:
    """"quake", "radar" (a cloud / rain cell) or "city" for a selected item."""
    if isinstance(item, dict):
        if item.get("radar"):
            return "radar"
        if "magnitude" in item:
            return "quake"
    return "city"

# ---------------------------------------------------------------------------
# Weather icons and the forecast box (bottom row)
# ---------------------------------------------------------------------------
# A forecast line is a list of (text, "#rrggbb" or None, style) pieces, style
# being "", "bold" or "dim"; ui.draw_rich_box paints them.

FORECAST_ROWS = 9  # date, conditions (or parts of the day), range, chart, gap, precipitation, rain chart, wind, sun
RAIN_CHART_FULL_MM = 1.0  # an hour with this much rain or more fills a rain bar (less is drawn lower)
VERTICAL_DAY_SEPARATOR_ROWS = 2  # divider and one blank row
FORECAST_SEPARATOR = " │ "
SPARK_BLOCKS = "▁▂▃▄▅▆▇█"
NO_DATA = [("—", None, "dim")]

# (limit, colour): the first step whose limit is above the value.
PRECIP_STEPS = ((0.1, "#6b7785"), (1.0, "#6cb4ee"), (5.0, "#3f8cff"), (15.0, "#6a5cff"), (math.inf, "#c77dff"))
WIND_STEPS = ((20, "#6bcb77"), (40, "#ffd93d"), (60, "#ff9f43"), (math.inf, "#ff4d4d"))
UV_STEPS = ((3, "#6bcb77"), (6, "#ffd93d"), (8, "#ff9f43"), (11, "#ff4d4d"), (math.inf, "#c77dff"))
SUNRISE_COLOR = "#ffb347"
SUNSET_COLOR = "#c77dff"

def weather_category(code) -> str:
    """Icon category of an Open-Meteo weather code."""
    try:
        code = int(code)
    except (TypeError, ValueError):
        return "unknown"
    if code in (0, 1):
        return "clear"
    if code == 2:
        return "partly"
    if code == 3:
        return "cloud"
    if code in (45, 48):
        return "fog"
    if 51 <= code <= 57:
        return "drizzle"
    if 61 <= code <= 67 or 80 <= code <= 82:
        return "rain"
    if 71 <= code <= 77 or code in (85, 86):
        return "snow"
    if code >= 95:
        return "storm"
    return "unknown"

def weather_icon(code) -> tuple[str, str]:
    """(glyph, colour) of a weather code."""
    return WEATHER_ICONS.get(weather_category(code)) or WEATHER_ICONS["unknown"]

def forecast_temp_color(temperature: float) -> str:
    return temperature_to_color(temperature, FORECAST_COLD_C, FORECAST_HOT_C) or CITY_CONFIG["color"]

def _step_color(value: float, steps) -> str:
    for limit, color in steps:
        if value < limit:
            return color
    return steps[-1][1]

def _fit(pieces: list, width: int) -> list:
    """Cut a line to `width` cells and pad it with spaces up to it."""
    out = []
    used = 0
    for text, color, style in pieces:
        if used >= width:
            break
        text = text[: width - used]
        out.append((text, color, style))
        used += len(text)
    if used < width:
        out.append((" " * (width - used), None, ""))
    return out

WEEKDAY_ABBREVIATIONS = (N_("Mon"), N_("Tue"), N_("Wed"), N_("Thu"), N_("Fri"), N_("Sat"), N_("Sun"))

def _day_header(day: dict, today: bool) -> list:
    shown = _CITY_TEXT["unknown_date"]
    weekend = False
    try:
        parsed = date.fromisoformat(str(day.get("date")))
        shown = f"{_(WEEKDAY_ABBREVIATIONS[parsed.weekday()])} {format_month_day(parsed)}"
        weekend = parsed.weekday() >= 5
    except ValueError:
        pass
    if today:
        return [(_("TODAY "), FORECAST_TODAY_COLOR, "bold"), (shown, None, "bold")]
    return [(shown, FORECAST_WEEKEND_COLOR if weekend else None, "bold")]

def _day_conditions(day: dict) -> list:
    glyph, color = weather_icon(day.get("code"))
    return [(glyph + " ", color, "bold"), (describe_conditions(day.get("code"), day.get("summary")), color, "")]

def _temp_extremes(day: dict) -> list:
    """Compact daily low-to-high range, with colour showing each endpoint."""
    low, high = day.get("tmin"), day.get("tmax")
    if low is None or high is None:
        return [(_("N/A"), None, "dim")]
    cold, hot = forecast_temp_color(low), forecast_temp_color(high)
    return [
        ("▼ ", cold, ""), (format_temperature(low, unit=False), cold, "bold"),
        ("  →  ", None, "dim"),
        ("▲ ", hot, ""), (format_temperature(high, unit=False), hot, "bold"),
    ]

def _temp_sparkline(hours: list, width: int) -> list:
    """Full-width hourly temperature curve, scaled between the day's low/high."""
    temps = [row[1] for row in hours if row[1] is not None]
    if not temps:
        return NO_DATA
    width = max(1, width)
    low, high = min(temps), max(temps)
    out = []
    for position in range(width):
        sample = position * (len(temps) - 1) / max(1, width - 1)
        start = int(sample)
        end = min(start + 1, len(temps) - 1)
        fraction = sample - start
        temperature = temps[start] * (1 - fraction) + temps[end] * fraction
        level = round((temperature - low) / (high - low) * (len(SPARK_BLOCKS) - 1)) if high > low else 3
        out.append((SPARK_BLOCKS[level], forecast_temp_color(temperature), ""))
    return out

def _periods_row(periods, width: int) -> list | None:
    """The parts of the day (a provider's "periods": [{"name", "code", ...}], e.g.
    morning, afternoon, night) side by side, each as its icon and name, for a
    forecast with no hourly temperatures. As many parts as fit two cells each;
    the width is shared out to the last cell. None when there are no usable
    periods."""
    width = max(1, width)
    usable = [
        period for period in periods or []
        if isinstance(period, dict) and isinstance(period.get("name"), str) and period["name"].strip()
    ][: max(1, width // 2)]
    if not usable:
        return None
    base, extra = divmod(width, len(usable))
    out = []
    for index, period in enumerate(usable):
        slot = base + (index < extra)
        glyph, color = weather_icon(period.get("code"))
        # A space after the icon: terminals draw these icons two cells wide, so the
        # name would lose its first letter under it (as the other rows' "☂ ").
        name = period["name"].strip()[: max(0, slot - 3)]
        out += [(glyph + " ", color, "bold"), (name.ljust(slot - 2), color, "")]
    return _fit(out, width)

def _humidity_range(day: dict) -> str:
    """ "RH 50–100%" from a day's humidity_min / humidity_max, or "" without them."""
    low, high = day.get("humidity_min"), day.get("humidity_max")
    if low is None and high is None:
        return ""
    if low is None or high is None or round(low) == round(high):
        return f"{_('RH')} {round(high if low is None else low)}%"
    return f"{_('RH')} {round(low)}\u2013{round(high)}%"

def _precip_row(day: dict) -> list:
    """The day's rain in mm and its chance; without the mm (a source that gives
    none, such as INMET), the chance alone or the source's words for the rain
    ("rain_text", such as the CGE's rain potential), then the humidity range."""
    amount, chance = day.get("precip"), day.get("pop")
    if amount is None:
        words = str(day.get("rain_text") or "").strip()
        pieces = [("☂ ", None, "dim")]
        if chance is not None:
            pieces.append((f"{chance:.0f}%", None, ""))
        else:
            pieces.append((words, None, "") if words else (_("N/A"), None, "dim"))
        humidity = _humidity_range(day)
        if humidity:
            pieces.append((f"  {humidity}", None, "dim"))
        return pieces
    color = _step_color(amount, PRECIP_STEPS)
    if amount < PRECIP_STEPS[0][0]:
        pieces = [("☂ ", color, ""), (_("dry"), color, "dim")]
    else:
        pieces = [("☂ ", color, ""), (f"{format_number(amount, 1)}{_(' mm')}", color, "bold")]
    if chance is not None:
        pieces.append((f"  {chance:.0f}%", color, "dim"))
    return pieces

def _wind_row(day: dict) -> list:
    """The day's wind and gust; without a speed, the source's words for the wind
    ("wind_text", such as INMET's "Fracos SW-W")."""
    wind, gust = day.get("wind"), day.get("gust")
    if wind is None:
        words = str(day.get("wind_text") or "").strip()
        return [("≈ ", None, "dim"), (words, None, "") if words else (_("N/A"), None, "dim")]
    color = _step_color(gust if gust is not None else wind, WIND_STEPS)
    pieces = [("≈ ", color, ""), (format_speed(wind), color, "bold")]
    if gust is not None:
        # Same unit as the wind figure beside it (the unit is not repeated: the row
        # is cut at the 21-column minimum, see _fit).
        pieces.append((f"  {_('gust')} {speed_value(gust)}", color, "dim"))
    return pieces

def _sun_row(day: dict) -> list:
    pieces = []
    sunrise = str(day.get("sunrise") or "")[11:16]
    sunset = str(day.get("sunset") or "")[11:16]
    if sunrise:
        pieces += [("↑", SUNRISE_COLOR, ""), (sunrise, None, "")]
    if sunset:
        pieces += [(" " if pieces else "", None, ""), ("↓", SUNSET_COLOR, ""), (sunset, None, "")]
    uv = day.get("uv")
    if uv is not None:
        pieces += [(_("  UV "), None, "dim"), (f"{uv:.0f}", _step_color(uv, UV_STEPS), "bold")]
    return pieces or NO_DATA

def _rain_chart(hours: list, width: int) -> list:
    """Full-width hourly rain bars (TerrascopeRmsp#53): the rain in mm (the sixth
    item of an hour row), coloured by amount; the rain chance (%) in dim bars when
    no hour has mm."""
    amounts = [row[5] if len(row) > 5 else None for row in hours]
    chances = [row[3] for row in hours]
    if any(isinstance(value, (int, float)) for value in amounts):
        values, top, by_amount = amounts, max(RAIN_CHART_FULL_MM, *(v for v in amounts if v is not None)), True
    elif any(isinstance(value, (int, float)) for value in chances):
        values, top, by_amount = chances, 100.0, False
    else:
        return NO_DATA
    width = max(1, width)
    out = []
    for position in range(width):
        value = values[min(len(values) - 1, position * len(values) // width)]
        if not isinstance(value, (int, float)) or value <= 0:
            out.append((" ", None, ""))
            continue
        level = min(len(SPARK_BLOCKS) - 1, max(0, round(value / top * (len(SPARK_BLOCKS) - 1))))
        if by_amount:
            out.append((SPARK_BLOCKS[level], _step_color(value, PRECIP_STEPS), ""))
        else:
            out.append((SPARK_BLOCKS[level], PRECIP_STEPS[1][1], "dim"))
    return out

def _conditions_row(day: dict, hours: list, cell: int) -> list:
    """The day's conditions; the parts of the day instead when the chart below
    already shows the hourly temperatures (a city's source and the global model
    merged, TerrascopeRmsp#53), so the parts are not lost."""
    if any(row[1] is not None for row in hours):
        periods = _periods_row(day.get("periods"), cell)
        if periods is not None:
            return periods
    return _day_conditions(day)

def _chart_row(day: dict, hours: list, cell: int) -> list:
    """The hourly temperature chart; the parts of the day when the provider has
    no hourly temperatures but has periods."""
    if not any(row[1] is not None for row in hours):
        periods = _periods_row(day.get("periods"), cell)
        if periods is not None:
            return periods
    return _temp_sparkline(hours, cell)

def _day_rows(day: dict, today: bool, cell: int) -> list[list]:
    """Eight compact, scannable rows for one forecast day."""
    hours = [row for row in day.get("hours") or [] if isinstance(row, list) and len(row) >= 5]
    return [
        _day_header(day, today),
        _conditions_row(day, hours, cell),
        _temp_extremes(day),
        _chart_row(day, hours, cell),
        [],                          # sets the rain group apart from the temperature group (#91)
        _precip_row(day),            # the rain chart's title, as the range titles the temperatures (#89)
        _rain_chart(hours, cell),
        _wind_row(day),
        _sun_row(day),
    ]

def forecast_lines(days: list[dict], width: int) -> list[list]:
    """The forecast box: one column per day (as many as fit `width`), the same
    rows in every column, thin separators between them."""
    gap = len(FORECAST_SEPARATOR)
    count = max(1, min(len(days), (width + gap) // (FORECAST_MIN_COLUMN_WIDTH + gap)))
    days = days[:count]
    available = max(count, width - gap * (count - 1))
    base, remainder = divmod(available, count)
    cells = [base + (index < remainder) for index in range(count)]
    columns = [_day_rows(day, index == 0, cells[index]) for index, day in enumerate(days)]
    lines = []
    for row in range(FORECAST_ROWS):
        line: list = []
        for index, column in enumerate(columns):
            if index:
                line.append((FORECAST_SEPARATOR, None, "dim"))
            line.extend(_fit(column[row], cells[index]))
        lines.append(line)
    return lines

def forecast_vertical_lines(
    days: list[dict], width: int, height: int, scroll: int = 0
) -> list[list]:
    """Stack compact day forecasts, then return the visible slice."""
    if not days or height <= 0:
        return []
    lines = []
    for index, day in enumerate(days):
        lines.extend(_day_rows(day, index == 0, width))
        if index < len(days) - 1:
            separator = [("─" * width, None, "dim")]
            lines.extend((separator, []))
    start = max(0, min(scroll, max(0, len(lines) - height)))
    return lines[start : start + height]

def forecast_placeholder() -> list[list]:
    """What the forecast box shows while no city is selected: how to use it and
    a key to the icons, colours and glyphs."""
    icons: list = [(_("ICONS  "), None, "dim")]
    for name, label in (
        ("clear", _("clear")), ("partly", _("partly cloudy")), ("cloud", _("cloudy")), ("fog", _("fog")),
        ("drizzle", _("drizzle")), ("rain", _("rain")), ("snow", _("snow")), ("storm", _("thunder")),
    ):
        glyph, color = WEATHER_ICONS.get(name) or WEATHER_ICONS["unknown"]
        icons += [(glyph + " ", color, "bold"), (label + "   ", None, "")]
    cold, hot = int(FORECAST_COLD_C), int(FORECAST_HOT_C)
    scale: list = [(_("TEMP   "), None, "dim"), (f"{format_temperature(cold, unit=False)} ", None, "dim")]
    for degrees in range(cold, hot + 1, 5):
        scale.append(("██", forecast_temp_color(degrees), ""))
    scale.append((f" {format_temperature(hot)}", None, "dim"))
    key: list = [
        (_("READ   "), None, "dim"), ("▼ → ▲", forecast_temp_color(20), "bold"),
        (_(" daily low to high · chart shows the hourly temperature or the parts of the day"), None, "dim"),
        ("   ▂▅█", PRECIP_STEPS[2][1], ""), (_(" hourly rain"), None, "dim"),
    ]
    return [
        [(_("CLICK A CITY NAME"), None, "bold")],
        [(_("its icon and temperature appear on the map, its forecast fills this box."), None, "dim")],
        [],
        icons,
        scale,
        [],
        key,
    ]

def _icon_piece(name: str, label: str) -> tuple[str, str, str]:
    """A conditions icon and its label, bold in the icon's colour."""
    glyph, color = WEATHER_ICONS[name]
    return (f"{glyph} {label}", color, "bold")

def _key_row(label: str, label_width: int, value: list) -> list:
    """A key line: its label in a column `label_width` cells wide, then the value.
    Every label of a key shares that column, so the values start in one column."""
    return [(label.ljust(label_width), None, "dim")] + value

def forecast_vertical_placeholder(width: int, height: int) -> list[list]:
    """Compact legend for the narrow forecast sidebar; keep every line readable.
    The labels of the key (TEMP, RANGE, CHART) share one column that is one cell
    wider than the longest of them in the current language, so no label runs into
    its value. Each icon line is at most 27 cells in Portuguese, so it fits the
    default 28-cell sidebar without cutting a label."""
    dot = (" · ", None, "dim")
    label_width = max(len(_("TEMP")), len(_("RANGE")), len(_("CHART"))) + 1
    temperatures = [("█", forecast_temp_color(value), "") for value in range(-10, 31, 10)]
    lines = [
        [(_("CLICK A CITY NAME"), None, "bold")],
        [(_("to show its forecast here."), None, "dim")],
        [],
        [(_("ICONS"), None, "dim")],
        [_icon_piece("clear", _("clear")), dot, _icon_piece("partly", _("partly"))],
        [_icon_piece("cloud", _("cloud")), dot, _icon_piece("fog", _("fog"))],
        [_icon_piece("rain", _("rain")), dot, _icon_piece("snow", _("snow")), dot, _icon_piece("storm", _("storm"))],
        _key_row(_("TEMP"), label_width, [(_("COLD "), None, "dim")] + temperatures + [(_(" HOT"), None, "dim")]),
        _key_row(_("RANGE"), label_width, [(_("▼ low → ▲ high"), forecast_temp_color(20), "bold")]),
        _key_row(_("CHART"), label_width, [(_("hourly temperature"), forecast_temp_color(25), "")]),
        _key_row("", label_width, [("▂▅█ ", PRECIP_STEPS[2][1], ""), (_("hourly rain"), None, "dim")]),
    ]
    return [_fit(line, width) for line in lines[:height]]
