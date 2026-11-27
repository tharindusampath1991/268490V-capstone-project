"""The comparison of the models that were scored on the test days, as a Markdown file.

Usage, from the repo root:
    .venv\\Scripts\\python -m epf.evaluation.comparison

The command reads backtest_{group}.csv under paths.results, the rows that the
backtest command has saved, and writes comparison_{group}.md into the same
folder, one file per zone group that has zones in the config, the core zones
first. It prints the text of each file and its path. It runs no model.

The models are the names under backtest.test_models of the config. A file holds
    the relative MAE of every model per zone, one table per pair of RUNS:
        both experiments on the validation days, then both on the test days.
        Each table is the text that the tables command prints for these models
    the cost of every model: the seconds of each of the four runs and the
        peak memory, then the hardware of the rows
    the notes under comparison.notes of the config

A model can have more than one run of the same experiment, split and zone.
The newest row by run_started_utc is used then, in the tables and in the cost.

The text holds no time stamp: no date and no time of the run that wrote it.
So a second run on the same rows writes the same bytes. The file is written
as UTF-8 with LF line ends.
"""

import sys
from pathlib import Path

import pandas as pd

from epf.config import REPO_ROOT, load_config
from epf.data.splits import TEST, VALIDATION
from epf.evaluation import results, tables
from epf.evaluation.backtest import EXPERIMENTS
from epf.evaluation.firmness import zone_groups

RUNS = [(experiment, split) for split in (VALIDATION, TEST) for experiment in EXPERIMENTS]
MEMORY = "Peak memory, MB"
SECONDS_FORMAT = "{:.1f}"
MEMORY_FORMAT = "{:.0f}"
RELATIVE_MAE_NOTE = ("The relative MAE is the MAE of the model divided by the MAE of the seasonal "
                     "naive forecast on the same days, and lower is better.")
SECONDS_NOTE = ("The seconds are the day loops of the zones added up, not the whole command. "
                "What a model loads on its first fit, such as weights, is loaded once per command "
                "and counts in the loop of the first zone that the command runs.")
MEMORY_NOTE = ("The peak memory is the highest peak of the whole process over the rows of a "
               "model. It holds Python, the imported packages, the tables and what the model "
               "loads.")


def written(value: float | None, number_format: str) -> str:
    """Write a number in a format. A missing number gives an empty text."""
    return "" if pd.isna(value) else number_format.format(value)


def cost_table(rows: pd.DataFrame, models: list[str]) -> pd.DataFrame:
    """Set the run time and the peak memory of every model beside each other.

    Input: results rows with at most one row per model, experiment, split and
        zone, with the columns wall_seconds and peak_memory_mb, and the model
        names in the order of the rows of the table.
    Output: a frame with the column Model, one column per pair of RUNS and
        the column Peak memory, MB. A run cell is the sum of wall_seconds
        over the zones, with one decimal. The memory cell is the highest
        peak_memory_mb over all rows of the model, as a whole number. Every
        cell is text. A model without a row for a run has an empty cell there.
    """
    seconds = rows.groupby(["model", "experiment", "split"])["wall_seconds"].sum()
    memory = rows.groupby("model")["peak_memory_mb"].max()
    table = pd.DataFrame({tables.MODEL: models})
    for experiment, split in RUNS:
        table[f"{experiment} {split}, s"] = [
            written(seconds.get((model, experiment, split)), SECONDS_FORMAT) for model in models]
    table[MEMORY] = [written(memory.get(model), MEMORY_FORMAT) for model in models]
    return table


def cost_rows(config: dict, group: str, zone_keys: list[str], models: list[str]) -> pd.DataFrame:
    """Read the newest row of some models for every experiment, split and zone of a group.

    Input: the config, the group name, its zone keys and the model names.
    Output: the rows of backtest_{group}.csv of these models and zones,
        without the rows of an older run.
    """
    path = results.results_path(REPO_ROOT / config["paths"]["results"], "backtest", group)
    rows = results.read_rows(path)
    keep = rows["model"].isin(models) & rows["zone"].isin(zone_keys)
    return tables.newest_rows(rows[keep])[0]


def comparison_text(config: dict, group: str, zone_keys: list[str]) -> str:
    """Return the Markdown text of the comparison file of one zone group.

    Input: the config, the group name and its zone keys in the order of the
        config. The models are backtest.test_models and the notes are
        comparison.notes of the config.
    Output: the whole text of the file, with one line feed at its end.
    Raises FileNotFoundError when the results file of the group does not
        exist, and ValueError when it holds no row for a pair of RUNS, or
        none of a model.
    """
    models = config["backtest"]["test_models"]
    blocks = [tables.group_text(config, group, zone_keys, experiment, split, models)
              for experiment, split in RUNS]
    rows = cost_rows(config, group, zone_keys, models)
    hardware = sorted(set(rows["hardware"]))
    parts = [
        f"# Model comparison, {group} zones",
        f"This file is written by `python -m epf.evaluation.comparison` from "
        f"`backtest_{group}.csv` and is not edited by hand.",
        f"Models: {', '.join(models)}.",
        "## Relative MAE",
        RELATIVE_MAE_NOTE,
        *blocks,
        "## Cost",
        tables.to_markdown(cost_table(rows, models)),
        SECONDS_NOTE,
        MEMORY_NOTE,
        f"Hardware: {'; '.join(hardware)}.",
        "## Notes",
        "\n".join(f"- {note}" for note in config["comparison"]["notes"]),
    ]
    return "\n\n".join(parts) + "\n"


def comparison_path(config: dict, group: str) -> Path:
    """Return the comparison file of one zone group, under paths.results."""
    return REPO_ROOT / config["paths"]["results"] / f"comparison_{group}.md"


def run(config: dict) -> None:
    """Write the comparison file of every zone group that has zones, the core zones first.

    Input: the config dictionary.
    Output: nothing. Writes comparison_{group}.md under paths.results and
        prints its text and its path. Every text is built before the first
        file is written. Ends with one line and writes no file when a results
        file does not exist, or lacks a row for a pair of RUNS or of a model.
    """
    try:
        texts = {group: comparison_text(config, group, zone_keys)
                 for group, zone_keys in zone_groups(config).items()}
    except (FileNotFoundError, ValueError) as error:
        sys.exit(str(error))
    for group, text in texts.items():
        path = comparison_path(config, group)
        path.write_bytes(text.encode("utf-8"))   # bytes, so that Windows writes no CRLF
        print(text)
        print(f"Wrote {path}")


def main() -> None:
    """Write the comparison files of the project config."""
    run(load_config())


if __name__ == "__main__":
    main()
