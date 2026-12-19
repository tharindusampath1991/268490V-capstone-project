"""Tests for the conformal widening of the LightGBM intervals.

They use hand values, small synthetic forecast files and a fake backtest_core.csv in a
temporary folder. No network and no file under data/. One test reads the first 15 lines of
the committed reports/results/quantile_core.csv. Prices are in EUR/MWh with a UTC index.
"""

import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from epf.config import REPO_ROOT, load_config
from epf.data.splits import split_range
from epf.evaluation import results, widening
from epf.evaluation.backtest import EXPERIMENTS
from epf.evaluation.quantiles import scored_frame
from epf.evaluation.widening import (
    WIDENING_FILE,
    conformal_rank,
    conformal_scores,
    run,
    validation_naive_mae,
    widened,
    widening_number,
)

MARKET_TZ = "Europe/Berlin"
LEVELS = [0.05, 0.25, 0.5, 0.75, 0.95]


def hours(count: int) -> pd.DatetimeIndex:
    """The first hours of 2026-07-01 in UTC."""
    return pd.date_range("2026-07-01", periods=count, freq="1h", tz="UTC")


def test_the_score_is_the_distance_outside_the_interval_in_naive_maes():
    actual = pd.Series([25.0, 5.0, 15.0], index=hours(3))
    low, high = pd.Series(10.0, index=hours(3)), pd.Series(20.0, index=hours(3))

    scores = conformal_scores(actual, low, high, naive_mae=5.0)

    # Above by 5, below by 5, inside by 5 on both sides.
    assert scores.tolist() == [1.0, 1.0, -1.0]
    with pytest.raises(ValueError, match="naive MAE"):
        conformal_scores(actual, low, high, naive_mae=0.0)


@pytest.mark.parametrize("n, percent, k", [(4, 50, 3), (9, 90, 9), (1, 50, 1)])
def test_the_rank_is_the_ceiling_of_n_plus_one_times_the_share(n, percent, k):
    assert conformal_rank(n, percent) == k


def test_a_rank_above_the_number_of_scores_is_refused():
    # ceil(2 x 0.9) = 2, and one score has no second smallest.
    with pytest.raises(ValueError, match="rank 2 is above 1"):
        conformal_rank(1, 90)


def test_the_widening_number_is_the_kth_smallest_score():
    # n = 4 and 50%: k = ceil(5 x 0.5) = 3. Sorted: -1, 0.5, 2, 3.
    assert widening_number(np.array([3.0, -1.0, 2.0, 0.5]), 50) == 2.0
    with pytest.raises(ValueError, match="empty"):
        widening_number(np.array([3.0, np.nan, 2.0, 0.5]), 50)


def test_widened_moves_each_interval_out_by_its_own_widening():
    ordered = pd.DataFrame([[10.0, 20.0, 30.0, 40.0, 50.0]], index=hours(1), columns=LEVELS)

    out = widened(ordered, {50: 2.0, 90: 5.0})

    assert out.iloc[0].tolist() == [5.0, 18.0, 30.0, 42.0, 55.0]
    assert list(out.columns) == LEVELS and out.index.equals(ordered.index)
    assert ordered.iloc[0].tolist() == [10.0, 20.0, 30.0, 40.0, 50.0]   # the input stays
    # A negative widening narrows its interval.
    assert widened(ordered, {50: -3.0, 90: 1.0}).iloc[0].tolist() == [9.0, 23.0, 30.0, 37.0,
                                                                      51.0]


# The command. A small project in a temporary folder: the core zones A and B, 5 validation
# days and 10 test days, of which 2026-10-25 has 25 hours. The source files are sorted
# LightGBM quantile forecasts, written as quantiles.run_group writes them.

SMALL = {"family": "lgbm", "groups": ["price", "calendar", "load_forecast", "weather"],
         "history_days": 12, "objective": "regression", "trees": 10,
         "params": {"learning_rate": 0.3, "min_data_in_leaf": 5}}
SOURCE_NAME = "lgbm_small_quantiles"
WIDENED = "lgbm_small_quantiles_widened"
ROW_COLUMNS = [
    "run_started_utc", "model", "model_params", "split", "hardware", "seed", "refit_every_days",
    "history_days", "data_start", "data_end", "validation_start", "test_start", "experiment",
    "zone", "group", "first_day", "last_day", "days", "mtus", "pinball_0.05", "pinball_0.25",
    "pinball_0.5", "pinball_0.75", "pinball_0.95", "mean_pinball", "coverage_50", "width_50",
    "coverage_90", "width_90", "crossing_share", "wall_seconds", "peak_memory_mb",
]
WIDENING_COLUMNS = ["experiment", "interval", "low_level", "high_level", "n", "k", "q", "zone",
                    "naive_mae", "widening"]
VALIDATION_MAE = {("H", "A"): 5.0, ("H", "B"): 8.0, ("Q", "A"): 6.0, ("Q", "B"): 9.0}


def project_config(tmp_path: Path) -> dict:
    """A config with the core zones A and B, 5 validation days, 10 test days and lgbm_small."""
    return {
        "seed": 42,
        "market": {"timezone": MARKET_TZ},
        "paths": {"processed": str(tmp_path / "processed"), "results": str(tmp_path / "results"),
                  "forecasts": str(tmp_path / "forecasts")},
        "data": {"start": "2026-10-05", "end": "2026-11-03"},
        "splits": {"validation_days": 5, "test_days": 10,
                   "validation_start": "2026-10-20", "test_start": "2026-10-25"},
        "backtest": {"refit_every_days": 7, "history_days": None,
                     "lightgbm_model": "lgbm_small", "quantile_levels": list(LEVELS),
                     "test_models": ["naive", "lgbm_small"], "new_test_models": [],
                     "price_column": "price",
                     "day_ahead_columns": ["load_forecast", "wind_onshore_forecast",
                                           "solar_forecast"],
                     "delayed_columns": ["actual_load"], "weather_run_column": "run"},
        "open_meteo": {"variables": ["temperature_2m", "shortwave_radiation"],
                       "run_hour_utc": 0},
        "features": {"groups": ["price", "calendar", "load_forecast", "wind_forecast",
                                "solar_forecast", "actual_load", "weather"],
                     "price_lag_days": [1, 2, 7],
                     "price_day_stats": ["mean", "min", "max", "last"],
                     "forecasts": {"load_forecast": ["load_forecast"],
                                   "wind_forecast": ["wind_onshore_forecast"],
                                   "solar_forecast": ["solar_forecast"]},
                     "forecast_lag_days": [1, 7], "actual_load_lag_days": [2],
                     "weather_hour_before": ["shortwave_radiation"]},
        "models": {"naive": {"lag_days": 7}, "lgbm_small": SMALL},
        "zones": [{"key": "A", "holiday_country": "DE", "group": "core"},
                  {"key": "B", "holiday_country": "PL", "group": "core"}],
    }


def source_file(config: dict, experiment: str, split: str, zone_key: str,
                model: str = SOURCE_NAME) -> Path:
    """A forecasts file of the temporary project."""
    return Path(config["paths"]["forecasts"]) / model / experiment / split / f"{zone_key}.parquet"


def save_sources(config: dict, split: str) -> None:
    """Save sorted quantile forecasts and actual prices of zones A and B on both experiments.

    The quantiles sit at fixed offsets around a noisy centre, so the intervals are too narrow
    and the widening is positive.
    """
    random = np.random.default_rng(0 if split == "validation" else 1)
    start, end = split_range(config, split)
    for experiment, (_, make_index) in EXPERIMENTS.items():
        index = make_index(start, end)
        for zone_key in "AB":
            actual = pd.Series(random.normal(50, 20, len(index)), index=index)
            centre = actual + random.normal(0, 10, len(index))
            ordered = pd.DataFrame({level: centre + offset
                                    for level, offset in zip(LEVELS, (-6, -2, 0, 2, 6))})
            results.write_forecasts(Path(config["paths"]["forecasts"]), SOURCE_NAME, experiment,
                                    split, zone_key, scored_frame(ordered, actual))


def save_naive_rows(config: dict, skip: tuple[str, str] | None = None) -> None:
    """Write a fake backtest_core.csv.

    The newest naive validation MAE is VALIDATION_MAE. An older row of A on H says 4.0 and
    stands after the newer one in the file. The test rows are ten times larger.
    """
    rows = [("2026-11-24T12:00:00Z", "naive", experiment, "validation", zone_key, mae)
            for (experiment, zone_key), mae in VALIDATION_MAE.items()
            if (experiment, zone_key) != skip]
    rows += [("2026-11-24T10:00:00Z", "naive", "H", "validation", "A", 4.0)]
    rows += [("2026-11-24T13:00:00Z", "naive", experiment, "test", zone_key, 10 * mae)
             for (experiment, zone_key), mae in VALIDATION_MAE.items()]
    rows += [("2026-11-25T12:00:00Z", "mstl_182", "H", "validation", "A", 1.0)]
    path = Path(config["paths"]["results"]) / "backtest_core.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=["run_started_utc", "model", "experiment", "split", "zone",
                                "mae"]).to_csv(path, index=False)


def widening_path(config: dict) -> Path:
    """The widening file of the temporary project."""
    return Path(config["paths"]["results"]) / WIDENING_FILE


def test_the_validation_naive_mae_is_the_mae_of_the_newest_naive_validation_row(tmp_path):
    config = project_config(tmp_path)
    save_naive_rows(config)

    assert validation_naive_mae(config, "H", "A") == 5.0
    assert validation_naive_mae(config, "Q", "B") == 9.0


def test_a_zone_without_a_naive_validation_row_is_refused(tmp_path):
    config = project_config(tmp_path)
    save_naive_rows(config, skip=("Q", "B"))

    with pytest.raises(ValueError, match="naive.*Q.*B"):
        validation_naive_mae(config, "Q", "B")


def test_a_validation_run_writes_n_k_q_and_the_widening_of_every_zone(tmp_path, capsys):
    config = project_config(tmp_path)
    save_sources(config, "validation")
    save_naive_rows(config)

    run(config, "validation")

    rows = results.read_rows(widening_path(config))
    assert list(rows.columns) == WIDENING_COLUMNS
    assert rows[["experiment", "interval", "zone"]].values.tolist() == [
        [experiment, interval, zone_key] for experiment in "HQ" for interval in (50, 90)
        for zone_key in "AB"]
    assert rows["low_level"].tolist() == [0.25, 0.25, 0.05, 0.05] * 2
    assert rows["high_level"].tolist() == [0.75, 0.75, 0.95, 0.95] * 2
    # 5 days of 24 hours or 96 quarter-hours in two zones.
    assert rows["n"].tolist() == [240] * 4 + [960] * 4
    assert rows["k"].tolist() == [121, 121, 217, 217, 481, 481, 865, 865]
    assert rows["naive_mae"].tolist() == [5.0, 8.0, 5.0, 8.0, 6.0, 9.0, 6.0, 9.0]
    for (experiment, interval), part in rows.groupby(["experiment", "interval"]):
        low, high = (f"quantile_{level:g}" for level in part[["low_level", "high_level"]].iloc[0])
        scores = []
        for zone_key in "AB":
            frame = pd.read_parquet(source_file(config, experiment, "validation", zone_key))
            scores.append(conformal_scores(frame["actual"], frame[low], frame[high],
                                           VALIDATION_MAE[(experiment, zone_key)]))
        assert part["q"].tolist() == [widening_number(np.concatenate(scores), interval)] * 2
        assert part["q"].iloc[0] > 0                 # the synthetic intervals are too narrow
        assert part["widening"].tolist() == pytest.approx((part["q"] * part["naive_mae"]).tolist())
    printed = capsys.readouterr().out
    assert "H 50%  n 240  k 121" in printed
    assert printed.count("pass: no empty actual price") == 4
    assert "FAIL" not in printed


def test_a_validation_run_scores_the_widened_intervals(tmp_path):
    config = project_config(tmp_path)
    save_sources(config, "validation")
    save_naive_rows(config)

    run(config, "validation")

    rows = results.read_rows(Path(config["paths"]["results"]) / "quantile_core.csv")
    assert list(rows.columns) == ROW_COLUMNS
    assert rows["model"].tolist() == [WIDENED] * 4
    assert rows["split"].tolist() == ["validation"] * 4
    assert rows["history_days"].tolist() == [12] * 4
    widening_rows = results.read_rows(widening_path(config))
    for experiment in "HQ":
        part = rows[rows["experiment"] == experiment]
        for interval in (50, 90):
            # In-sample: pooled over the zones at least k of n units lie inside. The k-th unit
            # itself can fall a rounding step outside, hence the 1 / n.
            pooled = (part[f"coverage_{interval}"] * part["mtus"]).sum() / part["mtus"].sum()
            assert pooled >= interval / 100 - 1 / part["mtus"].sum()
    source = pd.read_parquet(source_file(config, "H", "validation", "A"))
    result = pd.read_parquet(source_file(config, "H", "validation", "A", model=WIDENED))
    eur = widening_rows.set_index(["experiment", "zone", "interval"])["widening"]
    pd.testing.assert_series_equal(result["quantile_0.05"],
                                   source["quantile_0.05"] - eur[("H", "A", 90)])
    pd.testing.assert_series_equal(result["quantile_0.75"],
                                   source["quantile_0.75"] + eur[("H", "A", 50)])
    pd.testing.assert_series_equal(result["quantile_0.5"], source["quantile_0.5"])
    pd.testing.assert_series_equal(result["actual"], source["actual"])


def test_a_second_validation_run_writes_the_same_bytes_to_the_widening_file(tmp_path):
    config = project_config(tmp_path)
    save_sources(config, "validation")
    save_naive_rows(config)

    run(config, "validation")
    first = widening_path(config).read_bytes()
    run(config, "validation")

    assert widening_path(config).read_bytes() == first
    assert b"\r" not in first                        # LF line ends on every system


def test_a_run_of_one_experiment_replaces_the_rows_of_that_experiment_only(tmp_path):
    apart, together = project_config(tmp_path / "apart"), project_config(tmp_path / "together")
    for config in (apart, together):
        save_sources(config, "validation")
        save_naive_rows(config)

    run(apart, "validation", ["Q"])
    run(apart, "validation", ["H"])
    run(together, "validation")

    assert widening_path(apart).read_bytes() == widening_path(together).read_bytes()


def test_appending_widened_rows_leaves_the_saved_quantile_rows_unchanged(tmp_path):
    # Review Focus 5. The header and the 14 rows of 26 Nov 2026 of the committed file. A
    # clone can hold CRLF or LF, so lines are compared without their line end.
    saved_lines = (REPO_ROOT / "reports" / "results" / "quantile_core.csv").read_bytes() \
        .splitlines()[:15]
    config = project_config(tmp_path)
    path = Path(config["paths"]["results"]) / "quantile_core.csv"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"\n".join(saved_lines) + b"\n")
    save_sources(config, "validation")
    save_naive_rows(config)

    run(config, "validation")

    lines = path.read_bytes().splitlines()
    assert lines[:15] == saved_lines
    assert len(lines) == 15 + 4
    assert results.read_rows(path)["model"].iloc[14:].tolist() == [WIDENED] * 4


def test_a_test_run_widens_with_the_naive_mae_of_the_validation_days(tmp_path):
    # Review Focus 4. The naive MAE of the test days is ten times larger in the fake file.
    config = project_config(tmp_path)
    config["backtest"]["new_test_models"] = [WIDENED]
    save_sources(config, "validation")
    save_sources(config, "test")
    save_naive_rows(config)

    run(config, "validation", ["H"])
    run(config, "test", ["H"])

    rows = results.read_rows(widening_path(config))
    for zone_key in "AB":
        part = rows[(rows["experiment"] == "H") & (rows["zone"] == zone_key)]
        validation_mae = VALIDATION_MAE[("H", zone_key)]
        assert part["naive_mae"].tolist() == [validation_mae] * 2
        source = pd.read_parquet(source_file(config, "H", "test", zone_key))
        result = pd.read_parquet(source_file(config, "H", "test", zone_key, model=WIDENED))
        assert len(result) == 241                    # ten days, one of them with 25 hours
        for _, row in part.iterrows():
            low, high = f"quantile_{row['low_level']:g}", f"quantile_{row['high_level']:g}"
            assert row["widening"] == pytest.approx(row["q"] * validation_mae)
            pd.testing.assert_series_equal(result[low], source[low] - row["widening"])
            pd.testing.assert_series_equal(result[high], source[high] + row["widening"])
    quantile_rows = results.read_rows(Path(config["paths"]["results"]) / "quantile_core.csv")
    assert quantile_rows["split"].tolist() == ["validation"] * 2 + ["test"] * 2


def test_the_test_days_are_refused_while_the_widened_name_is_in_no_test_list(tmp_path):
    config = project_config(tmp_path)
    save_sources(config, "test")

    with pytest.raises(SystemExit) as refused:
        run(config, "test")

    message = str(refused.value.code)
    assert WIDENED in message and "new_test_models" in message
    assert not Path(config["paths"]["results"]).exists()


def test_a_test_run_without_the_widening_file_ends_with_one_line(tmp_path):
    config = project_config(tmp_path)
    config["backtest"]["new_test_models"] = [WIDENED]
    save_sources(config, "test")

    with pytest.raises(SystemExit) as ended:
        run(config, "test")

    message = str(ended.value.code)
    assert WIDENING_FILE in message and "\n" not in message
    assert not (Path(config["paths"]["results"]) / "quantile_core.csv").exists()


def test_a_test_run_without_the_saved_test_quantiles_ends_with_one_line(tmp_path):
    config = project_config(tmp_path)
    config["backtest"]["new_test_models"] = [WIDENED]
    save_sources(config, "validation")
    save_naive_rows(config)
    run(config, "validation")
    quantile_file = Path(config["paths"]["results"]) / "quantile_core.csv"
    before = quantile_file.read_bytes()

    with pytest.raises(SystemExit, match="quantiles --split test"):
        run(config, "test")

    assert quantile_file.read_bytes() == before
    assert not (Path(config["paths"]["forecasts"]) / WIDENED / "H" / "test").exists()


def test_an_empty_quantile_fails_its_check_and_nothing_is_written(tmp_path, capsys):
    config = project_config(tmp_path)
    save_sources(config, "validation")
    save_naive_rows(config)
    path = source_file(config, "Q", "validation", "B")
    frame = pd.read_parquet(path)
    frame.iloc[3, 4] = np.nan                        # column 4 is quantile_0.95
    frame.to_parquet(path)

    with pytest.raises(SystemExit, match="B Q: failed checks: .*no empty quantile"):
        run(config, "validation")

    assert "FAIL: no empty quantile" in capsys.readouterr().out
    assert not widening_path(config).exists()
    assert not (Path(config["paths"]["results"]) / "quantile_core.csv").exists()
    assert not (Path(config["paths"]["forecasts"]) / WIDENED).exists()


def test_the_command_reads_the_split_and_the_experiment(tmp_path, monkeypatch):
    config = project_config(tmp_path)
    save_sources(config, "validation")
    save_naive_rows(config)
    monkeypatch.setattr(widening, "load_config", lambda: config)
    monkeypatch.setattr("sys.argv", ["widening", "--split", "validation", "--experiment", "Q"])

    widening.main()

    assert results.read_rows(widening_path(config))["experiment"].unique().tolist() == ["Q"]


@pytest.mark.parametrize("arguments", [[], ["--split", "train"],
                                       ["--split", "validation", "--experiment", "D"]])
def test_the_command_refuses_a_missing_or_unknown_argument(arguments, tmp_path, monkeypatch):
    monkeypatch.setattr(widening, "load_config", lambda: project_config(tmp_path))
    monkeypatch.setattr("sys.argv", ["widening", *arguments])

    with pytest.raises(SystemExit) as error:
        widening.main()

    assert error.value.code == 2


def test_the_widening_code_names_no_zone():
    # The same check as test_the_quantile_code_names_no_zone of tests/test_quantiles.py,
    # on src/epf/evaluation/widening.py.
    config = load_config()
    names = [str(zone[key]) for zone in config["zones"] for key in ("key", "energy_charts")]
    names += [zone["weather_point"]["place"] for zone in config["zones"]]

    text = (REPO_ROOT / "src" / "epf" / "evaluation" / "widening.py").read_text(encoding="utf-8")

    found = [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)]
    assert found == []
