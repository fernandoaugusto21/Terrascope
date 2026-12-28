# weather_types.py — THE WEATHER TYPES PLUGINS SHARE WITH THE CORE
# Responsible for: WeatherReading (what a provider knows about one place),
# WeatherProvider (the base class of a weather source) and WeatherFetchError.
# They live here, outside terrascope.layers.weather, because importing that
# package loads the weather layer and the UI; a plugin's provider module must be
# importable while the core is still loading the plugins (TerrascopeRmsp#10).
# terrascope.layers.weather.providers and .city_weather re-export them.
# Not here: the built-in Open-Meteo provider and fetch_reading() (providers.py).

from __future__ import annotations

from dataclasses import dataclass, field


class WeatherFetchError(Exception):
    """A weather source failed: no answer, an HTTP error or an answer it could not read."""


@dataclass
class WeatherReading:
    """What a provider knows about one place.

    current: {"temperature" (°C), "windspeed" (km/h), "winddirection" (degrees),
              "weathercode" (WMO), "time", optional "summary" (the source's own
              words for the conditions), and the optional observation fields
              "gust" (km/h), "humidity" (%), "pressure" (hPa), "feels_like" (°C)
              and "rain_mm" (rain so far, as the source counts it)}, or None when
              the provider has no current conditions.
    forecast: per-day dicts, today first, as parse_forecast() returns them
              ("date", "code", "tmax", "tmin", "precip", "pop", "wind", "gust",
              "sunrise", "sunset", "uv", "hours"); any of them may be None, and
              a day may add "summary", "humidity_min" / "humidity_max" (%),
              "wind_text" (the source's words for the wind), "rain_text" (its
              words for the rain, such as a rain potential), "trend" (of the
              temperature) and "periods" ([{"name", "code"}, ...],
              the parts of the day, each drawn as the icon of its WMO code and
              its name in place of the hourly chart when the day has no hourly
              temperatures; other keys, such as the provider's own words in
              "summary", are kept but not drawn). An hour row of "hours" is
              [hour, temperature, weathercode, rain chance %, wind km/h] and may
              add the rain in mm as a sixth item. [] when the provider has no forecast.
    current_source / forecast_source: the name shown for each part.
    current_by: set by fetch_reading(), the provider of each field of `current`
            that came from another provider than current_source.
    contributors: set by fetch_reading(), every provider that filled some field,
            in the order asked (the credits name them all).
    errors: set by fetch_reading(), the failures of the providers asked (a
            partial reading with errors is retried soon, not at the full interval).
    """
    current: dict | None = None
    forecast: list[dict] = field(default_factory=list)
    current_source: str = ""
    forecast_source: str = ""
    errors: list[str] = field(default_factory=list)
    current_by: dict[str, str] = field(default_factory=dict)
    contributors: list[str] = field(default_factory=list)

class WeatherProvider:
    """A source of weather for some places. Subclasses set `name` and `priority`
    and implement covers() and fetch(). Both run in a background thread.
    fetch() raises WeatherFetchError when the source fails; a reading with only
    one of the two parts is fine (the next covering provider fills the other),
    and so is a part with fields missing: fetch_reading() fills each missing field
    from the next covering provider. `supersedes` names providers not to ask for
    the places this one covers once it answered (a city's own source over the
    national one, which stays its fallback when it fails)."""

    name = ""
    priority = 0  # higher is asked first; the built-in Open-Meteo is the last resort
    supersedes: tuple[str, ...] = ()

    def covers(self, latitude: float, longitude: float) -> bool:
        return False

    def fetch(self, latitude: float, longitude: float) -> WeatherReading:
        raise NotImplementedError
