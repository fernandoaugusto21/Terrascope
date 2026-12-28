# providers.py — WHO ANSWERS FOR THE WEATHER OF A PLACE
# Responsible for: the built-in Open-Meteo
# provider, the providers that plugins register ("terrascope.weather_providers"
# entry points) and fetch_reading(), which asks them in order for one place.
# A provider says which places it covers and returns what it has: the current
# conditions, the forecast, or both, each with the fields it knows. Every
# covering provider is asked, in priority order, and each field comes from the
# first one that has it (TerrascopeRmsp#53): a city's source gives its own words
# and parts of the day, the global model fills the hours, rain, wind and UV.
# Open-Meteo covers every place and comes last.
# Not here: the per-city cache (city_weather.py) or the drawing (forecast.py).

from __future__ import annotations

import numbers
import threading

from terrascope.core.weather_types import WeatherFetchError, WeatherProvider, WeatherReading  # noqa: F401 (re-exported)

PROVIDER_GROUP = "terrascope.weather_providers"

class OpenMeteoProvider(WeatherProvider):
    """The global model, for every place: current conditions and forecast."""

    name = "Open-Meteo"
    priority = -1000

    def covers(self, latitude: float, longitude: float) -> bool:
        return True

    def fetch(self, latitude: float, longitude: float) -> WeatherReading:
        from terrascope.layers.weather.city_weather import fetch_weather_snapshot, parse_forecast

        snapshot = fetch_weather_snapshot(latitude, longitude)
        return WeatherReading(
            current=snapshot["current"],
            forecast=parse_forecast(snapshot["daily"], snapshot["hourly"]) if snapshot["daily"] else [],
            current_source=self.name,
            forecast_source=self.name,
        )

_PLUGIN_PROVIDERS: list[WeatherProvider] | None = None
_PLUGIN_LOCK = threading.Lock()

def _load_plugin_providers() -> list[WeatherProvider]:
    """The providers of the "terrascope.weather_providers" entry points. Each entry
    point is a callable returning an iterable of WeatherProvider instances. A
    broken one is skipped with a warning, as for layers and tabs."""
    from terrascope.core.plugins import discover, origin_of, warn

    loaded: list[WeatherProvider] = []
    for entry_point in discover(PROVIDER_GROUP):
        origin = origin_of(entry_point)
        try:
            made = list(entry_point.load()())
            for provider in made:
                if not isinstance(provider, WeatherProvider):
                    raise TypeError(f"{provider!r} is not a WeatherProvider")
                if isinstance(provider.priority, bool) or not isinstance(provider.priority, numbers.Real):
                    raise TypeError(f"{provider.name or provider!r}: priority must be a number")
        except Exception as error:
            warn("ignoring weather provider plugin %s (%s): %s", entry_point.name, origin, error)
            continue
        loaded.extend(made)
    return loaded

def plugin_providers() -> list[WeatherProvider]:
    """The plugin providers, highest priority first, loaded and sorted once (on
    the first weather fetch)."""
    global _PLUGIN_PROVIDERS
    if _PLUGIN_PROVIDERS is None:
        with _PLUGIN_LOCK:
            if _PLUGIN_PROVIDERS is None:
                _PLUGIN_PROVIDERS = sorted(_load_plugin_providers(), key=lambda provider: -provider.priority)
    return _PLUGIN_PROVIDERS

_FALLBACK = OpenMeteoProvider()

def providers() -> list[WeatherProvider]:
    """Every provider in the order they are asked: highest priority first, then
    the built-in Open-Meteo."""
    return [*plugin_providers(), _FALLBACK]

def _filled(value) -> bool:
    return value is not None and value != "" and value != [] and value != {}

def _fill(target: dict, source: dict) -> list[str]:
    """Copy into `target` the fields of `source` that `target` lacks; the names copied."""
    copied = [name for name, value in source.items() if _filled(value) and not _filled(target.get(name))]
    for name in copied:
        target[name] = source[name]
    return copied

def _merge_current(reading: WeatherReading, current: dict | None, name: str) -> bool:
    """Take a provider's current conditions into `reading`. The first answer with a
    temperature is the base, a measurement as a whole (its source is current_source);
    later answers only fill the fields it lacks, each recorded in current_by. An
    answer without a temperature waits as a base until one with it comes."""
    if not current:
        return False
    if reading.current is None or (not _filled(reading.current.get("temperature"))
                                   and _filled(current.get("temperature"))):
        earlier, earlier_source = reading.current, reading.current_source
        reading.current = dict(current)
        reading.current_source = name
        reading.current_by = {}
        if earlier:   # a base without a temperature becomes a filler
            for field_name in _fill(reading.current, earlier):
                reading.current_by[field_name] = earlier_source
        return True
    copied = _fill(reading.current, current)
    for field_name in copied:
        reading.current_by[field_name] = name
    return bool(copied)

def _merge_forecast(reading: WeatherReading, forecast: list[dict], name: str) -> bool:
    """Take a provider's forecast days into `reading`: a day already there gets the
    fields it lacks, a new date is added; the days stay in date order."""
    days = [day for day in forecast or [] if isinstance(day, dict)]
    if not days:
        return False
    if not reading.forecast:
        reading.forecast = [dict(day) for day in days]
        reading.forecast_source = name
        return True
    by_date = {str(day.get("date")): day for day in reading.forecast}
    changed = False
    for day in days:
        known = by_date.get(str(day.get("date")))
        if known is None:
            by_date[str(day.get("date"))] = dict(day)
            reading.forecast.append(by_date[str(day.get("date"))])
            changed = True
        elif _fill(known, day):
            changed = True
    if changed:
        reading.forecast.sort(key=lambda day: str(day.get("date")))
    return changed

def fetch_reading(latitude: float, longitude: float, chain: list[WeatherProvider] | None = None) -> WeatherReading:
    """Ask every provider that covers the place, in order, and merge what they
    know field by field (see _merge_current and _merge_forecast). A provider named
    in the `supersedes` of one that answered before it is skipped; when the
    superseding one fails, the other is still asked (its fallback). Raises
    WeatherFetchError when no provider gave either part."""

    reading = WeatherReading()
    errors: list[str] = []
    skipped: set[str] = set()
    for provider in providers() if chain is None else chain:
        if provider.name in skipped:
            continue
        try:
            if not provider.covers(latitude, longitude):
                continue
            answer = provider.fetch(latitude, longitude)
            if not isinstance(answer, WeatherReading):
                raise TypeError(f"fetch() returned {type(answer).__name__}, not a WeatherReading")
        except WeatherFetchError as error:
            errors.append(f"{provider.name}: {error}")
            continue
        except Exception as error:  # a plugin bug must not stop the others
            errors.append(f"{provider.name}: {type(error).__name__}: {error}")
            continue
        now = _merge_current(reading, answer.current, answer.current_source or provider.name)
        days = _merge_forecast(reading, answer.forecast, answer.forecast_source or provider.name)
        if now or days:
            reading.contributors.append(provider.name)
            skipped.update(getattr(provider, "supersedes", ()) or ())
    if reading.current is None and not reading.forecast:
        raise WeatherFetchError("; ".join(errors) or "no weather provider covers this place")
    reading.errors = errors
    return reading
