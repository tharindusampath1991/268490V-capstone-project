"""Tests for the error-slices command.

They use hand-made prices, flags and forecast files, or a small synthetic
project in a temporary folder: price tables and forecast files written the
way the build and the backtest write them. No network and no data files.
The market time is Europe/Berlin. Prices and errors are in EUR/MWh.
"""

import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

from epf.data.market_time import hourly_index, quarter_hour_index
from epf.data.splits import TEST, VALIDATION, split_range
from epf.data.validate import table_path
from epf.evaluation import results, slices, tables
from epf.evaluation.backtest import ACTUAL, EXPERIMENTS, FORECAST
from epf.evaluation.firmness import REFERENCE, split_index
from epf.evaluation.results import read_rows
from epf.evaluation.slices import (
    ALL,
    CSV_COLUMNS,
    HOLIDAY,
    HOURS,
    NAMED,
    NEGATIVE,
    SLICES,
    SPIKE,
    WEEKEND,
    all_rows,
    csv_text,
    hour_table,
    output_paths,
    run,
    slice_flags,
    slice_rows,
    slice_table,
    slices_text,
    units_per_day,
    units_table,
    zone_flags,
)

MARKET_TZ = "Europe/Berlin"


def market_index(start: str, end: str, make_index=hourly_index) -> pd.DatetimeIndex:
    """The units from 00:00 market time on start to 00:00 on end, as a UTC index."""
    return make_index(pd.Timestamp(start, tz=MARKET_TZ), pd.Timestamp(end, tz=MARKET_TZ))


def flags_for(start: str, end: str, holidays: set[date] | None = None,
              price: pd.Series | None = None, make_index=hourly_index, window: int = 4,
              sd: float = 3) -> pd.DataFrame:
    """The flags of the units from start to end. Without a price every price is 10."""
    index = market_index(start, end, make_index)
    if price is None:
        price = pd.Series(10.0, index=index)
    return slice_flags(price, index, frozenset(holidays or set()), MARKET_TZ, window, sd)


# The flags.

def test_the_units_of_a_day_come_from_the_index_function():
    assert units_per_day(hourly_index) == 24
    assert units_per_day(quarter_hour_index) == 96


def test_the_flags_have_one_column_per_slice_and_the_index_down():
    flags = flags_for("2026-08-14", "2026-08-15")
    assert list(flags.columns) == SLICES
    assert flags.index.equals(market_index("2026-08-14", "2026-08-15"))
    assert (flags.dtypes == bool).all()


def test_a_holiday_on_a_saturday_is_in_the_weekend_and_in_the_holiday_slice():
    # Fri 14 Aug to Sun 16 Aug 2026, hourly, holiday on Sat 15 Aug
    flags = flags_for("2026-08-14", "2026-08-17", holidays={date(2026, 8, 15)})
    assert flags[WEEKEND].sum() == 48 and flags[HOLIDAY].sum() == 24
    assert (flags[WEEKEND] & flags[HOLIDAY]).sum() == 24
    assert flags[ALL].all()


def test_a_holiday_on_a_working_day_is_not_in_the_weekend_slice():
    # Tue 14 Jul 2026
    flags = flags_for("2026-07-14", "2026-07-15", holidays={date(2026, 7, 14)})
    assert flags[HOLIDAY].sum() == 24
    assert flags[WEEKEND].sum() == 0


def test_a_price_of_zero_is_not_negative_and_a_price_below_zero_is():
    index = market_index("2026-08-14", "2026-08-15")
    price = pd.Series(10.0, index=index)
    price.iloc[3] = 0.0
    price.iloc[5] = -0.01
    flags = flags_for("2026-08-14", "2026-08-15", price=price)
    assert flags[NEGATIVE].tolist() == [position == 5 for position in range(24)]


def test_the_hour_is_the_hour_in_market_time_in_which_the_unit_starts():
    # 22:00 UTC on 2026-08-14 is hour 0 of 2026-08-15 in market time
    flags = flags_for("2026-08-15", "2026-08-16")
    first = pd.Timestamp("2026-08-14 22:00", tz="UTC")
    assert flags.index[0] == first
    assert flags.loc[first, "hour 0"]
    assert flags.loc[pd.Timestamp("2026-08-15 21:00", tz="UTC"), "hour 23"]
    assert flags["hour 0"].sum() == 1


def test_a_quarter_hour_is_in_the_hour_slice_of_its_hour():
    flags = flags_for("2026-08-15", "2026-08-16", make_index=quarter_hour_index)
    assert len(flags) == 96
    assert flags[HOURS].sum().tolist() == [4] * 24
    assert flags.loc[pd.Timestamp("2026-08-15 07:45", tz="UTC"), "hour 9"]


def test_every_unit_is_in_exactly_one_hour_slice():
    flags = flags_for("2026-10-23", "2026-10-27")
    assert (flags[HOURS].sum(axis=1) == 1).all()
    assert len(flags) == 97


def test_the_day_of_25_hours_has_hour_2_twice_and_25_weekend_units():
    # Sun 2026-10-25
    flags = flags_for("2026-10-25", "2026-10-26")
    assert len(flags) == 25
    assert flags["hour 2"].sum() == 2
    assert flags[WEEKEND].sum() == 25


def test_the_day_of_23_hours_has_no_hour_2_and_23_weekend_units():
    # Sun 2026-03-29
    flags = flags_for("2026-03-29", "2026-03-30")
    assert len(flags) == 23
    assert flags["hour 2"].sum() == 0
    assert flags[WEEKEND].sum() == 23


def test_a_spike_is_judged_on_the_window_of_units_before_it():
    # prices 1 2 1 2 then 4, window 4, sd 3: mean 1.5, sd 0.5774, threshold 3.232. 4 is a spike,
    # 3 is not
    index = market_index("2026-08-14", "2026-08-15")
    for last, spike in [(4.0, True), (3.0, False)]:
        price = pd.Series(10.0, index=index)
        price.iloc[:5] = [1.0, 2.0, 1.0, 2.0, last]
        flags = flags_for("2026-08-14", "2026-08-15", price=price)
        assert flags[SPIKE].iloc[4] == spike
        assert not flags[SPIKE].iloc[:4].any()


def test_the_spike_flag_uses_the_prices_before_the_first_unit_of_the_split():
    # the first unit of the index is a spike only because of the history before it
    index = market_index("2026-08-14", "2026-08-15")
    history = pd.Series([1.0, 2.0, 1.0, 2.0], index=index[:4] - timedelta(hours=4))
    price = pd.concat([history, pd.Series(4.0, index=index)])
    flags = flags_for("2026-08-14", "2026-08-15", price=price)
    assert flags.index.equals(index)
    assert flags[SPIKE].iloc[0]
    assert flags[SPIKE].sum() == 1


def test_a_unit_without_a_full_window_is_no_spike():
    index = market_index("2026-08-14", "2026-08-15")
    price = pd.Series(1.0, index=index)
    price.iloc[1:4] = [2.0, 1.0, 100.0]
    flags = flags_for("2026-08-14", "2026-08-15", price=price)
    assert not flags[SPIKE].iloc[:4].any()


# The numbers.

ACTUAL_PRICES = [10.0, -5.0, 0.0, 20.0]
NAIVE_FORECASTS = [12.0, -1.0, 0.0, 10.0]    # errors 2 4 0 10
GOOD_FORECASTS = [11.0, -3.0, 1.0, 15.0]     # errors 1 2 1 5


def four_units() -> pd.DatetimeIndex:
    """Hours 0 to 3 of Fri 2026-08-14 in market time, as a UTC index."""
    return market_index("2026-08-14", "2026-08-15")[:4]


def one_zone(forecasts: dict[str, list[float]], actual: list[float],
             holidays: set[date] | None = None) -> tuple[dict, pd.DataFrame]:
    """The forecast files of some models in one zone on four units, and the flags of the zone."""
    index = four_units()
    price = pd.Series(actual, index=index)
    files = {model: pd.DataFrame({FORECAST: values, ACTUAL: actual}, index=index)
             for model, values in forecasts.items()}
    flags = slice_flags(price, index, frozenset(holidays or set()), MARKET_TZ, 4, 3)
    return files, flags


def hand_worked(zone_keys: list[str] | None = None) -> pd.DataFrame:
    """The rows of slice_rows of the hand-worked numbers, the same in every zone. Zone A alone."""
    zone_keys = zone_keys or ["A"]
    files, flags = one_zone({REFERENCE: NAIVE_FORECASTS, "good": GOOD_FORECASTS}, ACTUAL_PRICES)
    scored = {(model, zone): frame for zone in zone_keys for model, frame in files.items()}
    return slice_rows(scored, {zone: flags for zone in zone_keys}, [REFERENCE, "good"], zone_keys)


def row_of(rows: pd.DataFrame, name: str, zone: str, model: str) -> pd.Series:
    """The one row of a slice, zone and model."""
    found = rows[(rows["slice"] == name) & (rows["zone"] == zone) & (rows["model"] == model)]
    assert len(found) == 1
    return found.iloc[0]


def test_the_numbers_of_a_slice_are_worked_by_hand():
    # actual 10 -5 0 20. naive 12 -1 0 10: errors 2 4 0 10. model 11 -3 1 15: errors 1 2 1 5
    rows = hand_worked()
    every = row_of(rows, ALL, "A", "good")
    assert every["mtus"] == 4
    assert row_of(rows, ALL, "A", REFERENCE)["mae"] == pytest.approx(4.0)
    assert every["mae"] == pytest.approx(2.25)
    assert every["relative_mae"] == pytest.approx(0.5625)
    negative = row_of(rows, NEGATIVE, "A", "good")
    assert negative["mtus"] == 1
    assert row_of(rows, NEGATIVE, "A", REFERENCE)["mae"] == pytest.approx(4.0)
    assert negative["mae"] == pytest.approx(2.0)
    assert negative["relative_mae"] == pytest.approx(0.5)


def test_the_reference_has_a_relative_mae_of_one():
    rows = hand_worked()
    reference = rows[(rows["model"] == REFERENCE) & (rows["mtus"] > 0)
                     & (rows["slice"] != "hour 2")]
    assert len(reference) > 0
    assert (reference["relative_mae"] == 1.0).all()


def test_an_empty_slice_has_no_units_and_empty_numbers():
    rows = hand_worked()
    for name in [SPIKE, WEEKEND, HOLIDAY, "hour 4", "hour 23"]:
        for model in [REFERENCE, "good"]:
            row = row_of(rows, name, "A", model)
            assert row["mtus"] == 0
            assert pd.isna(row["mae"]) and pd.isna(row["relative_mae"])


def test_a_slice_on_which_the_reference_has_no_error_has_an_empty_relative_mae():
    # the third unit only: hour 2, where the naive error is 0 and the error of good is 1
    rows = hand_worked()
    good = row_of(rows, "hour 2", "A", "good")
    reference = row_of(rows, "hour 2", "A", REFERENCE)
    assert good["mtus"] == 1 and good["mae"] == pytest.approx(1.0)
    assert reference["mae"] == 0.0
    assert pd.isna(good["relative_mae"]) and pd.isna(reference["relative_mae"])


def test_the_rows_stand_slice_by_slice_zone_by_zone_model_by_model():
    rows = hand_worked(["C", "A"])
    assert list(rows.columns) == ["slice", "zone", "model", "mtus", "mae", "relative_mae"]
    assert list(zip(rows["slice"], rows["zone"], rows["model"])) == [
        (name, zone, model) for name in SLICES for zone in ["C", "A"]
        for model in [REFERENCE, "good"]]
    assert rows["mtus"].dtype.kind == "i"


def test_a_forecast_file_with_another_index_is_refused():
    files, flags = one_zone({REFERENCE: NAIVE_FORECASTS, "good": GOOD_FORECASTS}, ACTUAL_PRICES)
    scored = {(REFERENCE, "A"): files[REFERENCE], ("good", "A"): files["good"].iloc[:3]}
    with pytest.raises(ValueError) as error:
        slice_rows(scored, {"A": flags}, [REFERENCE, "good"], ["A"])
    assert "good" in str(error.value) and "zone A" in str(error.value)


def two_zones_with_a_holiday_in_a() -> pd.DataFrame:
    """Rows of the zones A and C. A has a holiday on its four units and C has none."""
    forecasts = {REFERENCE: NAIVE_FORECASTS, "good": GOOD_FORECASTS}
    files_a, flags_a = one_zone(forecasts, ACTUAL_PRICES, {date(2026, 8, 14)})
    files_c, flags_c = one_zone(forecasts, ACTUAL_PRICES)
    scored = {**{(model, "A"): frame for model, frame in files_a.items()},
              **{(model, "C"): frame for model, frame in files_c.items()}}
    return slice_rows(scored, {"A": flags_a, "C": flags_c}, [REFERENCE, "good"], ["A", "C"])


def test_the_mean_of_a_slice_table_is_empty_when_one_zone_has_no_unit():
    table = slice_table(two_zones_with_a_holiday_in_a(), HOLIDAY, ["A", "C"])
    assert list(table.columns) == [tables.MODEL, "A", "C", tables.MEAN]
    good = table[table[tables.MODEL] == "good"].iloc[0]
    assert good["A"] == pytest.approx(0.5625)
    assert pd.isna(good["C"]) and pd.isna(good[tables.MEAN])


def test_a_slice_table_sorts_the_models_by_their_mean():
    table = slice_table(two_zones_with_a_holiday_in_a(), ALL, ["A", "C"])
    assert table[tables.MODEL].tolist() == ["good", REFERENCE]
    assert table[tables.MEAN].tolist() == pytest.approx([0.5625, 1.0])


def test_the_units_table_shows_the_five_named_slices_per_zone():
    table = units_table(two_zones_with_a_holiday_in_a(), ["C", "A"])
    assert list(table.columns) == ["Slice", "C", "A"]
    assert table["Slice"].tolist() == NAMED
    assert table.to_dict("list") == {"Slice": NAMED, "C": [4, 0, 1, 0, 0], "A": [4, 0, 1, 0, 4]}
    assert tables.to_markdown(table).splitlines()[2] == "| all | 4 | 4 |"


def test_the_hour_table_is_the_mean_over_the_zones_per_model():
    forecasts = {REFERENCE: NAIVE_FORECASTS, "good": GOOD_FORECASTS}
    files_a, flags_a = one_zone(forecasts, ACTUAL_PRICES)
    # In zone C good has the errors 3 4 1 10: hour 0 gives 3 / 2, hour 1 gives 4 / 4
    files_c, flags_c = one_zone({REFERENCE: NAIVE_FORECASTS,
                                 "good": [13.0, -9.0, 1.0, 10.0]}, ACTUAL_PRICES)
    scored = {**{(model, "A"): frame for model, frame in files_a.items()},
              **{(model, "C"): frame for model, frame in files_c.items()}}
    rows = slice_rows(scored, {"A": flags_a, "C": flags_c}, [REFERENCE, "good"], ["A", "C"])
    table = hour_table(rows, ["good", REFERENCE], ["A", "C"])
    assert list(table.columns) == ["Hour", "good", REFERENCE]
    assert table["Hour"].tolist() == list(range(24))
    assert table.loc[0, "good"] == pytest.approx((0.5 + 1.5) / 2)
    assert table.loc[1, "good"] == pytest.approx((0.5 + 1.0) / 2)
    assert table.loc[3, "good"] == pytest.approx((0.5 + 1.0) / 2)
    assert table.loc[0, REFERENCE] == pytest.approx(1.0)
    assert pd.isna(table.loc[2, "good"]) and pd.isna(table.loc[4, "good"])
    assert tables.to_markdown(table).splitlines()[2] == "| 0 | 1.0000 | 1.0000 |"


# The command, on a small project in a temporary folder.
#
# The zones A (holidays of DE) and C (of FR) are core zones, B (of PL) is an extra zone. The
# validation days are Sat 2026-07-11 to Tue 2026-07-14, the test days 2026-07-15 and
# 2026-07-16. Tue 14 Jul is a holiday in FR and not in DE. The price tables start three days
# before the validation days, so the spike window of two days has its history.

MODELS = ["naive", "mstl", "lgbm"]
TABLE_START = "2026-07-08"
TABLE_END = "2026-07-17"
CORE = ["A", "C"]


def project_config(tmp_path) -> dict:
    """A config with the core zones A and C, the extra zone B and three models to compare."""
    return {
        "market": {"timezone": MARKET_TZ},
        "paths": {"processed": str(tmp_path / "processed"),
                  "forecasts": str(tmp_path / "forecasts"),
                  "results": str(tmp_path / "results")},
        "data": {"end": "2026-07-16"},
        "splits": {"validation_start": "2026-07-11", "test_start": "2026-07-15"},
        "backtest": {"price_column": "price", "test_models": list(MODELS)},
        "models": {"naive": {"lag_days": 7}},
        "eda": {"spike_window_days": 2, "spike_sd": 3},
        "zones": [{"key": "B", "holiday_country": "PL", "group": "extra"},
                  {"key": "A", "holiday_country": "DE", "group": "core"},
                  {"key": "C", "holiday_country": "FR", "group": "core"}],
    }


def table_prices(length: int, zone_index: int) -> list[float]:
    """Prices of a table: a pattern of five values with some negative prices and some spikes.

    A 45 after 42 and 43 is a spike for a window of two units but not for a window of days.
    """
    prices = [40.0 + (position + zone_index) % 5 for position in range(length)]
    tops = [position for position in range(length // 2, length)
            if (position + zone_index) % 5 == 4]
    for position in tops[::7]:
        prices[position] = 45.0
    for position in range(length // 2, length, 37):
        prices[position] = -5.0
    for position in range(length // 2 + 11, length, 53):
        prices[position] = 70.0
    return prices


def save_tables(config: dict) -> None:
    """Write the hourly and the quarter-hour table of every zone, with a price and a load column."""
    for experiment, (table_name, make_index) in EXPERIMENTS.items():
        index = market_index(TABLE_START, TABLE_END, make_index)
        for zone_index, zone in enumerate(config["zones"]):
            path = table_path(Path(config["paths"]["processed"]), table_name, zone["key"])
            path.parent.mkdir(parents=True, exist_ok=True)
            frame = pd.DataFrame({"load": 1000.0, "price": table_prices(len(index), zone_index)},
                                 index=index)
            frame.to_parquet(path)


def read_price(config: dict, experiment: str, zone: str) -> pd.Series:
    """The price column of a saved table."""
    table_name, _ = EXPERIMENTS[experiment]
    return pd.read_parquet(table_path(Path(config["paths"]["processed"]), table_name,
                                      zone))["price"]


def scored_file(config: dict, model: str, experiment: str, split: str,
                zone: str) -> pd.DataFrame:
    """Forecast and actual price of one model and zone: the table price plus an error."""
    index = split_index(config, experiment, split)
    actual = read_price(config, experiment, zone).loc[index]
    step = MODELS.index(model) + 1
    error = [step * (1 + position % 3) * (-1) ** position for position in range(len(index))]
    return pd.DataFrame({FORECAST: actual + error, ACTUAL: actual})


def save_forecasts(config: dict) -> None:
    """Write the forecast file of every model, experiment, split and zone."""
    for model in MODELS:
        for experiment in EXPERIMENTS:
            for split in [VALIDATION, TEST]:
                for zone in config["zones"]:
                    results.write_forecasts(Path(config["paths"]["forecasts"]), model,
                                            experiment, split, zone["key"],
                                            scored_file(config, model, experiment, split,
                                                        zone["key"]))


def project(tmp_path) -> dict:
    """The config of project_config with its price tables and forecast files saved."""
    config = project_config(tmp_path)
    save_tables(config)
    save_forecasts(config)
    return config


def files_under(folder: Path) -> dict[Path, bytes]:
    """Every file under a folder with its content."""
    return {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def core_text(config: dict, split: str = VALIDATION) -> tuple[pd.DataFrame, str]:
    """The rows and the text of the core zones of a project."""
    rows = all_rows(config, "core", CORE, split)
    return rows, slices_text(rows, config, "core", split, CORE)


@pytest.mark.parametrize("experiment, units", [("H", 24), ("Q", 96)])
def test_zone_flags_read_the_price_column_and_a_window_of_the_days_times_the_units(
        tmp_path, experiment, units):
    config = project(tmp_path)
    flags = zone_flags(config, CORE, experiment, VALIDATION)
    index = split_index(config, experiment, VALIDATION)
    assert list(flags) == CORE
    for zone in CORE:
        price = read_price(config, experiment, zone)
        before_test = price[price.index < split_range(config, VALIDATION)[1]]
        holidays = frozenset({date(2026, 7, 14)} if zone == "C" else set())
        expected = slice_flags(before_test, index, holidays, MARKET_TZ, 2 * units, 3)
        pd.testing.assert_frame_equal(flags[zone], expected)
        assert flags[zone][SPIKE].any() and flags[zone][NEGATIVE].any()
        too_short = slice_flags(before_test, index, holidays, MARKET_TZ, 2, 3)
        assert not flags[zone][SPIKE].equals(too_short[SPIKE])


@pytest.mark.parametrize("experiment, units", [("H", 24), ("Q", 96)])
def test_zone_flags_take_the_holidays_of_the_country_of_each_zone(tmp_path, experiment, units):
    config = project(tmp_path)
    flags = zone_flags(config, ["A", "C", "B"], experiment, VALIDATION)
    assert flags["A"][HOLIDAY].sum() == 0
    assert flags["B"][HOLIDAY].sum() == 0
    assert flags["C"][HOLIDAY].sum() == units
    holiday_units = flags["C"].index[flags["C"][HOLIDAY]].tz_convert(MARKET_TZ)
    assert set(holiday_units.date) == {date(2026, 7, 14)}
    assert flags["A"][WEEKEND].sum() == 2 * units


def test_the_text_starts_with_the_title_the_source_the_models_and_the_rules(tmp_path):
    config = project(tmp_path)
    config["eda"] = {"spike_window_days": 3, "spike_sd": 2.5}
    _, text = core_text(config)
    lines = text.splitlines()
    assert lines[0] == "# Error slices, validation days, core zones"
    assert lines[2] == ("This file is written by `python -m epf.evaluation.slices --split "
                        "validation` from the forecast files and the price tables and is not "
                        "edited by hand.")
    assert lines[4] == "Models: naive, mstl, lgbm."
    assert lines[6] == "## Rules"
    assert lines[8:14] == [
        "- all: every market time unit of the split.",
        "- spike: the actual price is above the mean plus 2.5 standard deviations of the prices "
        "of the 3 days before it, in the table of the experiment (docs/DECISIONS.md, entry 38).",
        "- negative: the actual price is below zero. A price of zero is not negative.",
        "- weekend: the unit starts on a Saturday or Sunday in market time.",
        "- holiday: the unit starts on a holiday of the country of the zone, on any weekday.",
        "- hour: the hour of the day in market time in which the unit starts.",
    ]
    assert lines[15] == (
        "A unit can be in more than one slice. The relative MAE is the MAE of a model divided "
        "by the MAE of naive on the same units, and lower is better. An empty cell means that "
        "the slice has no unit in that zone, or that the MAE of naive is zero there. A mean is "
        "empty when one zone has an empty cell.")
    assert lines[17] == "## Experiment H"
    assert text.endswith(".\n") and not text.endswith("\n\n")


def test_the_text_holds_the_tables_of_each_experiment_in_order(tmp_path):
    rows, text = core_text(project(tmp_path))
    places = []
    for experiment in ["H", "Q"]:
        part = rows[rows["experiment"] == experiment]
        blocks = [f"## Experiment {experiment}",
                  "### Market time units per slice\n\n"
                  + tables.to_markdown(units_table(part, CORE))]
        blocks += [f"### Relative MAE, {name}\n\n"
                   + tables.to_markdown(slice_table(part, name, CORE)) for name in NAMED]
        blocks.append("### Relative MAE by hour of the day, mean over the zones\n\n"
                      + tables.to_markdown(hour_table(part, MODELS, CORE)))
        for block in blocks:
            places.append(text.index(block, places[-1] + 1 if places else 0))
    assert text.index("## Rules") < places[0] and places[-1] < text.index("## Notes")
    assert text.count("### Market time units per slice") == 2
    assert text.count("### Relative MAE, ") == 10


def test_the_notes_hold_the_lag_of_the_naive_entry(tmp_path):
    config = project(tmp_path)
    config["models"]["naive"]["lag_days"] = 9
    _, text = core_text(config)
    assert text[text.index("## Notes"):] == (
        "## Notes\n\n"
        "- The spike and the negative slice are picked by the realised price, which no forecast "
        "knows in advance.\n"
        "- The reference model naive repeats the price of 9 days before, so it is weak on spikes "
        "by its construction.\n"
        "- A slice with few units gives a noisy value. The first table of each experiment shows "
        "the units.\n"
        "- The hour values of each zone stand in the CSV file.\n")


def test_the_text_holds_no_date_of_today_and_no_delivery_day(tmp_path):
    _, text = core_text(project(tmp_path))
    assert pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d") not in text
    assert "2026-07" not in text


def test_run_writes_both_files_of_every_zone_group_and_prints_the_text_and_the_paths(
        tmp_path, capsys):
    config = project(tmp_path)
    run(config, VALIDATION)
    folder = tmp_path / "results"
    printed = capsys.readouterr().out
    for group, zone_keys in {"core": CORE, "extra": ["B"]}.items():
        rows = all_rows(config, group, zone_keys, VALIDATION)
        text = slices_text(rows, config, group, VALIDATION, zone_keys)
        csv_path, text_path = output_paths(config, group, VALIDATION)
        assert csv_path == folder / f"slices_{group}_validation.csv"
        assert text_path == folder / f"slices_{group}_validation.md"
        assert text_path.read_bytes() == text.encode("utf-8")
        assert csv_path.read_bytes() == csv_text(rows).encode("utf-8")
        assert text in printed
        assert f"Wrote {csv_path}" in printed and f"Wrote {text_path}" in printed
    assert printed.index("core zones") < printed.index("extra zones")


def test_the_csv_has_the_columns_and_one_row_per_experiment_slice_zone_and_model(tmp_path):
    config = project(tmp_path)
    run(config, VALIDATION)
    rows = read_rows(tmp_path / "results" / "slices_core_validation.csv")
    assert list(rows.columns) == CSV_COLUMNS
    assert len(rows) == len(EXPERIMENTS) * len(SLICES) * len(CORE) * len(MODELS)
    assert set(rows["split"]) == {VALIDATION}
    assert rows["experiment"].tolist() == ["H"] * (len(rows) // 2) + ["Q"] * (len(rows) // 2)
    pd.testing.assert_frame_equal(rows, all_rows(config, "core", CORE, VALIDATION),
                                  check_dtype=False)
    every = rows[rows["slice"] == ALL]
    assert set(every.loc[every["experiment"] == "H", "mtus"]) == {96}
    assert set(every.loc[every["experiment"] == "Q", "mtus"]) == {384}


def test_both_files_have_lf_line_ends(tmp_path):
    run(project(tmp_path), VALIDATION)
    for name in ["slices_core_validation.csv", "slices_core_validation.md"]:
        content = (tmp_path / "results" / name).read_bytes()
        assert b"\r" not in content
        assert content.count(b"\n") > 10
        assert content.endswith(b"\n")


def test_a_second_run_writes_the_same_bytes(tmp_path):
    config = project(tmp_path)
    run(config, VALIDATION)
    first = files_under(tmp_path / "results")
    run(config, VALIDATION)
    assert files_under(tmp_path / "results") == first
    assert len(first) == 4


def test_run_changes_no_other_file(tmp_path):
    config = project(tmp_path)
    before = files_under(tmp_path)
    run(config, VALIDATION)
    after = files_under(tmp_path)
    folder = tmp_path / "results"
    assert set(after) - set(before) == {folder / f"slices_{group}_validation.{suffix}"
                                        for group in ["core", "extra"]
                                        for suffix in ["csv", "md"]}
    assert {path: after[path] for path in before} == before


def test_the_test_split_writes_its_own_files_and_leaves_the_validation_files(tmp_path):
    config = project(tmp_path)
    run(config, VALIDATION)
    validation_files = files_under(tmp_path)
    run(config, TEST)
    after = files_under(tmp_path)
    assert {path: after[path] for path in validation_files} == validation_files
    text = (tmp_path / "results" / "slices_core_test.md").read_text(encoding="utf-8")
    assert text.startswith("# Error slices, test days, core zones\n")
    assert set(read_rows(tmp_path / "results" / "slices_core_test.csv")["split"]) == {TEST}


def test_a_forecast_file_without_one_unit_ends_the_run_with_one_line_and_no_file(tmp_path):
    config = project(tmp_path)
    lacking = scored_file(config, "lgbm", "Q", VALIDATION, "C").drop(
        split_index(config, "Q", VALIDATION)[100])
    results.write_forecasts(Path(config["paths"]["forecasts"]), "lgbm", "Q", VALIDATION, "C",
                            lacking)
    before = files_under(tmp_path)
    with pytest.raises(SystemExit) as error:
        run(config, VALIDATION)
    message = str(error.value.code)
    assert "lgbm" in message and "zone C" in message and "\n" not in message
    assert files_under(tmp_path) == before


def test_a_missing_forecast_file_ends_the_run_with_one_line_and_no_file(tmp_path):
    config = project(tmp_path)
    path = Path(config["paths"]["forecasts"]) / "mstl" / "H" / VALIDATION / "B.parquet"
    path.unlink()
    before = files_under(tmp_path)
    with pytest.raises(SystemExit) as error:
        run(config, VALIDATION)
    message = str(error.value.code)
    assert "B.parquet" in message and "\n" not in message
    assert files_under(tmp_path) == before


@pytest.mark.parametrize("arguments, split", [([], VALIDATION), (["--split", "test"], TEST)])
def test_the_command_reads_the_split_and_the_config(tmp_path, capsys, monkeypatch, arguments,
                                                    split):
    config = project(tmp_path)
    monkeypatch.setattr(slices, "load_config", lambda: config)
    monkeypatch.setattr(sys, "argv", ["slices", *arguments])
    slices.main()
    assert (tmp_path / "results" / f"slices_core_{split}.md").exists()
    assert f"# Error slices, {split} days, core zones" in capsys.readouterr().out


@pytest.mark.parametrize("column", [FORECAST, ACTUAL])
def test_a_forecast_file_with_an_empty_value_is_refused(column):
    files, flags = one_zone({REFERENCE: NAIVE_FORECASTS, "good": GOOD_FORECASTS}, ACTUAL_PRICES)
    files["good"].iloc[1, files["good"].columns.get_loc(column)] = float("nan")
    scored = {(model, "A"): frame for model, frame in files.items()}
    with pytest.raises(ValueError) as error:
        slice_rows(scored, {"A": flags}, [REFERENCE, "good"], ["A"])
    assert "good" in str(error.value) and "zone A" in str(error.value)


@pytest.mark.parametrize("column", [FORECAST, ACTUAL])
def test_a_forecast_file_with_an_empty_value_ends_the_run_with_one_line_and_no_file(
        tmp_path, column):
    config = project(tmp_path)
    frame = scored_file(config, "mstl", "H", VALIDATION, "C")
    frame.iloc[5, frame.columns.get_loc(column)] = float("nan")
    results.write_forecasts(Path(config["paths"]["forecasts"]), "mstl", "H", VALIDATION, "C",
                            frame)
    before = files_under(tmp_path)
    with pytest.raises(SystemExit) as error:
        run(config, VALIDATION)
    message = str(error.value.code)
    assert "mstl" in message and "zone C" in message and "\n" not in message
    assert files_under(tmp_path) == before
