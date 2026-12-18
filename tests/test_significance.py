"""Tests for the Diebold-Mariano command.

Most of them use hand-worked series or a small synthetic daily file in a
temporary folder, no network and no data files. The last test reads the
committed results files of the repo and runs no model.
"""

import math
import sys
from pathlib import Path

import pandas as pd
import pytest

from epf.config import load_config
from epf.data.splits import TEST, VALIDATION
from epf.evaluation import significance, tables
from epf.evaluation.firmness import zone_groups
from epf.evaluation.results import append_rows, read_rows, results_path
from epf.evaluation.significance import (
    ALPHA,
    CSV_COLUMNS,
    PAIR,
    SMALLEST_SHOWN,
    band,
    count_table,
    diebold_mariano,
    lag1_autocorrelation,
    model_pairs,
    output_paths,
    pair_rows,
    pair_table,
    p_value_table,
    p_value_text,
    run,
    significance_rows,
    significance_text,
)

DAYS = ["2026-06-23", "2026-06-24", "2026-06-25", "2026-06-26"]


def daily(mae: dict[str, list[float]], mtus: list[int],
          zone: str = "A") -> tuple[pd.DataFrame, pd.DataFrame]:
    """The two frames of read_daily for one zone: {model: [daily mae]}, the same mtus for all."""
    days = DAYS[:len(mtus)]
    columns = pd.MultiIndex.from_tuples([(model, zone) for model in mae], names=["model", "zone"])
    daily_mae = pd.DataFrame(list(zip(*mae.values())), index=days, columns=columns)
    daily_mtus = pd.DataFrame([[units] * len(columns) for units in mtus], index=days,
                              columns=columns)
    return daily_mae, daily_mtus


def two_zones(models: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The two frames of read_daily for the zones C and A, three days with 24 units each."""
    values = {model: [1.0 + step + day * (step + 1) ** 2 for day in range(3)]
              for step, model in enumerate(models)}
    frames = [daily(values, [24, 24, 24], zone) for zone in ["C", "A"]]
    return (pd.concat([mae for mae, _ in frames], axis=1),
            pd.concat([mtus for _, mtus in frames], axis=1))


def rows_of_tests(tests: list[tuple[float, float]]) -> pd.DataFrame:
    """Rows of one pair in several zones with the given (statistic, p_value)."""
    return pd.DataFrame({"zone": [f"Z{index}" for index in range(len(tests))],
                         "model_a": "one", "model_b": "two",
                         "statistic": [statistic for statistic, _ in tests],
                         "p_value": [p_value for _, p_value in tests]})


# The numbers.

def test_the_statistic_and_the_p_value_of_a_hand_worked_series():
    # mean 3, variance 2.5 with n-1, n 5: 3 / sqrt(0.5) = 4.2426..., and 4.2426 / sqrt(2) = 3
    statistic, p_value = diebold_mariano(pd.Series([1.0, 2.0, 3.0, 4.0, 5.0]))
    assert statistic == pytest.approx(3 / math.sqrt(0.5))
    assert p_value == pytest.approx(math.erfc(3.0))
    assert p_value == pytest.approx(2.209049699858544e-05)


def test_a_statistic_of_two_has_the_known_two_sided_p_value():
    # d = [3, 1]: mean 2, variance 2, n 2: 2 / sqrt(2 / 2) = 2
    statistic, p_value = diebold_mariano(pd.Series([3.0, 1.0]))
    assert statistic == pytest.approx(2.0)
    assert p_value == pytest.approx(0.04550026389635842)


def test_the_sign_follows_the_first_model_minus_the_second():
    assert diebold_mariano(pd.Series([-3.0, -1.0])) == pytest.approx((-2.0, 0.04550026389635842))


def test_a_mean_difference_of_zero_gives_a_p_value_of_one():
    assert diebold_mariano(pd.Series([2.0, -2.0, 2.0, -2.0])) == pytest.approx((0.0, 1.0))


def test_the_lag_1_autocorrelation_of_two_hand_worked_series():
    # deviations -2 -1 0 1 2: products 2 + 0 + 0 + 2 = 4, squares 10
    assert lag1_autocorrelation(pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])) == pytest.approx(0.4)
    # deviations 2 -2 2 -2: products -12, squares 16
    assert lag1_autocorrelation(pd.Series([2.0, -2.0, 2.0, -2.0])) == pytest.approx(-0.75)


@pytest.mark.parametrize("values", [[1.5, 1.5, 1.5], [4.0]])
def test_no_variance_or_a_single_day_gives_empty_numbers(values):
    statistic, p_value = diebold_mariano(pd.Series(values))
    assert math.isnan(statistic) and math.isnan(p_value)
    assert math.isnan(lag1_autocorrelation(pd.Series(values)))


def test_the_band_is_1_96_over_the_root_of_the_days():
    assert band(60) == pytest.approx(0.2530, abs=1e-4)
    assert band(90) == pytest.approx(0.2066, abs=1e-4)


@pytest.mark.parametrize("p_value, text", [(0.00004, "<0.0001"), (0.0001, "0.0001"),
                                           (0.04550026, "0.0455"), (math.nan, "")])
def test_a_p_value_is_written_with_four_decimals_or_as_below_the_smallest_shown(p_value, text):
    assert SMALLEST_SHOWN == 0.0001
    assert p_value_text(p_value) == text


def test_the_pairs_are_every_two_models_in_the_order_of_the_list():
    assert model_pairs(["a", "b", "c"]) == [("a", "b"), ("a", "c"), ("b", "c")]
    assert len(model_pairs(["a", "b", "c", "d", "e"])) == 10


# The rows and the tables.

def test_a_day_is_weighted_by_its_market_time_units():
    # losses: one [4*24, 2*25] = [96, 50], two [24, 25]. d = [72, 25]
    daily_mae, daily_mtus = daily({"one": [4.0, 2.0], "two": [1.0, 1.0]}, [24, 25])
    row = pair_rows(daily_mae, daily_mtus, ["one", "two"], ["A"]).iloc[0]
    assert (row["zone"], row["model_a"], row["model_b"], row["days"]) == ("A", "one", "two", 2)
    assert row["mae_a"] == pytest.approx(146 / 49)
    assert row["mae_b"] == pytest.approx(1.0)
    assert row["mean_difference"] == pytest.approx(48.5)
    assert row["statistic"] == pytest.approx(97 / 47)
    assert row["p_value"] == pytest.approx(math.erfc(97 / 47 / math.sqrt(2)))
    assert row["lag1_autocorrelation"] == pytest.approx(-0.5)


def test_the_sign_of_the_statistic_agrees_with_the_pooled_mae():
    daily_mae, daily_mtus = daily({"one": [1.0, 5.0, 2.0, 3.0], "two": [2.0, 2.5, 2.0, 2.0],
                                   "three": [0.5, 9.0, 0.5, 4.0]}, [24, 23, 24, 25])
    rows = pair_rows(daily_mae, daily_mtus, ["one", "two", "three"], ["A"])
    for _, row in rows.iterrows():
        assert (row["statistic"] > 0) == (row["mae_a"] > row["mae_b"])
        assert (row["statistic"] < 0) == (row["mae_a"] < row["mae_b"])


def test_the_rows_stand_zone_by_zone_and_pair_by_pair():
    daily_mae, daily_mtus = two_zones(["one", "two", "three"])
    rows = pair_rows(daily_mae, daily_mtus, ["one", "two", "three"], ["A", "C"])
    assert list(rows.columns) == ["zone", "model_a", "model_b", "days", "mae_a", "mae_b",
                                  "mean_difference", "statistic", "p_value",
                                  "lag1_autocorrelation"]
    assert list(zip(rows["zone"], rows["model_a"], rows["model_b"])) == [
        ("A", "one", "two"), ("A", "one", "three"), ("A", "two", "three"),
        ("C", "one", "two"), ("C", "one", "three"), ("C", "two", "three")]
    assert rows["days"].tolist() == [3] * 6


def test_two_models_with_other_units_on_a_day_are_refused():
    daily_mae, daily_mtus = daily({"one": [1.0, 2.0], "two": [1.0, 1.0]}, [24, 24])
    daily_mtus[("two", "A")] = [24, 23]
    with pytest.raises(ValueError) as error:
        pair_rows(daily_mae, daily_mtus, ["one", "two"], ["A"])
    assert "zone A" in str(error.value) and "one and two" in str(error.value)


def test_the_count_table_sorts_each_zone_by_its_sign_and_its_p_value():
    rows = rows_of_tests([(-3.0, 0.003), (2.5, 0.012), (1.0, 0.32), (math.nan, math.nan)])
    table = count_table(rows)
    assert table.to_dict("records") == [{PAIR: "one vs two", "First better": 1,
                                         "Second better": 1, "Not significant": 2}]
    assert tables.to_markdown(table).splitlines()[2] == "| one vs two | 1 | 1 | 2 |"


def test_a_p_value_of_exactly_alpha_is_not_significant():
    table = count_table(rows_of_tests([(-2.0, ALPHA), (2.0, ALPHA)]))
    assert table.to_dict("records") == [{PAIR: "one vs two", "First better": 0,
                                         "Second better": 0, "Not significant": 2}]


def test_the_count_table_has_one_row_per_pair_in_the_order_of_the_rows():
    daily_mae, daily_mtus = two_zones(["one", "two", "three"])
    rows = pair_rows(daily_mae, daily_mtus, ["one", "two", "three"], ["A", "C"])
    table = count_table(rows)
    assert table[PAIR].tolist() == ["one vs two", "one vs three", "two vs three"]
    assert (table.drop(columns=PAIR).sum(axis=1) == 2).all()


def test_the_pair_table_has_the_pairs_down_and_the_zones_across():
    daily_mae, daily_mtus = two_zones(["one", "two", "three"])
    rows = pair_rows(daily_mae, daily_mtus, ["one", "two", "three"], ["A", "C"])
    table = pair_table(rows, "statistic", ["C", "A"])
    assert list(table.columns) == [PAIR, "C", "A"]
    assert table[PAIR].tolist() == ["one vs two", "one vs three", "two vs three"]
    expected = rows.set_index(["zone", "model_a", "model_b"])["statistic"]
    assert table.loc[1, "A"] == expected[("A", "one", "three")]
    assert table.loc[2, "C"] == expected[("C", "two", "three")]


# The text and the command, on a small project in a temporary folder.

MODELS = ["naive", "mstl", "lgbm"]
PROJECT_DAYS = {VALIDATION: ["2026-06-23", "2026-06-24", "2026-06-25"],
                TEST: ["2026-08-22", "2026-08-23", "2026-08-24"]}
UNITS = {"H": 24, "Q": 96}


def project_config(tmp_path) -> dict:
    """A config with the core zones A and C, the extra zone B and three models to compare."""
    return {
        "paths": {"results": str(tmp_path / "results")},
        "zones": [{"key": "B", "holiday_country": "PL", "group": "extra"},
                  {"key": "A", "holiday_country": "DE", "group": "core"},
                  {"key": "C", "holiday_country": "FR", "group": "core"}],
        "backtest": {"test_models": list(MODELS)},
        "models": {"naive": {"lag_days": 7}},
    }


def daily_file_rows(zone_keys: list[str], models: list[str]) -> pd.DataFrame:
    """Daily rows of some models and zones: three days per experiment and split."""
    rows = []
    for split, days in PROJECT_DAYS.items():
        for experiment, units in UNITS.items():
            for zone_index, zone in enumerate(zone_keys):
                for model_index, model in enumerate(MODELS):
                    if model not in models:
                        continue
                    for day_index, day in enumerate(days):
                        mae = 10.0 + 3 * model_index + (day_index * 7 + model_index * 5
                                                        + zone_index * 3) % 4
                        rows.append({"model": model, "experiment": experiment, "split": split,
                                     "zone": zone, "delivery_day": day, "mtus": units,
                                     "mae": mae, "mse": mae ** 2})
    return pd.DataFrame(rows)


def save_daily(config: dict, group: str, rows: pd.DataFrame) -> None:
    """Add rows to the daily file of a zone group."""
    append_rows(results_path(Path(config["paths"]["results"]), "daily", group), rows)


def project_with_rows(tmp_path) -> dict:
    """The config of project_config with the daily rows of every model and zone saved."""
    config = project_config(tmp_path)
    save_daily(config, "core", daily_file_rows(["A", "C"], MODELS))
    save_daily(config, "extra", daily_file_rows(["B"], MODELS))
    return config


def files_under(folder: Path) -> dict[Path, bytes]:
    """Every file under a folder with its content."""
    return {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def core_text(config: dict, split: str = VALIDATION) -> tuple[pd.DataFrame, str]:
    """The rows and the text of the core zones of a project."""
    rows = significance_rows(config, "core", ["A", "C"], split)
    return rows, significance_text(rows, config, "core", split, ["A", "C"])


def test_the_text_starts_with_the_title_the_source_and_the_models(tmp_path):
    _, text = core_text(project_with_rows(tmp_path))
    lines = text.splitlines()
    assert lines[0] == "# Diebold-Mariano test, validation days, core zones"
    assert lines[2] == ("This file is written by `python -m epf.evaluation.significance --split "
                        "validation` from `daily_core.csv` and is not edited by hand.")
    assert lines[4] == "Models: naive, mstl, lgbm."
    assert lines[6] == "## Method"
    assert text.endswith(".\n") and not text.endswith("\n\n")


def test_the_text_holds_the_four_tables_of_each_experiment_in_order(tmp_path):
    rows, text = core_text(project_with_rows(tmp_path))
    places = []
    for experiment in ["H", "Q"]:
        part = rows[rows["experiment"] == experiment]
        heading = f"## Experiment {experiment}, 3 days"
        blocks = [heading,
                  "### p-value\n\n" + tables.to_markdown(p_value_table(part, ["A", "C"])),
                  "### Statistic\n\n" + tables.to_markdown(pair_table(part, "statistic",
                                                                       ["A", "C"])),
                  "### Lag-1 autocorrelation of d\n\n"
                  + tables.to_markdown(pair_table(part, "lag1_autocorrelation", ["A", "C"])),
                  "### Zones with a p-value below 0.05\n\n"
                  + tables.to_markdown(count_table(part))]
        for block in blocks:
            places.append(text.index(block, places[-1] + 1 if places else 0))
    assert text.index("## Method") < places[0] and places[-1] < text.index("## Notes")
    assert text.count("### p-value") == 2


def test_the_band_line_holds_the_band_and_the_tests_outside_it(tmp_path):
    rows, text = core_text(project_with_rows(tmp_path))
    for experiment in ["H", "Q"]:
        part = rows[rows["experiment"] == experiment]
        outside = int((part["lag1_autocorrelation"].abs() > band(3)).sum())
        line = (f"A test whose value lies outside plus or minus {band(3):.3f} (1.96 divided by "
                f"the square root of the days) does not fit the assumption that the days are "
                f"unrelated. {outside} of the 6 tests of this experiment lie outside.")
        assert line in text
    assert "1.132" in text


def test_the_notes_hold_the_number_of_all_tests_and_the_lag_of_the_naive_entry(tmp_path):
    config = project_with_rows(tmp_path)
    config["models"]["naive"]["lag_days"] = 9
    _, text = core_text(config)
    notes = text[text.index("## Notes"):]
    assert notes.startswith("## Notes\n\n- No p-value is corrected for the number of tests. "
                            "This file holds 12 tests.\n")
    assert ("The variance has no autocovariance term. The reference model naive uses the price "
            "of 9 days before, so the loss differences of a pair with "
            "naive can be related over several days") in notes
    assert notes.endswith("- The experiments cover the same days, so their tests are not "
                          "independent of each other.\n")
    assert notes.count("\n- ") == 5


def test_the_text_holds_no_date_of_today_and_no_delivery_day(tmp_path):
    _, text = core_text(project_with_rows(tmp_path))
    assert pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d") not in text
    assert not any(day in text for days in PROJECT_DAYS.values() for day in days)


def test_run_writes_both_files_of_every_zone_group_and_prints_the_text_and_the_paths(
        tmp_path, capsys):
    config = project_with_rows(tmp_path)
    run(config, VALIDATION)
    folder = tmp_path / "results"
    printed = capsys.readouterr().out
    for group, zone_keys in {"core": ["A", "C"], "extra": ["B"]}.items():
        rows = significance_rows(config, group, zone_keys, VALIDATION)
        text = significance_text(rows, config, group, VALIDATION, zone_keys)
        csv_path = folder / f"significance_{group}_validation.csv"
        text_path = folder / f"significance_{group}_validation.md"
        assert text_path.read_bytes() == text.encode("utf-8")
        assert text in printed
        assert f"Wrote {csv_path}" in printed and f"Wrote {text_path}" in printed
    assert printed.index("core zones") < printed.index("extra zones")


def test_the_csv_has_the_columns_and_one_row_per_experiment_zone_and_pair(tmp_path):
    config = project_with_rows(tmp_path)
    run(config, VALIDATION)
    rows = read_rows(tmp_path / "results" / "significance_core_validation.csv")
    assert list(rows.columns) == CSV_COLUMNS
    assert len(rows) == 2 * 2 * 3
    assert list(zip(rows["experiment"], rows["zone"]))[::3] == [("H", "A"), ("H", "C"),
                                                                 ("Q", "A"), ("Q", "C")]
    assert set(rows["split"]) == {VALIDATION}
    pd.testing.assert_frame_equal(rows, significance_rows(config, "core", ["A", "C"],
                                                          VALIDATION), check_dtype=False)


def test_both_files_have_lf_line_ends(tmp_path):
    run(project_with_rows(tmp_path), VALIDATION)
    for name in ["significance_core_validation.csv", "significance_core_validation.md"]:
        content = (tmp_path / "results" / name).read_bytes()
        assert b"\r" not in content
        assert content.count(b"\n") > 10
        assert content.endswith(b"\n")


def test_a_second_run_writes_the_same_bytes(tmp_path):
    config = project_with_rows(tmp_path)
    run(config, VALIDATION)
    first = files_under(tmp_path)
    run(config, VALIDATION)
    assert files_under(tmp_path) == first
    assert len(first) == 6


def test_run_changes_no_other_file(tmp_path):
    config = project_with_rows(tmp_path)
    before = files_under(tmp_path)
    run(config, VALIDATION)
    after = files_under(tmp_path)
    folder = tmp_path / "results"
    assert set(after) - set(before) == {folder / f"significance_{group}_validation.{suffix}"
                                        for group in ["core", "extra"]
                                        for suffix in ["csv", "md"]}
    assert {path: after[path] for path in before} == before


def test_run_creates_the_results_folder_when_it_does_not_exist_yet(tmp_path, monkeypatch):
    config = project_with_rows(tmp_path)
    new_folder = tmp_path / "new" / "results"
    monkeypatch.setattr(significance, "output_paths", lambda config, group, split: (
        new_folder / f"significance_{group}_{split}.csv",
        new_folder / f"significance_{group}_{split}.md"))
    run(config, VALIDATION)
    assert {path.name for path in new_folder.iterdir()} == {
        f"significance_{group}_validation.{suffix}"
        for group in ["core", "extra"] for suffix in ["csv", "md"]}


def test_the_test_split_writes_its_own_files_and_leaves_the_validation_files(tmp_path):
    config = project_with_rows(tmp_path)
    run(config, VALIDATION)
    validation_files = files_under(tmp_path)
    run(config, TEST)
    after = files_under(tmp_path)
    assert {path: after[path] for path in validation_files} == validation_files
    text = (tmp_path / "results" / "significance_core_test.md").read_text(encoding="utf-8")
    assert text.startswith("# Diebold-Mariano test, test days, core zones\n")
    assert set(read_rows(tmp_path / "results" / "significance_core_test.csv")["split"]) == {TEST}


def test_a_model_without_a_day_ends_the_run_with_one_line_and_no_file(tmp_path):
    config = project_config(tmp_path)
    rows = daily_file_rows(["A", "C"], MODELS)
    lacking = (rows["model"] == "lgbm") & (rows["delivery_day"] == "2026-06-24")
    save_daily(config, "core", rows[~lacking])
    save_daily(config, "extra", daily_file_rows(["B"], MODELS))
    before = files_under(tmp_path)
    with pytest.raises(SystemExit) as error:
        run(config, VALIDATION)
    assert "daily_core.csv" in str(error.value.code) and "\n" not in str(error.value.code)
    assert files_under(tmp_path) == before


def test_a_missing_daily_file_ends_the_run_with_one_line_and_no_file(tmp_path):
    config = project_config(tmp_path)
    save_daily(config, "core", daily_file_rows(["A", "C"], MODELS))
    before = files_under(tmp_path)
    with pytest.raises(SystemExit) as error:
        run(config, VALIDATION)
    assert "daily_extra.csv" in str(error.value.code) and "\n" not in str(error.value.code)
    assert files_under(tmp_path) == before


@pytest.mark.parametrize("arguments, split", [([], VALIDATION), (["--split", "test"], TEST)])
def test_the_command_reads_the_split_and_the_config(tmp_path, capsys, monkeypatch, arguments,
                                                    split):
    config = project_with_rows(tmp_path)
    monkeypatch.setattr(significance, "load_config", lambda: config)
    monkeypatch.setattr(sys, "argv", ["significance", *arguments])
    significance.main()
    assert (tmp_path / "results" / f"significance_core_{split}.md").exists()
    assert f"# Diebold-Mariano test, {split} days, core zones" in capsys.readouterr().out


# The committed files of the repo.

@pytest.mark.parametrize("split", [VALIDATION, TEST])
def test_the_committed_files_equal_what_the_command_builds(split):
    config = load_config()
    zone_keys = zone_groups(config)["core"]
    csv_path, text_path = output_paths(config, "core", split)
    committed_text = text_path.read_text(encoding="utf-8")
    committed_rows = read_rows(csv_path)
    rows = significance_rows(config, "core", zone_keys, split)
    assert committed_text == significance_text(rows, config, "core", split, zone_keys)
    pd.testing.assert_frame_equal(committed_rows, rows, check_dtype=False)


def test_the_p_value_table_of_the_text_shows_a_very_small_p_value_as_below_the_smallest_shown(
        tmp_path):
    config = project_config(tmp_path)
    rows = daily_file_rows(["A", "C"], MODELS)
    in_a = rows["zone"] == "A"
    rows.loc[in_a & (rows["model"] == "naive"), "mae"] = [15.0, 17.0, 16.0] * 4
    rows.loc[in_a & (rows["model"] == "mstl"), "mae"] = 10.0
    save_daily(config, "core", rows)
    save_daily(config, "extra", daily_file_rows(["B"], MODELS))
    run(config, VALIDATION)
    saved = read_rows(tmp_path / "results" / "significance_core_validation.csv")
    smallest = saved.loc[(saved["experiment"] == "H") & (saved["zone"] == "A")
                         & (saved["model_a"] == "naive") & (saved["model_b"] == "mstl"),
                         "p_value"].iloc[0]
    assert 0 < smallest < SMALLEST_SHOWN
    text = (tmp_path / "results" / "significance_core_validation.md").read_text(encoding="utf-8")
    p_values = text[text.index("### p-value"):text.index("### Statistic")]
    assert "| naive vs mstl | <0.0001 |" in p_values
    assert "<0.0001" not in text[text.index("### Statistic"):text.index("### Zones")]
