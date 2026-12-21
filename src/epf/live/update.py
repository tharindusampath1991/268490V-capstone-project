"""The daily update job: forecast the next delivery day of every zone from live data.

Usage, from the repo root:
    .venv\\Scripts\\python -m epf.live.update

Delivery day D is tomorrow by the clock of the market time zone. For every
zone of the config the job asks ENTSO-E for a window of days before D: the
prices before D, and the load forecast and the wind and solar forecast
through the end of D. The window is as long as the context of the model that
live.model names. The model is asked for the levels of
backtest.quantile_levels, on the hourly table (experiment H) and on the
15-minute table (experiment Q).

The leakage rule is that of the backtest. For the prices entsoe-py asks
ENTSO-E for one day more on each side, so an answer can hold prices of D.
They are cut off: no price of D is saved or handed to the model. Every model
input comes from day_inputs (epf.evaluation.cutoff), which keeps the prices
before 00:00 market time on D.

An empty price before D is filled, in memory, with the price of the same
wall-clock time in market time models.naive.lag_days days before, 7 in the
config: the rule of the seasonal naive forecast (epf.live.fill). A value is
never filled from a filled value, no price at or after 00:00 on D is filled,
and the raw files keep the gap. This fill is an assumption: the model reads a
filled value as if it were a price. No forecast of the backtest was made with
a filled price. status.csv counts the filled market time units that the model
read for a forecast and names their days, and the line of the zone prints
them.

A price that cannot be filled, because the price lag_days before is empty too
or lies before the window, moves the start of the context to the day after
it, and a zone with fewer than live.min_context_days whole days left gets no
forecast. The model reads at most context_days of its entry times 24 or 96
market time units, so of a whole window with a day of 25 hours it leaves out
the first hour. A price that was filled but that the model does not read is
not counted: one before the start of a shorter context, and every one of a
zone that gets no forecast. Only the price is filled: a load, wind or solar
forecast value that is empty goes to the model empty, and one of D that is
not published yet is counted.

Reads: the config, the token of ENTSO-E, which is never printed, and ENTSO-E.
Writes, under paths.live only:
    raw/{dataset}/{zone}.parquet                 the downloads of this run
    forecasts/{model}/{H|Q}/{D}/{zone}.parquet   the sorted quantile forecasts
    forecasts/{model}/{H|Q}/{D}/status.csv       one row per zone
A second run for the same D replaces the raw files, status.csv and every
forecast file that it makes. A forecast file of a zone that gets no forecast
now is kept, while its status row says not made. The job deletes no file,
adds no results row and writes no folder of the frozen snapshot.

A request error stops the whole job with one line, before any forecast. A
zone whose downloads cannot be cleaned gets no forecast, and the other zones
are still forecast. The exit code is 0 when every zone has a forecast on both
tables. Else it is 1, and the last line counts the forecasts not made.

Time zones: D, the window and the context start are 00:00 of a day in market
time. Tables and forecasts have a UTC index. run_utc of status.csv is UTC.
"""

import sys
from datetime import date

import numpy as np
import pandas as pd
from entsoe import EntsoePandasClient

from epf.config import Zone, load_config, ordered_zones
from epf.data.clean import CleaningError, dropped_columns
from epf.data.entsoe_api import EntsoeRequestError, MissingTokenError, load_token
from epf.evaluation import results
from epf.evaluation.backtest import EXPERIMENTS, MakeIndex, build_model, zone_holidays
from epf.evaluation.cutoff import Columns, DayInputs, cut_columns, day_inputs
from epf.evaluation.quantiles import checked_quantiles, sort_quantiles
from epf.features.builder import forecast_features
from epf.live.fill import fill_prices
from epf.live.tables import (
    FIRST_COLUMNS,
    FORECASTS_FOLDER,
    LAST_COLUMNS,
    RAW_FOLDER,
    STATUS_FILE,
    download_zone,
    live_folder,
    live_table,
)
from epf.live.window import (
    after_gate_closure,
    context_start,
    day_bounds,
    delivery_day,
    whole_days,
    window_start,
)
from epf.models.chronos2_cov import GROUPS_KEY, Chronos2CovModel
from epf.models.naive import SeasonalNaive
from epf.models.zero_shot import CONTEXT, context_steps

# The status value of a forecast group that has no column in the live table of the zone. The
# table has none when ENTSO-E returned no such column in the window, and also when the config
# drops the column (coverage_gate.drop_columns), as it does for the frozen tables. In the
# second case ENTSO-E may have returned values, so the words are not exact there.
NO_DATA = "no data in the window"


def forecast_groups(model: Chronos2CovModel) -> list[str]:
    """Return the groups of the model that are keys of features.forecasts, in their order."""
    return [group for group in model.settings[GROUPS_KEY] if group in model.features.forecasts]


def empty_inputs(inputs: DayInputs, forecasts: dict[str, tuple[str, ...]],
                 groups: list[str]) -> dict[str, int | str]:
    """Count the market time units of D on which a forecast group has no value.

    Input: the cut inputs of day D, which come from the live table of the
        zone, the day-ahead columns that are summed into each forecast
        group, and the forecast groups to report.
    Output: per group the count of market time units of D without a value,
        by the sum rule of forecast_features: a unit is empty when one of
        the columns that the table has is empty. NO_DATA when the table has
        no column of the group. That is so when ENTSO-E returned none in
        the window, and also when the config drops the column, whatever
        ENTSO-E returned. This function cannot tell the two apart.
    """
    counts: dict[str, int | str] = {}
    for group in groups:
        columns = forecasts[group]
        if any(column in inputs.day_ahead.columns for column in columns):
            values = forecast_features(inputs, group, columns, ())[group]
            counts[group] = int(np.isnan(values).sum())
        else:
            counts[group] = NO_DATA
    return counts


def fill_lag_days(config: dict) -> int:
    """Return the lag of the fill of an empty price, in days.

    Input: the config dictionary.
    Output: lag_days of the seasonal naive forecast under models, 7 in the
        config. The fill has no key of its own.
    """
    return config["models"][SeasonalNaive.name]["lag_days"]


def read_by_model(filled: pd.DatetimeIndex, inputs: DayInputs,
                  model: Chronos2CovModel) -> pd.DatetimeIndex:
    """Return the filled times whose price the model reads for delivery day D.

    Input: the UTC times that fill_prices filled, the cut inputs of day D
        and the model.
    Output: the filled times among the last context_days of the model times
        24 or 96 market time units of the handed prices, in UTC. These are
        the prices that the model takes as its target. A filled time before
        the context start is not among them, and neither is one in the
        first hour of a whole window with a day of 25 hours.
    """
    steps = context_steps(model.settings[CONTEXT], inputs.target_index)
    return filled.intersection(inputs.prices.index[-steps:])


def filled_days(filled: pd.DatetimeIndex, market_tz: str) -> str:
    """Name the delivery days that hold a filled price.

    Input: UTC times of filled prices, and the market time zone.
    Output: the calendar days of these times in market time, each once, the
        oldest first, as ISO dates joined by one space. Empty text when
        there is no time.
    """
    days = sorted(set(filled.tz_convert(market_tz).date))
    return " ".join(day.isoformat() for day in days)


def fill_note(status: dict, lag_days: int) -> str:
    """Return the sentence of the printed line of a forecast about its filled prices.

    Input: the status of a zone with a forecast and the lag of the fill in
        days.
    Output: a sentence with a space in front that names the count, the lag
        and the days. Empty text when the model read no filled price.
    """
    units = status["filled_units"]
    if units == 0:
        return ""
    prices = "price was" if units == 1 else "prices were"
    return f" {units} {prices} filled from {lag_days} days before ({status['filled_days']})."


def zone_forecast(table: pd.DataFrame, day: date, first: pd.Timestamp, make_index: MakeIndex,
                  model: Chronos2CovModel, columns: Columns, levels: tuple[float, ...],
                  holidays: frozenset[date], min_context_days: int, lag_days: int,
                  market_tz: str) -> tuple[pd.DataFrame | None, dict]:
    """Forecast the quantiles of delivery day D for one zone from its live table.

    Input: the live table with a UTC index, on the full grid from first to
        the end of D, the delivery day, the start of the window at 00:00 in
        market time, the function that gives the market time units of a day,
        the model, the columns under each cut, the quantile levels, the
        holiday dates of the zone, the fewest whole days of context, the lag
        of the fill in days and the market time zone.
    Output: the frame and the status. The frame has the columns
        quantile_{level} on the market time units of D in UTC, in EUR/MWh,
        sorted in every row. The status holds made, reason, context_start
        as ISO text in market time, context_days, filled_units,
        filled_days and one count per forecast group. First fill_prices
        fills the empty prices before D from lag_days before, on a copy:
        the table of the caller keeps its gaps. The context starts after
        the newest empty price that could not be filled: day_inputs keeps
        context_days days of history. filled_units counts the filled
        market time units that the model reads, see read_by_model, and
        filled_days names the days of these units. With fewer than
        min_context_days days the frame is None, the model is not called,
        filled_units is 0 and filled_days is empty.
        The model reads at most context_days of its entry times 24 or 96
        market time units, the newest of the handed prices. A whole window
        with a day of 25 hours holds one hour more, so the model then
        starts one hour after context_start. One with a day of 23 hours
        holds one hour fewer.
    Raises ValueError when fill_prices, day_inputs or the model refuses the
        table.
    """
    day_start, day_end = day_bounds(day, market_tz)
    prices, filled = fill_prices(table[columns.price], market_tz, lag_days, day_start)
    table = table.assign(**{columns.price: prices})
    start = context_start(prices, first, day_start)
    days = whole_days(start, day_start)
    inputs = day_inputs(table, day_start, day_end, make_index(day_start, day_end), columns,
                        history_days=days, holidays=holidays)
    made = days >= min_context_days
    read = read_by_model(filled, inputs, model) if made else filled[:0]
    status = {"made": made, "reason": "",
              "context_start": start.isoformat(), "context_days": days,
              "filled_units": len(read), "filled_days": filled_days(read, market_tz),
              **empty_inputs(inputs, model.features.forecasts, forecast_groups(model))}
    if not made:
        status["reason"] = (f"{days} whole days of prices stand after the newest empty price "
                            f"that could not be filled, and {min_context_days} are needed.")
        return None, status
    model.fit(inputs)
    quantiles = checked_quantiles(model.predict_quantiles(inputs, levels), inputs.target_index,
                                  levels)
    ordered, _ = sort_quantiles(quantiles)
    return ordered.rename(columns=lambda level: f"quantile_{level:g}"), status


def zone_outcome(config: dict, zone: Zone, raw: dict[str, pd.DataFrame], experiment: str,
                 day: date, first: pd.Timestamp,
                 model: Chronos2CovModel) -> tuple[pd.DataFrame | None, dict]:
    """Build the live table of one zone and experiment and forecast D from it.

    Input: the config, the zone, its raw frames from download_zone, the
        experiment name (a key of EXPERIMENTS), the delivery day, the start
        of the window at 00:00 in market time and the model.
    Output: the frame and the status of zone_forecast. The lag of its fill
        is the lag of the seasonal naive forecast in the config. When the
        raw frames cannot be cleaned the frame is None and the status holds
        made and the reason only, the text of the CleaningError.
    """
    table_name, make_index = EXPERIMENTS[experiment]
    market_tz = config["market"]["timezone"]
    day_start, day_end = day_bounds(day, market_tz)
    quarter_hour_start = pd.Timestamp(config["market"]["quarter_hour_start"], tz=market_tz)
    try:
        table = live_table(raw, table_name, first, day_start, day_end, quarter_hour_start,
                           dropped_columns(config, zone.key))
    except CleaningError as error:
        return None, {"made": False,
                      "reason": f"The downloaded data cannot be cleaned. {error}"}
    return zone_forecast(table, day, first, make_index, model, cut_columns(config),
                         tuple(config["backtest"]["quantile_levels"]),
                         zone_holidays(zone, first, day_end),
                         config["live"]["min_context_days"], fill_lag_days(config), market_tz)


def run_experiment(config: dict, experiment: str, raws: dict[str, dict[str, pd.DataFrame]],
                   day: date, first: pd.Timestamp, model: Chronos2CovModel,
                   run_values: dict) -> int:
    """Forecast D for every zone on one table and write the forecasts and the status file.

    Input: the config, the experiment name, the raw frames by zone key, the
        delivery day, the start of the window at 00:00 in market time, the
        model, and the two values that every status row shares.
    Output: the number of zones without a forecast. Prints one line per zone
        and the status table. The line of a forecast whose model read a
        filled price names the count, the lag and the days. Writes one
        Parquet file per forecast and status.csv with LF line ends into the
        folder of the day, in place of those of an earlier run for the same
        day. No file is deleted: the forecast file of an earlier run stays
        when its zone gets no forecast now. A status cell without a value
        is empty, as every cell from context_start to the forecast groups
        is for a zone that could not be cleaned.
    """
    folder = live_folder(config) / FORECASTS_FOLDER
    day_folder = folder / model.name / experiment / day.isoformat()
    if day_folder.exists():
        print(f"Experiment {experiment}: a run for {day} was made before. This run replaces "
              f"{STATUS_FILE} and every forecast file that it makes. A forecast file of a zone "
              "that gets no forecast now is kept, and its status row says not made.")
    columns = [*FIRST_COLUMNS, *forecast_groups(model), *LAST_COLUMNS]
    lag_days = fill_lag_days(config)
    rows = []
    for zone in ordered_zones(config):
        frame, status = zone_outcome(config, zone, raws[zone.key], experiment, day, first, model)
        if frame is None:
            print(f"{zone.key} {experiment}: no forecast. {status['reason']}")
        else:
            results.write_forecasts(folder, model.name, experiment, day.isoformat(), zone.key,
                                    frame)
            print(f"{zone.key} {experiment}: forecast made, context of "
                  f"{status['context_days']} days.{fill_note(status, lag_days)}")
        rows.append({**dict.fromkeys(columns, ""), "zone": zone.key, **status, **run_values})
    table = pd.DataFrame(rows, columns=columns)
    day_folder.mkdir(parents=True, exist_ok=True)
    text = table.to_csv(index=False, lineterminator="\n")
    (day_folder / STATUS_FILE).write_bytes(text.encode("utf-8"))   # bytes, so no CRLF on Windows
    print(table.to_string(index=False))
    return sum(not row["made"] for row in rows)


def run(config: dict, now: pd.Timestamp, client: EntsoePandasClient,
        model: Chronos2CovModel | None = None) -> int:
    """Download the window of every zone and forecast delivery day D on both tables.

    Input: the config, the time of now with a time zone, an entsoe-py client
        and the model. None builds the model that live.model names.
    Output: the exit code, 0 when every zone has a forecast on both tables,
        else 1. Prints the delivery day and the window, the lines of
        run_experiment and the live folder. With exit code 1 the last line
        says how many of all forecasts, zones times tables, were not made.
        Every zone is downloaded before the first forecast is made. All
        files go under paths.live.
    Raises EntsoeRequestError when a request fails. No forecast is made then.
    """
    market_tz = config["market"]["timezone"]
    settings = config["live"]
    model = build_model(config, settings["model"]) if model is None else model
    day = delivery_day(now, market_tz)
    day_start, day_end = day_bounds(day, market_tz)
    first = window_start(day, model.settings[CONTEXT], market_tz)
    late = after_gate_closure(now, settings["gate_closure_hour"], market_tz)
    folder = live_folder(config)
    print(f"Delivery day {day}. The window starts on {first.date()}, "
          f"{model.settings[CONTEXT]} days before it, at 00:00 market time.")
    if late:
        print(f"This run is after the gate closure of {settings['gate_closure_hour']}:00 market "
              "time on D-1, the origin of the forecast protocol. No price of D is saved or "
              "handed to the model.")
    raws = {zone.key: download_zone(client, zone.key, first, day_start, day_end,
                                    folder / RAW_FOLDER)
            for zone in ordered_zones(config)}
    run_values = {"run_utc": now.tz_convert("UTC").isoformat(), "after_gate_closure": late}
    not_made = sum(run_experiment(config, experiment, raws, day, first, model, run_values)
                   for experiment in EXPERIMENTS)
    print(f"The live files are under {folder}")
    if not_made == 0:
        return 0
    total = len(raws) * len(EXPERIMENTS)
    print(f"{not_made} of {total} forecasts {'was' if not_made == 1 else 'were'} not made. "
          f"See the lines above and {STATUS_FILE}.")
    return 1


def main() -> None:
    """Run the job for tomorrow in market time and end with its exit code.

    A missing token and a failed request end the command with one line and
    exit code 1. The line holds no token and no request URL.
    """
    config = load_config()
    try:
        token = load_token()
    except MissingTokenError as error:
        sys.exit(str(error))
    client = EntsoePandasClient(api_key=token, timeout=config["entsoe"]["timeout_seconds"])
    now = pd.Timestamp.now(tz=config["market"]["timezone"])
    try:
        code = run(config, now, client)
    except EntsoeRequestError as error:
        sys.exit(f"{error} The update job stopped before it made a forecast.")
    sys.exit(code)


if __name__ == "__main__":
    main()
