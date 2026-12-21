"""Tests for the live download and the live tables of the daily update job.

A fake client stands in for ENTSO-E, so no test uses the network or a token.
Files are written under tmp_path only, and no test touches data/. Moments are
00:00 in market time, Europe/Berlin. Frames and tables have a UTC index.
Prices are in EUR/MWh and the load, wind and solar values in MW.
"""

import inspect
import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import requests
from entsoe import EntsoePandasClient
from entsoe.exceptions import NoMatchingDataError

from epf.config import REPO_ROOT, load_config
from epf.data.clean import COVARIATES, ENTSOE_NAMES, PRICES, CleaningError
from epf.data.entsoe_api import EntsoeRequestError
from epf.data.market_time import expected_price_index, hourly_index, quarter_hour_index
from epf.data.resolution import align_to_hours, align_to_quarter_hours
from epf.data.validate import HOURLY, QUARTER_HOUR
from epf.live import tables
from epf.live.tables import (
    FORECAST_DATASETS,
    FORECASTS_FOLDER,
    RAW_FOLDER,
    STATUS_FILE,
    download_zone,
    live_folder,
    live_table,
)
from epf.live.window import day_bounds, window_start

MARKET_TZ = "Europe/Berlin"
ZONE = "XX"
FAKE_TOKEN = "fake-token-123"
LOAD, WIND_SOLAR = "load_forecast", "wind_solar_forecast"
DATASETS = [PRICES, LOAD, WIND_SOLAR]
ACTUAL_LOAD = "actual_load"
TABLES = [HOURLY, QUARTER_HOUR]
CONTEXT_DAYS = 14


def market_time(text: str) -> pd.Timestamp:
    """A timestamp in market time. A date alone means 00:00 on that day."""
    return pd.Timestamp(text, tz=MARKET_TZ)


def utc(text: str) -> pd.Timestamp:
    """A timestamp in UTC."""
    return pd.Timestamp(text, tz="UTC")


def live_window(day: str) -> tuple[pd.Timestamp, pd.Timestamp, pd.Timestamp]:
    """The start of the window of 14 days, the start of D and the start of D+1."""
    delivery_day = date.fromisoformat(day)
    day_start, day_end = day_bounds(delivery_day, MARKET_TZ)
    return window_start(delivery_day, CONTEXT_DAYS, MARKET_TZ), day_start, day_end


# Delivery day 22 Dec 2026 with a window of 14 days. 15-minute prices since 1 Oct 2025.
FIRST, DAY_START, DAY_END = live_window("2026-12-22")
SWITCH = market_time("2025-10-01")


def raw_prices(first: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """A price of 50.0 on every quarter-hour of [first, end), as fetch_prices returns it."""
    return pd.DataFrame({"price": 50.0}, index=quarter_hour_index(first, end))


def raw_load(first: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """A load forecast of 1000.0 on every quarter-hour of [first, end)."""
    return pd.DataFrame({"Forecasted Load": 1000.0}, index=quarter_hour_index(first, end))


def raw_wind_solar(first: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """An hourly wind and solar forecast on [first, end), with the raw ENTSO-E column names."""
    return pd.DataFrame({"Solar": 10.0, "Wind Offshore": 20.0, "Wind Onshore": 30.0},
                        index=hourly_index(first, end))


def raw_window(first: pd.Timestamp, day_start: pd.Timestamp,
               day_end: pd.Timestamp) -> dict[str, pd.DataFrame]:
    """The raw frames of a whole window: prices up to D, both forecasts through D."""
    return {PRICES: raw_prices(first, day_start),
            LOAD: raw_load(first, day_end),
            WIND_SOLAR: raw_wind_solar(first, day_end)}


def no_answer() -> pd.DataFrame:
    """What the two forecast fetch functions return when ENTSO-E has no data."""
    return pd.DataFrame(index=pd.DatetimeIndex([], tz="UTC"))


def fail_with_http_status(status: int) -> None:
    """Fail the way a real request does: the error holds a response whose URL has the token."""
    response = requests.Response()
    response.status_code = status
    response.url = f"https://web-api.tp.entsoe.eu/api?securityToken={FAKE_TOKEN}"
    response.raise_for_status()


class FakeClient:
    """Stands in for EntsoePandasClient.

    Like the real client it answers in market time, includes the end timestamp
    and raises NoMatchingDataError when nothing is left. It records every call.
    With later_prices it answers the price query with every price from start
    on, also after end. fail names the one dataset whose query fails with
    HTTP status 401.
    """

    def __init__(self, raw: dict[str, pd.DataFrame], later_prices: bool = False,
                 fail: str | None = None) -> None:
        self.raw = {dataset: frame.tz_convert(MARKET_TZ) for dataset, frame in raw.items()}
        self.later_prices = later_prices
        self.fail = fail
        self.calls = []

    def _answer(self, dataset: str, country_code: str, start: pd.Timestamp,
                end: pd.Timestamp | None) -> pd.DataFrame:
        if self.fail == dataset:
            fail_with_http_status(401)
        answer = self.raw[dataset].truncate(before=start, after=end)
        if len(answer) == 0:
            raise NoMatchingDataError
        return answer

    def query_day_ahead_prices(self, country_code: str, start: pd.Timestamp,
                               end: pd.Timestamp) -> pd.Series:
        self.calls.append((PRICES, country_code, start, end))
        last = None if self.later_prices else end
        return self._answer(PRICES, country_code, start, last)["price"]

    def query_load_forecast(self, country_code: str, start: pd.Timestamp,
                            end: pd.Timestamp) -> pd.DataFrame:
        self.calls.append((LOAD, country_code, start, end))
        return self._answer(LOAD, country_code, start, end)

    def query_wind_and_solar_forecast(self, country_code: str, start: pd.Timestamp,
                                      end: pd.Timestamp) -> pd.DataFrame:
        self.calls.append((WIND_SOLAR, country_code, start, end))
        return self._answer(WIND_SOLAR, country_code, start, end)

    def query_load(self, country_code: str, start: pd.Timestamp,
                   end: pd.Timestamp) -> pd.DataFrame:
        self.calls.append((ACTUAL_LOAD, country_code, start, end))
        return pd.DataFrame({"Actual Load": 900.0}, index=quarter_hour_index(start, end))


def window_client(**options) -> FakeClient:
    """A client that holds prices and both forecasts from the window start to the end of D."""
    raw = raw_window(FIRST, DAY_END, DAY_END)
    return FakeClient(raw, **options)


def files_under(folder: Path) -> list[Path]:
    """Every file under a folder, sorted."""
    return sorted(path for path in folder.rglob("*") if path.is_file())


def dataset_files(raw_dir: Path) -> list[Path]:
    """The one file per dataset that download_zone writes for the test zone, sorted."""
    return sorted(raw_dir / dataset / f"{ZONE}.parquet" for dataset in DATASETS)


# --- the layout of the live folder ---


def test_the_layout_names_of_the_live_folder():
    assert (RAW_FOLDER, FORECASTS_FOLDER, STATUS_FILE) == ("raw", "forecasts", "status.csv")


def test_the_status_columns_before_and_after_the_forecast_groups_stand_beside_the_file_name():
    assert tables.FIRST_COLUMNS == ["zone", "made", "reason", "context_start", "context_days",
                                    "filled_units", "filled_days"]
    assert tables.LAST_COLUMNS == ["run_utc", "after_gate_closure"]


def test_the_forecast_datasets_are_the_two_forecasts_and_not_the_actual_load():
    assert FORECAST_DATASETS == (LOAD, WIND_SOLAR)
    assert set(FORECAST_DATASETS) < set(COVARIATES)
    assert ACTUAL_LOAD not in FORECAST_DATASETS


def test_live_folder_of_a_config_with_an_absolute_path_is_that_folder(tmp_path):
    config = {"paths": {"live": str(tmp_path / "live")}}

    assert live_folder(config) == tmp_path / "live"


def test_live_folder_of_a_relative_path_lies_under_the_repo_root():
    assert live_folder({"paths": {"live": "some/live"}}) == REPO_ROOT / "some" / "live"


# --- download_zone: what is asked ---


def test_download_zone_asks_prices_up_to_d_and_forecasts_through_d_and_no_actual_load(tmp_path):
    client = window_client()

    download_zone(client, ZONE, FIRST, DAY_START, DAY_END, tmp_path / RAW_FOLDER)

    assert client.calls == [(PRICES, ZONE, FIRST, DAY_START),
                            (LOAD, ZONE, FIRST, DAY_END),
                            (WIND_SOLAR, ZONE, FIRST, DAY_END)]
    assert ACTUAL_LOAD not in [call[0] for call in client.calls]


def test_download_zone_returns_one_utc_frame_per_dataset(tmp_path):
    raw = download_zone(window_client(), ZONE, FIRST, DAY_START, DAY_END, tmp_path / RAW_FOLDER)

    assert list(raw) == DATASETS
    assert all(str(frame.index.tz) == "UTC" for frame in raw.values())
    assert list(raw[PRICES].columns) == ["price"]
    assert list(raw[LOAD].columns) == ["Forecasted Load"]
    assert list(raw[WIND_SOLAR].columns) == ["Solar", "Wind Offshore", "Wind Onshore"]
    assert raw[PRICES].index.equals(quarter_hour_index(FIRST, DAY_START))
    assert raw[LOAD].index.equals(quarter_hour_index(FIRST, DAY_END))
    assert raw[WIND_SOLAR].index.equals(hourly_index(FIRST, DAY_END))


# --- download_zone: the price of D ---


@pytest.mark.parametrize("later_prices", [
    False,   # the answer ends with the price at 00:00 on D, the end timestamp itself
    True,    # the answer holds every price of D
])
def test_a_price_of_d_in_the_answer_is_not_saved_and_not_returned(tmp_path, later_prices):
    raw_dir = tmp_path / RAW_FOLDER
    client = window_client(later_prices=later_prices)
    answer = client.query_day_ahead_prices(ZONE, FIRST, DAY_START)
    assert answer.index.max() >= DAY_START

    raw = download_zone(client, ZONE, FIRST, DAY_START, DAY_END, raw_dir)
    saved = pd.read_parquet(raw_dir / PRICES / f"{ZONE}.parquet")

    # 23:45 on 21 Dec in market time, the last quarter-hour before D.
    last_before_d = utc("2026-12-21 22:45")
    assert raw[PRICES].index.max() == last_before_d
    assert saved.index.max() == last_before_d
    assert (saved.index < DAY_START).all()
    assert len(saved) == len(raw[PRICES]) == CONTEXT_DAYS * 96


def test_entsoe_py_asks_for_one_day_more_on_each_side_and_the_module_text_says_so():
    # The installed entsoe-py widens the price request by one day on each side and cuts the
    # answer to start through end, with end itself. No client is built here.
    source = inspect.getsource(EntsoePandasClient.query_day_ahead_prices)
    assert "start=start-pd.Timedelta(days=1)" in source
    assert "end=end+pd.Timedelta(days=1)" in source
    assert "series.truncate(before=start, after=end)" in source

    text = " ".join(tables.__doc__.split())

    assert "one day more on each side" in text
    assert "[first, day_start) only" not in text
    assert "No price at or after day_start is returned or saved" in text


def test_the_forecasts_of_d_are_saved_and_returned(tmp_path):
    raw_dir = tmp_path / RAW_FOLDER

    raw = download_zone(window_client(), ZONE, FIRST, DAY_START, DAY_END, raw_dir)

    for dataset in FORECAST_DATASETS:
        saved = pd.read_parquet(raw_dir / dataset / f"{ZONE}.parquet")
        assert raw[dataset].index.max() >= DAY_START
        assert raw[dataset].index.max() < DAY_END
        pd.testing.assert_frame_equal(saved, raw[dataset], check_freq=False)


# --- download_zone: the files ---


def test_every_file_of_download_zone_lies_under_raw_dir_one_per_dataset(tmp_path, monkeypatch):
    raw_dir = tmp_path / "live" / RAW_FOLDER
    written = []
    to_parquet = pd.DataFrame.to_parquet

    def recording_to_parquet(frame: pd.DataFrame, path: Path, *args, **kwargs) -> None:
        written.append(Path(path))
        return to_parquet(frame, path, *args, **kwargs)

    monkeypatch.setattr(pd.DataFrame, "to_parquet", recording_to_parquet)
    # A relative path in the code would now land in tmp_path and show up below.
    monkeypatch.chdir(tmp_path)

    download_zone(window_client(), ZONE, FIRST, DAY_START, DAY_END, raw_dir)

    assert sorted(written) == dataset_files(raw_dir)
    assert all(raw_dir in path.parents for path in written)
    assert files_under(tmp_path) == dataset_files(raw_dir)


def test_a_second_download_replaces_the_files_of_the_first(tmp_path):
    raw_dir = tmp_path / RAW_FOLDER
    later_first = market_time("2026-12-15")
    download_zone(window_client(), ZONE, FIRST, DAY_START, DAY_END, raw_dir)

    raw = download_zone(window_client(), ZONE, later_first, DAY_START, DAY_END, raw_dir)

    assert files_under(tmp_path) == dataset_files(raw_dir)
    for dataset in DATASETS:
        saved = pd.read_parquet(raw_dir / dataset / f"{ZONE}.parquet")
        assert saved.index.min() == later_first
        pd.testing.assert_frame_equal(saved, raw[dataset], check_freq=False)


def test_an_empty_answer_also_replaces_the_file_of_the_run_before(tmp_path):
    raw_dir = tmp_path / RAW_FOLDER
    download_zone(window_client(), ZONE, FIRST, DAY_START, DAY_END, raw_dir)
    # A client that holds nothing in the window: every query ends with NoMatchingDataError.
    old = raw_window(market_time("2024-01-01"), market_time("2024-01-02"),
                     market_time("2024-01-02"))

    raw = download_zone(FakeClient(old), ZONE, FIRST, DAY_START, DAY_END, raw_dir)

    assert files_under(tmp_path) == dataset_files(raw_dir)
    for dataset in DATASETS:
        assert raw[dataset].empty
        assert pd.read_parquet(raw_dir / dataset / f"{ZONE}.parquet").empty
    assert list(raw[PRICES].columns) == ["price"]


# --- download_zone: a request error ---


@pytest.mark.parametrize("failing", DATASETS)
def test_a_request_error_shows_no_token_and_no_url_and_writes_no_file(tmp_path, failing):
    client = window_client(fail=failing)

    with pytest.raises(EntsoeRequestError) as caught:
        download_zone(client, ZONE, FIRST, DAY_START, DAY_END, tmp_path / RAW_FOLDER)

    text = str(caught.value)
    assert FAKE_TOKEN not in text
    assert "http" not in text
    assert "securityToken" not in text
    assert "\n" not in text
    assert caught.value.http_status == 401
    assert caught.value.__context__ is None
    assert caught.value.__cause__ is None
    assert files_under(tmp_path) == []


# --- live_table: the columns ---


@pytest.mark.parametrize("table_name", TABLES)
def test_live_table_names_its_columns_as_the_processed_tables_do(table_name):
    raw = raw_window(FIRST, DAY_START, DAY_END)

    table = live_table(raw, table_name, FIRST, DAY_START, DAY_END, SWITCH, [])

    assert list(table.columns) == ["price", "load_forecast", "wind_onshore_forecast",
                                   "wind_offshore_forecast", "solar_forecast"]
    assert set(table.columns) < set(ENTSOE_NAMES.values())
    assert ACTUAL_LOAD not in table.columns
    assert str(table.index.tz) == "UTC"


@pytest.mark.parametrize("table_name", TABLES)
def test_a_dropped_raw_column_is_not_in_the_table(table_name):
    raw = raw_window(FIRST, DAY_START, DAY_END)

    table = live_table(raw, table_name, FIRST, DAY_START, DAY_END, SWITCH, ["Solar"])

    assert list(table.columns) == ["price", "load_forecast", "wind_onshore_forecast",
                                   "wind_offshore_forecast"]


def test_live_table_refuses_a_table_name_that_it_does_not_know():
    raw = raw_window(FIRST, DAY_START, DAY_END)

    with pytest.raises(KeyError):
        live_table(raw, "weather", FIRST, DAY_START, DAY_END, SWITCH, [])


# --- live_table: the two time resolutions ---


def mixed_load(first: pd.Timestamp, point: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """A load forecast that is hourly before a point and 15-minute from it.

    Before the point every hour holds 1000.0. From the point the four
    quarter-hours of every hour hold 100.0, 200.0, 300.0 and 400.0.
    """
    hourly = pd.Series(1000.0, index=hourly_index(first, point))
    quarters = quarter_hour_index(point, end)
    quarter = pd.Series((np.asarray(quarters.minute) // 15 + 1) * 100.0, index=quarters)
    return pd.concat([hourly, quarter]).to_frame("Forecasted Load")


def test_a_forecast_that_changes_its_resolution_goes_through_align_to_hours_on_h():
    point = market_time("2026-12-15")
    raw = raw_window(FIRST, DAY_START, DAY_END)
    raw[LOAD] = mixed_load(FIRST, point, DAY_END)

    table = live_table(raw, HOURLY, FIRST, DAY_START, DAY_END, SWITCH, [])

    load = table["load_forecast"]
    assert (load[load.index < point] == 1000.0).all()
    assert (load[load.index >= point] == 250.0).all()
    expected = align_to_hours(raw[LOAD])["Forecasted Load"].rename("load_forecast")
    pd.testing.assert_series_equal(load, expected, check_freq=False)


def test_a_forecast_that_changes_its_resolution_goes_through_align_to_quarter_hours_on_q():
    point = market_time("2026-12-15")
    raw = raw_window(FIRST, DAY_START, DAY_END)
    raw[LOAD] = mixed_load(FIRST, point, DAY_END)

    table = live_table(raw, QUARTER_HOUR, FIRST, DAY_START, DAY_END, SWITCH, [])

    load = table["load_forecast"]
    # An hourly value is repeated on its four quarter-hours.
    assert (load[load.index < point] == 1000.0).all()
    assert load[utc("2026-12-15 09:00"):utc("2026-12-15 09:45")].tolist() == [100.0, 200.0,
                                                                              300.0, 400.0]
    expected = align_to_quarter_hours(raw[LOAD])["Forecasted Load"].rename("load_forecast")
    pd.testing.assert_series_equal(load, expected, check_freq=False)


def test_the_h_price_is_the_mean_of_four_quarter_hours_and_empty_when_one_is_missing():
    raw = raw_window(FIRST, DAY_START, DAY_END)
    prices = raw[PRICES]
    prices.loc[utc("2026-12-14 09:00"):utc("2026-12-14 09:45"), "price"] = [10.0, 20.0, 30.0, 40.0]
    prices.loc[utc("2026-12-18 03:45"), "price"] = np.nan
    raw[PRICES] = prices.drop(utc("2026-12-16 17:30"))

    table = live_table(raw, HOURLY, FIRST, DAY_START, DAY_END, SWITCH, [])

    price = table.loc[table.index < DAY_START, "price"]
    assert price[utc("2026-12-14 09:00")] == 25.0
    assert price[utc("2026-12-14 08:00")] == 50.0
    assert price.index[price.isna()].tolist() == [utc("2026-12-16 17:00"),
                                                  utc("2026-12-18 03:00")]


def test_the_q_price_is_the_quarter_hour_price_and_a_missing_one_is_an_empty_row():
    raw = raw_window(FIRST, DAY_START, DAY_END)
    prices = raw[PRICES]
    prices.loc[utc("2026-12-14 09:00"):utc("2026-12-14 09:45"), "price"] = [10.0, 20.0, 30.0, 40.0]
    raw[PRICES] = prices.drop(utc("2026-12-16 17:30"))

    table = live_table(raw, QUARTER_HOUR, FIRST, DAY_START, DAY_END, SWITCH, [])

    price = table.loc[table.index < DAY_START, "price"]
    assert price[utc("2026-12-14 09:15")] == 20.0
    assert price.index[price.isna()].tolist() == [utc("2026-12-16 17:30")]


@pytest.mark.parametrize("table_name, per_day", [(HOURLY, 24), (QUARTER_HOUR, 96)])
def test_live_table_fills_no_price_also_when_the_day_7_days_before_has_one(table_name, per_day):
    raw = raw_window(FIRST, DAY_START, DAY_END)
    gap_start, gap_end = market_time("2026-12-19"), market_time("2026-12-20")
    prices = raw[PRICES]
    raw[PRICES] = prices[(prices.index < gap_start) | (prices.index >= gap_end)]

    table = live_table(raw, table_name, FIRST, DAY_START, DAY_END, SWITCH, [])

    price = table.loc[table.index < DAY_START, "price"]
    in_gap = (price.index >= gap_start) & (price.index < gap_end)
    # 12 Dec, 7 days before, holds a price. The update job fills the gap later, in memory.
    assert price[in_gap].isna().all() and int(in_gap.sum()) == per_day
    assert price[~in_gap].notna().all()


def test_an_hourly_price_before_the_first_15_minute_day_stays_as_it_is_on_h():
    switch = market_time("2026-12-15")
    raw = raw_window(FIRST, DAY_START, DAY_END)
    index = expected_price_index(FIRST, DAY_START, switch)
    raw[PRICES] = pd.DataFrame({"price": np.where(index < switch, 40.0, 50.0)}, index=index)

    hourly = live_table(raw, HOURLY, FIRST, DAY_START, DAY_END, switch, [])
    quarter = live_table(raw, QUARTER_HOUR, FIRST, DAY_START, DAY_END, switch, [])

    hourly_after = hourly[(hourly.index >= switch) & (hourly.index < DAY_START)]
    quarter_after = quarter[(quarter.index >= switch) & (quarter.index < DAY_START)]
    assert (hourly.loc[hourly.index < switch, "price"] == 40.0).all()
    assert (hourly_after["price"] == 50.0).all()
    # The 15-minute table has no price before the first 15-minute delivery day.
    assert quarter.loc[quarter.index < switch, "price"].isna().all()
    assert (quarter_after["price"] == 50.0).all()


# --- live_table: the rows ---


@pytest.mark.parametrize("day, hours", [
    ("2026-03-29", 23),    # clocks go forward
    ("2026-10-25", 25),    # clocks go back
    ("2026-12-22", 24),    # ordinary day
])
def test_the_table_has_one_row_per_market_time_unit_and_no_price_on_d(day, hours):
    first, day_start, day_end = live_window(day)
    raw = raw_window(first, day_start, day_end)

    hourly = live_table(raw, HOURLY, first, day_start, day_end, SWITCH, [])
    quarter = live_table(raw, QUARTER_HOUR, first, day_start, day_end, SWITCH, [])

    assert hourly.index.equals(hourly_index(first, day_end))
    assert quarter.index.equals(quarter_hour_index(first, day_end))
    assert len(hourly) == CONTEXT_DAYS * 24 + hours
    assert len(quarter) == 4 * len(hourly)
    for table, units in ((hourly, hours), (quarter, 4 * hours)):
        of_d = table[table.index >= day_start]
        before_d = table[table.index < day_start]
        assert len(of_d) == units
        assert of_d["price"].isna().all()
        assert before_d["price"].notna().all()
        assert of_d.drop(columns="price").notna().all().all()


def test_a_window_across_the_clock_change_of_october_has_one_hour_more():
    first, day_start, day_end = live_window("2026-11-01")
    raw = raw_window(first, day_start, day_end)

    hourly = live_table(raw, HOURLY, first, day_start, day_end, SWITCH, [])

    assert len(hourly) == CONTEXT_DAYS * 24 + 1 + 24
    assert hourly.loc[hourly.index < day_start, "price"].notna().all()


@pytest.mark.parametrize("table_name", TABLES)
def test_a_price_of_d_in_the_raw_frame_does_not_reach_the_table(table_name):
    raw = raw_window(FIRST, DAY_START, DAY_END)
    raw[PRICES] = raw_prices(FIRST, DAY_END)

    table = live_table(raw, table_name, FIRST, DAY_START, DAY_END, SWITCH, [])

    assert table.loc[table.index >= DAY_START, "price"].isna().all()
    assert table.loc[table.index < DAY_START, "price"].notna().all()


# --- live_table: empty answers and periods without an answer ---


@pytest.mark.parametrize("dataset, lost", [
    (LOAD, ["load_forecast"]),
    (WIND_SOLAR, ["wind_onshore_forecast", "wind_offshore_forecast", "solar_forecast"]),
])
@pytest.mark.parametrize("table_name", TABLES)
def test_an_empty_answer_for_a_dataset_gives_a_table_without_its_columns(table_name, dataset,
                                                                         lost):
    raw = raw_window(FIRST, DAY_START, DAY_END)
    whole = live_table(raw, table_name, FIRST, DAY_START, DAY_END, SWITCH, [])
    raw[dataset] = no_answer()

    table = live_table(raw, table_name, FIRST, DAY_START, DAY_END, SWITCH, [])

    assert list(table.columns) == [column for column in whole.columns if column not in lost]
    assert table.index.equals(whole.index)


@pytest.mark.parametrize("table_name, rows", [(HOURLY, 15 * 24), (QUARTER_HOUR, 15 * 96)])
def test_three_empty_answers_give_a_table_with_an_empty_price_column_only(tmp_path, table_name,
                                                                         rows):
    old = raw_window(market_time("2024-01-01"), market_time("2024-01-02"),
                     market_time("2024-01-02"))
    raw = download_zone(FakeClient(old), ZONE, FIRST, DAY_START, DAY_END, tmp_path / RAW_FOLDER)

    table = live_table(raw, table_name, FIRST, DAY_START, DAY_END, SWITCH, [])

    assert list(table.columns) == ["price"]
    assert len(table) == rows
    assert table["price"].isna().all()


@pytest.mark.parametrize("table_name, per_day", [(HOURLY, 24), (QUARTER_HOUR, 96)])
def test_a_period_that_the_answer_leaves_out_gives_empty_values_and_no_missing_row(table_name,
                                                                                  per_day):
    raw = raw_window(FIRST, DAY_START, DAY_END)
    gap_start, gap_end = market_time("2026-12-12"), market_time("2026-12-13")
    load = raw[LOAD]
    in_gap = (load.index >= gap_start) & (load.index < gap_end)
    # No load forecast for 12 Dec and none for D, which is not published yet.
    raw[LOAD] = load[~in_gap & (load.index < DAY_START)]

    table = live_table(raw, table_name, FIRST, DAY_START, DAY_END, SWITCH, [])

    load = table["load_forecast"]
    assert len(table) == 15 * per_day
    assert load[(load.index >= gap_start) & (load.index < gap_end)].isna().all()
    assert load[load.index >= DAY_START].isna().all()
    assert int(load.isna().sum()) == 2 * per_day
    assert table["solar_forecast"].notna().all()


# --- live_table: a raw frame that breaks a cleaning rule ---


@pytest.mark.parametrize("dataset", DATASETS)
@pytest.mark.parametrize("table_name", TABLES)
def test_a_repeated_timestamp_raises_a_cleaning_error_in_one_line(table_name, dataset):
    raw = raw_window(FIRST, DAY_START, DAY_END)
    raw[dataset] = pd.concat([raw[dataset], raw[dataset].iloc[[5]]]).sort_index()

    with pytest.raises(CleaningError, match="1 repeated") as caught:
        live_table(raw, table_name, FIRST, DAY_START, DAY_END, SWITCH, [])

    text = str(caught.value)
    assert text.startswith(f"{dataset}: ")
    assert "\n" not in text


def test_a_price_off_the_time_grid_raises_a_cleaning_error():
    raw = raw_window(FIRST, DAY_START, DAY_END)
    off_grid = pd.DataFrame({"price": [50.0]}, index=[utc("2026-12-14 09:07")])
    raw[PRICES] = pd.concat([raw[PRICES], off_grid]).sort_index()

    with pytest.raises(CleaningError, match="off the expected time grid: 1"):
        live_table(raw, HOURLY, FIRST, DAY_START, DAY_END, SWITCH, [])


# --- the module ---


def test_the_live_tables_code_names_no_zone_and_no_time_zone():
    # The same check as the last test of tests/test_live_window.py, on src/epf/live/tables.py.
    config = load_config()
    names = [str(zone[key]) for zone in config["zones"] for key in ("key", "energy_charts")]
    names += [zone["weather_point"]["place"] for zone in config["zones"]]
    names.append(config["market"]["timezone"])

    text = (REPO_ROOT / "src" / "epf" / "live" / "tables.py").read_text(encoding="utf-8")

    found = [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)]
    assert found == []
