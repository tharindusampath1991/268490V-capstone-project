"""The names of the zones on the dashboard page.

Input: the config, with a country and main cities in each zone entry. Output:
one name per zone, by one rule for every zone. The names come from the config
only, so the code names no zone. No function imports streamlit, reads a data
file or writes a file.
"""

from collections import Counter

from epf.config import ordered_zones

SEPARATOR = " – "       # between the country and the cities of a zone
CITIES_IN_NAME = 2


def zone_labels(config: dict) -> dict[str, str]:
    """Return the name of each zone as the page shows it.

    Input: the dictionary returned by load_config.
    Output: the zone key to its name, in the order of ordered_zones. A zone
        that is the only zone of its country gets the name of the country. A
        zone that shares its country gets the country and its first two
        cities, such as "Country – First city, Second city".
    Raises ValueError when a zone has no country, and when a zone that
        shares its country has no city.
    """
    zones = ordered_zones(config)
    for zone in zones:
        if not zone.country:
            raise ValueError(f"Zone {zone.key} has no country in the config.")
    zones_per_country = Counter(zone.country for zone in zones)
    labels = {}
    for zone in zones:
        if zones_per_country[zone.country] == 1:
            labels[zone.key] = zone.country
            continue
        if not zone.cities:
            raise ValueError(f"Zone {zone.key} shares its country and has no city in the config.")
        cities = ", ".join(city["name"] for city in zone.cities[:CITIES_IN_NAME])
        labels[zone.key] = f"{zone.country}{SEPARATOR}{cities}"
    return labels
