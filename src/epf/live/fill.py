"""The fill of an empty price in the live table of the daily update job.

ENTSO-E can lack the price of a day inside the window of the job. An empty
price before delivery day D is replaced by the price of the same wall-clock
time in market time some days before, 7 in the config. This is the rule of the
seasonal naive forecast, and its function source_times names the time that a
price is taken from. Where that wall-clock time does not exist or exists twice
on the earlier day, a clock-change day, it is the lag times 24 hours before.

The fill is an assumption. The model reads a filled value as if it were a
price. No forecast of the backtest was made with a filled price: the frozen
tables keep every gap empty. Only the daily update job calls this module.

Two limits hold. A value is never filled from a filled value: the price is
read from the series as it came, so an empty price whose source is empty too
stays empty. And a price at or after 00:00 market time on D is never filled
or changed. A source lies some days before the price that it fills, and that
price lies before D, so no filled value comes from D either.

This module reads no file, no config and no clock, and it writes nothing. The
series has a UTC index. day_start is a moment with a time zone, and the name
of the market time zone is used to find the same wall-clock time.
"""

import pandas as pd

from epf.data.resolution import check_utc_index
from epf.models.naive import source_times


def fill_prices(prices: pd.Series, market_tz: str, lag_days: int,
                day_start: pd.Timestamp) -> tuple[pd.Series, pd.DatetimeIndex]:
    """Fill every empty price before D from the same wall-clock time lag_days before.

    Input: the price column of a live table in EUR/MWh, on its full UTC grid,
        so an empty price is a row with NaN. Then the name of the market time
        zone, the lag in days, at least 1, and 00:00 in market time on D.
    Output: a copy of the prices, and the UTC times that were filled. An
        empty price before day_start takes the price that the series as it
        came holds at source_times, when that time is in the series and its
        price is not empty. Else it stays empty. A price that is not empty
        and a price at or after day_start are returned as they are. The
        input series is not changed.
    Raises ValueError when the index is not in UTC, not sorted or holds a
        timestamp twice, or when lag_days is below 1.
    """
    check_utc_index(prices)
    if lag_days < 1:
        raise ValueError(f"The lag of the fill must be 1 day or more, and it is {lag_days}.")
    sources = source_times(prices.index, market_tz, lag_days)
    earlier = pd.Series(prices.reindex(sources).to_numpy(), index=prices.index)
    fill = prices.isna() & earlier.notna() & (prices.index < day_start)
    return prices.mask(fill, earlier), prices.index[fill]
