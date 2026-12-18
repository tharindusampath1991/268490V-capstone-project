"""The absolute error of every model under backtest.test_models, cut into slices.

Usage, from the repo root:
    .venv\\Scripts\\python -m epf.evaluation.slices --split validation

The command reads the forecast files under paths.forecasts, forecast and
actual price per market time unit, and the price column of the processed
tables under paths.processed. It writes slices_{group}_{split}.csv and
slices_{group}_{split}.md under paths.results, one pair of files per zone
group that has zones in the config, the core zones first. It prints the text
of each Markdown file and the paths of both files. It runs no model. --split
is validation or test, without it validation.

The models are the names under backtest.test_models of the config. A market
time unit can be in more than one slice:
    all        every unit of the split
    spike      the price is above the mean plus eda.spike_sd sample standard
               deviations of the prices of the eda.spike_window_days days
               before it, counted in units of the table of the experiment
               (docs/DECISIONS.md, entry 38). The window may reach back
               before the first day of the split
    negative   the price is below zero. A price of zero is not negative
    weekend    the unit starts on a Saturday or a Sunday
    holiday    the unit starts on a holiday date of the country of the zone,
               on any weekday
    hour N     the unit starts in hour N of the day, N from 0 to 23

Per experiment, slice, zone and model the CSV file holds the units of the
slice, the MAE on them and the relative MAE: the MAE of the model divided by
the MAE of the reference model on the same units. A slice without a unit has
an empty MAE and relative MAE. When the MAE of the reference model is zero,
the relative MAE is empty for every model. Prices and errors are in EUR/MWh.

Times: every index is UTC. Days, weekdays and hours are in market time,
market.timezone of the config.

The files hold no time stamp: no date and no time of the run that wrote them.
So a second run on the same files writes the same bytes. Both are written as
UTF-8 with LF line ends.
"""

import argparse
import math
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from epf.config import REPO_ROOT, load_config, ordered_zones
from epf.data.splits import TEST, VALIDATION, split_range
from epf.eda.price_stats import negative_flags, spike_flags
from epf.evaluation.backtest import ACTUAL, EXPERIMENTS, FORECAST, MakeIndex, zone_holidays
from epf.evaluation.firmness import (
    REFERENCE,
    Scored,
    absolute_errors,
    read_prices,
    read_scored,
    split_index,
    with_reference,
    zone_groups,
)
from epf.evaluation.tables import relative_mae_table, to_markdown

ALL, SPIKE, NEGATIVE, WEEKEND, HOLIDAY = "all", "spike", "negative", "weekend", "holiday"
NAMED = [ALL, SPIKE, NEGATIVE, WEEKEND, HOLIDAY]
HOURS = [f"hour {hour}" for hour in range(24)]
SLICES = [*NAMED, *HOURS]
SATURDAY = 5
SLICE = "Slice"
HOUR = "Hour"
CSV_COLUMNS = ["experiment", "split", "slice", "zone", "model", "mtus", "mae", "relative_mae"]


def units_per_day(make_index: MakeIndex) -> int:
    """Return the number of units that make_index gives for 24 hours from a UTC timestamp.

    Input: hourly_index or quarter_hour_index of epf.data.market_time.
    Output: the units of a day without a clock change.
    """
    start = pd.Timestamp(0, tz="UTC")
    return len(make_index(start, start + timedelta(days=1)))


def slice_flags(price: pd.Series, index: pd.DatetimeIndex, holidays: frozenset[date],
                market_tz: str, window: int, sd: float) -> pd.DataFrame:
    """Mark the slices of every market time unit of a split.

    Input: the prices of one zone in EUR/MWh with a UTC index, the history
        before the split among them, the units of the split as a UTC index,
        the holiday dates of the zone, the market time zone, the spike
        window in units and the number of standard deviations of a spike.
    Output: index down, one True/False column per name of SLICES. The spike
        flag is computed on the whole price series and then cut to index. A
        unit without a price is in no spike and no negative slice.
    """
    local = index.tz_convert(market_tz)
    columns = {
        ALL: [True] * len(index),
        SPIKE: spike_flags(price, window, sd).reindex(index, fill_value=False),
        NEGATIVE: negative_flags(price).reindex(index, fill_value=False),
        WEEKEND: local.dayofweek >= SATURDAY,
        HOLIDAY: [day in holidays for day in local.date],
    }
    columns.update({name: local.hour == hour for hour, name in enumerate(HOURS)})
    return pd.DataFrame({name: pd.Series(values, index=index, dtype=bool)
                         for name, values in columns.items()})


def check_index(scored: Scored, flags: dict[str, pd.DataFrame], models: list[str],
                zone_keys: list[str]) -> None:
    """Raise ValueError when a forecast file does not fit the flags of its zone.

    Input: the forecast files, the flags of zone_flags, the models with the
        reference model among them, and the zone keys.
    A file does not fit when its index is not the index of the flags, or
    when its forecast or actual column holds an empty value, since a mean
    would then skip a unit that mtus counts.
    """
    for zone in zone_keys:
        for model in models:
            frame = scored[(model, zone)]
            if not frame.index.equals(flags[zone].index):
                raise ValueError(f"The forecast file of the model {model} in the zone {zone} "
                                 f"does not hold exactly the market time units of the split.")
            if frame[[FORECAST, ACTUAL]].isna().any().any():
                raise ValueError(f"The forecast file of the model {model} in the zone {zone} "
                                 f"holds an empty forecast or actual price.")


def slice_row(errors: pd.Series, reference_errors: pd.Series, flags: pd.Series) -> dict:
    """Return the units, the MAE and the relative MAE of one slice, zone and model.

    Input: the absolute errors of the model and of the reference model in
        EUR/MWh, and the flags of the slice, all with the same UTC index.
    Output: a dict with mtus, mae and relative_mae. mae and relative_mae are
        NaN when the slice has no unit, relative_mae also when the MAE of the
        reference model is zero.
    """
    mtus = int(flags.sum())
    if mtus == 0:
        return {"mtus": 0, "mae": math.nan, "relative_mae": math.nan}
    mae = float(errors[flags].mean())
    reference_mae = float(reference_errors[flags].mean())
    relative = mae / reference_mae if reference_mae != 0 else math.nan
    return {"mtus": mtus, "mae": mae, "relative_mae": relative}


def slice_rows(scored: Scored, flags: dict[str, pd.DataFrame], models: list[str],
               zone_keys: list[str]) -> pd.DataFrame:
    """Return the units, the MAE and the relative MAE of every slice, zone and model.

    Input: the forecast files of the models and of the reference model, the
        flags of slice_flags per zone, the models and the zone keys.
    Output: the columns slice, zone, model, mtus, mae and relative_mae. The
        slices stand in the order of SLICES, then the zones in the order of
        zone_keys, then the models in the order of models. MAE in EUR/MWh.
    Raises ValueError when the index of a forecast file is not the index of
        the flags of its zone, or when the file holds an empty forecast or
        actual price.
    """
    check_index(scored, flags, with_reference(models), zone_keys)
    errors = {pair: absolute_errors(frame) for pair, frame in scored.items()}
    rows = [{"slice": name, "zone": zone, "model": model,
             **slice_row(errors[(model, zone)], errors[(REFERENCE, zone)], flags[zone][name])}
            for name in SLICES for zone in zone_keys for model in models]
    return pd.DataFrame(rows, columns=CSV_COLUMNS[2:])


def units_table(rows: pd.DataFrame, zone_keys: list[str]) -> pd.DataFrame:
    """Return the market time units of the five named slices per zone.

    Input: rows of slice_rows of one experiment and the zone keys in the
        order of the columns.
    Output: a frame with the column Slice, then one column per zone key,
        one row per name of NAMED, whole numbers.
    """
    named = rows[rows["slice"].isin(NAMED)].drop_duplicates(["slice", "zone"])
    table = named.pivot(index="slice", columns="zone", values="mtus")
    table = table.reindex(index=NAMED, columns=zone_keys).astype(int)
    return table.rename_axis(index=SLICE, columns=None).reset_index()


def slice_table(rows: pd.DataFrame, name: str, zone_keys: list[str]) -> pd.DataFrame:
    """Return the relative MAE table of one slice: tables.relative_mae_table on its rows.

    Input: rows of slice_rows of one experiment, the name of the slice and
        the zone keys in the order of the columns.
    Output: the columns Model, one per zone key and Mean. The models are
        sorted by their mean, the lowest first. The mean is empty when a
        zone is empty.
    """
    return relative_mae_table(rows[rows["slice"] == name], zone_keys)


def hour_table(rows: pd.DataFrame, models: list[str], zone_keys: list[str]) -> pd.DataFrame:
    """Return the relative MAE per hour of the day and model, as the mean over the zones.

    Input: rows of slice_rows of one experiment, the models in the order of
        the columns and the zone keys.
    Output: the column Hour with 0 to 23, the hour of the day in market
        time, then one column per model. A value is empty when a zone is
        empty in that hour.
    """
    values = rows.set_index(["slice", "model", "zone"])["relative_mae"].sort_index()
    means = {model: [values.loc[(name, model)].reindex(zone_keys).mean(skipna=False)
                     for name in HOURS] for model in models}
    return pd.DataFrame({HOUR: range(len(HOURS)), **means})


def zone_flags(config: dict, zone_keys: list[str], experiment: str,
               split: str) -> dict[str, pd.DataFrame]:
    """Return the flags of the market time units of a split for every zone.

    Input: the config, the zone keys, an experiment name and a split name.
        The spike window is eda.spike_window_days times the units of a day
        of the table of the experiment, the number of standard deviations
        eda.spike_sd. The holiday dates are those of the country of each zone.
    Output: zone key to the frame of slice_flags, with the UTC index of the
        units of the split.
    """
    _, make_index = EXPERIMENTS[experiment]
    window = config["eda"]["spike_window_days"] * units_per_day(make_index)
    prices = read_prices(config, zone_keys, experiment, split)
    index = split_index(config, experiment, split)
    zones = {zone.key: zone for zone in ordered_zones(config)}
    return {key: slice_flags(prices[key], index,
                             zone_holidays(zones[key], *split_range(config, split)),
                             config["market"]["timezone"], window, config["eda"]["spike_sd"])
            for key in zone_keys}


def all_rows(config: dict, group: str, zone_keys: list[str], split: str) -> pd.DataFrame:
    """Return the rows of every experiment, slice, zone and model of one zone group.

    Input: the config, the group name, its zone keys and a split name. The
        models are backtest.test_models of the config.
    Output: the rows of slice_rows for every experiment of EXPERIMENTS, in
        that order, with the columns CSV_COLUMNS. The group name is not used
        for reading, since the forecast files are per zone.
    Raises FileNotFoundError when a forecast file does not exist, and
        ValueError when its index is not the units of the split or it holds
        an empty forecast or actual price.
    """
    models = config["backtest"]["test_models"]
    parts = []
    for experiment in EXPERIMENTS:
        scored = read_scored(config, with_reference(models), zone_keys, experiment, split)
        flags = zone_flags(config, zone_keys, experiment, split)
        rows = slice_rows(scored, flags, models, zone_keys)
        parts.append(rows.assign(experiment=experiment, split=split))
    return pd.concat(parts, ignore_index=True)[CSV_COLUMNS]


def experiment_parts(rows: pd.DataFrame, experiment: str, models: list[str],
                     zone_keys: list[str]) -> list[str]:
    """Return the heading and the tables of one experiment.

    Input: the rows of all_rows of one experiment, its name, the models in
        the order of the columns of the hour table and the zone keys in the
        order of the columns.
    Output: the parts of the text, each a heading or a table.
    """
    parts = [f"## Experiment {experiment}", "### Market time units per slice",
             to_markdown(units_table(rows, zone_keys))]
    for name in NAMED:
        parts += [f"### Relative MAE, {name}", to_markdown(slice_table(rows, name, zone_keys))]
    return parts + ["### Relative MAE by hour of the day, mean over the zones",
                    to_markdown(hour_table(rows, models, zone_keys))]


def rules(sd: float, days: int) -> str:
    """Return the list of the rules of the slices, with the spike numbers of the config."""
    lines = [
        "all: every market time unit of the split.",
        f"spike: the actual price is above the mean plus {sd} standard deviations of the prices "
        f"of the {days} days before it, in the table of the experiment (docs/DECISIONS.md, "
        f"entry 38).",
        "negative: the actual price is below zero. A price of zero is not negative.",
        "weekend: the unit starts on a Saturday or Sunday in market time.",
        "holiday: the unit starts on a holiday of the country of the zone, on any weekday.",
        "hour: the hour of the day in market time in which the unit starts.",
    ]
    return "\n".join(f"- {line}" for line in lines)


def notes(lag_days: int) -> str:
    """Return the notes at the end of the text, with the lag of the reference model in days."""
    lines = [
        "The spike and the negative slice are picked by the realised price, which no forecast "
        "knows in advance.",
        f"The reference model {REFERENCE} repeats the price of {lag_days} days before, so it is "
        f"weak on spikes by its construction.",
        "A slice with few units gives a noisy value. The first table of each experiment shows "
        "the units.",
        "The hour values of each zone stand in the CSV file.",
    ]
    return "\n".join(f"- {line}" for line in lines)


def slices_text(rows: pd.DataFrame, config: dict, group: str, split: str,
                zone_keys: list[str]) -> str:
    """Return the Markdown text of the slices file of one zone group and split.

    Input: the rows of all_rows, the config, the group name, the split name
        and the zone keys in the order of the columns. The models are
        backtest.test_models, the spike numbers eda.spike_sd and
        eda.spike_window_days, and the lag of the reference model is
        models.{REFERENCE}.lag_days of the config.
    Output: the whole text of the file, with one line feed at its end.
    """
    models = config["backtest"]["test_models"]
    blocks = [part for experiment in EXPERIMENTS
              for part in experiment_parts(rows[rows["experiment"] == experiment], experiment,
                                           models, zone_keys)]
    parts = [
        f"# Error slices, {split} days, {group} zones",
        f"This file is written by `python -m epf.evaluation.slices --split {split}` from the "
        f"forecast files and the price tables and is not edited by hand.",
        f"Models: {', '.join(models)}.",
        "## Rules",
        rules(config["eda"]["spike_sd"], config["eda"]["spike_window_days"]),
        f"A unit can be in more than one slice. The relative MAE is the MAE of a model divided "
        f"by the MAE of {REFERENCE} on the same units, and lower is better. An empty cell means "
        f"that the slice has no unit in that zone, or that the MAE of {REFERENCE} is zero there. "
        f"A mean is empty when one zone has an empty cell.",
        *blocks,
        "## Notes",
        notes(config["models"][REFERENCE]["lag_days"]),
    ]
    return "\n\n".join(parts) + "\n"


def csv_text(rows: pd.DataFrame) -> str:
    """Return the rows as CSV text with LF line ends and no index."""
    return rows.to_csv(index=False, lineterminator="\n")


def output_paths(config: dict, group: str, split: str) -> tuple[Path, Path]:
    """Return the CSV file and the Markdown file of one zone group and split, under paths.results."""
    folder = REPO_ROOT / config["paths"]["results"]
    name = f"slices_{group}_{split}"
    return folder / f"{name}.csv", folder / f"{name}.md"


def run(config: dict, split: str) -> None:
    """Write the slices files of every zone group that has zones, the core zones first.

    Input: the config dictionary and a split name, VALIDATION or TEST.
    Output: nothing. Writes slices_{group}_{split}.csv and .md under
        paths.results and prints the text and both paths. Every text is
        built before the first file is written. Ends with one line and
        writes no file when a forecast file does not exist, does not hold
        exactly the market time units of the split or holds an empty value.
    """
    try:
        built = {}
        for group, zone_keys in zone_groups(config).items():
            rows = all_rows(config, group, zone_keys, split)
            built[group] = (csv_text(rows), slices_text(rows, config, group, split, zone_keys))
    except (FileNotFoundError, ValueError) as error:
        sys.exit(str(error))
    for group, (rows_text, text) in built.items():
        csv_path, text_path = output_paths(config, group, split)
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        csv_path.write_bytes(rows_text.encode("utf-8"))   # bytes, so that Windows writes no CRLF
        text_path.write_bytes(text.encode("utf-8"))
        print(text)
        print(f"Wrote {csv_path}")
        print(f"Wrote {text_path}")


def main() -> None:
    """Read the split from the command line and write the slices files of the project config."""
    parser = argparse.ArgumentParser(
        description="Cut the absolute error of the models under backtest.test_models into "
                    "slices.")
    parser.add_argument("--split", choices=[VALIDATION, TEST], default=VALIDATION)
    arguments = parser.parse_args()
    run(load_config(), arguments.split)


if __name__ == "__main__":
    main()
