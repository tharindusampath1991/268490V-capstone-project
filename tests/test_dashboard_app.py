"""Tests for the dashboard page, src/epf/dashboard/app.py.

Streamlit's AppTest runs the page file inside the test process, as the script
__main__, without a server and without a browser. A test hands the page its
config by replacing epf.config.load_config: the page imports that name anew on
every run, so it gets the replacement.

The config is the project config with its forecast, live and results folders
under tmp_path. Every file is built here by hand: small live files with their
status file, small saved forecast files and a small quantile results file. No
test uses the network or opens a file under data/. Frames have a UTC index, a
delivery day is a day in market time, Europe/Berlin, and prices are in EUR/MWh.
The layout of the page has no test.
"""

import ast
import json
import re
import sys
import tomllib
from datetime import date, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")   # draws to memory, so no window opens

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
import streamlit
from streamlit.testing.v1 import AppTest

from epf.config import REPO_ROOT, load_config, ordered_zones
from epf.dashboard import charts
from epf.dashboard.app import TABLE_WORDS, TABLES
from epf.dashboard.loaders import read_live, split_days
from epf.dashboard.zones import zone_labels
from epf.data.market_time import hourly_index, quarter_hour_index
from epf.data.splits import TEST, VALIDATION
from epf.evaluation.backtest import ACTUAL, EXPERIMENTS, FORECAST
from epf.evaluation.quantiles import KIND
from epf.evaluation.results import append_rows, results_path, write_forecasts
from epf.live.tables import FORECASTS_FOLDER, STATUS_FILE

APP_PATH = REPO_ROOT / "src" / "epf" / "dashboard" / "app.py"
STREAMLIT_CONFIG = REPO_ROOT / ".streamlit" / "config.toml"
GUARD = 'if __name__ == "__main__":\n    main()\n'
TIMEOUT = 120           # seconds for one run of the page. The first run imports its modules.

CONFIG = load_config()
MARKET_TZ = CONFIG["market"]["timezone"]
ZONES = [zone.key for zone in ordered_zones(CONFIG)]
ZONE, OTHER_ZONE, THIRD_ZONE = ZONES[:3]
LABELS = zone_labels(CONFIG)                               # zone key to its name on the page
CODES = [str(zone[key]) for zone in CONFIG["zones"] for key in ("key", "energy_charts")]
LIVE_MODEL = CONFIG["live"]["model"]
INTERVALS = CONFIG["dashboard"]["intervals"]
MODELS = CONFIG["backtest"]["test_models"]
FIRST_MODEL = MODELS[0]                                    # the model picker opens with it
BANDED = next(model for model in MODELS if model in INTERVALS)
QUANTILE_COLUMNS = [f"quantile_{level:g}" for level in CONFIG["backtest"]["quantile_levels"]]
MAKE_INDEX = {"H": hourly_index, "Q": quarter_hour_index}
UNITS_PER_HOUR = {"H": 1, "Q": 4}
HOURS = CONFIG["dashboard"]["default_hours"]
SAVED_DAY = split_days(CONFIG, VALIDATION)[0]              # the day picker opens with it
LIVE_DAY = date(2026, 12, 22)
LONG_DAY = date(2026, 10, 25)                              # 25 hours in market time
REASON = ("13 whole days of prices stand after the newest empty price that could not be filled, "
          "and 14 are needed.")
FILLED_DAYS = "2026-11-20 2026-12-19"                      # as status.csv names two days
LAG_DAYS = CONFIG["models"]["naive"]["lag_days"]           # the lag of the fill of a price
NEXT_DAY, SAVED_DAYS = 0, 1                                # the places of the two tabs
RANK, TIME = "Rank", "Time, market time"                   # columns of the cheapest table
PREDICTED, REAL = "Forecast, EUR/MWh", "Actual price, EUR/MWh"
WIDGETS = {"zone": "selectbox", "table": "radio", "hours": "slider",   # key to kind of widget
           "split": "selectbox", "day": "selectbox", "model": "selectbox"}


@pytest.fixture(autouse=True)
def leave_the_process_as_it_was():
    """Close the figures of a test and put back the main module of the process.

    A run of AppTest leaves the module of the page under sys.modules["__main__"].
    The tests after this file get back the one that was there.
    """
    main_module = sys.modules["__main__"]
    yield
    plt.close("all")
    sys.modules["__main__"] = main_module


def tmp_config(tmp_path: Path) -> dict:
    """The project config with its forecast, live and results folders under tmp_path."""
    folders = {key: str(tmp_path / key) for key in ("forecasts", "live", "results")}
    return {**CONFIG, "paths": {**CONFIG["paths"], **folders}}


def run_page(monkeypatch, config: dict) -> AppTest:
    """Run the page file once, with a config in the place of the project config."""
    monkeypatch.setattr("epf.config.load_config", lambda: config)
    return AppTest.from_file(str(APP_PATH), default_timeout=TIMEOUT).run()


def errors(page: AppTest) -> list[str]:
    """The messages of the exceptions that a run of the page showed."""
    return [error.value for error in page.exception]


def lines(block) -> list[str]:
    """Every line of text of the page or of one tab: plain lines, notes and warnings."""
    return [element.value for kind in (block.markdown, block.info, block.warning)
            for element in kind]


def name(zone: str) -> str:
    """The name of a zone on the page."""
    return LABELS[zone]


def codes_in(text: str) -> list[str]:
    """The zone codes and the table letters H and Q that stand as words in a text."""
    found = [code for code in CODES if re.search(rf"\b{re.escape(code)}\b", text)]
    return found + re.findall(r"\b[HQ]\b", text)


def lines_with(block, *parts: str) -> list[str]:
    """The lines of a block that hold every one of the given parts."""
    return [line for line in lines(block) if all(part in line for part in parts)]


def headlines(block) -> list[str]:
    """The headlines of the page or of one tab."""
    return [headline.value for headline in block.subheader]


def tiles(block) -> list[tuple[str, str, str]]:
    """The tiles of the page or of one tab: the label, the large text and the small text."""
    return [(tile.label, tile.value, tile.delta) for tile in block.metric]


def pick(page: AppTest, **values) -> AppTest:
    """Set widgets by their key, as a visitor would, and run the page again."""
    for key, value in values.items():
        getattr(page, WIDGETS[key])(key=key).set_value(value)
    return page.run()


def moment(day: date) -> pd.Timestamp:
    """00:00 market time on a day."""
    return pd.Timestamp(day, tz=MARKET_TZ)


def day_index(experiment: str, first: date, last: date) -> pd.DatetimeIndex:
    """The market time units of the days first to last, in UTC."""
    return MAKE_INDEX[experiment](moment(first), moment(last + timedelta(days=1)))


def point_frame(index: pd.DatetimeIndex, level: float = 50.0) -> pd.DataFrame:
    """A point forecast file: a forecast that rises by 1 per unit and the actual price 3 above."""
    forecast = level + np.arange(len(index), dtype=float)
    return pd.DataFrame({FORECAST: forecast, ACTUAL: forecast + 3.0}, index=index)


def quantile_frame(index: pd.DatetimeIndex, level: float = 50.0) -> pd.DataFrame:
    """A quantile file: five levels 10 apart around the same rising line, and an actual price."""
    middle = level + np.arange(len(index), dtype=float)
    columns = {name: middle + 10.0 * (place - 2) for place, name in enumerate(QUANTILE_COLUMNS)}
    return pd.DataFrame({**columns, ACTUAL: middle + 3.0}, index=index)


def live_frame(experiment: str, day: date, level: float = 50.0) -> pd.DataFrame:
    """A live forecast file: the five quantile columns on the units of D, and no actual price."""
    return quantile_frame(day_index(experiment, day, day), level).drop(columns=ACTUAL)


def save(config: dict, name: str, experiment: str, split: str, zone: str,
         frame: pd.DataFrame) -> None:
    """Write a forecast file where the backtest and the interval commands write theirs."""
    write_forecasts(Path(config["paths"]["forecasts"]), name, experiment, split, zone, frame)


def status_row(zone: str, made: bool = True, reason: str = "", late: bool = False,
               filled_units: int | str = 0, filled_days: str = "", **groups) -> dict:
    """One row of a status file, with the forecast groups that the caller names."""
    return {"zone": zone, "made": made, "reason": reason,
            "context_start": "2026-09-29T00:00:00+02:00", "context_days": 84,
            "filled_units": filled_units, "filled_days": filled_days, **groups,
            "run_utc": "2026-12-21T09:30:00+00:00", "after_gate_closure": late}


def save_live(config: dict, experiment: str, day: date, rows: list[dict],
              frames: dict[str, pd.DataFrame]) -> Path:
    """Write the status file and the forecast files of one live day, and return its folder."""
    folder = (Path(config["paths"]["live"]) / FORECASTS_FOLDER / LIVE_MODEL / experiment
              / day.isoformat())
    folder.mkdir(parents=True)
    text = pd.DataFrame(rows).to_csv(index=False, lineterminator="\n")
    (folder / STATUS_FILE).write_bytes(text.encode("utf-8"))
    for zone, frame in frames.items():
        frame.to_parquet(folder / f"{zone}.parquet")
    return folder


def save_coverage(config: dict) -> None:
    """Write one test-day row per interval name, table and zone to the quantile results file."""
    rows = [{"run_started_utc": "2026-12-19T15:00:00Z", "model": name, "split": TEST,
             "experiment": experiment, "zone": zone, "mean_pinball": 5.0, "coverage_50": 0.4585,
             "width_50": 20.0, "coverage_90": 0.8714, "width_90": 60.0}
            for name in INTERVALS.values() for experiment in MAKE_INDEX for zone in ZONES]
    append_rows(results_path(Path(config["paths"]["results"]), KIND, "core"), pd.DataFrame(rows))


def zone_level(zone: str) -> float:
    """The first forecast price of a zone in the files of fill: 100, 200 and so on."""
    return 100.0 * (ZONES.index(zone) + 1)


def fill(config: dict) -> None:
    """Write a live day and a saved day for every zone on both tables, and the coverage rows.

    The saved day is the first validation day, for the first model of the model
    picker and for a model with saved quantiles. Every zone has its own price level.
    """
    for experiment in MAKE_INDEX:
        save_live(config, experiment, LIVE_DAY,
                  [status_row(zone, first_group=0, second_group="no data in the window")
                   for zone in ZONES],
                  {zone: live_frame(experiment, LIVE_DAY, zone_level(zone)) for zone in ZONES})
        index = day_index(experiment, SAVED_DAY, SAVED_DAY + timedelta(days=1))
        for zone in ZONES:
            points = point_frame(index, zone_level(zone))
            save(config, FIRST_MODEL, experiment, VALIDATION, zone, points)
            save(config, BANDED, experiment, VALIDATION, zone, points)
            save(config, INTERVALS[BANDED], experiment, VALIDATION, zone,
                 quantile_frame(index, zone_level(zone)))
    save_coverage(config)


def files_under(folder: Path) -> dict[Path, bytes]:
    """Every file under a folder with its content."""
    return {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def table_of(block) -> pd.DataFrame:
    """The one table of a tab: its cheapest market time units."""
    assert len(block.dataframe) == 1
    return block.dataframe[0].value


# Nothing is saved yet.

def test_with_empty_folders_the_page_says_that_no_live_forecast_exists_yet(tmp_path, monkeypatch):
    page = run_page(monkeypatch, tmp_config(tmp_path))

    assert errors(page) == []
    assert [tab.label for tab in page.tabs] == ["Next day", "Saved days"]
    next_day, saved_days = page.tabs[NEXT_DAY], page.tabs[SAVED_DAYS]
    assert len(lines_with(next_day, "No live forecast exists yet", f"{TABLE_WORDS['H']} table",
                          "python -m epf.live.update")) == 1
    assert len(lines_with(saved_days, "No saved forecast exists")) == 1
    assert len(page.image) == 0 and len(page.dataframe) == 0
    assert list(tmp_path.rglob("*")) == []


def test_the_caption_says_that_the_page_only_reads_files(tmp_path, monkeypatch):
    page = run_page(monkeypatch, tmp_config(tmp_path))

    assert len(page.title) == 1
    assert len(page.main.caption) == 1
    assert "only reads" in page.main.caption[0].value


# The sidebar.

def test_the_zone_picker_names_one_zone_per_option_in_the_order_of_ordered_zones(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    # The first zone of the file moves to the group extra, so ordered_zones puts it last.
    config["zones"] = [{**CONFIG["zones"][0], "group": "extra"}, *CONFIG["zones"][1:]]
    in_order = [zone.key for zone in ordered_zones(config)]

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    assert in_order == [*ZONES[1:], ZONES[0]] and len(in_order) == 7
    options = page.sidebar.selectbox(key="zone").options
    assert options == [name(zone) for zone in in_order]
    assert [option for option in options if codes_in(option)] == []
    # The picker shows the name and holds the zone key.
    assert page.selectbox(key="zone").value == in_order[0]


def test_the_table_picker_has_the_experiments_of_the_backtest(tmp_path, monkeypatch):
    page = run_page(monkeypatch, tmp_config(tmp_path))

    table = page.sidebar.radio(key="table")
    assert table.value == "H"
    assert table.options == ["Hourly", "15 minutes"]
    assert len(table.options) == len(EXPERIMENTS)


def test_the_hours_slider_runs_from_1_to_max_hours_and_opens_at_default_hours(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    config["dashboard"] = {**CONFIG["dashboard"], "default_hours": 3, "max_hours": 9}

    slider = run_page(monkeypatch, config).sidebar.slider(key="hours")

    assert (slider.min, slider.max, slider.value) == (1, 9, 3)

    slider = run_page(monkeypatch, tmp_config(tmp_path)).slider(key="hours")

    assert (slider.min, slider.max, slider.value) == (1, CONFIG["dashboard"]["max_hours"], HOURS)


def map_view(page: AppTest) -> tuple[float, float]:
    """The centre of the zone map of a run, (degrees north, degrees east)."""
    view = json.loads(page.sidebar.get("deck_gl_json_chart")[0].proto.json)["initialViewState"]
    return view["latitude"], view["longitude"]


def test_the_sidebar_has_one_zone_map_with_its_caption_on_the_picked_zone(tmp_path, monkeypatch):
    page = run_page(monkeypatch, tmp_config(tmp_path))

    assert errors(page) == []
    assert len(page.get("deck_gl_json_chart")) == 1
    zone_map = page.sidebar.get("deck_gl_json_chart")[0]
    assert zone_map.key == f"zone_map_{ZONE}"
    assert [layer["id"] for layer in json.loads(zone_map.proto.json)["layers"]] == [
        "zone-cities", "zone-city-names"]
    assert [caption.value for caption in page.sidebar.caption] == [
        "Click a city to pick its zone. Map tiles © CARTO, © OpenStreetMap."]
    zone = next(zone for zone in ordered_zones(CONFIG) if zone.key == ZONE)
    north, east = map_view(page)
    assert min(city["latitude"] for city in zone.cities) <= north
    assert north <= max(city["latitude"] for city in zone.cities)
    assert min(city["longitude"] for city in zone.cities) <= east
    assert east <= max(city["longitude"] for city in zone.cities)


def test_the_zone_map_moves_to_the_zone_that_the_picker_holds(tmp_path, monkeypatch):
    page = run_page(monkeypatch, tmp_config(tmp_path))
    first = map_view(page)

    page = pick(page, zone=OTHER_ZONE)

    assert errors(page) == []
    assert len(page.get("deck_gl_json_chart")) == 1
    assert map_view(page) != first
    # A new key per zone builds a new map, so no selection of the old map stays on it.
    assert page.sidebar.get("deck_gl_json_chart")[0].key == f"zone_map_{OTHER_ZONE}"


def pick_on_map_script(selection: dict) -> None:
    """A page that runs the callback of the zone map on one selection and writes the zone."""
    from types import SimpleNamespace

    import streamlit as st

    from epf.dashboard.app import pick_zone_on_map

    st.session_state.setdefault("zone", "as before")
    st.session_state["a_map"] = SimpleNamespace(selection=selection)
    pick_zone_on_map("a_map")
    st.write(st.session_state["zone"])


@pytest.mark.parametrize("picked", [True, False])
def test_a_click_on_a_city_sets_the_zone_picker_and_an_empty_selection_leaves_it(picked):
    row = {"zone": OTHER_ZONE, "label": name(OTHER_ZONE), "city": "a city"}
    objects = {"zone-cities": [row]} if picked else {}
    selection = {"indices": {"zone-cities": [0]} if picked else {}, "objects": objects}

    page = AppTest.from_function(pick_on_map_script, default_timeout=TIMEOUT,
                                 kwargs={"selection": selection}).run()

    assert errors(page) == []
    assert page.markdown[0].value == (OTHER_ZONE if picked else "as before")


# Every zone on both tables.

@pytest.mark.parametrize("experiment", list(EXPERIMENTS))
def test_every_zone_shows_its_own_forecast_on_both_tabs(tmp_path, monkeypatch, experiment):
    config = tmp_config(tmp_path)
    fill(config)
    page = run_page(monkeypatch, config)
    units = HOURS * UNITS_PER_HOUR[experiment]

    for zone in ZONES:
        page = pick(page, zone=zone, table=experiment)

        assert errors(page) == [], zone
        for tab in (page.tabs[NEXT_DAY], page.tabs[SAVED_DAYS]):
            assert len(tab.image) == 1, zone
            cheapest = table_of(tab)
            assert len(cheapest) == units, zone
            # The files rise by 1 per unit from the level of the zone, so the first units
            # of the day are the cheapest ones.
            assert list(cheapest[PREDICTED]) == [zone_level(zone) + n for n in range(units)]
        assert len(lines_with(page.tabs[NEXT_DAY], name(zone), f"{TABLE_WORDS[experiment]} table",
                              "test days")) == 1, zone
    assert plt.get_fignums() == []


@pytest.mark.parametrize("experiment", list(EXPERIMENTS))
def test_the_page_shows_the_names_of_zone_and_table_and_no_zone_code_or_table_letter(
        tmp_path, monkeypatch, experiment):
    config = tmp_config(tmp_path)
    fill(config)
    draw, titles = charts.forecast_figure, []

    def noting(frame, picked, title, *args, **options):
        """Stand in for forecast_figure: note the title, then draw the figure."""
        titles.append(title)
        return draw(frame, picked, title, *args, **options)

    monkeypatch.setattr("epf.dashboard.charts.forecast_figure", noting)
    page = run_page(monkeypatch, config)

    for zone in ZONES:
        titles.clear()
        page = pick(page, zone=zone, table=experiment)

        assert errors(page) == [], zone
        assert len(titles) == 2, zone                       # one chart on each tab
        assert all(title.startswith(f"{name(zone)} · {TABLES[experiment]} · ")
                   for title in titles), zone
        assert len(headlines(page)) == 2 and len(tiles(page)) == 6, zone
        shown = [*lines(page), *titles, *headlines(page), *(" ".join(tile) for tile in tiles(page))]
        assert [text for text in shown if codes_in(text)] == [], zone


# The headline and the three tiles above the chart.

@pytest.mark.parametrize("experiment, step, unit, last", [
    ("H", "Hourly", "hour", "23:00"), ("Q", "15 minutes", "quarter-hour", "23:45")])
def test_both_tabs_answer_first_with_a_headline_and_three_tiles_for_every_zone(
        tmp_path, monkeypatch, experiment, step, unit, last):
    config = tmp_config(tmp_path)
    fill(config)
    page = run_page(monkeypatch, config)
    steps = 24 * UNITS_PER_HOUR[experiment] - 1            # the files rise by 1 per unit

    for zone in ZONES:
        page = pick(page, zone=zone, table=experiment)

        assert errors(page) == [], zone
        low = zone_level(zone)
        # The live day is in winter time and the saved day in summer time.
        for tab, day, clock in ((page.tabs[NEXT_DAY], "Tuesday 22 December 2026", "CET"),
                                (page.tabs[SAVED_DAYS], "Tuesday 23 June 2026", "CEST")):
            assert headlines(tab) == [f"{name(zone)} · {day} · {step}"], zone
            assert tiles(tab) == [
                (f"Cheapest {unit}", f"00:00 {clock}", f"{low:.2f} EUR/MWh"),
                (f"Most expensive {unit}", f"{last} {clock}", f"{low + steps:.2f} EUR/MWh"),
                ("Average of the day", f"{low + steps / 2:.2f}", "EUR/MWh")], zone


def test_the_headline_and_the_tiles_stand_above_the_chart_on_both_tabs(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    fill(config)

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    for tab in (page.tabs[NEXT_DAY], page.tabs[SAVED_DAYS]):
        answer = [node.type for node in tab if node.type in ("subheader", "metric", "image")]
        assert answer == ["subheader", "metric", "metric", "metric", "image"]


def test_the_tiles_of_the_day_of_25_hours_keep_the_two_hours_at_two_apart(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    live = live_frame("H", LONG_DAY)
    live.iloc[2] = -80.0                                   # 02:00 summer time
    live.iloc[3] = 900.0                                   # 02:00 winter time, one hour later
    save_live(config, "H", LONG_DAY, [status_row(ZONE)], {ZONE: live})
    saved = point_frame(day_index("H", LONG_DAY, LONG_DAY))
    saved.iloc[2] = 900.0
    saved.iloc[3] = -80.0
    save(config, FIRST_MODEL, "H", TEST, ZONE, saved)
    assert len(live) == len(saved) == 25
    # The other 23 units rise by 1 per unit from 50, without the units 2 and 3.
    mean = (sum(50 + n for n in range(25) if n not in (2, 3)) + 900 - 80) / 25

    page = pick(pick(run_page(monkeypatch, config), split=TEST), day=LONG_DAY)

    assert errors(page) == []
    for tab, cheapest, most_expensive in ((page.tabs[NEXT_DAY], "02:00 CEST", "02:00 CET"),
                                          (page.tabs[SAVED_DAYS], "02:00 CET", "02:00 CEST")):
        assert headlines(tab) == [f"{name(ZONE)} · Sunday 25 October 2026 · Hourly"]
        assert tiles(tab) == [("Cheapest hour", cheapest, "-80.00 EUR/MWh"),
                              ("Most expensive hour", most_expensive, "900.00 EUR/MWh"),
                              ("Average of the day", f"{mean:.2f}", "EUR/MWh")]


def test_the_tiles_of_saved_days_show_the_forecast_and_not_the_actual_price(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    saved = point_frame(day_index("H", SAVED_DAY, SAVED_DAY))
    saved[ACTUAL] = saved[ACTUAL].to_numpy()[::-1] * 10    # other hours and other prices
    save(config, FIRST_MODEL, "H", VALIDATION, ZONE, saved)

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    assert tiles(page.tabs[SAVED_DAYS]) == [
        ("Cheapest hour", "00:00 CEST", "50.00 EUR/MWh"),
        ("Most expensive hour", "23:00 CEST", "73.00 EUR/MWh"),
        ("Average of the day", "61.50", "EUR/MWh")]


# The tab Next day.

def test_next_day_shows_the_status_the_chart_the_cheapest_units_and_the_coverage(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    fill(config)

    tab = run_page(monkeypatch, config).tabs[NEXT_DAY]

    # The run time of the status row is 09:30 UTC, which is 10:30 in market time.
    assert len(lines_with(tab, str(LIVE_DAY), LIVE_MODEL, "2026-12-21 10:30")) == 1
    assert len(lines_with(tab, "84 days", "2026-09-29")) == 1
    # One line per forecast group of the status row, with its value as the file holds it.
    assert len(lines_with(tab, "first_group", ": 0")) == 1
    assert len(lines_with(tab, "second_group", "no data in the window")) == 1
    assert lines_with(tab, "gate closure") == []
    assert len(tab.image) == 1
    cheapest = table_of(tab)
    assert list(cheapest.columns) == [RANK, TIME, PREDICTED]
    # The file rises by 1 per unit, so the rank order is the order of the day.
    assert list(cheapest[RANK]) == list(range(1, HOURS + 1))
    assert list(cheapest[TIME]) == list(day_index("H", LIVE_DAY, LIVE_DAY)[:HOURS])
    assert str(cheapest[TIME].dt.tz) == MARKET_TZ
    assert cheapest[TIME].iloc[0].tzname() == "CET"
    assert list(cheapest[PREDICTED]) == [100.0 + n for n in range(HOURS)]
    assert [caption.value for caption in tab.caption] == ["Click a column header to sort."]
    coverage = lines_with(tab, "test days", INTERVALS[LIVE_MODEL])
    assert len(coverage) == 1
    assert f"for {name(ZONE)} on the hourly table " in coverage[0]
    assert "45.9%" in coverage[0] and "87.1%" in coverage[0]
    assert "50% band" in coverage[0] and "90% band" in coverage[0]


def test_next_day_shows_the_newest_live_day_and_reads_the_files_again_on_every_run(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    older, newer = LIVE_DAY - timedelta(days=1), LIVE_DAY + timedelta(days=1)
    for day, level in ((LIVE_DAY, 300.0), (older, 200.0)):
        save_live(config, "H", day, [status_row(ZONE)], {ZONE: live_frame("H", day, level)})

    page = run_page(monkeypatch, config)

    assert len(lines_with(page.tabs[NEXT_DAY], f"Delivery day **{LIVE_DAY}**")) == 1
    assert table_of(page.tabs[NEXT_DAY])[PREDICTED].iloc[0] == 300.0

    # The update job ran again, for the next day. The page keeps nothing from its last run.
    save_live(config, "H", newer, [status_row(ZONE)], {ZONE: live_frame("H", newer, 400.0)})
    page = page.run()

    assert errors(page) == []
    assert len(lines_with(page.tabs[NEXT_DAY], f"Delivery day **{newer}**")) == 1
    assert table_of(page.tabs[NEXT_DAY])[PREDICTED].iloc[0] == 400.0


def test_a_run_after_the_gate_closure_is_named(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY, [status_row(ZONE, late=True)],
              {ZONE: live_frame("H", LIVE_DAY)})

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    late = lines_with(page.tabs[NEXT_DAY], "after the gate closure")
    assert len(late) == 1
    assert f"{CONFIG['live']['gate_closure_hour']}:00" in late[0]
    assert "No price of the delivery day" in late[0]
    assert len(page.tabs[NEXT_DAY].image) == 1


def test_a_run_before_the_gate_closure_is_not_named_when_the_status_holds_it_as_text(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    # One empty cell turns the column into text, so the row of the zone holds "False".
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE), {**status_row(OTHER_ZONE), "after_gate_closure": ""}],
              {ZONE: live_frame("H", LIVE_DAY), OTHER_ZONE: live_frame("H", LIVE_DAY)})

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    assert len(page.tabs[NEXT_DAY].image) == 1
    assert lines_with(page.tabs[NEXT_DAY], "gate closure") == []

    page = pick(page, zone=OTHER_ZONE)                    # the empty cell is no late run either

    assert errors(page) == []
    assert lines_with(page.tabs[NEXT_DAY], "gate closure") == []


def test_a_run_after_the_gate_closure_is_named_when_the_status_holds_it_as_text(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    # One empty cell turns the column into text, so the row of the zone holds "True".
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE, late=True), {**status_row(OTHER_ZONE), "after_gate_closure": ""}],
              {ZONE: live_frame("H", LIVE_DAY)})
    assert read_live(config, "H", LIVE_DAY, ZONE)[1]["after_gate_closure"] == "True"

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    assert len(lines_with(page.tabs[NEXT_DAY], "after the gate closure")) == 1
    assert len(page.tabs[NEXT_DAY].image) == 1


@pytest.mark.parametrize("other_cell, count", [(0, 96), ("", "96")], ids=["number", "text"])
def test_next_day_names_the_filled_prices_their_days_the_lag_and_the_assumption(
        tmp_path, monkeypatch, other_cell, count):
    config = tmp_config(tmp_path)
    # An empty cell in the row of another zone turns the count of this zone into the text "96".
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE, filled_units=96, filled_days=FILLED_DAYS),
               status_row(OTHER_ZONE, filled_units=other_cell)],
              {ZONE: live_frame("H", LIVE_DAY)})
    assert read_live(config, "H", LIVE_DAY, ZONE)[1]["filled_units"] == count

    page = run_page(monkeypatch, config)

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert len(tab.info) == 1
    note = tab.info[0].value
    assert "96 filled prices," in note
    assert "2026-11-20, 2026-12-19." in note
    assert f"replaced by the price {LAG_DAYS} days before it." in note
    assert "assumption" in note and "as if it were a real price" in note
    assert "No forecast of the backtest was made this way." in note
    assert len(tab.image) == 1 and len(tab.dataframe) == 1


def test_the_note_on_one_filled_price_names_one_price_one_day_and_the_lag_of_the_config(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    config["models"] = {**CONFIG["models"], "naive": {**CONFIG["models"]["naive"], "lag_days": 3}}
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE, filled_units=1, filled_days="2026-12-19")],
              {ZONE: live_frame("H", LIVE_DAY)})

    page = run_page(monkeypatch, config)

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert LAG_DAYS != 3
    assert len(tab.info) == 1
    note = tab.info[0].value
    assert note.startswith("The model read 1 filled price, on 2026-12-19. ")
    assert "replaced by the price 3 days before it." in note
    assert f"{LAG_DAYS} days" not in note


@pytest.mark.parametrize("cell, other_cell, read", [(0, 0, 0), (0, "", "0"), ("", 0, "")],
                         ids=["the number 0", "the text 0", "an empty cell"])
def test_next_day_has_no_note_on_filled_prices_when_the_model_read_none(
        tmp_path, monkeypatch, cell, other_cell, read):
    config = tmp_config(tmp_path)
    # The cells of a column are numbers when every row holds one, and text when one is empty.
    rows = [status_row(ZONE, filled_units=cell), status_row(OTHER_ZONE, filled_units=other_cell)]
    save_live(config, "H", LIVE_DAY, rows, {ZONE: live_frame("H", LIVE_DAY)})
    row = read_live(config, "H", LIVE_DAY, ZONE)[1]
    assert row["filled_units"] == read and type(row["filled_units"]) is type(read)

    page = run_page(monkeypatch, config)

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert len(tab.info) == 0
    assert lines_with(tab, "filled") == []
    assert len(tab.image) == 1 and len(tab.dataframe) == 1


def test_a_status_file_without_the_fill_columns_shows_the_forecast_and_no_note(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    # The columns of a status file that the update job wrote before it filled prices.
    columns = ["zone", "made", "reason", "context_start", "context_days", "load_forecast",
               "wind_forecast", "solar_forecast", "run_utc", "after_gate_closure"]
    row = status_row(ZONE, load_forecast=0, wind_forecast=2, solar_forecast=24)
    save_live(config, "H", LIVE_DAY, [{name: row[name] for name in columns}],
              {ZONE: live_frame("H", LIVE_DAY)})
    save(config, FIRST_MODEL, "H", VALIDATION, ZONE, point_frame(day_index("H", SAVED_DAY,
                                                                           SAVED_DAY)))
    assert list(read_live(config, "H", LIVE_DAY, ZONE)[1]) == columns

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    tab = page.tabs[NEXT_DAY]
    assert len(lines_with(tab, "84 days", "2026-09-29")) == 1
    assert [line.split("`")[1] for line in lines_with(tab, "Input")] == columns[5:8]
    assert len(lines_with(tab, "solar_forecast", ": 24")) == 1
    assert len(tab.info) == 0
    assert lines_with(tab, "filled") == []
    assert len(tab.image) == 1 and len(tab.dataframe) == 1
    assert len(page.tabs[SAVED_DAYS].image) == 1 and len(page.tabs[SAVED_DAYS].dataframe) == 1


def test_a_status_file_with_the_fill_columns_writes_neither_of_them_as_an_input(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE, filled_units=96, filled_days=FILLED_DAYS, load_forecast=0,
                          wind_forecast=2, solar_forecast=24)],
              {ZONE: live_frame("H", LIVE_DAY)})

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    inputs = lines_with(page.tabs[NEXT_DAY], "Input")
    assert [line.split("`")[1] for line in inputs] == ["load_forecast", "wind_forecast",
                                                       "solar_forecast"]


# The note under the coverage line, on an input of the delivery day that was empty.

def coverage_notes(tab) -> list[str]:
    """The notes of a tab that say that the measured coverage may not hold."""
    return [note.value for note in tab.info if "coverage may not hold" in note.value]


def in_page_order(block) -> list[str]:
    """The plain lines, notes and warnings of a block, in the order of the page."""
    return [node.value for node in block if node.type in ("markdown", "info", "warning")]


@pytest.mark.parametrize("other_cell, count", [(0, 24), ("", "24")], ids=["number", "text"])
def test_next_day_says_under_the_coverage_line_which_input_of_the_day_was_empty(
        tmp_path, monkeypatch, other_cell, count):
    config = tmp_config(tmp_path)
    # An empty cell in the row of another zone turns the count of this zone into the text "24".
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE, first_group=0, second_group=24),
               status_row(OTHER_ZONE, first_group=0, second_group=other_cell)],
              {ZONE: live_frame("H", LIVE_DAY)})
    save_coverage(config)
    row = read_live(config, "H", LIVE_DAY, ZONE)[1]
    assert row["second_group"] == count and type(row["second_group"]) is type(count)

    page = run_page(monkeypatch, config)

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    notes = coverage_notes(tab)
    assert len(notes) == 1
    assert notes[0].startswith("The measured coverage may not hold for this forecast: ")
    assert "at least one empty value of the delivery day in `second_group`," in notes[0]
    assert "first_group" not in notes[0]
    assert "on the test days the model had its inputs wherever the frozen tables hold them" in (
        notes[0])
    # The coverage line stands right above the note, and the note is the last line of the tab.
    coverage_line, last = in_page_order(tab)[-2:]
    assert "test days" in coverage_line and INTERVALS[LIVE_MODEL] in coverage_line
    assert last == notes[0]
    assert coverage_notes(page.tabs[SAVED_DAYS]) == []


def test_the_note_names_every_input_with_a_count_above_0_in_one_sentence(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE, first_group=24, second_group=0, third_group=2,
                          fourth_group="no data in the window")],
              {ZONE: live_frame("H", LIVE_DAY)})
    save_coverage(config)

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    notes = coverage_notes(page.tabs[NEXT_DAY])
    assert len(notes) == 1
    assert "in `first_group`, `third_group`," in notes[0]
    assert "second_group" not in notes[0] and "fourth_group" not in notes[0]
    assert notes[0].count(".") == 1 and notes[0].endswith(".")


@pytest.mark.parametrize("other_cell, read", [(0, 0), ("", "0")], ids=["number", "text"])
def test_next_day_has_no_note_under_the_coverage_line_when_every_input_has_the_count_0(
        tmp_path, monkeypatch, other_cell, read):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE, first_group=0, second_group=0),
               status_row(OTHER_ZONE, first_group=other_cell, second_group=other_cell)],
              {ZONE: live_frame("H", LIVE_DAY)})
    save_coverage(config)
    row = read_live(config, "H", LIVE_DAY, ZONE)[1]
    assert row["first_group"] == row["second_group"] == read
    assert type(row["first_group"]) is type(read)

    page = run_page(monkeypatch, config)

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert len(lines_with(tab, "test days", INTERVALS[LIVE_MODEL])) == 1
    assert coverage_notes(tab) == [] and len(tab.info) == 0


def test_an_input_that_the_live_table_does_not_have_gets_no_note_under_the_coverage_line(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE, first_group=0, second_group="no data in the window")],
              {ZONE: live_frame("H", LIVE_DAY)})
    save_coverage(config)

    page = run_page(monkeypatch, config)

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert len(lines_with(tab, "second_group", "no data in the window")) == 1
    assert len(lines_with(tab, "test days", INTERVALS[LIVE_MODEL])) == 1
    assert coverage_notes(tab) == [] and len(tab.info) == 0


@pytest.mark.parametrize("missing", ["the coverage rows", "the interval name of the model"])
def test_without_a_coverage_line_the_page_has_no_note_on_the_coverage(
        tmp_path, monkeypatch, missing):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY, [status_row(ZONE, first_group=0, second_group=24)],
              {ZONE: live_frame("H", LIVE_DAY)})
    if missing == "the interval name of the model":
        save_coverage(config)
        config["dashboard"] = {**CONFIG["dashboard"], "intervals": {}}

    page = run_page(monkeypatch, config)

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert len(tab.image) == 1 and len(tab.dataframe) == 1
    # The count of the input still stands in its own line of the status.
    assert len(lines_with(tab, "second_group", ": 24")) == 1
    assert lines_with(tab, "test days") == []
    assert lines_with(tab, "coverage") == [] and len(tab.info) == 0


def test_a_zone_that_the_status_marks_as_not_made_shows_its_reason_and_no_chart(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE), status_row(OTHER_ZONE, made=False, reason=REASON)],
              {ZONE: live_frame("H", LIVE_DAY), OTHER_ZONE: live_frame("H", LIVE_DAY)})

    page = pick(run_page(monkeypatch, config), zone=OTHER_ZONE)

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert len(lines_with(tab, name(OTHER_ZONE), REASON)) == 1
    assert len(tab.image) == 0 and len(tab.dataframe) == 0


def test_the_line_of_a_zone_without_a_forecast_follows_made_and_not_an_empty_reason(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    # The first zone is not made and its reason cell is empty. The second zone is made, has a
    # text in its reason cell and no forecast file.
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE, made=False), status_row(OTHER_ZONE, reason="a text")], {})

    page = run_page(monkeypatch, config)

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert len(lines_with(tab, name(ZONE), "has no forecast for this day")) == 1
    assert lines_with(tab, "file is missing") == []

    page = pick(page, zone=OTHER_ZONE)

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert len(lines_with(tab, name(OTHER_ZONE), "has no forecast for this day",
                          "file is missing")) == 1
    assert lines_with(tab, "a text") == []


def test_a_status_file_with_empty_cells_and_text_values_raises_nothing(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    reason = "The downloaded data cannot be cleaned. prices: a timestamp stands twice."
    # The row of a zone that could not be cleaned holds made and reason only. Its empty
    # cells turn the numbers of the other rows into text, such as "84".
    failed = {**status_row(OTHER_ZONE, made=False, reason=reason, first_group="",
                           second_group=""), "context_start": "", "context_days": ""}
    save_live(config, "H", LIVE_DAY, [status_row(ZONE, first_group=0, second_group=3), failed],
              {ZONE: live_frame("H", LIVE_DAY)})

    page = run_page(monkeypatch, config)

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert len(lines_with(tab, "84 days", "2026-09-29")) == 1
    assert len(lines_with(tab, "first_group", ": 0")) == 1
    assert len(lines_with(tab, "second_group", ": 3")) == 1
    assert len(tab.image) == 1

    page = pick(page, zone=OTHER_ZONE)

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert len(lines_with(tab, name(OTHER_ZONE), reason)) == 1
    assert lines_with(tab, "first_group") == []
    assert len(tab.image) == 0


def test_a_zone_without_a_status_row_and_a_made_zone_without_a_file_get_one_line_each(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY, [status_row(ZONE), status_row(OTHER_ZONE)],
              {ZONE: live_frame("H", LIVE_DAY)})

    page = pick(run_page(monkeypatch, config), zone=THIRD_ZONE)       # no row in the status file

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert len(lines_with(tab, "No live forecast exists", name(THIRD_ZONE), "on the hourly table",
                          str(LIVE_DAY))) == 1
    assert len(tab.image) == 0

    page = pick(page, zone=OTHER_ZONE)                                 # made, and no file

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert len(lines_with(tab, name(OTHER_ZONE), "file is missing")) == 1
    assert len(tab.image) == 0

    page = pick(page, zone=ZONE, table="Q")                            # no live day on this table

    assert errors(page) == []
    assert len(lines_with(page.tabs[NEXT_DAY], "No live forecast exists yet",
                          "for the 15-minute table")) == 1


def test_the_two_hours_at_two_of_the_day_of_25_hours_stand_apart_in_the_table(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    frame = live_frame("H", LONG_DAY, level=500.0)
    assert len(frame) == 25
    frame.iloc[2] = [1.0, 2.0, 3.0, 4.0, 5.0]       # 02:00 summer time
    frame.iloc[3] = [2.0, 3.0, 4.0, 5.0, 6.0]       # 02:00 winter time, one hour later
    save_live(config, "H", LONG_DAY, [status_row(ZONE)], {ZONE: frame})

    page = pick(run_page(monkeypatch, config), hours=2)

    assert errors(page) == []
    cheapest = table_of(page.tabs[NEXT_DAY])
    assert list(cheapest[RANK]) == [1, 2]
    assert [time.strftime("%H:%M %Z") for time in cheapest[TIME]] == ["02:00 CEST", "02:00 CET"]
    assert list(cheapest[PREDICTED]) == [3.0, 4.0]                   # the median of each row


def test_on_the_day_of_25_hours_the_ranks_run_from_1_and_the_times_keep_cet_and_cest(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    frame = live_frame("H", LONG_DAY, level=500.0)
    frame.iloc[:] = frame.to_numpy()[::-1]          # the forecast falls through the day
    frame.iloc[2] = [1.0, 2.0, 3.0, 4.0, 5.0]       # 02:00 summer time
    frame.iloc[3] = [1.0, 2.0, 3.0, 4.0, 5.0]       # 02:00 winter time, the same price
    save_live(config, "H", LONG_DAY, [status_row(ZONE)], {ZONE: frame})

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    cheapest = table_of(page.tabs[NEXT_DAY])
    assert len(frame) == 25 and len(cheapest) == HOURS == 24
    assert list(cheapest[RANK]) == list(range(1, HOURS + 1))
    assert cheapest[PREDICTED].is_monotonic_increasing
    # The tie at 02:00: the earlier unit, in summer time, ranks first.
    assert [time.strftime("%H:%M %Z") for time in cheapest[TIME][:2]] == ["02:00 CEST",
                                                                          "02:00 CET"]
    # The dearest unit is the first one of the day, so the other 24 are picked.
    assert sorted(cheapest[TIME]) == list(frame.index[1:])
    columns = json.loads(page.tabs[NEXT_DAY].dataframe[0].proto.columns)
    assert columns[TIME]["type_config"]["format"] == "HH:mm z"
    assert columns[TIME]["type_config"]["timezone"] == MARKET_TZ


# The cheapest hours.

@pytest.mark.parametrize("experiment", list(EXPERIMENTS))
def test_the_slider_sets_the_hours_and_an_hour_is_four_units_on_the_15_minute_table(
        tmp_path, monkeypatch, experiment):
    config = tmp_config(tmp_path)
    fill(config)

    page = pick(run_page(monkeypatch, config), table=experiment, hours=2)

    assert errors(page) == []
    for tab in (page.tabs[NEXT_DAY], page.tabs[SAVED_DAYS]):
        assert len(table_of(tab)) == 2 * UNITS_PER_HOUR[experiment]
    last = {"H": "01:00 CET", "Q": "01:45 CET"}[experiment]
    assert table_of(page.tabs[NEXT_DAY])[TIME].iloc[-1].strftime("%H:%M %Z") == last


@pytest.mark.parametrize("kind", ["no value", "one row"])
def test_a_forecast_without_a_value_and_a_frame_of_one_row_get_a_chart_without_marks(
        tmp_path, monkeypatch, kind):
    config = tmp_config(tmp_path)
    live = live_frame("H", LIVE_DAY)
    saved = point_frame(day_index("H", SAVED_DAY, SAVED_DAY))
    if kind == "no value":
        live[:] = np.nan
        saved[FORECAST] = np.nan
    else:
        live, saved = live.iloc[:1], saved.iloc[:1]
    save_live(config, "H", LIVE_DAY, [status_row(ZONE)], {ZONE: live})
    save(config, FIRST_MODEL, "H", VALIDATION, ZONE, saved)

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    for tab in (page.tabs[NEXT_DAY], page.tabs[SAVED_DAYS]):
        assert len(tab.image) == 1
        assert len(tab.dataframe) == 0
        assert len(lines_with(tab, "No cheapest hours are marked")) == 1
        assert len(headlines(tab)) == 1
        no_value = lines_with(tab, "The forecast of this day holds no value.")
        if kind == "no value":
            assert tiles(tab) == [] and len(no_value) == 1
        else:
            assert [tile[0] for tile in tiles(tab)] == ["Cheapest hour", "Most expensive hour",
                                                        "Average of the day"]
            assert no_value == []
    assert plt.get_fignums() == []


# The tab Saved days.

def test_saved_days_has_pickers_for_the_split_the_day_and_the_model(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    fill(config)

    page = run_page(monkeypatch, config)

    tab = page.tabs[SAVED_DAYS]
    split, day, model = (tab.selectbox(key=key) for key in ("split", "day", "model"))
    assert split.options == CONFIG["dashboard"]["history_splits"] == [VALIDATION, TEST]
    assert day.options == [str(each) for each in split_days(CONFIG, VALIDATION)]
    assert model.options == MODELS and len(MODELS) == 8
    assert (split.value, day.value, model.value) == (VALIDATION, SAVED_DAY, FIRST_MODEL)
    assert len(page.tabs[NEXT_DAY].selectbox) == 0


def test_saved_days_shows_the_actual_price_beside_the_forecast(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    fill(config)

    tab = run_page(monkeypatch, config).tabs[SAVED_DAYS]

    assert len(tab.image) == 1
    cheapest = table_of(tab)
    assert list(cheapest.columns) == [RANK, TIME, PREDICTED, REAL]
    assert list(cheapest[RANK]) == list(range(1, HOURS + 1))
    assert list(cheapest[TIME]) == list(day_index("H", SAVED_DAY, SAVED_DAY)[:HOURS])
    # The first validation day is in summer time.
    assert cheapest[TIME].iloc[0].tzname() == "CEST"
    assert list(cheapest[PREDICTED]) == [100.0 + n for n in range(HOURS)]
    assert list(cheapest[REAL]) == [103.0 + n for n in range(HOURS)]


def test_saved_days_says_whether_bands_are_shown_and_gives_the_coverage_of_a_banded_model(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    fill(config)

    page = run_page(monkeypatch, config)                       # the first model has no bands

    tab = page.tabs[SAVED_DAYS]
    assert FIRST_MODEL not in INTERVALS
    assert len(lines_with(tab, "No bands", FIRST_MODEL)) == 1
    assert all(model in lines_with(tab, "No bands")[0] for model in INTERVALS)
    assert lines_with(tab, "test days") == []

    page = pick(page, model=BANDED)

    tab = page.tabs[SAVED_DAYS]
    assert errors(page) == []
    assert lines_with(tab, "No bands") == []
    assert len(lines_with(tab, "bands", INTERVALS[BANDED])) >= 1
    coverage = lines_with(tab, "test days", INTERVALS[BANDED], name(ZONE), "on the hourly table")
    assert len(coverage) == 1
    assert "45.9%" in coverage[0] and "87.1%" in coverage[0]
    assert len(tab.image) == 1


def test_a_banded_model_whose_quantile_file_is_missing_is_drawn_without_bands_and_says_so(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    save(config, BANDED, "H", VALIDATION, ZONE, point_frame(day_index("H", SAVED_DAY, SAVED_DAY)))

    page = pick(run_page(monkeypatch, config), model=BANDED)

    tab = page.tabs[SAVED_DAYS]
    assert errors(page) == []
    assert BANDED in INTERVALS
    assert len(tab.image) == 1 and len(tab.dataframe) == 1
    assert len(lines_with(tab, "No bands", BANDED)) == 1


def test_a_choice_without_a_saved_forecast_gets_one_line_and_no_chart(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    fill(config)
    page = run_page(monkeypatch, config)

    page = pick(page, split=TEST)                              # no file of the test days

    tab = page.tabs[SAVED_DAYS]
    first_test_day = split_days(CONFIG, TEST)[0]
    assert errors(page) == []
    # The day picker left the validation day and opens with the first day of the new split.
    assert tab.selectbox(key="day").value == first_test_day
    assert len(lines_with(tab, "No saved forecast exists", FIRST_MODEL, name(ZONE),
                          "on the hourly table",
                          str(first_test_day))) == 1
    assert len(tab.image) == 0 and len(tab.dataframe) == 0

    page = pick(pick(page, split=VALIDATION), day=SAVED_DAY + timedelta(days=5))   # not in the file

    assert errors(page) == []
    assert len(lines_with(page.tabs[SAVED_DAYS], "No saved forecast exists")) == 1

    page = pick(page, day=SAVED_DAY, model=MODELS[-1])                # no file of this model

    assert errors(page) == []
    assert len(lines_with(page.tabs[SAVED_DAYS], "No saved forecast exists", MODELS[-1])) == 1
    assert len(page.tabs[NEXT_DAY].image) == 1                  # the other tab still draws


# The figures and the files.

def test_no_figure_stays_open_after_a_run(tmp_path, monkeypatch):
    # It cannot fail alone: Streamlit closes every figure when a run ends. See the next test.
    config = tmp_config(tmp_path)
    fill(config)

    page = run_page(monkeypatch, config)

    assert len(page.image) == 2
    assert plt.get_fignums() == []

    page = pick(page, zone=OTHER_ZONE, table="Q", model=BANDED)

    assert len(page.image) == 2
    assert plt.get_fignums() == []


def test_the_page_closes_each_chart_before_it_draws_the_next(tmp_path, monkeypatch):
    # Streamlit closes every pyplot figure when a run ends, so the test before this one
    # would also pass on a page that closes nothing. Here the open figures are counted
    # while the run draws: at each chart only that chart is open.
    config = tmp_config(tmp_path)
    fill(config)
    show, open_figures = streamlit.pyplot, []

    def counting(figure, **options):
        """Stand in for st.pyplot: note the open figures, then show the figure."""
        open_figures.append(len(plt.get_fignums()))
        return show(figure, **options)

    monkeypatch.setattr("streamlit.pyplot", counting)

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    assert len(page.image) == 2
    assert open_figures == [1, 1]


def test_the_page_draws_in_memory_whatever_backend_was_set(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    fill(config)
    matplotlib.use("svg")
    try:
        page = run_page(monkeypatch, config)
        backend = matplotlib.get_backend()
    finally:
        matplotlib.use("Agg")

    assert errors(page) == []
    assert backend.lower() == "agg"


def test_the_page_writes_no_file(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    fill(config)
    before = files_under(tmp_path)

    page = run_page(monkeypatch, config)
    page = pick(page, zone=OTHER_ZONE, table="Q", hours=6, model=BANDED)
    page = pick(page, split=TEST, zone=THIRD_ZONE, table="H")

    assert errors(page) == []
    # Per table: a status file and 7 live files, and 3 saved files per zone. Then the results file.
    assert len(before) == 2 * (1 + 7 + 3 * 7) + 1
    assert files_under(tmp_path) == before


# main: the config of the caller.

def test_main_uses_the_config_it_is_given_and_does_not_load_one(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    config["dashboard"] = {**CONFIG["dashboard"], "default_hours": 3, "max_hours": 9}

    def refuse():
        raise AssertionError("main loaded the project config")

    def script(config):
        from epf.dashboard.app import main
        main(config)

    # The page module is imported here as a module, not run as a script, so it shows nothing.
    monkeypatch.setattr("epf.dashboard.app.load_config", refuse)

    page = AppTest.from_function(script, default_timeout=TIMEOUT, kwargs={"config": config}).run()

    assert errors(page) == []
    assert page.slider(key="hours").max == 9
    assert len(lines_with(page.tabs[NEXT_DAY], "No live forecast exists yet")) == 1
    assert list(tmp_path.rglob("*")) == []


# The files of the page.

def test_the_page_file_ends_with_the_guard_that_streamlit_runs():
    text = APP_PATH.read_text(encoding="utf-8")

    assert text.endswith(GUARD)
    assert text.count('if __name__ == "__main__":') == 1


def test_the_page_takes_the_status_columns_from_the_live_tables_and_not_from_the_update_job():
    tree = ast.parse(APP_PATH.read_text(encoding="utf-8"))
    sources = {alias.name: node.module for node in ast.walk(tree)
               if isinstance(node, ast.ImportFrom) for alias in node.names}
    plain = [alias.name for node in ast.walk(tree)
             if isinstance(node, ast.Import) for alias in node.names]

    assert sources["FIRST_COLUMNS"] == sources["LAST_COLUMNS"] == "epf.live.tables"
    assert "epf.live.update" not in [*sources.values(), *plain]
    assert sources.get("update") != "epf.live"                 # from epf.live import update


def test_the_streamlit_config_serves_localhost_asks_no_email_and_sends_no_usage_data():
    settings = tomllib.loads(STREAMLIT_CONFIG.read_text(encoding="utf-8"))

    assert settings == {"server": {"showEmailPrompt": False, "address": "localhost"},
                        "browser": {"gatherUsageStats": False}}


def test_the_page_code_names_no_zone_and_keeps_no_cache():
    # The same check as test_the_loader_code_names_no_zone_and_does_not_import_streamlit of
    # tests/test_dashboard_loaders.py, on src/epf/dashboard/app.py.
    names = [str(zone[key]) for zone in CONFIG["zones"] for key in ("key", "energy_charts")]
    names += [zone["weather_point"]["place"] for zone in CONFIG["zones"]]
    names += [zone["country"] for zone in CONFIG["zones"]]
    names += [city["name"] for zone in CONFIG["zones"] for city in zone["cities"]]

    text = APP_PATH.read_text(encoding="utf-8")

    found = [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)]
    assert found == []
    assert "st.cache" not in text
