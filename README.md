English | [Português (Brasil)](README.pt-BR.md)

# Terrascope

[![CI](https://github.com/a-shygun/Terrascope/actions/workflows/ci.yml/badge.svg)](https://github.com/a-shygun/Terrascope/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/Terrascope)](https://pypi.org/project/Terrascope/)
[![Python](https://img.shields.io/pypi/pyversions/Terrascope)](https://pypi.org/project/Terrascope/)
[![License](https://img.shields.io/github/license/a-shygun/Terrascope)](LICENSE)

![Terrascope animated UI demo](docs/images/terrascope-ui-promo.gif)

`terrascope` is an interactive world map for the terminal. It renders countries,
place names, live aircraft, city weather, a radar overlay, earthquakes, and
day/night bands with `curses`, Unicode Braille cells, and terminal colors.

The app is intentionally lightweight at install time. Large map data is
downloaded into a user cache the first time it is needed, then reused on later
runs.

Country names and abbreviations, plus airport names and locations, are bundled
from Natural Earth so they are available offline without a first-run download.

## Status

This project is early-stage software. The core map, tabs, keyboard/mouse
navigation, live layers, and cache handling are implemented, but APIs and visual
details may still change.

## Requirements

- Python 3.10 or newer on macOS, Linux/Unix, or Windows 10/11
- A UTF-8 terminal (on Windows: Windows Terminal or the classic console host)
- A terminal with 256-color or true-color support for the best appearance
- Network access for first-run map downloads and live data layers (optional)

Python dependencies are declared in `pyproject.toml`:

- `numpy`
- `Pillow`
- `PyYAML`
- `pyshp`
- `windows-curses` and `tzdata` (Windows only, installed automatically)

## Installation

For the latest published release:

```bash
pipx install terrascope
terrascope
```

### Package managers

Homebrew can install the latest tagged release or the latest code on `main`:

```bash
# Homebrew, latest published release
brew tap a-shygun/terrascope https://github.com/a-shygun/Terrascope.git
brew install a-shygun/terrascope/terrascope

# Homebrew, latest code on main before the next tagged release
brew install --HEAD a-shygun/terrascope/terrascope

# pipx, latest code on main before the next tagged release
pipx install --force "git+https://github.com/a-shygun/Terrascope.git@main"

# Nix, from a Terrascope checkout (uses that checkout's source and version)
nix run ./packaging/nix

# Arch Linux, stable release from the AUR
yay -S terrascope

# Arch Linux, latest code on main from the AUR
yay -S terrascope-git
```

PyPI and Homebrew's default install use tagged releases. Their version comes
from `pyproject.toml`; the Homebrew formula reads it directly. The AUR
`terrascope` package tracks tagged releases while `terrascope-git` tracks
`main`. Homebrew's `--HEAD` option, the pipx VCS install, and the Nix checkout
recipe use the current `main` source.

### Linux downloads (.deb, .rpm, AppImage, tarball)

Every tagged GitHub Release attaches standalone builds for
`linux_x86_64` and `linux_arm64` (plus macOS tarballs). Pick the files that
match your machine from the
[Releases page](https://github.com/a-shygun/Terrascope/releases):

```bash
VERSION=1.0.0
ARCH=linux_x86_64  # or linux_arm64

# Debian / Ubuntu
sudo apt install ./terrascope_${VERSION}_${ARCH}.deb

# Fedora / RHEL / openSUSE
sudo dnf install ./terrascope_${VERSION}_${ARCH}.rpm
# or: sudo rpm -i ./terrascope_${VERSION}_${ARCH}.rpm
# or on openSUSE: sudo zypper install ./terrascope_${VERSION}_${ARCH}.rpm

# AppImage (no root needed)
chmod +x ./terrascope_${VERSION}_${ARCH}.AppImage
./terrascope_${VERSION}_${ARCH}.AppImage

# Portable tarball
tar -xzf ./terrascope_${VERSION}_${ARCH}.tar.gz
./terrascope --help
```

The `.deb`, `.rpm`, and `.tar.gz` builds all ship the same PyInstaller
`terrascope` binary installed as `/usr/bin/terrascope` (`.deb`/`.rpm`) or as
`./terrascope` (tarball). The AppImage bundles the same binary with its
desktop entry and icon, so it runs without installation. SHA-256 checksums
for every file are published as `terrascope_checksums.txt` next to the
release assets.

### Windows

`pipx install terrascope` works on Windows as on the other platforms; the
Windows-only dependencies (`windows-curses`, `tzdata`) are pulled in
automatically. Tagged releases also attach a standalone build, so Python is
not required:

```powershell
# Scoop, straight from the release manifest
scoop install https://github.com/a-shygun/Terrascope/releases/latest/download/terrascope.json

# winget (once the package is published in winget-pkgs)
winget install AShygun.Terrascope

# Portable zip: terrascope_<version>_windows_x86_64.zip from the Releases page
Expand-Archive .\terrascope_1.0.0_windows_x86_64.zip -DestinationPath .\terrascope
.\terrascope\terrascope.exe --help
```

Windows Terminal gives the best result; the classic console host also works.
Use a font with Braille glyphs, such as Cascadia Mono (the Windows Terminal
default).

For local development:

```bash
git clone https://github.com/a-shygun/terrascope.git
cd terrascope
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
terrascope
```

You can also run it from a checkout without installing the console script:

```bash
PYTHONPATH=src python3 -m terrascope
```

## First Run and Cache

On first launch, `terrascope` downloads Natural Earth GeoJSON files into:

```text
$XDG_CACHE_HOME/terrascope
```

If `XDG_CACHE_HOME` is not set, the default is:

```text
~/.cache/terrascope
```

Useful cache commands:

```bash
terrascope --show-paths
terrascope --clear-cache
terrascope --offline
```

## Common Options

```bash
terrascope --help                         # all options and defaults
terrascope --tab weather --offline        # open a tab using cached data only
terrascope --panel-orientation vertical   # put the panel in a left sidebar
terrascope --no-radar --no-airports       # disable optional overlays
terrascope --disable-layer night          # start with a layer disabled
terrascope --config ~/terrascope.yaml     # load additional settings
terrascope --set 'map.zoom.max=128'       # override one setting for this run
terrascope --show-paths                   # show cache and config locations
terrascope --clear-cache                  # remove cached downloads and API data
terrascope --dump-config                  # print effective settings
terrascope --list-keys                    # show active keyboard shortcuts
```

CLI flags override configuration for the current run. `--set` overrides flags;
see `terrascope --help` for the full precedence order and every available
option.

During first-run downloads the terminal UI shows a loading message before the
map appears. Errors and background warnings are written to the log file shown by
`terrascope --show-paths`, so stray output does not corrupt the curses screen.

## Controls

| Input | Action |
| --- | --- |
| `1`-`9` | Switch tabs |
| `WASD` or arrow keys | Pan |
| `+` / `-` | Zoom in / out |
| `0` | Reset view |
| Mouse drag | Pan |
| Mouse wheel | Zoom |
| Mouse click | Select a marker or map label |
| `<` / `>` | Step through overlapping selections |
| `/` | Search: find a city on the Map, Time and Weather tabs; callsign / ICAO on the Planes tab |
| `O` | Open filter prompt |
| `H` | Show or hide the panel |
| `;` | Show or hide the map legend |
| `?` | Open the welcome/help modal |
| `Esc` | Close prompts or clear selection/filter state |
| `Q` | Quit |

Click `[+]` beside the clock to expand the top controls, then click the panel
placement label (`BOTTOM` or `LEFT`) to switch the panel between
the horizontal bottom row and vertical left sidebar. The default is vertical;
`--panel-orientation vertical` or `--panel-orientation horizontal` selects the
starting layout for one run. `--set ui.panel_orientation=vertical` also works.
In the vertical weather panel, scroll over the forecast to move through each
day's full detail, including its temperature graph, conditions, precipitation,
wind, and sunrise/sunset.

Layer-specific keys:

| Key | Layer |
| --- | --- |
| `P` | Flights |
| `K` | Airports on the planes tab |
| `C` | City weather labels |
| `E` | Earthquakes |
| `N` | Day/night layer |
| `L` | Day/night tint/fill mode |
| `[` / `]` | Time slider where available |
| `Space` | Play / pause the slider's frames where the slider has a ▶ button (also clickable) |
| `Z` | Open the timezone selector on the Time tab; type to search, use arrows to navigate, and press Enter to select |

Run this for the effective key list:

```bash
terrascope --list-keys
```

## Tabs And Layers

- `MAP`: base world map with country, province/state, and city detail as
  zoom allows.
- `TIME`: day/night bands, sun information, moon information, and timezone
  selection. Press `Z` (shown beside the clock) to open the timezone picker
  without a mouse; type a timezone name to search, navigate with the arrow keys,
  select with Enter, or dismiss with Esc.
- `WEATHER`: city weather, forecast panel, radar overlay, and USGS
  earthquakes.

On the `MAP`, `TIME`, and `WEATHER` tabs, `/` opens a city search: type a
name (accents and small typos are fine, so `seol` finds Seoul), move with the
arrow keys, and press Enter to jump there. On the Weather tab the city is also
selected, so its conditions and forecast fill the panel without a mouse.
- `PLANES`: OpenSky aircraft positions, trails, categories, and Natural Earth
  airport markers.

## Writing a plugin

A separate Python package can add map layers and top-row tabs without
changing Terrascope. Register them under two entry point groups:

- `terrascope.layers`: each entry points to a subclass of
  `terrascope.api.Layer`.
- `terrascope.tabs`: each entry points to a function that returns a list of
  dicts in the same shape as `tabs.items` in `default.yaml` (`name`, `label`,
  `color`, and optionally `blurb`, `layers`, `attribution`, `view`, ...).
  The `label` and `blurb` go through Terrascope's translation (`_()`), so a
  message that the core catalogue knows is shown in the user's language.
  Translate your own texts with your package's catalogue (see `translation()`
  in `terrascope.core.i18n`); the core does not know their msgids.

The optional `view` sets the tab's home view: `view: {lat: -14, lon: -52, zoom: 3}`.
Terrascope moves the map there when the tab is opened, with the given centre
(`lat` within `map.lat_min` and `map.lat_max`, the latitudes the map shows;
`lon` from -180 to 180) and `zoom` (within `map.zoom.min` and `map.zoom.max`,
or the tab's `zoom_max`).
Opening the same tab again does not move the map. Without `view`, the tab keeps
the view the user had. The key `0` returns to the tab's view when it has one,
and to the whole world otherwise. A built-in tab with an invalid `view` stops
the app at start with the reason; a plugin tab with an invalid `view` is skipped
with a warning.

The optional `zoom_max` is the most zoomed-in level while the tab is active,
instead of `map.zoom.max` (from `map.zoom.min` up to 4096). A regional tab can
let the user get much closer than the world map does: `zoom_max: 256` shows
about 0.55 degrees of latitude. Leaving the tab zooms the map out to the other
tab's limit when needed. From `map.zoom.detail_min` (16) on, coasts and country
borders come from `data.countries_detail_file` (Natural Earth 1:10m), downloaded
in the background the first time the view gets there (about 13 MB; set
`data.countries_detail_file: ""` to keep the 1:50m outlines at every zoom). A
failed download is tried again after a minute.

A plugin tab must have `name`, `label` and `color` (`#rrggbb`); `blurb` and
`attribution` are text, `layers` is a list of layer names, and `detailed`,
`provinces`, `place_names` and `country_names` are true or false. Unknown keys
are an error. A tab name is compared without case, and it cannot be only digits
(digits select a tab by number). A plugin tab that breaks these rules is skipped
with a warning, and the app starts without it.

A tab without `attribution` gets its credit line from its layers: each layer
names its data source in `credit` (a text, or a tuple of texts such as
`("RainViewer", "Open-Meteo")`), and the line lists them in the order of the
tab's `layers`, each once. OpenStreetMap goes to the fixed © OpenStreetMap
contributors line. A tab that sets `attribution` keeps its own text.

- `terrascope.weather_providers`: each entry points to a function that returns
  a list of `WeatherProvider` instances (`terrascope.api`).
  A provider has a `name` (shown as SOURCE in the info box and after the city in
  the forecast title) and a `priority`, and implements `covers(latitude,
  longitude)` and `fetch(latitude, longitude)`, which returns a
  `WeatherReading` with the current conditions, the forecast days, or both, and
  raises `WeatherFetchError` when the source fails. For each city, every
  provider that covers it is asked, from the highest priority down, and the
  answers are merged field by field: the first answer with a temperature is the
  base of the conditions now, and the later ones only fill the fields it lacks
  (a forecast day the same way, by date); the built-in Open-Meteo covers every
  place and is asked last. So a regional source can give what it measures while
  Open-Meteo still fills the rest. The info box names every provider that
  contributed (`CGE + Open-Meteo`) and marks a borrowed field with its source.
  A provider may list in `supersedes` the names of providers not to ask once it
  answered (a city's own source over the national one, which stays its fallback
  when it fails). Besides the required fields, a reading may carry the
  observations `gust`, `humidity`, `pressure`, `feels_like` and `rain_mm`, and a
  forecast day `humidity_min`/`humidity_max`, `wind_text`, `rain_text` and
  `trend`, and the rain in mm as a sixth item of an hour row (see
  `WeatherReading` in `terrascope/core/weather_types.py`); the forecast box draws
  the hourly rain on one line and, for a day without mm or km/h, the chance,
  the humidity range and the source's own words. Both methods run in a
  background thread. A broken entry point is skipped with a warning.

### The plugin API

Import what the plugin needs from `terrascope.api` (Terrascope 1.1 and later):
`Layer`, `LayerRender`, `Marker`, `SidebarLine`, `SliderSpec`, `PanelBox`,
`InfoImage`, `InfoValue`, `CLICK_RADIUS`, `View`, `BRAILLE_BIT_WEIGHTS`, `WRAP_SHIFTS`,
`load_places` and `MapDataError`, the weather types `WeatherProvider`,
`WeatherReading` and `WeatherFetchError`, the settings (`CFG`, `get_path`,
`cache_dir()`, `config_dir()`, `fetching_enabled()`, `user_agent()`), the language
(`language()`, `translation(domain, locale_dir)`, `format_number()`), and `parse_rgba` and
`concise_error_message`. These names keep working while `api.API_VERSION`
keeps its first number; everything else under `terrascope.*` is internal and may
change in any release. Importing `terrascope.api` does not load the interface, so
a tab function may import it while the core loads the plugin tabs. Depend on
`terrascope>=1.1`.

`terrascope.testing` holds the checks every plugin's tests need: `isolate(prefix)`
(config and cache in a temporary folder, removed at exit; call it first in
`tests/conftest.py`), `compile_catalogues`, `core_settings(...)` and
`in_language(...)` (settings and language changed for one `with` block),
`patch_core(monkeypatch, ...)` (the same settings for one pytest test),
`layer_order()`, and the checks of entry points, toggle keys, tabs, legends and
catalogues (`check_*`).

```toml
# pyproject.toml of the plugin package
[project]
name = "terrascope-demo"
version = "0.1.0"
dependencies = ["terrascope>=1.1"]

[project.entry-points."terrascope.layers"]
demo = "terrascope_demo.layers:DemoLayer"

[project.entry-points."terrascope.tabs"]
demo = "terrascope_demo.tabs:demo_tabs"
```

```python
# terrascope_demo/layers.py
from terrascope.api import Layer, LayerRender, Marker


class DemoLayer(Layer):
    name = "demo"        # unique: used by --disable-layer and by tab "layers"
    toggle_key = "j"     # a key that is free on the layer's tabs (see below)

    def build(self, view) -> LayerRender:
        markers = []
        cell = view.to_cell(0.0, 51.5)  # longitude, latitude
        if cell is not None:
            markers.append(Marker(cell[0], cell[1], "#ff0000", glyph="o", label="London"))
        return LayerRender(None, "#000000", markers=markers)
```

```python
# terrascope_demo/tabs.py
def demo_tabs():
    return [
        {
            "name": "demo",
            "label": "DEMO",
            "color": "#ff00ff",
            "blurb": "a marker over London",
            "layers": ["basemap", "demo"],   # Layer.name values switched on
            "attribution": "Example data",
        }
    ]
```

A plugin that draws dim text should use `DIM_ATTR` from `terrascope.core.ui.constants`
instead of `curses.A_DIM`. On Windows, PDCurses has no dim attribute, so `curses.A_DIM`
is 0 there, and `DIM_ATTR` stands in with `curses.A_BLINK`. For a Terrascope that
does not have it yet:

```python
try:
    from terrascope.core.ui.constants import DIM_ATTR
except ImportError:
    import curses
    DIM_ATTR = curses.A_DIM
```

A layer has three states. `enabled` says the active tab lists it (and
`--disable-layer` does not name it); the app sets it on every tab change, and the
toggle key flips it. A layer that sets `switch_action` (an action name such as
`"demo.toggle"`) has its own switch, `shown`: its toggle key and a legend line with
that `action` flip `shown` instead (`toggle_shown()`), so the user can hide it
without it leaving the tab, and the choice is kept across tabs. `drawn` says
whether the last `render()` drew anything in the view, for a legend that leaves
out what is not on screen. The layer draws and refreshes while `is_on()`
(`enabled` and `shown`).

Install the package in the same environment as Terrascope (`pip install -e .`),
then run `terrascope --list-layers` and `terrascope --list-tabs`: the last column
shows `plugin:terrascope-demo` for the new entries. Uninstalling the package
removes them.

A plugin that fails to load, is not a `Layer` subclass, or cannot be started is
skipped with a warning, and the app starts without it. A plugin layer is skipped
with a warning too when its toggle key is not one visible ASCII character (a number,
or `"jk"`, for example).

A layer's key works on the tabs that list the layer, so two layers may share a letter
while no tab lists both. When the key is taken on one of its tabs, the layer stays on
the map without a key, with a warning that names both layers and the tab. The keys the
app takes on every tab are the digits, the keys of `app.keys` in `default.yaml` (for
example `q`, `h`, `w`, `a`, `s`, `d`, `+`, `-`), `r` and `x`; on one tab only, `o`
(PLANES), `z` (TIME), and `y` and `n` (MAP). The built-in layers have `p` and `k`
(PLANES), `n` and `l` (TIME), and `c` and `e` (WEATHER). Two built-in layers with one key on the same tab
still stop the app with an error. A layer whose `handle_key()` reads other keys names
them in `extra_keys` (a tuple), so that no layer of its tabs takes them. Check the list
with `terrascope --list-keys`, which names the tabs of each layer's key; the legend
shows the key beside the layer's own switch.

Plugin layers are drawn on top of the built-in ones, sorted by entry point name
(first = underneath), whichever installed package registers each one. A layer
that must be drawn over others names them in `draw_after` (a tuple of layer
names, `draw_after = ("demo",)`), so its name no longer decides its place; a name
that is not installed is ignored, and a cycle is logged and keeps the name order.
A layer whose items stand for something in another layer can select that too:
`linked_selection(item)` returns `(layer name, item)` pairs that a click on `item`
also selects (a district of a city and the city's weather label, for example). The
linked items are drawn selected and fill the boxes their layer owns, such as the
forecast; the info box keeps the clicked item, and the next click clears them all.

## Screenshots

### Map

![Global map view](docs/images/map-global.png)

*Global map view.*

![Europe map close-up without province boundaries](docs/images/map-eu-close-up-no-province.png)

*Europe close-up without province boundaries.*

![Europe map close-up with province boundaries](docs/images/map-eu-close-up-with-province.png)

*Europe close-up with province boundaries.*

### Time

![Global time view with day and night fill](docs/images/time-global-fill.png)

*Global view with day and night fill.*

![Global time view with day and night tint](docs/images/time-global-tint.png)

*Global view with day and night tint.*

![Global time view with fill and no panel](docs/images/time-global-fill-no-panel.png)

*Global view with fill and the panel hidden.*

![Time tab with horizontal panel layout](docs/images/time-horizontal-layout.png)

*Time tab with the horizontal panel layout.*

### Weather

![Global weather view with vertical panel](docs/images/weather-global-vertical.png)

*Global weather view with the vertical panel.*

![Global weather view without panel](docs/images/weather-global-no-panel.png)

*Global weather view with the panel hidden.*

![Europe weather view with radar close-up](docs/images/weather-eu-radar-close-up.png)

*Europe close-up with the radar overlay.*

![Weather tab with horizontal panel layout](docs/images/weather-horizontal-layout.png)

*Weather tab with the horizontal panel layout.*

### Planes

![Global planes view](docs/images/planes-global.png)

*Global aircraft view.*

![Planes view close-up over the United Kingdom](docs/images/planes-uk-close-up.png)

*Aircraft close-up over the United Kingdom.*

## Configuration

Defaults live in:

```text
~/.config/terrascope/default.yaml
```

On first launch, Terrascope copies the bundled defaults to this location and
loads that user-owned copy. Existing files are kept across upgrades. If
`XDG_CONFIG_HOME` is set, Terrascope uses `$XDG_CONFIG_HOME/terrascope/default.yaml`.

You can override settings without editing the package:

```bash
terrascope --config ~/terrascope.yaml
terrascope --set 'map.zoom.max=128'
terrascope --set 'map.land_color="#101018"'
terrascope --set 'app.keys.timezone="t"'
```

The timezone picker shortcut defaults to `Z` and works on the Time tab. Set
`app.keys.timezone` in your config to a different character or list of
characters if you prefer another binding. `terrascope --list-keys` shows the
effective shortcut.

Inspect the final merged config:

```bash
terrascope --dump-config
```

Dim text (inactive tabs, hints) is drawn as a darker colour on Windows, whose
console has no dim attribute. The console does not report its background
colour, so the dimmed colour fades towards black by default. On a light
terminal, set `terminal.background: light` (or `--background light`) so the dim
text fades towards white and stays readable.
Linux and macOS terminals draw dim text themselves, so the setting has no effect
there.

Important environment variables:

| Variable | Meaning |
| --- | --- |
| `terrascope_OFFLINE=1` | Disable live network requests |
| `terrascope_CONFIG=/path/file.yaml` | Load a config file before CLI flags |
| `terrascope_RAINVIEWER_URL=https://...` | Override the RainViewer catalog API |
| `XDG_CACHE_HOME=/path` | Change the default cache root |

## Project Layout

```text
src/terrascope/
  __main__.py              python -m terrascope entry point
  assets/                  default configuration and bundled reference data
  core/
    app/                   app lifecycle, input, mouse, and rendering mixins
    ui/                    colors, layout, dialogs, and map drawing
    cli.py config.py       command-line and settings validation
    mapdata.py world.py    geographic data and map state
  layers/
    basemap/               country outlines, labels, and map detail
    daynight/              day/night rendering and astronomy calculations
    flights/               OpenSky API, cache, formatting, and aircraft layer
    weather/               weather, radar, forecast, and earthquake modules
```

The public console entry point is:

```toml
terrascope = "terrascope.__main__:run"
```

## Data Sources

- Natural Earth: country and province/state outlines, populated places
- OpenSky Network: aircraft positions
- Open-Meteo: city weather and forecasts
- RainViewer Weather Maps API: past radar tiles (personal/educational use; attribution required)
- USGS GeoJSON feeds: earthquakes
- NOAA/Meeus-style calculations in code: day/night and moon information

Bundled reference data is from [Natural Earth 50m Cultural Vectors](https://www.naturalearthdata.com/downloads/50m-cultural-vectors/), which is public domain.

Each source has its own availability and rate-limit behavior. Use `--offline`
when you want to run only from cached data.

Terrascope has no telemetry or analytics. When live layers are enabled, network
requests go to the configured data providers. Weather requests include the
coordinates of displayed cities; providers also receive your IP address and
the Terrascope User-Agent. `--offline` disables live requests.

## Translations

The interface uses gettext, domain `terrascope`. Brazilian Portuguese (`pt_BR`)
is included. The language is chosen in this order: `--lang`, `app.language` in
the config, the `LANGUAGE` / `LC_ALL` / `LC_MESSAGES` / `LANG` variables, the
Windows interface language, and English. Clock and units follow the language:
24-hour time, °C, km/h, a decimal comma and `dd/mm/yyyy` dates in `pt_BR`.
Override them with `--time-format 24h|12h` and `--units metric|imperial`, or with
`app.time_format` and `app.units` in the config.

Catalogues live in `src/terrascope/locale/<lang>/LC_MESSAGES/terrascope.po`.
The `.mo` files are compiled at build time (`hatch_build.py`, with Babel) and are
not kept in git. To add a language:

```bash
pip install babel
pybabel extract -F babel.cfg -k N_ -o src/terrascope/locale/terrascope.pot .
pybabel init -i src/terrascope/locale/terrascope.pot -d src/terrascope/locale -l de_DE -D terrascope
# translate src/terrascope/locale/de_DE/LC_MESSAGES/terrascope.po, then:
pybabel compile -D terrascope -d src/terrascope/locale
```

To check a layout with a pseudo-language (accented, 30% longer text):

```bash
python tools/pseudo_locale.py /tmp/pseudo
terrascope_LOCALE_DIR=/tmp/pseudo terrascope --lang xx
```

## Development Checks

Basic syntax check:

```bash
python3 -m compileall -q src/terrascope
```

If dependencies are installed, a quick import smoke test is:

```bash
PYTHONPATH=src python3 -c "from terrascope.core.registry import build_layers; print([l.name for l in build_layers()])"
```

## Releasing

Versioned tags build and publish the wheel and source distribution to PyPI,
plus standalone `.tar.gz`, `.deb`, `.rpm`, and `.AppImage` downloads for each
platform. The AUR `terrascope` and `terrascope-git` packages are published
from `packaging/aur/`. See
[docs/RELEASING.md](docs/RELEASING.md) for the release and Git steps.


[![Star History Chart](https://app.repohistory.com/api/svg?repo=a-shygun/terrascope&type=Date&background=0D1117&color=6278f8)](https://app.repohistory.com/star-history)
## License

MIT. See `LICENSE`.
