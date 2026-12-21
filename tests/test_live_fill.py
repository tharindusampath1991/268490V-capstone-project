"""Tests for the fill of an empty live price.

Every series is built by hand: a price is the number of its row, counted from
0 at the first row. A filled value therefore names the row that it was taken
from. No network and no file under data/. Moments are in market time,
Europe/Berlin, and every series has a UTC index. Prices are in EUR/MWh.
"""

import re
from datetime import timedelta

import numpy as np
import pandas as pd
import pytest

from epf.config import REPO_ROOT, load_config
from epf.data.market_time import hourly_index, quarter_hour_index
from epf.live.fill import fill_prices

MARKET_TZ = "Europe/Berlin"
LAG_DAYS = 7
MARK = 9999.0    # every price from 00:00 on D in a marked series
LIVE_MODULES = ["fill.py", "update.py", "tables.py"]


def market_time(text: str) -> pd.Timestamp:
    """A timestamp in market time. A date alone means 00:00 on that day."""
    return pd.Timestamp(text, tz=MARKET_TZ)


def utc(text: str) -> pd.Timestamp:
    """A timestamp in UTC."""
    return pd.Timestamp(text, tz="UTC")


def running_prices(first: str, end: str, make_index=hourly_index) -> pd.Series:
    """Prices 0, 1, 2, ... on every market time unit from 00:00 on first up to 00:00 on end."""
    index = make_index(market_time(first), market_time(end))
    return pd.Series(np.arange(len(index), dtype=float), index=index, name="price")


def day_units(day: str, make_index=hourly_index) -> pd.DatetimeIndex:
    """The market time units of one calendar day in market time, in UTC."""
    start = market_time(day)
    return make_index(start, pd.Timestamp(start.date() + timedelta(days=1), tz=MARKET_TZ))


def without(prices: pd.Series, times) -> pd.Series:
    """A copy of the prices with an empty price at some times."""
    emptied = prices.copy()
    emptied[times] = np.nan
    return emptied


def december(make_index=hourly_index) -> tuple[pd.Series, pd.Timestamp]:
    """The price column of a live table for D = 22 Dec 2026, from 1 Dec, and 00:00 on D.

    The rows of D have an empty price, as live_table leaves them. A day of
    December has 24 hours, so on the hourly table day k after 1 Dec holds the
    rows 24 k to 24 k + 23, and on the 15-minute table 96 k to 96 k + 95.
    """
    prices = running_prices("2026-12-01", "2026-12-23", make_index)
    return without(prices, day_units("2026-12-22", make_index)), market_time("2026-12-22")


# --- an empty day ---


@pytest.mark.parametrize("make_index, filled_from", [
    (hourly_index, list(range(168, 192))),            # 8 Dec is day 7: rows 168 to 191
    (quarter_hour_index, list(range(672, 768))),      # and rows 672 to 767
])
def test_an_empty_day_is_filled_unit_by_unit_from_the_same_time_7_days_before(make_index,
                                                                              filled_from):
    whole, day_start = december(make_index)
    gap = day_units("2026-12-15", make_index)
    prices = without(whole, gap)

    filled, times = fill_prices(prices, MARKET_TZ, LAG_DAYS, day_start)

    assert filled[gap].tolist() == filled_from
    assert times.equals(gap)
    # Every other price is as it was, and the rows of D are still empty.
    others = ~prices.index.isin(gap)
    pd.testing.assert_series_equal(filled[others], prices[others])
    assert filled[prices.index >= day_start].isna().all()
    assert int(filled.isna().sum()) == len(day_units("2026-12-22", make_index))


def test_only_the_empty_units_of_a_day_are_filled_and_the_times_name_exactly_them():
    whole, day_start = december()
    # 09:00 and 17:00 in market time on 15 Dec are 08:00 and 16:00 UTC, rows 345 and 353.
    gap = [utc("2026-12-15 08:00"), utc("2026-12-15 16:00")]
    prices = without(whole, gap)

    filled, times = fill_prices(prices, MARKET_TZ, LAG_DAYS, day_start)

    assert filled[gap].tolist() == [345.0 - 168, 353.0 - 168]
    assert times.tolist() == gap
    assert str(times.tz) == "UTC"
    assert filled[utc("2026-12-15 09:00")] == 346.0


def test_a_series_without_an_empty_price_before_d_comes_back_as_it_is():
    prices, day_start = december()

    filled, times = fill_prices(prices, MARKET_TZ, LAG_DAYS, day_start)

    pd.testing.assert_series_equal(filled, prices)
    assert isinstance(times, pd.DatetimeIndex) and len(times) == 0


def test_a_price_that_is_not_empty_is_never_changed():
    whole, day_start = december()
    prices = without(whole, day_units("2026-12-15"))
    known = prices.notna()

    filled, _ = fill_prices(prices, MARKET_TZ, LAG_DAYS, day_start)

    pd.testing.assert_series_equal(filled[known], prices[known])


def test_a_negative_and_a_zero_price_are_filled_in_as_they_are():
    whole, day_start = december()
    whole[utc("2026-12-08 08:00")] = -12.5
    whole[utc("2026-12-08 09:00")] = 0.0
    gap = [utc("2026-12-15 08:00"), utc("2026-12-15 09:00")]

    filled, times = fill_prices(without(whole, gap), MARKET_TZ, LAG_DAYS, day_start)

    assert filled[gap].tolist() == [-12.5, 0.0]
    assert times.tolist() == gap


def test_the_lag_says_how_many_days_before_the_price_is_taken():
    whole, day_start = december()
    gap = day_units("2026-12-15")

    filled, times = fill_prices(without(whole, gap), MARKET_TZ, 1, day_start)

    # 14 Dec is day 13: rows 312 to 335.
    assert filled[gap].tolist() == list(range(312, 336))
    assert times.equals(gap)


# --- a source that is empty too ---


def test_a_unit_whose_source_is_empty_too_stays_empty():
    whole, day_start = december()
    # 15:00 in market time on 8 Dec and on 1 Dec. The source of the second lies on 24 Nov,
    # before the series.
    gap = [utc("2026-12-01 14:00"), utc("2026-12-08 14:00")]
    prices = without(whole, gap)

    filled, times = fill_prices(prices, MARKET_TZ, LAG_DAYS, day_start)

    assert filled[gap].isna().all()
    assert len(times) == 0
    pd.testing.assert_series_equal(filled, prices)


@pytest.mark.parametrize("make_index, per_day", [(hourly_index, 24), (quarter_hour_index, 96)])
def test_of_two_empty_days_7_days_apart_only_the_earlier_one_is_filled(make_index, per_day):
    whole, day_start = december(make_index)
    earlier, later = day_units("2026-12-08", make_index), day_units("2026-12-15", make_index)
    prices = without(whole, earlier.append(later))

    filled, times = fill_prices(prices, MARKET_TZ, LAG_DAYS, day_start)

    # 8 Dec takes the real prices of 1 Dec, rows 0 to 23 or 0 to 95.
    assert filled[earlier].tolist() == list(range(per_day))
    # 15 Dec would take 8 Dec, which is empty in the series as it came. A value is never
    # filled from a filled value, so 15 Dec stays empty.
    assert filled[later].isna().all()
    assert times.equals(earlier)


def test_a_gap_whose_source_lies_before_the_series_stays_empty():
    whole, day_start = december()
    # 3 Dec lies in the first 7 days of the series. Its source, 26 Nov, is not in it.
    gap = day_units("2026-12-03")
    prices = without(whole, gap)

    filled, times = fill_prices(prices, MARKET_TZ, LAG_DAYS, day_start)

    assert filled[gap].isna().all()
    assert len(times) == 0
    pd.testing.assert_series_equal(filled, prices)


# --- the leakage rule: nothing at or after 00:00 on D ---


def test_an_empty_price_of_d_is_never_filled_also_when_the_unit_7_days_before_has_a_price():
    prices, day_start = december()
    of_d = day_units("2026-12-22")
    # 15 Dec, 7 days before D, holds a price on every hour.
    assert prices[day_units("2026-12-15")].notna().all()

    filled, times = fill_prices(prices, MARKET_TZ, LAG_DAYS, day_start)

    assert filled[of_d].isna().all()
    assert len(times) == 0


def test_the_last_unit_before_d_is_filled_and_the_first_unit_of_d_is_not():
    whole, day_start = december()
    last_before_d = utc("2026-12-21 22:00")     # 23:00 in market time, row 503
    first_of_d = utc("2026-12-21 23:00")        # 00:00 in market time on D
    prices = without(whole, [last_before_d])

    filled, times = fill_prices(prices, MARKET_TZ, LAG_DAYS, day_start)

    assert filled[last_before_d] == 503.0 - 168
    assert np.isnan(filled[first_of_d])
    assert times.tolist() == [last_before_d]


def test_empty_prices_after_d_are_never_filled():
    # A series that runs two days past D, with no price from 00:00 on D.
    whole = running_prices("2026-12-01", "2026-12-25")
    day_start = market_time("2026-12-22")
    prices = without(whole, whole.index[whole.index >= day_start])

    filled, times = fill_prices(prices, MARKET_TZ, LAG_DAYS, day_start)

    assert filled[filled.index >= day_start].isna().all()
    assert len(times) == 0


def test_no_filled_value_comes_from_a_time_at_or_after_d_and_a_price_of_d_is_not_changed():
    whole = running_prices("2026-12-01", "2026-12-25")
    day_start = market_time("2026-12-22")
    whole[whole.index >= day_start] = MARK
    # 15 Dec is 7 days before D and 21 Dec is the day before D.
    gap = day_units("2026-12-15").append(day_units("2026-12-21"))
    prices = without(whole, gap)

    filled, times = fill_prices(prices, MARKET_TZ, LAG_DAYS, day_start)

    # 15 Dec takes 8 Dec, rows 168 to 191. 21 Dec takes 14 Dec, rows 312 to 335.
    assert filled[gap].tolist() == list(range(168, 192)) + list(range(312, 336))
    assert MARK not in filled[gap].tolist()
    assert times.equals(gap)
    assert (times < day_start).all()
    # The source of every filled time is 168 hours earlier here, so it lies before D too.
    assert (times - timedelta(days=LAG_DAYS) < day_start).all()
    assert (filled[filled.index >= day_start] == MARK).all()


# --- the clock-change days ---


@pytest.mark.parametrize("first, gap_day, end, gap_rows, source_rows", [
    # 25 Oct 2026 has 25 hours. Counted from 18 Oct it holds the rows 168 to 192: 00:00 and
    # 01:00 at 168 and 169, the first 02:00 at 170, the second 02:00 at 171, then 03:00 at
    # 172 up to 23:00 at 192. 1 Nov holds the rows 337 to 360. Its 02:00 takes the second
    # 02:00 of 25 Oct, 7 times 24 hours before, and the first 02:00 of 25 Oct is not used.
    ("2026-10-18", "2026-11-01", "2026-11-03", (337, 361),
     [168, 169, *range(171, 193)]),
    # An empty 25 Oct itself takes 18 Oct, the rows 0 to 23. Both of its 02:00 hours take
    # the one 02:00 of 18 Oct, row 2.
    ("2026-10-18", "2026-10-25", "2026-10-27", (168, 193),
     [0, 1, 2, 2, *range(3, 24)]),
    # 29 Mar 2026 has 23 hours and no 02:00. Counted from 29 Mar it holds the rows 0 to 22,
    # and 5 Apr the rows 167 to 190. The 02:00 of 5 Apr takes the price 7 times 24 hours
    # before, which is 01:00 on 29 Mar, row 1.
    ("2026-03-29", "2026-04-05", "2026-04-07", (167, 191),
     [0, 1, 1, *range(2, 23)]),
    # An empty 29 Mar itself, counted from 22 Mar: its 23 hours take 00:00, 01:00 and
    # 03:00 to 23:00 of 22 Mar. The 02:00 of 22 Mar, row 2, is not used.
    ("2026-03-22", "2026-03-29", "2026-03-31", (168, 191),
     [0, 1, *range(3, 24)]),
])
def test_a_gap_on_or_7_days_after_a_clock_change_day_takes_the_source_of_the_naive_forecast(
        first, gap_day, end, gap_rows, source_rows):
    whole = running_prices(first, end)
    day_start = market_time(end) - timedelta(days=1)
    gap = day_units(gap_day)
    assert whole[gap].tolist() == list(range(*gap_rows))
    prices = without(whole, gap)

    filled, times = fill_prices(prices, MARKET_TZ, LAG_DAYS, day_start)

    assert filled[gap].tolist() == source_rows
    assert times.equals(gap)


def test_the_02_of_1_nov_2026_takes_the_second_02_of_25_oct_168_hours_before():
    whole = running_prices("2026-10-18", "2026-11-03")
    # 02:00 in market time on 1 Nov is 01:00 UTC. 168 hours before is 01:00 UTC on 25 Oct,
    # the second 02:00 of that day in market time.
    gap = [utc("2026-11-01 01:00")]

    filled, _ = fill_prices(without(whole, gap), MARKET_TZ, LAG_DAYS, market_time("2026-11-02"))

    assert filled[gap[0]] == whole[utc("2026-10-25 01:00")] == 171.0


def test_a_gap_on_the_15_minute_day_of_25_hours_repeats_the_four_quarters_of_02():
    whole = running_prices("2026-10-18", "2026-10-27", quarter_hour_index)
    gap = day_units("2026-10-25", quarter_hour_index)
    assert len(gap) == 100

    filled, times = fill_prices(without(whole, gap), MARKET_TZ, LAG_DAYS,
                                market_time("2026-10-26"))

    # 00:00 to 02:45 of 18 Oct are the rows 0 to 11. The second 02:00 hour takes 8 to 11 again.
    assert filled[gap].tolist() == [*range(12), *range(8, 96)]
    assert times.equals(gap)


# --- the input and what is refused ---


def test_the_input_series_is_not_changed_and_a_copy_is_returned():
    whole, day_start = december()
    prices = without(whole, day_units("2026-12-15"))
    before = prices.copy()

    filled, _ = fill_prices(prices, MARKET_TZ, LAG_DAYS, day_start)

    pd.testing.assert_series_equal(prices, before)
    assert filled is not prices
    assert prices[day_units("2026-12-15")].isna().all()
    assert filled.name == "price" and filled.index.equals(prices.index)


def test_a_series_whose_index_is_not_in_utc_is_refused():
    whole, day_start = december()

    with pytest.raises(ValueError, match="UTC"):
        fill_prices(whole.tz_convert(MARKET_TZ), MARKET_TZ, LAG_DAYS, day_start)


@pytest.mark.parametrize("lag_days", [0, -7])
def test_a_lag_below_one_day_is_refused_because_it_would_read_no_earlier_price(lag_days):
    whole, day_start = december()

    with pytest.raises(ValueError, match="lag"):
        fill_prices(whole, MARKET_TZ, lag_days, day_start)


# --- the module ---


def test_the_fill_code_names_no_zone_and_no_time_zone():
    # The same check as the last test of tests/test_live_window.py, on src/epf/live/fill.py.
    config = load_config()
    names = [str(zone[key]) for zone in config["zones"] for key in ("key", "energy_charts")]
    names += [zone["weather_point"]["place"] for zone in config["zones"]]
    names.append(config["market"]["timezone"])

    text = (REPO_ROOT / "src" / "epf" / "live" / "fill.py").read_text(encoding="utf-8")

    found = [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)]
    assert found == []


def test_the_fill_code_reads_no_file_no_config_and_no_clock():
    text = (REPO_ROOT / "src" / "epf" / "live" / "fill.py").read_text(encoding="utf-8")

    for word in ("load_config", "open(", "read_parquet", "to_parquet", ".now(", "Path"):
        assert word not in text, word


def test_the_fill_reuses_the_source_times_of_the_seasonal_naive_forecast():
    text = (REPO_ROOT / "src" / "epf" / "live" / "fill.py").read_text(encoding="utf-8")

    assert "from epf.models.naive import source_times" in text
    assert "timedelta" not in text and "tz_localize" not in text


@pytest.mark.parametrize("module", LIVE_MODULES)
def test_no_live_module_says_any_more_that_nothing_is_filled(module):
    text = (REPO_ROOT / "src" / "epf" / "live" / module).read_text(encoding="utf-8")

    assert "othing is filled" not in " ".join(text.split())


@pytest.mark.parametrize("module", ["fill.py", "update.py"])
def test_the_fill_is_named_an_assumption_that_no_backtest_forecast_was_made_with(module):
    text = " ".join((REPO_ROOT / "src" / "epf" / "live" / module)
                    .read_text(encoding="utf-8").split())

    assert "assumption" in text
    assert "No forecast of the backtest was made with" in text
