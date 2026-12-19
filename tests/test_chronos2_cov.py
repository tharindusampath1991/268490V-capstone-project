"""Tests for the Chronos-2 wrapper with covariates, run through the backtest loop.

A stub stands in for the loaded pipeline and keeps the dict it receives, so
these tests use no network, no model download and no torch. Each table value
is a running number per market time unit plus an offset per column, so a
value names its timestamp and its column. One test loads the cached weights
of the pinned revision. It skips itself when the Hugging Face cache lacks it.
"""

import re
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest
from huggingface_hub import constants as hub_constants
from huggingface_hub import try_to_load_from_cache

import epf.models.chronos2_cov as chronos2_cov
from epf.config import REPO_ROOT, load_config
from epf.data.market_time import delivery_days, hourly_index, quarter_hour_index
from epf.evaluation.backtest import build_model, run_days
from epf.evaluation.cutoff import Columns, WeatherRule, cut_columns, day_inputs
from epf.features.builder import FeatureSettings, calendar_features, feature_settings

MARKET_TZ = "Europe/Berlin"


def market_time(day: str | date) -> pd.Timestamp:
    """00:00 in market time on a day."""
    return pd.Timestamp(day, tz=MARKET_TZ)


def day_after(day: str, days: int = 1) -> date:
    """The calendar day some days after a day. A negative number goes back."""
    return date.fromisoformat(day) + timedelta(days=days)


def day_index(day: str, make_index=hourly_index) -> pd.DatetimeIndex:
    """The market time units of a delivery day, in UTC."""
    return make_index(market_time(day), market_time(day_after(day)))


STEPS = {hourly_index: timedelta(hours=1), quarter_hour_index: timedelta(minutes=15)}
OFFSET = {"price": 0.0, "load_forecast": 1e6, "wind_onshore_forecast": 2e6,
          "wind_offshore_forecast": 3e6, "solar_forecast": 4e6, "actual_load": 5e6}
COLUMNS = Columns(price="price",
                  day_ahead=("load_forecast", "wind_onshore_forecast", "wind_offshore_forecast",
                             "solar_forecast"),
                  delayed=("actual_load",))
RULE = WeatherRule(columns=("temperature_2m", "shortwave_radiation"), run_column="run",
                   run_hour_utc=0)
# forecast_lag_days is set on purpose: the wrapper must hand over no lag.
FEATURES = FeatureSettings(
    groups=("price", "calendar", "load_forecast", "wind_forecast", "solar_forecast",
            "actual_load", "weather"),
    price_lag_days=(1,), price_day_stats=("mean",),
    forecasts={"load_forecast": ("load_forecast",),
               "wind_forecast": ("wind_onshore_forecast", "wind_offshore_forecast"),
               "solar_forecast": ("solar_forecast",)},
    forecast_lag_days=(1, 7), delayed=("actual_load",), delayed_lag_days=(2,),
    weather=("temperature_2m", "shortwave_radiation"),
    weather_hour_before=("shortwave_radiation",))
SOURCE = {"model_id": "amazon/chronos-2", "revision": "abc123", "device": "cpu"}
ALL_GROUPS = ["calendar", "load_forecast", "wind_forecast", "solar_forecast", "actual_load",
              "weather"]
ENTRY = {"family": "chronos2_cov", "context_days": 7, "groups": ALL_GROUPS}


class StubPipeline:
    """Stands in for the loaded Chronos2Pipeline and keeps every call with the dict it got.

    The 0.5 quantile of step k is the last target value plus k, counted from 1.
    """

    model_context_length = 8192

    def __init__(self):
        self.calls: list[dict] = []

    def predict_quantiles(self, inputs, prediction_length, quantile_levels, context_length):
        self.calls.append({"inputs": inputs, "prediction_length": prediction_length,
                           "quantile_levels": quantile_levels, "context_length": context_length})
        median = inputs[0]["target"][-1] + np.arange(1, prediction_length + 1, dtype=np.float32)
        levels = np.array(quantile_levels, dtype=np.float32)
        quantiles = median[None, :, None] + 10 * (levels[None, None, :] - 0.5)
        return [quantiles], [median[None, :] + 100]


class Loader:
    """Stands in for the function that loads the pipeline and keeps its calls."""

    def __init__(self, pipeline: StubPipeline):
        self.pipeline = pipeline
        self.calls: list[tuple[dict, int]] = []

    def __call__(self, source: dict, seed: int) -> StubPipeline:
        self.calls.append((source, seed))
        return self.pipeline


def model_and_stub(entry: dict = ENTRY):
    """A model whose loader hands back a stub pipeline."""
    stub = StubPipeline()
    loader = Loader(stub)
    return (chronos2_cov.Chronos2CovModel("candidate", entry, SOURCE, FEATURES, 42, load=loader),
            stub, loader)


def pinned_weights_cached() -> bool:
    """True when the Hugging Face cache holds config.json of the pinned Chronos-2 revision."""
    section = load_config()["foundation_models"]["chronos2"]
    found = try_to_load_from_cache(section["model_id"], "config.json",
                                   revision=section["revision"])
    return isinstance(found, str)


@pytest.mark.skipif(not pinned_weights_cached(),
                    reason="the Hugging Face cache has no copy of the pinned Chronos-2 revision")
def test_real_weights_give_a_finite_forecast_with_the_three_kinds_of_empty_covariate(
        monkeypatch):
    # from_pretrained looks for an adapter file at the revision main, so the test runs offline.
    monkeypatch.setattr(hub_constants, "HF_HUB_OFFLINE", True)
    config = load_config()
    index = hourly_index(market_time("2026-04-01"), market_time("2026-07-03"))
    rng = np.random.default_rng(0)
    daily = np.sin(2 * np.pi * np.arange(len(index)) / 24)
    table = pd.DataFrame({
        "price": 80 + 30 * daily + rng.normal(0, 5, len(index)),
        "load_forecast": 50000 + 8000 * daily,
        "wind_onshore_forecast": 9000 + rng.normal(0, 1000, len(index)),
        "wind_offshore_forecast": 2000 + rng.normal(0, 300, len(index)),
        "actual_load": 50000 + 8000 * daily + rng.normal(0, 500, len(index)),
    }, index=index)
    # The table has no solar column. The wind forecast is empty for the last 7 days of the
    # context and all of D. Actual load is empty on D-1 because of the D-2 cut.
    table.loc[table.index >= market_time("2026-06-24"),
              ["wind_onshore_forecast", "wind_offshore_forecast"]] = np.nan
    entry = {"family": "chronos2_cov", "context_days": 84,
             "groups": ["calendar", "load_forecast", "wind_forecast", "solar_forecast",
                        "actual_load"]}
    model = chronos2_cov.Chronos2CovModel("real_weights", entry,
                                          config["foundation_models"]["chronos2"],
                                          feature_settings(config), config["seed"])
    inputs = day_inputs(table, market_time("2026-07-01"), market_time("2026-07-02"),
                        day_index("2026-07-01"), cut_columns(config))

    model.fit(inputs)
    sent = model.pipeline_input(inputs)
    forecast = model.predict(inputs)

    assert np.isnan(sent["past_covariates"]["solar_forecast"]).all()
    assert np.isnan(sent["past_covariates"]["wind_forecast"][-7 * 24:]).all()
    assert np.isnan(sent["future_covariates"]["wind_forecast"]).all()
    assert np.isnan(sent["past_covariates"]["actual_load"][-24:]).all()
    assert len(forecast) == 24
    assert np.isfinite(forecast.to_numpy()).all()


def test_the_groups_an_entry_may_name_are_calendar_the_forecasts_actual_load_and_weather():
    assert chronos2_cov.allowed_groups(FEATURES) == (
        "calendar", "load_forecast", "wind_forecast", "solar_forecast", "actual_load", "weather")


@pytest.mark.parametrize("entry, source, message", [
    ({"family": "chronos2_cov", "context_days": 7}, SOURCE, "'groups' is missing"),
    ({**ENTRY, "history_days": 826}, SOURCE, "'history_days' is unknown"),
    ({**ENTRY, "family": "chronos2"}, SOURCE, "family is 'chronos2'"),
    ({**ENTRY, "context_days": 0}, SOURCE, "context_days"),
    ({**ENTRY, "context_days": True}, SOURCE, "context_days"),
    ({**ENTRY, "groups": []}, SOURCE, "at least one group"),
    ({**ENTRY, "groups": ["calendar", "price"]}, SOURCE, "'price' is unknown"),
    ({**ENTRY, "groups": ["calendar", "weather", "calendar"]}, SOURCE, "'calendar' is repeated"),
    (ENTRY, {"model_id": "amazon/chronos-2", "device": "cpu"},
     "'revision' of foundation_models.chronos2 is missing"),
    (ENTRY, {**SOURCE, "max_horizon": 128}, "'max_horizon' of foundation_models.chronos2 is unknown"),
])
def test_a_wrong_entry_or_model_section_is_refused_when_the_model_is_built(entry, source,
                                                                          message):
    with pytest.raises(ValueError, match=message):
        chronos2_cov.Chronos2CovModel("candidate", entry, source, FEATURES, 42)


def test_every_problem_of_an_entry_is_named_in_one_line():
    entry = {"family": "chronos2", "context_days": 0, "groups": ["price"]}

    with pytest.raises(ValueError) as refused:
        chronos2_cov.check_cov_entry(entry, SOURCE, chronos2_cov.allowed_groups(FEATURES))

    message = str(refused.value)
    assert message.startswith("Entry of the family 'chronos2_cov': ")
    assert "family is 'chronos2'" in message and "context_days" in message
    assert "'price' is unknown" in message
    assert "\n" not in message


def test_building_the_model_loads_nothing_and_the_params_hold_the_entry_and_the_section():
    model, _, loader = model_and_stub()

    assert loader.calls == []
    assert model.name == "candidate"
    assert model.params == {**ENTRY, **SOURCE}
    assert model.features == FEATURES
    assert model.seed == 42


def test_the_covariate_code_names_no_zone():
    config = load_config()
    names = [str(zone[key]) for zone in config["zones"] for key in ("key", "energy_charts")]
    names += [zone["weather_point"]["place"] for zone in config["zones"]]

    text = (REPO_ROOT / "src" / "epf" / "models" / "chronos2_cov.py").read_text(encoding="utf-8")

    assert [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)] == []


def weekday_of_each_date(index: pd.DatetimeIndex, weekday: np.ndarray) -> dict[date, set[float]]:
    """The weekday values of the market time units of each market-time date."""
    dates = index.tz_convert(MARKET_TZ).date
    return {day: set(weekday[dates == day]) for day in sorted(set(dates))}


@pytest.mark.parametrize("make_index", [hourly_index, quarter_hour_index])
def test_weekday_counts_from_monday_as_0_by_the_date_in_market_time(make_index):
    index = make_index(market_time("2026-06-24"), market_time("2026-07-02"))

    calendar = chronos2_cov.calendar_covariates(index, MARKET_TZ, frozenset())

    assert weekday_of_each_date(index, calendar["weekday"]) == {
        date(2026, 6, 24): {2.0}, date(2026, 6, 25): {3.0}, date(2026, 6, 26): {4.0},
        date(2026, 6, 27): {5.0}, date(2026, 6, 28): {6.0}, date(2026, 6, 29): {0.0},
        date(2026, 6, 30): {1.0}, date(2026, 7, 1): {2.0}}


# On the 15-minute grid 00:00 in market time is 22:00 UTC of the day before, so a weekday
# taken from the UTC date would be wrong on the first eight quarter-hours of each date.
@pytest.mark.parametrize("holidays, changed", [
    (frozenset({date(2026, 7, 1)}), {date(2026, 7, 1)}),                 # a Wednesday
    (frozenset({date(2026, 6, 27)}), {date(2026, 6, 27)}),               # a Saturday
    (frozenset({date(2026, 6, 28), date(2026, 12, 25)}), set()),         # a Sunday, a later date
])
def test_a_holiday_counts_as_a_sunday_on_its_own_date_only(holidays, changed):
    index = quarter_hour_index(market_time("2026-06-24"), market_time("2026-07-02"))

    plain = weekday_of_each_date(
        index, chronos2_cov.calendar_covariates(index, MARKET_TZ, frozenset())["weekday"])
    marked = weekday_of_each_date(
        index, chronos2_cov.calendar_covariates(index, MARKET_TZ, holidays)["weekday"])

    assert {day for day in plain if marked[day] != plain[day]} == changed
    assert all(marked[day] == {6.0} for day in changed)


@pytest.mark.parametrize("make_index, names", [
    (hourly_index, ["hour", "weekday"]), (quarter_hour_index, ["hour", "quarter_hour", "weekday"])])
def test_the_calendar_names_come_in_this_order_and_hold_floats(make_index, names):
    index = day_index("2026-07-01", make_index)

    calendar = chronos2_cov.calendar_covariates(index, MARKET_TZ, frozenset())

    assert list(calendar) == names
    assert all(values.dtype == np.float64 and len(values) == len(index)
               for values in calendar.values())


CLOCK_DAYS = ["2026-07-01", "2026-03-29", "2026-03-30", "2026-10-25", "2026-10-26"]


def cov_table(first_day: str, end_day: str, make_index=hourly_index,
              without: tuple[str, ...] = ()) -> pd.DataFrame:
    """A table from first_day up to the start of end_day: 0, 1, 2, ... plus the column offset."""
    index = make_index(market_time(first_day), market_time(end_day))
    numbers = np.arange(len(index), dtype=float)
    return pd.DataFrame({column: numbers + offset for column, offset in OFFSET.items()
                         if column not in without}, index=index)


def cov_weather(first_day: str, end_day: str) -> pd.DataFrame:
    """Hourly weather. The hours of each delivery day come from the 00:00 UTC run of the day before."""
    index = hourly_index(market_time(first_day), market_time(end_day))
    numbers = np.arange(len(index), dtype=float)
    delivery_day = index.tz_convert(MARKET_TZ).normalize().tz_localize(None)
    return pd.DataFrame({"temperature_2m": numbers + 6e6, "shortwave_radiation": numbers + 7e6,
                         "run": (delivery_day - timedelta(days=1)).tz_localize("UTC")},
                        index=index)


def scored_day(table: pd.DataFrame, day: str, make_index=hourly_index,
               weather: pd.DataFrame | None = None, holidays: frozenset[date] = frozenset(),
               entry: dict = ENTRY) -> tuple[dict, pd.Series]:
    """Run one delivery day through the backtest loop. Return the dict the stub got and the forecast."""
    model, stub, _ = model_and_stub(entry)
    rule = None if weather is None else RULE
    scored, _ = run_days(table, [(market_time(day), market_time(day_after(day)))], make_index,
                         model, COLUMNS, 7, None, weather, rule, holidays)
    return stub.calls[0]["inputs"][0], scored["forecast"]


def context_index(table: pd.DataFrame, day: str, steps: int) -> pd.DatetimeIndex:
    """The last steps market time units of a table before 00:00 market time on a day."""
    return table.index[table.index < market_time(day)][-steps:]


def test_the_pipeline_receives_one_dict_and_the_forecast_is_its_half_quantile():
    model, stub, _ = model_and_stub()
    table = cov_table("2026-06-01", "2026-07-03")

    scored, _ = run_days(table, [(market_time("2026-07-01"), market_time("2026-07-02"))],
                         hourly_index, model, COLUMNS, 7)

    call = stub.calls[0]
    assert len(call["inputs"]) == 1
    assert list(call["inputs"][0]) == ["target", "past_covariates", "future_covariates"]
    assert call["prediction_length"] == 24
    assert call["quantile_levels"] == [0.5]
    assert call["context_length"] == 168
    # 30 days of history are the hours 0 to 719. The context of 7 days is the last 168.
    assert call["inputs"][0]["target"].tolist() == list(range(552, 720))
    assert scored["forecast"].tolist() == list(range(720, 744))


@pytest.mark.parametrize("make_index, calendar", [
    (hourly_index, ["hour", "weekday"]), (quarter_hour_index, ["hour", "quarter_hour", "weekday"])])
def test_the_keys_follow_the_groups_and_actual_load_has_no_future_key(make_index, calendar):
    sent, _ = scored_day(cov_table("2026-06-20", "2026-07-03", make_index), "2026-07-01",
                         make_index, cov_weather("2026-06-20", "2026-07-03"))

    past = [*calendar, "load_forecast", "wind_forecast", "solar_forecast", "actual_load",
            "temperature_2m", "shortwave_radiation"]
    assert list(sent["past_covariates"]) == past
    assert list(sent["future_covariates"]) == [name for name in past if name != "actual_load"]


@pytest.mark.parametrize("group, past, future", [
    ("calendar", ["hour", "weekday"], ["hour", "weekday"]),
    ("load_forecast", ["load_forecast"], ["load_forecast"]),
    ("wind_forecast", ["wind_forecast"], ["wind_forecast"]),
    ("solar_forecast", ["solar_forecast"], ["solar_forecast"]),
    ("actual_load", ["actual_load"], []),
    ("weather", ["temperature_2m", "shortwave_radiation"], ["temperature_2m", "shortwave_radiation"]),
])
def test_each_group_gives_its_own_keys_only(group, past, future):
    sent, _ = scored_day(cov_table("2026-06-20", "2026-07-03"), "2026-07-01",
                         weather=cov_weather("2026-06-20", "2026-07-03"),
                         entry={**ENTRY, "groups": [group]})

    assert list(sent["past_covariates"]) == past
    assert list(sent["future_covariates"]) == future


def test_a_zone_without_a_solar_column_gets_the_same_keys_and_an_all_empty_solar_covariate():
    weather = cov_weather("2026-06-20", "2026-07-03")
    with_solar, _ = scored_day(cov_table("2026-06-20", "2026-07-03"), "2026-07-01",
                               weather=weather)
    without, _ = scored_day(cov_table("2026-06-20", "2026-07-03", without=("solar_forecast",)),
                            "2026-07-01", weather=weather)

    assert list(without["past_covariates"]) == list(with_solar["past_covariates"])
    assert list(without["future_covariates"]) == list(with_solar["future_covariates"])
    assert len(without["past_covariates"]["solar_forecast"]) == 168
    assert np.isnan(without["past_covariates"]["solar_forecast"]).all()
    assert np.isnan(without["future_covariates"]["solar_forecast"]).all()


@pytest.mark.parametrize("make_index, per_day", [(hourly_index, 24), (quarter_hour_index, 96)])
@pytest.mark.parametrize("day", CLOCK_DAYS)
def test_past_arrays_have_the_length_of_the_target_and_future_arrays_that_of_the_day(
        day, make_index, per_day):
    first, end = str(day_after(day, -10)), str(day_after(day, 2))

    sent, forecast = scored_day(cov_table(first, end, make_index), day, make_index,
                                cov_weather(first, end))

    units = len(day_index(day, make_index))
    assert len(sent["target"]) == 7 * per_day
    assert {len(values) for values in sent["past_covariates"].values()} == {7 * per_day}
    assert {len(values) for values in sent["future_covariates"].values()} == {units}
    assert len(forecast) == units


# 2026-10-25 has 25 hours: the local hour 02:00 comes twice and must keep two values.
@pytest.mark.parametrize("make_index", [hourly_index, quarter_hour_index])
@pytest.mark.parametrize("day", ["2026-10-25", "2026-10-26"])
def test_a_day_ahead_covariate_keeps_the_value_of_each_unit_across_the_25_hour_day(day,
                                                                                  make_index):
    table = cov_table(str(day_after(day, -10)), str(day_after(day, 2)), make_index)

    sent, _ = scored_day(table, day, make_index)

    past_index = context_index(table, day, len(sent["target"]))
    target_index = day_index(day, make_index)
    wind = table["wind_onshore_forecast"] + table["wind_offshore_forecast"]
    np.testing.assert_array_equal(sent["target"], table.loc[past_index, "price"])
    np.testing.assert_array_equal(sent["past_covariates"]["load_forecast"],
                                  table.loc[past_index, "load_forecast"])
    np.testing.assert_array_equal(sent["future_covariates"]["load_forecast"],
                                  table.loc[target_index, "load_forecast"])
    np.testing.assert_array_equal(sent["future_covariates"]["wind_forecast"], wind[target_index])


@pytest.mark.parametrize("make_index", [hourly_index, quarter_hour_index])
@pytest.mark.parametrize("day", CLOCK_DAYS)
def test_actual_load_ends_with_the_last_unit_of_d_minus_2(day, make_index):
    table = cov_table(str(day_after(day, -10)), str(day_after(day, 2)), make_index)

    sent, _ = scored_day(table, day, make_index)

    past = sent["past_covariates"]["actual_load"]
    day_before = ((table.index >= market_time(day_after(day, -1)))
                  & (table.index < market_time(day)))
    units_of_day_before = int(day_before.sum())
    last_of_d2 = market_time(day_after(day, -1)) - STEPS[make_index]
    assert np.isnan(past[-units_of_day_before:]).all()
    assert past[-units_of_day_before - 1] == table.loc[last_of_d2, "actual_load"]
    assert not np.isnan(past[:-units_of_day_before]).any()
    assert "actual_load" not in sent["future_covariates"]


@pytest.mark.parametrize("make_index", [hourly_index, quarter_hour_index])
@pytest.mark.parametrize("day", CLOCK_DAYS)
def test_a_day_ahead_covariate_ends_with_the_last_unit_of_the_delivery_day(day, make_index):
    table = cov_table(str(day_after(day, -10)), str(day_after(day, 2)), make_index)

    sent, _ = scored_day(table, day, make_index)

    step = STEPS[make_index]
    last_of_d1, last_of_d = market_time(day) - step, market_time(day_after(day)) - step
    for name, columns in FEATURES.forecasts.items():
        total = table[list(columns)].sum(axis=1)
        assert sent["past_covariates"][name][-1] == total[last_of_d1], name
        assert sent["future_covariates"][name][-1] == total[last_of_d], name
    assert sent["target"][-1] == table.loc[last_of_d1, "price"]


@pytest.mark.parametrize("make_index", [hourly_index, quarter_hour_index])
def test_weather_of_the_day_comes_only_from_the_run_of_00_utc_on_the_day_before(make_index):
    table = cov_table("2026-06-20", "2026-07-03", make_index)
    weather = cov_weather("2026-06-20", "2026-07-03")
    later = weather.copy()
    later.loc[later.index >= market_time("2026-07-01"), "run"] = pd.Timestamp("2026-06-30 01:00",
                                                                               tz="UTC")

    sent, _ = scored_day(table, "2026-07-01", make_index, weather)
    cut, _ = scored_day(table, "2026-07-01", make_index, later)

    hours = day_index("2026-07-01", make_index).floor("h")
    np.testing.assert_array_equal(sent["future_covariates"]["temperature_2m"],
                                  weather.loc[hours, "temperature_2m"])
    # Radiation is the mean of the hour before its stamp, so the last hour of D has none.
    assert np.isnan(sent["future_covariates"]["shortwave_radiation"][-1])
    assert np.isnan(cut["future_covariates"]["temperature_2m"]).all()
    assert np.isnan(cut["future_covariates"]["shortwave_radiation"]).all()
    np.testing.assert_array_equal(cut["past_covariates"]["temperature_2m"],
                                  sent["past_covariates"]["temperature_2m"])


@pytest.mark.parametrize("make_index", [hourly_index, quarter_hour_index])
@pytest.mark.parametrize("day", ["2026-07-01", "2026-03-29", "2026-10-25"])
def test_hour_and_quarter_hour_of_the_day_equal_the_lightgbm_calendar_features(day, make_index):
    table = cov_table(str(day_after(day, -10)), str(day_after(day, 2)), make_index)

    sent, _ = scored_day(table, day, make_index)

    inputs = day_inputs(table, market_time(day), market_time(day_after(day)),
                        day_index(day, make_index), COLUMNS)
    expected = calendar_features(inputs, frozenset())
    names = ["hour", "quarter_hour"] if make_index is quarter_hour_index else ["hour"]
    for name in names:
        np.testing.assert_array_equal(sent["future_covariates"][name], expected[name])
    assert (sent["future_covariates"]["weekday"] == date.fromisoformat(day).weekday()).all()


def test_the_holidays_of_the_inputs_reach_the_weekday_covariate():
    table = cov_table("2026-06-20", "2026-07-03", quarter_hour_index)
    holidays = frozenset({date(2026, 6, 27), date(2026, 7, 1)})   # a Saturday in the context, and D

    sent, _ = scored_day(table, "2026-07-01", quarter_hour_index, holidays=holidays)

    past_index = context_index(table, "2026-07-01", len(sent["target"]))
    by_date = weekday_of_each_date(past_index, sent["past_covariates"]["weekday"])
    assert by_date[date(2026, 6, 27)] == {6.0}
    assert by_date[date(2026, 6, 26)] == {4.0}
    assert (sent["future_covariates"]["weekday"] == 6).all()


# One zone of the test days has no wind and no solar forecast for 7 days. Here the load
# forecast of D is empty too, so D has no day-ahead forecast at all.
@pytest.mark.parametrize("make_index", [hourly_index, quarter_hour_index])
def test_a_day_without_any_day_ahead_forecast_is_not_refused_and_hands_empty_future_arrays(
        make_index):
    table = cov_table("2026-06-20", "2026-07-03", make_index)
    week = (table.index >= market_time("2026-06-25")) & (table.index < market_time("2026-07-02"))
    table.loc[week, ["wind_onshore_forecast", "wind_offshore_forecast", "solar_forecast"]] = np.nan
    table.loc[table.index >= market_time("2026-07-01"), "load_forecast"] = np.nan

    sent, forecast = scored_day(table, "2026-07-01", make_index)

    for name in FEATURES.forecasts:
        assert np.isnan(sent["future_covariates"][name]).all(), name
    assert not np.isnan(sent["past_covariates"]["load_forecast"]).any()
    assert len(forecast) == len(day_index("2026-07-01", make_index))


def test_a_forecast_before_the_pipeline_is_loaded_is_refused():
    model, _, _ = model_and_stub()
    inputs = day_inputs(cov_table("2026-06-20", "2026-07-03"), market_time("2026-07-01"),
                        market_time("2026-07-02"), day_index("2026-07-01"), COLUMNS)

    with pytest.raises(ValueError, match="candidate.*not been loaded"):
        model.predict(inputs)


def test_a_context_above_the_limit_of_the_model_is_refused_before_the_call():
    model, stub, _ = model_and_stub()
    stub.model_context_length = 100

    with pytest.raises(ValueError, match="168.*100"):
        run_days(cov_table("2026-06-20", "2026-07-03"),
                 [(market_time("2026-07-01"), market_time("2026-07-02"))], hourly_index, model,
                 COLUMNS, 7)
    assert stub.calls == []


def test_an_empty_price_in_the_context_is_refused():
    table = cov_table("2026-06-20", "2026-07-03")
    table.loc[market_time("2026-06-30"), "price"] = np.nan

    with pytest.raises(ValueError, match="1 empty prices"):
        scored_day(table, "2026-07-01")


def test_the_pipeline_is_loaded_once_with_the_model_section_and_the_seed():
    model, stub, loader = model_and_stub()
    days = delivery_days(market_time("2026-07-01"), market_time("2026-07-10"))

    # 9 days: fit is called on the first and on the eighth day.
    run_days(cov_table("2026-06-20", "2026-07-12"), days, hourly_index, model, COLUMNS, 7)

    assert loader.calls == [(SOURCE, 42)]
    assert len(stub.calls) == 9


def noisy_after_the_cuts(table: pd.DataFrame, weather: pd.DataFrame,
                         day: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return copies in which every value that a forecast for day may not use is noise.

    The price from D, actual load from D-1, the day-ahead columns from D+1, and the
    weather from runs after 00:00 UTC on D-1 or from D+1.
    """
    rng = np.random.default_rng(7)
    table, weather = table.copy(), weather.copy()
    starts = {"price": market_time(day), "actual_load": market_time(day_after(day, -1))}
    starts.update({column: market_time(day_after(day)) for column in COLUMNS.day_ahead})
    for column, start in starts.items():
        rows = table.index >= start
        table.loc[rows, column] = rng.normal(0.0, 1000.0, int(rows.sum()))
    newer = ((weather["run"] > pd.Timestamp(day_after(day, -1), tz="UTC"))
             | (weather.index >= market_time(day_after(day))))
    for column in RULE.columns:
        weather.loc[newer, column] = rng.normal(0.0, 1000.0, int(newer.sum()))
    return table, weather


@pytest.mark.parametrize("make_index", [hourly_index, quarter_hour_index])
@pytest.mark.parametrize("day", ["2026-07-01", "2026-10-25", "2026-10-26", "2026-03-29"])
def test_changing_every_value_after_its_cut_leaves_every_array_unchanged(day, make_index):
    first, end = str(day_after(day, -10)), str(day_after(day, 3))
    table, weather = cov_table(first, end, make_index), cov_weather(first, end)
    noisy_table, noisy_weather = noisy_after_the_cuts(table, weather, day)
    holidays = frozenset({date.fromisoformat(day)})

    before, _ = scored_day(table, day, make_index, weather, holidays)
    after, _ = scored_day(noisy_table, day, make_index, noisy_weather, holidays)

    np.testing.assert_array_equal(after["target"], before["target"])
    for part in ("past_covariates", "future_covariates"):
        assert list(after[part]) == list(before[part])
        for name, values in before[part].items():
            assert np.isfinite(values).any(), name
            np.testing.assert_array_equal(after[part][name], values, err_msg=name)


def test_the_backtest_builds_the_family_from_its_entry_the_model_section_and_the_features():
    config = load_config()
    config["models"]["cov_7"] = ENTRY

    model = build_model(config, "cov_7")

    assert isinstance(model, chronos2_cov.Chronos2CovModel)
    assert model.name == "cov_7"
    assert model.params == {**ENTRY, **config["foundation_models"]["chronos2"]}
    assert model.features == feature_settings(config)
    assert model.seed == config["seed"]


@pytest.mark.parametrize("section", ["features", "open_meteo"])
def test_the_backtest_refuses_the_family_in_a_config_without_a_section(section):
    config = load_config()
    config["models"]["cov_7"] = ENTRY
    del config[section]

    with pytest.raises(ValueError, match=f"'cov_7'.*chronos2_cov.*'{section}'"):
        build_model(config, "cov_7")


class LevelStub:
    """Answers level l of step k with the last target value plus k plus 10 times (l - 0.5).

    It keeps every call, with the keyword options the wrapper hands over.
    """

    model_context_length = 8192

    def __init__(self):
        self.calls: list[dict] = []

    def predict_quantiles(self, inputs, prediction_length, quantile_levels, **options):
        self.calls.append({"inputs": inputs, "quantile_levels": list(quantile_levels), **options})
        median = (np.asarray(inputs[0]["target"])[-1]
                  + np.arange(1, prediction_length + 1, dtype=np.float32))
        levels = np.array(quantile_levels, dtype=np.float32)
        return [median[None, :, None] + 10 * (levels[None, None, :] - 0.5)], [median[None, :]]


def test_the_half_level_of_predict_quantiles_is_the_forecast_of_predict_with_covariates():
    stub = LevelStub()
    model = chronos2_cov.Chronos2CovModel("candidate", ENTRY, SOURCE, FEATURES, 42,
                                          load=lambda source, seed: stub)
    table, weather = cov_table("2026-06-01", "2026-07-03"), cov_weather("2026-06-01", "2026-07-03")
    day_start, day_end = market_time("2026-07-01"), market_time("2026-07-02")
    inputs = day_inputs(table, day_start, day_end, hourly_index(day_start, day_end), COLUMNS,
                        None, weather, RULE, frozenset({date(2026, 7, 1)}))
    model.fit(inputs)

    point = model.predict(inputs)
    frame = model.predict_quantiles(inputs, (0.05, 0.25, 0.5, 0.75, 0.95))

    assert list(frame.columns) == [0.05, 0.25, 0.5, 0.75, 0.95]
    assert frame.index.equals(inputs.target_index)
    assert stub.calls[-1]["quantile_levels"] == [0.05, 0.25, 0.5, 0.75, 0.95]
    np.testing.assert_array_equal(frame[0.5].to_numpy(), point.to_numpy())
    # The same dict reaches the pipeline. assert_array_equal counts NaN as equal to NaN.
    first, second = stub.calls[-2]["inputs"][0], stub.calls[-1]["inputs"][0]
    np.testing.assert_array_equal(first["target"], second["target"])
    for key in ("past_covariates", "future_covariates"):
        assert list(first[key]) == list(second[key])
        for name in first[key]:
            np.testing.assert_array_equal(first[key][name], second[key][name])
