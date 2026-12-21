"""The loaders of the dashboard: one zone and one delivery day from the saved files.

The dashboard only reads. No function here runs a model, scores a forecast or
writes a file.

What is read:
    {paths.forecasts}/{model}/{experiment}/{split}/{zone}.parquet
        The saved forecasts of the backtest, with the actual price beside
        them. The quantile forecasts of a model lie under the results name
        that dashboard.intervals gives for it.
    {paths.live}/forecasts/{live.model}/{experiment}/{D}/{zone}.parquet
        The quantile forecast of the daily update job for delivery day D,
        and status.csv in the same folder, with one row per zone.
    quantile_{group}.csv under paths.results
        The saved rows of the interval commands, for the coverage.

Time zones: every frame has a UTC index. A delivery day is a day in market
time, market.timezone of the config, so it has 23 or 25 hours on a
clock-change day. A day folder of the update job is named after its delivery
day, as YYYY-MM-DD.
"""

from datetime import date
from pathlib import Path

import pandas as pd

from epf.config import REPO_ROOT
from epf.data.market_time import delivery_days
from epf.data.splits import TEST, split_range
from epf.evaluation.backtest import ACTUAL
from epf.evaluation.firmness import forecast_path
from epf.evaluation.quantiles import KIND
from epf.evaluation.results import read_forecasts, read_rows, results_path
from epf.evaluation.tables import newest_rows
from epf.evaluation.widening import zone_group
from epf.live.tables import FORECASTS_FOLDER, STATUS_FILE, live_folder
from epf.live.window import day_bounds

COVERAGE = "coverage_"   # a coverage column of the quantile results file, then its percent


def live_days(config: dict, experiment: str) -> list[date]:
    """Return the delivery days that the update job has a folder for.

    Input: the config and the experiment name, H or Q.
    Output: the days in market time, the oldest first. A folder whose name is
        no date, and a file, are left out. An empty list when the update job
        has not run for this experiment.
    """
    folder = _live_forecasts(config, experiment)
    if not folder.is_dir():
        return []
    days = [_folder_day(path) for path in folder.iterdir()]
    return sorted(day for day in days if day is not None)


def read_live(config: dict, experiment: str, day: date,
              zone_key: str) -> tuple[pd.DataFrame | None, dict | None]:
    """Return the live forecast of one zone and delivery day, with its status row.

    Input: the config, the experiment name, the delivery day in market time
        and the zone key.
    Output: the quantile frame and the status row. The frame has a UTC index,
        the market time units of the day, and the quantile columns in
        EUR/MWh. The row is the whole row of the zone in the status file, as
        a dictionary by column name. An empty cell is an empty text. The
        type of a value depends on the other rows of the file: context_days
        and the count of a forecast group are numbers when every row of the
        file holds a number there. When one row holds a text or an empty
        cell, as the row of a zone that could not be cleaned does, they are
        text in every row, such as "84". So a caller must not rely on a
        number.
        (None, row) when the status marks the zone as not made or its file
        is missing. (None, None) when the status file is missing or holds no
        row of the zone.
    """
    folder = _live_forecasts(config, experiment) / day.isoformat()
    status = folder / STATUS_FILE
    if not status.exists():
        return None, None
    rows = pd.read_csv(status, keep_default_na=False, dtype={"made": bool})
    of_zone = rows[rows["zone"] == zone_key].to_dict("records")
    if not of_zone:
        return None, None
    row = of_zone[0]
    path = folder / f"{zone_key}.parquet"
    if not row["made"] or not path.exists():
        return None, row
    return read_forecasts(path), row


def split_days(config: dict, split: str) -> list[date]:
    """Return the delivery days of a split, from the config.

    Input: the config and the split name, validation or test.
    Output: the days in market time, the oldest first.
    Raises ValueError for another split name.
    """
    start, end = split_range(config, split)
    return [day_start.date() for day_start, _ in delivery_days(start, end)]


def read_saved(config: dict, model: str, experiment: str, split: str, zone_key: str,
               day: date) -> pd.DataFrame | None:
    """Return the saved forecast of one model, zone and delivery day.

    Input: the config, a model name, the experiment name, the split name, the
        zone key and the delivery day in market time.
    Output: the rows of that day on a UTC index, with the columns forecast
        and actual in EUR/MWh. When dashboard.intervals names the model and
        the quantile file of that results name holds the day, the quantile
        columns of that file stand beside them. None when the forecast file
        is missing or does not hold the day.
    """
    frame = _saved_day(config, model, experiment, split, zone_key, day)
    if frame is None:
        return None
    quantile_name = config["dashboard"]["intervals"].get(model)
    if quantile_name is None:
        return frame
    quantiles = _saved_day(config, quantile_name, experiment, split, zone_key, day)
    if quantiles is None:
        return frame
    return frame.join(quantiles.drop(columns=ACTUAL))


def coverage(config: dict, quantile_name: str, experiment: str,
             zone_key: str) -> dict[str, float] | None:
    """Return the saved coverage of the intervals of one model on the test days.

    Input: the config, the results name of the quantile forecasts, the
        experiment name and the zone key.
    Output: the coverage columns of the newest row of that name, experiment
        and zone on the test days, by column name: coverage_50 and
        coverage_90, each a share between 0 and 1. The row was saved by an
        interval command, and nothing is scored here. None when the results
        file is missing or holds no such row.
    Raises ValueError when the config has no such zone.
    """
    folder = REPO_ROOT / config["paths"]["results"]
    path = results_path(folder, KIND, zone_group(config, zone_key))
    if not path.exists():
        return None
    rows = read_rows(path)
    keep = ((rows["model"] == quantile_name) & (rows["split"] == TEST)
            & (rows["experiment"] == experiment) & (rows["zone"] == zone_key))
    if not keep.any():
        return None
    newest, _ = newest_rows(rows[keep])
    return {name: float(newest[name].iloc[0]) for name in newest.columns
            if name.startswith(COVERAGE)}


def _live_forecasts(config: dict, experiment: str) -> Path:
    """Return the folder that holds the day folders of the update job for one experiment."""
    return live_folder(config) / FORECASTS_FOLDER / config["live"]["model"] / experiment


def _folder_day(path: Path) -> date | None:
    """Return the delivery day that a day folder is named after, or None.

    Input: a path under the forecasts folder of the update job.
    Output: the date when the path is a folder with a name such as
        2026-12-22. None for a file and for any other name.
    """
    if not path.is_dir():
        return None
    try:
        day = date.fromisoformat(path.name)
    except ValueError:
        return None
    return day if day.isoformat() == path.name else None


def _saved_day(config: dict, name: str, experiment: str, split: str, zone_key: str,
               day: date) -> pd.DataFrame | None:
    """Return the rows of one delivery day of a saved forecast file.

    Input: the config, the results name of a model, the experiment name, the
        split name, the zone key and the delivery day in market time.
    Output: the rows from 00:00 market time on the day to 00:00 on the next
        day, on the UTC index of the file. None when the file is missing or
        holds no row of the day.
    """
    path = forecast_path(config, name, experiment, split, zone_key)
    if not path.exists():
        return None
    saved = read_forecasts(path)
    start, end = day_bounds(day, config["market"]["timezone"])
    rows = saved[(saved.index >= start) & (saved.index < end)]
    return None if rows.empty else rows
