"""Tests for the command that draws the significance heat map and the slices bar charts.

They use synthetic rows of the two CSV files in a temporary folder, no
network and no data files. No test reads a results file of the repo.
"""

import matplotlib

matplotlib.use("Agg")   # draws to memory, so no window opens

import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from epf.evaluation import diagnostic_figures, significance, slices
from epf.evaluation.diagnostic_figures import (
    CORE,
    figure_paths,
    run,
    significance_panels,
    slice_panels,
)
from epf.evaluation.firmness import REFERENCE

PNG_START = b"\x89PNG"
MODELS = [REFERENCE, "mstl", "lgbm"]
ZONE_KEYS = ["A", "C"]
EXPERIMENTS = ["H", "Q"]
PAIRS = [f"{REFERENCE} vs mstl", f"{REFERENCE} vs lgbm", "mstl vs lgbm"]
NAMES = ["results_significance_validation", "results_slices_H_validation",
         "results_slices_Q_validation"]


@pytest.fixture(autouse=True)
def close_figures():
    """Close the figures a test opened."""
    yield
    plt.close("all")


def project_config(tmp_path) -> dict:
    """Core zones A and C, extra zone B, three models, and only the results and figure folders."""
    return {
        "paths": {"results": str(tmp_path / "results"), "figures": str(tmp_path / "figures")},
        "zones": [{"key": "B", "holiday_country": "PL", "group": "extra"},
                  {"key": "A", "holiday_country": "DE", "group": "core"},
                  {"key": "C", "holiday_country": "FR", "group": "core"}],
        "backtest": {"test_models": list(MODELS)},
    }


def significance_rows(split: str) -> pd.DataFrame:
    """One test per experiment, zone and pair, each with its own statistic and p-value."""
    rows = []
    for number, (experiment, zone, (model_a, model_b)) in enumerate(
            (experiment, zone, pair) for experiment in EXPERIMENTS for zone in ZONE_KEYS
            for pair in significance.model_pairs(MODELS)):
        rows.append({"experiment": experiment, "split": split, "zone": zone, "model_a": model_a,
                     "model_b": model_b, "days": 60, "mae_a": 30.0, "mae_b": 20.0,
                     "mean_difference": 100.0, "statistic": 6.0 - number,
                     "p_value": 0.001 * (number + 1), "lag1_autocorrelation": 0.1})
    return pd.DataFrame(rows, columns=significance.CSV_COLUMNS)


def slice_rows(split: str) -> pd.DataFrame:
    """One row per experiment, slice, zone and model. The holiday slice of C has no unit."""
    rows = []
    for experiment in EXPERIMENTS:
        for place, name in enumerate(slices.SLICES):
            for zone in ZONE_KEYS:
                for column, model in enumerate(MODELS):
                    empty = name == "holiday" and zone == "C"
                    value = 1.0 if model == REFERENCE else 0.5 + 0.01 * place + 0.1 * column
                    rows.append({"experiment": experiment, "split": split, "slice": name,
                                 "zone": zone, "model": model, "mtus": 0 if empty else 24,
                                 "mae": np.nan if empty else 20.0 * value,
                                 "relative_mae": np.nan if empty else value})
    return pd.DataFrame(rows, columns=slices.CSV_COLUMNS)


def save_csv_files(config: dict, split: str) -> None:
    """Write both CSV files of a split, as the two commands write them."""
    significance_path = significance.output_paths(config, CORE, split)[0]
    significance_path.parent.mkdir(parents=True, exist_ok=True)
    significance_path.write_bytes(significance.csv_text(significance_rows(split)).encode("utf-8"))
    slices.output_paths(config, CORE, split)[0].write_bytes(
        slices.csv_text(slice_rows(split)).encode("utf-8"))


def project_with_files(tmp_path, splits=("validation",)) -> dict:
    """The config of project_config with both CSV files of every split."""
    config = project_config(tmp_path)
    for split in splits:
        save_csv_files(config, split)
    return config


def files_under(folder) -> dict:
    """Every file under a folder with its content."""
    return {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}


# The panels.

def test_significance_panels_give_per_experiment_the_statistic_and_the_p_value_table():
    rows = significance_rows("validation")

    panels = significance_panels(rows, ZONE_KEYS)

    assert list(panels) == EXPERIMENTS
    statistic, p_value = panels["Q"]
    assert list(statistic.columns) == ZONE_KEYS and list(p_value.columns) == ZONE_KEYS
    assert list(statistic.index) == PAIRS and list(p_value.index) == PAIRS
    in_q = rows[(rows["experiment"] == "Q") & (rows["zone"] == "C")]
    assert statistic["C"].tolist() == in_q["statistic"].tolist()
    assert p_value["C"].tolist() == in_q["p_value"].tolist()


def test_significance_panels_follow_the_order_of_the_zone_keys():
    statistic, _ = significance_panels(significance_rows("validation"), ["C", "A"])["H"]

    assert list(statistic.columns) == ["C", "A"]


def test_slice_panels_give_per_zone_the_named_slices_down_and_the_models_across():
    rows = slice_rows("validation")

    panels = slice_panels(rows, "H", MODELS, ZONE_KEYS)

    assert list(panels) == ZONE_KEYS
    for frame in panels.values():
        assert list(frame.index) == slices.NAMED
        assert list(frame.columns) == MODELS
    assert panels["A"].loc["spike", "lgbm"] == pytest.approx(0.5 + 0.01 * 1 + 0.1 * 2)
    assert np.isnan(panels["C"].loc["holiday", "lgbm"])
    assert panels["A"].loc["holiday", REFERENCE] == 1.0


def test_figure_paths_name_the_heat_map_and_one_bar_chart_per_experiment(tmp_path):
    paths = figure_paths(project_config(tmp_path), "test")

    folder = tmp_path / "figures"
    assert paths == {"results_significance_test": folder / "results_significance_test.png",
                     "results_slices_H_test": folder / "results_slices_H_test.png",
                     "results_slices_Q_test": folder / "results_slices_Q_test.png"}


# The command.

def test_run_writes_the_three_figures_of_the_split_and_prints_their_paths(tmp_path, capsys):
    config = project_with_files(tmp_path)

    run(config, "validation")

    folder = tmp_path / "figures"
    assert sorted(path.name for path in folder.iterdir()) == sorted(f"{name}.png"
                                                                     for name in NAMES)
    assert all((folder / f"{name}.png").read_bytes()[:4] == PNG_START for name in NAMES)
    printed = capsys.readouterr().out
    for name in NAMES:
        assert f"Wrote {folder / f'{name}.png'}" in printed


def test_run_for_the_test_split_leaves_the_figures_of_the_validation_split(tmp_path):
    config = project_with_files(tmp_path, ("validation", "test"))
    run(config, "validation")
    validation = files_under(tmp_path / "figures")

    run(config, "test")

    after = files_under(tmp_path / "figures")
    assert {path: after[path] for path in validation} == validation
    assert len(after) == 6


def test_a_second_run_writes_the_same_bytes(tmp_path):
    config = project_with_files(tmp_path)
    run(config, "validation")
    first = files_under(tmp_path / "figures")

    run(config, "validation")

    assert files_under(tmp_path / "figures") == first


def test_run_changes_no_other_file(tmp_path):
    config = project_with_files(tmp_path)
    before = files_under(tmp_path)

    run(config, "validation")

    after = files_under(tmp_path)
    assert {path: after[path] for path in before} == before
    assert set(after) - set(before) == {tmp_path / "figures" / f"{name}.png" for name in NAMES}


def test_run_ends_with_one_line_that_names_a_missing_slices_file_and_writes_no_figure(tmp_path):
    config = project_with_files(tmp_path)
    missing = slices.output_paths(config, CORE, "validation")[0]
    missing.unlink()

    with pytest.raises(SystemExit) as stopped:
        run(config, "validation")

    message = str(stopped.value)
    assert str(missing) in message and "\n" not in message
    assert list(tmp_path.rglob("*.png")) == []


def test_run_ends_with_one_line_that_names_a_missing_significance_file(tmp_path):
    config = project_with_files(tmp_path)
    missing = significance.output_paths(config, CORE, "validation")[0]
    missing.unlink()

    with pytest.raises(SystemExit) as stopped:
        run(config, "validation")

    assert str(missing) in str(stopped.value)
    assert list(tmp_path.rglob("*.png")) == []


def test_a_file_with_other_columns_is_refused(tmp_path):
    config = project_with_files(tmp_path)
    path = slices.output_paths(config, CORE, "validation")[0]
    path.write_bytes(b"experiment,split\nH,validation\n")

    with pytest.raises(SystemExit) as stopped:
        run(config, "validation")

    assert str(path) in str(stopped.value)
    assert list(tmp_path.rglob("*.png")) == []


def rewrite_without(path, rows: pd.DataFrame, keep: pd.Series, text) -> None:
    """Write the rows of a CSV file again, without the rows where keep is False."""
    path.write_bytes(text(rows[keep]).encode("utf-8"))


def stops_with(config: dict, tmp_path) -> str:
    """Run the command, check that it stops and writes no PNG, and return its one line."""
    with pytest.raises(SystemExit) as stopped:
        run(config, "validation")
    assert list(tmp_path.rglob("*.png")) == []
    message = str(stopped.value)
    assert "\n" not in message
    return message


def test_a_significance_file_without_a_model_of_the_config_is_refused(tmp_path):
    config = project_with_files(tmp_path)
    path = significance.output_paths(config, CORE, "validation")[0]
    rows = significance_rows("validation")
    rewrite_without(path, rows, (rows["model_a"] != "lgbm") & (rows["model_b"] != "lgbm"),
                    significance.csv_text)

    message = stops_with(config, tmp_path)

    assert str(path) in message and "lgbm" in message


def test_a_significance_file_without_one_pair_in_one_zone_is_refused(tmp_path):
    config = project_with_files(tmp_path)
    path = significance.output_paths(config, CORE, "validation")[0]
    rows = significance_rows("validation")
    rewrite_without(path, rows, ~((rows["zone"] == "A") & (rows["model_a"] == "mstl")
                                  & (rows["model_b"] == "lgbm")), significance.csv_text)

    message = stops_with(config, tmp_path)

    assert str(path) in message and "zone A" in message
    assert "model_a mstl" in message and "model_b lgbm" in message


def test_a_significance_file_without_an_experiment_is_refused(tmp_path):
    config = project_with_files(tmp_path)
    path = significance.output_paths(config, CORE, "validation")[0]
    rows = significance_rows("validation")
    rewrite_without(path, rows, rows["experiment"] != "Q", significance.csv_text)

    message = stops_with(config, tmp_path)

    assert str(path) in message and "experiment Q" in message


def test_a_slices_file_without_the_rows_of_one_model_in_one_zone_is_refused(tmp_path):
    config = project_with_files(tmp_path)
    path = slices.output_paths(config, CORE, "validation")[0]
    rows = slice_rows("validation")
    rewrite_without(path, rows, ~((rows["zone"] == "C") & (rows["model"] == "lgbm")),
                    slices.csv_text)

    message = stops_with(config, tmp_path)

    assert str(path) in message and "zone C" in message and "model lgbm" in message


def test_a_significance_file_without_a_zone_in_one_experiment_is_refused(tmp_path):
    config = project_with_files(tmp_path)
    path = significance.output_paths(config, CORE, "validation")[0]
    rows = significance_rows("validation")
    rewrite_without(path, rows, ~((rows["zone"] == "C") & (rows["experiment"] == "Q")),
                    significance.csv_text)

    message = stops_with(config, tmp_path)

    assert str(path) in message and "zone C" in message and "experiment Q" in message


def test_a_slices_file_without_a_zone_in_one_experiment_is_refused(tmp_path):
    config = project_with_files(tmp_path)
    path = slices.output_paths(config, CORE, "validation")[0]
    rows = slice_rows("validation")
    rewrite_without(path, rows, ~((rows["zone"] == "C") & (rows["experiment"] == "Q")),
                    slices.csv_text)

    message = stops_with(config, tmp_path)

    assert str(path) in message and "zone C" in message and "experiment Q" in message


def test_a_slices_file_without_a_model_of_the_config_is_refused(tmp_path):
    config = project_with_files(tmp_path)
    path = slices.output_paths(config, CORE, "validation")[0]
    rows = slice_rows("validation")
    rewrite_without(path, rows, rows["model"] != "mstl", slices.csv_text)

    message = stops_with(config, tmp_path)

    assert str(path) in message and "model mstl" in message


def test_a_slices_file_without_an_experiment_is_refused(tmp_path):
    config = project_with_files(tmp_path)
    path = slices.output_paths(config, CORE, "validation")[0]
    rows = slice_rows("validation")
    rewrite_without(path, rows, rows["experiment"] != "H", slices.csv_text)

    message = stops_with(config, tmp_path)

    assert str(path) in message and "experiment H" in message


def test_run_with_more_models_than_colours_ends_with_the_line_of_model_colours(tmp_path):
    config = project_with_files(tmp_path)
    config["backtest"]["test_models"] = [REFERENCE, *(f"m{number}" for number in range(1, 9))]

    with pytest.raises(SystemExit) as stopped:
        run(config, "validation")

    assert "7 colours" in str(stopped.value)
    assert list(tmp_path.rglob("*.png")) == []


def test_the_heat_map_has_its_title_and_a_note_that_names_alpha_and_the_two_colours(tmp_path,
                                                                                    monkeypatch):
    config = project_with_files(tmp_path)
    figures = []
    monkeypatch.setattr(plt, "close", figures.append)

    run(config, "validation")

    heat_map, slices_h, slices_q = figures
    assert heat_map.get_suptitle() == "Diebold-Mariano test, validation days"
    note = heat_map.get_supxlabel()
    assert str(significance.ALPHA) in note and "two-sided" in note
    assert "Blue" in note and "Orange" in note and "p-value" in note
    assert slices_h.get_suptitle() == "Relative MAE by slice, experiment H, validation days"
    assert slices_q.get_suptitle() == "Relative MAE by slice, experiment Q, validation days"
    note = slices_h.get_supxlabel()
    assert REFERENCE in note and "without a unit" in note and "hour of the day" in note
    assert "logarithmic" in note and "starts at the line at 1" in note
    assert "goes down is better" in note and "goes up is worse" in note
    assert [ax.get_title() for ax in slices_h.axes] == ZONE_KEYS


@pytest.mark.parametrize("split", ["validation", "test"])
def test_the_note_of_the_bar_chart_warns_of_slices_with_few_units(tmp_path, monkeypatch, split):
    config = project_with_files(tmp_path, (split,))
    figures = []
    monkeypatch.setattr(plt, "close", figures.append)

    run(config, split)

    sentence = (f"A slice with few units gives a noisy value. The units of every slice stand in "
                f"slices_core_{split}.md.")
    for bar_chart in figures[1:]:
        assert sentence in bar_chart.get_supxlabel()


def test_main_reads_the_split_and_the_config(tmp_path, monkeypatch):
    config = project_with_files(tmp_path, ("test",))
    monkeypatch.setattr(diagnostic_figures, "load_config", lambda: config)
    monkeypatch.setattr(sys, "argv", ["diagnostic_figures", "--split", "test"])

    diagnostic_figures.main()

    assert sorted(path.name for path in (tmp_path / "figures").iterdir()) == [
        "results_significance_test.png", "results_slices_H_test.png",
        "results_slices_Q_test.png"]
