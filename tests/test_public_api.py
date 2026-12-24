"""terrascope.api publishes the names plugins may use, and terrascope.testing checks a plugin's pieces."""

import pytest

from terrascope import api, testing
from terrascope.core.layer import Layer, SidebarLine


def test_every_published_name_is_there():
    missing = [name for name in api.__all__ if not hasattr(api, name)]
    assert missing == []
    assert api.Layer is Layer and api.API_VERSION[0] == 0


class _Source(Layer):
    name = "kit_demo"
    status = "HTTP 503"
    error = ""
    data_time = None

    def legend_lines(self):
        if self.error:
            return [SidebarLine("Demo", bold=True), SidebarLine(self.status)]
        return [SidebarLine("Demo", bold=True), SidebarLine("key")]


def test_the_source_legend_check_passes_a_conforming_layer_and_names_a_broken_one():
    testing.check_source_legend(_Source(), title="Demo")

    class Long(_Source):
        def legend_lines(self):
            return [SidebarLine("Demo", bold=True)] + [SidebarLine("x")] * 3

    with pytest.raises(AssertionError, match="kit_demo: 4 legend lines"):
        testing.check_source_legend(Long())


def test_the_tab_check_reports_unknown_keys_and_missing_credits():
    tab = {"name": "demo", "label": "DEMO", "color": "#123456", "layers": [], "attribution": "Data: A"}
    testing.check_tab(tab)
    with pytest.raises(AssertionError, match="keys the core does not know"):
        testing.check_tab({**tab, "colour": "#123456"})

    class Credited:
        credit = "B"

    with pytest.raises(AssertionError, match="attribution lacks 'B'"):
        testing.check_tab(tab, [Credited])


def test_importing_the_api_does_not_load_the_ui():
    """A plugin tab may import the API while the core loads the plugin tabs (TerrascopeRmsp#10)."""
    import subprocess
    import sys

    code = "import sys, terrascope.api; print(any(m.startswith('terrascope.core.ui') for m in sys.modules))"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"
