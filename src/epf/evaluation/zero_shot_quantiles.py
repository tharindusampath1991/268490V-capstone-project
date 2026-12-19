"""Quantile forecasts of a Chronos-2 setting, scored as the LightGBM quantile rows are.

Usage, from the repo root:
    .venv\\Scripts\\python -m epf.evaluation.zero_shot_quantiles --model NAME --split validation

--model names an entry under models in the config, of the family chronos2 or
chronos2_cov. The model is that entry, asked for the levels of
backtest.quantile_levels in one pipeline call per delivery day
(predict_quantiles of epf.models.chronos2 and epf.models.chronos2_cov). Its
name in the results is the name of the entry plus _quantiles. The test days
are open to that name only when backtest.test_models or
backtest.new_test_models lists it. The point name of the entry does not open
them.

The loop is that of epf.evaluation.quantiles: the days, the cuts, the
weather, the holidays and the days between two fits of the backtest command,
the sort of every market time unit, the scores and the checks. The history
is that of the entry. --experiment H or --experiment Q runs one of the two
experiments. The core zones run first.

The command reads the saved point forecasts of the entry on the same split,
under paths.forecasts. They must exist for every zone and experiment before
the weights load, or the command ends with one line. One more check is added
to those of the quantile loop: the 0.5 level, as the pipeline gave it and
before the sort, equals the saved point forecast exactly. A failed check ends
the command, and the files of that zone group are not written.

One row per zone and experiment is added to quantile_{group}.csv under
paths.results, with the columns of the LightGBM quantile rows. The sorted
forecasts with the actual prices go to paths.forecasts, under the name of
the model.

Tables have a UTC index. Delivery days are defined in market time.
"""

import argparse
import dataclasses
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from epf.config import GROUP_ORDER, REPO_ROOT, Zone, load_config, ordered_zones
from epf.data.splits import TEST, VALIDATION, split_range
from epf.evaluation import quantiles, results
from epf.evaluation.backtest import (
    ALL_HISTORY,
    EXPERIMENTS,
    FORECAST,
    build_model,
    check_experiments,
    check_split_allowed,
    model_history,
)
from epf.evaluation.cutoff import DayInputs
from epf.models import chronos2, chronos2_cov
from epf.models.lgbm import LEVELS, check_levels

SUFFIX = quantiles.SUFFIX                           # added to the name of the entry
FAMILIES = (chronos2.FAMILY, chronos2_cov.FAMILY)
MEDIAN_CHECK = "the 0.5 level equals the saved point forecast"

EntryModel = chronos2.Chronos2Model | chronos2_cov.Chronos2CovModel


class ZeroShotQuantileModel:
    """The quantile forecasts of a Chronos-2 entry, in the form the quantile loop asks for."""

    def __init__(self, model: EntryModel, levels: tuple[float, ...]):
        """Keep the model of the entry and the levels.

        Input: the model of a Chronos-2 entry, as build_model returns it, and
            the levels, each the share of prices that should fall below its
            forecast.
        Raises ValueError for levels that check_levels refuses.
        """
        check_levels(levels)
        self.model = model
        self.name = model.name + SUFFIX
        self.levels = tuple(levels)
        self.seed = model.seed
        self.answers: list[pd.DataFrame] = []

    @property
    def params(self) -> dict:
        """The settings of the entry and the model section, with the levels."""
        return {**self.model.params, LEVELS: list(self.levels)}

    def fit(self, inputs: DayInputs) -> None:
        """Load the pretrained pipeline on the first call. Nothing is estimated."""
        self.model.fit(inputs)

    def predict_quantiles(self, inputs: DayInputs) -> pd.DataFrame:
        """Return the quantile forecasts of the delivery day and keep them for the median check.

        Output: a frame on inputs.target_index (UTC) with one column per
            level, in EUR/MWh, as the pipeline gives them and not sorted.
        """
        frame = self.model.predict_quantiles(inputs, self.levels)
        self.answers.append(frame)
        return frame

    def take_answers(self) -> pd.DataFrame:
        """Return the kept forecasts of every day so far as one frame and forget them.

        Output: the frames of predict_quantiles in the order of the days,
            unsorted, on their UTC index.
        """
        answers = pd.concat(self.answers)
        self.answers = []
        return answers


def zero_shot_quantile_model(config: dict, name: str) -> ZeroShotQuantileModel:
    """Return the quantile model of a Chronos-2 entry with the levels of the config.

    Input: the config and the name of an entry under models.
    Output: the model, named after the entry with SUFFIX added. Building it
        loads no weights.
    Raises ValueError for a name without an entry, for an entry of a family
        outside FAMILIES, for a config without backtest.quantile_levels, and
        for an entry, a model section or levels that the model refuses.
    """
    entries = config["models"]
    if name not in entries:
        raise ValueError(f"Unknown model '{name}'. Known: {sorted(entries)}.")
    if entries[name].get("family") not in FAMILIES:
        raise ValueError(f"The model '{name}' is not of the family {' or '.join(FAMILIES)}.")
    if "quantile_levels" not in config["backtest"]:
        raise ValueError("The config has no backtest.quantile_levels, the levels of the "
                         "quantile forecasts.")
    return ZeroShotQuantileModel(build_model(config, name),
                                 tuple(config["backtest"]["quantile_levels"]))


def median_matches(answers: pd.DataFrame, point: pd.Series) -> bool:
    """Return True when the 0.5 level equals the point forecast exactly, on the same index.

    Input: the quantile forecasts as the pipeline gave them, one column per
        level, and the saved point forecast, both in EUR/MWh on a UTC index.
    Output: True only for the same index and the same values. A float32 value
        equals the float64 value it was saved as. An empty value never matches.
    """
    return bool(answers.index.equals(point.index)
                and np.array_equal(answers[chronos2.MEDIAN].to_numpy(), point.to_numpy()))


def point_path(config: dict, name: str, experiment: str, split: str, zone_key: str) -> Path:
    """Return the file of the saved point forecasts of an entry.

    The path is the one that results.write_forecasts gives to the forecasts
    of the backtest command.
    """
    folder = REPO_ROOT / config["paths"]["forecasts"]
    return folder / name / experiment / split / f"{zone_key}.parquet"


def missing_points(config: dict, name: str, split: str, zones: list[Zone],
                   experiments: list[str]) -> list[str]:
    """Return 'zone experiment' for every zone and experiment without a saved point forecast."""
    return [f"{zone.key} {experiment}" for zone in zones for experiment in experiments
            if not point_path(config, name, experiment, split, zone.key).exists()]


def run_values(config: dict, model: ZeroShotQuantileModel, name: str, split: str) -> dict:
    """Return the row values that are the same for every zone and experiment of a run.

    They are those of the LightGBM quantile rows, in the same order. Only
    history_days differs: it is that of the entry.
    """
    history = model_history(config, name)
    return {**quantiles.run_values(config, model, split),
            "history_days": ALL_HISTORY if history is None else history}


def zone_outcome(config: dict, zone: Zone, experiment: str, split: str,
                 model: ZeroShotQuantileModel, name: str,
                 run_info: dict) -> quantiles.ZoneQuantiles:
    """Run one zone and experiment through the quantile loop and add the median check.

    Output: the outcome of quantiles.quantile_zone with MEDIAN_CHECK among its checks.
        Ends the command with one line when a file is missing or a model
        input is refused.
    """
    try:
        point = results.read_forecasts(point_path(config, name, experiment, split,
                                                  zone.key))[FORECAST]
        outcome = quantiles.quantile_zone(config, zone, experiment, split, model, run_info,
                                          model_history(config, name))
    except (FileNotFoundError, ValueError) as error:
        sys.exit(f"{zone.key} {experiment}: {error}")
    checks = {**outcome.checks, MEDIAN_CHECK: median_matches(model.take_answers(), point)}
    return dataclasses.replace(outcome, checks=checks)


def run_group(config: dict, group: str, zones: list[Zone], split: str,
              model: ZeroShotQuantileModel, name: str, run_info: dict,
              experiments: list[str]) -> None:
    """Run the experiments for the zones of one group, then write the files of the group.

    Output: nothing. Prints one line of numbers and one line of checks per
        zone and experiment. Ends with an error and writes nothing when a
        table is missing, a model input is refused or a check fails.
    """
    print(f"\n===== {group} zones, {split} days, model {model.name} =====")
    outcomes = []
    for experiment in experiments:
        for zone in zones:
            outcome = zone_outcome(config, zone, experiment, split, model, name, run_info)
            quantiles.print_outcome(zone.key, experiment, outcome)
            failed = [check for check, passed in outcome.checks.items() if not passed]
            if failed:
                sys.exit(f"{zone.key} {experiment}: failed checks: {failed}. Nothing was "
                         f"written for the {group} zones.")
            outcomes.append((zone.key, experiment, outcome))

    for zone_key, experiment, outcome in outcomes:
        results.write_forecasts(REPO_ROOT / config["paths"]["forecasts"], model.name, experiment,
                                split, zone_key, outcome.scored)
    path = results.results_path(REPO_ROOT / config["paths"]["results"], quantiles.KIND, group)
    rows = pd.DataFrame([outcome.row for _, _, outcome in outcomes])
    results.append_rows(path, rows)
    print(f"\nWrote {len(rows)} rows to {path}")


def run(config: dict, name: str, split: str, experiments: list[str] | None = None) -> None:
    """Score the quantile forecasts of a Chronos-2 entry on the days of a split, core zones first.

    Input: the config dictionary, the name of the entry, the split and the
        experiments to run, keys of EXPERIMENTS. None runs all of them.
    Output: nothing. Prints numbers and checks and writes the results rows
        and the forecasts. Ends with one line for a name, a family or levels
        that the command refuses, for the test days, which neither test list
        opens to the results name, for an unknown split or experiment and for
        a missing point file. Ends with an error for a failed check.
    """
    experiments = list(EXPERIMENTS) if experiments is None else experiments
    try:
        model = zero_shot_quantile_model(config, name)
        check_split_allowed(config, model.name, split)
        split_range(config, split)
        check_experiments(experiments)
    except ValueError as error:
        sys.exit(str(error))
    zones = ordered_zones(config)
    missing = missing_points(config, name, split, zones, experiments)
    if missing:
        sys.exit(f"No saved point forecast of '{name}' on the {split} days for "
                 f"{', '.join(missing)}. Run the backtest of '{name}' on these days first.")
    run_info = run_values(config, model, name, split)
    for group in GROUP_ORDER:
        group_zones = [zone for zone in zones if zone.group == group]
        if group_zones:
            run_group(config, group, group_zones, split, model, name, run_info, experiments)


def main() -> None:
    """Read the model, the split and the experiment from the command line, then score."""
    parser = argparse.ArgumentParser(
        description="Score the quantile forecasts of a Chronos-2 setting.")
    parser.add_argument("--model", required=True,
                        help="a name under models in the config, of the family "
                             f"{' or '.join(FAMILIES)}")
    parser.add_argument("--split", required=True, choices=[VALIDATION, TEST])
    parser.add_argument("--experiment", choices=list(EXPERIMENTS),
                        help="run this experiment only. Without it all of them run")
    arguments = parser.parse_args()
    experiments = None if arguments.experiment is None else [arguments.experiment]
    run(load_config(), arguments.model, arguments.split, experiments)


if __name__ == "__main__":
    main()
