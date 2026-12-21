"""The time functions of the daily update job: delivery day D and the window before it.

The job forecasts delivery day D, which is tomorrow by the clock of the market
time zone. A delivery day runs from 00:00 to 24:00 in market time, so a
clock-change day is 23 or 25 hours long. Every day bound here is 00:00 of a
calendar day in market time, and days are counted as calendar days, never as
blocks of 24 hours. Price series have a UTC index.

No function here reads the clock, the config or a file. The caller hands over
the time of now and the name of the market time zone.
"""

from datetime import date, timedelta

import pandas as pd

from epf.data.resolution import check_utc_index


def delivery_day(now: pd.Timestamp, market_tz: str) -> date:
    """Return delivery day D: the day after the date of now in market time.

    Input: a time zone aware time, in any time zone, and the name of the
        market time zone.
    Output: a calendar date in market time.
    Raises ValueError when now has no time zone.
    """
    return _in_market_time(now, market_tz).date() + timedelta(days=1)


def day_bounds(day: date, market_tz: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Return the start and the end of delivery day D.

    Input: the delivery day and the name of the market time zone.
    Output: 00:00 on D and 00:00 on D+1, both in market time. They are 23 or
        25 hours apart on a clock-change day.
    """
    return pd.Timestamp(day, tz=market_tz), pd.Timestamp(day + timedelta(days=1), tz=market_tz)


def window_start(day: date, context_days: int, market_tz: str) -> pd.Timestamp:
    """Return the first moment of the window of context_days days before D.

    Input: the delivery day, the length of the window in calendar days and
        the name of the market time zone.
    Output: 00:00 in market time on the day that lies context_days calendar
        days before D.
    """
    return pd.Timestamp(day - timedelta(days=context_days), tz=market_tz)


def context_start(prices: pd.Series, first: pd.Timestamp,
                  day_start: pd.Timestamp) -> pd.Timestamp:
    """Return where the price context starts, so that it holds no empty price.

    Input: prices on a UTC index, the start of the window and the start of D.
        Both moments are 00:00 in market time. Only the prices in
        [first, day_start) count. An empty price is a NaN or a missing row.
        A missing row is found on the grid from first with the step of the
        index, see _step.
    Output: first when no price is empty. Else 00:00 in market time on the day
        after the newest empty price. That is day_start itself when the
        newest empty price lies on D-1. The time zone is the one of first.
    Raises ValueError when the index is not in UTC, not sorted or holds a
        timestamp twice, or when it has fewer than two rows.
    """
    check_utc_index(prices)
    grid = pd.date_range(first, day_start, freq=_step(prices.index), inclusive="left")
    on_grid = prices.reindex(grid.tz_convert(prices.index.tz))
    empty = on_grid.index[on_grid.isna()]
    if empty.empty:
        return first
    newest = empty[-1].tz_convert(first.tz)
    return pd.Timestamp(newest.date() + timedelta(days=1), tz=first.tz)


def whole_days(start: pd.Timestamp, day_start: pd.Timestamp) -> int:
    """Return the number of calendar days from start to D.

    Input: two moments at 00:00 in market time, in the same time zone.
    Output: the difference of their dates in days. A day of 23 or 25 hours
        counts as one day.
    """
    return (day_start.date() - start.date()).days


def after_gate_closure(now: pd.Timestamp, gate_hour: int, market_tz: str) -> bool:
    """Say whether now is at or after the gate closure hour of its day.

    Input: a time zone aware time, in any time zone, the hour of the gate
        closure in market time, from 0 to 23, and the name of the market
        time zone.
    Output: True when the hour of now in market time is gate_hour or later.
    Raises ValueError when now has no time zone.
    """
    return _in_market_time(now, market_tz).hour >= gate_hour


def _in_market_time(now: pd.Timestamp, market_tz: str) -> pd.Timestamp:
    """Return now in market time. Raises ValueError when now has no time zone."""
    if now.tzinfo is None:
        raise ValueError("The time of now must have a time zone.")
    return now.tz_convert(market_tz)


def _step(index: pd.DatetimeIndex) -> pd.Timedelta:
    """Return the step of a sorted index: the smallest gap between two rows.

    Input: the whole index of the prices, also the rows outside the window.
    Output: one hour or 15 minutes on the price tables. A missing row makes a
        gap wider, never narrower, so the smallest gap is the step as long as
        two rows somewhere stand side by side.
    Raises ValueError when the index has fewer than two rows.
    """
    if len(index) < 2:
        raise ValueError("The price index has fewer than two rows, so it shows no step.")
    return (index[1:] - index[:-1]).min()
