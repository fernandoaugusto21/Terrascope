"""Layer.linked_selection: a selected item may select items of other layers too
(TerrascopeRmsp#59: a district of São Paulo selects the city as well)."""

from __future__ import annotations

from terrascope.core.layer import Layer
from terrascope.core.world import WorldMap


class _Points(Layer):
    """A layer with one item at each given cell; its links come from `links`."""

    def __init__(self, name: str, items: dict, links: dict | None = None) -> None:
        super().__init__()
        self.name = name
        self.enabled = True
        self.items = items  # (x, y) -> item
        self.links = links or {}

    def hit_test_all(self, x, y, radius=None):
        item = self.items.get((x, y))
        return [] if item is None else [(0.0, item)]

    def linked_selection(self, item):
        return self.links.get(item, [])


def _world():
    district = _Points("districts", {(1, 1): "Sé", (5, 5): "Lapa"},
                       links={"Sé": [("cities", "São Paulo")], "Lapa": [("cities", "São Paulo")]})
    cities = _Points("cities", {(9, 9): "São Paulo", (20, 20): "Santos"})
    return WorldMap([], [district, cities]), district, cities


def test_selecting_an_item_selects_its_linked_items():
    world, district, cities = _world()
    world.select_at(1, 1)
    assert district.selected == "Sé"
    assert cities.selected == "São Paulo"
    # The info box and the cycle keep the clicked item.
    assert world.selected_layer is district
    assert world.selection_position == (1, 1)


def test_clicking_elsewhere_clears_the_linked_items_too():
    world, district, cities = _world()
    world.select_at(1, 1)
    world.select_at(50, 50)
    assert district.selected is None
    assert cities.selected is None
    world.select_at(5, 5)
    world.clear_selection()
    assert cities.selected is None


def test_clicking_the_linked_item_itself_selects_it_alone():
    world, district, cities = _world()
    world.select_at(1, 1)
    world.select_at(9, 9)
    assert cities.selected == "São Paulo"
    assert district.selected is None
    assert world.selected_layer is cities
    world.select_at(20, 20)
    assert cities.selected == "Santos"


def test_a_link_to_a_layer_that_is_off_or_missing_is_skipped():
    world, district, cities = _world()
    cities.enabled = False
    district.links["Sé"].append(("nowhere", "x"))
    world.select_at(1, 1)
    assert district.selected == "Sé"
    assert cities.selected is None


def test_a_layer_has_no_links_by_default():
    assert Layer().linked_selection("anything") == []
