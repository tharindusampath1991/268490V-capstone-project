"""The cheapest market time units of a forecast day.

Input: the price forecast of one delivery day in EUR/MWh, one value per market
time unit, hourly or 15-minute, on a UTC index. Output: the times of the units
with the lowest forecast, in UTC. Nothing here converts a time: on the day of
25 hours the two units at 02:00 market time stay apart, because they are two
different times in UTC. No function reads or writes a file.
"""

from datetime import timedelta

import pandas as pd

from epf.data.resolution import check_utc_index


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


def units_for_hours(index: pd.DatetimeIndex, hours: int) -> int:
    """Return a number of hours in market time units.

    Input: the market time units of a delivery day in UTC, and a number of
        hours. The step between the first two units gives the units per hour.
    Output: hours times 1 on an hourly index, hours times 4 on a 15-minute one.
    """
    step = index[1] - index[0]
    return hours * round(timedelta(hours=1).total_seconds() / step.total_seconds())
