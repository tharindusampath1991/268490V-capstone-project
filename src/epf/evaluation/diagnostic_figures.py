"""Draw the significance heat map and the slices bar charts of one split.

Usage, from the repo root:
    .venv\\Scripts\\python -m epf.evaluation.diagnostic_figures --split validation

The command reads two files under paths.results that other commands wrote,
significance_core_{split}.csv of epf.evaluation.significance and
slices_core_{split}.csv of epf.evaluation.slices, and nothing else. It runs
no model. It writes to paths.figures:
    results_significance_{split}       the Diebold-Mariano test of every pair
                                       of models and core zone, one panel per
                                       experiment
    results_slices_{experiment}_{split}  the relative MAE of every model on the
                                       five named slices, one panel per core
                                       zone, one figure per experiment
--split is validation or test, without it validation.

The models and their order are backtest.test_models of the config, the core
zones and their order those of the config. Both files are read and the
colours are given before the first PNG is written. When a file does not
exist, does not have its columns or lacks a row that a figure needs (per
experiment and core zone every pair of models, or every model on every
named slice), or when the models are more than the colours, the command
ends with one line and writes no file.
"""

import argparse
import sys
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd

from epf.config import REPO_ROOT, load_config
from epf.data.splits import TEST, VALIDATION
from epf.evaluation import diagnostic_plots as plots
from epf.evaluation import significance, slices
from epf.evaluation.backtest import EXPERIMENTS
from epf.evaluation.comparison_plots import model_colours
from epf.evaluation.firmness import REFERENCE, zone_groups
from epf.evaluation.results import read_rows

CORE = "core"
SIGNIFICANCE_KEY = ["experiment", "zone", "model_a", "model_b"]
SLICES_KEY = ["experiment", "zone", "model", "slice"]


def significance_panels(rows: pd.DataFrame,
                        zone_keys: list[str]) -> dict[str, tuple[pd.DataFrame, pd.DataFrame]]:
    """Set the statistic and the p-value of the tests beside each other, per experiment.

    Input: the rows of a significance CSV file and the zone keys in the
        order of the columns.
    Output: experiment to (statistic table, p-value table), in the order of
        EXPERIMENTS. Both have the pair labels as index, in the order of the
        rows, and one column per zone key.
    """
    panels = {}
    for experiment in EXPERIMENTS:
        part = rows[rows["experiment"] == experiment]
        panels[experiment] = tuple(
            significance.pair_table(part, value, zone_keys).set_index(significance.PAIR)
            for value in ["statistic", "p_value"])
    return panels


def slice_panels(rows: pd.DataFrame, experiment: str, models: list[str],
                 zone_keys: list[str]) -> dict[str, pd.DataFrame]:
    """Set the relative MAE of the named slices beside each other, per zone.

    Input: the rows of a slices CSV file, an experiment name, the models in
        the order of the columns and the zone keys.
    Output: zone key to a frame with the slices of slices.NAMED as index, in
        that order, and one column per model. An empty relative MAE stays
        empty.
    """
    part = rows[(rows["experiment"] == experiment) & rows["slice"].isin(slices.NAMED)]
    panels = {}
    for zone in zone_keys:
        table = part[part["zone"] == zone].pivot(index="slice", columns="model",
                                                 values="relative_mae")
        panels[zone] = table.reindex(index=slices.NAMED, columns=models).rename_axis(
            index=None, columns=None)
    return panels


def figure_paths(config: dict, split: str) -> dict[str, Path]:
    """Return the PNG file of every figure of a split under paths.figures, by figure name.

    The heat map comes first, then one bar chart per experiment of EXPERIMENTS.
    """
    folder = REPO_ROOT / config["paths"]["figures"]
    names = [f"results_significance_{split}",
             *[f"results_slices_{experiment}_{split}" for experiment in EXPERIMENTS]]
    return {name: folder / f"{name}.png" for name in names}


def read_file(path: Path, columns: list[str]) -> pd.DataFrame:
    """Read a CSV file of the significance or the slices command through results.read_rows.

    Raises FileNotFoundError when the file does not exist and ValueError when
        its columns are not the columns given.
    """
    if not path.exists():
        raise FileNotFoundError(f"The file {path} does not exist.")
    rows = read_rows(path)
    if list(rows.columns) != columns:
        raise ValueError(f"The file {path} does not have the columns {columns}.")
    return rows


def significance_keys(models: list[str], zone_keys: list[str]) -> list[tuple[str, ...]]:
    """Return the rows a significance file must hold, as values of SIGNIFICANCE_KEY.

    One per experiment of EXPERIMENTS, zone key and pair of significance.model_pairs.
    """
    return [(experiment, zone, model_a, model_b) for experiment in EXPERIMENTS
            for zone in zone_keys for model_a, model_b in significance.model_pairs(models)]


def slice_keys(models: list[str], zone_keys: list[str]) -> list[tuple[str, ...]]:
    """Return the rows a slices file must hold, as values of SLICES_KEY.

    One per experiment of EXPERIMENTS, zone key, model and slice of slices.NAMED.
    """
    return [(experiment, zone, model, name) for experiment in EXPERIMENTS
            for zone in zone_keys for model in models for name in slices.NAMED]


def check_rows(rows: pd.DataFrame, path: Path, columns: list[str],
               expected: list[tuple[str, ...]]) -> None:
    """Raise ValueError when a CSV file lacks a row that a figure needs.

    Input: the rows of the file, its path, the key columns and the key
        values of every row that must be there, from significance_keys or
        slice_keys. The message names the file and the first missing key.
    """
    found = set(rows[columns].itertuples(index=False, name=None))
    for key in expected:
        if key not in found:
            missing = ", ".join(f"{column} {value}" for column, value in zip(columns, key))
            raise ValueError(f"The file {path} has no row of {missing}.")


def significance_note(alpha: float) -> str:
    """Return the note under the heat map, with the level alpha."""
    return (f"Text: the two-sided p-value of the Diebold-Mariano test of the pair in the zone. "
            f"A cell has colour only where the p-value is below {alpha}.\n"
            f"Blue: the second model of the pair has the lower loss. Orange: the first model has "
            f"the lower loss. A cell without text has no p-value.")


def slices_note(split: str) -> str:
    """Return the note under a bar chart, with the Markdown file of the hours and the units."""
    hours_file = f"slices_{CORE}_{split}.md"
    return (f"Relative MAE: the MAE of a model on the market time units of a slice divided by "
            f"the MAE of {REFERENCE} on the same units. Lower is better. The line at 1 is "
            f"{REFERENCE}.\nThe value axis is logarithmic. A bar starts at the line at 1. A bar "
            f"that goes down is better than {REFERENCE}, and a bar that goes up is worse.\n"
            f"A missing bar is a slice without a unit in that zone. The relative MAE by hour of "
            f"the day stands in the tables of {hours_file}.\n"
            f"A slice with few units gives a noisy value. The units of every slice stand in "
            f"{hours_file}.")


def run(config: dict, split: str) -> None:
    """Write the heat map and the bar charts of one split.

    Input: the config dictionary and a split name, VALIDATION or TEST.
    Output: nothing. Writes the PNG files of figure_paths and prints their
        paths. Both CSV files are read and the colours given before the
        first file is written. Ends with one line and writes no file when a
        CSV file does not exist, does not have its columns or fails
        check_rows, or when the models are more than the colours of
        comparison_plots.
    """
    models = config["backtest"]["test_models"]
    zone_keys = zone_groups(config)[CORE]
    significance_path = significance.output_paths(config, CORE, split)[0]
    slices_path = slices.output_paths(config, CORE, split)[0]
    try:
        tests = read_file(significance_path, significance.CSV_COLUMNS)
        sliced = read_file(slices_path, slices.CSV_COLUMNS)
        colours = model_colours(models, REFERENCE)
        check_rows(tests, significance_path, SIGNIFICANCE_KEY,
                   significance_keys(models, zone_keys))
        check_rows(sliced, slices_path, SLICES_KEY, slice_keys(models, zone_keys))
    except (FileNotFoundError, ValueError) as error:
        sys.exit(str(error))
    paths = list(figure_paths(config, split).values())
    paths[0].parent.mkdir(parents=True, exist_ok=True)
    heat_map = plots.plot_significance(significance_panels(tests, zone_keys), significance.ALPHA,
                                       f"Diebold-Mariano test, {split} days",
                                       significance_note(significance.ALPHA), paths[0])
    plt.close(heat_map)
    print(f"Wrote {paths[0]}")
    for experiment, path in zip(EXPERIMENTS, paths[1:]):
        figure = plots.plot_slices(slice_panels(sliced, experiment, models, zone_keys), REFERENCE,
                                   colours,
                                   f"Relative MAE by slice, experiment {experiment}, {split} days",
                                   slices_note(split), path)
        plt.close(figure)
        print(f"Wrote {path}")


def main() -> None:
    """Read the split from the command line and draw the figures of the project config."""
    matplotlib.use("Agg")   # draws to files, so no window opens
    parser = argparse.ArgumentParser(
        description="Draw the significance heat map and the slices bar charts of one split.")
    parser.add_argument("--split", choices=[VALIDATION, TEST], default=VALIDATION)
    arguments = parser.parse_args()
    run(load_config(), arguments.split)


if __name__ == "__main__":
    main()
