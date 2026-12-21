"""Tests for the time functions of the daily update job.

Every value is built by hand. No network, no file under data/. Times are in market
time, Europe/Berlin, or in UTC where a test says so. Prices are in EUR/MWh on a UTC index.
"""

import re
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from epf.config import REPO_ROOT, load_config
from epf.data.market_time import hourly_index, quarter_hour_index
from epf.live.window import (
    after_gate_closure,
    context_start,
    day_bounds,
    delivery_day,
    whole_days,
    window_start,
)

MARKET_TZ = "Europe/Berlin"
GATE_HOUR = 12


def market_time(text: str) -> pd.Timestamp:
    """A timestamp in market time. A date alone means 00:00 on that day."""
    return pd.Timestamp(text, tz=MARKET_TZ)


def utc(text: str) -> pd.Timestamp:
    """A timestamp in UTC."""
    return pd.Timestamp(text, tz="UTC")


def hourly_prices(first: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    """A price of 50.0 on every hour in [first, end), on a UTC index."""
    return pd.Series(50.0, index=hourly_index(first, end))


# --- delivery_day ---


@pytest.mark.parametrize("now, expected", [
    (pd.Timestamp("2026-12-21 23:59", tz=MARKET_TZ), date(2026, 12, 22)),
    (pd.Timestamp("2026-12-22 00:00", tz=MARKET_TZ), date(2026, 12, 23)),
    # 23:30 UTC on 21 Dec is 00:30 on 22 Dec in market time.
    (pd.Timestamp("2026-12-21 23:30", tz="UTC"), date(2026, 12, 23)),
])
def test_delivery_day_is_tomorrow_by_the_market_clock(now, expected):
    assert delivery_day(now, MARKET_TZ) == expected


def test_delivery_day_refuses_a_time_without_a_time_zone():
    with pytest.raises(ValueError, match="time zone"):
        delivery_day(pd.Timestamp("2026-12-21 23:59"), MARKET_TZ)


# --- day_bounds ---


@pytest.mark.parametrize("day, hours", [
    (date(2026, 3, 29), 23),     # clocks go forward
    (date(2026, 10, 25), 25),    # clocks go back
    (date(2026, 12, 22), 24),    # ordinary day
])
def test_day_bounds_are_23_24_or_25_hours_apart(day, hours):
    day_start, day_end = day_bounds(day, MARKET_TZ)

    assert day_end - day_start == timedelta(hours=hours)


def test_day_bounds_are_midnight_in_market_time_on_d_and_on_the_next_day():
    day_start, day_end = day_bounds(date(2026, 3, 29), MARKET_TZ)

    assert day_start == market_time("2026-03-29")
    assert day_end == market_time("2026-03-30")
    assert str(day_start.tz) == MARKET_TZ
    assert str(day_end.tz) == MARKET_TZ
    # Winter time is UTC+1 before the change and summer time is UTC+2 after it.
    assert day_start == utc("2026-03-28 23:00")
    assert day_end == utc("2026-03-29 22:00")


# --- window_start ---


@pytest.mark.parametrize("day, context_days, expected_utc", [
    # 2026-09-29 00:00 in summer time. This window crosses the clock change of 25 Oct.
    (date(2026, 12, 22), 84, "2026-09-28 22:00"),
    # 2026-10-18 00:00 in summer time, also across the clock change of 25 Oct.
    (date(2026, 11, 1), 14, "2026-10-17 22:00"),
    # 2026-12-22 00:00 in winter time, across New Year.
    (date(2027, 1, 5), 14, "2026-12-21 23:00"),
    # 2026-10-13 00:00 in summer time, across the clock change and New Year.
    (date(2027, 1, 5), 84, "2026-10-12 22:00"),
])
def test_window_start_is_midnight_in_market_time(day, context_days, expected_utc):
    start = window_start(day, context_days, MARKET_TZ)

    assert start == utc(expected_utc)
    assert str(start.tz) == MARKET_TZ
    assert (start.hour, start.minute) == (0, 0)


def test_window_start_of_84_days_before_22_december_is_29_september():
    start = window_start(date(2026, 12, 22), 84, MARKET_TZ)

    assert start == market_time("2026-09-29")
    assert start.date() == date(2026, 9, 29)


def test_a_window_across_the_clock_change_is_one_hour_longer():
    day_start, _ = day_bounds(date(2026, 11, 1), MARKET_TZ)

    start = window_start(date(2026, 11, 1), 14, MARKET_TZ)

    assert day_start - start == timedelta(hours=14 * 24 + 1)


# --- context_start ---


def test_context_start_is_the_first_moment_when_no_price_is_empty():
    first, day_start = market_time("2026-12-08"), market_time("2026-12-22")
    prices = hourly_prices(first, day_start)

    assert context_start(prices, first, day_start) == first


def test_context_start_follows_one_empty_hour_in_the_middle():
    first, day_start = market_time("2026-12-08"), market_time("2026-12-22")
    prices = hourly_prices(first, day_start)
    prices[utc("2026-12-14 09:00")] = np.nan

    start = context_start(prices, first, day_start)

    assert start == market_time("2026-12-15")
    assert str(start.tz) == MARKET_TZ


def test_context_start_follows_the_newer_of_two_gaps():
    first, day_start = market_time("2026-12-08"), market_time("2026-12-22")
    prices = hourly_prices(first, day_start)
    prices[utc("2026-12-10 03:00")] = np.nan
    prices[utc("2026-12-16 17:00")] = np.nan

    assert context_start(prices, first, day_start) == market_time("2026-12-17")


def test_a_gap_in_the_last_hour_before_d_leaves_no_whole_day():
    first, day_start = market_time("2026-12-08"), market_time("2026-12-22")
    prices = hourly_prices(first, day_start)
    # 23:00 on 21 Dec in market time, the last hour of D-1.
    prices[utc("2026-12-21 22:00")] = np.nan

    start = context_start(prices, first, day_start)

    assert start == day_start
    assert whole_days(start, day_start) == 0


def test_a_missing_row_counts_as_an_empty_price():
    first, day_start = market_time("2026-12-08"), market_time("2026-12-22")
    prices = hourly_prices(first, day_start).drop(utc("2026-12-14 09:00"))

    assert context_start(prices, first, day_start) == market_time("2026-12-15")


def test_a_missing_first_row_and_a_missing_last_row_count_as_empty_prices():
    first, day_start = market_time("2026-12-08"), market_time("2026-12-22")
    whole = hourly_prices(first, day_start)

    without_first = whole.drop(utc("2026-12-07 23:00"))
    without_last = whole.drop(utc("2026-12-21 22:00"))

    assert context_start(without_first, first, day_start) == market_time("2026-12-09")
    assert context_start(without_last, first, day_start) == day_start


def test_the_day_of_a_gap_is_read_in_market_time_and_not_in_utc():
    first, day_start = market_time("2026-12-08"), market_time("2026-12-22")
    prices = hourly_prices(first, day_start)
    # 00:00 on 10 Dec in market time is still 9 Dec in UTC.
    prices[utc("2026-12-09 23:00")] = np.nan

    assert context_start(prices, first, day_start) == market_time("2026-12-11")


def test_empty_prices_outside_the_window_do_not_count():
    first, day_start = market_time("2026-12-08"), market_time("2026-12-22")
    # The live table also holds the day before the window and D itself, without a price on D.
    prices = hourly_prices(market_time("2026-12-07"), market_time("2026-12-23"))
    prices[prices.index >= day_start] = np.nan
    prices[utc("2026-12-07 12:00")] = np.nan

    assert context_start(prices, first, day_start) == first


def test_context_start_on_the_quarter_hour_grid():
    first, day_start = market_time("2026-12-08"), market_time("2026-12-22")
    whole = pd.Series(50.0, index=quarter_hour_index(first, day_start))
    with_empty = whole.copy()
    with_empty[utc("2026-12-14 09:15")] = np.nan
    with_missing = whole.drop(utc("2026-12-14 09:15"))

    assert context_start(whole, first, day_start) == first
    assert context_start(with_empty, first, day_start) == market_time("2026-12-15")
    assert context_start(with_missing, first, day_start) == market_time("2026-12-15")


def test_context_start_across_the_clock_change_of_25_october():
    first, day_start = market_time("2026-10-18"), market_time("2026-11-01")
    whole = hourly_prices(first, day_start)
    with_gap = whole.copy()
    # 01:00 UTC on 25 Oct is the second 02:00 of that day in market time.
    with_gap[utc("2026-10-25 01:00")] = np.nan

    start = context_start(with_gap, first, day_start)

    assert len(whole) == 14 * 24 + 1
    assert context_start(whole, first, day_start) == first
    assert start == market_time("2026-10-26")
    assert start == utc("2026-10-25 23:00")


@pytest.mark.parametrize("gap_day, days_left", [("2026-12-07", 14), ("2026-12-08", 13)])
def test_a_gap_leaves_14_or_13_whole_days_around_the_limit(gap_day, days_left):
    first, day_start = market_time("2026-09-29"), market_time("2026-12-22")
    prices = hourly_prices(first, day_start)
    prices[utc(f"{gap_day} 12:00")] = np.nan

    start = context_start(prices, first, day_start)

    assert whole_days(start, day_start) == days_left


def test_context_start_refuses_an_index_without_a_step():
    first, day_start = market_time("2026-12-08"), market_time("2026-12-22")
    one_row = pd.Series([50.0], index=pd.DatetimeIndex([utc("2026-12-10 09:00")]))

    with pytest.raises(ValueError, match="fewer than two rows"):
        context_start(one_row, first, day_start)


def test_context_start_refuses_an_index_that_is_not_utc():
    first, day_start = market_time("2026-12-08"), market_time("2026-12-22")
    prices = hourly_prices(first, day_start).tz_convert(MARKET_TZ)

    with pytest.raises(ValueError, match="UTC"):
        context_start(prices, first, day_start)


# --- whole_days ---


@pytest.mark.parametrize("start, day_start, expected", [
    # Across 29 March, a day of 23 hours: 14 calendar days are 335 hours.
    ("2026-03-22", "2026-04-05", 14),
    ("2026-03-23", "2026-04-05", 13),
    # Across 25 October, a day of 25 hours: 13 calendar days are 313 hours.
    ("2026-10-18", "2026-11-01", 14),
    ("2026-10-19", "2026-11-01", 13),
    ("2026-12-08", "2026-12-22", 14),
    ("2026-12-22", "2026-12-22", 0),
])
def test_whole_days_counts_calendar_days(start, day_start, expected):
    assert whole_days(market_time(start), market_time(day_start)) == expected


# --- after_gate_closure ---


@pytest.mark.parametrize("now, expected", [
    (pd.Timestamp("2026-12-21 11:59", tz=MARKET_TZ), False),
    (pd.Timestamp("2026-12-21 12:00", tz=MARKET_TZ), True),
    # Winter time is UTC+1: 10:59 UTC is 11:59 and 11:00 UTC is 12:00 in market time.
    (pd.Timestamp("2026-12-21 10:59", tz="UTC"), False),
    (pd.Timestamp("2026-12-21 11:00", tz="UTC"), True),
    # Summer time is UTC+2: 09:59 UTC is 11:59 and 10:00 UTC is 12:00 in market time.
    (pd.Timestamp("2026-07-01 09:59", tz="UTC"), False),
    (pd.Timestamp("2026-07-01 10:00", tz="UTC"), True),
])
def test_after_gate_closure_reads_the_hour_in_market_time(now, expected):
    assert after_gate_closure(now, GATE_HOUR, MARKET_TZ) is expected


def test_after_gate_closure_refuses_a_time_without_a_time_zone():
    with pytest.raises(ValueError, match="time zone"):
        after_gate_closure(pd.Timestamp("2026-12-21 12:00"), GATE_HOUR, MARKET_TZ)


# --- the module ---


def test_the_live_window_code_names_no_zone_and_no_time_zone():
    # The same check as test_the_widening_code_names_no_zone of tests/test_widening.py,
    # on src/epf/live/window.py, and the market time zone of the config on top.
    config = load_config()
    names = [str(zone[key]) for zone in config["zones"] for key in ("key", "energy_charts")]
    names += [zone["weather_point"]["place"] for zone in config["zones"]]
    names.append(config["market"]["timezone"])

    text = (REPO_ROOT / "src" / "epf" / "live" / "window.py").read_text(encoding="utf-8")

    found = [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)]
    assert found == []
