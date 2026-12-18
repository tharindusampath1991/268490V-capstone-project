"""Tests that the significance heat map and the slices bar chart draw what the spec fixes.

They use small synthetic tables, a temporary folder and no data files.
"""

import matplotlib

matplotlib.use("Agg")   # draws to memory, so no window opens

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.colors import to_hex

from epf.eda.price_plots import BLUE, SURFACE
from epf.evaluation.comparison_plots import QUIET, model_colours
from epf.evaluation.diagnostic_plots import (
    ORANGE,
    STATISTIC_LIMIT,
    axis_floor,
    plot_significance,
    plot_slices,
)
from epf.evaluation.significance import p_value_text
from epf.evaluation.slices import NAMED

PNG_START = b"\x89PNG"
ALPHA = 0.05
PAIRS = ["ref vs first", "ref vs second", "first vs second"]
ZONES = ["A", "B", "C"]
REFERENCE = "ref"
MODELS = ["ref", "first", "second"]
SLICE_ZONES = ["A", "B", "C", "D", "E"]


@pytest.fixture(autouse=True)
def close_figures():
    """Close the figures a test opened."""
    yield
    plt.close("all")


def is_png(path) -> bool:
    """True when the file exists and starts like a PNG image."""
    return path.exists() and path.read_bytes()[:4] == PNG_START


def statistic_table() -> pd.DataFrame:
    """The statistic of three pairs in three zones, two of them beyond the colour limit."""
    return pd.DataFrame([[3.0, -2.5, 7.0], [-8.0, 0.5, 2.2], [1.0, np.nan, -3.0]],
                        index=PAIRS, columns=ZONES)


def p_value_table() -> pd.DataFrame:
    """The p-values that belong to statistic_table: one empty, one exactly ALPHA."""
    return pd.DataFrame([[0.0027, 0.0124, 2e-12], [1e-15, 0.6171, 0.0278],
                         [0.3173, np.nan, ALPHA]], index=PAIRS, columns=ZONES)


def significance_panels() -> dict[str, tuple[pd.DataFrame, pd.DataFrame]]:
    """The same tables for the experiments H and Q."""
    return {"H": (statistic_table(), p_value_table()), "Q": (statistic_table(), p_value_table())}


def heat_map(path=None):
    """The heat map of significance_panels."""
    return plot_significance(significance_panels(), ALPHA, "A title", "A note.", path)


def heat_panels(figure) -> list[plt.Axes]:
    """The panels of a heat map: the axes that hold an image, not the colour bar."""
    return [ax for ax in figure.axes if ax.images]


def slice_frame(shift: float) -> pd.DataFrame:
    """The relative MAE of one zone: the reference at 1, the others below it."""
    return pd.DataFrame({"ref": 1.0, "first": [0.5 + 0.05 * place + shift for place in range(5)],
                         "second": [0.7 + 0.05 * place + shift for place in range(5)]},
                        index=NAMED)[MODELS]


def slice_panels() -> dict[str, pd.DataFrame]:
    """One frame per zone, each a little higher than the one before."""
    return {zone: slice_frame(0.01 * place) for place, zone in enumerate(SLICE_ZONES)}


def colours() -> dict[str, str]:
    """The colours of the synthetic models."""
    return model_colours(MODELS, REFERENCE)


def bar_chart(panels=None, path=None):
    """The bar chart of slice_panels."""
    return plot_slices(panels or slice_panels(), REFERENCE, colours(), "A title", "A note.", path)


def bars_of(ax: plt.Axes) -> dict[str, list]:
    """The bars of a panel by model."""
    return {container.get_label(): list(container.patches) for container in ax.containers}


# The heat map of the Diebold-Mariano test.

def test_plot_significance_writes_a_png(tmp_path):
    heat_map(tmp_path / "significance.png")

    assert is_png(tmp_path / "significance.png")


def test_the_heat_map_has_one_panel_per_experiment_titled_with_it():
    figure = heat_map()

    assert [ax.get_title() for ax in heat_panels(figure)] == ["Experiment H", "Experiment Q"]


def test_a_cell_with_a_p_value_shows_it_and_an_empty_p_value_shows_no_text():
    figure = heat_map()

    p_values = p_value_table()
    expected = {(column, row, p_value_text(p_values.iloc[row, column]))
                for row in range(len(PAIRS)) for column in range(len(ZONES))
                if not np.isnan(p_values.iloc[row, column])}
    for ax in heat_panels(figure):
        drawn = {(int(text.get_position()[0]), int(text.get_position()[1]), text.get_text())
                 for text in ax.texts}
        assert drawn == expected
        assert len(ax.texts) == len(PAIRS) * len(ZONES) - 1


def test_a_cell_never_shows_zero_and_a_tiny_p_value_shows_as_below_the_smallest():
    figure = heat_map()

    texts = [text.get_text() for text in heat_panels(figure)[0].texts]
    assert "<0.0001" in texts
    assert not any(text.strip("0.") == "" for text in texts)


def test_the_mask_holds_the_cells_at_or_above_alpha_and_without_a_p_value():
    figure = heat_map()

    for ax in heat_panels(figure):
        mask = np.ma.getmaskarray(ax.images[0].get_array())
        assert mask.tolist() == [[False, False, False], [False, True, False],
                                 [True, True, True]]


def test_a_p_value_of_exactly_alpha_is_masked():
    figure = heat_map()

    assert np.ma.getmaskarray(heat_panels(figure)[0].images[0].get_array())[2, 2]


def test_the_colour_scale_runs_from_minus_to_plus_the_limit():
    figure = heat_map()

    for ax in heat_panels(figure):
        assert ax.images[0].get_clim() == (-STATISTIC_LIMIT, STATISTIC_LIMIT)


def test_the_colours_run_from_orange_through_the_surface_to_blue():
    figure = heat_map()

    colour_map = heat_panels(figure)[0].images[0].get_cmap()
    assert to_hex(colour_map(0.0)) == ORANGE
    assert to_hex(colour_map(0.5)) == SURFACE
    assert to_hex(colour_map(1.0)) == BLUE


def test_a_statistic_beyond_the_limit_has_the_colour_of_the_limit():
    figure = heat_map()

    image = heat_panels(figure)[0].images[0]
    assert to_hex(image.to_rgba(7.0)) == to_hex(image.to_rgba(STATISTIC_LIMIT))
    assert to_hex(image.to_rgba(-8.0)) == to_hex(image.to_rgba(-STATISTIC_LIMIT))


def test_the_rows_are_the_pairs_and_the_columns_the_zones():
    figure = heat_map()

    ax = heat_panels(figure)[0]
    assert [label.get_text() for label in ax.get_yticklabels()] == PAIRS
    assert [label.get_text() for label in ax.get_xticklabels()] == ZONES


def test_a_colour_bar_names_the_statistic():
    figure = heat_map()

    [bar] = [ax for ax in figure.axes if not ax.images]
    assert "statistic" in bar.get_ylabel()


def test_the_heat_map_has_the_title_and_the_note():
    figure = heat_map()

    assert figure.get_suptitle() == "A title"
    assert figure.get_supxlabel() == "A note."


# The bar chart of the slices.

def test_plot_slices_writes_a_png(tmp_path):
    bar_chart(path=tmp_path / "slices.png")

    assert is_png(tmp_path / "slices.png")


def test_the_bar_chart_has_one_panel_per_zone_titled_with_it():
    figure = bar_chart()

    assert [ax.get_title() for ax in figure.axes] == SLICE_ZONES


def test_a_panel_has_one_bar_per_model_beside_the_reference_and_per_slice():
    figure = bar_chart()

    for ax in figure.axes:
        assert len(ax.patches) == 2 * len(NAMED)
        assert list(bars_of(ax)) == ["first", "second"]


def test_an_empty_value_draws_no_bar_and_the_other_bars_keep_their_places():
    full = bar_chart()
    panels = slice_panels()
    panels["A"].loc["holiday", "second"] = np.nan

    gap = bar_chart(panels)

    full_bars, gap_bars = bars_of(full.axes[0]), bars_of(gap.axes[0])
    assert len(gap.axes[0].patches) == 2 * len(NAMED) - 1
    assert [bar.get_x() for bar in gap_bars["first"]] == [bar.get_x() for bar in full_bars["first"]]
    assert [bar.get_x() for bar in gap_bars["second"]] == [bar.get_x()
                                                           for bar in full_bars["second"][:-1]]


def test_a_bar_below_one_reaches_from_its_value_up_to_one():
    figure = bar_chart()

    values = slice_panels()["B"]["second"].tolist()
    bars = bars_of(figure.axes[1])["second"]
    assert [bar.get_y() for bar in bars] == pytest.approx(values)
    assert [bar.get_y() + bar.get_height() for bar in bars] == pytest.approx([1.0] * len(values))


def test_a_bar_above_one_reaches_from_one_up_to_its_value():
    panels = slice_panels()
    panels["B"]["first"] = [2.0, 10.0, 143.6, 1.5, 3.0]

    figure = bar_chart(panels)

    bars = bars_of(figure.axes[1])["first"]
    assert [bar.get_y() for bar in bars] == pytest.approx([1.0] * 5)
    assert [bar.get_y() + bar.get_height() for bar in bars] == pytest.approx(
        [2.0, 10.0, 143.6, 1.5, 3.0])


def test_the_value_axis_of_every_panel_is_logarithmic_and_shared():
    panels = slice_panels()
    panels["E"]["first"] = [0.2, 150.0, 1.0, 1.0, 1.0]

    figure = bar_chart(panels)

    assert {ax.get_yscale() for ax in figure.axes} == {"log"}
    limits = {ax.get_ylim() for ax in figure.axes}
    assert len(limits) == 1
    low, high = limits.pop()
    assert low <= 0.2 and high > 150.0                     # every bar inside the axis


@pytest.mark.parametrize("smallest, floor", [
    (0.228, 0.2), (0.32, 0.2), (0.5, 0.2), (0.51, 0.5), (3.0, 0.5), (1.0, 0.5), (0.2, 0.1),
    (0.05, 0.02),
])
def test_the_axis_floor_is_the_next_one_two_five_step_below_the_value_and_below_one(smallest,
                                                                                   floor):
    assert axis_floor(smallest) == pytest.approx(floor)


def test_the_value_axis_starts_at_the_step_below_the_smallest_drawn_value():
    panels = slice_panels()
    panels["C"].loc["spike", "second"] = 0.228

    figure = bar_chart(panels)

    assert [ax.get_ylim()[0] for ax in figure.axes] == pytest.approx([0.2] * len(SLICE_ZONES))


def test_the_value_axis_starts_below_one_when_no_value_is_below_one():
    panels = {zone: frame.assign(first=2.0, second=3.0) for zone, frame in slice_panels().items()}

    figure = bar_chart(panels)

    assert [ax.get_ylim()[0] for ax in figure.axes] == pytest.approx([0.5] * len(SLICE_ZONES))
    assert all(ax.get_ylim()[1] > 3.0 for ax in figure.axes)


def test_every_panel_has_the_same_places_also_one_whose_last_slice_is_empty():
    panels = slice_panels()
    panels["B"].loc["holiday", ["first", "second"]] = np.nan

    figure = bar_chart(panels)

    assert {ax.get_xlim() for ax in figure.axes} == {(-0.5, len(NAMED) - 0.5)}


def test_the_value_labels_are_plain_numbers_and_not_powers_of_ten():
    panels = slice_panels()
    panels["E"]["first"] = [0.2, 150.0, 1.0, 1.0, 1.0]
    figure = bar_chart(panels)
    figure.canvas.draw()

    labels = [label.get_text() for label in figure.axes[0].get_yticklabels()
              if label.get_text()]
    assert "1" in labels and "10" in labels and "100" in labels
    assert not any("^" in label or "$" in label or "e" in label for label in labels)


@pytest.mark.parametrize("value", [0.0, -0.5])
def test_a_value_of_zero_or_below_draws_no_bar_and_the_other_bars_keep_their_places(value):
    full = bar_chart()
    panels = slice_panels()
    panels["A"].loc["holiday", "second"] = value

    gap = bar_chart(panels)

    full_bars, gap_bars = bars_of(full.axes[0]), bars_of(gap.axes[0])
    assert len(gap.axes[0].patches) == 2 * len(NAMED) - 1
    assert [bar.get_x() for bar in gap_bars["first"]] == [bar.get_x() for bar in full_bars["first"]]
    assert [bar.get_x() for bar in gap_bars["second"]] == [bar.get_x()
                                                           for bar in full_bars["second"][:-1]]


def test_the_reference_is_a_line_at_one_and_no_bar():
    figure = bar_chart()

    for ax in figure.axes:
        [line] = [line for line in ax.lines if line.get_label() == REFERENCE]
        assert list(line.get_ydata()) == [1.0, 1.0]
        assert to_hex(line.get_color()) == QUIET
        assert REFERENCE not in bars_of(ax)


def test_a_bar_has_the_colour_of_its_model():
    figure = bar_chart()

    for model, bars in bars_of(figure.axes[0]).items():
        assert {to_hex(bar.get_facecolor()) for bar in bars} == {colours()[model]}


def test_the_places_are_the_five_slices():
    figure = bar_chart()

    for ax in figure.axes:
        assert [label.get_text() for label in ax.get_xticklabels()] == NAMED


def test_the_panels_of_the_bar_chart_share_the_value_axis():
    panels = slice_panels()
    panels["E"]["first"] = 3.0

    figure = bar_chart(panels)

    limits = {ax.get_ylim() for ax in figure.axes}
    assert len(limits) == 1
    assert limits.pop()[1] > 3.0


def test_the_bar_chart_has_one_legend_that_names_every_model():
    figure = bar_chart()

    assert len(figure.legends) == 1
    assert [text.get_text() for text in figure.legends[0].get_texts()] == MODELS


def test_the_bar_chart_has_the_title_and_the_note():
    figure = bar_chart()

    assert figure.get_suptitle() == "A title"
    assert figure.get_supxlabel() == "A note."


def test_a_plot_function_writes_no_file_without_a_path(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    heat_map()
    bar_chart()

    assert list(tmp_path.iterdir()) == []
