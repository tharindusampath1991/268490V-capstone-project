"""Tests that each comparison plot function draws its panels and writes a PNG file.

They use small synthetic tables and frames, a temporary folder and no data files.
"""

import matplotlib

matplotlib.use("Agg")   # draws to memory, so no window opens

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.colors import to_hex
from matplotlib.markers import MarkerStyle

from epf.data.market_time import hourly_index
from epf.eda.price_plots import INK
from epf.evaluation.backtest import ACTUAL
from epf.evaluation.comparison_plots import (
    DODGE,
    MARKER_GROUP,
    MARKERS,
    QUIET,
    SERIES,
    WEEK_LIMIT,
    model_colours,
    plot_forecast_week,
    plot_relative_mae,
)
from epf.evaluation.tables import relative_mae_table

MARKET_TZ = "Europe/Berlin"
PNG_START = b"\x89PNG"
REFERENCE = "ref"
MODELS = ["ref", "first", "second", "third"]
EIGHT_MODELS = [REFERENCE, *(f"model_{number}" for number in range(1, 8))]   # seven beside ref
ZONES = ["AA", "BB", "CC"]
RUNS = [("validation", "H"), ("validation", "Q"), ("test", "H"), ("test", "Q")]
WEEK_START = pd.Timestamp("2025-06-02", tz=MARKET_TZ)   # a Monday
WEEK_END = pd.Timestamp("2025-06-09", tz=MARKET_TZ)


@pytest.fixture(autouse=True)
def close_figures():
    """Close the figures a test opened."""
    yield
    plt.close("all")


def is_png(path) -> bool:
    """True when the file exists and starts like a PNG image."""
    return path.exists() and path.read_bytes()[:4] == PNG_START


def run_table(shift: float = 0.0, models: list[str] = MODELS) -> pd.DataFrame:
    """The table of one run: the reference at 1 and every other model lower, zone by zone."""
    rows = [{"model": model, "zone": zone,
             "relative_mae": 0.5 + 0.1 * place + 0.02 * column + shift}
            for place, model in enumerate(models) for column, zone in enumerate(ZONES)]
    rows = [{**row, "relative_mae": 1.0} if row["model"] == REFERENCE else row for row in rows]
    return relative_mae_table(pd.DataFrame(rows), ZONES)


def run_tables(models: list[str] = MODELS) -> dict[tuple[str, str], pd.DataFrame]:
    """One table per run, each a little higher than the one before."""
    return {run: run_table(0.01 * place, models) for place, run in enumerate(RUNS)}


def week_frames() -> dict[str, pd.DataFrame]:
    """One week of hourly prices per zone: a daily wave, and each model a little off it."""
    index = hourly_index(WEEK_START, WEEK_END)
    wave = 20.0 * np.sin(np.arange(len(index)) * 2 * np.pi / 24)
    frames = {}
    for column, zone in enumerate(ZONES):
        actual = 50.0 + 100.0 * column + wave
        frames[zone] = pd.DataFrame(
            {ACTUAL: actual, **{model: actual + 2.0 * (place + 1)
                                for place, model in enumerate(MODELS)}}, index=index)
    return frames


def colours() -> dict[str, str]:
    """The colours of the synthetic models."""
    return model_colours(MODELS, REFERENCE)


def line_of(ax: plt.Axes, label: str):
    """The one line of a panel with a label."""
    [line] = [line for line in ax.lines if line.get_label() == label]
    return line


# The colours of the models.

def test_the_reference_model_gets_the_quiet_colour_and_the_others_a_colour_by_position():
    assert colours() == {"ref": QUIET, "first": SERIES[0], "second": SERIES[1],
                         "third": SERIES[2]}


def test_the_colour_of_a_model_comes_from_its_position_and_not_from_its_name():
    renamed = model_colours(["one", "zero", "two", "three"], "zero")

    assert renamed == {"one": SERIES[0], "zero": QUIET, "two": SERIES[1], "three": SERIES[2]}


def test_more_models_than_colours_are_refused():
    models = [REFERENCE] + [f"model_{number}" for number in range(len(SERIES) + 1)]

    with pytest.raises(ValueError, match=f"{len(SERIES)} colours"):
        model_colours(models, REFERENCE)


def test_seven_models_beside_the_reference_get_seven_distinct_colours():
    by_model = model_colours(EIGHT_MODELS, REFERENCE)

    assert by_model[REFERENCE] == QUIET
    assert [by_model[model] for model in EIGHT_MODELS[1:]] == SERIES
    assert len(set(SERIES)) == 7 and QUIET not in SERIES


def test_eight_models_beside_the_reference_are_refused_with_seven_colours():
    with pytest.raises(ValueError, match="7 colours"):
        model_colours([*EIGHT_MODELS, "model_8"], REFERENCE)


def test_the_first_four_colours_and_markers_keep_their_places():
    assert SERIES[:4] == ["#2a78d6", "#eda100", "#e87ba4", "#008300"]
    assert MARKERS[:4] == ["o", "s", "^", "D"]


def test_every_colour_has_a_distinct_marker_that_matplotlib_knows():
    assert len(MARKERS) == len(SERIES) and len(set(MARKERS)) == len(MARKERS)
    for marker in MARKERS:
        MarkerStyle(marker)                                 # raises on an unknown marker


def test_the_forecast_week_shows_at_most_four_models():
    assert WEEK_LIMIT == 4


# Figure 1: the relative MAE per run.

def test_plot_relative_mae_writes_a_png(tmp_path):
    plot_relative_mae(run_tables(), REFERENCE, colours(), tmp_path / "relative_mae.png")

    assert is_png(tmp_path / "relative_mae.png")


def test_plot_relative_mae_draws_one_panel_per_run_splits_down_and_experiments_across():
    figure = plot_relative_mae(run_tables(), REFERENCE, colours())

    panels = np.array(figure.axes).reshape(2, 2)
    assert [[ax.get_title() for ax in row] for row in panels] == [
        ["Experiment H, validation days", "Experiment Q, validation days"],
        ["Experiment H, test days", "Experiment Q, test days"]]


def test_every_panel_of_the_relative_mae_figure_shows_every_zone_and_the_mean():
    figure = plot_relative_mae(run_tables(), REFERENCE, colours())

    for ax in figure.axes:
        assert [label.get_text() for label in ax.get_xticklabels()] == [*ZONES, "Mean"]


def test_a_marker_stands_at_the_value_of_the_table():
    tables = run_tables()

    figure = plot_relative_mae(tables, REFERENCE, colours())

    for ax, table in zip(figure.axes, tables.values()):
        values = table.set_index("Model").loc["second", [*ZONES, "Mean"]]
        assert line_of(ax, "second").get_ydata().tolist() == values.tolist()


def test_the_markers_of_the_models_stand_side_by_side_in_the_place_of_a_zone():
    figure = plot_relative_mae(run_tables(), REFERENCE, colours())

    ax = figure.axes[0]
    places = [line_of(ax, model).get_xdata()[0] for model in ["first", "second", "third"]]
    assert places == sorted(places) and len(set(places)) == 3
    assert all(abs(place) < 0.5 for place in places)       # all inside the place of the first zone


def test_the_markers_of_three_models_stand_the_dodge_apart():
    figure = plot_relative_mae(run_tables(), REFERENCE, colours())

    places = [line_of(figure.axes[0], model).get_xdata()[0] for model in ["first", "second", "third"]]
    assert places == pytest.approx([-DODGE, 0.0, DODGE])


def test_the_markers_of_seven_models_stay_inside_the_place_of_their_zone():
    figure = plot_relative_mae(run_tables(EIGHT_MODELS), REFERENCE,
                               model_colours(EIGHT_MODELS, REFERENCE))

    ax = figure.axes[0]
    places = [line_of(ax, model).get_xdata()[0] for model in EIGHT_MODELS[1:]]
    assert places == sorted(places) and len(set(places)) == 7
    assert all(abs(place) <= MARKER_GROUP / 2 + 1e-9 for place in places)
    assert MARKER_GROUP < 1.0                               # a gap is left between two zones


def test_the_reference_model_is_a_line_at_one_without_markers():
    figure = plot_relative_mae(run_tables(), REFERENCE, colours())

    for ax in figure.axes:
        reference = line_of(ax, REFERENCE)
        assert list(reference.get_ydata()) == [1.0, 1.0]
        assert reference.get_marker() == "None"
        assert to_hex(reference.get_color()) == QUIET


def test_the_panels_of_the_relative_mae_figure_share_the_value_axis():
    tables = run_tables()
    tables[("test", "Q")] = run_table(shift=2.0)

    figure = plot_relative_mae(tables, REFERENCE, colours())

    limits = {ax.get_ylim() for ax in figure.axes}
    assert len(limits) == 1
    assert limits.pop()[1] > 2.5


def test_seven_models_beside_the_reference_are_drawn_each_in_its_colour_and_marker():
    by_model = model_colours(EIGHT_MODELS, REFERENCE)

    figure = plot_relative_mae(run_tables(EIGHT_MODELS), REFERENCE, by_model)

    ax = figure.axes[0]
    for number, model in enumerate(EIGHT_MODELS[1:]):
        assert to_hex(line_of(ax, model).get_color()) == SERIES[number]
        assert line_of(ax, model).get_marker() == MARKERS[number]
    assert [text.get_text() for text in figure.legends[0].get_texts()] == EIGHT_MODELS


def test_a_model_without_a_value_for_a_zone_has_no_marker_there():
    tables = run_tables()
    tables[("validation", "H")].loc[tables[("validation", "H")]["Model"] == "third", "BB"] = np.nan

    figure = plot_relative_mae(tables, REFERENCE, colours())

    assert np.isnan(line_of(figure.axes[0], "third").get_ydata()[1])


# Figure 2: one week of forecasts against the actual price.

def test_plot_forecast_week_writes_a_png(tmp_path):
    plot_forecast_week(week_frames(), colours(), MARKET_TZ, "A title", "A note.",
                       tmp_path / "week.png")

    assert is_png(tmp_path / "week.png")


def test_plot_forecast_week_draws_one_panel_per_zone_in_the_order_of_the_frames():
    figure = plot_forecast_week(week_frames(), colours(), MARKET_TZ, "A title", "A note.")

    assert [ax.get_title(loc="left") for ax in figure.axes] == ZONES


def test_each_panel_of_the_forecast_week_has_its_own_price_axis():
    figure = plot_forecast_week(week_frames(), colours(), MARKET_TZ, "A title", "A note.")

    lows = [ax.get_ylim()[0] for ax in figure.axes]
    highs = [ax.get_ylim()[1] for ax in figure.axes]
    assert highs[0] < lows[1] and highs[1] < lows[2]       # the zones are 100 EUR/MWh apart


def test_a_panel_of_the_forecast_week_draws_the_actual_price_on_top_of_the_forecasts():
    frames = week_frames()

    figure = plot_forecast_week(frames, colours(), MARKET_TZ, "A title", "A note.")

    ax = figure.axes[0]
    actual = line_of(ax, ACTUAL)
    assert actual.get_ydata().tolist() == frames["AA"][ACTUAL].tolist()
    assert to_hex(actual.get_color()) == INK
    assert all(actual.get_zorder() > line_of(ax, model).get_zorder() for model in MODELS)


def test_the_day_ticks_of_the_forecast_week_stand_at_midnight_in_market_time():
    figure = plot_forecast_week(week_frames(), colours(), MARKET_TZ, "A title", "A note.")
    figure.canvas.draw()

    ax = figure.axes[-1]
    ticks = [pd.Timestamp(moment) for moment in mdates.num2date(ax.xaxis.get_majorticklocs())]
    assert all(midnight in ticks for midnight in pd.date_range(WEEK_START, periods=7, freq="D"))
    labels = [label.get_text() for label in ax.get_xticklabels()]
    assert "Mon 02 Jun" in labels and "Sun 08 Jun" in labels


def test_the_forecast_week_draws_only_the_models_of_its_colours_in_their_colours():
    full = model_colours(EIGHT_MODELS, REFERENCE)
    shown = {model: full[model] for model in ["model_6", "model_1", "model_7"]}
    frames = {zone: frame.assign(model_1=frame["first"], model_6=frame["second"],
                                 model_7=frame["third"])
              for zone, frame in week_frames().items()}

    figure = plot_forecast_week(frames, shown, MARKET_TZ, "A title", "A note.")

    ax = figure.axes[0]
    assert sorted(line.get_label() for line in ax.lines) == sorted([ACTUAL, *shown])
    assert {model: to_hex(line_of(ax, model).get_color()) for model in shown} == {
        "model_6": SERIES[5], "model_1": SERIES[0], "model_7": SERIES[6]}
    assert [text.get_text() for text in figure.legends[0].get_texts()] == [ACTUAL, *shown]


def test_a_week_with_a_clock_change_is_drawn_hour_by_hour():
    start, end = pd.Timestamp("2025-10-20", tz=MARKET_TZ), pd.Timestamp("2025-10-27", tz=MARKET_TZ)
    index = hourly_index(start, end)                        # 169 hours, the Sunday has 25
    frame = pd.DataFrame({ACTUAL: 50.0, "ref": 51.0, "first": 52.0}, index=index)

    figure = plot_forecast_week({"AA": frame}, model_colours(["ref", "first"], "ref"), MARKET_TZ,
                                "A title", "A note.")

    drawn = line_of(figure.axes[0], ACTUAL).get_xdata()
    assert len(drawn) == 169
    assert (np.diff(mdates.date2num(drawn)) > 0).all()      # no hour is drawn over another one


# Both figures.

def test_a_model_keeps_one_colour_in_both_figures():
    by_model = colours()

    first = plot_relative_mae(run_tables(), REFERENCE, by_model)
    second = plot_forecast_week(week_frames(), by_model, MARKET_TZ, "A title", "A note.")

    for model, colour in by_model.items():
        assert to_hex(line_of(first.axes[0], model).get_color()) == colour
        assert to_hex(line_of(second.axes[0], model).get_color()) == colour


def test_the_legend_of_each_figure_names_every_model():
    first = plot_relative_mae(run_tables(), REFERENCE, colours())
    second = plot_forecast_week(week_frames(), colours(), MARKET_TZ, "A title", "A note.")

    assert [text.get_text() for text in first.legends[0].get_texts()] == MODELS
    assert [text.get_text() for text in second.legends[0].get_texts()] == [ACTUAL, *MODELS]


def test_the_note_of_the_forecast_week_stands_at_the_foot_of_the_figure():
    figure = plot_forecast_week(week_frames(), colours(), MARKET_TZ, "A title", "A note.")

    assert figure.get_suptitle() == "A title"
    assert figure.get_supxlabel() == "A note."


def test_a_plot_function_writes_no_file_without_a_path(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    plot_relative_mae(run_tables(), REFERENCE, colours())
    plot_forecast_week(week_frames(), colours(), MARKET_TZ, "A title", "A note.")

    assert list(tmp_path.iterdir()) == []
