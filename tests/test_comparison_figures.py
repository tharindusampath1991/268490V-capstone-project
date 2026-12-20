"""Tests for the command that writes the two comparison figures.

They use small synthetic results rows and forecast files in a temporary
folder, no network and no data files. Three of them read the committed config
of the repo, and none of them reads a results or a forecast file of the repo.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")   # draws to memory, so no window opens

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.colors import to_hex

from epf.config import load_config, ordered_zones
from epf.data.market_time import delivery_days, hourly_index
from epf.data.splits import TEST, split_range
from epf.eda.price_plots import INK
from epf.evaluation import comparison_figures
from epf.evaluation.backtest import ACTUAL, FORECAST
from epf.evaluation.comparison import RUNS
from epf.evaluation.comparison_figures import (
    FIGURES,
    first_whole_week,
    forecast_week,
    read_run_tables,
    read_week_frames,
    relative_mae,
    run,
    week_frame,
    week_models,
    week_summary,
)
from epf.evaluation.comparison_plots import QUIET, SERIES, WEEK_LIMIT
from epf.evaluation.firmness import REFERENCE, forecast_path
from epf.evaluation.results import append_rows, results_path, write_forecasts

MARKET_TZ = "Europe/Berlin"
PNG_START = b"\x89PNG"
MODELS = [REFERENCE, "mstl", "lgbm"]
WEEK_MODELS = ["mstl", "lgbm"]
RELATIVE_MAE = {REFERENCE: 1.0, "mstl": 0.7, "lgbm": 0.5}
MODEL_SHIFT = {REFERENCE: 9.0, "mstl": 4.0, "lgbm": 2.0}   # forecast minus actual, EUR/MWh
ZONE_LEVEL = {"A": 40.0, "B": 90.0, "C": 140.0}            # mean actual price, EUR/MWh


@pytest.fixture(autouse=True)
def close_figures():
    """Close the figures a test opened."""
    yield
    plt.close("all")


def moment(day: str) -> pd.Timestamp:
    """00:00 market time on a day."""
    return pd.Timestamp(day, tz=MARKET_TZ)


def project_config(tmp_path) -> dict:
    """Core zones A and C, extra zone B, three models, two in the forecast week, test days Thu
    2025-05-08 to Sun 05-25."""
    return {
        "market": {"timezone": MARKET_TZ},
        "data": {"end": "2025-05-25"},
        "splits": {"validation_start": "2025-05-01", "test_start": "2025-05-08"},
        "paths": {"results": str(tmp_path / "results"), "forecasts": str(tmp_path / "forecasts"),
                  "figures": str(tmp_path / "figures")},
        "zones": [{"key": "B", "holiday_country": "PL", "group": "extra"},
                  {"key": "A", "holiday_country": "DE", "group": "core"},
                  {"key": "C", "holiday_country": "FR", "group": "core"}],
        "backtest": {"test_models": list(MODELS)},
        "comparison": {"week_models": list(WEEK_MODELS)},
    }


def scored_frame(start: pd.Timestamp, end: pd.Timestamp, level: float,
                 shift: float) -> pd.DataFrame:
    """A forecast file: the actual price as a daily wave on a level, the forecast a shift above."""
    index = hourly_index(start, end)
    actual = level + 20.0 * np.sin(np.arange(len(index)) * 2 * np.pi / 24)
    return pd.DataFrame({FORECAST: actual + shift, ACTUAL: actual}, index=index)


def scored_files(models: list[str], zone_keys: list[str], start: pd.Timestamp,
                 end: pd.Timestamp) -> dict[tuple[str, str], pd.DataFrame]:
    """The forecast frame of every model and zone, as firmness.read_scored returns them."""
    return {(model, zone): scored_frame(start, end, 50.0 + 10.0 * column, 1.0 + place)
            for place, model in enumerate(models) for column, zone in enumerate(zone_keys)}


def save_forecasts(config: dict, models: list[str], zone_keys: list[str]) -> None:
    """Write the forecast file of experiment H on the test days for every model and zone."""
    start, end = split_range(config, TEST)
    for place, model in enumerate(models):
        for column, zone in enumerate(zone_keys):
            frame = scored_frame(start, end, ZONE_LEVEL.get(zone, 50.0 + 10.0 * column),
                                 MODEL_SHIFT.get(model, 1.0 + place))
            write_forecasts(Path(config["paths"]["forecasts"]), model, "H", TEST, zone, frame)


def save_rows(config: dict, group: str, models: list[str], zone_keys: list[str]) -> None:
    """Save one results row per model, run and zone in the results file of a zone group."""
    rows = [{"run_started_utc": "2026-11-24T10:00:00Z", "model": model, "experiment": experiment,
             "split": split, "zone": zone, "relative_mae": RELATIVE_MAE.get(model, 0.6)}
            for experiment, split in RUNS for model in models for zone in zone_keys]
    append_rows(results_path(Path(config["paths"]["results"]), "backtest", group),
                pd.DataFrame(rows))


def project_with_files(tmp_path) -> dict:
    """The config of project_config with the results rows and forecast files of the core zones."""
    config = project_config(tmp_path)
    save_rows(config, "core", MODELS, ["A", "C"])
    save_forecasts(config, MODELS, ["A", "C"])
    return config


def files_under(folder: Path) -> dict[Path, bytes]:
    """Every file under a folder with its content."""
    return {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}


# The first whole week.

def test_the_first_whole_week_of_days_that_start_on_a_monday_is_the_first_seven_days():
    days = delivery_days(moment("2025-05-12"), moment("2025-06-01"))   # Monday, 20 days

    week = first_whole_week(days)

    assert week == days[:7]
    assert week[0][0] == moment("2025-05-12") and week[-1][1] == moment("2025-05-19")


def test_the_first_whole_week_of_days_that_start_mid_week_starts_on_the_next_monday():
    days = delivery_days(moment("2025-05-08"), moment("2025-05-26"))   # Thursday to Sunday

    week = first_whole_week(days)

    assert [start.day_name() for start, _ in week] == [
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    assert week[0][0] == moment("2025-05-12") and week[-1][1] == moment("2025-05-19")


def test_days_that_end_on_the_sunday_of_their_first_monday_hold_a_whole_week():
    days = delivery_days(moment("2025-05-08"), moment("2025-05-19"))   # Thursday to Sunday

    assert first_whole_week(days) == days[4:]


@pytest.mark.parametrize("first_day, day_after_last", [
    ("2025-05-12", "2025-05-18"),    # Monday to Saturday: six days
    ("2025-05-08", "2025-05-18"),    # Thursday to the Saturday after the first Monday
    ("2025-05-13", "2025-05-19"),    # Tuesday to Sunday: no Monday
    ("2025-05-12", "2025-05-12"),    # no day at all
])
def test_days_without_a_whole_week_from_monday_to_sunday_are_refused(first_day, day_after_last):
    days = delivery_days(moment(first_day), moment(day_after_last))

    with pytest.raises(ValueError, match="no whole week"):
        first_whole_week(days)


def test_the_week_of_the_project_config_has_seven_days_starts_on_a_monday_and_is_test_days():
    config = load_config()
    test_start, test_end = split_range(config, TEST)

    week = first_whole_week(delivery_days(test_start, test_end))

    assert len(week) == 7
    assert week[0][0].day_name() == "Monday" and week[-1][0].day_name() == "Sunday"
    assert all(end == next_start for (_, end), (next_start, _) in zip(week, week[1:]))
    assert test_start <= week[0][0] and week[-1][1] <= test_end
    assert (week[0][0] - test_start).days < 7              # no earlier Monday in the test days


# The frame of one zone and week.

def test_the_week_frame_holds_the_market_time_units_of_the_week_only():
    scored = scored_files(MODELS, ["A", "C"], moment("2025-05-08"), moment("2025-05-26"))
    start, end = moment("2025-05-12"), moment("2025-05-19")

    frame = week_frame(scored, MODELS, "C", start, end)

    assert len(frame) == 7 * 24
    assert frame.index.equals(hourly_index(start, end))
    assert str(frame.index.tz) == "UTC"


def test_the_week_frame_holds_the_actual_price_and_the_forecast_of_every_model():
    scored = scored_files(MODELS, ["A", "C"], moment("2025-05-08"), moment("2025-05-26"))
    start, end = moment("2025-05-12"), moment("2025-05-19")

    frame = week_frame(scored, MODELS, "C", start, end)

    assert list(frame.columns) == [ACTUAL, *MODELS]
    in_week = hourly_index(start, end)
    assert frame[ACTUAL].equals(scored[("lgbm", "C")].loc[in_week, ACTUAL])
    for model in MODELS:
        assert frame[model].equals(scored[(model, "C")].loc[in_week, FORECAST].rename(model))


def test_the_week_frame_of_a_week_with_a_clock_change_holds_every_hour_of_it():
    scored = scored_files(MODELS, ["A"], moment("2026-10-17"), moment("2026-11-03"))
    week = first_whole_week(delivery_days(moment("2026-10-17"), moment("2026-11-03")))
    start, end = week[0][0], week[-1][1]

    frame = week_frame(scored, MODELS, "A", start, end)

    assert (start, end) == (moment("2026-10-19"), moment("2026-10-26"))
    assert len(frame) == 7 * 24 + 1                        # Sunday 2026-10-25 has 25 hours
    days = frame.index.tz_convert(MARKET_TZ).strftime("%Y-%m-%d")
    assert days.min() == "2026-10-19" and days.max() == "2026-10-25"
    assert days.value_counts()["2026-10-25"] == 25


def test_unequal_actual_prices_of_one_zone_are_refused():
    scored = scored_files(MODELS, ["A", "C"], moment("2025-05-08"), moment("2025-05-26"))
    scored[("lgbm", "C")].iloc[100, scored[("lgbm", "C")].columns.get_loc(ACTUAL)] += 0.01

    with pytest.raises(ValueError, match="actual prices of C differ.*lgbm"):
        week_frame(scored, MODELS, "C", moment("2025-05-12"), moment("2025-05-19"))

    assert len(week_frame(scored, MODELS, "A", moment("2025-05-12"), moment("2025-05-19"))) == 168


def test_forecast_files_that_do_not_hold_the_week_are_refused():
    scored = scored_files(MODELS, ["A", "C"], moment("2025-05-08"), moment("2025-05-12"))

    with pytest.raises(ValueError, match="forecast files of C hold no market time unit"):
        week_frame(scored, MODELS, "C", moment("2025-05-12"), moment("2025-05-19"))


def test_the_week_summary_gives_the_hours_the_first_and_last_hour_and_the_empty_values():
    scored = scored_files(MODELS, ["A", "C"], moment("2025-05-08"), moment("2025-05-26"))
    file = scored[("mstl", "C")]
    file.iloc[[110, 111], file.columns.get_loc(FORECAST)] = np.nan
    weeks = {zone: week_frame(scored, MODELS, zone, moment("2025-05-12"), moment("2025-05-19"))
             for zone in ["A", "C"]}

    summary = week_summary(weeks, MARKET_TZ)

    assert summary.to_dict("records") == [
        {"Zone": "A", "hours": 168, "first_hour": "2025-05-12 00:00",
         "last_hour": "2025-05-18 23:00", "empty_values": 0},
        {"Zone": "C", "hours": 168, "first_hour": "2025-05-12 00:00",
         "last_hour": "2025-05-18 23:00", "empty_values": 2}]


# The two figures, on a small project in a temporary folder.

def test_the_relative_mae_figure_reads_the_four_runs_of_the_models_of_the_config(tmp_path):
    config = project_with_files(tmp_path)
    save_rows(config, "core", ["ets"], ["A", "C"])

    behind, figure = relative_mae(config, read_run_tables(config))

    assert list(behind) == [f"Relative MAE, experiment {experiment}, {split} days"
                            for experiment, split in RUNS]
    for table in behind.values():
        assert table["Model"].tolist() == ["lgbm", "mstl", REFERENCE]
        assert list(table.columns) == ["Model", "A", "C", "Mean"]
    assert len(figure.axes) == 4


def test_the_forecast_week_figure_shows_the_first_whole_week_of_the_test_days(tmp_path):
    config = project_with_files(tmp_path)

    behind, figure = forecast_week(config, read_week_frames(config))

    [(heading, summary)] = behind.items()
    assert heading == "Forecast week 2025-05-12 to 2025-05-18, experiment H, test days"
    assert summary["hours"].tolist() == [168, 168]
    assert "2025-05-12 to 2025-05-18" in figure.get_suptitle()


def test_the_foot_of_the_forecast_week_names_the_rule_the_days_and_the_price_axes(tmp_path):
    config = project_with_files(tmp_path)

    _, figure = forecast_week(config, read_week_frames(config))

    note = figure.get_supxlabel()
    assert "picked by the calendar" in note
    assert "first whole week from Monday to Sunday" in note
    assert "2025-05-12" in note and "2025-05-18" in note
    assert "not compared between zones" in note
    assert MARKET_TZ in note


def test_both_figures_show_the_core_zones_in_the_order_of_the_config(tmp_path):
    config = project_with_files(tmp_path)          # no file of the extra zone B

    _, first = relative_mae(config, read_run_tables(config))
    _, second = forecast_week(config, read_week_frames(config))

    assert [label.get_text() for label in first.axes[0].get_xticklabels()] == ["A", "C", "Mean"]
    assert [ax.get_title(loc="left") for ax in second.axes] == ["A", "C"]


# The models of the forecast week.

def line_colours(ax: plt.Axes) -> dict[str, str]:
    """Label to colour of every line of a panel."""
    return {line.get_label(): to_hex(line.get_color()) for line in ax.lines}


def test_the_week_models_of_the_config_are_returned_in_their_order(tmp_path):
    config = project_config(tmp_path)
    config["comparison"]["week_models"] = ["lgbm", "mstl"]

    assert week_models(config) == ["lgbm", "mstl"]


@pytest.mark.parametrize("names, message", [
    (["m1", "m2", "m3", "m4", "m5"], "1 to 4 models beside naive.*holds 5"),
    ([], "1 to 4 models beside naive.*holds 0"),
    (["mstl", "other"], "not under backtest.test_models: \\['other'\\]"),
    ([REFERENCE, "mstl"], "names naive, which the forecast week always shows"),
    (["mstl", "m1", "mstl"], "names a model more than once: \\['mstl'\\]"),
])
def test_a_week_list_that_is_too_long_empty_outside_with_naive_or_repeated_is_refused(
        tmp_path, names, message):
    config = project_config(tmp_path)
    config["backtest"]["test_models"] = [REFERENCE, "mstl", "m1", "m2", "m3", "m4", "m5"]
    config["comparison"]["week_models"] = names

    with pytest.raises(ValueError, match=message):
        week_models(config)


@pytest.mark.parametrize("comparison", [{}, None])
def test_a_config_without_a_week_list_is_refused(tmp_path, comparison):
    config = project_config(tmp_path)
    if comparison is None:
        del config["comparison"]
    else:
        config["comparison"] = comparison

    with pytest.raises(ValueError, match="The config has no comparison.week_models"):
        week_models(config)


def test_the_week_limit_is_four_models_beside_naive(tmp_path):
    config = project_config(tmp_path)
    config["backtest"]["test_models"] = [REFERENCE, "m1", "m2", "m3", "m4", "m5"]
    config["comparison"]["week_models"] = ["m1", "m2", "m3", "m4"]

    assert WEEK_LIMIT == 4
    assert week_models(config) == ["m1", "m2", "m3", "m4"]


def test_the_forecast_week_draws_naive_and_the_week_models_each_in_its_colour(tmp_path):
    config = project_with_files(tmp_path)
    config["comparison"]["week_models"] = ["lgbm"]
    forecast_path(config, "mstl", "H", TEST, "A").unlink()   # a model outside the week

    behind, figure = forecast_week(config, read_week_frames(config))

    assert [text.get_text() for text in figure.legends[0].get_texts()] == [ACTUAL, REFERENCE,
                                                                           "lgbm"]
    for ax in figure.axes:
        assert line_colours(ax) == {ACTUAL: INK, REFERENCE: QUIET, "lgbm": SERIES[1]}
    [summary] = behind.values()
    assert summary["hours"].tolist() == [168, 168]


def test_the_forecast_week_reads_the_forecast_file_of_naive(tmp_path):
    config = project_with_files(tmp_path)
    config["comparison"]["week_models"] = ["lgbm"]
    missing = forecast_path(config, REFERENCE, "H", TEST, "A")
    missing.unlink()
    before = files_under(tmp_path)

    with pytest.raises(SystemExit) as stopped:
        run(config)

    assert str(stopped.value) == f"The forecast file {missing} does not exist."
    assert files_under(tmp_path) == before


def test_the_models_of_the_week_follow_the_order_of_the_test_models(tmp_path):
    config = project_with_files(tmp_path)
    config["comparison"]["week_models"] = ["lgbm", "mstl"]

    _, first = relative_mae(config, read_run_tables(config))
    _, second = forecast_week(config, read_week_frames(config))

    assert [text.get_text() for text in second.legends[0].get_texts()] == [ACTUAL, *MODELS]
    for model in MODELS:
        assert line_colours(second.axes[0])[model] == line_colours(first.axes[0])[model]


@pytest.mark.parametrize("names, message", [
    (["mstl", "lgbm", "m3", "m4", "m5"], "comparison.week_models holds 5"),
    (["mstl", "other"], "not under backtest.test_models: ['other']"),
    ([REFERENCE, "mstl"], "names naive"),
    (["mstl", "mstl"], "more than once: ['mstl']"),
    (None, "The config has no comparison.week_models"),
])
def test_run_ends_with_one_line_and_writes_no_figure_when_the_week_list_is_refused(
        tmp_path, names, message):
    config = project_config(tmp_path)
    config["backtest"]["test_models"] = [*MODELS, "m3", "m4", "m5"]
    save_rows(config, "core", config["backtest"]["test_models"], ["A", "C"])
    save_forecasts(config, config["backtest"]["test_models"], ["A", "C"])
    if names is None:
        del config["comparison"]
    else:
        config["comparison"]["week_models"] = names
    before = files_under(tmp_path)

    with pytest.raises(SystemExit) as stopped:
        run(config)

    assert message in str(stopped.value) and "\n" not in str(stopped.value)
    assert files_under(tmp_path) == before
    assert list(tmp_path.rglob("*.png")) == []


def test_every_zone_of_the_project_config_gets_a_panel_and_every_model_a_legend_entry(tmp_path):
    config = load_config()
    config["paths"] = {**config["paths"], "results": str(tmp_path / "results"),
                       "forecasts": str(tmp_path / "forecasts")}
    zone_keys = [zone.key for zone in ordered_zones(config)]
    models = config["backtest"]["test_models"]
    save_rows(config, "core", models, zone_keys)
    save_forecasts(config, models, zone_keys)

    _, first = relative_mae(config, read_run_tables(config))
    _, second = forecast_week(config, read_week_frames(config))

    assert len(zone_keys) == 7
    assert [ax.get_title(loc="left") for ax in second.axes] == zone_keys
    for ax in first.axes:
        assert [label.get_text() for label in ax.get_xticklabels()] == [*zone_keys, "Mean"]
    assert [text.get_text() for text in first.legends[0].get_texts()] == models
    shown = [model for model in models
             if model == REFERENCE or model in config["comparison"]["week_models"]]
    assert shown[0] == REFERENCE and len(shown) == len(config["comparison"]["week_models"]) + 1
    assert [text.get_text() for text in second.legends[0].get_texts()] == [ACTUAL, *shown]
    for model in shown:
        assert line_colours(second.axes[0])[model] == line_colours(first.axes[0])[model]


# The command.

def test_run_writes_both_figures_and_changes_no_other_file(tmp_path):
    config = project_with_files(tmp_path)
    before = files_under(tmp_path)

    run(config)

    after = files_under(tmp_path)
    folder = tmp_path / "figures"
    assert set(after) - set(before) == {folder / "results_relative_mae.png",
                                        folder / "results_forecast_week.png"}
    assert all(after[path][:4] == PNG_START for path in set(after) - set(before))
    assert {path: after[path] for path in before} == before
    assert list(FIGURES) == ["results_relative_mae", "results_forecast_week"]


def test_run_prints_the_numbers_behind_each_figure_and_the_files(tmp_path, capsys):
    config = project_with_files(tmp_path)

    run(config)

    printed = capsys.readouterr().out
    assert printed.count("Relative MAE, experiment") == 4
    assert "| lgbm | 0.5000 | 0.5000 | 0.5000 |" in printed
    assert "Forecast week 2025-05-12 to 2025-05-18, experiment H, test days" in printed
    assert "| A | 168 | 2025-05-12 00:00 | 2025-05-18 23:00 | 0 |" in printed
    assert "| C | 168 | 2025-05-12 00:00 | 2025-05-18 23:00 | 0 |" in printed
    assert f"Wrote {tmp_path / 'figures' / 'results_relative_mae.png'}" in printed
    assert f"Wrote {tmp_path / 'figures' / 'results_forecast_week.png'}" in printed


def test_the_command_reads_the_config_and_writes_both_figures(tmp_path, capsys, monkeypatch):
    config = project_with_files(tmp_path)
    monkeypatch.setattr(comparison_figures, "load_config", lambda: config)

    comparison_figures.main()

    written = sorted(path.name for path in (tmp_path / "figures").iterdir())
    assert written == ["results_forecast_week.png", "results_relative_mae.png"]
    assert "===== results_forecast_week =====" in capsys.readouterr().out


def test_run_ends_with_an_error_that_names_a_missing_forecast_file(tmp_path):
    config = project_with_files(tmp_path)
    missing = forecast_path(config, "lgbm", "H", TEST, "C")
    missing.unlink()

    with pytest.raises(SystemExit) as stopped:
        run(config)

    assert str(stopped.value) == f"The forecast file {missing} does not exist."


def test_run_writes_no_figure_when_a_forecast_file_is_missing(tmp_path):
    config = project_with_files(tmp_path)
    forecast_path(config, "lgbm", "H", TEST, "C").unlink()
    before = files_under(tmp_path)

    with pytest.raises(SystemExit):
        run(config)

    assert files_under(tmp_path) == before
    assert list(tmp_path.rglob("*.png")) == []


def test_run_ends_with_one_line_and_writes_no_figure_when_the_files_of_a_zone_lack_the_week(
        tmp_path):
    config = project_with_files(tmp_path)
    before_the_week = scored_frame(moment("2025-05-08"), moment("2025-05-12"), 140.0, 2.0)
    for model in MODELS:
        write_forecasts(Path(config["paths"]["forecasts"]), model, "H", TEST, "C", before_the_week)
    before = files_under(tmp_path)

    with pytest.raises(SystemExit) as stopped:
        run(config)

    assert str(stopped.value) == "The forecast files of C hold no market time unit of the week."
    assert files_under(tmp_path) == before
    assert list(tmp_path.rglob("*.png")) == []


def test_run_ends_with_an_error_that_names_a_model_without_a_results_row(tmp_path):
    config = project_config(tmp_path)
    save_rows(config, "core", [REFERENCE, "mstl"], ["A", "C"])
    save_forecasts(config, MODELS, ["A", "C"])
    before = files_under(tmp_path)

    with pytest.raises(SystemExit, match="backtest_core.csv.*lgbm"):
        run(config)

    assert files_under(tmp_path) == before
