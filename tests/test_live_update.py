"""Tests for the daily update job: the live forecast and the command.

A fake client stands in for ENTSO-E and a stub for the loaded Chronos-2
pipeline, so no test uses the network, a token or real weights. The model is
built as the backtest builds it, from the real config entry of live.model.
Files are written under tmp_path only, and no test touches data/. Moments are
00:00 in market time, Europe/Berlin. Tables and forecasts have a UTC index.
Prices are in EUR/MWh and the load, wind and solar values in MW.
"""

import csv
import io
import re
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_chronos2_cov import Loader, StubPipeline
from test_live_tables import (
    FAKE_TOKEN,
    LOAD,
    WIND_SOLAR,
    FakeClient,
    files_under,
    raw_prices,
    raw_window,
)

import epf.live.update as update
from epf.config import REPO_ROOT, load_config
from epf.data.clean import PRICES
from epf.data.entsoe_api import EntsoeRequestError, MissingTokenError
from epf.data.market_time import hourly_index, quarter_hour_index
from epf.evaluation.cutoff import cut_columns, day_inputs
from epf.features.builder import feature_settings, forecast_features
from epf.live import tables
from epf.live.tables import FORECASTS_FOLDER, RAW_FOLDER, STATUS_FILE, live_folder
from epf.live.update import NO_DATA, empty_inputs, run, zone_forecast
from epf.live.window import day_bounds, window_start
from epf.models.chronos2_cov import Chronos2CovModel

CONFIG = load_config()
MARKET_TZ = "Europe/Berlin"
NAME = CONFIG["live"]["model"]
CONTEXT_DAYS = CONFIG["models"][NAME]["context_days"]
MIN_DAYS = CONFIG["live"]["min_context_days"]
LEVELS = tuple(CONFIG["backtest"]["quantile_levels"])
COLUMNS = cut_columns(CONFIG)
FEATURES = feature_settings(CONFIG)
GROUPS = ["load_forecast", "wind_forecast", "solar_forecast"]
QUANTILE_COLUMNS = ["quantile_0.05", "quantile_0.25", "quantile_0.5", "quantile_0.75",
                    "quantile_0.95"]
STATUS_COLUMNS = ["zone", "made", "reason", "context_start", "context_days", *GROUPS,
                  "run_utc", "after_gate_closure"]
EXPERIMENTS = {"H": hourly_index, "Q": quarter_hour_index}
PER_DAY = {"H": 24, "Q": 96}

# The job runs on 21 Dec 2026 at 10:00 market time, so D is 22 Dec 2026.
NOW = pd.Timestamp("2026-12-21 10:00", tz=MARKET_TZ)
DAY = date(2026, 12, 22)
# One zone with every column, one without the offshore wind column and one without the
# solar column, by coverage_gate.drop_columns of the config.
ALL_COLUMNS, NO_OFFSHORE, NO_SOLAR = "DE_LU", "FR", "SE_4"
ZONES = [ALL_COLUMNS, NO_OFFSHORE, NO_SOLAR]
PRICE_MARK = 9999.0      # every price from 00:00 on D in a marked frame
FORECAST_MARK = 7777.0   # every forecast value from 00:00 on D+1 in a marked frame


def market_time(day: date) -> pd.Timestamp:
    """00:00 in market time on a day."""
    return pd.Timestamp(day, tz=MARKET_TZ)


def window(day: date = DAY) -> tuple[pd.Timestamp, pd.Timestamp, pd.Timestamp]:
    """The start of the window of the model, the start of D and the start of D+1."""
    day_start, day_end = day_bounds(day, MARKET_TZ)
    return window_start(day, CONTEXT_DAYS, MARKET_TZ), day_start, day_end


def days_before(days: int, day: date = DAY) -> pd.Timestamp:
    """00:00 in market time on the day some days before D."""
    return market_time(day - timedelta(days=days))


FIRST, DAY_START, DAY_END = window()


# --- the model and the stub pipeline ---


class CrossedPipeline(StubPipeline):
    """A stub whose levels come back in falling order, so every row is crossed."""

    def predict_quantiles(self, inputs, prediction_length, quantile_levels, context_length):
        quantiles, mean = super().predict_quantiles(inputs, prediction_length, quantile_levels,
                                                    context_length)
        return [quantiles[0][:, :, ::-1]], mean


class RecordingModel(Chronos2CovModel):
    """The model of the job. It keeps the cut inputs of every call."""

    def __init__(self, *arguments, **options):
        super().__init__(*arguments, **options)
        self.seen = []

    def predict_quantiles(self, inputs, levels):
        self.seen.append(inputs)
        return super().predict_quantiles(inputs, levels)


def model_and_stub(pipeline: StubPipeline | None = None):
    """The model of live.model as the backtest builds it, with a stub in place of the weights."""
    stub = StubPipeline() if pipeline is None else pipeline
    loader = Loader(stub)
    model = RecordingModel(NAME, CONFIG["models"][NAME], CONFIG["foundation_models"]["chronos2"],
                           FEATURES, CONFIG["seed"], load=loader)
    return model, stub, loader


def sent(stub: StubPipeline, call: int = 0) -> dict:
    """The dict that the pipeline received in one of its calls."""
    return stub.calls[call]["inputs"][0]


# --- tables built by hand, for empty_inputs and zone_forecast ---


def hand_table(first: pd.Timestamp, end: pd.Timestamp, make_index=hourly_index) -> pd.DataFrame:
    """A table with the columns of a live table. The price is the number of its row."""
    index = make_index(first, end)
    return pd.DataFrame({"price": np.arange(len(index), dtype=float), "load_forecast": 1000.0,
                         "wind_onshore_forecast": 30.0, "wind_offshore_forecast": 20.0,
                         "solar_forecast": 10.0}, index=index)


def live_shaped(day: date = DAY, make_index=hourly_index) -> pd.DataFrame:
    """A hand table of the window and D, with an empty price on D as live_table leaves it."""
    first, day_start, day_end = window(day)
    table = hand_table(first, day_end, make_index)
    table.loc[table.index >= day_start, "price"] = np.nan
    return table


def empty_day(table: pd.DataFrame, start: pd.Timestamp, columns: list[str]) -> None:
    """Empty some columns of a table on the calendar day that starts at start."""
    end = market_time(start.date() + timedelta(days=1))
    table.loc[(table.index >= start) & (table.index < end), columns] = np.nan


def inputs_of(table: pd.DataFrame, day: date = DAY, make_index=hourly_index):
    """The cut inputs of D from a table, as zone_forecast makes them."""
    _, day_start, day_end = window(day)
    return day_inputs(table, day_start, day_end, make_index(day_start, day_end), COLUMNS)


def forecast_of(table: pd.DataFrame, model, day: date = DAY, make_index=hourly_index,
                holidays: frozenset[date] = frozenset()):
    """zone_forecast with the window, the columns, the levels and the limit of the config."""
    first, _, _ = window(day)
    return zone_forecast(table, day, first, make_index, model, COLUMNS, LEVELS, holidays,
                         MIN_DAYS, MARKET_TZ)


# --- a fake ENTSO-E with one answer per zone ---


class ZonesClient:
    """Stands in for EntsoePandasClient: one FakeClient of tests/test_live_tables.py per zone."""

    def __init__(self, clients: dict[str, FakeClient]) -> None:
        self.clients = clients

    def query_day_ahead_prices(self, country_code, start, end):
        return self.clients[country_code].query_day_ahead_prices(country_code, start, end)

    def query_load_forecast(self, country_code, start, end):
        return self.clients[country_code].query_load_forecast(country_code, start, end)

    def query_wind_and_solar_forecast(self, country_code, start, end):
        return self.clients[country_code].query_wind_and_solar_forecast(country_code, start, end)


def marked_raw(day: date = DAY) -> dict[str, pd.DataFrame]:
    """What ENTSO-E holds for a zone, from the window start to two days after D.

    Every price from 00:00 on D is PRICE_MARK and every forecast value from
    00:00 on D+1 is FORECAST_MARK. Neither may reach the model.
    """
    first, day_start, day_end = window(day)
    late = market_time(day + timedelta(days=3))
    raw = raw_window(first, late, late)
    raw[PRICES].loc[raw[PRICES].index >= day_start, "price"] = PRICE_MARK
    for dataset in (LOAD, WIND_SOLAR):
        raw[dataset].loc[raw[dataset].index >= day_end, :] = FORECAST_MARK
    return raw


def without_price_day(raw: dict[str, pd.DataFrame], start: pd.Timestamp) -> dict:
    """The raw frames without the price rows of the calendar day that starts at start."""
    end = market_time(start.date() + timedelta(days=1))
    prices = raw[PRICES]
    return {**raw, PRICES: prices[(prices.index < start) | (prices.index >= end)]}


def healthy_clients(zone_keys: list[str] = ZONES, day: date = DAY) -> dict[str, FakeClient]:
    """One client per zone that holds every price and forecast of the window and of D."""
    return {key: FakeClient(marked_raw(day)) for key in zone_keys}


def live_config(tmp_path: Path, zone_keys: list[str] = ZONES) -> dict:
    """The project config with some of its zones and its data folders under tmp_path."""
    folders = {key: str(tmp_path / key)
               for key in ("live", "results", "forecasts", "raw", "processed")}
    zones = [zone for zone in CONFIG["zones"] if zone["key"] in zone_keys]
    return {**CONFIG, "paths": {**CONFIG["paths"], **folders}, "zones": zones}


def run_job(tmp_path: Path, clients: dict[str, FakeClient], now: pd.Timestamp = NOW,
            pipeline: StubPipeline | None = None):
    """Run the job for the zones of the clients. Returns the exit code, the config, the stub
    and the model."""
    config = live_config(tmp_path, list(clients))
    model, stub, _ = model_and_stub(pipeline)
    code = run(config, now, ZonesClient(clients), model)
    return code, config, stub, model


def day_folder(config: dict, experiment: str, day: date = DAY) -> Path:
    """The folder of the forecasts and the status file of one table and delivery day."""
    return live_folder(config) / FORECASTS_FOLDER / NAME / experiment / day.isoformat()


def status_rows(config: dict, experiment: str, day: date = DAY) -> dict[str, dict[str, str]]:
    """The rows of a status file by zone, every cell as the text that stands in the file."""
    text = (day_folder(config, experiment, day) / STATUS_FILE).read_bytes().decode("utf-8")
    return {row["zone"]: row for row in csv.DictReader(io.StringIO(text))}


def assert_frozen_folders_untouched(config: dict) -> None:
    """The results, forecasts, raw and processed folders of the test config do not exist."""
    for key in ("results", "forecasts", "raw", "processed"):
        assert not Path(config["paths"][key]).exists(), key


# --- the names of the module ---


def test_the_no_data_text_and_the_layout_names_come_from_one_place():
    assert NO_DATA == "no data in the window"
    assert update.FORECASTS_FOLDER is tables.FORECASTS_FOLDER
    assert update.STATUS_FILE is tables.STATUS_FILE


# --- empty_inputs ---


@pytest.mark.parametrize("experiment", ["H", "Q"])
def test_a_full_input_counts_zero_for_every_forecast_group(experiment):
    make_index = EXPERIMENTS[experiment]
    inputs = inputs_of(live_shaped(make_index=make_index), make_index=make_index)

    assert empty_inputs(inputs, FEATURES.forecasts, GROUPS) == {
        "load_forecast": 0, "wind_forecast": 0, "solar_forecast": 0}


@pytest.mark.parametrize("day, experiment, units", [
    (DAY, "H", 24),
    (DAY, "Q", 96),
    (date(2026, 3, 29), "H", 23),     # clocks go forward
    (date(2026, 3, 29), "Q", 92),
    (date(2026, 10, 25), "H", 25),    # clocks go back
    (date(2026, 10, 25), "Q", 100),
])
def test_a_wind_forecast_that_is_empty_on_all_of_d_is_counted_with_the_units_of_d(
        day, experiment, units):
    make_index = EXPERIMENTS[experiment]
    table = live_shaped(day, make_index)
    empty_day(table, market_time(day), ["wind_onshore_forecast", "wind_offshore_forecast"])

    counts = empty_inputs(inputs_of(table, day, make_index), FEATURES.forecasts, GROUPS)

    assert counts == {"load_forecast": 0, "wind_forecast": units, "solar_forecast": 0}


def test_an_empty_value_before_d_is_not_counted():
    table = live_shaped()
    empty_day(table, days_before(1), ["load_forecast", "solar_forecast"])

    counts = empty_inputs(inputs_of(table), FEATURES.forecasts, GROUPS)

    assert counts == {"load_forecast": 0, "wind_forecast": 0, "solar_forecast": 0}


def test_one_empty_column_of_a_group_empties_its_sum_as_in_the_feature_builder():
    table = live_shaped()
    table.loc[table.index[-3:], "wind_offshore_forecast"] = np.nan
    table.loc[table.index[-5:-3], "wind_onshore_forecast"] = np.nan
    inputs = inputs_of(table)

    counts = empty_inputs(inputs, FEATURES.forecasts, GROUPS)

    wind = forecast_features(inputs, "wind_forecast", FEATURES.forecasts["wind_forecast"], ())
    assert counts["wind_forecast"] == 5 == int(np.isnan(wind["wind_forecast"]).sum())


def test_a_group_whose_columns_the_table_lacks_gives_no_data():
    table = live_shaped().drop(columns=["solar_forecast", "wind_onshore_forecast",
                                        "wind_offshore_forecast"])

    counts = empty_inputs(inputs_of(table), FEATURES.forecasts, GROUPS)

    assert counts == {"load_forecast": 0, "wind_forecast": NO_DATA, "solar_forecast": NO_DATA}


def test_a_group_with_one_of_its_two_columns_is_counted_on_the_column_the_table_has():
    table = live_shaped().drop(columns="wind_offshore_forecast")
    table.loc[table.index[-2:], "wind_onshore_forecast"] = np.nan

    counts = empty_inputs(inputs_of(table), FEATURES.forecasts, GROUPS)

    assert counts["wind_forecast"] == 2


def test_empty_inputs_reports_the_groups_it_is_given_in_their_order():
    inputs = inputs_of(live_shaped())

    counts = empty_inputs(inputs, FEATURES.forecasts, ["solar_forecast", "load_forecast"])

    assert list(counts) == ["solar_forecast", "load_forecast"]


# --- zone_forecast: the leakage rule ---


@pytest.mark.parametrize("experiment", ["H", "Q"])
def test_a_price_of_d_in_the_table_does_not_reach_the_target(experiment):
    make_index = EXPERIMENTS[experiment]
    table = hand_table(FIRST, DAY_END, make_index)
    table.loc[table.index >= DAY_START, "price"] = PRICE_MARK
    model, stub, _ = model_and_stub()

    frame, status = forecast_of(table, model, make_index=make_index)

    before_d = table.loc[table.index < DAY_START, "price"].to_numpy()
    target = sent(stub)["target"]
    assert status["made"] and frame is not None
    assert PRICE_MARK not in target
    assert len(target) == CONTEXT_DAYS * PER_DAY[experiment]
    # The last value of the target is the price of the last market time unit before D.
    assert target.tolist() == before_d[-len(target):].tolist()
    assert model.seen[0].prices.index.max() < DAY_START


@pytest.mark.parametrize("experiment", ["H", "Q"])
def test_no_covariate_value_at_or_after_the_end_of_d_reaches_the_pipeline(experiment):
    make_index = EXPERIMENTS[experiment]
    table = hand_table(FIRST, market_time(DAY + timedelta(days=3)), make_index)
    table.loc[table.index >= DAY_START, "price"] = np.nan
    forecast_columns = [column for column in table.columns if column != "price"]
    table.loc[table.index >= DAY_END, forecast_columns] = FORECAST_MARK
    model, stub, _ = model_and_stub()

    forecast_of(table, model, make_index=make_index)

    units = len(make_index(DAY_START, DAY_END))
    call = sent(stub)
    assert stub.calls[0]["prediction_length"] == units
    for name, values in call["future_covariates"].items():
        assert len(values) == units, name
        assert not (values >= FORECAST_MARK).any(), name
    for name, values in call["past_covariates"].items():
        assert len(values) == len(call["target"]), name
        assert not (values >= FORECAST_MARK).any(), name
    assert call["future_covariates"]["load_forecast"].tolist() == [1000.0] * units
    assert call["future_covariates"]["wind_forecast"].tolist() == [50.0] * units
    assert model.seen[0].day_ahead.index.max() < DAY_END


@pytest.mark.parametrize("experiment, calendar", [("H", ["hour", "weekday"]),
                                                  ("Q", ["hour", "quarter_hour", "weekday"])])
def test_the_inputs_have_no_delayed_column_and_no_weather(experiment, calendar):
    make_index = EXPERIMENTS[experiment]
    model, stub, _ = model_and_stub()

    forecast_of(live_shaped(make_index=make_index), model, make_index=make_index)

    inputs = model.seen[0]
    assert list(inputs.delayed.columns) == []
    assert inputs.weather.empty
    assert list(inputs.day_ahead.columns) == list(COLUMNS.day_ahead)
    assert inputs.delivery_day == DAY
    assert inputs.target_index.equals(make_index(DAY_START, DAY_END))
    assert list(sent(stub)["past_covariates"]) == [*calendar, *GROUPS]
    assert list(sent(stub)["future_covariates"]) == [*calendar, *GROUPS]


def test_the_holiday_dates_reach_the_model_as_they_are_given():
    model, stub, _ = model_and_stub()

    forecast_of(live_shaped(), model, holidays=frozenset({DAY}))

    # 22 Dec 2026 is a Tuesday. A holiday is handed over as weekday 6.
    assert model.seen[0].holidays == frozenset({DAY})
    assert set(sent(stub)["future_covariates"]["weekday"]) == {6.0}
    assert sent(stub)["past_covariates"]["weekday"][-1] == 0.0


# --- zone_forecast: the gap rule ---


@pytest.mark.parametrize("experiment, handed_units", [("H", 84 * 24 + 1), ("Q", 84 * 96 + 4)])
def test_a_zone_without_a_gap_is_handed_the_whole_window_and_the_model_reads_its_last_84_days(
        experiment, handed_units):
    make_index = EXPERIMENTS[experiment]
    model, stub, _ = model_and_stub()

    frame, status = forecast_of(live_shaped(make_index=make_index), model, make_index=make_index)

    handed = model.seen[0].prices
    target = sent(stub)["target"]
    assert frame is not None
    assert status == {"made": True, "reason": "", "context_start": "2026-09-29T00:00:00+02:00",
                      "context_days": CONTEXT_DAYS, "load_forecast": 0, "wind_forecast": 0,
                      "solar_forecast": 0}
    # The window from 29 Sep to 22 Dec 2026 holds 25 Oct, the day of 25 hours.
    assert handed.index.min() == FIRST
    assert len(handed) == handed_units, "84 days and the one more hour of 25 Oct"
    # The model reads 84 times 24 or 96 units, so it leaves out the first hour of the window.
    assert len(target) == CONTEXT_DAYS * PER_DAY[experiment]
    assert target.tolist() == handed.iloc[-len(target):].tolist()
    assert handed.index[-len(target)] == FIRST + timedelta(hours=1)
    assert not np.isnan(target).any()


@pytest.mark.parametrize("experiment, units", [("H", 19 * 24 + 1), ("Q", 19 * 96 + 4)])
def test_a_context_of_19_days_across_the_day_of_25_hours_has_one_hour_more_than_19_days(
        experiment, units):
    day = date(2026, 11, 5)
    make_index = EXPERIMENTS[experiment]
    table = live_shaped(day, make_index)
    empty_day(table, days_before(20, day), ["price"])
    model, stub, _ = model_and_stub()

    frame, status = forecast_of(table, model, day, make_index)

    start, day_start = days_before(19, day), market_time(day)
    kept = table.loc[(table.index >= start) & (table.index < day_start), "price"]
    target = sent(stub)["target"]
    assert frame is not None and status["made"]
    assert status["context_days"] == 19, "17 Oct to 4 Nov, after the empty 16 Oct"
    assert status["context_start"] == "2026-10-17T00:00:00+02:00" == start.isoformat()
    assert len(target) == units, "19 days of 24 hours and the one more hour of 25 Oct"
    assert target.tolist() == kept.tolist()
    assert model.seen[0].prices.index.min() == start
    assert not np.isnan(target).any()


@pytest.mark.parametrize("experiment", ["H", "Q"])
@pytest.mark.parametrize("gap_days_before, days_left", [(20, 19), (15, 14)])
def test_the_context_starts_on_the_day_after_an_empty_price_day(experiment, gap_days_before,
                                                               days_left):
    make_index = EXPERIMENTS[experiment]
    table = live_shaped(make_index=make_index)
    empty_day(table, days_before(gap_days_before), ["price"])
    model, stub, _ = model_and_stub()

    frame, status = forecast_of(table, model, make_index=make_index)

    start = days_before(days_left)
    kept = table.loc[(table.index >= start) & (table.index < DAY_START), "price"]
    assert frame is not None and status["made"] and status["reason"] == ""
    assert status["context_days"] == days_left
    assert status["context_start"] == start.isoformat()
    # The target is every price from the context start to D, and nothing older.
    assert sent(stub)["target"].tolist() == kept.tolist()
    assert len(sent(stub)["target"]) == days_left * PER_DAY[experiment]
    assert not np.isnan(sent(stub)["target"]).any()
    assert model.seen[0].prices.index.min() == start
    assert all(len(values) == len(kept) for values in sent(stub)["past_covariates"].values())


def test_one_empty_price_moves_the_context_start_to_the_next_day():
    table = live_shaped()
    # 13:00 UTC on 2 Dec 2026 is 14:00 in market time, 20 days before D.
    table.loc[pd.Timestamp("2026-12-02 13:00", tz="UTC"), "price"] = np.nan
    model, stub, _ = model_and_stub()

    _, status = forecast_of(table, model)

    assert status["context_days"] == 19
    assert status["context_start"] == "2026-12-03T00:00:00+01:00"
    assert len(sent(stub)["target"]) == 19 * 24


@pytest.mark.parametrize("experiment", ["H", "Q"])
@pytest.mark.parametrize("gap_days_before, days_left", [(14, 13), (1, 0)])
def test_a_zone_with_too_few_days_after_its_gap_gets_no_forecast_and_a_reason(
        experiment, gap_days_before, days_left):
    make_index = EXPERIMENTS[experiment]
    table = live_shaped(make_index=make_index)
    empty_day(table, days_before(gap_days_before), ["price"])
    model, stub, loader = model_and_stub()

    frame, status = forecast_of(table, model, make_index=make_index)

    assert frame is None
    assert status["made"] is False
    assert status["context_days"] == days_left
    assert status["context_start"] == days_before(days_left).isoformat()
    assert re.search(rf"\b{days_left} whole days\b", status["reason"])
    assert re.search(rf"\b{MIN_DAYS}\b", status["reason"])
    assert "\n" not in status["reason"]
    # The inputs of D are still counted, and the weights are never loaded.
    assert [status[group] for group in GROUPS] == [0, 0, 0]
    assert stub.calls == [] and loader.calls == []


def test_a_table_without_any_price_gives_no_forecast_and_zero_days():
    table = live_shaped()
    table["price"] = np.nan
    model, stub, _ = model_and_stub()

    frame, status = forecast_of(table, model)

    assert frame is None and status["made"] is False
    assert status["context_days"] == 0
    assert status["context_start"] == DAY_START.isoformat()
    assert stub.calls == []


def test_the_status_of_a_zone_names_its_keys_in_the_order_of_the_file():
    table = live_shaped().drop(columns="solar_forecast")
    empty_day(table, DAY_START, ["load_forecast"])
    model, _, _ = model_and_stub()

    _, status = forecast_of(table, model)

    assert list(status) == ["made", "reason", "context_start", "context_days", *GROUPS]
    assert [status[group] for group in GROUPS] == [24, 0, NO_DATA]


# --- zone_forecast: the quantile frame ---


@pytest.mark.parametrize("day, experiment, units", [
    (DAY, "H", 24),
    (DAY, "Q", 96),
    (date(2026, 3, 29), "H", 23),
    (date(2026, 3, 29), "Q", 92),
    (date(2026, 10, 25), "H", 25),
    (date(2026, 10, 25), "Q", 100),
])
def test_the_quantile_frame_stands_on_the_market_time_units_of_d(day, experiment, units):
    make_index = EXPERIMENTS[experiment]
    model, _, _ = model_and_stub()

    frame, status = forecast_of(live_shaped(day, make_index), model, day, make_index)

    _, day_start, day_end = window(day)
    assert status["made"]
    assert list(frame.columns) == QUANTILE_COLUMNS
    assert "actual" not in frame.columns
    assert len(frame) == units
    assert frame.index.equals(make_index(day_start, day_end))
    assert str(frame.index.tz) == "UTC"
    assert frame.notna().all().all()


def test_the_quantiles_are_sorted_in_every_row_when_the_pipeline_returns_them_crossed():
    table = live_shaped()
    straight, _, _ = model_and_stub()
    crossed, _, _ = model_and_stub(CrossedPipeline())

    expected, _ = forecast_of(table, straight)
    frame, _ = forecast_of(table, crossed)

    unsorted = Chronos2CovModel.predict_quantiles(crossed, crossed.seen[0], LEVELS)
    assert (np.diff(unsorted.to_numpy(), axis=1) < 0).all()      # the stub answer is crossed
    assert (np.diff(frame.to_numpy(), axis=1) >= 0).all()
    pd.testing.assert_frame_equal(frame, expected)
    # The stub answers with the last price plus the step, plus 10 times (level - 0.5).
    last_price = table.loc[table.index < DAY_START, "price"].iloc[-1]
    assert frame["quantile_0.5"].tolist() == [last_price + step for step in range(1, 25)]
    assert frame["quantile_0.05"].iloc[0] == pytest.approx(last_price + 1 - 4.5)


# --- run: the files ---


def test_run_writes_the_forecasts_and_one_status_file_per_table_under_the_live_folder(tmp_path):
    code, config, _, _ = run_job(tmp_path, healthy_clients())

    live = live_folder(config)
    expected = [live / RAW_FOLDER / dataset / f"{zone}.parquet"
                for dataset in (PRICES, LOAD, WIND_SOLAR) for zone in ZONES]
    for experiment in EXPERIMENTS:
        folder = live / "forecasts" / NAME / experiment / "2026-12-22"
        expected += [folder / f"{zone}.parquet" for zone in ZONES]
        expected.append(folder / "status.csv")
    assert code == 0
    assert live == tmp_path / "live"
    assert files_under(tmp_path) == sorted(expected)
    assert_frozen_folders_untouched(config)


@pytest.mark.parametrize("experiment", ["H", "Q"])
def test_a_saved_forecast_is_the_sorted_quantile_frame_of_d(tmp_path, experiment):
    _, config, _, _ = run_job(tmp_path, healthy_clients([ALL_COLUMNS]), pipeline=CrossedPipeline())

    saved = pd.read_parquet(day_folder(config, experiment) / f"{ALL_COLUMNS}.parquet")

    assert list(saved.columns) == QUANTILE_COLUMNS
    assert saved.index.equals(EXPERIMENTS[experiment](DAY_START, DAY_END))
    assert (np.diff(saved.to_numpy(), axis=1) >= 0).all()
    # The raw price is 50.0 everywhere, so the median of step k is 50 + k.
    assert saved["quantile_0.5"].tolist() == [50.0 + step for step in range(1, len(saved) + 1)]


@pytest.mark.parametrize("experiment", ["H", "Q"])
def test_the_status_file_has_one_row_per_zone_and_lf_line_ends(tmp_path, experiment):
    _, config, _, _ = run_job(tmp_path, healthy_clients())

    content = (day_folder(config, experiment) / STATUS_FILE).read_bytes()
    rows = status_rows(config, experiment)

    assert b"\r" not in content
    assert content.decode("utf-8").splitlines()[0] == ",".join(STATUS_COLUMNS)
    assert list(rows) == ZONES
    assert rows[ALL_COLUMNS] == {
        "zone": ALL_COLUMNS, "made": "True", "reason": "",
        "context_start": "2026-09-29T00:00:00+02:00", "context_days": str(CONTEXT_DAYS),
        "load_forecast": "0", "wind_forecast": "0", "solar_forecast": "0",
        "run_utc": "2026-12-21T09:00:00+00:00", "after_gate_closure": "False"}
    assert rows[NO_OFFSHORE]["wind_forecast"] == "0"
    assert rows[NO_SOLAR]["solar_forecast"] == NO_DATA
    assert rows[NO_SOLAR]["made"] == "True"


def test_run_appends_no_results_row_and_writes_no_frozen_folder(tmp_path, monkeypatch):
    written = []
    to_parquet, write_bytes = pd.DataFrame.to_parquet, Path.write_bytes

    def recording_to_parquet(frame, path, *args, **kwargs):
        written.append(Path(path))
        return to_parquet(frame, path, *args, **kwargs)

    def recording_write_bytes(path, data):
        written.append(Path(path))
        return write_bytes(path, data)

    monkeypatch.setattr(pd.DataFrame, "to_parquet", recording_to_parquet)
    monkeypatch.setattr(Path, "write_bytes", recording_write_bytes)
    # A relative path in the code would now land in tmp_path and show up below.
    monkeypatch.chdir(tmp_path)

    _, config, _, _ = run_job(tmp_path, healthy_clients())

    live = live_folder(config)
    assert sorted(written) == files_under(tmp_path)
    assert all(live in path.parents for path in written)
    assert_frozen_folders_untouched(config)


# --- run: the leakage rule from the download to the pipeline ---


def test_no_price_of_d_and_no_later_forecast_reaches_the_pipeline_from_the_download(tmp_path):
    # Every client answers the price query with the prices of D and of the days after it.
    clients = {zone: FakeClient(marked_raw(), later_prices=True) for zone in ZONES}
    assert clients[ALL_COLUMNS].query_day_ahead_prices(ALL_COLUMNS, FIRST, DAY_START).max() \
        == PRICE_MARK

    code, config, stub, model = run_job(tmp_path, clients)

    assert code == 0
    assert len(stub.calls) == len(ZONES) * len(EXPERIMENTS)
    for call, inputs in zip(stub.calls, model.seen):
        given = call["inputs"][0]
        assert not (given["target"] >= PRICE_MARK).any()
        assert not np.isnan(given["target"]).any()
        assert given["target"][-1] == 50.0
        assert inputs.prices.index.max() < DAY_START
        assert inputs.day_ahead.index.max() < DAY_END
        assert list(inputs.delayed.columns) == []
        for values in (*given["past_covariates"].values(), *given["future_covariates"].values()):
            assert not (values >= FORECAST_MARK).any()
        for values in given["future_covariates"].values():
            assert len(values) == call["prediction_length"] == len(inputs.target_index)
    for dataset in (PRICES, LOAD, WIND_SOLAR):
        saved = pd.read_parquet(live_folder(config) / RAW_FOLDER / dataset / f"{ZONES[0]}.parquet")
        assert saved.index.max() < (DAY_START if dataset == PRICES else DAY_END)


def test_run_hands_the_window_and_the_bounds_of_d_to_the_download_in_market_time(tmp_path):
    clients = healthy_clients([ALL_COLUMNS])

    run_job(tmp_path, clients)

    calls = clients[ALL_COLUMNS].calls
    assert calls == [(PRICES, ALL_COLUMNS, FIRST, DAY_START), (LOAD, ALL_COLUMNS, FIRST, DAY_END),
                     (WIND_SOLAR, ALL_COLUMNS, FIRST, DAY_END)]
    assert all(str(moment.tz) == MARKET_TZ for call in calls for moment in call[2:])


def test_the_holidays_of_the_country_of_the_zone_reach_the_model(tmp_path):
    # 25 Dec 2026 is a Friday and a public holiday of the zone.
    day = date(2026, 12, 25)
    now = pd.Timestamp("2026-12-24 10:00", tz=MARKET_TZ)

    _, _, stub, model = run_job(tmp_path, healthy_clients([ALL_COLUMNS], day), now)

    assert model.seen[0].delivery_day == day
    assert day in model.seen[0].holidays
    assert set(sent(stub)["future_covariates"]["weekday"]) == {6.0}


# --- run: the gap rule, an empty answer and an unpublished input ---


def test_the_gap_rule_from_the_download_to_the_status_file(tmp_path):
    clients = {
        ALL_COLUMNS: FakeClient(marked_raw()),
        NO_OFFSHORE: FakeClient(without_price_day(marked_raw(), days_before(20))),
        NO_SOLAR: FakeClient(without_price_day(marked_raw(), days_before(14))),
    }

    code, config, stub, _ = run_job(tmp_path, clients)

    assert code == 1
    for experiment in EXPERIMENTS:
        rows = status_rows(config, experiment)
        folder = day_folder(config, experiment)
        assert [rows[zone]["made"] for zone in ZONES] == ["True", "True", "False"]
        assert [rows[zone]["context_days"] for zone in ZONES] == [str(CONTEXT_DAYS), "19", "13"]
        assert rows[NO_OFFSHORE]["context_start"] == "2026-12-03T00:00:00+01:00"
        assert rows[NO_OFFSHORE]["reason"] == ""
        assert "13 whole days" in rows[NO_SOLAR]["reason"]
        assert str(MIN_DAYS) in rows[NO_SOLAR]["reason"]
        assert sorted(path.name for path in folder.iterdir()) == [
            f"{ALL_COLUMNS}.parquet", f"{NO_OFFSHORE}.parquet", STATUS_FILE]
    # Two zones on two tables were forecast. No target holds an empty price.
    targets = [call["inputs"][0]["target"] for call in stub.calls]
    assert [len(target) for target in targets] == [CONTEXT_DAYS * 24, 19 * 24,
                                                   CONTEXT_DAYS * 96, 19 * 96]
    assert not any(np.isnan(target).any() for target in targets)
    assert_frozen_folders_untouched(config)


def test_a_zone_whose_price_answer_is_empty_is_not_made_with_zero_days(tmp_path, capsys):
    old = raw_prices(market_time(date(2024, 1, 1)), market_time(date(2024, 1, 2)))
    clients = healthy_clients([ALL_COLUMNS, NO_OFFSHORE])
    clients[NO_OFFSHORE] = FakeClient({**marked_raw(), PRICES: old})

    code, config, _, _ = run_job(tmp_path, clients)

    printed = capsys.readouterr()
    assert code == 1
    assert "Traceback" not in printed.out + printed.err
    for experiment in EXPERIMENTS:
        rows = status_rows(config, experiment)
        assert rows[ALL_COLUMNS]["made"] == "True"
        assert rows[NO_OFFSHORE]["made"] == "False"
        assert rows[NO_OFFSHORE]["context_days"] == "0"
        assert rows[NO_OFFSHORE]["context_start"] == DAY_START.isoformat()
        assert "0 whole days" in rows[NO_OFFSHORE]["reason"]
        assert rows[NO_OFFSHORE]["load_forecast"] == "0"
        assert not (day_folder(config, experiment) / f"{NO_OFFSHORE}.parquet").exists()
        assert f"{NO_OFFSHORE} {experiment}: no forecast" in printed.out


def test_an_input_of_d_that_is_not_published_is_counted_and_the_zone_is_forecast(tmp_path):
    clients = {}
    for zone in ZONES:
        raw = marked_raw()
        wind_solar = raw[WIND_SOLAR]
        clients[zone] = FakeClient({**raw, WIND_SOLAR: wind_solar[wind_solar.index < DAY_START]})

    code, config, stub, _ = run_job(tmp_path, clients)

    assert code == 0
    for experiment, units in PER_DAY.items():
        rows = status_rows(config, experiment)
        assert [rows[zone]["made"] for zone in ZONES] == ["True"] * 3
        assert [rows[zone]["load_forecast"] for zone in ZONES] == ["0"] * 3
        assert [rows[zone]["wind_forecast"] for zone in ZONES] == [str(units)] * 3
        assert [rows[zone]["solar_forecast"] for zone in ZONES] == [str(units), str(units),
                                                                    NO_DATA]
    # Nothing is filled: the wind forecast of D goes to the pipeline empty.
    assert all(np.isnan(call["inputs"][0]["future_covariates"]["wind_forecast"]).all()
               for call in stub.calls)


# --- run: a zone that cannot be cleaned, and a request error ---


def test_a_zone_that_cannot_be_cleaned_is_marked_and_the_other_zones_are_forecast(tmp_path,
                                                                                 capsys):
    raw = marked_raw()
    repeated = pd.concat([raw[PRICES], raw[PRICES].iloc[[5]]]).sort_index()
    clients = healthy_clients()
    clients[NO_OFFSHORE] = FakeClient({**raw, PRICES: repeated})

    code, config, stub, _ = run_job(tmp_path, clients)

    printed = capsys.readouterr()
    assert code == 1
    assert "Traceback" not in printed.out + printed.err
    assert len(stub.calls) == 2 * len(EXPERIMENTS)
    for experiment in EXPERIMENTS:
        rows = status_rows(config, experiment)
        bad = rows[NO_OFFSHORE]
        assert [rows[zone]["made"] for zone in ZONES] == ["True", "False", "True"]
        assert "prices: " in bad["reason"] and "1 repeated" in bad["reason"]
        assert "\n" not in bad["reason"]
        assert [bad[column] for column in ("context_start", "context_days", *GROUPS)] == [""] * 5
        assert bad["run_utc"] == "2026-12-21T09:00:00+00:00"
        assert sorted(path.name for path in day_folder(config, experiment).iterdir()) == [
            f"{ALL_COLUMNS}.parquet", f"{NO_SOLAR}.parquet", STATUS_FILE]
        assert f"{NO_OFFSHORE} {experiment}: no forecast. {bad['reason']}" in printed.out
    assert_frozen_folders_untouched(config)


@pytest.mark.parametrize("failing", [PRICES, LOAD, WIND_SOLAR])
def test_a_request_error_of_one_zone_stops_the_whole_job_before_any_forecast(tmp_path, capsys,
                                                                            failing):
    clients = healthy_clients()
    clients[ZONES[-1]] = FakeClient(marked_raw(), fail=failing)
    config = live_config(tmp_path)
    model, stub, loader = model_and_stub()

    with pytest.raises(EntsoeRequestError) as caught:
        run(config, NOW, ZonesClient(clients), model)

    printed = capsys.readouterr()
    assert caught.value.http_status == 401
    assert FAKE_TOKEN not in str(caught.value) + printed.out + printed.err
    assert "http" not in str(caught.value) + printed.out + printed.err
    assert stub.calls == [] and loader.calls == []
    assert not (live_folder(config) / FORECASTS_FOLDER).exists()
    assert_frozen_folders_untouched(config)


# --- run: the exit code, a second run and the printed lines ---


def test_run_returns_0_when_every_zone_has_both_forecasts(tmp_path):
    code, _, stub, _ = run_job(tmp_path, healthy_clients())

    assert code == 0
    assert len(stub.calls) == len(ZONES) * 2


def test_run_returns_1_when_one_zone_lacks_a_forecast_on_one_table_only(tmp_path):
    # A config whose first 15-minute delivery day is 10 Dec 2026. The 15-minute table has no
    # price before that day, and the hourly table has one on every hour of the window.
    config = live_config(tmp_path, [ALL_COLUMNS])
    config["market"] = {**config["market"], "quarter_hour_start": "2026-12-10"}
    switch = market_time(date(2026, 12, 10))
    raw = marked_raw()
    prices = raw[PRICES]
    # ENTSO-E answers with hourly prices before the first 15-minute day.
    mixed = prices[(prices.index >= switch) | (prices.index.minute == 0)]
    clients = {ALL_COLUMNS: FakeClient({**raw, PRICES: mixed})}
    model, _, _ = model_and_stub()

    code = run(config, NOW, ZonesClient(clients), model)

    made = {experiment: status_rows(config, experiment)[ALL_COLUMNS]["made"]
            for experiment in EXPERIMENTS}
    days = {experiment: status_rows(config, experiment)[ALL_COLUMNS]["context_days"]
            for experiment in EXPERIMENTS}
    # 12 days of 15-minute prices stand before D, fewer than the 14 that are needed.
    assert made == {"H": "True", "Q": "False"}
    assert days == {"H": str(CONTEXT_DAYS), "Q": "12"}
    assert code == 1


def test_a_second_run_for_the_same_day_replaces_the_files_and_says_so(tmp_path, capsys):
    first_code, config, _, _ = run_job(tmp_path, healthy_clients())
    first_out = capsys.readouterr().out
    first_files = files_under(tmp_path)
    first_bytes = {path: path.read_bytes() for path in first_files}
    later = pd.Timestamp("2026-12-21 11:30", tz=MARKET_TZ)
    # In the second run ENTSO-E holds a price of 60.0 before D, in place of 50.0.
    clients = {}
    for zone in ZONES:
        raw = marked_raw()
        raw[PRICES].loc[raw[PRICES].index < DAY_START, "price"] = 60.0
        clients[zone] = FakeClient(raw)

    second_code, _, _, _ = run_job(tmp_path, clients, later)
    second_out = capsys.readouterr().out

    assert first_code == second_code == 0
    assert "replace" not in first_out
    assert second_out.count("replace") == len(EXPERIMENTS)
    assert "2026-12-22" in next(line for line in second_out.splitlines() if "replace" in line)
    assert files_under(tmp_path) == first_files
    for experiment in EXPERIMENTS:
        rows = status_rows(config, experiment)
        assert len(rows) == len(ZONES)
        assert {row["run_utc"] for row in rows.values()} == {"2026-12-21T10:30:00+00:00"}
        for zone in ZONES:
            path = day_folder(config, experiment) / f"{zone}.parquet"
            # The stub answers with the last price plus the step: 51.0 before, 61.0 now.
            assert pd.read_parquet(path)["quantile_0.5"].iloc[0] == 61.0, path
            assert path.read_bytes() != first_bytes[path], path


def test_a_zone_that_gets_no_forecast_in_a_second_run_keeps_its_file_of_the_first(tmp_path,
                                                                                 capsys):
    _, config, _, _ = run_job(tmp_path, healthy_clients())
    old_files = {experiment: day_folder(config, experiment) / f"{NO_SOLAR}.parquet"
                 for experiment in EXPERIMENTS}
    old_bytes = {experiment: path.read_bytes() for experiment, path in old_files.items()}
    all_files = files_under(tmp_path)
    clients = healthy_clients()
    clients[NO_SOLAR] = FakeClient(without_price_day(marked_raw(), days_before(3)))
    capsys.readouterr()

    code, _, _, _ = run_job(tmp_path, clients)

    out = capsys.readouterr().out
    assert code == 1
    # The job deletes no file: the folder holds what it held after the first run.
    assert files_under(tmp_path) == all_files
    for experiment in EXPERIMENTS:
        row = status_rows(config, experiment)[NO_SOLAR]
        assert row["made"] == "False"
        assert "2 whole days" in row["reason"] and str(MIN_DAYS) in row["reason"]
        assert row["context_days"] == "2"
        assert old_files[experiment].read_bytes() == old_bytes[experiment]
        assert f"{NO_SOLAR} {experiment}: no forecast. {row['reason']}" in out
    kept = [line for line in out.splitlines() if "is kept" in line]
    assert len(kept) == len(EXPERIMENTS)
    assert all("replaces" in line and STATUS_FILE in line and "not made" in line
               for line in kept)


def test_a_run_that_lacks_forecasts_ends_with_one_line_that_counts_them(tmp_path, capsys):
    clients = healthy_clients()
    clients[NO_SOLAR] = FakeClient(without_price_day(marked_raw(), days_before(3)))

    code, config, _, _ = run_job(tmp_path, clients)

    lines = capsys.readouterr().out.splitlines()
    # One of three zones has no forecast, on the hourly and on the 15-minute table.
    assert code == 1
    assert lines[-1] == f"2 of 6 forecasts were not made. See the lines above and {STATUS_FILE}."
    assert str(live_folder(config)) in lines[-2]
    assert sum("not made. See" in line for line in lines) == 1


def test_the_closing_line_of_one_missing_forecast_counts_one_of_all(tmp_path, capsys):
    # As in the test of one table above: the 15-minute table has 12 days of prices only.
    config = live_config(tmp_path, [ALL_COLUMNS])
    config["market"] = {**config["market"], "quarter_hour_start": "2026-12-10"}
    raw = marked_raw()
    prices = raw[PRICES]
    mixed = prices[(prices.index >= market_time(date(2026, 12, 10)))
                   | (prices.index.minute == 0)]
    model, _, _ = model_and_stub()

    code = run(config, NOW, ZonesClient({ALL_COLUMNS: FakeClient({**raw, PRICES: mixed})}),
               model)

    lines = capsys.readouterr().out.splitlines()
    assert code == 1
    assert lines[-1] == f"1 of 2 forecasts was not made. See the lines above and {STATUS_FILE}."


def test_a_run_with_every_forecast_prints_no_closing_line_about_missing_ones(tmp_path, capsys):
    code, config, _, _ = run_job(tmp_path, healthy_clients())

    lines = capsys.readouterr().out.splitlines()
    assert code == 0
    assert not any("not made. See" in line for line in lines)
    assert str(live_folder(config)) in lines[-1]


def test_a_run_for_another_day_keeps_the_files_of_the_day_before(tmp_path, capsys):
    _, config, _, _ = run_job(tmp_path, healthy_clients([ALL_COLUMNS]))
    next_day = DAY + timedelta(days=1)
    capsys.readouterr()

    run_job(tmp_path, healthy_clients([ALL_COLUMNS], next_day), NOW + timedelta(days=1))

    assert "replace" not in capsys.readouterr().out
    for experiment in EXPERIMENTS:
        assert (day_folder(config, experiment) / f"{ALL_COLUMNS}.parquet").exists()
        assert (day_folder(config, experiment, next_day) / f"{ALL_COLUMNS}.parquet").exists()


@pytest.mark.parametrize("clock, late", [("11:59", False), ("12:00", True), ("23:30", True)])
def test_only_a_run_after_the_gate_closure_says_so(tmp_path, capsys, clock, late):
    now = pd.Timestamp(f"2026-12-21 {clock}", tz=MARKET_TZ)

    _, config, _, model = run_job(tmp_path, healthy_clients([ALL_COLUMNS]), now)

    out = capsys.readouterr().out
    lines = [line for line in out.splitlines() if "after the gate closure" in line]
    assert len(lines) == (1 if late else 0)
    assert all(line.endswith("No price of D is saved or handed to the model.") for line in lines)
    for experiment in EXPERIMENTS:
        assert status_rows(config, experiment)[ALL_COLUMNS]["after_gate_closure"] == str(late)
    # Before or after the gate closure, no price of D is handed to the model or saved.
    assert all(inputs.prices.index.max() < DAY_START for inputs in model.seen)
    saved = pd.read_parquet(live_folder(config) / RAW_FOLDER / PRICES / f"{ALL_COLUMNS}.parquet")
    assert saved.index.max() < DAY_START


def test_run_prints_the_day_the_window_one_line_per_zone_and_table_and_the_folder(tmp_path,
                                                                                  capsys):
    clients = healthy_clients()
    clients[NO_SOLAR] = FakeClient(without_price_day(marked_raw(), days_before(20)))

    _, config, _, _ = run_job(tmp_path, clients)

    out = capsys.readouterr().out
    lines = out.splitlines()
    assert "2026-12-22" in lines[0] and "2026-09-29" in lines[0]
    for experiment in EXPERIMENTS:
        assert f"{ALL_COLUMNS} {experiment}: forecast made, context of {CONTEXT_DAYS} days" in out
        assert f"{NO_SOLAR} {experiment}: forecast made, context of 19 days" in out
    for column in STATUS_COLUMNS:
        assert out.count(column) >= len(EXPERIMENTS), column
    assert str(live_folder(config)) in lines[-1]


@pytest.mark.parametrize("day, hours", [(date(2026, 3, 29), 23), (date(2026, 10, 25), 25)])
def test_a_clock_change_day_is_forecast_on_its_23_or_25_hours(tmp_path, day, hours):
    now = pd.Timestamp(day - timedelta(days=1), tz=MARKET_TZ) + timedelta(hours=10)

    code, config, stub, _ = run_job(tmp_path, healthy_clients([ALL_COLUMNS], day), now)

    _, day_start, day_end = window(day)
    assert code == 0
    for experiment, make_index in EXPERIMENTS.items():
        saved = pd.read_parquet(day_folder(config, experiment, day) / f"{ALL_COLUMNS}.parquet")
        assert len(saved) == hours * PER_DAY[experiment] // 24
        assert saved.index.equals(make_index(day_start, day_end))
        assert status_rows(config, experiment, day)[ALL_COLUMNS]["context_days"] == str(
            CONTEXT_DAYS)
    assert [call["prediction_length"] for call in stub.calls] == [hours, 4 * hours]


def test_run_without_a_model_builds_the_model_of_the_live_section(tmp_path, monkeypatch):
    built = []
    model, stub, _ = model_and_stub()

    def fake_build_model(config: dict, name: str):
        built.append(name)
        return model

    monkeypatch.setattr(update, "build_model", fake_build_model)
    config = live_config(tmp_path, [ALL_COLUMNS])

    code = run(config, NOW, ZonesClient(healthy_clients([ALL_COLUMNS])))

    assert code == 0
    assert built == [NAME]
    assert len(stub.calls) == len(EXPERIMENTS)


# --- main ---


def patched_main(monkeypatch, tmp_path: Path, client: ZonesClient) -> dict:
    """Point main at a config under tmp_path, a fake token and a fake client."""
    config = live_config(tmp_path, [ALL_COLUMNS])
    monkeypatch.setattr(update, "load_config", lambda: config)
    monkeypatch.setattr(update, "load_token", lambda: FAKE_TOKEN)
    monkeypatch.setattr(update, "EntsoePandasClient", lambda api_key, timeout: client)
    return config


def test_main_ends_a_failed_request_with_one_line_without_token_or_url(tmp_path, monkeypatch,
                                                                       capsys):
    client = ZonesClient({ALL_COLUMNS: FakeClient(marked_raw(), fail=PRICES)})
    config = patched_main(monkeypatch, tmp_path, client)

    with pytest.raises(SystemExit) as error:
        update.main()

    line = error.value.code
    printed = capsys.readouterr()
    assert isinstance(line, str) and line.startswith("ENTSO-E call failed: HTTPError, HTTP "
                                                     "status 401.")
    for text in (line, printed.out, printed.err):
        assert FAKE_TOKEN not in text
        assert "http" not in text
        assert "Traceback" not in text
    assert "\n" not in line
    assert not (live_folder(config) / FORECASTS_FOLDER).exists()
    assert_frozen_folders_untouched(config)


def test_main_ends_with_the_text_of_the_missing_token_error(tmp_path, monkeypatch, capsys):
    patched_main(monkeypatch, tmp_path, ZonesClient({}))
    text = "ENTSOE_API_TOKEN is not set. Set the environment variable."

    def no_token() -> str:
        raise MissingTokenError(text)

    monkeypatch.setattr(update, "load_token", no_token)

    with pytest.raises(SystemExit) as error:
        update.main()

    assert error.value.code == text
    assert capsys.readouterr().out == ""
    assert files_under(tmp_path) == []


@pytest.mark.parametrize("code", [0, 1])
def test_main_hands_run_the_time_of_now_in_market_time_and_ends_with_its_code(
        tmp_path, monkeypatch, code):
    client = ZonesClient({})
    config = patched_main(monkeypatch, tmp_path, client)
    calls = []

    def fake_run(*arguments) -> int:
        calls.append(arguments)
        return code

    monkeypatch.setattr(update, "run", fake_run)
    before = pd.Timestamp.now(tz="UTC")

    with pytest.raises(SystemExit) as error:
        update.main()

    assert error.value.code == code
    (given_config, now, given_client), = calls
    assert given_config is config and given_client is client
    assert str(now.tz) == MARKET_TZ
    assert before <= now <= pd.Timestamp.now(tz="UTC")


# --- the module ---


def test_the_update_code_names_no_zone_and_no_time_zone():
    # The same check as the last test of tests/test_live_tables.py, on src/epf/live/update.py.
    names = [str(zone[key]) for zone in CONFIG["zones"] for key in ("key", "energy_charts")]
    names += [zone["weather_point"]["place"] for zone in CONFIG["zones"]]
    names.append(CONFIG["market"]["timezone"])

    text = (REPO_ROOT / "src" / "epf" / "live" / "update.py").read_text(encoding="utf-8")

    found = [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)]
    assert found == []


def test_only_main_reads_the_clock():
    text = (REPO_ROOT / "src" / "epf" / "live" / "update.py").read_text(encoding="utf-8")
    before_main, _, main_text = text.partition("def main()")

    assert "Timestamp.now" not in before_main
    assert main_text.count("Timestamp.now") == 1
