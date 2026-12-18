"""The significance heat map and the slices bar chart, one function per figure.

Every function takes frames that epf.evaluation.diagnostic_figures prepared
from the CSV files of the significance and the slices command. It returns
the figure and writes a PNG when a path is given.

The heat map colours the Diebold-Mariano statistic on a scale from ORANGE at
minus STATISTIC_LIMIT through SURFACE at zero to BLUE at plus STATISTIC_LIMIT.
A cell with a p-value at or above alpha, or without a p-value, is masked and
keeps the colour of the panel. The text of a cell is its p-value, written by
significance.p_value_text. The statistic and the relative MAE have no unit.
"""

import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, LogLocator, NullLocator

from epf.eda.price_plots import (
    BLUE,
    GRID,
    INK,
    INK_SOFT,
    SURFACE,
    _finish,
    _label_rows,
    _panels,
    _zone_panels,
)
from epf.evaluation.significance import p_value_text

STATISTIC_LIMIT = 5.0
ORANGE = "#eb6834"      # the colour that src/epf/architecture.py uses
COLOUR_STEPS = 257      # odd, so that a statistic of zero has a step of its own: SURFACE
HEAT_WIDTH = 6.4        # inches per experiment panel, the pair labels included
HEAT_ROW = 0.42         # inches per pair
HEAT_BASE = 2.2         # inches for the title, the zone labels and the note
CELL_TEXT_SIZE = 7      # points
BAR_GROUP = 0.8         # the width of the bars of one slice together, in places
BAR_EDGE = 0.6          # points, the surface gap between two bars
LOG_STEPS = (1.0, 2.0, 5.0)   # the value labels in every power of ten: 1, 2, 5, 10, 20, 50


def plot_significance(panels: dict[str, tuple[pd.DataFrame, pd.DataFrame]], alpha: float,
                      title: str, note: str, path: Path | None = None) -> Figure:
    """Draw the Diebold-Mariano test of every pair and zone, one panel per experiment.

    Input: experiment to (statistic table, p-value table). Both tables have
        the pair labels as index and the zone keys as columns. Then the
        level alpha, the figure title and a note for the foot.
    The panels stand side by side and share the pair axis. A colour bar
        names the statistic.
    """
    rows = len(next(iter(panels.values()))[0])
    figure, axes = _panels(1, len(panels), (HEAT_WIDTH * len(panels), HEAT_ROW * rows + HEAT_BASE),
                           grid=False, sharey=True)
    colour_map = LinearSegmentedColormap.from_list("orange_blue", [ORANGE, SURFACE, BLUE],
                                                   N=COLOUR_STEPS)
    for ax, (experiment, (statistic, p_value)) in zip(axes[0], panels.items()):
        image = _draw_heat(ax, statistic, p_value, alpha, colour_map)
        ax.set_title(f"Experiment {experiment}")
    bar = figure.colorbar(image, ax=axes[0].tolist(), extend="both", shrink=0.8, pad=0.02)
    bar.set_label("Diebold-Mariano statistic", color=INK_SOFT)
    bar.outline.set_visible(False)
    return _finish(figure, title, path, note)


def plot_slices(panels: dict[str, pd.DataFrame], reference: str, colours: dict[str, str],
                title: str, note: str, path: Path | None = None) -> Figure:
    """Draw the relative MAE of every model per slice, one panel per zone.

    Input: zone to a frame with the slices as index and the models as
        columns, relative MAE. Then the name of the reference model, the
        colours of comparison_plots.model_colours, the figure title and a
        note for the foot.
    The panels stand in the order of the zones, at most MAX_COLUMNS in a
        row, and share a logarithmic value axis. The reference is the line
        at 1, and every bar starts there. The axis starts at axis_floor of
        the smallest drawn value. Its upper end is left to matplotlib. Every
        panel has the same places, so a slice stands at the same place in
        every panel.
    """
    figure, axes = _zone_panels(len(panels), sharey=True)
    for ax, (zone, frame) in zip(axes, panels.items()):
        _draw_slices(ax, frame, reference, colours)
        ax.set_title(zone)
    others = [model for model in colours if model != reference]
    values = pd.concat([frame[others] for frame in panels.values()]).to_numpy(dtype=float)
    drawn = values[values > 0]
    axes[0].set_ylim(bottom=axis_floor(drawn.min() if drawn.size else 1.0))
    _label_rows(axes, "Relative MAE")
    handles = [plt.Line2D([], [], color=colour, linewidth=1.5) if model == reference
               else Patch(color=colour) for model, colour in colours.items()]
    figure.legend(handles=handles, labels=list(colours), loc="outside right upper",
                  frameon=False, fontsize=9, labelcolor=INK_SOFT)
    return _finish(figure, title, path, note)


def axis_floor(smallest: float) -> float:
    """Return the lower end of the value axis of the bar chart.

    Input: the smallest relative MAE that draws a bar, above zero.
    Output: the largest step of LOG_STEPS times a power of ten that lies
        strictly below both that value and 1, so that a labelled grid line
        stands under the lowest bar and the line at 1 is never on the edge.
        0.228 gives 0.2, 0.5 gives 0.2, 3.0 gives 0.5.
    """
    limit = min(smallest, 1.0)
    power = math.floor(math.log10(limit))
    steps = [step * 10.0 ** exponent for exponent in (power - 1, power) for step in LOG_STEPS]
    return max(step for step in steps if step < limit)


def _draw_heat(ax: plt.Axes, statistic: pd.DataFrame, p_value: pd.DataFrame, alpha: float,
               colour_map: LinearSegmentedColormap):
    """Draw one heat map panel: the masked statistic as colour and the p-values as text.

    Returns the image, for the colour bar.
    """
    masked = p_value.isna() | (p_value >= alpha)
    values = np.ma.masked_array(statistic.to_numpy(dtype=float), mask=masked.to_numpy())
    image = ax.imshow(values, cmap=colour_map, vmin=-STATISTIC_LIMIT, vmax=STATISTIC_LIMIT,
                      aspect="auto")
    for row in range(len(p_value.index)):
        for column in range(len(p_value.columns)):
            text = p_value_text(p_value.iloc[row, column])
            if text:
                ax.text(column, row, text, ha="center", va="center", fontsize=CELL_TEXT_SIZE,
                        color=INK)
    ax.set_xticks(range(len(p_value.columns)), p_value.columns)
    ax.set_yticks(range(len(p_value.index)), p_value.index)
    ax.set_xticks(np.arange(len(p_value.columns) + 1) - 0.5, minor=True)
    ax.set_yticks(np.arange(len(p_value.index) + 1) - 0.5, minor=True)
    ax.grid(which="minor", color=GRID, linewidth=1.0)
    ax.tick_params(which="minor", length=0)
    ax.tick_params(which="major", length=0)
    return image


def _draw_slices(ax: plt.Axes, frame: pd.DataFrame, reference: str,
                 colours: dict[str, str]) -> None:
    """Draw one zone: one bar per model beside the reference and slice, and the line at 1.

    The value axis is logarithmic. A bar reaches from 1 to its value, down
    for a value below 1. The bars of a slice stand side by side in its
    place, each model in the same position in every place. An empty value,
    and a value of zero or below, which a log axis cannot show, draw no bar.
    The value labels are plain numbers: 0.5, 1, 2, 5, 10 and so on.
    """
    places = np.arange(len(frame.index))
    others = [model for model in colours if model != reference]
    width = BAR_GROUP / len(others)
    ax.set_yscale("log")
    for number, model in enumerate(others):
        shift = (number - (len(others) - 1) / 2) * width
        values = frame[model].to_numpy(dtype=float)
        drawn = values > 0
        ax.bar(places[drawn] + shift, np.abs(values[drawn] - 1.0), width=width,
               bottom=np.minimum(values[drawn], 1.0), color=colours[model], edgecolor=SURFACE,
               linewidth=BAR_EDGE, label=model)
    ax.axhline(1.0, color=colours[reference], linewidth=1.5, label=reference)
    ax.yaxis.set_major_locator(LogLocator(subs=LOG_STEPS))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.set_xticks(places, frame.index)
    ax.set_xlim(-0.5, len(places) - 0.5)
