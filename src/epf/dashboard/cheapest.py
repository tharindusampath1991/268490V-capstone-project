"""The cheapest market time units and the summary of a forecast day.

Input: the price forecast of one delivery day in EUR/MWh, one value per market
time unit, hourly or 15-minute, on a UTC index. Output: the times of the units
with the lowest forecast, in UTC, and the cheapest unit, the most expensive unit
and the mean of the day. Nothing here converts a time: on the day of 25 hours the
two units at 02:00 market time stay apart, because they are two different times
in UTC. No function reads or writes a file.
"""

from dataclasses import dataclass
from datetime import timedelta

import pandas as pd

from epf.data.resolution import check_utc_index


@dataclass(frozen=True)
class DaySummary:
    """The summary of a forecast day. Times are in UTC and prices in EUR/MWh."""

    cheapest_time: pd.Timestamp         # start of the unit
    cheapest_price: float
    most_expensive_time: pd.Timestamp   # start of the unit
    most_expensive_price: float
    mean: float                         # over the units with a value


def cheapest_units(forecast: pd.Series, units: int) -> pd.DatetimeIndex:
    """Return the market time units with the lowest forecast.

    Input: the forecast of a delivery day in EUR/MWh on a UTC index, and the
        number of units to pick.
    Output: the times of the picked units in UTC, from old to new. An empty
        value is never picked. Of two units with the same price the earlier
        one is picked first. A forecast with fewer values than units gives
        all its values.
    Raises ValueError when units is below 1, and when the index fails
        check_utc_index: not UTC, not sorted or a time twice.
    """
    if units < 1:
        raise ValueError(f"The number of units must be at least 1. It is {units}.")
    check_utc_index(forecast)
    from_low_to_high = forecast.dropna().sort_values(kind="stable")
    return from_low_to_high.index[:units].sort_values()


def day_summary(forecast: pd.Series) -> DaySummary | None:
    """Return the cheapest unit, the most expensive unit and the mean of a day.

    Input: the forecast of a delivery day in EUR/MWh on a UTC index.
    Output: a DaySummary with the times in UTC and the prices in EUR/MWh. An
        empty value is never the cheapest or the most expensive unit and does
        not count in the mean. Of two units with the same price the earlier one
        is taken. A forecast with no value at all gives None.
    Raises ValueError when the index fails check_utc_index: not UTC, not sorted
        or a time twice.
    """
    check_utc_index(forecast)
    values = forecast.dropna()
    if values.empty:
        return None
    cheapest = values.idxmin()
    most_expensive = values.idxmax()
    return DaySummary(cheapest_time=cheapest, cheapest_price=float(values[cheapest]),
                      most_expensive_time=most_expensive,
                      most_expensive_price=float(values[most_expensive]),
                      mean=float(values.mean()))


def units_for_hours(index: pd.DatetimeIndex, hours: int) -> int:
    """Return a number of hours in market time units.

    Input: the market time units of a delivery day in UTC, and a number of
        hours. The step between the first two units gives the units per hour.
    Output: hours times 1 on an hourly index, hours times 4 on a 15-minute one.
    """
    step = index[1] - index[0]
    return hours * round(timedelta(hours=1).total_seconds() / step.total_seconds())
