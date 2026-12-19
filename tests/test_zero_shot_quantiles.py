"""Tests for the zero-shot quantiles command.

A stub stands in for the loaded Chronos-2 pipeline, so the tests use no network, no torch
and no file under data/. Every file lives in a temporary folder. Prices are running numbers
in EUR/MWh with a UTC index. Delivery days are in market time.
"""

import inspect
import json
import re
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from epf.config import REPO_ROOT, load_config
from epf.data.market_time import hourly_index, quarter_hour_index
from epf.data.validate import HOURLY, QUARTER_HOUR, table_path
from epf.evaluation import backtest, quantiles, zero_shot_quantiles
from epf.evaluation.zero_shot_quantiles import (
    FAMILIES,
    SUFFIX,
    ZeroShotQuantileModel,
    median_matches,
    run,
    zero_shot_quantile_model,
)
from epf.models.chronos2 import Chronos2Model
from epf.models.chronos2_cov import Chronos2CovModel

MARKET_TZ = "Europe/Berlin"
LEVELS = [0.05, 0.25, 0.5, 0.75, 0.95]
SOURCE = {"model_id": "amazon/chronos-2", "revision": "abc123", "device": "cpu"}
ENTRY = {"family": "chronos2", "context_days": 7}
COV_ENTRY = {"family": "chronos2_cov", "context_days": 7, "groups": ["calendar", "load_forecast"]}
SMALL = {"family": "lgbm", "groups": ["price", "calendar"], "history_days": 12,
         "objective": "regression", "trees": 10, "params": {}}
NAME = "chronos2_7"
CHECK = "the 0.5 level equals the saved point forecast"
ROW_COLUMNS = [
    "run_started_utc", "model", "model_params", "split", "hardware", "seed", "refit_every_days",
    "history_days", "data_start", "data_end", "validation_start", "test_start", "experiment",
    "zone", "group", "first_day", "last_day", "days", "mtus", "pinball_0.05", "pinball_0.25",
    "pinball_0.5", "pinball_0.75", "pinball_0.95", "mean_pinball", "coverage_50", "width_50",
    "coverage_90", "width_90", "crossing_share", "wall_seconds", "peak_memory_mb",
]
FORECAST_COLUMNS = ["quantile_0.05", "quantile_0.25", "quantile_0.5", "quantile_0.75",
                    "quantile_0.95", "actual"]


class StubPipeline:
    """Stands in for the loaded Chronos2Pipeline.

    Level l of step k is the last context value plus k plus OFFSETS[l], so the 0.5 level is
    the forecast that predict gives.
    """

    model_context_length = 8192
    offsets = {0.05: -4.5, 0.25: -2.5, 0.5: 0.0, 0.75: 2.5, 0.95: 4.5}

    def predict_quantiles(self, inputs, prediction_length, quantile_levels, context_length):
        median = inputs[0][-1] + np.arange(1, prediction_length + 1, dtype=np.float32)
        shifts = np.array([self.offsets[level] for level in quantile_levels], dtype=np.float32)
        return [median[None, :, None] + shifts[None, None, :]], [median[None, :]]


class CrossingPipeline(StubPipeline):
    """A stub whose 0.05 level stands 1 above its median."""

    offsets = {**StubPipeline.offsets, 0.05: 1.0}


def project_config(tmp_path: Path) -> dict:
    """A config with 5 validation days, a Chronos-2 entry, a covariate entry and lgbm_small."""
    return {
        "seed": 42,
        "market": {"timezone": MARKET_TZ},
        "paths": {"processed": str(tmp_path / "processed"), "results": str(tmp_path / "results"),
                  "forecasts": str(tmp_path / "forecasts")},
        "data": {"start": "2026-10-05", "end": "2026-11-03"},
        "splits": {"validation_days": 5, "test_days": 10,
                   "validation_start": "2026-10-20", "test_start": "2026-10-25"},
        "backtest": {"refit_every_days": 7, "history_days": None, "lightgbm_model": "lgbm_small",
                     "quantile_levels": list(LEVELS), "test_models": ["naive"],
                     "new_test_models": [], "price_column": "price",
                     "day_ahead_columns": ["load_forecast"], "delayed_columns": ["actual_load"],
                     "weather_run_column": "run"},
        "open_meteo": {"variables": ["temperature_2m", "shortwave_radiation"],
                       "run_hour_utc": 0},
        # The tables of this file have the load forecast as their only day-ahead column, so
        # the forecast groups hold that column only.
        "features": {"groups": ["price", "calendar", "load_forecast", "actual_load", "weather"],
                     "price_lag_days": [1, 2, 7],
                     "price_day_stats": ["mean", "min", "max", "last"],
                     "forecasts": {"load_forecast": ["load_forecast"]},
                     "forecast_lag_days": [1, 7], "actual_load_lag_days": [2],
                     "weather_hour_before": ["shortwave_radiation"]},
        "models": {"naive": {"lag_days": 7}, NAME: ENTRY, "cov_7": COV_ENTRY,
                   "lgbm_small": SMALL},
        "foundation_models": {"chronos2": SOURCE},
        "zones": [{"key": "B", "holiday_country": "PL", "group": "extra"},
                  {"key": "A", "holiday_country": "DE", "group": "core"}],
    }


def save_tables(config: dict) -> None:
    """Write the hourly and the 15-minute table of zones A and B. The price is 0, 1, 2, ..."""
    end = str(date.fromisoformat(config["data"]["end"]) + timedelta(days=1))
    for name, make_index in ((HOURLY, hourly_index), (QUARTER_HOUR, quarter_hour_index)):
        index = make_index(pd.Timestamp(config["data"]["start"], tz=MARKET_TZ),
                           pd.Timestamp(end, tz=MARKET_TZ))
        numbers = np.arange(len(index), dtype=float)
        table = pd.DataFrame({"price": numbers, "load_forecast": numbers + 0.1,
                              "actual_load": numbers + 0.3}, index=index)
        for zone_key in "AB":
            path = table_path(Path(config["paths"]["processed"]), name, zone_key)
            path.parent.mkdir(parents=True, exist_ok=True)
            table.to_parquet(path)


def stub_entry_model(name: str = NAME, pipeline: StubPipeline | None = None) -> Chronos2Model:
    """The Chronos-2 model of the entry, with a stub in place of the weights."""
    pipeline = StubPipeline() if pipeline is None else pipeline
    return Chronos2Model(name, ENTRY, SOURCE, 42, load=lambda source, seed: pipeline)


def stub_model(pipeline: StubPipeline | None = None) -> ZeroShotQuantileModel:
    """The quantile model of the entry, with a stub in place of the weights."""
    return ZeroShotQuantileModel(stub_entry_model(pipeline=pipeline), tuple(LEVELS))


def save_points(config: dict, monkeypatch, split: str = "validation") -> None:
    """Score the entry with the stub through the real backtest, which saves the point files."""
    monkeypatch.setattr(backtest, "build_model", lambda config, name: stub_entry_model(name))
    backtest.run(config, NAME, split)


def use_stub(monkeypatch, model: ZeroShotQuantileModel) -> None:
    """Let the command build this model."""
    monkeypatch.setattr(zero_shot_quantiles, "zero_shot_quantile_model",
                        lambda config, name: model)


def saved(config: dict, name: str) -> pd.DataFrame:
    """Read one results file of the temporary project."""
    return pd.read_csv(Path(config["paths"]["results"]) / name)


def forecasts_file(config: dict, model: str, experiment: str, zone_key: str,
                   split: str = "validation") -> Path:
    """The forecasts file of one model, experiment, split and zone."""
    return Path(config["paths"]["forecasts"]) / model / experiment / split / f"{zone_key}.parquet"


# The model of the command.

def test_the_quantile_model_of_each_family_wraps_its_entry_with_the_levels_of_the_config(
        tmp_path):
    config = project_config(tmp_path)

    plain = zero_shot_quantile_model(config, NAME)
    covariates = zero_shot_quantile_model(config, "cov_7")

    assert FAMILIES == ("chronos2", "chronos2_cov") and SUFFIX == "_quantiles"
    assert isinstance(plain.model, Chronos2Model)
    assert isinstance(covariates.model, Chronos2CovModel)
    assert (plain.name, covariates.name) == ("chronos2_7_quantiles", "cov_7_quantiles")
    assert plain.levels == tuple(LEVELS)
    assert plain.params == {**ENTRY, **SOURCE, "quantile_levels": LEVELS}
    assert covariates.params == {**COV_ENTRY, **SOURCE, "quantile_levels": LEVELS}
    assert plain.seed == 42
    assert plain.model.pipeline is None          # building loads no weights


@pytest.mark.parametrize("name, levels, message", [
    ("chronos2_gone", LEVELS, "Unknown model 'chronos2_gone'"),
    ("naive", LEVELS, "'naive' is not of the family chronos2 or chronos2_cov"),
    ("lgbm_small", LEVELS, "'lgbm_small' is not of the family chronos2 or chronos2_cov"),
    (NAME, [0.1, 0.5, 0.95], "Quantile levels.*mirror"),
])
def test_a_name_a_family_or_levels_that_the_command_cannot_run_are_refused(name, levels, message,
                                                                           tmp_path):
    config = project_config(tmp_path)
    config["backtest"]["quantile_levels"] = levels

    with pytest.raises(ValueError, match=message):
        zero_shot_quantile_model(config, name)


def test_a_config_without_the_quantile_levels_is_refused(tmp_path):
    config = project_config(tmp_path)
    del config["backtest"]["quantile_levels"]

    with pytest.raises(ValueError, match="backtest.quantile_levels"):
        zero_shot_quantile_model(config, NAME)


def test_the_median_matches_only_an_equal_point_forecast_on_the_same_hours():
    index = pd.date_range("2026-07-01", periods=3, freq="1h", tz="UTC")
    frame = pd.DataFrame({0.05: [0.0] * 3, 0.5: [1.0, 2.0, 3.0], 0.95: [9.0] * 3}, index=index)
    point = pd.Series([1.0, 2.0, 3.0], index=index)

    assert median_matches(frame, point)
    # The pipeline answers in float32 and the saved point file holds float64.
    assert median_matches(frame.astype("float32"), point)
    assert not median_matches(frame, point + [0.0, 0.0, 1e-6])
    assert not median_matches(frame, point.shift(freq="1h"))
    assert not median_matches(frame, pd.Series([1.0, 2.0, np.nan], index=index))


# The command.

def test_run_writes_one_row_per_zone_and_experiment_and_saves_the_sorted_quantiles(
        tmp_path, monkeypatch):
    config = project_config(tmp_path)
    save_tables(config)
    save_points(config, monkeypatch)
    use_stub(monkeypatch, stub_model())

    run(config, NAME, "validation")

    core = saved(config, "quantile_core.csv")
    assert list(core.columns) == ROW_COLUMNS
    assert core["model"].tolist() == ["chronos2_7_quantiles"] * 2
    assert core["zone"].tolist() == ["A", "A"]
    assert core["experiment"].tolist() == ["H", "Q"]
    assert [json.loads(text) for text in core["model_params"]] == [
        {**ENTRY, **SOURCE, "quantile_levels": LEVELS}] * 2
    assert core["history_days"].tolist() == ["all", "all"]
    assert core["mtus"].tolist() == [120, 480]
    assert core["crossing_share"].tolist() == [0.0, 0.0]
    assert saved(config, "quantile_extra.csv")["zone"].tolist() == ["B", "B"]
    frame = pd.read_parquet(forecasts_file(config, "chronos2_7_quantiles", "H", "A"))
    point = pd.read_parquet(forecasts_file(config, NAME, "H", "A"))
    assert list(frame.columns) == FORECAST_COLUMNS
    assert frame.index.equals(point.index)
    assert frame["quantile_0.5"].tolist() == point["forecast"].tolist()
    assert frame["actual"].tolist() == point["actual"].tolist()


def test_the_median_is_checked_before_the_sort(tmp_path, monkeypatch, capsys):
    config = project_config(tmp_path)
    save_tables(config)
    save_points(config, monkeypatch)
    use_stub(monkeypatch, stub_model(CrossingPipeline()))

    run(config, NAME, "validation", ["H"])

    assert capsys.readouterr().out.count(f"pass: {CHECK}") == 2
    row = saved(config, "quantile_core.csv").iloc[0]
    frame = pd.read_parquet(forecasts_file(config, "chronos2_7_quantiles", "H", "A"))
    point = pd.read_parquet(forecasts_file(config, NAME, "H", "A"))
    assert row["crossing_share"] == 1.0
    # After the sort the 0.05 value, the median plus 1, stands in the 0.5 place.
    assert (frame["quantile_0.5"] - point["forecast"]).tolist() == [1.0] * 120


def test_a_point_forecast_that_differs_fails_the_check_and_nothing_is_written(
        tmp_path, monkeypatch, capsys):
    config = project_config(tmp_path)
    save_tables(config)
    save_points(config, monkeypatch)
    path = forecasts_file(config, NAME, "H", "A")
    point = pd.read_parquet(path)
    point.iloc[5, 0] += 0.001                    # column 0 is forecast
    point.to_parquet(path)
    use_stub(monkeypatch, stub_model())

    with pytest.raises(SystemExit, match=f"A H: failed checks: .*{CHECK}"):
        run(config, NAME, "validation")

    assert f"FAIL: {CHECK}" in capsys.readouterr().out
    assert not (Path(config["paths"]["results"]) / "quantile_core.csv").exists()
    assert not (Path(config["paths"]["forecasts"]) / "chronos2_7_quantiles").exists()


def test_a_missing_point_file_ends_the_command_with_one_line_before_the_weights_load(
        tmp_path, monkeypatch):
    config = project_config(tmp_path)
    save_tables(config)
    model = stub_model()
    use_stub(monkeypatch, model)

    with pytest.raises(SystemExit) as ended:
        run(config, NAME, "validation")

    message = str(ended.value.code)
    assert message.startswith("No saved point forecast of 'chronos2_7' on the validation days")
    assert "\n" not in message
    assert model.model.pipeline is None
    assert not Path(config["paths"]["results"]).exists()


def test_the_test_days_are_refused_to_a_results_name_in_no_test_list(tmp_path, monkeypatch):
    config = project_config(tmp_path)
    config["backtest"]["new_test_models"] = [NAME]   # the point name does not open the quantiles
    save_tables(config)
    use_stub(monkeypatch, stub_model())

    with pytest.raises(SystemExit) as refused:
        run(config, NAME, "test")

    message = str(refused.value.code)
    assert "chronos2_7_quantiles" in message and "new_test_models" in message
    assert not Path(config["paths"]["results"]).exists()


def test_a_results_name_in_new_test_models_passes_the_guard(tmp_path, monkeypatch):
    config = project_config(tmp_path)
    config["backtest"]["new_test_models"] = ["chronos2_7_quantiles"]
    save_tables(config)
    use_stub(monkeypatch, stub_model())

    with pytest.raises(SystemExit, match="No saved point forecast of 'chronos2_7' on the test"):
        run(config, NAME, "test")


def test_each_zone_gets_the_history_of_its_own_entry(tmp_path, monkeypatch):
    config = project_config(tmp_path)
    save_tables(config)
    save_points(config, monkeypatch)
    use_stub(monkeypatch, stub_model())
    original, seen = quantiles.quantile_zone, []

    def spy(*arguments, **keywords):
        bound = inspect.signature(original).bind(*arguments, **keywords)
        seen.append(bound.arguments["history_days"])
        return original(*arguments, **keywords)

    monkeypatch.setattr(quantiles, "quantile_zone", spy)

    run(config, NAME, "validation", ["H"])

    # The entry has no history_days, so it gets backtest.history_days. lgbm_small has 12.
    assert seen == [None, None]


# The command line.

def test_the_command_reads_the_model_the_split_and_the_experiment(tmp_path, monkeypatch):
    config = project_config(tmp_path)
    save_tables(config)
    save_points(config, monkeypatch)
    use_stub(monkeypatch, stub_model())
    monkeypatch.setattr(zero_shot_quantiles, "load_config", lambda: config)
    monkeypatch.setattr("sys.argv", ["zero_shot_quantiles", "--model", NAME,
                                     "--split", "validation", "--experiment", "Q"])

    zero_shot_quantiles.main()

    assert saved(config, "quantile_core.csv")["experiment"].tolist() == ["Q"]


@pytest.mark.parametrize("arguments", [
    [], ["--model", NAME], ["--split", "validation"],
    ["--model", NAME, "--split", "train"],
])
def test_the_command_refuses_a_missing_or_unknown_argument(arguments, tmp_path, monkeypatch):
    monkeypatch.setattr(zero_shot_quantiles, "load_config", lambda: project_config(tmp_path))
    monkeypatch.setattr("sys.argv", ["zero_shot_quantiles", *arguments])

    with pytest.raises(SystemExit) as error:
        zero_shot_quantiles.main()

    assert error.value.code == 2


# The code.

def test_the_zero_shot_quantile_code_names_no_zone():
    config = load_config()
    names = [str(zone[key]) for zone in config["zones"] for key in ("key", "energy_charts")]
    names += [zone["weather_point"]["place"] for zone in config["zones"]]

    text = (REPO_ROOT / "src" / "epf" / "evaluation" / "zero_shot_quantiles.py").read_text(
        encoding="utf-8")

    found = [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)]
    assert found == []
