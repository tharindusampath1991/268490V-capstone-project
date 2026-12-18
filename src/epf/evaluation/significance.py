"""The Diebold-Mariano test of every pair of the models scored on the test days.

Usage, from the repo root:
    .venv\\Scripts\\python -m epf.evaluation.significance --split validation

The command reads daily_{group}.csv under paths.results, the losses per
delivery day that the backtest command has saved, and writes
significance_{group}_{split}.csv and significance_{group}_{split}.md into the
same folder, one pair of files per zone group that has zones in the config,
the core zones first. It prints the text of each Markdown file and the paths
of both files. It runs no model. --split is validation or test, without it
validation.

The models are the names under backtest.test_models of the config. Every
two of them form a pair, in the order of the config. The test is run per
experiment, zone and pair.

The method:
    loss of a day     the daily MAE times the market time units of the day,
                      the sum of the absolute errors in EUR/MWh
    d                 the loss of the first model of a pair minus the loss
                      of the second, one value per delivery day
    statistic         the mean of d divided by the square root of its sample
                      variance (n-1 in the divisor) over the number of days,
                      without an autocovariance term
    p-value           two-sided, from the normal distribution, math.erfc
A positive statistic means that the first model has the higher loss, so the
second model is better. A negative statistic means that the first model is
better. The lag-1 autocorrelation of d is written beside each test, to show
whether the days are related. In the p-value table of the Markdown text a
p-value below SMALLEST_SHOWN is written as <0.0001, never as 0.0000.

Times: the delivery days are in market time, market.timezone of the config,
as text in the daily file.

The files hold no time stamp: no date and no time of the run that wrote them.
So a second run on the same rows writes the same bytes. Both are written as
UTF-8 with LF line ends.
"""

import argparse
import itertools
import math
import sys
from pathlib import Path

import pandas as pd

from epf.config import REPO_ROOT, load_config
from epf.data.splits import TEST, VALIDATION
from epf.evaluation import results, tables
from epf.evaluation.backtest import EXPERIMENTS
from epf.evaluation.firmness import REFERENCE, read_daily, zone_groups

ALPHA = 0.05
BAND_Z = 1.96
PAIR = "Pair"
SMALLEST_SHOWN = 0.0001
CSV_COLUMNS = ["experiment", "split", "zone", "model_a", "model_b", "days", "mae_a", "mae_b",
               "mean_difference", "statistic", "p_value", "lag1_autocorrelation"]


def p_value_text(p_value: float) -> str:
    """Write a p-value for the p-value table: four decimals, below SMALLEST_SHOWN as <0.0001.

    An empty p-value gives an empty text.
    """
    if pd.isna(p_value):
        return ""
    if p_value < SMALLEST_SHOWN:
        return f"<{SMALLEST_SHOWN}"
    return tables.NUMBER_FORMAT.format(p_value)


def model_pairs(models: list[str]) -> list[tuple[str, str]]:
    """Return every two models, in the order of the list."""
    return list(itertools.combinations(models, 2))


def pair_label(model_a: str, model_b: str) -> str:
    """Return the name of a pair as it stands in a table."""
    return f"{model_a} vs {model_b}"


def diebold_mariano(differences: pd.Series) -> tuple[float, float]:
    """Return the Diebold-Mariano statistic and its two-sided p-value.

    Input: the loss differences d of a pair, one value per delivery day.
    Output: the mean of d over the square root of its sample variance (n-1)
        over n, and the p-value of the normal distribution. Both are NaN
        when d has fewer than two values or a variance of zero.
    """
    days = len(differences)
    variance = differences.var(ddof=1) if days >= 2 else 0.0
    if variance == 0:
        return math.nan, math.nan
    statistic = differences.mean() / math.sqrt(variance / days)
    return statistic, math.erfc(abs(statistic) / math.sqrt(2))


def lag1_autocorrelation(differences: pd.Series) -> float:
    """Return the lag-1 autocorrelation of the loss differences of a pair.

    Input: d, one value per delivery day, in the order of the days.
    Output: the sum of the products of each deviation from the mean with the
        one of the day before, divided by the sum of the squared deviations.
        NaN when d has fewer than two values or a variance of zero.
    """
    deviations = (differences - differences.mean()).to_numpy()
    squares = float((deviations ** 2).sum())
    if len(deviations) < 2 or squares == 0:
        return math.nan
    return float((deviations[1:] * deviations[:-1]).sum()) / squares


def band(days: int) -> float:
    """Return the band of the lag-1 autocorrelation of unrelated days: BAND_Z / sqrt(days)."""
    return BAND_Z / math.sqrt(days)


def pair_row(daily_mae: pd.DataFrame, daily_mtus: pd.DataFrame, zone: str, model_a: str,
             model_b: str) -> dict:
    """Return the test of one pair in one zone.

    Input: the two frames of firmness.read_daily, a zone key and the two models.
    Output: one row as a dict with the columns of CSV_COLUMNS without
        experiment and split. The MAE of each model is pooled over the
        market time units of all days, in EUR/MWh.
    Raises ValueError when the two models do not have the same market time
        units on every day.
    """
    mtus = daily_mtus[(model_a, zone)]
    if not mtus.equals(daily_mtus[(model_b, zone)]):
        raise ValueError(f"The models {model_a} and {model_b} do not have the same market time "
                         f"units on every day of the zone {zone}.")
    loss_a = daily_mae[(model_a, zone)] * mtus
    loss_b = daily_mae[(model_b, zone)] * mtus
    differences = loss_a - loss_b
    statistic, p_value = diebold_mariano(differences)
    return {"zone": zone, "model_a": model_a, "model_b": model_b, "days": len(differences),
            "mae_a": loss_a.sum() / mtus.sum(), "mae_b": loss_b.sum() / mtus.sum(),
            "mean_difference": differences.mean(), "statistic": statistic, "p_value": p_value,
            "lag1_autocorrelation": lag1_autocorrelation(differences)}


def pair_rows(daily_mae: pd.DataFrame, daily_mtus: pd.DataFrame, models: list[str],
              zone_keys: list[str]) -> pd.DataFrame:
    """Return the test of every pair of models in every zone.

    Input: the two frames of firmness.read_daily, the models and the zone keys.
    Output: one row per zone and pair, the zones in the order of zone_keys
        and the pairs of model_pairs inside each zone. The columns are
        CSV_COLUMNS without experiment and split.
    Raises ValueError when the two models of a pair do not have the same
        market time units on every day of a zone.
    """
    rows = [pair_row(daily_mae, daily_mtus, zone, model_a, model_b)
            for zone in zone_keys for model_a, model_b in model_pairs(models)]
    return pd.DataFrame(rows, columns=CSV_COLUMNS[2:])


def pair_labels(rows: pd.DataFrame) -> pd.Series:
    """Return the name of the pair of every row."""
    return pd.Series([pair_label(model_a, model_b)
                      for model_a, model_b in zip(rows["model_a"], rows["model_b"])],
                     index=rows.index)


def pair_table(rows: pd.DataFrame, value: str, zone_keys: list[str]) -> pd.DataFrame:
    """Set one value of the tests beside each other, the pairs down and the zones across.

    Input: rows of pair_rows of one experiment, the column to show and the
        zone keys in the order of the columns.
    Output: a frame with the column Pair, then one column per zone key. The
        pairs stand in the order of the rows.
    """
    labelled = rows.assign(**{PAIR: pair_labels(rows)})
    order = labelled[PAIR].drop_duplicates().tolist()
    table = labelled.pivot(index=PAIR, columns="zone", values=value)
    table = table.reindex(index=order, columns=zone_keys)
    return table.rename_axis(columns=None).reset_index()


def p_value_table(rows: pd.DataFrame, zone_keys: list[str]) -> pd.DataFrame:
    """Return the p-value table of the text: pair_table of p_value, the cells by p_value_text."""
    table = pair_table(rows, "p_value", zone_keys)
    table[zone_keys] = table[zone_keys].map(p_value_text)
    return table


def count_table(rows: pd.DataFrame) -> pd.DataFrame:
    """Count per pair the zones where a model is better at the level ALPHA.

    Input: rows of pair_rows of one experiment, with the columns model_a,
        model_b, statistic and p_value.
    Output: a frame with the columns Pair, First better, Second better and
        Not significant, one row per pair in the order of the rows, whole
        numbers. A zone counts as better for the first model when its
        p-value is below ALPHA and its statistic is negative, for the second
        when the statistic is positive. The rest, an empty p-value among
        them, are not significant.
    """
    significant = rows["p_value"] < ALPHA
    better = pd.DataFrame({"First better": significant & (rows["statistic"] < 0),
                           "Second better": significant & (rows["statistic"] > 0)})
    by_pair = better.groupby(pair_labels(rows), sort=False)
    table = by_pair.sum().astype(int)
    table["Not significant"] = by_pair.size() - table["First better"] - table["Second better"]
    return table.rename_axis(PAIR).reset_index()


def significance_rows(config: dict, group: str, zone_keys: list[str], split: str) -> pd.DataFrame:
    """Return the tests of every experiment, zone and pair of one zone group.

    Input: the config, the group name, its zone keys and a split name. The
        models are backtest.test_models of the config.
    Output: the rows of pair_rows for every experiment of EXPERIMENTS, in
        that order, with the columns CSV_COLUMNS.
    Raises FileNotFoundError when the daily file of the group does not
        exist, and ValueError when it lacks a model, a zone or a day, or when
        the two models of a pair do not have the same market time units.
    """
    models = config["backtest"]["test_models"]
    path = results.results_path(REPO_ROOT / config["paths"]["results"], "daily", group)
    parts = []
    for experiment in EXPERIMENTS:
        daily_mae, daily_mtus = read_daily(path, models, zone_keys, experiment, split)
        rows = pair_rows(daily_mae, daily_mtus, models, zone_keys)
        parts.append(rows.assign(experiment=experiment, split=split))
    return pd.concat(parts, ignore_index=True)[CSV_COLUMNS]


def experiment_parts(rows: pd.DataFrame, experiment: str, zone_keys: list[str]) -> list[str]:
    """Return the heading, the tables and the band line of one experiment.

    Input: the rows of significance_rows of one experiment, its name and the
        zone keys in the order of the columns.
    Output: the parts of the text, each a heading, a table or a sentence.
    """
    days = int(rows["days"].iloc[0])
    outside = int((rows["lag1_autocorrelation"].abs() > band(days)).sum())
    return [
        f"## Experiment {experiment}, {days} days",
        "### p-value",
        tables.to_markdown(p_value_table(rows, zone_keys)),
        "### Statistic",
        tables.to_markdown(pair_table(rows, "statistic", zone_keys)),
        "### Lag-1 autocorrelation of d",
        tables.to_markdown(pair_table(rows, "lag1_autocorrelation", zone_keys)),
        f"A test whose value lies outside plus or minus {band(days):.3f} ({BAND_Z} divided by "
        f"the square root of the days) does not fit the assumption that the days are "
        f"unrelated. {outside} of the {len(rows)} tests of this experiment lie outside.",
        f"### Zones with a p-value below {ALPHA}",
        tables.to_markdown(count_table(rows)),
    ]


def notes(tests: int, lag_days: int) -> str:
    """Return the list of notes at the end of the text.

    Input: the number of all tests of the file and the lag in days of the
        reference model.
    """
    lines = [
        f"No p-value is corrected for the number of tests. This file holds {tests} tests.",
        "The normal distribution gives p-values that are a little smaller than Student t with "
        "n-1 degrees of freedom.",
        f"The variance has no autocovariance term. The reference model {REFERENCE} uses the "
        f"price of {lag_days} days before, so the loss differences of a pair with {REFERENCE} "
        f"can be related over several days, and its p-values can be too small.",
        "Zones with nearly the same prices are not independent tests.",
        "The experiments cover the same days, so their tests are not independent of each other.",
    ]
    return "\n".join(f"- {line}" for line in lines)


def significance_text(rows: pd.DataFrame, config: dict, group: str, split: str,
                      zone_keys: list[str]) -> str:
    """Return the Markdown text of the significance file of one zone group and split.

    Input: the rows of significance_rows, the config, the group name, the
        split name and the zone keys in the order of the columns. The models
        are backtest.test_models and the lag of the reference model is
        models.{REFERENCE}.lag_days of the config.
    Output: the whole text of the file, with one line feed at its end.
    """
    models = config["backtest"]["test_models"]
    blocks = [part for experiment in EXPERIMENTS
              for part in experiment_parts(rows[rows["experiment"] == experiment], experiment,
                                           zone_keys)]
    parts = [
        f"# Diebold-Mariano test, {split} days, {group} zones",
        f"This file is written by `python -m epf.evaluation.significance --split {split}` from "
        f"`daily_{group}.csv` and is not edited by hand.",
        f"Models: {', '.join(models)}.",
        "## Method",
        "The test compares two models on the loss of each delivery day. The loss of a day is the "
        "sum of the absolute errors of its market time units, in EUR/MWh.",
        "d is the loss of the first model of a pair minus the loss of the second, per day. The "
        "statistic is the mean of d divided by the square root of its sample variance over the "
        "number of days. The variance has n-1 in its divisor and no autocovariance term.",
        "The p-value is two-sided and comes from the normal distribution. The null hypothesis "
        "is that both models have the same expected loss.",
        "A positive statistic means that the first model has the higher loss, so the second "
        "model is better. A negative statistic means that the first model is better.",
        *blocks,
        "## Notes",
        notes(len(rows), config["models"][REFERENCE]["lag_days"]),
    ]
    return "\n\n".join(parts) + "\n"


def csv_text(rows: pd.DataFrame) -> str:
    """Return the rows as CSV text with LF line ends and no index."""
    return rows.to_csv(index=False, lineterminator="\n")


def output_paths(config: dict, group: str, split: str) -> tuple[Path, Path]:
    """Return the CSV file and the Markdown file of one zone group and split, under paths.results."""
    folder = REPO_ROOT / config["paths"]["results"]
    name = f"significance_{group}_{split}"
    return folder / f"{name}.csv", folder / f"{name}.md"


def run(config: dict, split: str) -> None:
    """Write the significance files of every zone group that has zones, the core zones first.

    Input: the config dictionary and a split name, VALIDATION or TEST.
    Output: nothing. Writes significance_{group}_{split}.csv and .md under
        paths.results and prints the text and both paths. Every text is
        built before the first file is written. Ends with one line and
        writes no file when a daily file does not exist, lacks a model, a
        zone or a day, or holds two models of a pair with other market time
        units on a day.
    """
    try:
        built = {}
        for group, zone_keys in zone_groups(config).items():
            rows = significance_rows(config, group, zone_keys, split)
            built[group] = (csv_text(rows), significance_text(rows, config, group, split,
                                                              zone_keys))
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
    """Read the split from the command line and write the significance files of the project config."""
    parser = argparse.ArgumentParser(
        description="Run the Diebold-Mariano test of every pair of the models on the test days.")
    parser.add_argument("--split", choices=[VALIDATION, TEST], default=VALIDATION)
    arguments = parser.parse_args()
    run(load_config(), arguments.split)


if __name__ == "__main__":
    main()
