"""The conformal widening of the intervals of the frozen LightGBM quantile forecasts.

Usage, from the repo root:
    .venv\\Scripts\\python -m epf.evaluation.widening --split validation

The quantile forecasts of the entry that backtest.lightgbm_model names had
intervals that were too narrow in every zone (docs/DECISIONS.md, entry 91).
This command widens them by split conformal prediction. It fits no model and
runs none. It reads the sorted quantile forecasts that epf.evaluation.quantiles
saved under the name of the entry plus _quantiles, and the widened forecasts
get that name plus _widened.

The method, per experiment and interval, on the validation days. The score
of a market time unit is max(low - y, y - high), how far the actual price y
falls outside the interval, divided by the naive MAE of its zone on the
validation days of that experiment. It is negative inside the interval. The
scores of the core zones are pooled. With n scores and an interval of p
percent, k = ceil((n + 1) p / 100), and q is the k-th smallest score. The
widening of a zone in EUR/MWh is q times its naive MAE. The levels 0.05 and
0.95 move out by the widening of the 90% interval, 0.25 and 0.75 by that of
the 50% interval, and 0.5 stays. The rows are not sorted again.

--split validation reads the saved quantile forecasts of the validation days
and the newest naive rows of the validation days in backtest_core.csv. It
writes n, k, q, the naive MAE and the widening per experiment, interval and
zone to widening_core.csv under paths.results, in place of the rows of the
experiments that ran. The coverage after the widening on these days is
in-sample: q was chosen on these very days, so the pooled coverage is close
to the target by construction. Only the test days check the method.

--split test reads the saved quantile forecasts of the test days and the
widening of the validation days in widening_core.csv. The naive MAE of the
test days is never read. The test days are open to the widened name only
when backtest.test_models or backtest.new_test_models lists it.

On both splits the widened forecasts with the actual prices go to
paths.forecasts under the widened name, and one row per zone and experiment
is added to quantile_core.csv, with the columns of the LightGBM quantile
rows. crossing_share counts the market time units whose widened values do
not ascend. wall_seconds is the time of the steps of one zone: the read of
its file and its checks, then the widening and the score. A second
validation run writes the same bytes to widening_core.csv, but it adds a
second set of rows to quantile_core.csv.

--experiment H or --experiment Q runs one of the two experiments. The command
prints the checks of every zone and experiment, n, k and q, and the coverage
before and after the widening per zone and pooled over the zones. A failed
check ends it, and no file is written.

Tables have a UTC index. Delivery days are defined in market time.
"""

import argparse
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from epf.config import GROUP_ORDER, REPO_ROOT, Zone, load_config, ordered_zones
from epf.data.market_time import delivery_days
from epf.data.splits import TEST, VALIDATION, split_range
from epf.evaluation import quantiles, results
from epf.evaluation.backtest import (
    ACTUAL,
    DAY_FORMAT,
    EXPERIMENTS,
    Day,
    check_experiments,
    check_split_allowed,
)
from epf.evaluation.metrics import coverage
from epf.evaluation.tables import newest_rows
from epf.models.naive import SeasonalNaive

WIDENING_FILE = "widening_core.csv"
SUFFIX = "_widened"      # added to the name of the LightGBM quantile model
COLUMNS = ["experiment", "interval", "low_level", "high_level", "n", "k", "q", "zone",
           "naive_mae", "widening"]
ACTUAL_CHECK = "no empty actual price"
GROUP = GROUP_ORDER[0]   # the core zones. The file names say core, so no extra zone is taken.


@dataclass(frozen=True)
class Source:
    """The saved sorted quantile forecasts of one zone and experiment."""

    zone: Zone
    ordered: pd.DataFrame     # one column per level, in EUR/MWh, on a UTC index
    actual: pd.Series         # the actual prices in EUR/MWh
    checks: dict[str, bool]   # check name to passed
    seconds: float            # the time of the read and the checks


def conformal_scores(actual: pd.Series, low: pd.Series, high: pd.Series,
                     naive_mae: float) -> np.ndarray:
    """Return how far each actual price falls outside an interval, in naive MAEs.

    Input: actual prices and the low and high bound of the interval in
        EUR/MWh on the same UTC index, and the naive MAE of the zone in EUR/MWh.
    Output: max(low - y, y - high) / naive_mae per market time unit. A score
        is negative inside the interval and positive outside it.
    Raises ValueError when the naive MAE is not above 0.
    """
    if not naive_mae > 0:
        raise ValueError(f"The naive MAE must be above 0. It is {naive_mae}.")
    return np.maximum((low - actual).to_numpy(), (actual - high).to_numpy()) / naive_mae


def conformal_rank(n: int, percent: int) -> int:
    """Return k = ceil((n + 1) * percent / 100), the rank of the score that sets the widening.

    Input: the number of scores and the share of the interval in percent.
    Output: k, computed in integers so that it never depends on a float product.
    Raises ValueError when k is above n.
    """
    k = ((n + 1) * percent + 99) // 100
    if k > n:
        raise ValueError(f"{n} scores are too few for a {percent}% interval: the rank {k} is "
                         f"above {n}.")
    return k


def widening_number(scores: np.ndarray, percent: int) -> float:
    """Return the k-th smallest score, k from conformal_rank.

    Input: the pooled scores and the share of the interval in percent.
    Output: the score in naive MAEs. Times the naive MAE of a zone it is the
        widening of that zone in EUR/MWh.
    Raises ValueError for an empty score and for too few scores.
    """
    if np.isnan(scores).any():
        raise ValueError("A score is empty, so the scores have no order.")
    k = conformal_rank(len(scores), percent)
    return float(np.sort(scores)[k - 1])


def interval_percent(low: float, high: float) -> int:
    """Return the share that the interval from low to high should hold, in percent: 50 or 90."""
    return round(100 * (high - low))


def widened(ordered: pd.DataFrame, widening_eur: dict[int, float]) -> pd.DataFrame:
    """Move the bounds of each interval out by the widening of its share.

    Input: sorted quantile forecasts in EUR/MWh, one column per level, the
        levels ascending, and the widening in EUR/MWh per share in percent:
        50 for the levels 0.25 and 0.75, 90 for 0.05 and 0.95.
    Output: a copy in which the low level of each interval moves down and
        the high level moves up by its widening. A negative widening narrows
        the interval. The median has no partner and stays. The rows are not
        sorted again, so each interval keeps its own bounds.
    """
    out = ordered.copy()
    for low, high in quantiles.intervals(list(ordered.columns)):
        percent = interval_percent(low, high)
        out[low] = ordered[low] - widening_eur[percent]
        out[high] = ordered[high] + widening_eur[percent]
    return out


def zone_group(config: dict, zone_key: str) -> str:
    """Return the group of a zone of the config. Raises ValueError for an unknown zone."""
    for zone in ordered_zones(config):
        if zone.key == zone_key:
            return zone.group
    raise ValueError(f"The config has no zone {zone_key}.")


def validation_naive_mae(config: dict, experiment: str, zone_key: str) -> float:
    """Return the MAE of the newest naive row of a zone on the validation days.

    Input: the config, an experiment name (a key of EXPERIMENTS) and a zone key.
    Output: the mae of that row of backtest_{group}.csv under paths.results,
        in EUR/MWh. Of two runs the newest by run_started_utc is used.
    Raises FileNotFoundError when the file does not exist and ValueError
        when it has no such row.
    """
    path = results.results_path(REPO_ROOT / config["paths"]["results"], "backtest",
                                zone_group(config, zone_key))
    rows = results.read_rows(path)
    keep = ((rows["model"] == SeasonalNaive.name) & (rows["split"] == VALIDATION)
            & (rows["experiment"] == experiment) & (rows["zone"] == zone_key))
    if not keep.any():
        raise ValueError(f"{path} has no row of the model {SeasonalNaive.name} for experiment "
                         f"{experiment}, the validation days and the zone {zone_key}.")
    newest, _ = newest_rows(rows[keep])
    return float(newest["mae"].iloc[0])


def widening_path(config: dict) -> Path:
    """Return the widening file under paths.results."""
    return REPO_ROOT / config["paths"]["results"] / WIDENING_FILE


def read_source(config: dict, source_name: str, experiment: str, split: str,
                zone: Zone) -> Source:
    """Read the saved sorted quantile forecasts of one zone and experiment and check them.

    Input: the config, the name of the LightGBM quantile model, the
        experiment, the split and the zone.
    Output: the levels and the actual prices of the file, with the checks of
        the quantile loop and ACTUAL_CHECK. Ends the command with one line
        when the file does not exist.
    """
    started = time.perf_counter()
    path = (REPO_ROOT / config["paths"]["forecasts"] / source_name / experiment / split
            / f"{zone.key}.parquet")
    if not path.exists():
        sys.exit(f"{path} does not exist. Run python -m epf.evaluation.quantiles --split {split} "
                 "first.")
    frame = results.read_forecasts(path)
    levels = config["backtest"]["quantile_levels"]
    ordered = frame.rename(columns={f"quantile_{level:g}": level for level in levels})[levels]
    actual = frame[ACTUAL]
    _, make_index = EXPERIMENTS[experiment]
    checks = quantiles.quantile_checks(ordered, ordered, make_index(*split_range(config, split)),
                                       config["splits"][f"{split}_days"],
                                       config["market"]["timezone"])
    checks[ACTUAL_CHECK] = not actual.isna().any()
    return Source(zone, ordered, actual, checks, time.perf_counter() - started)


def check_source(source: Source, experiment: str) -> None:
    """Print the checks of a source with a failed check, and end the command before any write."""
    failed = [name for name, passed in source.checks.items() if not passed]
    if failed:
        quantiles.print_outcome(source.zone.key, experiment,
                                quantiles.ZoneQuantiles({}, pd.DataFrame(), source.checks))
        sys.exit(f"{source.zone.key} {experiment}: failed checks: {failed}. Nothing was written.")


def measured_widening(config: dict, experiment: str, sources: list[Source]) -> list[dict]:
    """Measure the widening of one experiment on the validation days.

    Input: the config, the experiment and the sources of the core zones on
        the validation days, in config order.
    Output: one row of COLUMNS per interval and zone, the narrowest interval
        first. Ends the command with one line when a naive row is missing.
    """
    try:
        maes = [validation_naive_mae(config, experiment, source.zone.key) for source in sources]
    except (FileNotFoundError, ValueError) as error:
        sys.exit(str(error))
    rows = []
    for low, high in quantiles.intervals(list(sources[0].ordered.columns)):
        percent = interval_percent(low, high)
        scores = np.concatenate([conformal_scores(source.actual, source.ordered[low],
                                                  source.ordered[high], mae)
                                 for source, mae in zip(sources, maes)])
        n, k, q = len(scores), conformal_rank(len(scores), percent), widening_number(scores, percent)
        rows += [{"experiment": experiment, "interval": percent, "low_level": low,
                  "high_level": high, "n": n, "k": k, "q": q, "zone": source.zone.key,
                  "naive_mae": mae, "widening": q * mae} for source, mae in zip(sources, maes)]
    return rows


def read_widening(config: dict) -> pd.DataFrame:
    """Read widening_core.csv for the test days. Ends the command with one line when it is missing."""
    path = widening_path(config)
    if not path.exists():
        sys.exit(f"{path} does not exist. The test days use the widening of the validation days, "
                 "so python -m epf.evaluation.widening --split validation comes first.")
    return results.read_rows(path)


def saved_widening(saved: pd.DataFrame, experiment: str, levels: list[float],
                   zones: list[Zone]) -> list[dict]:
    """Return the saved widening rows of one experiment, one per interval and zone.

    Input: the rows of widening_core.csv, the experiment, the levels and the
        core zones. Output: the rows, the narrowest interval first and the
        zones in config order. Ends the command with one line when a row is
        missing or stands twice.
    """
    rows = []
    for low, high in quantiles.intervals(levels):
        percent = interval_percent(low, high)
        for zone in zones:
            match = saved[(saved["experiment"] == experiment) & (saved["interval"] == percent)
                          & (saved["zone"] == zone.key)]
            if len(match) != 1:
                sys.exit(f"{WIDENING_FILE} has {len(match)} rows, not one, for experiment "
                         f"{experiment}, the {percent}% interval and the zone {zone.key}.")
            rows.append(match.iloc[0].to_dict())
    return rows


def widen_zone(source: Source, widening_rows: list[dict], run_info: dict, experiment: str,
               days: list[Day]) -> tuple[pd.DataFrame, quantiles.ZoneQuantiles]:
    """Widen the intervals of one zone and score them.

    Input: the source, the widening rows of its experiment, the row values of
        the run, the experiment and the delivery days of the split.
    Output: the widened levels, and the outcome with the results row and the
        widened forecasts beside the actual prices.
    """
    started = time.perf_counter()
    eur = {row["interval"]: row["widening"] for row in widening_rows
           if row["zone"] == source.zone.key}
    frame = widened(source.ordered, eur)
    _, changed = quantiles.sort_quantiles(frame)
    scores = quantiles.score(source.actual, frame)
    seconds = source.seconds + time.perf_counter() - started
    row = {**run_info, "experiment": experiment, "zone": source.zone.key,
           "group": source.zone.group, "first_day": days[0][0].strftime(DAY_FORMAT),
           "last_day": days[-1][0].strftime(DAY_FORMAT), "days": len(days), "mtus": len(frame),
           **scores, "crossing_share": float(changed.mean()), "wall_seconds": seconds,
           "peak_memory_mb": results.peak_memory_mb()}
    return frame, quantiles.ZoneQuantiles(row, quantiles.scored_frame(frame, source.actual),
                                          source.checks)


def print_widening(experiment: str, widening_rows: list[dict], sources: list[Source],
                   frames: list[pd.DataFrame]) -> None:
    """Print n, k and q, then the coverage before and after the widening per zone and pooled."""
    by_key = {(row["interval"], row["zone"]): row for row in widening_rows}
    pairs = [(interval_percent(low, high), low, high)
             for low, high in quantiles.intervals(list(sources[0].ordered.columns))]
    for percent, _, _ in pairs:
        row = by_key[(percent, sources[0].zone.key)]
        print(f"{experiment} {percent}%  n {row['n']}  k {row['k']}  q {row['q']:.6f}")
    for source, frame in zip(sources, frames):
        for percent, low, high in pairs:
            row = by_key[(percent, source.zone.key)]
            before = coverage(source.actual, source.ordered[low], source.ordered[high])
            after = coverage(source.actual, frame[low], frame[high])
            print(f"{source.zone.key:6s} {experiment}  naive MAE {row['naive_mae']:.4f}  "
                  f"widening {percent}% {row['widening']:.4f} EUR/MWh  "
                  f"coverage {before:.4f} -> {after:.4f}")
    actual = pd.concat([source.actual for source in sources], ignore_index=True)
    for percent, low, high in pairs:
        before = coverage(actual, *(pd.concat([source.ordered[level] for source in sources],
                                              ignore_index=True) for level in (low, high)))
        after = coverage(actual, *(pd.concat([frame[level] for frame in frames],
                                             ignore_index=True) for level in (low, high)))
        print(f"{experiment} {percent}% pooled coverage {before:.4f} -> {after:.4f}")


def sorted_rows(rows: pd.DataFrame, zone_keys: list[str]) -> pd.DataFrame:
    """Sort widening rows by experiment in the order of EXPERIMENTS, interval and zone key order."""
    ranks = {"experiment": {name: rank for rank, name in enumerate(EXPERIMENTS)},
             "zone": {key: rank for rank, key in enumerate(zone_keys)}}

    def rank(column: pd.Series) -> pd.Series:
        return column.map(ranks[column.name]) if column.name in ranks else column

    return rows.sort_values(["experiment", "interval", "zone"], key=rank, ignore_index=True)


def write_widening(config: dict, experiments: list[str], new_rows: list[dict],
                   zone_keys: list[str]) -> None:
    """Write widening_core.csv: the saved rows of the experiments that did not run, then the new ones.

    Output: nothing. The file is written as bytes with LF line ends, and the
        line Wrote N rows to that file is printed.
    """
    path = widening_path(config)
    rows = pd.DataFrame(new_rows, columns=COLUMNS)
    if path.exists():
        saved = results.read_rows(path)
        rows = pd.concat([saved[~saved["experiment"].isin(experiments)], rows], ignore_index=True)
    rows = sorted_rows(rows, zone_keys)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(rows.to_csv(index=False, lineterminator="\n").encode("utf-8"))
    print(f"\nWrote {len(rows)} rows to {path}")


def run(config: dict, split: str, experiments: list[str] | None = None) -> None:
    """Widen the LightGBM intervals of the core zones on the days of a split and score them.

    Input: the config dictionary, the split, VALIDATION or TEST, and the
        experiments to run, keys of EXPERIMENTS. None runs all of them.
    Output: nothing. Prints the checks, n, k, q and the coverage, and writes
        the files of the module docstring only after every experiment has
        passed its checks. Ends with one line for an entry or levels that
        the quantile model refuses, for the test days, which neither test
        list opens to the widened name, for an unknown split or experiment,
        for a missing file or row, and for a failed check.
    """
    experiments = list(EXPERIMENTS) if experiments is None else experiments
    try:
        model = quantiles.quantile_model(config)
        name = model.name + SUFFIX
        check_split_allowed(config, name, split)
        split_range(config, split)
        check_experiments(experiments)
    except ValueError as error:
        sys.exit(str(error))
    zones = [zone for zone in ordered_zones(config) if zone.group == GROUP]
    saved = read_widening(config) if split == TEST else None
    days = delivery_days(*split_range(config, split))
    run_info = {**quantiles.run_values(config, model, split), "model": name,
                "model_params": json.dumps({**model.params, "widening_file": WIDENING_FILE,
                                            "widening_days": VALIDATION})}
    print(f"\n===== {GROUP} zones, {split} days, model {name} =====")
    widening_rows, outcomes = [], []
    for experiment in experiments:
        sources = []
        for zone in zones:
            sources.append(read_source(config, model.name, experiment, split, zone))
            check_source(sources[-1], experiment)
        rows = (measured_widening(config, experiment, sources) if saved is None
                else saved_widening(saved, experiment, list(model.levels), zones))
        frames = []
        for source in sources:
            frame, outcome = widen_zone(source, rows, run_info, experiment, days)
            quantiles.print_outcome(source.zone.key, experiment, outcome)
            frames.append(frame)
            outcomes.append((source.zone.key, experiment, outcome))
        print_widening(experiment, rows, sources, frames)
        widening_rows += rows
    if split == VALIDATION:
        write_widening(config, experiments, widening_rows, [zone.key for zone in zones])
    quantiles.write_group(config, GROUP, split, name, outcomes)


def main() -> None:
    """Read the split and the experiment from the command line and widen the intervals."""
    parser = argparse.ArgumentParser(
        description="Widen the intervals of the LightGBM quantile forecasts by split conformal "
                    "prediction.")
    parser.add_argument("--split", required=True, choices=[VALIDATION, TEST])
    parser.add_argument("--experiment", choices=list(EXPERIMENTS),
                        help="run this experiment only. Without it all of them run")
    arguments = parser.parse_args()
    experiments = None if arguments.experiment is None else [arguments.experiment]
    run(load_config(), arguments.split, experiments)


if __name__ == "__main__":
    main()
