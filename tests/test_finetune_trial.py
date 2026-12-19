"""Tests for the LoRA timing trial, scripts/finetune_trial.py.

The script is loaded from its path, because scripts/ is no package. The tests
start no process, load no weights, use no network and read no file under
data/. A fake reader gives synthetic price tables, a stub stands in for the
Chronos-2 pipeline, and a fake runner stands in for the child processes.
"""

import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import torch
from transformers import TrainerCallback

from epf.config import REPO_ROOT, load_config, ordered_zones
from epf.data.splits import train_cut
from epf.data.validate import HOURLY, QUARTER_HOUR
from epf.evaluation import backtest

SCRIPT = REPO_ROOT / "scripts" / "finetune_trial.py"
CONFIG = load_config()
PRICE = CONFIG["backtest"]["price_column"]
FREQ = {HOURLY: "h", QUARTER_HOUR: "15min"}
RECORD_KEYS = ["experiment", "batch", "steps", "timed_steps", "seconds_per_step", "peak_mb",
               "model_type", "trainable_params", "total_params"]
LOW_MEMORY = {batch: (1.0, 1000.0) for batch in (32, 64, 128, 256)}   # seconds per step, peak MB
LADDER_TO_128 = {32: (5.0, 9000.0), 64: (9.0, 18000.0), 128: (26.0, 30000.0),
                 256: (50.0, 50000.0)}


def load_script():
    """Load scripts/finetune_trial.py as a module, without running its main."""
    spec = importlib.util.spec_from_file_location("finetune_trial", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


trial = load_script()


def synthetic_table(freq: str, offset: float) -> pd.DataFrame:
    """A price table with a UTC index over June 2026 whose prices count up from offset."""
    index = pd.date_range("2026-06-01", "2026-07-01", freq=freq, tz="UTC", inclusive="left")
    return pd.DataFrame({PRICE: offset + np.arange(len(index), dtype=float)}, index=index)


@pytest.fixture
def read_calls(monkeypatch) -> list[tuple]:
    """Replace backtest.read_table by synthetic tables and keep its calls.

    The prices of a zone start at 1000 times its place in the config, so an
    array names its zone. Like the real reader it keeps the rows before end.
    """
    zones = [zone.key for zone in ordered_zones(CONFIG)]
    calls = []

    def fake_read_table(config, table_name, zone_key, end):
        calls.append((table_name, zone_key, end))
        table = synthetic_table(FREQ[table_name], 1000.0 * zones.index(zone_key))
        return table[table.index < end]

    monkeypatch.setattr(backtest, "read_table", fake_read_table)
    return calls


def record(experiment: str, batch: int, seconds: float, peak_mb: float) -> dict:
    """The record of one fit whose timed steps all took the given seconds."""
    steps = trial.H_STEPS if experiment == "H" else trial.Q_STEPS
    return trial.fit_record(experiment, batch, steps, [99.0] + [seconds] * (steps - 1), peak_mb,
                            "PeftModel", 10, 100)


class FakeRunner:
    """Stands in for run_child: answers each fit with fixed numbers and keeps the calls."""

    def __init__(self, h_seconds: float, q_fits: dict[int, tuple[float, float]],
                 failing: tuple[tuple[str, int], ...] = ()):
        self.h_seconds, self.q_fits, self.failing = h_seconds, q_fits, failing
        self.calls: list[tuple[str, int, int]] = []

    def __call__(self, experiment: str, batch: int, steps: int) -> dict | None:
        self.calls.append((experiment, batch, steps))
        if (experiment, batch) in self.failing:
            return None
        if experiment == "H":
            return record("H", batch, self.h_seconds, 9000.0)
        seconds, peak_mb = self.q_fits[batch]
        return record("Q", batch, seconds, peak_mb)


class StubPipeline:
    """Stands in for the loaded Chronos2Pipeline. Its fit keeps its arguments and runs the callbacks."""

    def __init__(self):
        self.calls: list[tuple[list, dict]] = []

    def fit(self, inputs, **options):
        self.calls.append((inputs, options))
        for callback in options["callbacks"]:
            callback.on_train_begin(None, None, None)
            for _ in range(options["num_steps"]):
                callback.on_step_end(None, None, None)
        model = torch.nn.Linear(3, 2)               # a weight of 6 and a bias of 2
        model.weight.requires_grad_(False)
        return SimpleNamespace(model=model)


def test_the_constants_hold_the_owners_picks():
    assert trial.LEARNING_RATE == 1e-5
    assert (trial.H_BATCH, trial.Q_LADDER) == (256, (32, 64, 128, 256))
    assert (trial.H_STEPS, trial.Q_STEPS, trial.WARMUP_STEPS) == (11, 6, 1)
    assert (trial.LIMIT_GB, trial.NIGHT_HOURS, trial.STEPS_PROJECTED) == (40.0, 10.0, 1000)


@pytest.mark.parametrize("experiment, shape", [("H", (2016, 24)), ("Q", (8064, 96))])
def test_trial_shape_is_the_context_of_the_frozen_chronos2_setting_and_one_day(experiment, shape):
    assert trial.trial_shape(CONFIG, experiment) == shape


@pytest.mark.parametrize("experiment, table_name", [("H", HOURLY), ("Q", QUARTER_HOUR)])
def test_train_series_gives_each_zone_its_prices_before_the_validation_days_in_config_order(
        read_calls, experiment, table_name):
    zones = [zone.key for zone in ordered_zones(CONFIG)]
    cut = train_cut(CONFIG)
    table = synthetic_table(FREQ[table_name], 0.0)
    before_cut = table[table.index < cut][PRICE].to_numpy()

    series = trial.train_series(CONFIG, experiment)

    assert read_calls == [(table_name, key, cut) for key in zones]
    assert len(series) == len(zones)
    for place, values in enumerate(series):
        assert isinstance(values, np.ndarray)
        np.testing.assert_array_equal(values, before_cut + 1000.0 * place)


def test_ladder_allows_a_doubled_peak_up_to_the_limit_and_no_more():
    assert trial.ladder_allows(20480.0)            # twice is 40960 MB, exactly 40 GB
    assert not trial.ladder_allows(20481.0)
    assert trial.ladder_allows(512.0, limit_gb=1.0)
    assert not trial.ladder_allows(513.0, limit_gb=1.0)


def test_projected_hours_adds_the_steps_of_h_and_q():
    assert trial.projected_hours(10.0, 26.0, 1000) == 10.0
    assert trial.projected_hours(10.0, 26.0) == 10.0
    assert trial.projected_hours(1.0, 2.0, 1200) == 1.0


def test_step_timer_takes_each_step_from_the_end_of_the_step_before(monkeypatch):
    ticks = iter([100.0, 102.5, 104.0, 107.0])
    monkeypatch.setattr(time, "perf_counter", lambda: next(ticks))
    timer = trial.StepTimer()

    timer.on_train_begin(None, None, None)
    for _ in range(3):
        timer.on_step_end(None, None, None)

    assert isinstance(timer, TrainerCallback)
    assert timer.durations == [2.5, 1.5, 3.0]


def test_parameter_counts_gives_the_trainable_and_all_parameters():
    layer = torch.nn.Linear(3, 2)       # a weight of 6 and a bias of 2
    layer.bias.requires_grad_(False)

    assert trial.parameter_counts(layer) == (6, 8)


def test_fit_record_holds_the_nine_keys_and_leaves_out_the_warm_up_step():
    result = trial.fit_record("Q", 64, 4, [9.0, 2.0, 3.0, 4.0], 18000.5, "PeftModel", 120, 1000)

    assert list(result) == RECORD_KEYS
    assert result == {"experiment": "Q", "batch": 64, "steps": 4, "timed_steps": 3,
                      "seconds_per_step": 3.0, "peak_mb": 18000.5, "model_type": "PeftModel",
                      "trainable_params": 120, "total_params": 1000}
    assert json.loads(json.dumps(result)) == result


@pytest.mark.parametrize("steps, durations, trainable", [
    (4, [9.0, 2.0, 3.0], 120),           # the callback saw 3 of 4 steps
    (1, [9.0], 120),                     # no timed step after the warm-up
    (4, [9.0, 2.0, 3.0, 4.0], 1000),     # every parameter trained: no LoRA adapter
    (4, [9.0, 2.0, 3.0, 4.0], 0),        # no parameter trained
])
def test_fit_record_refuses_a_fit_that_it_cannot_report(steps, durations, trainable):
    with pytest.raises(ValueError):
        trial.fit_record("H", 256, steps, durations, 9000.0, "PeftModel", trainable, 1000)


def test_run_fit_hands_the_library_the_settings_of_the_trial(read_calls):
    pipeline = StubPipeline()
    loads = []

    def load(source, seed):
        loads.append((source, seed))
        return pipeline

    result = trial.run_fit(CONFIG, "Q", 64, 6, load=load)

    inputs, options = pipeline.calls[0]
    assert loads == [(CONFIG["foundation_models"]["chronos2"], CONFIG["seed"])]
    assert len(inputs) == len(CONFIG["zones"]) == len(read_calls)
    assert {key: options[key] for key in ("prediction_length", "finetune_mode", "context_length",
                                          "learning_rate", "num_steps", "batch_size", "seed")} == {
        "prediction_length": 96, "finetune_mode": "lora", "context_length": 8064,
        "learning_rate": 1e-5, "num_steps": 6, "batch_size": 64, "seed": CONFIG["seed"]}
    assert "lora_config" not in options
    assert Path(options["output_dir"]) == (REPO_ROOT / CONFIG["paths"]["finetune_trial"]
                                           / "Q_batch64")
    assert [type(callback) for callback in options["callbacks"]] == [trial.StepTimer]
    assert (result["experiment"], result["batch"], result["steps"],
            result["timed_steps"]) == ("Q", 64, 6, 5)
    assert (result["model_type"], result["trainable_params"],
            result["total_params"]) == ("Linear", 2, 8)


def test_run_child_starts_this_script_for_one_fit_and_reads_its_last_line(monkeypatch, capsys):
    expected = record("Q", 64, 2.0, 18000.0)
    commands = []

    def fake_run(command, **options):
        commands.append(command)
        return subprocess.CompletedProcess(
            command, 0, stdout="{'train_runtime': 12.5}\n" + json.dumps(expected) + "\n")

    monkeypatch.setattr(subprocess, "run", fake_run)

    result = trial.run_child("Q", 64, 6)

    command = commands[0]
    assert command[0] == sys.executable
    assert Path(command[1]) == SCRIPT
    assert command[2:] == ["--experiment", "Q", "--batch", "64", "--steps", "6"]
    assert result == expected
    assert "train_runtime" in capsys.readouterr().out      # the output of the child is shown


def test_run_child_gives_none_when_the_fit_ended_with_an_error(monkeypatch):
    monkeypatch.setattr(subprocess, "run",
                        lambda command, **options: subprocess.CompletedProcess(command, 1, stdout=""))

    assert trial.run_child("H", 256, 11) is None


def test_the_ladder_stops_before_a_batch_whose_doubled_peak_would_pass_40_gb():
    runner = FakeRunner(10.0, LADDER_TO_128)

    records = trial.run_ladder(runner)

    assert [fit["batch"] for fit in records] == [32, 64, 128]      # 2 x 30000 MB is above 40 GB
    assert runner.calls == [("Q", 32, 6), ("Q", 64, 6), ("Q", 128, 6)]


def test_the_ladder_runs_every_batch_while_the_memory_stays_low():
    records = trial.run_ladder(FakeRunner(10.0, LOW_MEMORY))

    assert [fit["batch"] for fit in records] == [32, 64, 128, 256]


def test_the_ladder_stops_at_a_fit_that_ended_with_an_error():
    runner = FakeRunner(10.0, LOW_MEMORY, failing=(("Q", 128),))

    assert [fit["batch"] for fit in trial.run_ladder(runner)] == [32, 64]
    assert runner.calls[-1] == ("Q", 128, 6)


def test_run_trial_projects_h_at_256_and_q_at_the_largest_batch_that_ran(capsys):
    runner = FakeRunner(10.0, LADDER_TO_128)

    hours = trial.run_trial(runner)

    out = capsys.readouterr().out
    assert runner.calls[0] == ("H", 256, 11)
    assert hours == 10.0
    assert "Q at batch 128" in out
    assert "1000 x (10.00 + 26.00) s / 3600 = 10.00 hours" in out
    assert "pass: the projection is within the night of 10 hours" in out


def test_run_trial_marks_a_projection_above_the_night_as_fail(capsys):
    q_fits = {**LADDER_TO_128, 128: (27.0, 30000.0)}

    hours = trial.run_trial(FakeRunner(10.0, q_fits))

    assert hours == pytest.approx(37000 / 3600)
    assert "FAIL: the projection is within the night of 10 hours" in capsys.readouterr().out


@pytest.mark.parametrize("failing, calls", [
    ((("H", 256),), [("H", 256, 11)]),
    ((("Q", 32),), [("H", 256, 11), ("Q", 32, 6)]),
])
def test_run_trial_ends_with_one_line_when_an_experiment_has_no_fit(failing, calls):
    runner = FakeRunner(10.0, LOW_MEMORY, failing=failing)

    with pytest.raises(SystemExit, match="no projection"):
        trial.run_trial(runner)

    assert runner.calls == calls


def test_main_with_a_fit_prints_its_record_as_the_last_line(monkeypatch, capsys):
    expected = record("H", 256, 5.0, 9000.0)
    fits = []

    def fake_run_fit(config, experiment, batch, steps):
        fits.append((experiment, batch, steps))
        return expected

    monkeypatch.setattr(trial, "run_fit", fake_run_fit)

    trial.main(["--experiment", "H", "--batch", "256", "--steps", "11"])

    assert fits == [("H", 256, 11)]
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1]) == expected


def test_main_without_arguments_runs_the_trial_with_child_processes(monkeypatch):
    runners = []
    monkeypatch.setattr(trial, "run_trial", lambda run: runners.append(run) or 10.0)

    trial.main([])

    assert runners == [trial.run_child]


def test_main_refuses_a_fit_without_its_batch_and_steps():
    with pytest.raises(SystemExit):
        trial.main(["--experiment", "H"])
