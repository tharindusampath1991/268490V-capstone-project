"""Tests for the cheapest market time units of a forecast day.

They use hand values on small series built here. No network and no file under data/.
Prices are in EUR/MWh with a UTC index. Europe/Berlin is used only to show that a unit
belongs to its delivery day and that two units share one local hour.
"""

import re

import numpy as np
import pandas as pd
import pytest

from epf.config import REPO_ROOT, load_config
from epf.dashboard.charts import _unit_step
from epf.dashboard.cheapest import DaySummary, cheapest_units, day_summary, units_for_hours

MARKET_TZ = "Europe/Berlin"


def series(values: list[float], start: str = "2026-07-01 00:00", freq: str = "1h") -> pd.Series:
    """A forecast with one value per market time unit from start, in UTC."""
    index = pd.date_range(start, periods=len(values), freq=freq, tz="UTC")
    return pd.Series(values, index=index, dtype=float)


def test_the_lowest_units_come_back_in_time_order():
    forecast = series([50, 20, 40, 10, 30, 60])

    picked = cheapest_units(forecast, 2)

    # 10 is lower than 20, but the unit of 20 is earlier and so stands first.
    assert picked.tolist() == [forecast.index[1], forecast.index[3]]
    assert str(picked.tz) == "UTC"


def test_a_tie_at_the_cut_goes_to_the_earlier_unit():
    forecast = series([30, 10, 20, 20, 40])

    picked = cheapest_units(forecast, 2)

    # The unit of 10 and the first 20. The second 20, at place 3, stays out.
    assert picked.tolist() == [forecast.index[1], forecast.index[2]]


def test_a_tie_among_many_units_goes_to_the_earliest_ones():
    # 96 quarter-hours that go 40, 20, 40, 20 and so on: 48 units tie at 20, at the odd
    # places. Three units are the first three of them. A sort that is not stable gave
    # the places 1, 3 and 7 here.
    forecast = series([40.0, 20.0] * 48, freq="15min")

    picked = cheapest_units(forecast, 3)

    assert picked.tolist() == [forecast.index[1], forecast.index[3], forecast.index[5]]


def test_negative_prices_are_the_lowest():
    forecast = series([5, -20, 0, -3])

    picked = cheapest_units(forecast, 2)

    assert picked.tolist() == [forecast.index[1], forecast.index[3]]


def test_an_empty_value_is_never_picked():
    forecast = series([np.nan, 10, np.nan, 5, 7])

    assert cheapest_units(forecast, 2).tolist() == [forecast.index[3], forecast.index[4]]
    # Four units are asked for and three have a value.
    assert cheapest_units(forecast, 4).tolist() == [forecast.index[1], forecast.index[3],
                                                    forecast.index[4]]


def test_a_day_of_23_hours_gives_distinct_units_of_that_day():
    # 2026-03-29 in Berlin starts at 2026-03-28 23:00 UTC and has no hour 02:00.
    forecast = series([50.0] * 23, start="2026-03-28 23:00")
    before_the_change = pd.Timestamp("2026-03-29 00:00", tz="UTC")
    after_the_change = pd.Timestamp("2026-03-29 01:00", tz="UTC")
    last_hour = pd.Timestamp("2026-03-29 21:00", tz="UTC")
    forecast[before_the_change] = 10.0
    forecast[after_the_change] = 5.0
    forecast[last_hour] = 8.0

    picked = cheapest_units(forecast, 3)

    assert picked.tolist() == [before_the_change, after_the_change, last_hour]
    assert picked.is_unique
    local = picked.tz_convert(MARKET_TZ)
    assert [str(day) for day in local.date] == ["2026-03-29"] * 3
    assert local.hour.tolist() == [1, 3, 23]


def test_a_day_of_25_hours_tells_the_two_hours_at_two_apart():
    # 2026-10-25 in Berlin starts at 2026-10-24 22:00 UTC. 00:00 UTC and 01:00 UTC are
    # both 02:00 in Berlin, the first in summer time and the second in winter time.
    forecast = series([50.0] * 25, start="2026-10-24 22:00")
    first_two = pd.Timestamp("2026-10-25 00:00", tz="UTC")
    second_two = pd.Timestamp("2026-10-25 01:00", tz="UTC")
    forecast[first_two] = 10.0
    forecast[second_two] = 12.0

    picked = cheapest_units(forecast, 2)

    assert picked.tolist() == [first_two, second_two]
    local = picked.tz_convert(MARKET_TZ)
    assert local.hour.tolist() == [2, 2]
    assert [str(day) for day in local.date] == ["2026-10-25"] * 2


def test_an_hour_is_four_units_on_the_15_minute_table_and_one_on_the_hourly():
    quarter_hours = _unit_step(series([float(value) for value in range(96)], freq="15min").index)
    hours = _unit_step(series([float(value) for value in range(24)]).index)

    assert units_for_hours(quarter_hours, 1) == 4
    assert units_for_hours(quarter_hours, 3) == 12
    assert units_for_hours(hours, 1) == 1
    assert units_for_hours(hours, 3) == 3


@pytest.mark.parametrize("periods, freq, units", [(24, "1h", 4), (96, "15min", 16)],
                         ids=["hourly", "15-minute"])
def test_a_missing_second_row_does_not_change_the_units_of_an_hour(periods, freq, units):
    index = series([50.0] * periods, freq=freq).index.delete(1)

    # The gap between the first two rows is two units, and the smallest gap is one.
    assert units_for_hours(_unit_step(index), 4) == units


def test_one_hour_of_the_15_minute_table_is_four_quarter_hours():
    # The price falls through the day, so the last four quarter-hours are the lowest.
    forecast = series([float(96 - place) for place in range(96)], freq="15min")

    picked = cheapest_units(forecast, units_for_hours(_unit_step(forecast.index), 1))

    assert picked.tolist() == forecast.index[-4:].tolist()


def test_more_units_than_values_returns_all_of_them():
    forecast = series([50, 20, 40, 10, 30, 60])

    assert cheapest_units(forecast, 10).tolist() == forecast.index.tolist()


@pytest.mark.parametrize("units", [0, -1])
def test_fewer_than_one_unit_is_refused(units):
    with pytest.raises(ValueError, match="at least 1"):
        cheapest_units(series([50, 20, 40]), units)


@pytest.mark.parametrize("time_zone", [None, MARKET_TZ])
def test_an_index_that_is_not_utc_is_refused(time_zone):
    index = pd.date_range("2026-07-01", periods=3, freq="1h", tz=time_zone)

    with pytest.raises(ValueError, match="UTC"):
        cheapest_units(pd.Series([50.0, 20.0, 40.0], index=index), 2)


def test_the_summary_of_a_plain_day():
    forecast = series([50, 20, 40, 10, 60, 30])

    summary = day_summary(forecast)

    assert summary == DaySummary(cheapest_time=forecast.index[3], cheapest_price=10.0,
                                 most_expensive_time=forecast.index[4],
                                 most_expensive_price=60.0, mean=35.0)
    assert str(summary.cheapest_time.tz) == "UTC"
    assert str(summary.most_expensive_time.tz) == "UTC"


def test_the_summary_takes_the_earlier_unit_of_a_tie():
    forecast = series([30, 10, 50, 10, 50])

    summary = day_summary(forecast)

    assert summary.cheapest_time == forecast.index[1]
    assert summary.most_expensive_time == forecast.index[2]


def test_the_summary_leaves_out_an_empty_value():
    forecast = series([np.nan, 10, np.nan, 40, 25])

    summary = day_summary(forecast)

    assert (summary.cheapest_time, summary.cheapest_price) == (forecast.index[1], 10.0)
    assert (summary.most_expensive_time, summary.most_expensive_price) == (forecast.index[3], 40.0)
    # 75 over the three units with a value, not over all five.
    assert summary.mean == 25.0


def test_the_summary_of_a_day_of_25_hours_tells_the_two_hours_at_two_apart():
    # On 2026-10-25, 00:00 UTC and 01:00 UTC are both 02:00 in Berlin.
    forecast = series([50.0] * 25, start="2026-10-24 22:00")
    first_two = pd.Timestamp("2026-10-25 00:00", tz="UTC")
    second_two = pd.Timestamp("2026-10-25 01:00", tz="UTC")
    forecast[first_two] = 90.0
    forecast[second_two] = 35.0

    summary = day_summary(forecast)

    assert summary.cheapest_time == second_two
    assert summary.most_expensive_time == first_two
    # 23 hours at 50, one at 90 and one at 35 make 1275 over 25 hours.
    assert summary.mean == 51.0


def test_the_summary_keeps_the_sign_of_negative_prices():
    forecast = series([-5, -20, -2, -13])

    summary = day_summary(forecast)

    assert (summary.cheapest_time, summary.cheapest_price) == (forecast.index[1], -20.0)
    assert (summary.most_expensive_time, summary.most_expensive_price) == (forecast.index[2], -2.0)
    assert summary.mean == -10.0


@pytest.mark.parametrize("units", [0, 24])
def test_a_forecast_without_any_value_has_no_summary(units):
    assert day_summary(series([np.nan] * units)) is None


@pytest.mark.parametrize("time_zone", [None, MARKET_TZ])
def test_the_summary_refuses_an_index_that_is_not_utc(time_zone):
    index = pd.date_range("2026-07-01", periods=3, freq="1h", tz=time_zone)

    with pytest.raises(ValueError, match="UTC"):
        day_summary(pd.Series([50.0, 20.0, 40.0], index=index))


def test_the_cheapest_code_names_no_zone():
    # The same check as test_the_widening_code_names_no_zone of tests/test_widening.py,
    # on src/epf/dashboard/cheapest.py.
    config = load_config()
    names = [str(zone[key]) for zone in config["zones"] for key in ("key", "energy_charts")]
    names += [zone["weather_point"]["place"] for zone in config["zones"]]

    text = (REPO_ROOT / "src" / "epf" / "dashboard" / "cheapest.py").read_text(encoding="utf-8")

    found = [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)]
    assert found == []
