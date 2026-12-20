"""Write the two comparison figures and print the numbers behind them.

Usage, from the repo root:
    .venv\\Scripts\\python -m epf.evaluation.comparison_figures

The command only reads. It runs no model. It writes one PNG per entry of
FIGURES to paths.figures, for the core zones and the models under
backtest.test_models of the config:
    results_relative_mae    the relative MAE of every model per zone and the
                            mean over the zones, one panel per pair of
                            comparison.RUNS. Read from backtest_core.csv, the
                            newest row per model, run and zone
    results_forecast_week   the actual price and the forecast of the
                            reference model and of the models under
                            comparison.week_models, at most
                            comparison_plots.WEEK_LIMIT beside the
                            reference, over one week, one panel per zone.
                            Read from the forecast files of experiment H on
                            the test days

The week is picked by the calendar and not by a result: the first whole week
from Monday to Sunday inside the test days, the same days in every zone.

Each figure has a function that reads and a function that draws. The first
takes the config. The second takes the config and what the first has read,
returns the tables behind the figure and the figure, and writes a PNG when a
path is given. The command reads for both figures before it writes a file.
When a file to read does not exist or does not fit, it ends with one line
and writes nothing.

Prices are in EUR/MWh. The index of a forecast file is UTC. Delivery days,
weekdays and the printed hours are in market time, market.timezone of the
config.
"""

import sys
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure

from epf.config import REPO_ROOT, load_config, ordered_zones
from epf.data.market_time import delivery_days
from epf.data.splits import TEST, split_range
from epf.eda.price_stats import TIME_FORMAT
from epf.evaluation import comparison_plots as plots
from epf.evaluation import tables
from epf.evaluation.backtest import ACTUAL, DAY_FORMAT, FORECAST
from epf.evaluation.comparison import RUNS
from epf.evaluation.firmness import REFERENCE, Scored, read_scored

CORE = "core"
WEEK_EXPERIMENT = "H"   # a key of backtest.EXPERIMENTS: the hourly table
MONDAY = 0              # the number pandas gives to a Monday
DAYS_PER_WEEK = 7
ZONE = "Zone"

Days = list[tuple[pd.Timestamp, pd.Timestamp]]   # (day start, next day start) per delivery day
RunTables = dict[tuple[str, str], pd.DataFrame]   # (split, experiment) to the table of the run
Weeks = dict[str, pd.DataFrame]                   # zone key to its week frame
Tables = dict[str, pd.DataFrame]                  # heading to a table that is printed


def core_zone_keys(config: dict) -> list[str]:
    """Return the keys of the core zones, in the order of the config."""
    return [zone.key for zone in ordered_zones(config) if zone.group == CORE]


def first_whole_week(days: Days) -> Days:
    """Return the first seven delivery days in a row that start on a Monday.

    Input: the delivery days of a split in order, one after the other, as
        market_time.delivery_days returns them. Each is a pair of 00:00
        market time on the day and 00:00 on the day after.
    Output: the seven pairs from the first Monday that has six days after it.
    Raises ValueError when the days hold no such week.
    """
    for place, (day_start, _) in enumerate(days):
        if day_start.weekday() == MONDAY and place + DAYS_PER_WEEK <= len(days):
            return days[place:place + DAYS_PER_WEEK]
    raise ValueError(f"The {len(days)} delivery days hold no whole week from Monday to Sunday.")


def week_frame(scored: Scored, models: list[str], zone_key: str, start: pd.Timestamp,
               end: pd.Timestamp) -> pd.DataFrame:
    """Set the actual price and the forecast of every model of one zone beside each other.

    Input: the forecast files of firmness.read_scored, the model names, a
        zone key and the week as [start, end), both 00:00 market time.
    Output: a frame with a UTC index, the column actual and one column per
        model, in EUR/MWh, with the market time units of the week only.
    Raises ValueError when the actual prices of the zone are not equal in
        the files of all models, or when the files hold no market time unit
        of the week.
    """
    actual = scored[(models[0], zone_key)][ACTUAL]
    for model in models[1:]:
        if not scored[(model, zone_key)][ACTUAL].equals(actual):
            raise ValueError(f"The actual prices of {zone_key} differ between the forecast "
                             f"files of {models[0]} and {model}.")
    frame = pd.DataFrame({ACTUAL: actual,
                          **{model: scored[(model, zone_key)][FORECAST] for model in models}})
    week = frame[(frame.index >= start) & (frame.index < end)]
    if week.empty:
        raise ValueError(f"The forecast files of {zone_key} hold no market time unit of the week.")
    return week


def week_summary(weeks: Weeks, market_tz: str) -> pd.DataFrame:
    """Return per zone the hours of its week frame, the first and last hour and the empty values.

    Input: the frame of week_frame by zone, and the market time zone.
    Output: one row per zone. first_hour and last_hour are in market time.
        empty_values counts the empty cells of all columns of the frame.
    """
    rows = [{ZONE: zone, "hours": len(frame),
             "first_hour": frame.index[0].tz_convert(market_tz).strftime(TIME_FORMAT),
             "last_hour": frame.index[-1].tz_convert(market_tz).strftime(TIME_FORMAT),
             "empty_values": int(frame.isna().sum().sum())}
            for zone, frame in weeks.items()]
    return pd.DataFrame(rows)


def week_of_test_days(config: dict) -> Days:
    """Return the first whole week from Monday to Sunday inside the test days of the config."""
    return first_whole_week(delivery_days(*split_range(config, TEST)))


def read_run_tables(config: dict) -> RunTables:
    """Read the relative MAE table of every pair of comparison.RUNS, for the core zones.

    Input: the config dictionary. The models are backtest.test_models.
    Output: (split, experiment) to the frame of tables.group_table.
    Raises FileNotFoundError when backtest_core.csv does not exist, and
        ValueError when it holds no row for a pair of RUNS, or none of a model.
    """
    models = config["backtest"]["test_models"]
    zone_keys = core_zone_keys(config)
    return {(split, experiment): tables.group_table(config, CORE, zone_keys, experiment, split,
                                                    models)[0]
            for experiment, split in RUNS}


def week_models(config: dict) -> list[str]:
    """Return the models that the forecast week shows beside REFERENCE: comparison.week_models.

    Input: the config dictionary.
    Output: the model names in the order of the config.
    Raises ValueError when the config has no comparison.week_models, or the
        list holds no name, more than plots.WEEK_LIMIT names, REFERENCE, a
        name twice, or a name that is not under backtest.test_models.
    """
    models = config.get("comparison", {}).get("week_models")
    if models is None:
        raise ValueError("The config has no comparison.week_models, the models of the "
                         "forecast week.")
    if not 1 <= len(models) <= plots.WEEK_LIMIT:
        raise ValueError(f"The forecast week shows 1 to {plots.WEEK_LIMIT} models beside "
                         f"{REFERENCE}, and comparison.week_models holds {len(models)}: {models}.")
    if REFERENCE in models:
        raise ValueError(f"comparison.week_models names {REFERENCE}, which the forecast week "
                         f"always shows: {models}.")
    repeated = sorted({model for model in models if models.count(model) > 1})
    if repeated:
        raise ValueError(f"comparison.week_models names a model more than once: {repeated}.")
    outside = [model for model in models if model not in config["backtest"]["test_models"]]
    if outside:
        raise ValueError(f"comparison.week_models names models that are not under "
                         f"backtest.test_models: {outside}.")
    return models


def week_figure_models(config: dict) -> list[str]:
    """Return REFERENCE and the models of week_models, in the order of backtest.test_models.

    Input: the config dictionary.
    Output: the model names that the forecast week draws, in the order of
        the legend.
    Raises ValueError when week_models refuses the list.
    """
    shown = week_models(config)
    return [model for model in config["backtest"]["test_models"]
            if model == REFERENCE or model in shown]


def read_week_frames(config: dict) -> Weeks:
    """Read the forecast files of experiment H on the test days and keep the week of each zone.

    Input: the config dictionary. The models are those of week_figure_models.
    Output: core zone key to the frame of week_frame, for the week of
        week_of_test_days.
    Raises FileNotFoundError when a forecast file does not exist, and
        ValueError when week_models refuses the list, the test days hold no
        whole week, the actual prices of a zone differ between the models,
        or the files of a zone hold no market time unit of the week.
    """
    models = week_figure_models(config)
    zone_keys = core_zone_keys(config)
    week = week_of_test_days(config)
    scored = read_scored(config, models, zone_keys, WEEK_EXPERIMENT, TEST)
    return {zone: week_frame(scored, models, zone, week[0][0], week[-1][1]) for zone in zone_keys}


def relative_mae(config: dict, by_run: RunTables,
                 path: Path | None = None) -> tuple[Tables, Figure]:
    """Draw the relative MAE of every model per core zone, from the tables of read_run_tables."""
    behind = {f"Relative MAE, experiment {experiment}, {split} days": table
              for (split, experiment), table in by_run.items()}
    colours = plots.model_colours(config["backtest"]["test_models"], REFERENCE)
    return behind, plots.plot_relative_mae(by_run, REFERENCE, colours, path)


def forecast_week(config: dict, weeks: Weeks, path: Path | None = None) -> tuple[Tables, Figure]:
    """Draw the actual price and the forecasts of the week, from the frames of read_week_frames.

    The forecasts are those of experiment H, of REFERENCE and the models of
    week_models, in the order of backtest.test_models. Each model has the
    colour that model_colours gives it in that order, as in the relative MAE
    figure. The week runs from
    00:00 market time on its Monday to 00:00 on the Monday after.
    """
    market_tz = config["market"]["timezone"]
    week = week_of_test_days(config)
    days = f"{week[0][0].strftime(DAY_FORMAT)} to {week[-1][0].strftime(DAY_FORMAT)}"
    heading = f"Forecast week {days}, experiment {WEEK_EXPERIMENT}, {TEST} days"
    title = f"Actual price and forecasts, experiment {WEEK_EXPERIMENT}, {TEST} days, {days}"
    note = (f"The week is picked by the calendar: the first whole week from Monday to Sunday "
            f"inside the {TEST} days, {days}.\nEvery zone has its own price axis. Price levels "
            f"are not compared between zones. The days are days in market time, {market_tz}.")
    colours = plots.model_colours(config["backtest"]["test_models"], REFERENCE)
    shown = {model: colours[model] for model in week_figure_models(config)}
    figure = plots.plot_forecast_week(weeks, shown, market_tz, title, note, path)
    return {heading: week_summary(weeks, market_tz)}, figure


FIGURES = {
    "results_relative_mae": (read_run_tables, relative_mae),
    "results_forecast_week": (read_week_frames, forecast_week),
}


def run(config: dict) -> None:
    """Write every figure of FIGURES and print the tables behind it.

    Input: the config dictionary.
    Output: nothing. Writes the PNG files to paths.figures and prints each
        table as Markdown, a relative MAE with four decimals. Everything is
        read before the first file is written. Ends with one line and writes
        no file when a results file or a forecast file does not exist, or a
        reading function raises ValueError, as it does for a refused
        comparison.week_models.
    """
    try:
        inputs = {name: read(config) for name, (read, _) in FIGURES.items()}
    except (FileNotFoundError, ValueError) as error:
        sys.exit(str(error))
    folder = REPO_ROOT / config["paths"]["figures"]
    folder.mkdir(parents=True, exist_ok=True)
    for name, (_, draw) in FIGURES.items():
        path = folder / f"{name}.png"
        print(f"\n===== {name} =====")
        behind, figure = draw(config, inputs[name], path)
        for heading, table in behind.items():
            print(f"\n{heading}\n\n{tables.to_markdown(table)}")
        plt.close(figure)
        print(f"\nWrote {path}")


def main() -> None:
    """Write the comparison figures of the project config."""
    matplotlib.use("Agg")   # draws to files, so no window opens
    run(load_config())


if __name__ == "__main__":
    main()
