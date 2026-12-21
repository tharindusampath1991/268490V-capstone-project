"""Tests for the fine-tuned Chronos-2 wrapper, run through the backtest loop.

A fake loader hands back a stub pipeline and keeps the folder it was asked
for, so these tests use no network, no model download and no torch. Each
price table is a running number per market time unit, starting at 0, so a
context value names the position of its price. One test loads the fine-tuned
weights of experiment H. It skips itself when the folder of those weights is
missing or when the Hugging Face cache has no copy of the pinned Chronos-2
revision. The adapters are committed (DECISIONS entry 147), so in a clone the
second reason is the one that can skip it.
"""

import re
import sys
import types
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from huggingface_hub import constants as hub_constants

import epf.models.chronos2_ft as chronos2_ft
from epf.config import REPO_ROOT, load_config
from epf.data.market_time import hourly_index, quarter_hour_index
from epf.evaluation.backtest import build_model, run_days
from epf.evaluation.cutoff import Columns, DayInputs, cut_columns, day_inputs

# pytest puts the folder tests/ on sys.path, so the helper of the real-weights test of
# test_chronos2_cov.py is imported here and not copied.
from test_chronos2_cov import pinned_weights_cached

MARKET_TZ = "Europe/Berlin"
COLUMNS = Columns(price="price", day_ahead=("load_forecast",), delayed=("actual_load",))
SOURCE = {"model_id": "amazon/chronos-2", "revision": "abc123", "device": "cpu"}
NAME = "chronos2_ft_84"
ENTRY = {"family": "chronos2_ft", "context_days": 84, "steps": 200,
         "batch_size": {"H": 256, "Q": 32}, "learning_rate": 1.0e-5, "lora_rank": 8,
         "lora_alpha": 16}


class StubPipeline:
    """Stands in for a loaded Chronos2Pipeline and keeps every call.

    The 0.5 quantile of step k is the last context value plus k, counted from 1.
    """

    model_context_length = 8192

    def __init__(self, experiment: str):
        self.experiment = experiment
        self.calls: list[dict] = []

    def predict_quantiles(self, inputs, prediction_length, quantile_levels, context_length):
        self.calls.append({"inputs": inputs, "prediction_length": prediction_length,
                           "quantile_levels": quantile_levels, "context_length": context_length})
        median = inputs[0][-1] + np.arange(1, prediction_length + 1, dtype=np.float32)
        levels = np.array(quantile_levels, dtype=np.float32)
        return [median[None, :, None] + 10 * (levels[None, None, :] - 0.5)], [median[None, :]]


class Loader:
    """Stands in for load_finetuned. It keeps its calls and gives one stub per folder."""

    def __init__(self):
        self.calls: list[tuple[dict, Path, int]] = []
        self.pipelines: dict[Path, StubPipeline] = {}

    def __call__(self, source: dict, folder: Path, seed: int) -> StubPipeline:
        self.calls.append((source, folder, seed))
        self.pipelines[folder] = StubPipeline(folder.parent.name)
        return self.pipelines[folder]


def market_time(day: str | date) -> pd.Timestamp:
    """00:00 in market time on a day."""
    return pd.Timestamp(day, tz=MARKET_TZ)


def day_after(day: str, days: int = 1) -> date:
    """The calendar day some days after a day. A negative number goes back."""
    return date.fromisoformat(day) + timedelta(days=days)


def running_table(first_day: str, end_day: str, make_index=hourly_index) -> pd.DataFrame:
    """A table from first_day up to the start of end_day. The price is 0, 1, 2, ..."""
    index = make_index(market_time(first_day), market_time(end_day))
    numbers = pd.Series(range(len(index)), index=index, dtype=float)
    return pd.DataFrame({"price": numbers, "load_forecast": numbers + 0.1,
                         "actual_load": numbers + 0.3})


def adapter_root(tmp_path: Path, experiments: tuple[str, ...] = ("H", "Q")) -> Path:
    """A folder of fine-tuned weights that holds an empty adapter folder per experiment."""
    for experiment in experiments:
        chronos2_ft.adapter_folder(tmp_path, NAME, experiment).mkdir(parents=True)
    return tmp_path


def model_and_loader(root: Path) -> tuple[chronos2_ft.Chronos2FtModel, Loader]:
    """A model whose loader hands back stub pipelines."""
    loader = Loader()
    return chronos2_ft.Chronos2FtModel(NAME, ENTRY, SOURCE, root, 42, load=loader), loader


def one_day(table: pd.DataFrame, day: str, make_index=hourly_index) -> DayInputs:
    """The inputs of one delivery day, cut as the backtest cuts them."""
    day_start, day_end = market_time(day), market_time(day_after(day))
    return day_inputs(table, day_start, day_end, make_index(day_start, day_end), COLUMNS)


@pytest.mark.parametrize("entry, source, message", [
    ({key: value for key, value in ENTRY.items() if key != "steps"}, SOURCE, "'steps' is missing"),
    ({**ENTRY, "history_days": 826}, SOURCE, "'history_days' is unknown"),
    ({**ENTRY, "family": "chronos2"}, SOURCE, "family is 'chronos2'"),
    ({**ENTRY, "context_days": 0}, SOURCE, "context_days"),
    ({**ENTRY, "context_days": True}, SOURCE, "context_days"),
    ({**ENTRY, "batch_size": 256}, SOURCE, "batch_size"),
    ({**ENTRY, "batch_size": {"H": 256}}, SOURCE, "batch_size"),
    ({**ENTRY, "batch_size": {"H": 256, "Q": 32, "D": 8}}, SOURCE, "batch_size"),
    ({**ENTRY, "batch_size": {"H": 256, "Q": 0}}, SOURCE, "batch_size"),
    ({**ENTRY, "steps": 0}, SOURCE, "steps"),
    ({**ENTRY, "steps": 2.5}, SOURCE, "steps"),
    ({**ENTRY, "learning_rate": 0.0}, SOURCE, "learning_rate"),
    ({**ENTRY, "learning_rate": "1e-5"}, SOURCE, "learning_rate"),
    ({**ENTRY, "lora_rank": -8}, SOURCE, "lora_rank"),
    ({**ENTRY, "lora_alpha": 0}, SOURCE, "lora_alpha"),
    (ENTRY, {"model_id": "amazon/chronos-2", "device": "cpu"},
     "'revision' of foundation_models.chronos2 is missing"),
    (ENTRY, {**SOURCE, "max_horizon": 128},
     "'max_horizon' of foundation_models.chronos2 is unknown"),
])
def test_a_wrong_entry_or_model_section_is_refused(entry, source, message):
    with pytest.raises(ValueError, match=message):
        chronos2_ft.check_ft_entry(entry, source)


def test_every_problem_of_an_entry_is_named_in_one_line():
    entry = {**ENTRY, "family": "chronos2", "context_days": 0, "steps": 0, "lora_rank": 0,
             "lora_alpha": -1, "learning_rate": -1.0, "batch_size": {"H": 1}, "extra": 1}

    with pytest.raises(ValueError) as refused:
        chronos2_ft.check_ft_entry(entry, SOURCE)

    message = str(refused.value)
    assert message.startswith("Entry of the family 'chronos2_ft': ")
    for part in ("family is 'chronos2'", "context_days", "steps", "batch_size", "learning_rate",
                 "lora_rank", "lora_alpha", "'extra' is unknown"):
        assert part in message, part
    assert "\n" not in message


def test_the_entry_of_the_config_and_its_section_pass():
    chronos2_ft.check_ft_entry(ENTRY, SOURCE)


@pytest.mark.parametrize("make_index, day, experiment", [
    (hourly_index, "2026-07-01", "H"), (hourly_index, "2026-03-29", "H"),
    (hourly_index, "2026-10-25", "H"), (quarter_hour_index, "2026-07-01", "Q"),
    (quarter_hour_index, "2026-03-29", "Q"), (quarter_hour_index, "2026-10-25", "Q")])
def test_the_experiment_follows_from_the_market_time_units_of_the_day(make_index, day,
                                                                      experiment):
    index = make_index(market_time(day), market_time(day_after(day)))

    assert chronos2_ft.experiment_of(index) == experiment


def test_a_day_of_30_minute_units_has_no_experiment():
    index = pd.date_range("2026-06-30 22:00", "2026-07-01 21:30", freq="30min", tz="UTC")

    with pytest.raises(ValueError, match="48"):
        chronos2_ft.experiment_of(index)


def test_the_adapter_folder_is_under_the_model_and_the_experiment(tmp_path):
    assert chronos2_ft.adapter_folder(tmp_path, NAME, "Q") == (
        tmp_path / NAME / "Q" / "finetuned-ckpt")


def test_building_the_model_loads_nothing_and_the_params_name_both_adapters(tmp_path):
    model, loader = model_and_loader(tmp_path)

    assert loader.calls == []
    assert model.name == NAME
    assert model.seed == 42
    assert model.params == {**ENTRY, **SOURCE,
                            "adapters": {"H": f"{NAME}/H", "Q": f"{NAME}/Q"}}


def test_each_experiment_loads_its_own_weights_once(tmp_path):
    root = adapter_root(tmp_path)
    model, loader = model_and_loader(root)
    hourly = running_table("2026-03-01", "2026-07-05")
    quarter = running_table("2026-03-01", "2026-07-05", quarter_hour_index)

    model.fit(one_day(hourly, "2026-07-01"))
    first_h = model.pipeline
    model.fit(one_day(quarter, "2026-07-02", quarter_hour_index))
    first_q = model.pipeline
    model.fit(one_day(hourly, "2026-07-03"))

    h_folder = root / NAME / "H" / "finetuned-ckpt"
    q_folder = root / NAME / "Q" / "finetuned-ckpt"
    assert loader.calls == [(SOURCE, h_folder, 42), (SOURCE, q_folder, 42)]
    assert first_h.experiment == "H" and first_q.experiment == "Q"
    assert model.pipeline is first_h


def test_a_missing_adapter_folder_is_refused_with_the_folder_and_the_command(tmp_path):
    root = adapter_root(tmp_path, ("H",))
    model, loader = model_and_loader(root)
    quarter = running_table("2026-03-01", "2026-07-05", quarter_hour_index)

    with pytest.raises(ValueError) as refused:
        model.fit(one_day(quarter, "2026-07-01", quarter_hour_index))

    message = str(refused.value)
    assert str(root / NAME / "Q" / "finetuned-ckpt") in message
    assert "python -m epf.models.finetune" in message
    assert loader.calls == []
    assert model.pipeline is None


@pytest.mark.parametrize("make_index, day, per_day, units", [
    (hourly_index, "2026-07-01", 24, 24), (hourly_index, "2026-03-29", 24, 23),
    (quarter_hour_index, "2026-07-01", 96, 96)])
def test_the_forecast_is_the_median_on_the_day_from_the_last_84_days_of_prices(
        tmp_path, make_index, day, per_day, units):
    model, loader = model_and_loader(adapter_root(tmp_path))
    table = running_table(str(day_after(day, -100)), str(day_after(day, 2)), make_index)
    days = [(market_time(day), market_time(day_after(day)))]

    scored, _ = run_days(table, days, make_index, model, COLUMNS, refit_every_days=7)

    call = model.pipeline.calls[0]
    before = int((table.index < market_time(day)).sum())
    assert call["inputs"][0].tolist() == list(range(before - 84 * per_day, before))
    assert call["context_length"] == 84 * per_day
    assert call["prediction_length"] == units
    assert call["quantile_levels"] == [0.5]
    assert scored["forecast"].index.equals(make_index(market_time(day),
                                                      market_time(day_after(day))))
    assert scored["forecast"].tolist() == list(range(before, before + units))


# 2026-10-25 has 25 hours, and 2026-10-26 is the day after it.
@pytest.mark.parametrize("make_index", [hourly_index, quarter_hour_index])
@pytest.mark.parametrize("day", ["2026-10-24", "2026-10-25", "2026-10-26"])
def test_changing_every_price_from_the_delivery_day_on_leaves_the_context_unchanged(
        tmp_path, make_index, day):
    root = adapter_root(tmp_path)
    table = running_table("2026-07-01", "2026-11-01", make_index)
    changed = table.copy()
    changed.loc[changed.index >= market_time(day), "price"] += 1000
    days = [(market_time(day), market_time(day_after(day)))]
    contexts = []
    for frame in (table, changed):
        model, _ = model_and_loader(root)
        run_days(frame, days, make_index, model, COLUMNS, refit_every_days=7)
        contexts.append(model.pipeline.calls[0]["inputs"][0])

    np.testing.assert_array_equal(contexts[0], contexts[1])
    assert contexts[0].max() < int((table.index < market_time(day)).sum())


def test_the_wrapper_code_names_no_zone():
    config = load_config()
    names = [str(zone[key]) for zone in config["zones"] for key in ("key", "energy_charts")]
    names += [zone["weather_point"]["place"] for zone in config["zones"]]

    text = (REPO_ROOT / "src" / "epf" / "models" / "chronos2_ft.py").read_text(encoding="utf-8")

    assert [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)] == []


def project_config() -> dict:
    """The parts of a config that build_model reads for a fine-tuned Chronos-2 entry."""
    return {"seed": 42, "paths": {"finetuned": "data/finetuned"},
            "models": {"naive": {"lag_days": 7}, NAME: ENTRY},
            "foundation_models": {"chronos2": SOURCE}}


def test_the_backtest_builds_the_family_from_its_entry_the_section_and_the_paths_key():
    model = build_model(project_config(), NAME)

    assert isinstance(model, chronos2_ft.Chronos2FtModel)
    assert model.name == NAME
    assert model.root == REPO_ROOT / "data" / "finetuned"
    assert model.source == SOURCE
    assert model.seed == 42


def test_the_backtest_refuses_the_family_in_a_config_without_the_chronos2_section():
    config = project_config()
    del config["foundation_models"]

    with pytest.raises(ValueError, match="foundation_models.chronos2"):
        build_model(config, NAME)


def fake_module(name: str, **members) -> types.ModuleType:
    """A module that holds only the named members, to stand in for a library in sys.modules."""
    module = types.ModuleType(name)
    for key, value in members.items():
        setattr(module, key, value)
    return module


def test_the_loader_merges_the_adapter_into_the_base_model_at_the_pinned_revision(
        monkeypatch, tmp_path):
    calls = []
    base, merged = object(), object()

    class Network:
        """Stands in for chronos.chronos2.model.Chronos2Model."""

        @staticmethod
        def from_pretrained(model_id, **options):
            calls.append(("base", model_id, options))
            return base

    class Adapted:
        """Stands in for the PeftModel that holds the adapter."""

        def merge_and_unload(self):
            calls.append(("merge",))
            return merged

    class PeftModel:
        """Stands in for peft.PeftModel."""

        @staticmethod
        def from_pretrained(model, folder, **options):
            calls.append(("adapter", model, folder, options))
            return Adapted()

    class Pipeline:
        """Stands in for chronos.chronos2.Chronos2Pipeline."""

        def __init__(self, model):
            calls.append(("pipeline", model))
            self.model = model

    fakes = [fake_module("torch", manual_seed=lambda seed: calls.append(("seed", seed))),
             fake_module("chronos.chronos2", Chronos2Pipeline=Pipeline),
             fake_module("chronos.chronos2.model", Chronos2Model=Network),
             fake_module("peft", PeftModel=PeftModel)]
    for module in fakes:
        monkeypatch.setitem(sys.modules, module.__name__, module)

    pipeline = chronos2_ft.load_finetuned(SOURCE, tmp_path, 42)

    assert calls == [("seed", 42),
                     ("base", "amazon/chronos-2", {"revision": "abc123", "device_map": "cpu"}),
                     ("adapter", base, str(tmp_path), {"strict_adapter_check": "error"}),
                     ("merge",),
                     ("pipeline", merged)]
    assert isinstance(pipeline, Pipeline)
    assert pipeline.model is merged


def real_adapter_folder() -> Path:
    """The folder of the fine-tuned weights of experiment H of the config entry."""
    root = REPO_ROOT / load_config()["paths"]["finetuned"]
    return chronos2_ft.adapter_folder(root, NAME, "H")


@pytest.mark.skipif(not real_adapter_folder().is_dir(),
                    reason="the fine-tuned weights of experiment H are not there")
@pytest.mark.skipif(not pinned_weights_cached(),
                    reason="the Hugging Face cache has no copy of the pinned Chronos-2 revision")
def test_real_fine_tuned_weights_give_a_finite_forecast_of_one_day(monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setattr(hub_constants, "HF_HUB_OFFLINE", True)
    config = load_config()
    model = build_model(config, NAME)
    index = hourly_index(market_time("2026-03-01"), market_time("2026-06-23"))
    rng = np.random.default_rng(0)
    daily = np.sin(2 * np.pi * np.arange(len(index)) / 24)
    table = pd.DataFrame({"price": 80 + 30 * daily + rng.normal(0, 5, len(index))}, index=index)
    inputs = day_inputs(table, market_time("2026-06-22"), market_time("2026-06-23"),
                        hourly_index(market_time("2026-06-22"), market_time("2026-06-23")),
                        cut_columns(config))

    model.fit(inputs)
    forecast = model.predict(inputs)

    assert len(forecast) == 24
    assert np.isfinite(forecast.to_numpy()).all()
