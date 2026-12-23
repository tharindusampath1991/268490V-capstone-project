"""Tests for the status rules of the dashboard page, src/epf/dashboard/status.py.

They use status rows and small frames built here, a small config, and the
project config for the columns that it drops. No network, no file under data/
and no page. Frames have a UTC index, a delivery day is a day in market time,
Europe/Berlin, and prices are in EUR/MWh.
"""

import re
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from epf.config import REPO_ROOT, load_config, ordered_zones
from epf.dashboard.status import (
    CLOCKS_BACK,
    CLOCKS_FORWARD,
    NEGATIVE_PRICE,
    age_line,
    clock_change_line,
    empty_groups,
    filled_prices,
    has_empty_value,
    input_status,
    is_late,
    negative_line,
    ranges_line,
    status_groups,
    status_lines,
)
from epf.data.market_time import hourly_index, quarter_hour_index
from epf.evaluation.backtest import ACTUAL, FORECAST

STATUS_PATH = REPO_ROOT / "src" / "epf" / "dashboard" / "status.py"
COVERAGE_REPORT = REPO_ROOT / "docs" / "coverage_gate.md"
MARKET_TZ = "Europe/Berlin"
MAKE_INDEX = {"H": hourly_index, "Q": quarter_hour_index}
DAY = date(2026, 12, 22)            # 24 hours
LONG_DAY = date(2026, 10, 25)       # 25 hours
SHORT_DAY = date(2026, 3, 29)       # 23 hours
FILLED_DAYS = "2026-11-20 2026-12-19"
NO_DATA = "no data in the window"   # as status.csv holds it for a group without a column
NOT_USED = ("not used for this zone, because some of the past years measured had too few values "
            "of it")
LEVELS = [0.05, 0.25, 0.5, 0.75, 0.95]
# One input of two columns and one of one column. The first zone drops both columns of the
# first input, the second zone one of them, and the third zone none.
CONFIG = {
    "features": {"forecasts": {"wind": ["wind_onshore_forecast", "wind_offshore_forecast"],
                               "sun": ["solar_forecast"]}},
    "coverage_gate": {"drop_columns": [{"zone": "A", "column": "Wind Onshore"},
                                       {"zone": "A", "column": "Wind Offshore"},
                                       {"zone": "B", "column": "Wind Offshore"}]},
    "dashboard": {"model_names": {"a_1": {"name": "Model A"}, "b_2": {"name": "Model B, long"},
                                  "c_3": {"name": "Model C"}},
                  "intervals": {"a_1": "a_1_quantiles", "b_2": "b_2_quantiles"}}}


def status_row(**values) -> dict:
    """A status row of a forecast that was made, with the given values in place of its own."""
    return {"zone": "A", "made": True, "reason": "", "context_start": "2026-09-29T00:00:00+02:00",
            "context_days": 84, "filled_units": 0, "filled_days": "", "wind": 0, "sun": 0,
            "run_utc": "2026-12-21T09:30:00+00:00", "after_gate_closure": False, **values}


def day_frame(experiment: str, day: date) -> pd.DataFrame:
    """A forecast of 50 EUR/MWh on every market time unit of a day."""
    start, end = (pd.Timestamp(each, tz=MARKET_TZ) for each in (day, day + timedelta(days=1)))
    index = MAKE_INDEX[experiment](start, end)
    return pd.DataFrame({FORECAST: np.full(len(index), 50.0)}, index=index)


def range_frame() -> pd.DataFrame:
    """A saved day whose forecast is the median of its five levels, which stand 10 apart."""
    ranges = {f"quantile_{level:g}": 30.0 + 10.0 * place for place, level in enumerate(LEVELS)}
    return day_frame("H", DAY).assign(**ranges)


# The run.

@pytest.mark.parametrize("value, late", [
    (True, True), ("True", True), (False, False), ("False", False), ("", False)])
def test_a_late_run_is_told_from_a_value_or_a_text(value, late):
    assert is_late(status_row(after_gate_closure=value)) is late


@pytest.mark.parametrize("units, days, expected", [
    (96, FILLED_DAYS, ("96", ["2026-11-20", "2026-12-19"])),
    ("96", FILLED_DAYS, ("96", ["2026-11-20", "2026-12-19"])),
    (1, "2026-12-19", ("1", ["2026-12-19"])),
    (0, "", ("0", [])), ("0", "", ("0", [])), ("", "", ("0", []))])
def test_the_filled_prices_are_counted_from_a_number_a_text_or_an_empty_cell(units, days, expected):
    assert filled_prices(status_row(filled_units=units, filled_days=days)) == expected


def test_a_row_without_the_fill_columns_counts_no_filled_price():
    row = status_row()
    del row["filled_units"], row["filled_days"]

    assert filled_prices(row) == ("0", [])


@pytest.mark.parametrize("today, made, none", [
    (DAY - timedelta(days=2), None, None),
    (DAY - timedelta(days=1), None, None),
    (DAY, "This forecast is for today. No newer one exists.",
     "The newest saved run was for today."),
    (DAY + timedelta(days=1), "This forecast is old: its day was 1 day ago. No newer one exists.",
     "The newest saved run is old: its day was 1 day ago."),
    (date(2027, 1, 1), "This forecast is old: its day was 10 days ago. No newer one exists.",
     "The newest saved run is old: its day was 10 days ago.")])
def test_the_age_line_speaks_of_the_forecast_or_without_one_of_the_run(today, made, none):
    assert age_line(DAY, today, has_forecast=True) == made
    assert age_line(DAY, today, has_forecast=False) == none


def test_the_age_counts_calendar_days_over_a_clock_change():
    before, after = SHORT_DAY - timedelta(days=1), SHORT_DAY + timedelta(days=1)

    line = age_line(before, after, has_forecast=False)

    assert line == "The newest saved run is old: its day was 2 days ago."


@pytest.mark.parametrize("units, days, line", [
    (96, FILLED_DAYS, "96 missing past prices were filled, on 2 days."),
    ("24", "2026-11-20", "24 missing past prices were filled, on 1 day."),
    ("1", "2026-11-20", "1 missing past price was filled, on 1 day.")])
def test_the_status_lines_are_the_age_and_then_the_filled_prices(units, days, line):
    row = status_row(filled_units=units, filled_days=days)

    assert status_lines(DAY, DAY - timedelta(days=1), row) == [line]
    assert status_lines(DAY, DAY, row) == ["This forecast is for today. No newer one exists.", line]


def test_a_forecast_for_tomorrow_without_a_filled_price_has_no_status_line():
    assert status_lines(DAY, DAY - timedelta(days=1), status_row()) == []


# The inputs.

def test_the_groups_of_a_row_are_its_columns_between_the_fixed_ones_in_their_order():
    assert status_groups(status_row(a_new_input="")) == ["wind", "sun", "a_new_input"]


@pytest.mark.parametrize("value, text", [
    (0, "complete"), ("0", "complete"), (3, "missing for 3 of 24 hours"),
    ("24", "missing for 24 of 24 hours")])
def test_an_input_with_a_count_is_complete_or_missing_for_that_many_units(value, text):
    # A count is read as it is, also in a zone whose columns of the input are all dropped.
    assert input_status(CONFIG, status_row(wind=value), "wind", "24 hours") == text


@pytest.mark.parametrize("zone, group, text", [
    ("A", "wind", NOT_USED),                        # the config drops every column of the input
    ("B", "wind", "no data received"),              # it drops one of two
    ("C", "wind", "no data received"),              # it drops none
    ("A", "sun", "no data received"),               # it drops columns of another input only
    ("A", "a_new_input", "no data received")])      # it does not know the input
def test_an_input_without_a_count_is_not_used_only_when_the_config_drops_all_its_columns(
        zone, group, text):
    row = status_row(zone=zone, **{group: NO_DATA})

    assert input_status(CONFIG, row, group, "24 hours") == text


def test_a_config_that_drops_no_column_explains_no_missing_input():
    config = {**CONFIG, "coverage_gate": {}}

    assert input_status(config, status_row(wind=NO_DATA), "wind", "24 hours") == "no data received"


def test_the_project_config_explains_a_missing_solar_forecast_only_where_it_drops_solar():
    config = load_config()
    zones = [zone.key for zone in ordered_zones(config)]
    solar = [mark["zone"] for mark in config["coverage_gate"]["drop_columns"]
             if mark["column"] == "Solar"]
    explained = [(zone, group) for zone in zones for group in config["features"]["forecasts"]
                 if input_status(config, {"zone": zone, group: NO_DATA}, group, "24 hours")
                 == NOT_USED]

    # One zone drops its offshore wind only. It still has a wind forecast.
    assert "Wind Offshore" in [mark["column"] for mark in config["coverage_gate"]["drop_columns"]]
    assert solar
    assert explained == [(zone, "solar_forecast") for zone in zones if zone in solar]


def test_the_reason_of_an_unused_input_is_true_of_every_column_that_the_config_drops():
    gate = load_config()["coverage_gate"]
    report = COVERAGE_REPORT.read_text(encoding="utf-8")
    by_year = report.split("### Share of expected time steps present, by year")[1].split("###")[0]
    shares = {}
    for line in by_year.splitlines():
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if cells[-1].endswith("%"):
            zone, _, column, *years = cells
            shares[zone, column] = [0.0 if year == "-" else float(year.rstrip("%")) / 100
                                    for year in years]

    for mark in gate["drop_columns"]:
        years = shares[mark["zone"], mark["column"]]
        few = [share for share in years if share < gate["forecast_min_share"]]
        assert 2 <= len(few) < len(years), mark                 # "some of the past years"


@pytest.mark.parametrize("zone, value, empty", [
    ("A", 2, True), ("A", 0, False), ("A", "24", True), ("A", "0", False),
    ("A", NO_DATA, False),                          # the config drops the wind of this zone
    ("C", NO_DATA, True)])                          # it drops none
def test_an_input_has_an_empty_value_by_its_count_or_without_one_when_the_config_keeps_it(
        zone, value, empty):
    assert has_empty_value(CONFIG, status_row(zone=zone, wind=value), "wind") is empty


@pytest.mark.parametrize("zone, wind, sun, groups", [
    ("A", 0, "0", []), ("A", 2, "24", ["wind", "sun"]), ("A", "", 1, ["sun"]),
    ("A", NO_DATA, NO_DATA, ["sun"]),               # the config drops the wind of this zone
    ("B", NO_DATA, 0, ["wind"]),                    # it drops one of two wind columns
    ("C", NO_DATA, NO_DATA, ["wind", "sun"])])      # it drops none
def test_the_empty_groups_have_a_count_above_0_or_no_data_although_the_config_keeps_them(
        zone, wind, sun, groups):
    assert empty_groups(CONFIG, status_row(zone=zone, wind=wind, sun=sun)) == groups


# The ranges of a saved day.

RANGES = "The ranges on the chart come from the saved forecasts of the model Model A."
SEPARATE = ("The line and the ranges come from separate fits, so the line can lie outside the 50% "
            "range.")


def test_the_line_on_the_ranges_names_the_model_of_the_ranges_or_the_models_that_have_some():
    assert ranges_line(CONFIG, range_frame(), "a_1") == RANGES
    assert ranges_line(CONFIG, day_frame("H", DAY), "c_3") == (
        "No ranges are shown: none are saved for this day for the model Model C. The models with "
        "saved ranges are: Model A; Model B, long.")


@pytest.mark.parametrize("units", [1, 24])
def test_a_forecast_that_is_no_value_of_its_ranges_is_said_to_come_from_a_separate_fit(units):
    frame = range_frame()
    frame.iloc[:units, 0] = 50.5

    assert ranges_line(CONFIG, frame, "a_1") == f"{RANGES} {SEPARATE}"


def test_a_forecast_from_the_fit_of_its_ranges_gets_no_sentence_on_separate_fits():
    swapped = range_frame()
    # The levels are sorted when they are saved, so the median of the model can be saved as the
    # level beside it, and the forecast is then the value of another level.
    swapped.iloc[3, 0] = 40.0
    gap = range_frame()
    gap.iloc[5, 0] = np.nan
    gap.iloc[6, 1:] = np.nan
    empty = range_frame() * np.nan

    for frame in (swapped, gap, empty):
        assert ranges_line(CONFIG, frame, "a_1") == RANGES


# The unusual days.

@pytest.mark.parametrize("experiment, day, picked, line", [
    ("H", DAY, 24, None), ("Q", DAY, 96, None),
    ("H", SHORT_DAY, 23, CLOCKS_FORWARD), ("Q", SHORT_DAY, 92, CLOCKS_FORWARD),
    ("H", LONG_DAY, 24, f"{CLOCKS_BACK} The table holds 24 of the 25 hours: the most expensive one "
                        "is not in it."),
    ("Q", LONG_DAY, 96, f"{CLOCKS_BACK} The table holds 96 of the 100 quarter-hours: the 4 most "
                        "expensive ones are not in it."),
    ("H", LONG_DAY, 25, CLOCKS_BACK), ("H", LONG_DAY, 23, CLOCKS_BACK),
    ("Q", LONG_DAY, 95, CLOCKS_BACK), ("H", LONG_DAY, 0, CLOCKS_BACK)])
def test_a_day_of_23_or_25_hours_has_a_line_that_counts_what_the_table_leaves_out(
        experiment, day, picked, line):
    frame = day_frame(experiment, day)

    assert clock_change_line(frame, frame.index[:picked], experiment, MARKET_TZ) == line


def test_the_day_is_the_one_of_the_market_time_zone_and_a_missing_row_changes_nothing():
    frame = day_frame("H", LONG_DAY)
    # 00:00 on 25 October in Berlin is 22:00 on 24 October in UTC.
    assert frame.index[0] == pd.Timestamp("2026-10-24 22:00", tz="UTC")

    assert clock_change_line(frame.iloc[:1], frame.index[:0], "H", MARKET_TZ) == CLOCKS_BACK
    assert clock_change_line(day_frame("H", DAY).drop(day_frame("H", DAY).index[1]),
                             frame.index[:0], "H", MARKET_TZ) is None


def test_the_line_of_a_day_of_25_hours_counts_an_hour_right_without_its_second_row():
    frame = day_frame("Q", LONG_DAY)
    frame = frame.drop(frame.index[1])

    line = clock_change_line(frame, frame.index[:95], "Q", MARKET_TZ)

    assert line == (f"{CLOCKS_BACK} The table holds 95 of the 99 quarter-hours: the 4 most "
                    "expensive ones are not in it.")


@pytest.mark.parametrize("forecast, actual, subject", [
    (-1.0, 5.0, "The forecast falls"), (5.0, -1.0, "The actual price falls"),
    (-1.0, -1.0, "The forecast and the actual price fall"), (0.0, 0.0, None),
    (-0.004, -0.004, None), (-0.006, np.nan, "The forecast falls"), (np.nan, np.nan, None)])
def test_a_price_below_0_is_named_by_its_line(forecast, actual, subject):
    frame = day_frame("H", DAY).assign(**{ACTUAL: 60.0})
    frame.iloc[4] = [forecast, actual]

    line = negative_line(frame)

    assert line == (None if subject is None else f"{subject} below 0 on this day. {NEGATIVE_PRICE}")


def test_a_live_forecast_has_no_actual_price_and_its_ranges_do_not_count_as_below_0():
    index = day_frame("H", DAY).index
    frame = pd.DataFrame({"quantile_0.05": -10.0, "quantile_0.5": 5.0, "quantile_0.95": 20.0},
                         index=index)

    assert negative_line(frame) is None
    assert negative_line(frame - 6.0) == f"The forecast falls below 0 on this day. {NEGATIVE_PRICE}"


# The code.

def test_the_status_code_names_no_model_no_zone_and_no_column_and_does_not_import_streamlit():
    config = load_config()
    names = list(config["models"])
    names += [str(zone[key]) for zone in config["zones"] for key in ("key", "energy_charts")]
    names += [zone["country"] for zone in config["zones"]]
    names += [mark["column"] for mark in config["coverage_gate"]["drop_columns"]]
    names += [*config["backtest"]["day_ahead_columns"], *config["features"]["forecasts"]]

    text = STATUS_PATH.read_text(encoding="utf-8")

    assert [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)] == []
    assert re.search(r"^\s*(import|from)\s+streamlit", text, flags=re.MULTILINE) is None
