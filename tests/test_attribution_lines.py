"""The tab credits keep their list when it names OpenStreetMap (#53)."""

from terrascope.core.ui.constants import OSM_CREDIT
from terrascope.core.ui.map import attribution_lines


def test_a_list_that_ends_with_openstreetmap_keeps_its_other_sources():
    lines = attribution_lines("Data: IBGE, INPE, IAG-USP, USGS, INMET, RainViewer, Open-Meteo, OpenStreetMap")
    assert lines == ["IBGE, INPE, IAG-USP, USGS, INMET, RainViewer, Open-Meteo", OSM_CREDIT]


def test_every_part_keeps_its_sources_and_osm_is_named_once():
    lines = attribution_lines(
        "Data: IBGE, IAG-USP, INMET, CGE, RainViewer, Open-Meteo, OpenStreetMap · GeoSampa (CC BY-SA 4.0)")
    assert lines == ["IBGE, IAG-USP, INMET, CGE, RainViewer, Open-Meteo", "GeoSampa (CC BY-SA 4.0)", OSM_CREDIT]


def test_a_part_that_is_only_the_osm_credit_is_left_out():
    assert attribution_lines("NOAA · © OpenStreetMap contributors") == ["NOAA", OSM_CREDIT]
    assert attribution_lines("") == [OSM_CREDIT]
