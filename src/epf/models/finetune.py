"""The LoRA fine-tune of Chronos-2 on the train days: one experiment per run, one cost row.

Usage, from the repo root:
    .venv\\Scripts\\python -m epf.models.finetune --model chronos2_ft_84 --experiment H
        the fit of experiment H. The adapter goes to
        paths.finetuned/chronos2_ft_84/H/finetuned-ckpt, and one row goes to
        reports/results/finetune_core.csv.
    .venv\\Scripts\\python -m epf.models.finetune --model chronos2_ft_84 --experiment H --smoke
        a fit of 2 steps into paths.finetune_trial/smoke/H, then the checks of
        the load-back. It writes no row.

The model is an entry of the family chronos2_ft (epf.models.chronos2_ft). The
fit is Chronos2Pipeline.fit of the pretrained Chronos-2 of
foundation_models.chronos2, with a LoRA adapter of the rank and alpha of the
entry on the five target modules of the library default (LORA_TARGETS). The
data are the train prices of every zone of the config, one series per zone,
from the hourly table for H and the 15-minute table for Q. They end before
00:00 market time on splits.validation_start (splits.train_cut). A series
with a timestamp at or after that cut is refused before the fit. No
validation input is handed to the fit, so no validation or test day enters
training. The context is that of the entry and the horizon one delivery day.

A second fit into a folder that already holds an adapter is refused. Set
HF_HUB_OFFLINE=1 to keep the load of the weights on the Hugging Face cache.

Tables have a UTC index. The times of the row are in UTC. Prices are in EUR/MWh.
"""

import argparse
import json
import sys
import time
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from transformers import TrainerCallback

from epf.config import GROUP_ORDER, REPO_ROOT, load_config, ordered_zones
from epf.data.market_time import delivery_days
from epf.data.splits import train_cut
from epf.evaluation import backtest, results
from epf.evaluation.cutoff import cut_columns
from epf.models import chronos2, chronos2_ft
from epf.models.zero_shot import CONTEXT, context_steps, source_settings, units_per_day
from epf.seed import set_seed

LORA_TARGETS = (
    "self_attention.q",
    "self_attention.v",
    "self_attention.k",
    "self_attention.o",
    "output_patch_embedding.output_layer",
)
SMOKE_STEPS = 2
SMOKE_FOLDER = "smoke"
KIND = "finetune"
GROUP = GROUP_ORDER[0]   # the core zones. The file name says core.
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
COLUMNS = ["model", "experiment", "start_utc", "end_utc", "train_seconds", "steps", "batch_size",
           "seconds_per_step", "train_loss", "peak_memory_mb", "hardware", "seed",
           "trainable_params", "total_params", "model_params"]


class LossLogger(TrainerCallback):
    """Keeps the mean training loss that the trainer logs at the end of training."""

    def __init__(self) -> None:
        self.train_loss: float | None = None

    def on_log(self, args, state, control, logs=None, **kwargs) -> None:
        """Keep train_loss when the logs hold it."""
        if logs and "train_loss" in logs:
            self.train_loss = float(logs["train_loss"])


def fit_shape(config: dict, experiment: str, model_name: str | None = None) -> tuple[int, int]:
    """Return the context and the horizon of a fit in market time units.

    Input: the config, the experiment, H or Q, and the name of an entry of the
        family chronos2_ft. Without a name, the entry that
        backtest.chronos2_ft_model names.
    Output: context_days of the entry times the units of one day, and one
        day: (2016, 24) for H and (8064, 96) for Q with 84 days. The units are
        counted on the last train day. Only its dates are used, no price.
    """
    name = model_name or config["backtest"]["chronos2_ft_model"]
    _, make_index = backtest.EXPERIMENTS[experiment]
    cut = train_cut(config)
    day_start, day_end = delivery_days(pd.Timestamp(cut.date() - timedelta(days=1), tz=cut.tz),
                                       cut)[0]
    index = make_index(day_start, day_end)
    return context_steps(config["models"][name][CONTEXT], index), units_per_day(index)


def train_series(config: dict, experiment: str,
                 read: Callable = backtest.read_table) -> list[pd.Series]:
    """Return the train prices of every zone, one series per zone in the order of the config.

    Input: the config, the experiment, H (hourly table) or Q (15-minute
        table), and the function that reads a table and keeps its rows before
        an end. The tests hand over one that reads no file.
    Output: the prices in EUR/MWh before 00:00 market time on
        splits.validation_start, oldest first, with the UTC index of the table.
        Each series is named by its zone key. An empty price stays NaN, and
        Chronos-2 masks it (DECISIONS entry 30).
    """
    table_name, _ = backtest.EXPERIMENTS[experiment]
    price = cut_columns(config).price
    cut = train_cut(config)
    return [read(config, table_name, zone.key, cut)[price].rename(zone.key)
            for zone in ordered_zones(config)]


def check_train_only(series: list[pd.Series], cut: pd.Timestamp) -> None:
    """Refuse a train series that reaches the cut.

    Input: the series of train_series, each with a UTC index and named by its
        zone, and the cut, 00:00 market time on splits.validation_start.
    Raises ValueError naming the zone and its first timestamp at or after the cut.
    """
    for values in series:
        late = values.index[values.index >= cut]
        if len(late):
            raise ValueError(f"The train series of {values.name} holds {len(late)} timestamps "
                             f"at or after the cut {cut}, the first at {late[0]}. The fit "
                             "reads train days only.")


def adapter_path(config: dict, model_name: str, experiment: str, smoke: bool) -> Path:
    """Return the adapter folder that a fit writes.

    Input: the config, the name of the entry, H or Q, and whether the fit is
        the smoke fit.
    Output: paths.finetuned/<model>/<experiment>/finetuned-ckpt for a real
        fit, and paths.finetune_trial/smoke/<experiment>/finetuned-ckpt for
        the smoke fit, both under the repo root.
    """
    if smoke:
        return (REPO_ROOT / config["paths"]["finetune_trial"] / SMOKE_FOLDER / experiment
                / chronos2_ft.ADAPTER)
    return chronos2_ft.adapter_folder(REPO_ROOT / config["paths"]["finetuned"], model_name,
                                      experiment)


def ft_entry(config: dict, model_name: str) -> tuple[dict, dict]:
    """Return the entry of a model of the family chronos2_ft and the section foundation_models.chronos2.

    Raises ValueError for a name without an entry, an entry of another family
        and an entry or a section that check_ft_entry refuses.
    """
    entries = config["models"]
    if model_name not in entries:
        raise ValueError(f"Unknown model '{model_name}'. Known: {sorted(entries)}.")
    family = entries[model_name].get("family")
    if family != chronos2_ft.FAMILY:
        raise ValueError(f"The model '{model_name}' is of the family '{family}'. Only an entry "
                         f"of the family '{chronos2_ft.FAMILY}' is fine-tuned.")
    source = source_settings(config, chronos2.FAMILY)
    chronos2_ft.check_ft_entry(entries[model_name], source)
    return entries[model_name], source


def parameter_counts(model) -> tuple[int, int]:
    """Return the number of trainable parameters and of all parameters of a torch model."""
    parameters = list(model.parameters())
    trainable = sum(parameter.numel() for parameter in parameters if parameter.requires_grad)
    return trainable, sum(parameter.numel() for parameter in parameters)


def finetune(config: dict, model_name: str, experiment: str, smoke: bool,
             load: Callable = chronos2.load_pipeline,
             read: Callable = backtest.read_table) -> dict:
    """Fit the LoRA adapter of one experiment on the train prices and return its cost row.

    Input: the config, the name of an entry of the family chronos2_ft, the
        experiment, H or Q, whether this is the smoke fit of SMOKE_STEPS
        steps, the function that loads the pretrained pipeline and the
        function that reads a table. The tests hand over ones that load and
        read no file.
    Output: the row of COLUMNS. The times are in UTC. train_seconds is the
        wall-clock time of the fit, which holds the copy of the model and the
        save of the adapter. The peak memory is that of this process after the
        fit. The adapter is saved by the library to adapter_path.
    Raises ValueError, before any fit, for an entry that ft_entry refuses,
        an unknown experiment, an adapter folder that exists already and a
        train series that check_train_only refuses. After the fit, for a fit
        that saved no adapter folder and for a model whose trainable
        parameters are not above 0 and below the total, which would mean no
        LoRA adapter.
    """
    entry, source = ft_entry(config, model_name)
    backtest.check_experiments([experiment])
    folder = adapter_path(config, model_name, experiment, smoke)
    if folder.exists():
        raise ValueError(f"The folder {folder} exists already. A second fit is refused. "
                         "Move the folder away to fit again.")
    series = train_series(config, experiment, read)
    check_train_only(series, train_cut(config))
    context, horizon = fit_shape(config, experiment, model_name)
    steps = SMOKE_STEPS if smoke else entry[chronos2_ft.STEPS]
    batch = entry[chronos2_ft.BATCH][experiment]

    seed = set_seed(config)
    pipeline = load(source, seed)
    loss_logger = LossLogger()
    start_utc = pd.Timestamp.now(tz="UTC")
    started = time.perf_counter()
    finetuned = pipeline.fit(
        [values.to_numpy(dtype=float) for values in series],
        prediction_length=horizon,
        finetune_mode="lora",
        lora_config={"r": entry[chronos2_ft.RANK], "lora_alpha": entry[chronos2_ft.ALPHA],
                     "target_modules": list(LORA_TARGETS)},
        context_length=context,
        learning_rate=entry[chronos2_ft.RATE],
        num_steps=steps,
        batch_size=batch,
        output_dir=folder.parent,
        callbacks=[loss_logger],
        seed=seed,                       # goes on to TrainingArguments
    )
    train_seconds = time.perf_counter() - started
    end_utc = pd.Timestamp.now(tz="UTC")
    peak = results.peak_memory_mb()
    print(cost_line(train_seconds, peak, loss_logger.train_loss), flush=True)

    if not folder.is_dir():
        raise ValueError(f"The fit saved no adapter to {folder}.")
    trainable, total = parameter_counts(finetuned.model)
    if not 0 < trainable < total:
        raise ValueError(f"{trainable} of {total} parameters are trainable, so the fit had no "
                         "LoRA adapter.")
    return {"model": model_name, "experiment": experiment,
            "start_utc": start_utc.strftime(TIME_FORMAT), "end_utc": end_utc.strftime(TIME_FORMAT),
            "train_seconds": train_seconds, "steps": steps, "batch_size": batch,
            "seconds_per_step": train_seconds / steps, "train_loss": loss_logger.train_loss,
            "peak_memory_mb": peak, "hardware": results.hardware(), "seed": seed,
            "trainable_params": trainable, "total_params": total,
            "model_params": json.dumps({**entry, **source})}


def cost_line(train_seconds: float, peak_mb: float | None, train_loss: float | None) -> str:
    """Return the line that reports the cost of a fit, printed before its guards run."""
    peak = "-" if peak_mb is None else f"{peak_mb:.0f}"
    loss = "-" if train_loss is None else f"{train_loss}"
    return f"Fit: {train_seconds:.2f} s of training, peak {peak} MB, train loss {loss}"


def changed_target_weights(base: dict, merged: dict,
                           targets: tuple[str, ...]) -> tuple[list[str], list[str], int]:
    """Return the weights of the LoRA target modules that differ between two state dicts.

    Input: the state dicts of the base and of the merged network, parameter
        name to tensor, and the target modules. A parameter belongs to a
        target when the name of its module is the target or ends with a dot
        and the target, as peft matches them.
    Output: the names of the target weights that the merged network holds
        with other values than the base, the names of the target weights that
        it lacks, both in the order of the base, and the number of target
        weights of the base.
    """
    names = [name for name in base
             if any(name.rsplit(".", 1)[0] == target
                    or name.rsplit(".", 1)[0].endswith(f".{target}") for target in targets)]
    changed = [name for name in names
               if name in merged and not torch.equal(base[name], merged[name])]
    missing = [name for name in names if name not in merged]
    return changed, missing, len(names)


def smoke_checks(config: dict, model_name: str, experiment: str,
                 read: Callable = backtest.read_table,
                 load: Callable = chronos2.load_pipeline,
                 load_ft: Callable = chronos2_ft.load_finetuned) -> list[str]:
    """Load the adapter of the smoke fit back and check it. Return one line per check.

    Input: the config, the name of the entry, H or Q, and the functions that
        read a table, load the pretrained pipeline and load the fine-tuned
        one. The tests hand over ones that read and load no file.
    Output: lines that start with pass: or FAIL:. The first says whether the
        adapter loads onto the base model at the pinned revision. When it
        does not, no other check runs. The second says whether at least one
        weight of the LoRA target modules differs from the base model. The
        third says whether the forecast of one day, from the last context of
        the train series of every zone, is finite. It reads no validation day.
    """
    source = source_settings(config, chronos2.FAMILY)
    seed = set_seed(config)
    folder = adapter_path(config, model_name, experiment, smoke=True)
    loaded = f"the adapter at {folder} loads onto the base model at revision {source['revision']}"
    try:
        merged = load_ft(source, folder, seed)
    except (RuntimeError, ValueError, OSError) as error:
        return [f"FAIL: {loaded}: {error}"]
    lines = [f"pass: {loaded}"]

    base = load(source, seed)
    changed, missing, targets = changed_target_weights(base.model.state_dict(),
                                                       merged.model.state_dict(), LORA_TARGETS)
    verdict = "pass" if changed and not missing else "FAIL"
    lacking = f", and the merged model lacks {len(missing)}: {', '.join(missing)}" if missing else ""
    lines.append(f"{verdict}: {len(changed)} of {targets} weights of the LoRA target modules "
                 f"differ from the base model{lacking}")

    series = train_series(config, experiment, read)
    check_train_only(series, train_cut(config))
    context, horizon = fit_shape(config, experiment, model_name)
    quantiles, _ = merged.predict_quantiles(
        [values.to_numpy(dtype=float)[-context:] for values in series],
        prediction_length=horizon, quantile_levels=[chronos2.MEDIAN], context_length=context)
    finite = all(np.isfinite(np.asarray(forecast)).all() for forecast in quantiles)
    verdict = "pass" if finite else "FAIL"
    lines.append(f"{verdict}: the forecast of the day after the train days is finite "
                 f"in all {len(series)} zones")
    return lines


def main(argv: list[str] | None = None) -> None:
    """Run one fit, or with --smoke the smoke fit and its checks.

    Input: the command line arguments, or None for those of the process.
    A real fit appends its row to finetune_core.csv under paths.results. The
    smoke fit writes no row and prints one pass: or FAIL: line per check.
    After a FAIL: line it ends the process with a non-zero exit. An error
    ends the process with its text in one line.
    """
    parser = argparse.ArgumentParser(description="The LoRA fine-tune of Chronos-2.")
    parser.add_argument("--model", required=True)
    parser.add_argument("--experiment", required=True, choices=list(backtest.EXPERIMENTS))
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args(argv)
    config = load_config()
    mode = "smoke fit" if args.smoke else "fit"
    lines: list[str] = []
    try:
        print(f"Start: the {mode} of {args.model} on experiment {args.experiment}, "
              f"{pd.Timestamp.now(tz='UTC').strftime(TIME_FORMAT)}", flush=True)
        print(f"Hardware: {results.hardware()}", flush=True)
        row = finetune(config, args.model, args.experiment, args.smoke)
        print("Record: " + ", ".join(f"{key} {row[key]}" for key in COLUMNS), flush=True)
        if args.smoke:
            lines = smoke_checks(config, args.model, args.experiment)
            for line in lines:
                print(line, flush=True)
        else:
            path = results.results_path(REPO_ROOT / config["paths"]["results"], KIND, GROUP)
            results.append_rows(path, pd.DataFrame([row], columns=COLUMNS))
            print(f"Wrote 1 row to {path}", flush=True)
    except (ValueError, RuntimeError, OSError) as error:
        sys.exit(str(error))
    print(f"End: {pd.Timestamp.now(tz='UTC').strftime(TIME_FORMAT)}", flush=True)
    failed = [line for line in lines if line.startswith("FAIL:")]
    if failed:
        sys.exit(f"{len(failed)} of {len(lines)} smoke checks failed.")


if __name__ == "__main__":
    main()
