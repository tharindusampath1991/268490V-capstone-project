"""The LoRA timing trial of Chronos-2: seconds per step and peak memory on this CPU.

Usage, from the repo root:
    .venv\\Scripts\\python scripts/finetune_trial.py
        the trial: one fit of experiment H, then the batch ladder of
        experiment Q, then the projection
    .venv\\Scripts\\python scripts/finetune_trial.py --experiment H --batch 256 --steps 11
        one fit. The trial starts each fit this way, in a child process, and
        reads the record of the fit from the last line of its output.

A fit is a LoRA fine-tune of Chronos-2 through Chronos2Pipeline.fit, with the
LoRA config of the library. The data are the train prices of every zone of
the config, one series per zone, from the hourly table for H and the
15-minute table for Q. Tables have a UTC index. The train days end at 00:00
market time on splits.validation_start, so no validation or test day is read.
The context is that of the frozen Chronos-2 setting, backtest.chronos2_model,
and the horizon is one delivery day.

The first step of a fit is a warm-up and is not timed. A step runs from the
end of the step before to the end of this step. The peak memory is the peak
working set of the child process, read after its fit. Each fit runs in its
own process, so its peak is its own.

The trial writes no results row and scores no forecast. The checkpoints go to
the folder of paths.finetune_trial, which git ignores and no step reads. Set
HF_HUB_OFFLINE=1 to keep the load of the weights on the Hugging Face cache.
"""

import argparse
import json
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
import torch
from transformers import TrainerCallback

from epf.config import REPO_ROOT, load_config, ordered_zones
from epf.data.market_time import delivery_days
from epf.data.splits import VALIDATION, split_range, train_cut
from epf.evaluation import backtest, results
from epf.evaluation.cutoff import cut_columns
from epf.models import chronos2
from epf.models.zero_shot import CONTEXT, context_steps, source_settings, units_per_day
from epf.seed import set_seed

LEARNING_RATE = 1e-5          # the docstring of Chronos2Pipeline.fit recommends it for LoRA
H_BATCH = 256
Q_LADDER = (32, 64, 128, 256)
H_STEPS = 11
Q_STEPS = 6
WARMUP_STEPS = 1
LIMIT_GB = 40.0               # the ladder stops before a batch when twice the last peak is above it
NIGHT_HOURS = 10.0
STEPS_PROJECTED = 1000        # the default num_steps of Chronos2Pipeline.fit

SCRIPT_PATH = Path(__file__).resolve()
MB_PER_GB = 1024

Runner = Callable[[str, int, int], dict | None]


class StepTimer(TrainerCallback):
    """Keeps the seconds of every training step.

    A step runs from the end of the step before to the end of this one. The
    first runs from the start of training. So a step holds the draw of its
    batch, which transformers makes before on_step_begin.
    """

    def __init__(self) -> None:
        self.durations: list[float] = []
        self.mark = 0.0

    def on_train_begin(self, args, state, control, **kwargs) -> None:
        """Set the first mark."""
        self.mark = time.perf_counter()

    def on_step_end(self, args, state, control, **kwargs) -> None:
        """Keep the seconds since the last mark, and set a new mark."""
        now = time.perf_counter()
        self.durations.append(now - self.mark)
        self.mark = now


def trial_shape(config: dict, experiment: str) -> tuple[int, int]:
    """Return the context and the horizon of a fit in market time units.

    Input: the config and the experiment, H or Q.
    Output: the context of the entry that backtest.chronos2_model names, and
        one day, both counted on the first validation day: (2016, 24) for H
        and (8064, 96) for Q. That day has no clock change.
    """
    _, make_index = backtest.EXPERIMENTS[experiment]
    day_start, day_end = delivery_days(*split_range(config, VALIDATION))[0]
    index = make_index(day_start, day_end)
    days = config["models"][config["backtest"]["chronos2_model"]][CONTEXT]
    return context_steps(days, index), units_per_day(index)


def train_series(config: dict, experiment: str) -> list[np.ndarray]:
    """Return the train prices of every zone, one array per zone in the order of the config.

    Input: the config and the experiment, H (hourly table) or Q (15-minute table).
    Output: the prices in EUR/MWh before 00:00 market time on
        splits.validation_start, oldest first. An empty price stays NaN.
        Chronos-2 masks it (DECISIONS entry 30).
    """
    table_name, _ = backtest.EXPERIMENTS[experiment]
    price = cut_columns(config).price
    cut = train_cut(config)
    return [backtest.read_table(config, table_name, zone.key, cut)[price].to_numpy(dtype=float)
            for zone in ordered_zones(config)]


def ladder_allows(peak_mb: float, limit_gb: float = LIMIT_GB) -> bool:
    """Return True when twice a peak in MB stays at or under the limit in GB.

    MB is 2**20 bytes and GB 2**30 bytes, as in epf.evaluation.results.
    """
    return 2 * peak_mb / MB_PER_GB <= limit_gb


def projected_hours(seconds_h: float, seconds_q: float, steps: int = STEPS_PROJECTED) -> float:
    """Return the hours of a number of steps of H and the same number of steps of Q."""
    return steps * (seconds_h + seconds_q) / 3600


def parameter_counts(model: torch.nn.Module) -> tuple[int, int]:
    """Return the number of trainable parameters and of all parameters of a model."""
    parameters = list(model.parameters())
    trainable = sum(parameter.numel() for parameter in parameters if parameter.requires_grad)
    return trainable, sum(parameter.numel() for parameter in parameters)


def fit_record(experiment: str, batch: int, steps: int, durations: list[float],
               peak_mb: float | None, model_type: str, trainable: int, total: int) -> dict:
    """Return the record of one fit, which leaves out the warm-up step.

    Input: the experiment, the batch, the steps of the fit, the seconds of
        each step, the peak memory in MB (None when it was not read), the
        class name of the fitted model, and its trainable and total parameters.
    Output: a dict that JSON can write, with the mean seconds of the timed steps.
    Raises ValueError when not every step was timed, when no step is left
        after the warm-up, and when the trainable parameters are not above 0
        and below the total. Without peft, fit runs a full fine-tune with a
        warning only, and the last rule refuses such a fit.
    """
    if len(durations) != steps:
        raise ValueError(f"The fit ran {steps} steps, but {len(durations)} were timed.")
    timed = durations[WARMUP_STEPS:]
    if not timed:
        raise ValueError(f"The fit of {steps} steps has no step after the {WARMUP_STEPS} "
                         "warm-up step.")
    if not 0 < trainable < total:
        raise ValueError(f"{trainable} of {total} parameters are trainable, so the fit had no "
                         "LoRA adapter.")
    return {"experiment": experiment, "batch": batch, "steps": steps,
            "timed_steps": steps - WARMUP_STEPS, "seconds_per_step": sum(timed) / len(timed),
            "peak_mb": peak_mb, "model_type": model_type, "trainable_params": trainable,
            "total_params": total}


def fit_line(fit: dict) -> str:
    """Return the line that reports the record of one fit."""
    peak = "-" if fit["peak_mb"] is None else f"{fit['peak_mb']:.0f}"
    return (f"{fit['experiment']} batch {fit['batch']}: {fit['seconds_per_step']:.2f} s per step "
            f"over {fit['timed_steps']} timed steps, peak {peak} MB, {fit['model_type']}, "
            f"{fit['trainable_params']} of {fit['total_params']} parameters trainable")


def run_fit(config: dict, experiment: str, batch: int, steps: int,
            load: Callable = chronos2.load_pipeline) -> dict:
    """Run one LoRA fit of Chronos-2 on the train prices and return its record.

    Input: the config, the experiment, H or Q, the batch, the number of
        steps, and the function that loads the pipeline. The tests hand over
        one that loads nothing.
    Output: the record of fit_record, after one printed line with the
        seconds of every step. The checkpoint goes to
        paths.finetune_trial/{experiment}_batch{batch}.
    """
    seed = set_seed(config)
    pipeline = load(source_settings(config, chronos2.FAMILY), seed)
    context, horizon = trial_shape(config, experiment)
    timer = StepTimer()
    finetuned = pipeline.fit(
        train_series(config, experiment),
        prediction_length=horizon,
        finetune_mode="lora",            # no lora_config: the library's LoRA config
        context_length=context,
        learning_rate=LEARNING_RATE,
        num_steps=steps,
        batch_size=batch,
        output_dir=REPO_ROOT / config["paths"]["finetune_trial"] / f"{experiment}_batch{batch}",
        callbacks=[timer],
        seed=seed,                       # goes on to TrainingArguments
    )
    seconds = ", ".join(f"{duration:.2f}" for duration in timer.durations)
    print(f"{experiment} batch {batch}: step seconds {seconds}", flush=True)
    return fit_record(experiment, batch, steps, timer.durations, results.peak_memory_mb(),
                      type(finetuned.model).__name__, *parameter_counts(finetuned.model))


def run_child(experiment: str, batch: int, steps: int) -> dict | None:
    """Run one fit in a child process of this script and return its record.

    The progress bar and any error of the child reach the console as they
    come. Its output is printed whole when it ends. That output also holds
    the log lines of the trainer, so only its last line is read.
    Output: the record, or None when the child ended with an error.
    """
    completed = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--experiment", experiment, "--batch", str(batch),
         "--steps", str(steps)],
        stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", check=False)
    print(completed.stdout, end="", flush=True)
    if completed.returncode != 0:
        return None
    return json.loads(completed.stdout.strip().splitlines()[-1])


def may_climb(fit: dict) -> bool:
    """Return True when the ladder may go on to the batch after this Q fit.

    It may not without a peak, or when twice the peak is above LIMIT_GB.
    The second case prints one line.
    """
    if fit["peak_mb"] is None:
        return False
    if ladder_allows(fit["peak_mb"]):
        return True
    print(f"Q batch {fit['batch']}: twice its peak is {2 * fit['peak_mb'] / MB_PER_GB:.1f} GB, "
          f"above {LIMIT_GB:.0f} GB. The ladder stops.", flush=True)
    return False


def run_ladder(run: Runner) -> list[dict]:
    """Run the Q fits of Q_LADDER in order, Q_STEPS each, and return the records of those that ran.

    The ladder stops at a fit that ended with an error, and before the next
    batch when the last fit has no peak or may_climb refuses it.
    """
    records: list[dict] = []
    for batch in Q_LADDER:
        if records and not may_climb(records[-1]):
            break
        fit = run("Q", batch, Q_STEPS)
        if fit is None:
            print(f"Q batch {batch}: the fit ended with an error. The ladder stops.", flush=True)
            break
        print(fit_line(fit), flush=True)
        records.append(fit)
    return records


def run_trial(run: Runner) -> float:
    """Run the fit of H, then the ladder of Q, and print the projection.

    Input: the function that runs one fit, run_child in the trial.
    Output: the projected hours of STEPS_PROJECTED steps of H at H_BATCH and
        of Q at the largest batch that ran. The last printed line starts with
        pass: when they are at most NIGHT_HOURS, and with FAIL: otherwise.
    Ends with one line when the fit of H or the first fit of Q ended with an error.
    """
    h_fit = run("H", H_BATCH, H_STEPS)
    if h_fit is None:
        sys.exit(f"H batch {H_BATCH}: the fit ended with an error, so the trial has no "
                 "projection.")
    print(fit_line(h_fit), flush=True)
    q_fits = run_ladder(run)
    if not q_fits:
        sys.exit(f"Q batch {Q_LADDER[0]}: the fit ended with an error, so the trial has no "
                 "projection.")
    q_fit = q_fits[-1]
    seconds_h, seconds_q = h_fit["seconds_per_step"], q_fit["seconds_per_step"]
    hours = projected_hours(seconds_h, seconds_q)
    print(f"Projection: H at batch {H_BATCH} and Q at batch {q_fit['batch']}: "
          f"{STEPS_PROJECTED} x ({seconds_h:.2f} + {seconds_q:.2f}) s / 3600 = {hours:.2f} hours",
          flush=True)
    verdict = "pass" if hours <= NIGHT_HOURS else "FAIL"
    print(f"{verdict}: the projection is within the night of {NIGHT_HOURS:.0f} hours", flush=True)
    return hours


def main(argv: list[str] | None = None) -> None:
    """Run the trial, or with --experiment, --batch and --steps one fit.

    Input: the command line arguments, or None for those of the process.
    One fit prints its record as JSON on its last line. A ValueError of the
    fit ends the process with its text.
    """
    parser = argparse.ArgumentParser(description="The LoRA timing trial of Chronos-2.")
    parser.add_argument("--experiment", choices=list(backtest.EXPERIMENTS))
    parser.add_argument("--batch", type=int)
    parser.add_argument("--steps", type=int)
    args = parser.parse_args(argv)
    given = [args.experiment, args.batch, args.steps]
    if all(value is None for value in given):
        print(f"Hardware: {results.hardware()}", flush=True)
        run_trial(run_child)
        return
    if any(value is None for value in given):
        parser.error("one fit needs --experiment, --batch and --steps together")
    try:
        record = run_fit(load_config(), args.experiment, args.batch, args.steps)
    except ValueError as error:
        sys.exit(str(error))
    print(json.dumps(record), flush=True)


if __name__ == "__main__":
    main()
