"""The live download and the live tables of the daily update job.

For delivery day D the job reads a window of days before D from ENTSO-E. This
module downloads the window of one zone and builds one table of it in memory.

Folders: download_zone writes one Parquet file per dataset and zone under the
raw folder that the caller hands over, which is {paths.live}/raw, and replaces
the file of the run before. It writes nowhere else. live_table writes no file.
The folders of the frozen snapshot are never written from here.

Time zones: first, day_start and day_end are 00:00 of a day in market time,
the start of the window, of D and of D+1. Every frame and table has a UTC
index.

The price of D is what the job forecasts. So fetch_prices is called for
[first, day_start). For the prices entsoe-py asks ENTSO-E for one day more on
each side, so the answer of ENTSO-E can hold prices of D. entsoe-py cuts it
to first through day_start, and fetch_prices drops day_start itself. No price
at or after day_start is returned or saved, and the rows of D in a table have
an empty price. The load forecast and the wind and solar forecast are asked
through the end of D. No actual load is asked for.

This module fills no value. The update job fills an empty price of a live
table afterwards, in memory (epf.live.fill), and the raw files keep the gap.
"""

from pathlib import Path

import pandas as pd
from entsoe import EntsoePandasClient

from epf.config import REPO_ROOT
from epf.data.build_dataset import _join_on_grid, write_tables
from epf.data.clean import ENTSOE_NAMES, PRICES, CleaningError, clean_frame
from epf.data.download_forecasts import fetch_load_forecast, fetch_wind_solar_forecast
from epf.data.download_prices import fetch_prices
from epf.data.market_time import expected_price_index, hourly_index, quarter_hour_index
from epf.data.resolution import (
    align_to_hours,
    align_to_quarter_hours,
    hourly_prices,
    quarter_hour_prices,
)
from epf.data.validate import HOURLY, QUARTER_HOUR

# The layout of the live folder. The update job and the dashboard read it from here.
RAW_FOLDER = "raw"
FORECASTS_FOLDER = "forecasts"
STATUS_FILE = "status.csv"
# The columns of status.csv before and after the columns of the forecast groups.
# filled_units counts the market time units whose empty price the update job filled and the
# model read for a forecast. filled_days names the delivery days in market time that hold
# one, as ISO dates joined by one space. A zone without a forecast has 0 and no day.
# The column of a forecast group holds the count of the market time units of D without a
# value, or the text NO_DATA of the update job when the live table has no column of the
# group: ENTSO-E returned none in the window, or the config drops it.
FIRST_COLUMNS = ["zone", "made", "reason", "context_start", "context_days", "filled_units",
                 "filled_days"]
LAST_COLUMNS = ["run_utc", "after_gate_closure"]

FORECAST_FETCHERS = {"load_forecast": fetch_load_forecast,
                     "wind_solar_forecast": fetch_wind_solar_forecast}
FORECAST_DATASETS = tuple(FORECAST_FETCHERS)

# Per table name: its time grid, its price rule and its rule for the forecast columns.
TABLE_RULES = {
    HOURLY: (hourly_index, hourly_prices, align_to_hours),
    QUARTER_HOUR: (quarter_hour_index, quarter_hour_prices, align_to_quarter_hours),
}


def live_folder(config: dict) -> Path:
    """Return the folder of the daily update job.

    Input: the config dictionary.
    Output: paths.live under the repo root. An absolute paths.live is returned
        as it is.
    """
    return REPO_ROOT / config["paths"]["live"]


def download_zone(client: EntsoePandasClient, zone_key: str, first: pd.Timestamp,
                  day_start: pd.Timestamp, day_end: pd.Timestamp,
                  raw_dir: Path) -> dict[str, pd.DataFrame]:
    """Download the window of one zone and save it under the live raw folder.

    Input: an entsoe-py client, the ENTSO-E area key of the zone, the start of
        the window, of D and of D+1 at 00:00 in market time, and the raw
        folder of the live job.
    Output: the raw frames by dataset name, each with a UTC index: the prices
        of [first, day_start), then the load forecast and the wind and solar
        forecast of [first, day_end). A frame is empty when ENTSO-E has no
        data. Each frame is written to raw_dir/{dataset}/{zone_key}.parquet
        and replaces the file of the run before, also when it is empty.
    Raises EntsoeRequestError when a request fails. The three requests are
        made before the first file is written, so a failed call writes no
        file. The files that earlier calls of the same run wrote for other
        zones stay.
    """
    raw = {PRICES: fetch_prices(client, zone_key, first, day_start)}
    for dataset, fetch in FORECAST_FETCHERS.items():
        raw[dataset] = fetch(client, zone_key, first, day_end)
    write_tables(raw, raw_dir, zone_key)
    return raw


def live_table(raw: dict[str, pd.DataFrame], table_name: str, first: pd.Timestamp,
               day_start: pd.Timestamp, day_end: pd.Timestamp,
               quarter_hour_start: pd.Timestamp, dropped: list[str]) -> pd.DataFrame:
    """Build the hourly or the 15-minute table of one zone for the window and D.

    Input: the raw frames from download_zone, the table name, hourly or
        quarter_hour, the start of the window, of D and of D+1 at 00:00 in
        market time, 00:00 in market time on the first delivery day with
        15-minute prices, and the raw forecast columns to leave out.
    Output: one row per hour or per quarter-hour of [first, day_end), on a UTC
        index, with the column names of the processed tables. The table
        always has the column price. A price at or after day_start is cut
        off, so the rows of D have an empty price. A dataset with an empty
        answer adds no column, and a column of dropped is left out whatever
        ENTSO-E returned. A time without a value has a row with an
        empty value: live_table fills no value. On the 15-minute table a
        row before quarter_hour_start has an empty price.
    Raises CleaningError, with the dataset in front of the message, when a raw
        frame holds a timestamp twice, a timestamp off its time grid or a
        column without a name. Raises KeyError for another table name.
    """
    make_grid, price_rule, align = TABLE_RULES[table_name]
    price_grid = expected_price_index(first, day_start, quarter_hour_start)
    prices = _clean(raw, PRICES, first, day_start, price_grid, dropped)
    parts = [price_rule(prices["price"], quarter_hour_start)]
    forecast_grid = quarter_hour_index(first, day_end)
    for dataset in FORECAST_DATASETS:
        parts.append(align(_clean(raw, dataset, first, day_end, forecast_grid, dropped)))
    return _join_on_grid(parts, make_grid(first, day_end))


def _clean(raw: dict[str, pd.DataFrame], dataset: str, start: pd.Timestamp,
           end: pd.Timestamp, grid: pd.DatetimeIndex, dropped: list[str]) -> pd.DataFrame:
    """Return one raw dataset after clean_frame, cut to [start, end).

    Input: the raw frames, the dataset name, the period in market time, the
        UTC times at which a value may stand and the raw columns to leave out.
    Output: the cleaned frame with a UTC index and the new column names.
    Raises CleaningError with the dataset in front of the message.
    """
    try:
        frame, _ = clean_frame(raw[dataset], start, end, grid, ENTSOE_NAMES, dropped)
    except CleaningError as error:
        raise CleaningError(f"{dataset}: {error}") from None
    return frame
