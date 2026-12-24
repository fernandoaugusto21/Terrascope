"""--tab takes a tab's number or its name; a hyphen counts as an underscore (#49)."""

from __future__ import annotations

import argparse

import pytest

from terrascope.core import cli

NAMES = ["map", "time", "weather", "planes", "brasil", "grande_sp"]


@pytest.fixture
def parser(monkeypatch):
    monkeypatch.setattr(cli, "_tab_names", lambda include_plugins=False: list(NAMES))
    return argparse.ArgumentParser(prog="terrascope")


@pytest.mark.parametrize("spec", ["grande_sp", "grande-sp", "GRANDE-SP", " Grande_Sp ", "6"])
def test_a_tab_is_found_by_number_or_by_name_with_a_hyphen_or_an_underscore(parser, spec):
    assert cli._resolve_tab(parser, spec) == NAMES.index("grande_sp")


@pytest.mark.parametrize("spec", ["grande sp", "grandesp", "7", "0"])
def test_any_other_spelling_is_an_error_that_lists_the_tab_names(parser, spec, capsys):
    with pytest.raises(SystemExit):
        cli._resolve_tab(parser, spec)
    assert "grande_sp" in capsys.readouterr().err
