"""Tests for the loaders of the dashboard.

Every file is built here by hand under tmp_path: small forecast files, live
files with their status file, and a small quantile results file. The config is
the project config with its forecast, live and results folders under tmp_path.
No test uses the network or opens a file under data/. Only the split_days tests
read the splits of the project config. Frames have a UTC index, and a delivery
day is a day in market time, Europe/Berlin. Prices are in EUR/MWh.
"""

import re
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from epf.config import REPO_ROOT, load_config, ordered_zones
from epf.dashboard.loaders import coverage, live_days, read_live, read_saved, split_days
from epf.data.market_time import hourly_index, quarter_hour_index
from epf.data.splits import TEST, VALIDATION
from epf.evaluation.backtest import ACTUAL, FORECAST
from epf.evaluation.quantiles import KIND
from epf.evaluation.results import append_rows, results_path, write_forecasts
from epf.live.tables import FORECASTS_FOLDER, STATUS_FILE

CONFIG = load_config()
MARKET_TZ = CONFIG["market"]["timezone"]
ZONE, OTHER_ZONE = [zone.key for zone in ordered_zones(CONFIG)[:2]]
LIVE_MODEL = CONFIG["live"]["model"]
# A model with a line under dashboard.intervals and the results name of its quantiles.
BANDED, QUANTILE_NAME = next(iter(CONFIG["dashboard"]["intervals"].items()))
PLAIN = CONFIG["backtest"]["statistical_baseline"]   # a model without a line there
QUANTILE_COLUMNS = [f"quantile_{level:g}" for level in CONFIG["backtest"]["quantile_levels"]]
MAKE_INDEX = {"H": hourly_index, "Q": quarter_hour_index}
SUMMER_DAY = date(2026, 7, 1)
SHORT_DAY = date(2026, 3, 29)    # 23 hours in market time
LONG_DAY = date(2026, 10, 25)    # 25 hours in market time
LIVE_DAY = date(2026, 12, 22)


def tmp_config(tmp_path: Path) -> dict:
    """The project config with its forecast, live and results folders under tmp_path."""
    folders = {key: str(tmp_path / key) for key in ("forecasts", "live", "results")}
    return {**CONFIG, "paths": {**CONFIG["paths"], **folders}}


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
    return pd.DataFrame({**columns, ACTUAL: middle + 700.0}, index=index)


def save(config: dict, name: str, experiment: str, split: str, zone: str,
         frame: pd.DataFrame) -> None:
    """Write a forecast file where the backtest and the interval commands write theirs."""
    write_forecasts(Path(config["paths"]["forecasts"]), name, experiment, split, zone, frame)


def live_day_folder(config: dict, experiment: str, day: str) -> Path:
    """The folder of one delivery day of the update job."""
    return Path(config["paths"]["live"]) / FORECASTS_FOLDER / LIVE_MODEL / experiment / day


def live_frame(experiment: str, day: date) -> pd.DataFrame:
    """A live forecast file: the five quantile columns on the units of D, and no actual price."""
    return quantile_frame(day_index(experiment, day, day)).drop(columns=ACTUAL)


def status_row(zone: str, made: bool, reason: str = "", **groups) -> dict:
    """One row of a status file, with the forecast groups that the caller names."""
    return {"zone": zone, "made": made, "reason": reason, "context_start": "2026-09-29",
            "context_days": 84, **groups, "run_utc": "2026-12-21T09:30:00Z",
            "after_gate_closure": False}


def save_live(config: dict, experiment: str, day: date, rows: list[dict],
              frames: dict[str, pd.DataFrame]) -> Path:
    """Write the status file and the forecast files of one live day, and return its folder."""
    folder = live_day_folder(config, experiment, day.isoformat())
    folder.mkdir(parents=True)
    text = pd.DataFrame(rows).to_csv(index=False, lineterminator="\n")
    (folder / STATUS_FILE).write_bytes(text.encode("utf-8"))
    for zone, frame in frames.items():
        frame.to_parquet(folder / f"{zone}.parquet")
    return folder


def quantile_row(started: str, model: str, experiment: str, split: str, zone: str,
                 coverage_50: float, coverage_90: float) -> dict:
    """One row of a quantile results file, with the columns that the loader reads."""
    return {"run_started_utc": started, "model": model, "split": split, "experiment": experiment,
            "zone": zone, "mean_pinball": 5.0, "coverage_50": coverage_50, "width_50": 20.0,
            "coverage_90": coverage_90, "width_90": 60.0}


def save_quantile_rows(config: dict, group: str, rows: list[dict]) -> None:
    """Write rows to the quantile results file of a zone group."""
    append_rows(results_path(Path(config["paths"]["results"]), KIND, group), pd.DataFrame(rows))


def listing(folder: Path) -> list[Path]:
    """Every file and every folder under a folder."""
    return sorted(folder.rglob("*"))


def files_under(folder: Path) -> dict[Path, bytes]:
    """Every file under a folder with its content."""
    return {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}


# read_saved: one delivery day of a saved forecast file.

@pytest.mark.parametrize("experiment, day, rows", [
    ("H", SUMMER_DAY, 24), ("H", SHORT_DAY, 23), ("H", LONG_DAY, 25),
    ("Q", SUMMER_DAY, 96), ("Q", SHORT_DAY, 92), ("Q", LONG_DAY, 100),
])
def test_read_saved_cuts_one_day_in_market_time_from_a_file_of_several_days(
        tmp_path, experiment, day, rows):
    config = tmp_config(tmp_path)
    saved = point_frame(day_index(experiment, day - timedelta(days=2), day + timedelta(days=2)))
    save(config, PLAIN, experiment, VALIDATION, ZONE, saved)

    frame = read_saved(config, PLAIN, experiment, VALIDATION, ZONE, day)

    assert len(frame) == rows
    assert frame.index.equals(day_index(experiment, day, day))
    assert str(frame.index.tz) == "UTC"
    assert set(frame.index.tz_convert(MARKET_TZ).date) == {day}
    assert frame.equals(saved.loc[frame.index])


def test_read_saved_gives_the_first_and_the_last_day_of_a_file_whole(tmp_path):
    config = tmp_config(tmp_path)
    first, last = SUMMER_DAY, SUMMER_DAY + timedelta(days=2)
    save(config, PLAIN, "H", VALIDATION, ZONE, point_frame(day_index("H", first, last)))

    for day in (first, last):
        frame = read_saved(config, PLAIN, "H", VALIDATION, ZONE, day)
        assert frame.index.equals(day_index("H", day, day))


def test_a_model_under_dashboard_intervals_gets_the_five_quantile_columns_of_its_file(tmp_path):
    config = tmp_config(tmp_path)
    index = day_index("H", SUMMER_DAY - timedelta(days=1), SUMMER_DAY + timedelta(days=1))
    points, quantiles = point_frame(index), quantile_frame(index, level=200.0)
    save(config, BANDED, "H", VALIDATION, ZONE, points)
    save(config, QUANTILE_NAME, "H", VALIDATION, ZONE, quantiles)

    frame = read_saved(config, BANDED, "H", VALIDATION, ZONE, SUMMER_DAY)

    assert len(QUANTILE_COLUMNS) == 5
    assert list(frame.columns) == [FORECAST, ACTUAL, *QUANTILE_COLUMNS]
    assert len(frame) == 24
    assert frame[QUANTILE_COLUMNS].equals(quantiles.loc[frame.index, QUANTILE_COLUMNS])
    # The forecast and the actual price are those of the point file.
    assert frame[[FORECAST, ACTUAL]].equals(points.loc[frame.index])


def test_a_model_without_a_line_under_dashboard_intervals_gets_no_quantile_column(tmp_path):
    config = tmp_config(tmp_path)
    index = day_index("H", SUMMER_DAY, SUMMER_DAY)
    save(config, PLAIN, "H", VALIDATION, ZONE, point_frame(index))
    save(config, QUANTILE_NAME, "H", VALIDATION, ZONE, quantile_frame(index))

    frame = read_saved(config, PLAIN, "H", VALIDATION, ZONE, SUMMER_DAY)

    assert PLAIN not in config["dashboard"]["intervals"]
    assert list(frame.columns) == [FORECAST, ACTUAL]


def test_a_model_whose_quantile_file_is_missing_gets_no_quantile_column(tmp_path):
    config = tmp_config(tmp_path)
    save(config, BANDED, "H", VALIDATION, ZONE, point_frame(day_index("H", SUMMER_DAY, SUMMER_DAY)))

    frame = read_saved(config, BANDED, "H", VALIDATION, ZONE, SUMMER_DAY)

    assert list(frame.columns) == [FORECAST, ACTUAL]
    assert len(frame) == 24


def test_a_quantile_file_without_the_day_adds_no_quantile_column(tmp_path):
    config = tmp_config(tmp_path)
    next_day = SUMMER_DAY + timedelta(days=1)
    save(config, BANDED, "H", VALIDATION, ZONE, point_frame(day_index("H", SUMMER_DAY, next_day)))
    save(config, QUANTILE_NAME, "H", VALIDATION, ZONE,
         quantile_frame(day_index("H", next_day, next_day)))

    assert list(read_saved(config, BANDED, "H", VALIDATION, ZONE, SUMMER_DAY).columns) == [
        FORECAST, ACTUAL]
    assert list(read_saved(config, BANDED, "H", VALIDATION, ZONE, next_day).columns) == [
        FORECAST, ACTUAL, *QUANTILE_COLUMNS]


def test_read_saved_gives_none_for_a_missing_file(tmp_path):
    config = tmp_config(tmp_path)
    save(config, PLAIN, "H", VALIDATION, ZONE, point_frame(day_index("H", SUMMER_DAY, SUMMER_DAY)))

    assert read_saved(config, BANDED, "H", VALIDATION, ZONE, SUMMER_DAY) is None      # the model
    assert read_saved(config, PLAIN, "Q", VALIDATION, ZONE, SUMMER_DAY) is None       # the table
    assert read_saved(config, PLAIN, "H", TEST, ZONE, SUMMER_DAY) is None             # the split
    assert read_saved(config, PLAIN, "H", VALIDATION, OTHER_ZONE, SUMMER_DAY) is None  # the zone


@pytest.mark.parametrize("days_off", [-1, 3])
def test_read_saved_gives_none_for_a_day_outside_the_file(tmp_path, days_off):
    config = tmp_config(tmp_path)
    last = SUMMER_DAY + timedelta(days=2)
    save(config, PLAIN, "H", VALIDATION, ZONE, point_frame(day_index("H", SUMMER_DAY, last)))

    assert read_saved(config, PLAIN, "H", VALIDATION, ZONE,
                      SUMMER_DAY + timedelta(days=days_off)) is None


def test_read_saved_reads_the_file_of_its_model_experiment_split_and_zone(tmp_path):
    config = tmp_config(tmp_path)
    levels = {(PLAIN, "H", VALIDATION, ZONE): 100.0, (BANDED, "H", VALIDATION, ZONE): 200.0,
              (PLAIN, "Q", VALIDATION, ZONE): 300.0, (PLAIN, "H", TEST, ZONE): 400.0,
              (PLAIN, "H", VALIDATION, OTHER_ZONE): 500.0}
    for (model, experiment, split, zone), level in levels.items():
        save(config, model, experiment, split, zone,
             point_frame(day_index(experiment, SUMMER_DAY, SUMMER_DAY), level))

    for (model, experiment, split, zone), level in levels.items():
        frame = read_saved(config, model, experiment, split, zone, SUMMER_DAY)
        assert frame[FORECAST].iloc[0] == level


# split_days: the delivery days of a split, from the project config.

def test_the_validation_days_are_60_days_from_2026_06_23():
    days = split_days(load_config(), VALIDATION)

    assert len(days) == 60
    assert (days[0], days[-1]) == (date(2026, 6, 23), date(2026, 8, 21))
    assert all(type(day) is date for day in days)
    assert all(later - earlier == timedelta(days=1) for earlier, later in zip(days, days[1:]))


def test_the_test_days_are_90_days_from_2026_08_22():
    days = split_days(load_config(), TEST)

    assert len(days) == 90
    assert (days[0], days[-1]) == (date(2026, 8, 22), date(2026, 11, 19))
    assert days.count(LONG_DAY) == 1                      # the day of 25 hours stands once
    assert all(later - earlier == timedelta(days=1) for earlier, later in zip(days, days[1:]))


def test_an_unknown_split_is_refused():
    with pytest.raises(ValueError, match="Unknown split 'train'"):
        split_days(load_config(), "train")


# live_days and read_live: the files of the daily update job.

def test_live_days_lists_the_day_folders_oldest_first(tmp_path):
    config = tmp_config(tmp_path)
    for name in ("2026-12-22", "2026-12-20", "2027-01-02", "2026-12-21"):
        live_day_folder(config, "H", name).mkdir(parents=True)
    live_day_folder(config, "Q", "2026-12-25").mkdir(parents=True)

    assert live_days(config, "H") == [date(2026, 12, 20), date(2026, 12, 21),
                                      date(2026, 12, 22), date(2027, 1, 2)]
    assert live_days(config, "Q") == [date(2026, 12, 25)]


def test_live_days_leaves_out_what_is_not_a_day_folder(tmp_path):
    config = tmp_config(tmp_path)
    for name in ("2026-12-22", "notes", "2026-13-01", "20261224"):
        live_day_folder(config, "H", name).mkdir(parents=True)
    live_day_folder(config, "H", "2026-12-23").write_bytes(b"a file, not a folder")

    assert live_days(config, "H") == [date(2026, 12, 22)]


def test_live_days_is_empty_when_the_folder_is_missing(tmp_path):
    config = tmp_config(tmp_path)

    assert live_days(config, "H") == []                    # no live folder at all

    live_day_folder(config, "Q", "2026-12-22").mkdir(parents=True)

    assert live_days(config, "H") == []                    # no folder of this experiment


@pytest.mark.parametrize("experiment, rows", [("H", 24), ("Q", 96)])
def test_read_live_returns_the_frame_and_the_status_row_of_the_zone(tmp_path, experiment, rows):
    config = tmp_config(tmp_path)
    frames = {ZONE: live_frame(experiment, LIVE_DAY),
              OTHER_ZONE: live_frame(experiment, LIVE_DAY) + 1000.0}
    save_live(config, experiment, LIVE_DAY,
              [status_row(ZONE, True, first_group=0, second_group="no data in the window"),
               status_row(OTHER_ZONE, True, first_group=4, second_group="7")], frames)

    frame, row = read_live(config, experiment, LIVE_DAY, ZONE)

    assert len(frame) == rows
    assert frame.equals(frames[ZONE])
    assert list(frame.columns) == QUANTILE_COLUMNS
    assert str(frame.index.tz) == "UTC"
    # The whole row comes back, with the group columns as the file holds them: a column of
    # counts as numbers, and a column with a text in it as text.
    assert row == {"zone": ZONE, "made": True, "reason": "", "context_start": "2026-09-29",
                   "context_days": 84, "first_group": 0, "second_group": "no data in the window",
                   "run_utc": "2026-12-21T09:30:00Z", "after_gate_closure": False}
    other_frame, other_row = read_live(config, experiment, LIVE_DAY, OTHER_ZONE)
    assert other_frame.equals(frames[OTHER_ZONE])
    assert (other_row["first_group"], other_row["second_group"]) == (4, "7")


def test_a_row_with_empty_cells_turns_the_numbers_of_every_row_of_the_status_into_text(tmp_path):
    config = tmp_config(tmp_path)
    reason = "The downloaded data cannot be cleaned. prices: a timestamp stands twice."
    # The row of a zone that could not be cleaned holds made and reason, and its other
    # cells are empty.
    failed = {**status_row(OTHER_ZONE, False, reason, first_group="", second_group=""),
              "context_start": "", "context_days": ""}
    save_live(config, "H", LIVE_DAY,
              [status_row(ZONE, True, first_group=0, second_group=3), failed],
              {ZONE: live_frame("H", LIVE_DAY)})

    frame, row = read_live(config, "H", LIVE_DAY, ZONE)
    no_frame, failed_row = read_live(config, "H", LIVE_DAY, OTHER_ZONE)

    # The made zone: its days and its counts are text now, not numbers.
    assert len(frame) == 24
    assert row["made"] is True
    assert (row["context_days"], row["first_group"], row["second_group"]) == ("84", "0", "3")
    assert int(row["context_days"]) == 84
    # The zone that failed: made and reason are filled, and the empty cells are empty texts.
    assert no_frame is None
    assert failed_row["made"] is False and failed_row["reason"] == reason
    assert [failed_row[name] for name in ("context_start", "context_days", "first_group",
                                          "second_group")] == ["", "", "", ""]

    # Without the failed row the same values of the made zone are numbers.
    save_live(config, "Q", LIVE_DAY, [status_row(ZONE, True, first_group=0, second_group=3)],
              {ZONE: live_frame("Q", LIVE_DAY)})

    _, clean_row = read_live(config, "Q", LIVE_DAY, ZONE)

    assert (clean_row["context_days"], clean_row["first_group"], clean_row["second_group"]) == (
        84, 0, 3)


def test_read_live_returns_no_frame_for_a_zone_that_the_status_marks_as_not_made(tmp_path):
    config = tmp_config(tmp_path)
    reason = "13 whole days of prices, fewer than 14"
    folder = save_live(config, "H", LIVE_DAY,
                       [status_row(ZONE, True), status_row(OTHER_ZONE, False, reason)],
                       {ZONE: live_frame("H", LIVE_DAY)})

    frame, row = read_live(config, "H", LIVE_DAY, OTHER_ZONE)

    assert frame is None
    assert row["zone"] == OTHER_ZONE and row["made"] is False and row["reason"] == reason

    # Not made wins, also when a file of the zone lies in the folder.
    live_frame("H", LIVE_DAY).to_parquet(folder / f"{OTHER_ZONE}.parquet")

    frame, row = read_live(config, "H", LIVE_DAY, OTHER_ZONE)

    assert frame is None and row["made"] is False


def test_read_live_returns_no_frame_when_the_file_of_a_made_zone_is_missing(tmp_path):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY, [status_row(ZONE, True)], {})

    frame, row = read_live(config, "H", LIVE_DAY, ZONE)

    assert frame is None
    assert row["zone"] == ZONE and row["made"] is True


def test_read_live_returns_nothing_when_the_day_folder_is_missing(tmp_path):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY, [status_row(ZONE, True)], {ZONE: live_frame("H", LIVE_DAY)})

    assert read_live(config, "H", LIVE_DAY + timedelta(days=1), ZONE) == (None, None)
    assert read_live(config, "Q", LIVE_DAY, ZONE) == (None, None)


def test_read_live_returns_nothing_when_the_status_file_is_missing(tmp_path):
    config = tmp_config(tmp_path)
    folder = save_live(config, "H", LIVE_DAY, [status_row(ZONE, True)],
                       {ZONE: live_frame("H", LIVE_DAY)})
    (folder / STATUS_FILE).unlink()

    assert read_live(config, "H", LIVE_DAY, ZONE) == (None, None)


def test_read_live_returns_nothing_when_the_status_holds_no_row_of_the_zone(tmp_path):
    config = tmp_config(tmp_path)
    save_live(config, "H", LIVE_DAY, [status_row(ZONE, True)],
              {ZONE: live_frame("H", LIVE_DAY), OTHER_ZONE: live_frame("H", LIVE_DAY)})

    assert read_live(config, "H", LIVE_DAY, OTHER_ZONE) == (None, None)


# coverage: the newest test-day row of the quantile results file.

def test_coverage_returns_the_two_values_of_the_newest_test_day_row(tmp_path):
    config = tmp_config(tmp_path)
    save_quantile_rows(config, "core", [
        # The newest row stands first in the file, so the order of the file does not pick it.
        quantile_row("2026-12-19T15:00:00Z", QUANTILE_NAME, "H", TEST, ZONE, 0.4585, 0.8714),
        quantile_row("2026-12-19T09:00:00Z", QUANTILE_NAME, "H", TEST, ZONE, 0.11, 0.12),
        quantile_row("2026-12-20T09:00:00Z", QUANTILE_NAME, "H", VALIDATION, ZONE, 0.21, 0.22),
        quantile_row("2026-12-20T09:00:00Z", QUANTILE_NAME, "Q", TEST, ZONE, 0.5068, 0.8965),
        quantile_row("2026-12-20T09:00:00Z", QUANTILE_NAME, "H", TEST, OTHER_ZONE, 0.41, 0.42),
        quantile_row("2026-12-20T09:00:00Z", "another_quantiles", "H", TEST, ZONE, 0.51, 0.52),
    ])

    assert coverage(config, QUANTILE_NAME, "H", ZONE) == {"coverage_50": 0.4585,
                                                          "coverage_90": 0.8714}
    assert coverage(config, QUANTILE_NAME, "Q", ZONE) == {"coverage_50": 0.5068,
                                                          "coverage_90": 0.8965}
    assert coverage(config, QUANTILE_NAME, "H", OTHER_ZONE) == {"coverage_50": 0.41,
                                                                "coverage_90": 0.42}
    values = coverage(config, QUANTILE_NAME, "H", ZONE).values()
    assert all(type(value) is float for value in values)


def test_coverage_returns_none_when_no_row_matches(tmp_path):
    config = tmp_config(tmp_path)
    save_quantile_rows(config, "core", [
        quantile_row("2026-12-19T15:00:00Z", QUANTILE_NAME, "H", TEST, ZONE, 0.4585, 0.8714),
        quantile_row("2026-12-19T15:00:00Z", QUANTILE_NAME, "Q", VALIDATION, ZONE, 0.31, 0.32),
    ])

    assert coverage(config, "another_quantiles", "H", ZONE) is None    # the model
    assert coverage(config, QUANTILE_NAME, "Q", ZONE) is None          # validation days only
    assert coverage(config, QUANTILE_NAME, "H", OTHER_ZONE) is None    # the zone


def test_coverage_returns_none_when_the_results_file_is_missing(tmp_path):
    assert coverage(tmp_config(tmp_path), QUANTILE_NAME, "H", ZONE) is None


def test_coverage_reads_the_results_file_of_the_group_of_the_zone(tmp_path):
    config = tmp_config(tmp_path)
    config["zones"] = [*config["zones"], {"key": "XX", "holiday_country": "DE", "group": "extra"}]
    save_quantile_rows(config, "core", [
        quantile_row("2026-12-19T15:00:00Z", QUANTILE_NAME, "H", TEST, ZONE, 0.4585, 0.8714),
        quantile_row("2026-12-19T15:00:00Z", QUANTILE_NAME, "H", TEST, "XX", 0.11, 0.12)])
    save_quantile_rows(config, "extra", [
        quantile_row("2026-12-19T15:00:00Z", QUANTILE_NAME, "H", TEST, "XX", 0.61, 0.62)])

    assert coverage(config, QUANTILE_NAME, "H", "XX") == {"coverage_50": 0.61, "coverage_90": 0.62}
    assert coverage(config, QUANTILE_NAME, "H", ZONE) == {"coverage_50": 0.4585,
                                                          "coverage_90": 0.8714}


def test_coverage_refuses_a_zone_that_the_config_does_not_hold(tmp_path):
    with pytest.raises(ValueError, match="The config has no zone XX"):
        coverage(tmp_config(tmp_path), QUANTILE_NAME, "H", "XX")


# The loaders only read.

def test_no_loader_writes_a_file(tmp_path):
    config = tmp_config(tmp_path)
    index = day_index("H", SUMMER_DAY, SUMMER_DAY + timedelta(days=1))
    save(config, BANDED, "H", VALIDATION, ZONE, point_frame(index))
    save(config, QUANTILE_NAME, "H", VALIDATION, ZONE, quantile_frame(index))
    save_live(config, "H", LIVE_DAY, [status_row(ZONE, True), status_row(OTHER_ZONE, False, "x")],
              {ZONE: live_frame("H", LIVE_DAY)})
    save_quantile_rows(config, "core", [
        quantile_row("2026-12-19T15:00:00Z", QUANTILE_NAME, "H", TEST, ZONE, 0.4585, 0.8714)])
    paths_before, files_before = listing(tmp_path), files_under(tmp_path)

    # Every loader, on what is there and on what is missing.
    assert len(read_saved(config, BANDED, "H", VALIDATION, ZONE, SUMMER_DAY)) == 24
    assert read_saved(config, BANDED, "H", VALIDATION, ZONE, LIVE_DAY) is None
    assert read_saved(config, PLAIN, "Q", VALIDATION, OTHER_ZONE, SUMMER_DAY) is None
    assert len(split_days(config, VALIDATION)) == 60
    assert live_days(config, "H") == [LIVE_DAY]
    assert live_days(config, "Q") == []
    assert read_live(config, "H", LIVE_DAY, ZONE)[0] is not None
    assert read_live(config, "H", LIVE_DAY, OTHER_ZONE)[0] is None
    assert read_live(config, "Q", LIVE_DAY, ZONE) == (None, None)
    assert coverage(config, QUANTILE_NAME, "H", ZONE) is not None
    assert coverage(config, QUANTILE_NAME, "Q", ZONE) is None

    assert len(files_before) == 5
    assert listing(tmp_path) == paths_before
    assert files_under(tmp_path) == files_before


# The code.

def test_the_loader_code_names_no_zone_and_does_not_import_streamlit():
    # The same check as test_the_widening_code_names_no_zone of tests/test_widening.py,
    # on src/epf/dashboard/loaders.py.
    names = [str(zone[key]) for zone in CONFIG["zones"] for key in ("key", "energy_charts")]
    names += [zone["weather_point"]["place"] for zone in CONFIG["zones"]]

    text = (REPO_ROOT / "src" / "epf" / "dashboard" / "loaders.py").read_text(encoding="utf-8")

    found = [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)]
    assert found == []
    assert re.search(r"^\s*(import|from)\s+streamlit", text, flags=re.MULTILINE) is None
