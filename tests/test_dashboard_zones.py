"""Tests for the names and the map of the zones on the dashboard page, src/epf/dashboard/zones.py.

They use small configs built here and the project config. No network and no
file under data/.
"""

import re

import pytest

from epf.config import REPO_ROOT, load_config, ordered_zones
from epf.dashboard.zones import (ACCENT, CITY_LAYER, GREY, MAX_ZOOM, MIN_ZOOM, NAME_LAYER,
                                 names_overlap, screen_place, zone_from_selection, zone_labels,
                                 zone_map)

ZONES_PATH = REPO_ROOT / "src" / "epf" / "dashboard" / "zones.py"
CONFIG = load_config()
ZONE_KEYS = [zone.key for zone in ordered_zones(CONFIG)]


def zone_entry(key: str, country: str | None, cities: list[str], group: str = "core") -> dict:
    """One zone entry shaped like those in config/config.yaml, with places at 0 degrees."""
    entry = {"key": key, "holiday_country": "XX", "group": group,
             "cities": [{"name": name, "latitude": 0.0, "longitude": 0.0} for name in cities]}
    if country is not None:
        entry["country"] = country
    return entry


def layers(deck) -> dict:
    """The layers of a pydeck Deck by their id."""
    return {layer.id: layer for layer in deck.layers}


def places(cities: list[tuple[float, float]]) -> list[dict]:
    """Cities of a zone entry at the given places, (degrees north, degrees east)."""
    return [{"name": f"C{number}", "latitude": north, "longitude": east}
            for number, (north, east) in enumerate(cities)]


def test_a_zone_alone_in_its_country_gets_the_name_of_the_country():
    config = {"zones": [zone_entry("A", "Alpha Land", ["One", "Two", "Three"])]}

    assert zone_labels(config) == {"A": "Alpha Land"}


def test_zones_that_share_a_country_get_the_country_and_their_first_two_cities():
    config = {"zones": [zone_entry("A", "Alpha", ["A1", "A2", "A3"]),
                        zone_entry("B", "Beta", ["B1", "B2", "B3"]),
                        zone_entry("C", "Beta", ["C1", "C2", "C3"])]}

    assert zone_labels(config) == {"A": "Alpha", "B": "Beta – B1, B2", "C": "Beta – C1, C2"}


def test_a_zone_that_shares_its_country_and_has_one_city_is_named_by_it():
    config = {"zones": [zone_entry("A", "Beta", ["A1"]), zone_entry("B", "Beta", ["B1", "B2"])]}

    assert zone_labels(config) == {"A": "Beta – A1", "B": "Beta – B1, B2"}


def test_the_names_follow_the_order_of_ordered_zones():
    config = {"zones": [zone_entry("A", "Alpha", ["A1"], group="extra"),
                        zone_entry("B", "Beta", ["B1"])]}

    assert list(zone_labels(config)) == ["B", "A"]


def test_a_zone_without_a_country_is_refused():
    config = {"zones": [zone_entry("A", "Alpha", ["A1"]), zone_entry("B", None, ["B1"])]}

    with pytest.raises(ValueError, match="B has no country"):
        zone_labels(config)


def test_a_zone_that_shares_its_country_without_a_city_is_refused():
    config = {"zones": [zone_entry("A", "Beta", ["A1"]), zone_entry("B", "Beta", [])]}

    with pytest.raises(ValueError, match="B has no city"):
        zone_labels(config)


def test_a_zone_alone_in_its_country_without_a_city_is_refused():
    config = {"zones": [zone_entry("A", "Alpha", ["A1"]), zone_entry("B", "Beta", [])]}

    with pytest.raises(ValueError, match="B has no city"):
        zone_labels(config)


def test_the_project_config_gives_every_zone_its_own_name_without_a_zone_code():
    config = load_config()
    keys = [zone.key for zone in ordered_zones(config)]
    codes = [str(zone[key]) for zone in config["zones"] for key in ("key", "energy_charts")]

    labels = zone_labels(config)

    assert list(labels) == keys
    assert len(set(labels.values())) == len(keys)
    for label in labels.values():
        assert [code for code in codes if re.search(rf"\b{re.escape(code)}\b", label)] == []


# The map.

def test_the_city_layer_has_one_row_per_city_of_every_zone():
    rows = layers(zone_map(CONFIG, ZONE_KEYS[0]))[CITY_LAYER].data
    labels = zone_labels(CONFIG)
    expected = [(zone.key, labels[zone.key], city["name"], city["latitude"], city["longitude"])
                for zone in ordered_zones(CONFIG) for city in zone.cities]

    assert len(ZONE_KEYS) == 7
    assert [(row["zone"], row["label"], row["city"], row["latitude"], row["longitude"])
            for row in rows] == expected


@pytest.mark.parametrize("zone_key", ZONE_KEYS)
def test_only_the_cities_of_the_picked_zone_have_the_accent_and_the_larger_dot(zone_key):
    city_layer = layers(zone_map(CONFIG, zone_key))[CITY_LAYER]
    picked = [row for row in city_layer.data if row["zone"] == zone_key]
    others = [row for row in city_layer.data if row["zone"] != zone_key]

    assert len(picked) == 3
    assert [row for row in city_layer.data if row["fill"] == ACCENT] == picked
    assert {tuple(row["fill"]) for row in others} == {tuple(GREY)}
    assert min(row["radius"] for row in picked) > max(row["radius"] for row in others)


@pytest.mark.parametrize("zone_key", ZONE_KEYS)
def test_the_names_layer_writes_every_city_of_the_picked_zone_or_its_first_one(zone_key):
    deck = zone_map(CONFIG, zone_key)
    names = layers(deck)[NAME_LAYER].data
    zone = next(zone for zone in ordered_zones(CONFIG) if zone.key == zone_key)
    cities = [city["name"] for city in zone.cities]
    picked = [row for row in layers(deck)[CITY_LAYER].data if row["zone"] == zone_key]
    zoom = deck.initial_view_state.zoom
    overlaps = [names_overlap(a, b, zoom) for n, a in enumerate(picked) for b in picked[n + 1:]]

    assert [row["city"] for row in names] == (cities[:1] if any(overlaps) else cities)


def test_close_names_leave_the_first_name_and_far_names_stay_all():
    config = {"zones": [{**zone_entry("A", "Alpha", []),
                         "cities": places([(50.0, 10.0), (50.1, 10.1), (45.0, 5.0)])},
                        {**zone_entry("B", "Beta", []),
                         "cities": places([(50.0, 10.0), (48.0, 12.0), (46.0, 8.0)])}]}

    close = layers(zone_map(config, "A"))[NAME_LAYER].data
    far = layers(zone_map(config, "B"))[NAME_LAYER].data

    assert [row["city"] for row in close] == ["C0"]
    assert [row["city"] for row in far] == ["C0", "C1", "C2"]
    assert len(layers(zone_map(config, "A"))[CITY_LAYER].data) == 6


def test_the_screen_place_puts_0_degrees_in_the_middle_of_the_world_and_north_up():
    middle = screen_place({"latitude": 0.0, "longitude": 0.0}, 0)
    north_east = screen_place({"latitude": 10.0, "longitude": 10.0}, 1)

    assert middle == pytest.approx((256.0, 256.0))
    assert north_east[0] > 512 and north_east[1] < 512


def test_only_the_city_layer_can_be_clicked_and_the_tooltip_names_city_and_zone():
    deck = zone_map(CONFIG, ZONE_KEYS[0])
    by_id = layers(deck)

    assert list(by_id) == [CITY_LAYER, NAME_LAYER]
    assert by_id[CITY_LAYER].pickable is True and by_id[CITY_LAYER].auto_highlight is True
    assert by_id[NAME_LAYER].pickable is False
    assert deck.map_style is None
    assert deck._tooltip == {"text": "{city}\n{label}"}


@pytest.mark.parametrize("zone_key", ZONE_KEYS)
def test_the_view_centre_lies_within_the_cities_of_the_picked_zone(zone_key):
    view = zone_map(CONFIG, zone_key).initial_view_state
    zone = next(zone for zone in ordered_zones(CONFIG) if zone.key == zone_key)
    north = [city["latitude"] for city in zone.cities]
    east = [city["longitude"] for city in zone.cities]

    assert min(north) <= view.latitude <= max(north)
    assert min(east) <= view.longitude <= max(east)
    assert MIN_ZOOM <= view.zoom <= MAX_ZOOM


def test_the_zoom_stays_in_its_range_for_close_and_for_far_cities():
    config = {"zones": [{**zone_entry("A", "Alpha", []),
                         "cities": places([(50.0, 10.0), (50.001, 10.001)])},
                        {**zone_entry("B", "Beta", []),
                         "cities": places([(-40.0, -120.0), (60.0, 150.0)])}]}

    assert zone_map(config, "A").initial_view_state.zoom == MAX_ZOOM
    assert zone_map(config, "B").initial_view_state.zoom == MIN_ZOOM


def test_a_clicked_city_gives_its_zone_and_an_empty_selection_gives_none():
    rows = layers(zone_map(CONFIG, ZONE_KEYS[0]))[CITY_LAYER].data
    selection = {"indices": {CITY_LAYER: [len(rows) - 1]}, "objects": {CITY_LAYER: [rows[-1]]}}

    assert zone_from_selection(selection) == ZONE_KEYS[-1]
    assert zone_from_selection({"indices": {}, "objects": {}}) is None
    assert zone_from_selection({}) is None


def test_the_zone_code_names_no_zone_and_does_not_import_streamlit():
    # The same check as test_the_loader_code_names_no_zone_and_does_not_import_streamlit of
    # tests/test_dashboard_loaders.py, with the countries and the cities too.
    config = load_config()
    names = [str(zone[key]) for zone in config["zones"] for key in ("key", "energy_charts")]
    names += [zone["weather_point"]["place"] for zone in config["zones"]]
    names += [zone["country"] for zone in config["zones"]]
    names += [city["name"] for zone in config["zones"] for city in zone["cities"]]

    text = ZONES_PATH.read_text(encoding="utf-8")

    found = [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)]
    assert found == []
    assert re.search(r"^\s*(import|from)\s+streamlit", text, flags=re.MULTILINE) is None
