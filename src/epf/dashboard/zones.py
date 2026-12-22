"""The names of the zones on the dashboard page, and the map of their cities.

Input: the config, with a country and main cities in each zone entry, each city
with its latitude in degrees north and its longitude in degrees east. Output:
one name per zone, by one rule for every zone, and a pydeck map of the cities
of every zone that shows the picked zone. A click on a city of the map gives
the key of its zone. The names and the places come from the config only, so
the code names no zone. No function imports streamlit, reads a data file or
writes a file.
"""

import math
from collections import Counter
from collections.abc import Mapping

import pydeck

from epf.config import ordered_zones

SEPARATOR = " – "       # between the country and the cities of a zone
CITIES_IN_NAME = 2

CITY_LAYER = "zone-cities"             # the layer id that a click on the map names
NAME_LAYER = "zone-city-names"
ACCENT = [255, 75, 75]                 # #FF4B4B, the primary colour of the default Streamlit theme
GREY = [158, 158, 158]                 # #9E9E9E
PICKED_RADIUS, OTHER_RADIUS = 7, 4     # pixels
NAME_SIZE, NAME_OFFSET = 13, 10        # pixels
MIN_ZOOM, MAX_ZOOM = 3, 4
WORLD_PIXELS = 512                     # the width of the world at zoom 0 in deck.gl
CHAR_WIDTH = 0.6                       # a guess of the mean width of a letter, in text sizes
NAME_HEIGHT = PICKED_RADIUS + NAME_OFFSET + NAME_SIZE   # pixels from a dot to the top of its name
TOOLTIP = {"text": "{city}\n{label}"}


def zone_labels(config: dict) -> dict[str, str]:
    """Return the name of each zone as the page shows it.

    Input: the dictionary returned by load_config.
    Output: the zone key to its name, in the order of ordered_zones. A zone
        that is the only zone of its country gets the name of the country. A
        zone that shares its country gets the country and its first two
        cities, such as "Country – First city, Second city".
    Raises ValueError, naming the zone key, when a zone has no country or no
        city. A zone without a city would leave the map with no place to show.
    """
    zones = ordered_zones(config)
    for zone in zones:
        if not zone.country:
            raise ValueError(f"Zone {zone.key} has no country in the config.")
        if not zone.cities:
            raise ValueError(f"Zone {zone.key} has no city in the config.")
    zones_per_country = Counter(zone.country for zone in zones)
    labels = {}
    for zone in zones:
        if zones_per_country[zone.country] == 1:
            labels[zone.key] = zone.country
            continue
        cities = ", ".join(city["name"] for city in zone.cities[:CITIES_IN_NAME])
        labels[zone.key] = f"{zone.country}{SEPARATOR}{cities}"
    return labels


def city_rows(config: dict, zone_key: str) -> list[dict]:
    """Return one row per city of every zone, for the layers of the zone map.

    Input: the config and the key of the picked zone.
    Output: rows in the order of ordered_zones and of the cities in each zone.
        A row holds the zone key, the zone name of zone_labels, the city name,
        its latitude in degrees north and longitude in degrees east, and its
        fill colour and radius in pixels: the accent and the larger radius for
        the cities of the picked zone, grey and the smaller radius for the others.
    """
    labels = zone_labels(config)
    rows = []
    for zone in ordered_zones(config):
        picked = zone.key == zone_key
        for city in zone.cities:
            rows.append({"zone": zone.key, "label": labels[zone.key], "city": city["name"],
                         "latitude": city["latitude"], "longitude": city["longitude"],
                         "fill": ACCENT if picked else GREY,
                         "radius": PICKED_RADIUS if picked else OTHER_RADIUS})
    return rows


def zone_view(rows: list[dict]) -> pydeck.ViewState:
    """Return the view of the map on some cities.

    Input: rows of city_rows, with latitude in degrees north and longitude in
        degrees east.
    Output: the view of pydeck.data_utils.compute_view on these cities: its
        centre is their mean place. Its zoom is held between MIN_ZOOM and
        MAX_ZOOM.
    """
    view = pydeck.data_utils.compute_view([[row["longitude"], row["latitude"]] for row in rows])
    view.zoom = min(max(view.zoom, MIN_ZOOM), MAX_ZOOM)
    return view


def screen_place(row: dict, zoom: float) -> tuple[float, float]:
    """Return the place of a city on the map in pixels, in the Web Mercator projection.

    Input: a row of city_rows, with latitude in degrees north and longitude in
        degrees east, and the zoom of the map.
    Output: (x, y) in pixels from the north-west corner of the world: x grows
        to the east and y to the south.
    """
    size = WORLD_PIXELS * 2 ** zoom
    north = math.radians(row["latitude"])
    x = (row["longitude"] + 180) / 360 * size
    y = (1 - math.log(math.tan(math.pi / 4 + north / 2)) / math.pi) / 2 * size
    return x, y


def names_overlap(first: dict, second: dict, zoom: float) -> bool:
    """Return whether the names of two cities would overlap on the map.

    Input: two rows of city_rows and the zoom of the map.
    Output: True when the boxes of the two names, each with the dot under it,
        overlap. A box is NAME_HEIGHT pixels high and as wide as its name,
        CHAR_WIDTH text sizes per letter.
    """
    (x1, y1), (x2, y2) = screen_place(first, zoom), screen_place(second, zoom)
    width = (len(first["city"]) + len(second["city"])) / 2 * CHAR_WIDTH * NAME_SIZE
    return abs(x1 - x2) < width and abs(y1 - y2) < NAME_HEIGHT


def named_cities(rows: list[dict], zoom: float) -> list[dict]:
    """Return the cities of a zone whose names the map writes.

    Input: the rows of city_rows of one zone, in the order of the config, and
        the zoom of the map.
    Output: every row when no two names overlap by names_overlap, else the
        first row only. The dots of every city stay on the map.
    """
    pairs = [(a, b) for number, a in enumerate(rows) for b in rows[number + 1:]]
    if any(names_overlap(a, b, zoom) for a, b in pairs):
        return rows[:1]
    return rows


def zone_map(config: dict, zone_key: str) -> pydeck.Deck:
    """Return the map of the cities of every zone, centred on the picked zone.

    Input: the config and the key of the picked zone.
    Output: a pydeck Deck with two layers. CITY_LAYER draws a dot per city of
        every zone, from city_rows, and can be clicked. NAME_LAYER writes the
        names of named_cities for the picked zone and cannot be clicked. The view
        is zone_view on the cities of the picked zone. map_style is None, so
        Streamlit picks the tiles of its theme. The tooltip names the city and
        its zone.
    """
    rows = city_rows(config, zone_key)
    picked = [row for row in rows if row["zone"] == zone_key]
    view = zone_view(picked)
    # pydeck reads a plain string as a JavaScript expression. A constant string is
    # written in inner quotes, which pydeck strips.
    cities = pydeck.Layer("ScatterplotLayer", data=rows, id=CITY_LAYER,
                          get_position=["longitude", "latitude"], get_fill_color="fill",
                          get_radius="radius", radius_units="'pixels'",
                          pickable=True, auto_highlight=True)
    names = pydeck.Layer("TextLayer", data=named_cities(picked, view.zoom), id=NAME_LAYER,
                         get_position=["longitude", "latitude"], get_text="city",
                         get_color=ACCENT, get_size=NAME_SIZE,
                         get_text_anchor="'middle'", get_alignment_baseline="'bottom'",
                         get_pixel_offset=[0, -NAME_OFFSET], character_set="'auto'",
                         pickable=False)
    return pydeck.Deck(layers=[cities, names], initial_view_state=view,
                       map_style=None, tooltip=TOOLTIP)


def zone_from_selection(selection: Mapping) -> str | None:
    """Return the zone key of the city that was clicked on the zone map.

    Input: the selection of the map, as st.pydeck_chart keeps it: a mapping
        with "objects", the rows that were picked per layer id.
    Output: the zone key of the first row of CITY_LAYER, or None when no city
        was picked.
    """
    picked = selection.get("objects", {}).get(CITY_LAYER, [])
    return picked[0]["zone"] if picked else None
