"""Tests for the comparison command.

Most of them use small synthetic results files in a temporary folder, no
network and no data files. The last two read the committed results files of
the repo and run no model.
"""

from pathlib import Path

import pandas as pd
import pytest

from epf.config import REPO_ROOT, load_config
from epf.evaluation import comparison, tables
from epf.evaluation.comparison import RUNS, comparison_text, cost_table, run
from epf.evaluation.firmness import zone_groups
from epf.evaluation.results import append_rows, results_path

FIRST_RUN = "2026-11-24T10:00:00Z"
SECOND_RUN = "2026-11-25T09:30:00Z"
LAPTOP = "Laptop | 4 cores | 16.0 GB RAM"
DESKTOP = "Desktop | 8 cores | 32.0 GB RAM"
MODELS = ["naive", "mstl", "lgbm"]
RELATIVE_MAE = {"naive": 1.0, "mstl": 0.7, "lgbm": 0.5}
NOTES = ["A: the first note.", "The second note of the config."]


def result_rows(model: str, zone_keys: list[str], experiment: str = "H",
                split: str = "validation", started: str = FIRST_RUN,
                seconds: list[float] | float = 1.0, memory: list[float] | float = 100.0,
                hardware: str = LAPTOP) -> pd.DataFrame:
    """Results rows of one run of a model: one row per zone key."""
    return pd.DataFrame({"run_started_utc": started, "model": model, "experiment": experiment,
                         "split": split, "zone": zone_keys,
                         "relative_mae": RELATIVE_MAE.get(model, 0.9),
                         "wall_seconds": seconds, "peak_memory_mb": memory,
                         "hardware": hardware})


def project_config(tmp_path) -> dict:
    """A config with the core zones A and C, the extra zone B and three models to compare."""
    return {
        "paths": {"results": str(tmp_path / "results")},
        "zones": [{"key": "B", "holiday_country": "PL", "group": "extra"},
                  {"key": "A", "holiday_country": "DE", "group": "core"},
                  {"key": "C", "holiday_country": "FR", "group": "core"}],
        "backtest": {"test_models": list(MODELS)},
        "comparison": {"notes": list(NOTES)},
    }


def save_rows(config: dict, group: str, *runs: pd.DataFrame) -> None:
    """Add the rows of some runs to the results file of a zone group."""
    path = results_path(Path(config["paths"]["results"]), "backtest", group)
    append_rows(path, pd.concat(runs, ignore_index=True))


def save_every_run(config: dict, group: str, zone_keys: list[str], models: list[str]) -> None:
    """Save one run of some models on each of the four pairs of RUNS."""
    save_rows(config, group, *[result_rows(model, zone_keys, experiment, split)
                               for experiment, split in RUNS for model in models])


def project_with_rows(tmp_path) -> dict:
    """The config of project_config with the rows of every model, run and zone saved."""
    config = project_config(tmp_path)
    save_every_run(config, "core", ["A", "C"], MODELS)
    save_every_run(config, "extra", ["B"], MODELS)
    return config


def files_under(folder: Path) -> dict[Path, bytes]:
    """Every file under a folder with its content."""
    return {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}


# The four pairs of experiment and split.

def test_the_runs_are_both_experiments_on_the_validation_days_and_then_on_the_test_days():
    assert RUNS == [("H", "validation"), ("Q", "validation"), ("H", "test"), ("Q", "test")]


# The cost table.

def test_the_cost_table_sums_the_seconds_over_the_zones_and_takes_the_highest_memory():
    zones = ["A", "C"]
    rows = pd.concat([
        result_rows("lgbm", zones, "H", "validation", seconds=[1.2, 2.34], memory=[300.4, 310.2]),
        result_rows("lgbm", zones, "Q", "validation", seconds=[10.0, 20.0], memory=[420.6, 400.0]),
        result_rows("lgbm", zones, "H", "test", seconds=[0.04, 0.05], memory=[305.0, 306.0]),
        result_rows("lgbm", zones, "Q", "test", seconds=[100.0, 23.46], memory=[410.0, 415.0]),
        result_rows("mstl", zones, "H", "validation", seconds=[7.0, 8.0], memory=[900.0, 800.0]),
    ], ignore_index=True)

    table = cost_table(rows, ["lgbm"])

    assert table.to_dict("records") == [{
        "Model": "lgbm", "H validation, s": "3.5", "Q validation, s": "30.0",
        "H test, s": "0.1", "Q test, s": "123.5", "Peak memory, MB": "421"}]


def test_the_cost_table_has_one_column_per_run_in_the_order_of_the_runs():
    table = cost_table(result_rows("naive", ["A"]), ["naive"])

    assert list(table.columns) == ["Model", "H validation, s", "Q validation, s", "H test, s",
                                   "Q test, s", "Peak memory, MB"]


def test_a_model_without_rows_for_a_run_has_an_empty_cell_there():
    rows = pd.concat([result_rows("naive", ["A", "C"], "H", "validation", seconds=2.0),
                      result_rows("naive", ["A", "C"], "H", "test", seconds=3.0),
                      result_rows("mstl", ["A", "C"], "Q", "test", seconds=4.0, memory=250.0)],
                     ignore_index=True)

    table = cost_table(rows, ["naive", "mstl"])

    assert table.to_dict("records") == [
        {"Model": "naive", "H validation, s": "4.0", "Q validation, s": "", "H test, s": "6.0",
         "Q test, s": "", "Peak memory, MB": "100"},
        {"Model": "mstl", "H validation, s": "", "Q validation, s": "", "H test, s": "",
         "Q test, s": "8.0", "Peak memory, MB": "250"}]


def test_the_rows_of_the_cost_table_are_in_the_order_of_the_models():
    rows = pd.concat([result_rows(model, ["A"]) for model in ["lgbm", "mstl", "naive"]],
                     ignore_index=True)

    assert cost_table(rows, ["naive", "lgbm", "mstl"])["Model"].tolist() == ["naive", "lgbm",
                                                                             "mstl"]


def test_the_cells_of_the_cost_table_are_written_as_they_are():
    rows = result_rows("naive", ["A", "C"], seconds=[1.0, 2.0], memory=[99.6, 80.0])

    lines = tables.to_markdown(cost_table(rows, ["naive"])).splitlines()

    assert lines[2] == "| naive | 3.0 |  |  |  | 100 |"


# The text of one zone group.

def test_the_text_starts_with_the_title_the_source_and_the_models(tmp_path):
    config = project_with_rows(tmp_path)

    lines = comparison_text(config, "core", ["A", "C"]).splitlines()

    assert lines[0] == "# Model comparison, core zones"
    assert "python -m epf.evaluation.comparison" in lines[2]
    assert "backtest_core.csv" in lines[2] and "not edited by hand" in lines[2]
    assert lines[4] == "Models: naive, mstl, lgbm."


def test_the_text_holds_the_four_blocks_of_the_tables_command_in_the_order_of_the_runs(tmp_path):
    config = project_with_rows(tmp_path)

    text = comparison_text(config, "core", ["A", "C"])

    blocks = [tables.group_text(config, "core", ["A", "C"], experiment, split, MODELS)
              for experiment, split in RUNS]
    places = [text.index(block) for block in blocks]
    assert places == sorted(places)
    assert text.index("## Relative MAE") < places[0] < places[3] < text.index("## Cost")
    assert text.count("Relative MAE, experiment") == 4


def test_the_text_defines_the_relative_mae_before_the_first_table(tmp_path):
    config = project_with_rows(tmp_path)

    text = comparison_text(config, "core", ["A", "C"])

    definition = text.index("divided by the MAE of the seasonal naive forecast on the same days")
    assert text.index("## Relative MAE") < definition < text.index("Relative MAE, experiment")
    assert "lower is better" in text


def test_the_text_shows_only_the_models_of_the_config(tmp_path):
    config = project_with_rows(tmp_path)
    save_every_run(config, "core", ["A", "C"], ["ets"])

    text = comparison_text(config, "core", ["A", "C"])

    assert "| ets |" not in text
    assert text.count("| lgbm |") == 5


def test_the_text_holds_the_cost_table_of_the_newest_rows_of_the_zones_of_the_group(tmp_path):
    config = project_config(tmp_path)
    save_every_run(config, "core", ["A", "C"], MODELS)
    save_rows(config, "core",
              result_rows("lgbm", ["A", "C"], started=SECOND_RUN, seconds=[5.0, 6.5],
                          memory=512.0),
              result_rows("lgbm", ["OLD"], seconds=1000.0, memory=9000.0))

    text = comparison_text(config, "core", ["A", "C"])

    cost = text[text.index("## Cost"):text.index("## Notes")]
    assert ("| Model | H validation, s | Q validation, s | H test, s | Q test, s | "
            "Peak memory, MB |") in cost
    assert "| naive | 2.0 | 2.0 | 2.0 | 2.0 | 100 |" in cost
    assert "| lgbm | 11.5 | 2.0 | 2.0 | 2.0 | 512 |" in cost
    assert "day loops of the zones added up" in cost
    assert "loaded once per command" in cost
    assert "highest peak of the whole process" in cost


def test_the_text_names_every_hardware_of_the_rows_once(tmp_path):
    config = project_config(tmp_path)
    save_every_run(config, "core", ["A", "C"], MODELS)
    save_rows(config, "core",
              result_rows("lgbm", ["A", "C"], started=SECOND_RUN, hardware=DESKTOP),
              result_rows("ets", ["A", "C"], hardware="Another machine"))

    text = comparison_text(config, "core", ["A", "C"])

    assert f"Hardware: {DESKTOP}; {LAPTOP}." in text.splitlines()
    assert "Another machine" not in text


def test_the_notes_of_the_config_stand_in_the_text_as_a_list(tmp_path):
    config = project_with_rows(tmp_path)

    text = comparison_text(config, "core", ["A", "C"])

    assert text.endswith("## Notes\n\n- A: the first note.\n- The second note of the config.\n")


def test_the_text_holds_no_date_of_today_and_no_start_time_of_a_run(tmp_path):
    config = project_with_rows(tmp_path)

    text = comparison_text(config, "core", ["A", "C"])

    assert str(pd.Timestamp.now(tz="UTC").year) not in text
    assert FIRST_RUN[:4] not in text


# The command, on a small project in a temporary folder.

def test_run_writes_one_file_per_zone_group_and_prints_the_text_and_the_path(tmp_path, capsys):
    config = project_with_rows(tmp_path)

    run(config)

    folder = tmp_path / "results"
    printed = capsys.readouterr().out
    for group, zone_keys in {"core": ["A", "C"], "extra": ["B"]}.items():
        path = folder / f"comparison_{group}.md"
        text = comparison_text(config, group, zone_keys)
        assert path.read_bytes() == text.encode("utf-8")
        assert text in printed
        assert f"Wrote {path}" in printed
    assert printed.index("core zones") < printed.index("extra zones")


def test_run_writes_no_file_for_a_group_without_zones(tmp_path, capsys):
    config = project_config(tmp_path)
    config["zones"] = [zone for zone in config["zones"] if zone["group"] == "core"]
    save_every_run(config, "core", ["A", "C"], MODELS)

    run(config)

    written = sorted(path.name for path in (tmp_path / "results").iterdir())
    assert written == ["backtest_core.csv", "comparison_core.md"]
    assert "extra" not in capsys.readouterr().out


def test_the_file_has_lf_line_ends(tmp_path):
    config = project_with_rows(tmp_path)

    run(config)

    content = (tmp_path / "results" / "comparison_core.md").read_bytes()
    assert b"\r" not in content
    assert content.count(b"\n") > 30
    assert content.endswith(b".\n")


def test_a_second_run_writes_the_same_bytes(tmp_path):
    config = project_with_rows(tmp_path)
    run(config)
    first = files_under(tmp_path)

    run(config)

    assert files_under(tmp_path) == first
    assert len(first) == 4


def test_run_changes_no_other_file(tmp_path):
    config = project_with_rows(tmp_path)
    before = files_under(tmp_path)

    run(config)

    after = files_under(tmp_path)
    folder = tmp_path / "results"
    assert set(after) - set(before) == {folder / "comparison_core.md",
                                        folder / "comparison_extra.md"}
    assert {path: after[path] for path in before} == before


def test_run_ends_with_an_error_that_names_a_missing_results_file_and_writes_no_file(tmp_path):
    config = project_config(tmp_path)
    save_every_run(config, "core", ["A", "C"], MODELS)
    before = files_under(tmp_path)

    with pytest.raises(SystemExit, match="backtest_extra.csv"):
        run(config)

    assert files_under(tmp_path) == before


def test_run_ends_with_an_error_that_names_a_model_without_a_row(tmp_path):
    config = project_config(tmp_path)
    save_every_run(config, "core", ["A", "C"], ["naive", "mstl"])
    save_every_run(config, "extra", ["B"], MODELS)
    before = files_under(tmp_path)

    with pytest.raises(SystemExit, match="backtest_core.csv.*lgbm"):
        run(config)

    assert files_under(tmp_path) == before


def test_the_command_reads_the_config_and_writes_the_file(tmp_path, capsys, monkeypatch):
    config = project_with_rows(tmp_path)
    monkeypatch.setattr(comparison, "load_config", lambda: config)

    comparison.main()

    assert (tmp_path / "results" / "comparison_core.md").exists()
    assert "# Model comparison, core zones" in capsys.readouterr().out


# The committed files of the repo.

def test_the_committed_file_equals_what_the_command_builds():
    config = load_config()
    path = REPO_ROOT / config["paths"]["results"] / "comparison_core.md"

    committed = path.read_text(encoding="utf-8")

    assert committed == comparison_text(config, "core", zone_groups(config)["core"])


def test_each_table_of_the_committed_file_is_what_the_tables_command_prints(capsys):
    config = load_config()
    models = config["backtest"]["test_models"]
    path = REPO_ROOT / config["paths"]["results"] / "comparison_core.md"
    committed = path.read_text(encoding="utf-8")

    for experiment, split in RUNS:
        tables.run(config, experiment, split, models)
        printed = capsys.readouterr().out.strip()

        assert printed.startswith(f"Relative MAE, experiment {experiment}, {split} days")
        assert printed in committed
