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
from streamlit.proto.Metric_pb2 import Metric as MetricProto
from streamlit.testing.v1 import AppTest

from epf.config import REPO_ROOT, load_config, ordered_zones
from epf.dashboard import charts
from epf.dashboard.app import CAPTION, STEP_WORDS, market_today
from epf.dashboard.loaders import read_live, split_days
from epf.dashboard.words import long_day, model_about, model_name
from epf.dashboard.zones import zone_labels
from epf.data.market_time import hourly_index, quarter_hour_index
from epf.data.splits import TEST, VALIDATION
from epf.evaluation.backtest import ACTUAL, EXPERIMENTS, FORECAST
from epf.evaluation.quantiles import KIND
from epf.evaluation.results import append_rows, results_path, write_forecasts
from epf.live.tables import FORECASTS_FOLDER, STATUS_FILE

APP_PATH = REPO_ROOT / "src" / "epf" / "dashboard" / "app.py"
STATUS_PATH = REPO_ROOT / "src" / "epf" / "dashboard" / "status.py"
STREAMLIT_CONFIG = REPO_ROOT / ".streamlit" / "config.toml"
GUARD = 'if __name__ == "__main__":\n    main()\n'
TIMEOUT = 120           # seconds for one run of the page. The first run imports its modules.

CONFIG = load_config()
MARKET_TZ = CONFIG["market"]["timezone"]
ZONES = [zone.key for zone in ordered_zones(CONFIG)]
ZONE, OTHER_ZONE, THIRD_ZONE = ZONES[:3]
LABELS = zone_labels(CONFIG)                               # zone key to its name on the page
CODES = [str(zone[key]) for zone in CONFIG["zones"] for key in ("key", "energy_charts")]
LIVE_MODEL = CONFIG["live"]["model"]                       # the model picker opens with it
INTERVALS = CONFIG["dashboard"]["intervals"]
MODELS = CONFIG["backtest"]["test_models"]
PLAIN_MODEL = next(model for model in MODELS if model not in INTERVALS)   # no saved quantiles
QUANTILE_COLUMNS = [f"quantile_{level:g}" for level in CONFIG["backtest"]["quantile_levels"]]
MAKE_INDEX = {"H": hourly_index, "Q": quarter_hour_index}
UNITS_PER_HOUR = {"H": 1, "Q": 4}
UNITS = {"H": "hours", "Q": "quarter-hours"}               # the word for the units of a day
HOURS = CONFIG["dashboard"]["default_hours"]
SAVED_DAY = split_days(CONFIG, VALIDATION)[0]              # the day picker opens with it
LIVE_DAY = date(2026, 12, 22)
LONG_DAY = date(2026, 10, 25)                              # 25 hours in market time
SHORT_DAY = date(2026, 3, 29)                              # 23 hours in market time
REASON = ("13 whole days of prices stand after the newest empty price that could not be filled, "
          "and 14 are needed.")
FILLED_DAYS = "2026-11-20 2026-12-19"                      # as status.csv names two days
LAG_DAYS = CONFIG["models"]["naive"]["lag_days"]           # the lag of the fill of a price
NEXT_DAY, SAVED_DAYS = 0, 1                                # the places of the two tabs
ABOUT_FORECAST, ABOUT_PAGE = "About this forecast", "About this page"   # the two expanders
RELIABLE = "How reliable are the ranges?"                  # the heading of the coverage block
NO_DATA = "no data in the window"                          # as status.csv holds it for no column
RANK, TIME = "Rank", "Time, local time"                    # columns of the cheapest table
PREDICTED, REAL = "Forecast, EUR/MWh", "Actual price, EUR/MWh"
TILES_LINE = "The tiles show the forecast, not the actual price."
SORT_LINE = "Click a column header to sort. Each time is the start of its hour."
WIDGETS = {"zone": "selectbox", "table": "radio", "hours": "slider",   # key to kind of widget
           "split": "selectbox", "day": "date_input", "model": "selectbox"}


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


def run_main_script(config: dict) -> None:
    """A page that calls main of the page module on a config."""
    from epf.dashboard.app import main
    main(config)


def run_page_on(monkeypatch, config: dict, today: date) -> AppTest:
    """Run the page once on a given day, a calendar date in market time.

    The page file runs as the script __main__, so its own functions cannot be
    replaced there. Here main runs from the imported module.
    """
    monkeypatch.setattr("epf.dashboard.app.market_today", lambda market_tz: today)
    return AppTest.from_function(run_main_script, default_timeout=TIMEOUT,
                                 kwargs={"config": config}).run()


def errors(page: AppTest) -> list[str]:
    """The messages of the exceptions that a run of the page showed."""
    return [error.value for error in page.exception]


def lines(block) -> list[str]:
    """Every line of text of a block, in the order of the page: plain lines, notes and warnings.

    The text inside an expander counts too. See in_view and folded.
    """
    return [node.value for node in block if node.type in ("markdown", "info", "warning")]


def nodes_in_view(block) -> list:
    """The elements of a block that stand outside every expander, in the order of the page."""
    hidden = {id(node) for expander in block.expander for node in expander}
    return [node for node in block if id(node) not in hidden]


def in_view(block) -> list[str]:
    """The lines of text of a block that a visitor reads without a click."""
    return [node.value for node in nodes_in_view(block)
            if node.type in ("markdown", "info", "warning")]


def folded(block, label: str = ABOUT_FORECAST) -> list[str]:
    """The lines of text inside the one expander of a block with a label. It is closed at first."""
    expanders = [expander for expander in block.expander if expander.label == label]
    assert len(expanders) == 1 and not expanders[0].proto.expanded
    return lines(expanders[0])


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


def headlines(block) -> list[tuple[str, str]]:
    """The headlines of the page or of one tab: the zone, and the line right under it."""
    nodes = [node for node in block if hasattr(node, "value")]
    return [(node.value, under.value) for node, under in zip(nodes, nodes[1:])
            if node.type == "subheader"]


def tiles(block) -> list[tuple[str, str, str]]:
    """The tiles of the page or of one tab: the label, the large text and the small text."""
    return [(tile.label, tile.value, tile.delta) for tile in block.metric]


def coverage_text(zone: str, units: str, half: str = "45.9%", most: str = "87.1%") -> str:
    """The line of the coverage block. The two shares are those of save_coverage at first."""
    days = len(split_days(CONFIG, TEST))
    return (f"Measured for {name(zone)} on the {days} test days, past days that were kept aside "
            f"to check the models: the real price was inside the 50% range in {half} of the "
            f"{units} and inside the 90% range in {most} of the {units}.")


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

    The saved day is the first validation day, for the model that the model picker
    opens with, which has saved quantiles, and for a model without them. Every zone
    has its own price level.
    """
    for experiment in MAKE_INDEX:
        save_live(config, experiment, LIVE_DAY,
                  [status_row(zone, first_group=0, second_group=NO_DATA) for zone in ZONES],
                  {zone: live_frame(experiment, LIVE_DAY, zone_level(zone)) for zone in ZONES})
        index = day_index(experiment, SAVED_DAY, SAVED_DAY + timedelta(days=1))
        for zone in ZONES:
            points = point_frame(index, zone_level(zone))
            save(config, PLAIN_MODEL, experiment, VALIDATION, zone, points)
            save(config, LIVE_MODEL, experiment, VALIDATION, zone, points)
            save(config, INTERVALS[LIVE_MODEL], experiment, VALIDATION, zone,
                 quantile_frame(index, zone_level(zone)))
    save_coverage(config)


def files_under(folder: Path) -> dict[Path, bytes]:
    """Every file under a folder with its content."""
    return {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def note_charts(monkeypatch) -> list[tuple[str, pd.DatetimeIndex]]:
    """Note the title and the picked units, in UTC, of every chart that the page draws from now."""
    draw, charts_drawn = charts.forecast_figure, []

    def noting(frame, picked, title, *args, **options):
        """Stand in for forecast_figure: note two of its inputs, then draw the figure."""
        charts_drawn.append((title, picked))
        return draw(frame, picked, title, *args, **options)

    monkeypatch.setattr("epf.dashboard.charts.forecast_figure", noting)
    return charts_drawn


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
    assert lines(next_day) == ["No next-day forecast exists yet for the hourly time step. "
                               "`python -m epf.live.update` makes one."]
    assert len(lines_with(saved_days, "No saved forecast exists")) == 1
    assert len(page.image) == 0 and len(page.dataframe) == 0
    assert list(tmp_path.rglob("*")) == []


def test_the_foot_of_the_page_says_in_an_expander_that_the_page_only_reads_files(
        tmp_path, monkeypatch):
    page = run_page(monkeypatch, tmp_config(tmp_path))

    assert len(page.title) == 1
    assert CAPTION == (
        "The price forecast of one zone for one delivery day, with its ranges and its cheapest "
        "hours. The page only reads saved files: it downloads nothing and runs no model. Only the "
        "map needs the internet.")
    assert folded(page.main, ABOUT_PAGE) == [CAPTION]
    # It stands under the two tabs and is the last element of the page.
    assert [node.type for node in page.main][-2:] == ["expander", "markdown"]
    assert [expander.label for tab in page.tabs for expander in tab.expander] == []
    assert CAPTION not in [*in_view(page.main), *(each.value for each in page.main.caption)]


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


def test_the_time_step_picker_has_the_experiments_of_the_backtest(tmp_path, monkeypatch):
    page = run_page(monkeypatch, tmp_config(tmp_path))

    step = page.sidebar.radio(key="table")
    assert step.label == "Time step"
    assert step.value == "H"
    assert step.options == ["Hourly", "15 minutes"]
    assert len(step.options) == len(EXPERIMENTS)
    assert step.help == ("The hourly and the 15-minute forecast are made separately, so their "
                         "prices can differ.")


def test_the_slider_has_a_help_text_and_the_sidebar_explains_the_price_unit(
        tmp_path, monkeypatch):
    page = run_page(monkeypatch, tmp_config(tmp_path))

    slider = page.sidebar.slider(key="hours")
    assert slider.label == "Cheapest hours"
    assert slider.help == ("How many of the cheapest hours of the day the table lists. The chart "
                           "shades the same hours, but none when the slider is at its highest "
                           "value. With a time step of 15 minutes, one hour counts as four "
                           "quarter-hours.")
    assert page.sidebar.caption[-1].value == (
        "Prices are wholesale prices in EUR/MWh. 100 EUR/MWh is 10 cents per kWh, before taxes "
        "and fees.")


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
    assert page.sidebar.caption[0].value == (
        "Click a city to pick its zone. Map tiles © CARTO, © OpenStreetMap.")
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
        assert len(lines_with(page.tabs[NEXT_DAY], name(zone), "test days",
                              f"of the {UNITS[experiment]}")) == 1, zone
    assert plt.get_fignums() == []


@pytest.mark.parametrize("experiment", list(EXPERIMENTS))
def test_the_page_shows_the_names_of_zone_and_table_and_no_zone_code_or_table_letter(
        tmp_path, monkeypatch, experiment):
    config = tmp_config(tmp_path)
    fill(config)
    charts_drawn = note_charts(monkeypatch)
    page = run_page(monkeypatch, config)

    for zone in ZONES:
        charts_drawn.clear()
        page = pick(page, zone=zone, table=experiment)

        assert errors(page) == [], zone
        # One chart on each tab. Its title is the zone and the day, without the model.
        titles = [title for title, _ in charts_drawn]
        assert titles == [f"{name(zone)} · Tuesday 22 December 2026",
                          f"{name(zone)} · Tuesday 23 June 2026"], zone
        assert len(headlines(page)) == 2 and len(tiles(page)) == 6, zone
        shown = [*lines(page), *titles, *(" ".join(line) for line in headlines(page)),
                 *(" ".join(tile) for tile in tiles(page))]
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
            assert headlines(tab) == [(name(zone), f"{day} · {step}")], zone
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


def test_on_next_day_at_most_three_short_lines_stand_between_the_tiles_and_the_chart(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    # The longest head: a late run, filled prices and a delivery day that is today.
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE, late=True, filled_units=48, filled_days=FILLED_DAYS)],
              {ZONE: live_frame("H", LIVE_DAY)})
    save_coverage(config)

    page = run_page_on(monkeypatch, config, today=LIVE_DAY)

    assert errors(page) == []
    tab = page.tabs[NEXT_DAY]
    shown = [node for node in nodes_in_view(tab) if hasattr(node, "value")]
    assert [node.type for node in shown] == [
        "subheader", "markdown", "metric", "metric", "metric",      # the two lines, the tiles
        "markdown", "markdown", "markdown", "image",    # the model, the age, the filled prices
        "markdown", "caption", "dataframe", "markdown", "markdown"]    # the table, the coverage
    assert [len(node.value) < 80 for node in shown[6:8]] == [True, True]
    # The expander stands last.
    assert [expander.label for expander in tab.expander] == [ABOUT_FORECAST]
    assert lines(tab)[-len(folded(tab)):] == folded(tab)


def pipeline_words(text: str) -> list[str]:
    """The words of the pipeline that a text holds."""
    words = ("load_forecast", "wind_forecast", "solar_forecast", *INTERVALS.values(), NO_DATA,
             "market time units", "ontext", "handed to the model", "frozen tables", "gate closure",
             "backtest", "quantile")
    return [word for word in words if word in text]


def test_outside_the_expanders_next_day_shows_no_word_of_the_pipeline(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    groups = {"load_forecast": 0, "wind_forecast": 24, "solar_forecast": NO_DATA}
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE, late=True, filled_units=48, filled_days=FILLED_DAYS, **groups)],
              {ZONE: live_frame("H", LIVE_DAY)})
    save_coverage(config)

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    tab = page.tabs[NEXT_DAY]
    shown = "\n".join(in_view(tab))
    assert pipeline_words(shown) == []
    # The setting name of the model stands once, in small type beside the plain name.
    assert shown.count(LIVE_MODEL) == 1
    assert f"{model_name(config, LIVE_MODEL)} :small[`{LIVE_MODEL}`]" in shown


@pytest.mark.parametrize("model", [LIVE_MODEL, PLAIN_MODEL])
def test_saved_days_shows_no_word_of_the_pipeline(tmp_path, monkeypatch, model):
    config = tmp_config(tmp_path)
    fill(config)

    page = pick(run_page(monkeypatch, config), model=model)

    assert errors(page) == []
    tab = page.tabs[SAVED_DAYS]
    assert len(tab.image) == 1
    captions = [caption.value for caption in tab.caption]
    assert pipeline_words("\n".join([*in_view(tab), *captions])) == []


def test_the_tiles_of_the_day_of_25_hours_keep_the_two_hours_at_two_apart(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    live = live_frame("H", LONG_DAY)
    live.iloc[2] = -80.0                                   # 02:00 summer time
    live.iloc[3] = 900.0                                   # 02:00 winter time, one hour later
    save_live(config, "H", LONG_DAY, [status_row(ZONE)], {ZONE: live})
    saved = point_frame(day_index("H", LONG_DAY, LONG_DAY))
    saved.iloc[2] = 900.0
    saved.iloc[3] = -80.0
    save(config, LIVE_MODEL, "H", TEST, ZONE, saved)
    assert len(live) == len(saved) == 25
    # The other 23 units rise by 1 per unit from 50, without the units 2 and 3.
    mean = (sum(50 + n for n in range(25) if n not in (2, 3)) + 900 - 80) / 25

    page = pick(pick(run_page(monkeypatch, config), split=TEST), day=LONG_DAY)

    assert errors(page) == []
    for tab, cheapest, most_expensive in ((page.tabs[NEXT_DAY], "02:00 CEST", "02:00 CET"),
                                          (page.tabs[SAVED_DAYS], "02:00 CET", "02:00 CEST")):
        assert headlines(tab) == [(name(ZONE), "Sunday 25 October 2026 · Hourly")]
        assert tiles(tab) == [("Cheapest hour", cheapest, "-80.00 EUR/MWh"),
                              ("Most expensive hour", most_expensive, "900.00 EUR/MWh"),
                              ("Average of the day", f"{mean:.2f}", "EUR/MWh")]
        # The small text is no change of a value: no arrow and no colour, also below 0.
        for tile in tab.metric:
            assert tile.proto.color == MetricProto.MetricColor.GRAY
            assert tile.proto.direction == MetricProto.MetricDirection.NONE


def test_the_table_holds_prices_of_two_decimals_and_no_minus_0(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    saved = point_frame(day_index("H", SAVED_DAY, SAVED_DAY))
    saved.iloc[0] = [-0.004, np.nan]                       # the forecast and the actual price
    saved.iloc[1] = [80.804, -0.003]
    saved.iloc[2] = [80.8, 71.494]
    save(config, LIVE_MODEL, "H", VALIDATION, ZONE, saved)

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    shown = table_of(page.tabs[SAVED_DAYS])
    assert shown[PREDICTED].iloc[0] == 0.0 and not np.signbit(shown[PREDICTED].iloc[0])
    assert np.isnan(shown[REAL].iloc[0])
    # 80.80 is the lower price of the two, but both show as 80.80.
    assert list(shown[PREDICTED].iloc[-2:]) == [80.8, 80.8]
    assert list(shown[REAL].iloc[-2:]) == [71.49, 0.0] and not np.signbit(shown[REAL].iloc[-1])
    columns = json.loads(page.tabs[SAVED_DAYS].dataframe[0].proto.columns)
    assert [columns[each]["type_config"]["format"] for each in (PREDICTED, REAL)] == ["%.2f"] * 2


def test_the_three_tiles_of_a_day_just_below_0_show_0_without_a_minus(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    live = live_frame("H", LIVE_DAY)
    live[:] = -0.002
    save_live(config, "H", LIVE_DAY, [status_row(ZONE)], {ZONE: live})

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    assert tiles(page.tabs[NEXT_DAY]) == [
        ("Cheapest hour", "00:00 CET", "0.00 EUR/MWh"),
        ("Most expensive hour", "00:00 CET", "0.00 EUR/MWh"),
        ("Average of the day", "0.00", "EUR/MWh")]


def test_the_tiles_of_saved_days_show_the_forecast_and_not_the_actual_price(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    saved = point_frame(day_index("H", SAVED_DAY, SAVED_DAY))
    saved[ACTUAL] = saved[ACTUAL].to_numpy()[::-1] * 10    # other hours and other prices
    save(config, LIVE_MODEL, "H", VALIDATION, ZONE, saved)

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    assert tiles(page.tabs[SAVED_DAYS]) == [
        ("Cheapest hour", "00:00 CEST", "50.00 EUR/MWh"),
        ("Most expensive hour", "23:00 CEST", "73.00 EUR/MWh"),
        ("Average of the day", "61.50", "EUR/MWh")]


def test_a_small_line_right_above_the_tiles_of_saved_days_says_that_they_show_the_forecast(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    fill(config)

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    shown = [node for node in page.tabs[SAVED_DAYS] if hasattr(node, "value")]
    first_tile = [node.type for node in shown].index("metric")
    assert (shown[first_tile - 1].type, shown[first_tile - 1].value) == ("caption", TILES_LINE)
    # Next day shows no actual price, so it needs no such line.
    assert TILES_LINE not in [caption.value for caption in page.tabs[NEXT_DAY].caption]


# The tab Next day.

def test_next_day_shows_the_status_the_chart_the_cheapest_units_and_the_coverage(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    fill(config)

    tab = run_page(monkeypatch, config).tabs[NEXT_DAY]

    # The run time of the status row is 09:30 UTC, which is 10:30 in market time.
    assert f"Model: {model_name(CONFIG, LIVE_MODEL)} :small[`{LIVE_MODEL}`]. " \
           "Made on 21 Dec at 10:30 CET." in in_view(tab)
    # The prices that the model read, then one line per forecast group of the status row.
    assert folded(tab) == [
        "The model read the prices of the 84 days before the delivery day, from "
        "Tuesday 29 September 2026.",
        "First group: complete",
        "Second group: no data received"]
    assert lines_with(tab, "gate closure") == [] and lines_with(tab, "deadline") == []
    assert len(tab.image) == 1
    cheapest = table_of(tab)
    assert list(cheapest.columns) == [RANK, TIME, PREDICTED]
    # The file rises by 1 per unit, so the rank order is the order of the day.
    assert list(cheapest[RANK]) == list(range(1, HOURS + 1))
    assert list(cheapest[TIME]) == list(day_index("H", LIVE_DAY, LIVE_DAY)[:HOURS])
    assert str(cheapest[TIME].dt.tz) == MARKET_TZ
    assert cheapest[TIME].iloc[0].tzname() == "CET"
    assert list(cheapest[PREDICTED]) == [100.0 + n for n in range(HOURS)]
    assert [caption.value for caption in tab.caption] == [SORT_LINE]
    # The coverage block and its note are the last things in view, under the table.
    nodes = nodes_in_view(tab)
    after_table = nodes[[node.type for node in nodes].index("dataframe") + 1:]
    texts = [node.value for node in after_table if hasattr(node, "value")]
    assert len(texts) == 3 and RELIABLE in texts[0]
    assert texts[1] == coverage_text(ZONE, "hours")
    assert [texts[2]] == coverage_notes(tab)


@pytest.mark.parametrize("experiment", list(EXPERIMENTS))
def test_the_coverage_block_reads_the_numbers_of_the_picked_zone_and_time_step(
        tmp_path, monkeypatch, experiment):
    config = tmp_config(tmp_path)
    save_live(config, experiment, LIVE_DAY, [status_row(OTHER_ZONE)],
              {OTHER_ZONE: live_frame(experiment, LIVE_DAY)})
    rows = [{"run_started_utc": "2026-12-19T15:00:00Z", "model": INTERVALS[LIVE_MODEL],
             "split": TEST, "experiment": each, "zone": zone, "mean_pinball": 5.0,
             "coverage_50": 0.5 if (each, zone) == (experiment, OTHER_ZONE) else 0.1,
             "width_50": 20.0,
             "coverage_90": 0.8 if (each, zone) == (experiment, OTHER_ZONE) else 0.2,
             "width_90": 60.0}
            for each in MAKE_INDEX for zone in ZONES]
    append_rows(results_path(Path(config["paths"]["results"]), KIND, "core"), pd.DataFrame(rows))

    page = pick(run_page(monkeypatch, config), zone=OTHER_ZONE, table=experiment)

    assert errors(page) == []
    assert coverage_text(OTHER_ZONE, UNITS[experiment], "50.0%", "80.0%") in in_view(
        page.tabs[NEXT_DAY])


def test_next_day_shows_the_newest_live_day_and_reads_the_files_again_on_every_run(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    older, newer = LIVE_DAY - timedelta(days=1), LIVE_DAY + timedelta(days=1)
    for day, level in ((LIVE_DAY, 300.0), (older, 200.0)):
        save_live(config, "H", day, [status_row(ZONE)], {ZONE: live_frame("H", day, level)})

    page = run_page(monkeypatch, config)

    assert headlines(page.tabs[NEXT_DAY]) == [(name(ZONE), f"{long_day(LIVE_DAY)} · Hourly")]
    assert table_of(page.tabs[NEXT_DAY])[PREDICTED].iloc[0] == 300.0

    # The update job ran again, for the next day. The page keeps nothing from its last run.
    save_live(config, "H", newer, [status_row(ZONE)], {ZONE: live_frame("H", newer, 400.0)})
    page = page.run()

    assert errors(page) == []
    assert headlines(page.tabs[NEXT_DAY]) == [(name(ZONE), f"{long_day(newer)} · Hourly")]
    assert table_of(page.tabs[NEXT_DAY])[PREDICTED].iloc[0] == 400.0


@pytest.mark.parametrize("days_later, line", [
    (-1, None),
    (0, "This forecast is for today. No newer one exists."),
    (1, "This forecast is old: its day was 1 day ago. No newer one exists."),
    (9, "This forecast is old: its day was 9 days ago. No newer one exists.")])
def test_a_forecast_that_is_not_for_tomorrow_says_how_old_it_is(
        tmp_path, monkeypatch, days_later, line):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY, [status_row(ZONE)], {ZONE: live_frame("H", LIVE_DAY)})

    page = run_page_on(monkeypatch, config, today=LIVE_DAY + timedelta(days=days_later))

    assert errors(page) == []
    tab = page.tabs[NEXT_DAY]
    assert len(tab.image) == 1
    assert [text for text in in_view(tab) if "No newer one" in text] == ([line] if line else [])


@pytest.mark.parametrize("days_later, line", [
    (-1, None), (0, "The newest saved run was for today."),
    (1, "The newest saved run is old: its day was 1 day ago.")])
def test_a_zone_without_a_forecast_in_a_run_that_is_not_for_tomorrow_says_how_old_the_run_is(
        tmp_path, monkeypatch, days_later, line):
    config = tmp_config(tmp_path)
    # The first zone is not made, the second one has no forecast file and the third one no row.
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE, made=False, reason=REASON), status_row(OTHER_ZONE)], {})
    age = [line] if line else []

    page = run_page_on(monkeypatch, config, today=LIVE_DAY + timedelta(days=days_later))

    # The age stands where it stands above a forecast, under the line of the model.
    for zone, why in ((ZONE, REASON), (OTHER_ZONE, "Its forecast file is missing.")):
        page = pick(page, zone=zone)
        assert errors(page) == []
        assert in_view(page.tabs[NEXT_DAY])[2:] == [
            *age, f"{name(zone)} has no forecast for this day. {why}"]

    page = pick(page, zone=THIRD_ZONE)

    assert errors(page) == []
    assert lines(page.tabs[NEXT_DAY]) == [
        f"No forecast exists for {name(THIRD_ZONE)} on Tuesday 22 December 2026, on the hourly "
        "time step.", *age]


@pytest.mark.parametrize("now, day", [
    ("2026-12-22 22:59", date(2026, 12, 22)), ("2026-12-22 23:00", date(2026, 12, 23)),
    ("2026-07-01 21:59", date(2026, 7, 1)), ("2026-07-01 22:00", date(2026, 7, 2))])
def test_today_is_the_day_by_the_clock_of_the_market_time_zone(monkeypatch, now, day):
    class Clock(pd.Timestamp):
        """A Timestamp whose now is a fixed time in UTC."""

        @classmethod
        def now(cls, tz=None):
            return pd.Timestamp(now, tz="UTC").tz_convert(tz)

    monkeypatch.setattr("epf.dashboard.app.pd.Timestamp", Clock)

    assert market_today(MARKET_TZ) == day


def test_a_run_after_the_gate_closure_is_named(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    config["live"] = {**CONFIG["live"], "gate_closure_hour": 11}
    save_live(config, "H", LIVE_DAY, [status_row(ZONE, late=True)],
              {ZONE: live_frame("H", LIVE_DAY)})

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    tab = page.tabs[NEXT_DAY]
    assert CONFIG["live"]["gate_closure_hour"] != 11
    # The model line ends with the deadline, and no other line in view repeats it.
    assert [line for line in in_view(tab) if "deadline" in line] == [
        f"Model: {model_name(CONFIG, LIVE_MODEL)} :small[`{LIVE_MODEL}`]. "
        "Made on 21 Dec at 10:30 CET, after the 11:00 deadline of the auction."]
    assert folded(tab)[0] == (
        "This run was made after the gate closure of 11:00 market time on the day before "
        "delivery. No price of the delivery day was saved or handed to the model.")
    assert len(tab.image) == 1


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
    assert lines_with(page.tabs[NEXT_DAY], "deadline") == []

    page = pick(page, zone=OTHER_ZONE)                    # the empty cell is no late run either

    assert errors(page) == []
    assert lines_with(page.tabs[NEXT_DAY], "gate closure") == []
    assert lines_with(page.tabs[NEXT_DAY], "deadline") == []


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
    tab = page.tabs[NEXT_DAY]
    hour = CONFIG["live"]["gate_closure_hour"]
    assert len([line for line in in_view(tab)
                if line.endswith(f" CET, after the {hour}:00 deadline of the auction.")]) == 1
    assert f"after the gate closure of {hour}:00 market time" in folded(tab)[0]
    assert len(tab.image) == 1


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
    assert "96 missing past prices were filled, on 2 days." in in_view(tab)
    note = folded(tab)[0]
    assert note.startswith("The model read 96 filled prices, on Friday 20 November 2026 and "
                           "Saturday 19 December 2026. ")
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
    assert "1 missing past price was filled, on 1 day." in in_view(tab)
    note = folded(tab)[0]
    assert note.startswith("The model read 1 filled price, on Saturday 19 December 2026. ")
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
    save(config, LIVE_MODEL, "H", VALIDATION, ZONE, point_frame(day_index("H", SAVED_DAY,
                                                                          SAVED_DAY)))
    assert list(read_live(config, "H", LIVE_DAY, ZONE)[1]) == columns

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    tab = page.tabs[NEXT_DAY]
    assert folded(tab)[1:] == ["Load forecast: complete",
                               "Wind forecast: missing for 2 of 24 hours",
                               "Solar forecast: missing for 24 of 24 hours"]
    assert "84 days" in folded(tab)[0] and "29 September 2026" in folded(tab)[0]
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
    # The note on the filled prices, the prices that the model read and the three inputs.
    assert [line.split(":")[0] for line in folded(page.tabs[NEXT_DAY])[2:]] == [
        "Load forecast", "Wind forecast", "Solar forecast"]


@pytest.mark.parametrize("experiment, day, count, line", [
    ("H", LONG_DAY, 1, "missing for 1 of 25 hours"),
    ("Q", LIVE_DAY, 96, "missing for 96 of 96 quarter-hours"),
    ("Q", LONG_DAY, 7, "missing for 7 of 100 quarter-hours")])
def test_an_input_line_counts_the_hours_or_quarter_hours_of_the_day_on_screen(
        tmp_path, monkeypatch, experiment, day, count, line):
    config = tmp_config(tmp_path)
    save_live(config, experiment, day, [status_row(ZONE, wind_forecast=count)],
              {ZONE: live_frame(experiment, day)})

    page = pick(run_page(monkeypatch, config), table=experiment)

    assert errors(page) == []
    assert folded(page.tabs[NEXT_DAY])[-1] == f"Wind forecast: {line}"


# The note under the coverage line, on an input of the delivery day that was empty.

def coverage_notes(tab) -> list[str]:
    """The notes of a tab that say that the measured coverage may not hold."""
    return [note.value for note in tab.info if "may not hold for this forecast" in note.value]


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
    assert notes == [
        "These numbers may not hold for this forecast: at least one value of its day was missing "
        "in the second group. On the test days the model had its inputs wherever the saved data "
        "holds them."]
    # The coverage line stands right above the note, and the note is the last line in view.
    assert in_view(tab)[-2:] == [coverage_text(ZONE, "hours"), notes[0]]
    assert coverage_notes(page.tabs[SAVED_DAYS]) == []


@pytest.mark.parametrize("fifth, named", [
    (0, "the first group, the third group and the fourth group"),
    (1, "the first group, the third group, the fourth group and the fifth group")])
def test_the_note_names_every_input_with_an_empty_value_or_without_data_in_one_note(
        tmp_path, monkeypatch, fifth, named):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE, first_group=24, second_group=0, third_group=2,
                          fourth_group=NO_DATA, fifth_group=fifth)],
              {ZONE: live_frame("H", LIVE_DAY)})
    save_coverage(config)

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    notes = coverage_notes(page.tabs[NEXT_DAY])
    assert len(notes) == 1
    assert f"was missing in {named}." in notes[0]
    assert "second" not in notes[0]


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
    assert folded(tab)[-2:] == ["First group: complete", "Second group: complete"]
    assert in_view(tab)[-1] == coverage_text(ZONE, "hours")
    assert coverage_notes(tab) == [] and len(tab.info) == 0


def test_an_input_without_data_gets_a_note_under_the_coverage_line_unless_the_config_drops_it(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    # One input of two columns. The first zone drops both, the second zone only one of them.
    config["features"] = {**CONFIG["features"], "forecasts": {
        "second_group": ["wind_onshore_forecast", "wind_offshore_forecast"]}}
    config["coverage_gate"] = {"drop_columns": [{"zone": ZONE, "column": "Wind Onshore"},
                                                {"zone": ZONE, "column": "Wind Offshore"},
                                                {"zone": OTHER_ZONE, "column": "Wind Offshore"}]}
    save_live(config, "H", LIVE_DAY,
              [status_row(zone, first_group=0, second_group=NO_DATA)
               for zone in (ZONE, OTHER_ZONE)],
              {zone: live_frame("H", LIVE_DAY) for zone in (ZONE, OTHER_ZONE)})
    save_coverage(config)
    page = run_page(monkeypatch, config)

    note = ("These numbers may not hold for this forecast: at least one value of its day was "
            "missing in the second group. On the test days the model had its inputs wherever the "
            "saved data holds them.")
    not_used = ("not used for this zone, because some of the past years measured had too few "
                "values of it")
    for zone, line, notes in ((ZONE, not_used, []), (OTHER_ZONE, "no data received", [note])):
        page = pick(page, zone=zone)

        tab = page.tabs[NEXT_DAY]
        assert errors(page) == []
        assert folded(tab)[-1] == f"Second group: {line}"
        assert lines_with(tab, NO_DATA) == []
        shown = in_view(tab)
        assert shown[shown.index(coverage_text(zone, "hours")) + 1:] == notes
        assert [each.value for each in tab.info] == notes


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
    # The count of the input still stands in its own line of the expander.
    assert folded(tab)[-1] == "Second group: missing for 24 of 24 hours"
    assert lines_with(tab, "test days") == [] and lines_with(tab, RELIABLE) == []
    assert coverage_notes(tab) == [] and len(tab.info) == 0


def test_a_zone_that_the_status_marks_as_not_made_shows_its_reason_and_no_chart(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE), status_row(OTHER_ZONE, made=False, reason=REASON)],
              {ZONE: live_frame("H", LIVE_DAY), OTHER_ZONE: live_frame("H", LIVE_DAY)})

    page = pick(run_page_on(monkeypatch, config, today=LIVE_DAY - timedelta(days=1)),
                zone=OTHER_ZONE)

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    # The headline, the model with the time of the run, and the reason. Nothing else.
    assert headlines(tab) == [(name(OTHER_ZONE), f"{long_day(LIVE_DAY)} · Hourly")]
    assert in_view(tab)[1:] == [
        f"Model: {model_name(CONFIG, LIVE_MODEL)} :small[`{LIVE_MODEL}`]. "
        "Tried on 21 Dec at 10:30 CET.",
        f"{name(OTHER_ZONE)} has no forecast for this day. {REASON}"]
    assert tiles(tab) == [] and len(tab.expander) == 0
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
    assert len(lines_with(tab, model_name(CONFIG, LIVE_MODEL), "Made on 21 Dec at 10:30 CET.")) == 1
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
    assert "84 days" in folded(tab)[0] and "29 September 2026" in folded(tab)[0]
    assert folded(tab)[1:] == ["First group: complete",
                               "Second group: missing for 3 of 24 hours"]
    assert len(tab.image) == 1

    page = pick(page, zone=OTHER_ZONE)

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert len(lines_with(tab, name(OTHER_ZONE), reason)) == 1
    assert lines_with(tab, "First group") == []
    assert len(tab.image) == 0


def test_a_zone_without_a_status_row_and_a_made_zone_without_a_file_get_one_line_each(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY, [status_row(ZONE), status_row(OTHER_ZONE)],
              {ZONE: live_frame("H", LIVE_DAY)})

    page = pick(run_page_on(monkeypatch, config, today=LIVE_DAY - timedelta(days=1)),
                zone=THIRD_ZONE)                                       # no row in the status file

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert lines(tab) == [f"No forecast exists for {name(THIRD_ZONE)} on Tuesday 22 December 2026, "
                          "on the hourly time step."]
    assert len(tab.image) == 0

    page = pick(page, zone=OTHER_ZONE)                                 # made, and no file

    tab = page.tabs[NEXT_DAY]
    assert errors(page) == []
    assert len(lines_with(tab, name(OTHER_ZONE), "file is missing")) == 1
    assert len(tab.image) == 0

    page = pick(page, zone=ZONE, table="Q")                        # no live day on this time step

    assert errors(page) == []
    assert len(lines_with(page.tabs[NEXT_DAY], "No next-day forecast exists yet",
                          f"for the {STEP_WORDS['Q']} time step.")) == 1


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
def test_the_slider_sets_the_hours_and_an_hour_is_four_units_on_the_15_minute_time_step(
        tmp_path, monkeypatch, experiment):
    config = tmp_config(tmp_path)
    fill(config)

    page = pick(run_page(monkeypatch, config), table=experiment, hours=2)

    assert errors(page) == []
    for tab in (page.tabs[NEXT_DAY], page.tabs[SAVED_DAYS]):
        assert len(table_of(tab)) == 2 * UNITS_PER_HOUR[experiment]
    last = {"H": "01:00 CET", "Q": "01:45 CET"}[experiment]
    assert table_of(page.tabs[NEXT_DAY])[TIME].iloc[-1].strftime("%H:%M %Z") == last


@pytest.mark.parametrize("experiment", list(EXPERIMENTS))
def test_a_forecast_without_its_second_row_still_lists_and_shades_the_picked_hours(
        tmp_path, monkeypatch, experiment):
    config = tmp_config(tmp_path)
    frame = live_frame(experiment, LIVE_DAY)
    save_live(config, experiment, LIVE_DAY, [status_row(ZONE)],
              {ZONE: frame.drop(frame.index[1])})
    charts_drawn = note_charts(monkeypatch)
    page = pick(run_page(monkeypatch, config), table=experiment)
    charts_drawn.clear()

    page = pick(page, hours=4)

    assert errors(page) == []
    listed = list(table_of(page.tabs[NEXT_DAY])[TIME])
    assert len(listed) == 4 * UNITS_PER_HOUR[experiment]
    assert [list(shaded) for _, shaded in charts_drawn] == [listed]
    assert lines_with(page.tabs[NEXT_DAY], "No cheapest hours") == []


@pytest.mark.parametrize("day", [LIVE_DAY, LONG_DAY, SHORT_DAY])
@pytest.mark.parametrize("experiment", list(EXPERIMENTS))
def test_the_chart_shades_the_hours_of_the_table_and_none_with_the_slider_at_its_top(
        tmp_path, monkeypatch, experiment, day):
    config = tmp_config(tmp_path)
    save_live(config, experiment, day, [status_row(ZONE)], {ZONE: live_frame(experiment, day)})
    charts_drawn = note_charts(monkeypatch)
    page = pick(run_page(monkeypatch, config), table=experiment)
    top = CONFIG["dashboard"]["max_hours"]

    for hours in (4, top - 1, top):
        charts_drawn.clear()
        page = pick(page, hours=hours)

        assert errors(page) == []
        listed = table_of(page.tabs[NEXT_DAY])[TIME]
        units = len(day_index(experiment, day, day))
        assert len(listed) == min(hours * UNITS_PER_HOUR[experiment], units)
        [(_, shaded)] = charts_drawn
        assert list(shaded) == ([] if hours == top else sorted(listed)), hours


def test_the_top_of_the_slider_is_the_one_of_the_config(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    config["dashboard"] = {**CONFIG["dashboard"], "default_hours": 3, "max_hours": 9}
    save_live(config, "H", LIVE_DAY, [status_row(ZONE)], {ZONE: live_frame("H", LIVE_DAY)})
    charts_drawn = note_charts(monkeypatch)

    page = pick(run_page(monkeypatch, config), hours=9)

    assert errors(page) == []
    assert [len(shaded) for _, shaded in charts_drawn] == [3, 0]
    assert len(table_of(page.tabs[NEXT_DAY])) == 9


@pytest.mark.parametrize("experiment, day, hours, sentence, caption, height", [
    ("H", LIVE_DAY, 24, "the 24 hours", SORT_LINE, "content"),
    ("H", LONG_DAY, 1, "the 1 hour", SORT_LINE, "content"),
    ("Q", LIVE_DAY, 24, "the 96 quarter-hours",
     "Click a column header to sort. Each time is the start of its quarter-hour. Scroll inside the "
     "table to see all 96 rows.", "auto"),
    ("Q", LIVE_DAY, 2, "the 8 quarter-hours",
     "Click a column header to sort. Each time is the start of its quarter-hour.", "auto")])
def test_the_hourly_table_shows_all_its_rows_and_a_long_15_minute_table_says_that_it_scrolls(
        tmp_path, monkeypatch, experiment, day, hours, sentence, caption, height):
    config = tmp_config(tmp_path)
    save_live(config, experiment, day, [status_row(ZONE)], {ZONE: live_frame(experiment, day)})
    show, heights = streamlit.dataframe, []

    def noting(table, **options):
        """Stand in for st.dataframe: note the height, then show the table."""
        heights.append(options["height"])
        return show(table, **options)

    monkeypatch.setattr("streamlit.dataframe", noting)

    page = pick(run_page(monkeypatch, config), table=experiment, hours=hours)

    assert errors(page) == []
    tab = page.tabs[NEXT_DAY]
    assert f"Ranked by price, the cheapest first: {sentence} with the lowest forecast." in in_view(
        tab)
    assert [each.value for each in tab.caption] == [caption]
    assert heights[-1] == height


# The lines on an unusual day: the clock change and a price below 0.

@pytest.mark.parametrize("experiment, day, hours, line", [
    ("H", SHORT_DAY, 24, "The clocks go forward on this day, so it has 23 hours: there is no hour "
                         "at 02:00."),
    ("H", LONG_DAY, 24, "The clocks go back on this day, so it has 25 hours: the hour at 02:00 "
                        "comes twice, first in CEST and then in CET. The table holds 24 of the 25 "
                        "hours: the most expensive one is not in it."),
    ("Q", LONG_DAY, 24, "The clocks go back on this day, so it has 25 hours: the hour at 02:00 "
                        "comes twice, first in CEST and then in CET. The table holds 96 of the "
                        "100 quarter-hours: the 4 most expensive ones are not in it."),
    ("H", LONG_DAY, 23, "The clocks go back on this day, so it has 25 hours: the hour at 02:00 "
                        "comes twice, first in CEST and then in CET."),
    ("H", LIVE_DAY, 24, None)])
def test_a_day_of_23_or_25_hours_gets_one_line_under_the_chart(
        tmp_path, monkeypatch, experiment, day, hours, line):
    config = tmp_config(tmp_path)
    save_live(config, experiment, day, [status_row(ZONE)], {ZONE: live_frame(experiment, day)})

    page = pick(run_page(monkeypatch, config), table=experiment, hours=hours)

    assert errors(page) == []
    tab = page.tabs[NEXT_DAY]
    assert [text for text in in_view(tab) if "clocks" in text] == ([line] if line else [])
    if line:
        assert right_under_the_chart(tab) == line


def test_a_day_of_24_hours_with_a_missing_row_is_not_taken_for_a_clock_change(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY, [status_row(ZONE)],
              {ZONE: live_frame("H", LIVE_DAY).drop(day_index("H", LIVE_DAY, LIVE_DAY)[5])})

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    assert lines_with(page.tabs[NEXT_DAY], "clocks") == []


@pytest.mark.parametrize("forecast, actual, subject", [
    (-1.0, 5.0, "The forecast falls"), (5.0, -1.0, "The actual price falls"),
    (-1.0, -1.0, "The forecast and the actual price fall"), (0.0, 0.0, None),
    (-0.004, -0.004, None), (-0.004, -0.006, "The actual price falls"), (np.nan, np.nan, None)])
def test_a_day_with_a_price_below_0_says_what_a_negative_price_means(
        tmp_path, monkeypatch, forecast, actual, subject):
    config = tmp_config(tmp_path)
    saved = point_frame(day_index("H", SAVED_DAY, SAVED_DAY))
    saved.iloc[4] = [forecast, actual]
    save(config, LIVE_MODEL, "H", VALIDATION, ZONE, saved)

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    assert lines_with(page.tabs[SAVED_DAYS], "negative price") == ([] if subject is None else [
        f"{subject} below 0 on this day. A negative price means that the seller pays the buyer to "
        "take the electricity."])


def test_next_day_names_a_forecast_below_0_and_not_a_range_that_reaches_below_0(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    low = live_frame("H", LIVE_DAY, level=5.0)             # the lowest range starts at -15
    save_live(config, "H", LIVE_DAY, [status_row(ZONE), status_row(OTHER_ZONE)],
              {ZONE: low, OTHER_ZONE: low - 6.0})

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    assert low.min().min() < 0 and lines_with(page.tabs[NEXT_DAY], "below 0") == []

    page = pick(page, zone=OTHER_ZONE)

    assert errors(page) == []
    assert len(lines_with(page.tabs[NEXT_DAY], "The forecast falls below 0 on this day.")) == 1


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
    save(config, LIVE_MODEL, "H", VALIDATION, ZONE, saved)

    page = run_page(monkeypatch, config)

    assert errors(page) == []
    for tab in (page.tabs[NEXT_DAY], page.tabs[SAVED_DAYS]):
        assert len(tab.image) == 1
        assert len(tab.dataframe) == 0
        no_marks = [text for text in lines(tab) if text == (
            "No cheapest hours are listed: the forecast of this day holds fewer than two values.")]
        assert len(headlines(tab)) == 1
        no_value = lines_with(tab, "The forecast of this day holds no value.")
        assert lines_with(tab, "No cheapest hours") == no_marks
        if kind == "no value":
            assert tiles(tab) == [] and len(no_value) == 1 and no_marks == []
            assert TILES_LINE not in [caption.value for caption in tab.caption]
        else:
            assert len(no_marks) == 1
            assert [tile[0] for tile in tiles(tab)] == ["Cheapest hour", "Most expensive hour",
                                                        "Average of the day"]
            assert no_value == []
    assert plt.get_fignums() == []


# The tab Saved days.

def test_saved_days_has_pickers_for_the_period_the_day_and_the_model(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    fill(config)

    page = run_page(monkeypatch, config)

    tab = page.tabs[SAVED_DAYS]
    period, day, model = (getattr(tab, WIDGETS[key])(key=key) for key in ("split", "day", "model"))
    assert (period.label, day.label, model.label) == ("Period", "Delivery day", "Model")
    # The pickers show dates and plain names, and hold the split and the setting name.
    assert CONFIG["dashboard"]["history_splits"] == [VALIDATION, TEST]
    assert period.options == ["23 June 2026 to 21 August 2026",
                              "22 August 2026 to 19 November 2026"]
    assert period.help == ("Where a model had several settings, one was chosen on the days of the "
                           "first period. The days of the second period were kept aside to check "
                           "the models.")
    days = split_days(CONFIG, VALIDATION)
    assert (day.min, day.max) == (days[0], days[-1])
    assert model.options == [model_name(CONFIG, each) for each in MODELS] and len(MODELS) == 8
    assert (period.value, day.value, model.value) == (VALIDATION, SAVED_DAY, LIVE_MODEL)
    assert len(page.tabs[NEXT_DAY].selectbox) == 0


def test_a_new_period_moves_the_day_picker_to_its_first_day_and_the_picked_day_stays(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    days = split_days(CONFIG, TEST)
    save(config, LIVE_MODEL, "H", TEST, ZONE, point_frame(day_index("H", days[0], days[-1])))
    page = pick(run_page(monkeypatch, config), day=SAVED_DAY + timedelta(days=5))

    page = pick(page, split=TEST)

    assert errors(page) == []
    day = page.date_input(key="day")
    assert (day.value, day.min, day.max) == (days[0], days[0], days[-1])
    assert headlines(page.tabs[SAVED_DAYS]) == [(name(ZONE), "Saturday 22 August 2026 · Hourly")]

    page = pick(pick(page, day=LONG_DAY), hours=5)

    assert errors(page) == []
    assert page.date_input(key="day").value == LONG_DAY
    assert headlines(page.tabs[SAVED_DAYS]) == [(name(ZONE), "Sunday 25 October 2026 · Hourly")]

    page = pick(page, split=VALIDATION)

    assert errors(page) == []
    assert page.date_input(key="day").value == SAVED_DAY


def test_the_model_picker_has_the_setting_name_and_the_about_line_under_it_and_keeps_its_model(
        tmp_path, monkeypatch):
    page = run_page(monkeypatch, tmp_config(tmp_path))

    for model in MODELS:
        page = pick(pick(page, model=model), hours=3 + MODELS.index(model))

        assert errors(page) == [], model
        tab = page.tabs[SAVED_DAYS]
        assert tab.selectbox(key="model").value == model
        assert [caption.value for caption in tab.caption] == [
            f"`{model}` · {model_about(CONFIG, model)}"]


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


def right_under_the_chart(tab) -> str:
    """The text of the element that follows the chart of a tab."""
    shown = [node for node in tab if hasattr(node, "value")]
    return shown[[node.type for node in shown].index("image") + 1].value


def test_on_a_clock_change_day_the_line_on_the_ranges_still_stands_first_under_the_chart(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    index = day_index("H", LONG_DAY, LONG_DAY)
    save(config, LIVE_MODEL, "H", TEST, ZONE, point_frame(index))
    # The forecast is 0.5 above the median and equals no level.
    save(config, INTERVALS[LIVE_MODEL], "H", TEST, ZONE, quantile_frame(index, level=49.5))

    page = pick(pick(run_page(monkeypatch, config), split=TEST), day=LONG_DAY)

    assert errors(page) == []
    tab = page.tabs[SAVED_DAYS]
    assert right_under_the_chart(tab) == (
        f"The ranges on the chart come from the saved forecasts of the model "
        f"{model_name(CONFIG, LIVE_MODEL)}. The line and the ranges come from separate fits, so "
        "the line can lie outside the 50% range.")
    shown = in_view(tab)
    assert "clocks go back" in shown[shown.index(right_under_the_chart(tab)) + 1]


def test_saved_days_says_whether_bands_are_shown_and_gives_the_coverage_of_a_banded_model(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    fill(config)

    page = pick(run_page(monkeypatch, config), model=PLAIN_MODEL)

    tab = page.tabs[SAVED_DAYS]
    names = "; ".join(model_name(CONFIG, model) for model in INTERVALS)
    assert lines_with(tab, "No ranges") == [
        f"No ranges are shown: none are saved for this day for the model "
        f"{model_name(CONFIG, PLAIN_MODEL)}. The models with saved ranges are: {names}."]
    assert right_under_the_chart(tab) == lines_with(tab, "No ranges")[0]
    assert lines_with(tab, "test days") == [] and lines_with(tab, RELIABLE) == []

    page = pick(page, model=LIVE_MODEL)

    tab = page.tabs[SAVED_DAYS]
    assert errors(page) == []
    assert lines_with(tab, "No ranges") == []
    assert right_under_the_chart(tab) == ("The ranges on the chart come from the saved forecasts "
                                          f"of the model {model_name(CONFIG, LIVE_MODEL)}.")
    table, heading, coverage = in_view(tab)[-3:]
    assert table.startswith("Ranked by price")
    # The day on screen is a validation day, and the line says that it speaks of the test days.
    assert RELIABLE in heading and coverage == coverage_text(ZONE, "hours")
    assert [line for line in lines(tab) if any(each in line for each in INTERVALS.values())] == []
    assert len(tab.image) == 1


def test_a_banded_model_whose_quantile_file_is_missing_is_drawn_without_bands_and_says_so(
        tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    save(config, LIVE_MODEL, "H", VALIDATION, ZONE, point_frame(day_index("H", SAVED_DAY,
                                                                          SAVED_DAY)))

    page = run_page(monkeypatch, config)

    tab = page.tabs[SAVED_DAYS]
    assert errors(page) == []
    assert LIVE_MODEL in INTERVALS
    assert len(tab.image) == 1 and len(tab.dataframe) == 1
    assert len(lines_with(tab, "No ranges",
                          f"for the model {model_name(CONFIG, LIVE_MODEL)}.")) == 1


def test_a_choice_without_a_saved_forecast_gets_one_line_and_no_chart(tmp_path, monkeypatch):
    config = tmp_config(tmp_path)
    fill(config)
    page = run_page(monkeypatch, config)

    page = pick(page, split=TEST)                              # no file of the test days

    tab = page.tabs[SAVED_DAYS]
    assert errors(page) == []
    assert lines(tab) == [f"No saved forecast exists for {name(ZONE)} on Saturday 22 August 2026, "
                          "on the hourly time step, from the model "
                          f"{model_name(CONFIG, LIVE_MODEL)}."]
    assert len(tab.image) == 0 and len(tab.dataframe) == 0

    page = pick(pick(page, split=VALIDATION), day=SAVED_DAY + timedelta(days=5))   # not in the file

    assert errors(page) == []
    assert len(lines_with(page.tabs[SAVED_DAYS], "No saved forecast exists")) == 1

    page = pick(page, day=SAVED_DAY, model=MODELS[-1])                # no file of this model

    assert errors(page) == []
    assert len(lines_with(page.tabs[SAVED_DAYS], "No saved forecast exists",
                          model_name(CONFIG, MODELS[-1]))) == 1
    assert len(page.tabs[NEXT_DAY].image) == 1                  # the other tab still draws


# The figures and the files.

def test_no_figure_stays_open_after_a_run(tmp_path, monkeypatch):
    # It cannot fail alone: Streamlit closes every figure when a run ends. See the next test.
    config = tmp_config(tmp_path)
    fill(config)

    page = run_page(monkeypatch, config)

    assert len(page.image) == 2
    assert plt.get_fignums() == []

    page = pick(page, zone=OTHER_ZONE, table="Q", model=PLAIN_MODEL)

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
    page = pick(page, zone=OTHER_ZONE, table="Q", hours=6, model=PLAIN_MODEL)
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

    # The page module is imported here as a module, not run as a script, so it shows nothing.
    monkeypatch.setattr("epf.dashboard.app.load_config", refuse)

    page = AppTest.from_function(run_main_script, default_timeout=TIMEOUT,
                                 kwargs={"config": config}).run()

    assert errors(page) == []
    assert page.slider(key="hours").max == 9
    assert len(lines_with(page.tabs[NEXT_DAY], "No next-day forecast exists yet")) == 1
    assert list(tmp_path.rglob("*")) == []


# The files of the page.

def test_the_page_file_ends_with_the_guard_that_streamlit_runs():
    text = APP_PATH.read_text(encoding="utf-8")

    assert text.endswith(GUARD)
    assert text.count('if __name__ == "__main__":') == 1


def imports_of(path: Path) -> tuple[dict[str, str], list[str]]:
    """The names that a file imports from a module, with that module, and its plain imports."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    sources = {alias.name: node.module for node in ast.walk(tree)
               if isinstance(node, ast.ImportFrom) for alias in node.names}
    plain = [alias.name for node in ast.walk(tree)
             if isinstance(node, ast.Import) for alias in node.names]
    return sources, plain


def test_the_page_takes_the_status_columns_from_the_live_tables_and_not_from_the_update_job():
    columns, _ = imports_of(STATUS_PATH)
    assert columns["FIRST_COLUMNS"] == columns["LAST_COLUMNS"] == "epf.live.tables"

    for path in (APP_PATH, STATUS_PATH):
        sources, plain = imports_of(path)
        assert "epf.live.update" not in [*sources.values(), *plain]
        assert sources.get("update") != "epf.live"             # from epf.live import update


def test_the_streamlit_config_serves_localhost_sends_no_data_and_hides_the_developer_options():
    settings = tomllib.loads(STREAMLIT_CONFIG.read_text(encoding="utf-8"))

    assert settings == {"server": {"showEmailPrompt": False, "address": "localhost"},
                        "browser": {"gatherUsageStats": False},
                        "client": {"toolbarMode": "viewer"}}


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
