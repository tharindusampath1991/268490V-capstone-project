"""Tests for the names of the zones on the dashboard page, src/epf/dashboard/zones.py.

They use small configs built here and the project config. No network and no
file under data/.
"""

import re

import pytest

from epf.config import REPO_ROOT, load_config, ordered_zones
from epf.dashboard.zones import zone_labels

ZONES_PATH = REPO_ROOT / "src" / "epf" / "dashboard" / "zones.py"


def zone_entry(key: str, country: str | None, cities: list[str], group: str = "core") -> dict:
    """One zone entry shaped like those in config/config.yaml, with places at 0 degrees."""
    entry = {"key": key, "holiday_country": "XX", "group": group,
             "cities": [{"name": name, "latitude": 0.0, "longitude": 0.0} for name in cities]}
    if country is not None:
        entry["country"] = country
    return entry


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

    with pytest.raises(ValueError, match="B shares its country"):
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
