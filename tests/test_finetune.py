"""Tests for the LoRA fine-tune command, src/epf/models/finetune.py.

The tests load no weights, use no network, start no fit and read no file under
data/. A fake reader gives synthetic price tables, a stub stands in for the
Chronos-2 pipeline and its fit, and the folders of the config point to a
temporary folder. One test reads the source text of the installed
chronos/chronos2/pipeline.py and imports nothing from it.
"""

import importlib.util
import itertools
import json
import re
import time
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import torch
from transformers import TrainerCallback

import epf.models.finetune as finetune
from epf.config import REPO_ROOT, load_config, ordered_zones
from epf.data.splits import train_cut
from epf.data.validate import HOURLY, QUARTER_HOUR
from epf.evaluation import results
from epf.models import chronos2_ft

CONFIG = load_config()
PRICE = CONFIG["backtest"]["price_column"]
NAME = "chronos2_ft_84"
ZONES = [zone.key for zone in ordered_zones(CONFIG)]
FREQ = {HOURLY: "h", QUARTER_HOUR: "15min"}
STEP = {HOURLY: timedelta(hours=1), QUARTER_HOUR: timedelta(minutes=15)}
TABLES = {"H": HOURLY, "Q": QUARTER_HOUR}
MODEL_LIMIT = 8192   # the context of Chronos-2, as the stubs of the other Chronos-2 tests give it
COLUMNS = ["model", "experiment", "start_utc", "end_utc", "train_seconds", "steps", "batch_size",
           "seconds_per_step", "train_loss", "peak_memory_mb", "hardware", "seed",
           "trainable_params", "total_params", "model_params"]
LIBRARY_DEFAULT = re.compile(
    r"if lora_config is None:\s*lora_config = LoraConfig\(\s*r=(\d+),\s*lora_alpha=(\d+),"
    r"\s*target_modules=\[(.*?)\]", re.DOTALL)


def synthetic_table(table_name: str, offset: float) -> pd.DataFrame:
    """A price table with a UTC index over June and July 2026 whose prices count up from offset."""
    index = pd.date_range("2026-06-01", "2026-08-01", freq=FREQ[table_name], tz="UTC",
                          inclusive="left")
    return pd.DataFrame({PRICE: offset + np.arange(len(index), dtype=float)}, index=index)


class Reader:
    """Stands in for backtest.read_table and keeps its calls.

    The prices of a zone start at 1000 times its place in the config, so a
    series names its zone. Like the real reader it keeps the rows before end,
    unless it is made to leak.
    """

    def __init__(self, leak: bool = False):
        self.leak = leak
        self.calls: list[tuple] = []

    def __call__(self, config, table_name, zone_key, end):
        self.calls.append((table_name, zone_key, end))
        table = synthetic_table(table_name, 1000.0 * ZONES.index(zone_key))
        return table if self.leak else table[table.index < end]


class StubPipeline:
    """Stands in for the loaded Chronos2Pipeline.

    Its fit keeps its arguments, logs a loss to the callbacks, writes the
    adapter folder as the library does and returns a model with 2 of 8
    parameters trainable. With save=False it writes no folder.
    """

    def __init__(self, trainable: str = "bias", save: bool = True):
        self.calls: list[tuple[list, dict]] = []
        self.trainable = trainable
        self.save = save

    def fit(self, inputs, **options):
        self.calls.append((inputs, options))
        for callback in options["callbacks"]:
            callback.on_log(None, None, None, logs={"loss": 3.5})
            callback.on_log(None, None, None, logs={"train_loss": 2.75, "epoch": 1.0})
        if self.save:
            (Path(options["output_dir"]) / chronos2_ft.ADAPTER).mkdir(parents=True)
        model = torch.nn.Linear(3, 2)               # a weight of 6 and a bias of 2
        for name, parameter in model.named_parameters():
            parameter.requires_grad_(self.trainable in (name, "all"))
        return SimpleNamespace(model=model)


class Loader:
    """Stands in for chronos2.load_pipeline and keeps its calls."""

    def __init__(self, pipeline: StubPipeline):
        self.pipeline = pipeline
        self.calls: list[tuple[dict, int]] = []

    def __call__(self, source: dict, seed: int) -> StubPipeline:
        self.calls.append((source, seed))
        return self.pipeline


def tmp_config(tmp_path: Path) -> dict:
    """The project config with its fine-tune, trial and results folders under tmp_path."""
    folders = {key: str(tmp_path / key) for key in ("finetuned", "finetune_trial", "results")}
    return {**CONFIG, "paths": {**CONFIG["paths"], **folders}}


@pytest.fixture
def fixed_readings(monkeypatch):
    """Fix the clock, the peak memory and the hardware line that the command reads."""
    ticks = itertools.count(100.0, 60.0)
    monkeypatch.setattr(time, "perf_counter", lambda: next(ticks))
    monkeypatch.setattr(results, "peak_memory_mb", lambda: 46762.5)
    monkeypatch.setattr(results, "hardware", lambda: "test CPU | 12 cores")


# The library default and the shape of a fit.

def test_lora_targets_rank_and_alpha_equal_the_default_in_the_installed_library():
    folder = Path(importlib.util.find_spec("chronos").submodule_search_locations[0])
    text = (folder / "chronos2" / "pipeline.py").read_text(encoding="utf-8")

    rank, alpha, targets = LIBRARY_DEFAULT.search(text).groups()

    assert finetune.LORA_TARGETS == tuple(re.findall(r'"([^"]+)"', targets))
    entry = CONFIG["models"][NAME]
    assert (entry["lora_rank"], entry["lora_alpha"]) == (int(rank), int(alpha)) == (8, 16)


@pytest.mark.parametrize("experiment, shape", [("H", (2016, 24)), ("Q", (8064, 96))])
def test_fit_shape_is_the_context_of_the_entry_and_one_day(experiment, shape):
    assert finetune.fit_shape(CONFIG, experiment) == shape
    assert finetune.fit_shape(CONFIG, experiment, NAME) == shape


@pytest.mark.parametrize("experiment", ["H", "Q"])
def test_the_context_of_a_fit_stays_within_the_model_limit(experiment):
    context, horizon = finetune.fit_shape(CONFIG, experiment)

    assert context <= MODEL_LIMIT
    assert horizon in (24, 96)


# The train series and the leakage guard.

@pytest.mark.parametrize("experiment", ["H", "Q"])
def test_train_series_gives_each_zone_its_prices_before_the_cut_in_config_order(experiment):
    reader = Reader()
    cut = train_cut(CONFIG)

    series = finetune.train_series(CONFIG, experiment, read=reader)

    assert reader.calls == [(TABLES[experiment], key, cut) for key in ZONES]
    assert [values.name for values in series] == ZONES
    for place, values in enumerate(series):
        assert str(values.index.tz) == "UTC"
        assert values.index[-1] < cut
        assert values.index[-1] + STEP[TABLES[experiment]] == cut
        assert values.iloc[0] == 1000.0 * place


@pytest.mark.parametrize("last", ["2026-06-22 22:00", "2026-06-22 23:00"])
def test_check_train_only_refuses_a_timestamp_at_or_after_the_cut(last):
    cut = train_cut(CONFIG)                  # 2026-06-22 22:00 UTC
    clean = pd.Series([1.0, 2.0], index=pd.DatetimeIndex(["2026-06-22 20:00", "2026-06-22 21:00"],
                                                          tz="UTC"), name="first")
    leaking = pd.Series([1.0, 2.0], index=pd.DatetimeIndex(["2026-06-22 21:00", last], tz="UTC"),
                        name="second")

    finetune.check_train_only([clean], cut)
    with pytest.raises(ValueError, match="second") as caught:
        finetune.check_train_only([clean, leaking], cut)

    assert str(pd.Timestamp(last, tz="UTC")) in str(caught.value)


@pytest.mark.parametrize("experiment", ["H", "Q"])
def test_finetune_ends_with_the_leak_before_any_fit(tmp_path, experiment):
    pipeline = StubPipeline()
    loader = Loader(pipeline)

    with pytest.raises(ValueError, match=ZONES[0]):
        finetune.finetune(tmp_config(tmp_path), NAME, experiment, smoke=False, load=loader,
                          read=Reader(leak=True))

    assert pipeline.calls == []
    assert not (tmp_path / "finetuned").exists()


# The fit.

@pytest.mark.parametrize("experiment, context, horizon, batch",
                         [("H", 2016, 24, 256), ("Q", 8064, 96, 32)])
def test_fit_receives_the_settings_of_the_entry_and_the_train_series_only(
        tmp_path, fixed_readings, experiment, context, horizon, batch):
    config = tmp_config(tmp_path)
    pipeline = StubPipeline()
    loader = Loader(pipeline)
    expected = finetune.train_series(config, experiment, read=Reader())

    finetune.finetune(config, NAME, experiment, smoke=False, load=loader, read=Reader())

    inputs, options = pipeline.calls[0]
    assert loader.calls == [(CONFIG["foundation_models"]["chronos2"], CONFIG["seed"])]
    assert len(inputs) == len(ZONES)
    for given, values in zip(inputs, expected):
        np.testing.assert_array_equal(given, values.to_numpy(dtype=float))
    callbacks = options.pop("callbacks")
    assert [type(callback) for callback in callbacks] == [finetune.LossLogger]
    assert isinstance(callbacks[0], TrainerCallback)
    assert options == {
        "prediction_length": horizon, "finetune_mode": "lora",
        "lora_config": {"r": 8, "lora_alpha": 16, "target_modules": list(finetune.LORA_TARGETS)},
        "context_length": context, "learning_rate": 1e-5, "num_steps": 200, "batch_size": batch,
        "output_dir": tmp_path / "finetuned" / NAME / experiment, "seed": CONFIG["seed"]}
    assert "validation_inputs" not in options


def test_the_adapter_of_the_project_config_goes_under_data_finetuned():
    assert finetune.adapter_path(CONFIG, NAME, "H", smoke=False) == (
        REPO_ROOT / "data" / "finetuned" / NAME / "H" / chronos2_ft.ADAPTER)
    assert finetune.adapter_path(CONFIG, NAME, "Q", smoke=True) == (
        REPO_ROOT / "data" / "finetune_trial" / "smoke" / "Q" / chronos2_ft.ADAPTER)


def test_a_smoke_fit_runs_two_steps_into_the_smoke_folder(tmp_path, fixed_readings):
    pipeline = StubPipeline()

    row = finetune.finetune(tmp_config(tmp_path), NAME, "H", smoke=True, load=Loader(pipeline),
                            read=Reader())

    _, options = pipeline.calls[0]
    assert options["num_steps"] == 2
    assert options["output_dir"] == tmp_path / "finetune_trial" / "smoke" / "H"
    assert row["steps"] == 2
    assert not (tmp_path / "finetuned").exists()
    assert not (tmp_path / "results").exists()


@pytest.mark.parametrize("smoke", [False, True])
def test_a_second_fit_is_refused_when_the_adapter_folder_exists(tmp_path, smoke):
    config = tmp_config(tmp_path)
    finetune.adapter_path(config, NAME, "H", smoke).mkdir(parents=True)
    pipeline = StubPipeline()

    with pytest.raises(ValueError, match=chronos2_ft.ADAPTER):
        finetune.finetune(config, NAME, "H", smoke=smoke, load=Loader(pipeline), read=Reader())

    assert pipeline.calls == []


@pytest.mark.parametrize("name, message", [("chronos2_84", "chronos2_ft"),
                                           ("lgbm_load_826_slow", "chronos2_ft"),
                                           ("no_such_model", "no_such_model")])
def test_an_entry_of_another_family_is_refused(tmp_path, name, message):
    pipeline = StubPipeline()

    with pytest.raises(ValueError, match=message):
        finetune.finetune(tmp_config(tmp_path), name, "H", smoke=False, load=Loader(pipeline),
                          read=Reader())

    assert pipeline.calls == []


def test_an_unknown_experiment_is_refused(tmp_path):
    with pytest.raises(ValueError, match="Unknown experiments"):
        finetune.finetune(tmp_config(tmp_path), NAME, "D", smoke=False,
                          load=Loader(StubPipeline()), read=Reader())


@pytest.mark.parametrize("trainable", ["none", "all"])
def test_a_fit_without_a_lora_adapter_is_refused(tmp_path, fixed_readings, trainable):
    with pytest.raises(ValueError, match="trainable"):
        finetune.finetune(tmp_config(tmp_path), NAME, "H", smoke=False,
                          load=Loader(StubPipeline(trainable)), read=Reader())


def test_the_cost_of_a_fit_is_printed_before_a_guard_refuses_it(tmp_path, fixed_readings,
                                                                 capsys):
    with pytest.raises(ValueError, match="trainable"):
        finetune.finetune(tmp_config(tmp_path), NAME, "H", smoke=False,
                          load=Loader(StubPipeline("none")), read=Reader())

    assert capsys.readouterr().out.splitlines() == [
        "Fit: 60.00 s of training, peak 46762 MB, train loss 2.75"]


def test_a_fit_that_saved_no_adapter_is_refused(tmp_path, fixed_readings):
    with pytest.raises(ValueError, match=chronos2_ft.ADAPTER):
        finetune.finetune(tmp_config(tmp_path), NAME, "H", smoke=False,
                          load=Loader(StubPipeline(save=False)), read=Reader())


def test_the_row_holds_the_15_columns_with_the_readings_of_results(tmp_path, fixed_readings):
    row = finetune.finetune(tmp_config(tmp_path), NAME, "Q", smoke=False,
                            load=Loader(StubPipeline()), read=Reader())

    assert list(row) == COLUMNS == finetune.COLUMNS
    assert {key: row[key] for key in COLUMNS if key not in ("start_utc", "end_utc")} == {
        "model": NAME, "experiment": "Q", "train_seconds": 60.0, "steps": 200, "batch_size": 32,
        "seconds_per_step": 60.0 / 200, "train_loss": 2.75, "peak_memory_mb": 46762.5,
        "hardware": "test CPU | 12 cores", "seed": CONFIG["seed"], "trainable_params": 2,
        "total_params": 8,
        "model_params": json.dumps({**CONFIG["models"][NAME],
                                    **CONFIG["foundation_models"]["chronos2"]})}
    start, end = pd.Timestamp(row["start_utc"]), pd.Timestamp(row["end_utc"])
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", row["start_utc"])
    assert str(start.tz) == "UTC" and start <= end


def test_the_loss_logger_keeps_the_train_loss_of_the_end_of_training():
    logger = finetune.LossLogger()

    logger.on_log(None, None, None, logs={"loss": 3.5})
    assert logger.train_loss is None
    logger.on_log(None, None, None, logs={"train_loss": 2.75})

    assert logger.train_loss == 2.75


# The smoke checks.

class StubNetwork:
    """Stands in for a Chronos-2 network: a state dict of tensors."""

    def __init__(self, weights: dict[str, torch.Tensor]):
        self.weights = weights

    def state_dict(self) -> dict[str, torch.Tensor]:
        return dict(self.weights)


class StubForecaster:
    """Stands in for a loaded pipeline: a network and a forecast that keeps its calls."""

    def __init__(self, weights: dict[str, torch.Tensor], value: float = 1.0):
        self.model = StubNetwork(weights)
        self.value = value
        self.calls: list[dict] = []

    def predict_quantiles(self, inputs, prediction_length, quantile_levels, context_length):
        self.calls.append({"inputs": inputs, "prediction_length": prediction_length,
                           "quantile_levels": quantile_levels, "context_length": context_length})
        shape = (1, prediction_length, len(quantile_levels))
        return [torch.full(shape, self.value) for _ in inputs], [None for _ in inputs]


BASE = {"encoder.block.0.self_attention.q.weight": torch.zeros(2, 2),
        "encoder.block.0.self_attention.q.bias": torch.zeros(2),
        "encoder.block.0.feed_forward.weight": torch.zeros(2, 2),
        "output_patch_embedding.output_layer.weight": torch.zeros(2, 2)}


def test_changed_target_weights_names_the_target_weights_that_differ():
    merged = {**BASE, "encoder.block.0.self_attention.q.weight": torch.eye(2),
              "encoder.block.0.feed_forward.weight": torch.ones(2, 2)}

    changed, missing, targets = finetune.changed_target_weights(BASE, merged,
                                                                finetune.LORA_TARGETS)

    assert changed == ["encoder.block.0.self_attention.q.weight"]
    assert missing == []
    assert targets == 3      # the weight and bias of q and the output layer, not the feed forward


def test_changed_target_weights_keeps_a_missing_target_weight_apart_from_the_changed_ones():
    merged = {name: weight for name, weight in BASE.items()
              if name != "output_patch_embedding.output_layer.weight"}

    changed, missing, targets = finetune.changed_target_weights(BASE, merged,
                                                                finetune.LORA_TARGETS)

    assert changed == []
    assert missing == ["output_patch_embedding.output_layer.weight"]
    assert targets == 3


def test_smoke_checks_fail_when_the_merged_model_lacks_a_target_weight(tmp_path):
    merged = {**{name: weight for name, weight in BASE.items()
                 if name != "output_patch_embedding.output_layer.weight"},
              "encoder.block.0.self_attention.q.weight": torch.eye(2)}

    lines, _, _, _ = run_smoke_checks(tmp_path, merged)

    assert [line.split(":")[0] for line in lines] == ["pass", "FAIL", "pass"]
    assert "output_patch_embedding.output_layer.weight" in lines[1]


def run_smoke_checks(tmp_path, merged_weights, value=1.0, fail_load=False):
    """Run smoke_checks with stub loaders. Return its lines, the forecaster and the load calls."""
    config = tmp_config(tmp_path)
    folder = finetune.adapter_path(config, NAME, "H", smoke=True)
    merged = StubForecaster(merged_weights, value)
    loads = []

    def load_ft(source, adapter, seed):
        loads.append((source, adapter, seed))
        if fail_load:
            raise RuntimeError("the keys of the adapter do not fit")
        return merged

    lines = finetune.smoke_checks(config, NAME, "H", read=Reader(),
                                  load=lambda source, seed: StubForecaster(BASE),
                                  load_ft=load_ft)
    return lines, merged, loads, folder


def test_smoke_checks_pass_on_changed_weights_and_a_finite_forecast(tmp_path):
    merged = {**BASE, "output_patch_embedding.output_layer.weight": torch.eye(2)}

    lines, forecaster, loads, folder = run_smoke_checks(tmp_path, merged)

    assert [line.split(":")[0] for line in lines] == ["pass", "pass", "pass"]
    assert loads == [(CONFIG["foundation_models"]["chronos2"], folder, CONFIG["seed"])]
    call = forecaster.calls[0]
    series = finetune.train_series(CONFIG, "H", read=Reader())
    assert len(call["inputs"]) == len(ZONES)
    for given, values in zip(call["inputs"], series):
        np.testing.assert_array_equal(given, values.to_numpy(dtype=float)[-2016:])
    assert (call["prediction_length"], call["context_length"]) == (24, 2016)


def test_smoke_checks_fail_when_the_merged_weights_equal_the_base(tmp_path):
    lines, _, _, _ = run_smoke_checks(tmp_path, BASE)

    assert [line.split(":")[0] for line in lines] == ["pass", "FAIL", "pass"]


def test_smoke_checks_fail_on_a_forecast_that_is_not_finite(tmp_path):
    merged = {**BASE, "output_patch_embedding.output_layer.weight": torch.eye(2)}

    lines, _, _, _ = run_smoke_checks(tmp_path, merged, value=float("nan"))

    assert [line.split(":")[0] for line in lines] == ["pass", "pass", "FAIL"]


def test_smoke_checks_stop_with_one_fail_when_the_adapter_does_not_load(tmp_path):
    lines, forecaster, _, _ = run_smoke_checks(tmp_path, BASE, fail_load=True)

    assert len(lines) == 1 and lines[0].startswith("FAIL:")
    assert "do not fit" in lines[0]
    assert forecaster.calls == []


# The command.

def fake_row(experiment: str) -> dict:
    """A row of the 15 columns."""
    return {column: f"{column} value" for column in finetune.COLUMNS} | {"experiment": experiment}


def test_main_appends_the_row_of_a_real_fit_to_the_finetune_file(tmp_path, monkeypatch, capsys):
    config = tmp_config(tmp_path)
    fits = []
    monkeypatch.setattr(finetune, "load_config", lambda: config)
    monkeypatch.setattr(finetune, "finetune",
                        lambda config, name, experiment, smoke: fits.append(
                            (name, experiment, smoke)) or fake_row(experiment))
    monkeypatch.setattr(finetune, "smoke_checks", lambda *args, **kwargs: pytest.fail("smoke"))

    finetune.main(["--model", NAME, "--experiment", "Q"])

    assert fits == [(NAME, "Q", False)]
    written = results.read_rows(tmp_path / "results" / "finetune_core.csv")
    assert list(written.columns) == finetune.COLUMNS
    assert written.to_dict("records") == [fake_row("Q")]
    out = capsys.readouterr().out
    assert "Hardware: " in out
    assert str(tmp_path / "results" / "finetune_core.csv") in out


def test_main_with_smoke_writes_no_row_and_prints_the_checks(tmp_path, monkeypatch, capsys):
    config = tmp_config(tmp_path)
    fits, appended = [], []
    monkeypatch.setattr(finetune, "load_config", lambda: config)
    monkeypatch.setattr(finetune, "finetune",
                        lambda config, name, experiment, smoke: fits.append(
                            (name, experiment, smoke)) or fake_row(experiment))
    monkeypatch.setattr(finetune, "smoke_checks",
                        lambda config, name, experiment: ["pass: one", "FAIL: two"])
    monkeypatch.setattr(results, "append_rows", lambda path, rows: appended.append(path))

    with pytest.raises(SystemExit) as ended:
        finetune.main(["--model", NAME, "--experiment", "H", "--smoke"])

    assert ended.value.code not in (None, 0)
    assert fits == [(NAME, "H", True)]
    assert appended == []
    assert not (tmp_path / "results").exists()
    lines = capsys.readouterr().out.splitlines()
    assert lines[-3:-1] == ["pass: one", "FAIL: two"]
    assert lines[-1].startswith("End: ")


def test_main_with_smoke_ends_normally_when_every_check_passes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(finetune, "load_config", lambda: tmp_config(tmp_path))
    monkeypatch.setattr(finetune, "finetune",
                        lambda config, name, experiment, smoke: fake_row(experiment))
    monkeypatch.setattr(finetune, "smoke_checks",
                        lambda config, name, experiment: ["pass: one", "pass: two"])

    finetune.main(["--model", NAME, "--experiment", "H", "--smoke"])

    assert capsys.readouterr().out.splitlines()[-3:-1] == ["pass: one", "pass: two"]


def test_main_ends_with_one_line_on_an_error(tmp_path, monkeypatch):
    def refuse(config, name, experiment, smoke):
        raise ValueError("The adapter folder exists.")

    monkeypatch.setattr(finetune, "load_config", lambda: tmp_config(tmp_path))
    monkeypatch.setattr(finetune, "finetune", refuse)

    with pytest.raises(SystemExit, match="The adapter folder exists."):
        finetune.main(["--model", NAME, "--experiment", "H"])


def test_main_refuses_an_experiment_outside_h_and_q():
    with pytest.raises(SystemExit):
        finetune.main(["--model", NAME, "--experiment", "D"])
