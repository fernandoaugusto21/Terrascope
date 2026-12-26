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
              words for the conditions)}, or None when the provider has no
              current conditions.
    forecast: per-day dicts, today first, as parse_forecast() returns them
              ("date", "code", "tmax", "tmin", "precip", "pop", "wind", "gust",
              "sunrise", "sunset", "uv", "hours"); any of them may be None, and
              a day may add "summary" and "periods" ([{"name", "code"}, ...],
              the parts of the day, each drawn as the icon of its WMO code and
              its name in place of the hourly chart when the day has no hourly
              temperatures; other keys, such as the provider's own words in
              "summary", are kept but not drawn). [] when the provider has no forecast.
    current_source / forecast_source: the name shown for each part.
    errors: set by fetch_reading(), the failures of the providers asked (a
            partial reading with errors is retried soon, not at the full interval).
    """
    current: dict | None = None
    forecast: list[dict] = field(default_factory=list)
    current_source: str = ""
    forecast_source: str = ""
    errors: list[str] = field(default_factory=list)

class WeatherProvider:
    """A source of weather for some places. Subclasses set `name` and `priority`
    and implement covers() and fetch(). Both run in a background thread.
    fetch() raises WeatherFetchError when the source fails; a reading with only
    one of the two parts is fine (the next covering provider fills the other)."""

    name = ""
    priority = 0  # higher is asked first; the built-in Open-Meteo is the last resort

    def covers(self, latitude: float, longitude: float) -> bool:
        return False

    def fetch(self, latitude: float, longitude: float) -> WeatherReading:
        raise NotImplementedError
