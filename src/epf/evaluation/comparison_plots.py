"""The two comparison figures, one function per figure.

Every function takes frames that epf.evaluation.comparison_figures prepared.
It returns the figure and writes a PNG when a path is given.

A model has one colour in both figures. model_colours gives the colours by
the position of a model in a list, not by its name: the reference model gets
a quiet grey, and the other models the colours of SERIES in their order. The
forecast week draws the reference and at most WEEK_LIMIT other models, each
in the colour that the full list gives it. The labels are the model names of the config.

Relative MAE has no unit. Prices are in EUR/MWh. The index of a week frame is
UTC, and the days of the time axis are days in market time.
"""

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from epf.eda.price_plots import GRID, INK, INK_SOFT, SURFACE, UNIT, _finish, _panels
from epf.evaluation.backtest import ACTUAL
from epf.evaluation.tables import MODEL

# Models beside the reference, fixed order. The last three were picked with the validator of
# the dataviz skill against the first four, QUIET, INK and SURFACE.
SERIES = ["#2a78d6", "#eda100", "#e87ba4", "#008300", "#00b894", "#703a86", "#c83122"]
MARKERS = ["o", "s", "^", "D", "v", "P", "X"]           # one shape per colour of SERIES
QUIET = "#898781"                                       # the reference model
WEEK_LIMIT = 4        # most models beside the reference in the forecast week figure
RUN_WIDTH = 5.6       # inches of the relative MAE figure per column of panels
RUN_HEIGHT = 3.4      # inches per row of panels
WEEK_WIDTH = 11.0     # inches, the forecast week figure with its legend
WEEK_HEIGHT = 2.0     # inches per zone
DODGE = 0.18          # distance between the markers of two models, in places of a zone
MARKER_GROUP = 0.8    # the most room that the markers of one place take, in places
MARKER_SIZE = 7       # points
FORECAST_WIDTH = 1.2  # points
ACTUAL_WIDTH = 1.8
ON_TOP = 3            # above the forecast lines, which matplotlib draws at 2
DAY_LABEL = "%a %d %b"


def model_colours(models: list[str], reference: str) -> dict[str, str]:
    """Give every model its colour by its position in the list.

    Input: the model names in the order of the legend, and the name of the
        reference model.
    Output: model name to colour, in the order of the input. The reference
        gets QUIET. The other models get the colours of SERIES in their order.
    Raises ValueError when there are more other models than colours, because
        no colour is used for two models.
    """
    others = [model for model in models if model != reference]
    if len(others) > len(SERIES):
        raise ValueError(f"The figures have {len(SERIES)} colours for the models beside "
                         f"{reference}, and the list holds {len(others)}: {others}.")
    by_model = dict(zip(others, SERIES))
    return {model: by_model.get(model, QUIET) for model in models}


def plot_relative_mae(tables: dict[tuple[str, str], pd.DataFrame], reference: str,
                      colours: dict[str, str], path: Path | None = None) -> Figure:
    """Draw the relative MAE of every model per zone, one panel per run.

    Input: one table per run as tables.group_table returns it, keyed by
        (split, experiment), the name of the reference model and the colours
        of model_colours. Every model of the colours has a row in every table.
    The splits go down and the experiments across. A panel shows every zone
        and the mean, with one marker per model. The reference model is the
        line at 1. All panels share the value axis.
    """
    splits = list(dict.fromkeys(split for split, _ in tables))
    experiments = list(dict.fromkeys(experiment for _, experiment in tables))
    figure, axes = _panels(len(splits), len(experiments),
                           (RUN_WIDTH * len(experiments), RUN_HEIGHT * len(splits)), sharey=True)
    for row, split in enumerate(splits):
        for column, experiment in enumerate(experiments):
            _draw_run(axes[row][column], tables[(split, experiment)], reference, colours)
            axes[row][column].set_title(f"Experiment {experiment}, {split} days")
        axes[row][0].set_ylabel("Relative MAE")
    _legend(figure, axes[0][0], list(colours))
    note = (f"Relative MAE: the MAE of a model divided by the MAE of {reference} on the same "
            f"days. Lower is better.\nThe line at 1 is {reference}. Mean is the mean over the "
            f"zones.")
    return _finish(figure, "Relative MAE by zone and model", path, note)


def plot_forecast_week(weeks: dict[str, pd.DataFrame], colours: dict[str, str], market_tz: str,
                       title: str, note: str, path: Path | None = None) -> Figure:
    """Draw the actual price and the forecast of every model over one week, one panel per zone.

    Input: per zone a frame with a UTC index, the column actual and one
        column per model, in EUR/MWh, then the colours of the models to draw,
        taken from model_colours, the market time zone, the figure title and
        a note for the foot. Only the models of the colours are drawn.
    The panels stand in the order of the zones. Every panel has its own
        price axis. The day lines and the day labels are at 00:00 market
        time. The actual price is drawn on top of the forecasts.
    """
    figure, axes = _panels(len(weeks), 1, (WEEK_WIDTH, WEEK_HEIGHT * len(weeks)), sharex=True)
    for ax, (zone, frame) in zip(axes[:, 0], weeks.items()):
        for model, colour in colours.items():
            ax.plot(frame.index, frame[model], color=colour, linewidth=FORECAST_WIDTH, label=model)
        ax.plot(frame.index, frame[ACTUAL], color=INK, linewidth=ACTUAL_WIDTH, label=ACTUAL,
                zorder=ON_TOP)
        ax.set_title(zone, loc="left", fontsize=10)
        ax.grid(axis="x", color=GRID, linewidth=0.8)
        ax.margins(x=0)
    axes[-1, 0].xaxis.set_major_locator(mdates.DayLocator(tz=market_tz))
    axes[-1, 0].xaxis.set_major_formatter(mdates.DateFormatter(DAY_LABEL, tz=market_tz))
    figure.supylabel(f"Price, {UNIT}", fontsize=9, color=INK_SOFT)
    _legend(figure, axes[0, 0], [ACTUAL, *colours])
    return _finish(figure, title, path, note)


def _draw_run(ax: plt.Axes, table: pd.DataFrame, reference: str, colours: dict[str, str]) -> None:
    """Draw one run: the reference as the line at 1 and one marker per other model and column.

    The columns of the table beside Model are the places of the axis: the
    zones, then the mean. The markers of the models stand side by side in a
    place, DODGE apart, or closer when they would take more room than
    MARKER_GROUP. A thin line sets the mean apart from the zones.
    """
    values = table.set_index(MODEL)
    places = np.arange(len(values.columns))
    others = [model for model in colours if model != reference]
    step = min(DODGE, MARKER_GROUP / max(len(others) - 1, 1))
    ax.axhline(1.0, color=colours[reference], linewidth=1.5, label=reference)
    for number, model in enumerate(others):
        shift = (number - (len(others) - 1) / 2) * step
        ax.plot(places + shift, values.loc[model].to_numpy(dtype=float), linestyle="none",
                marker=MARKERS[number], markersize=MARKER_SIZE, color=colours[model],
                markeredgecolor=SURFACE, markeredgewidth=1.0, label=model)
    ax.axvline(places[-1] - 0.5, color=GRID, linewidth=0.8)
    ax.set_xticks(places, values.columns)


def _legend(figure: Figure, ax: plt.Axes, labels: list[str]) -> None:
    """Write one legend right of the panels: the lines of one panel, in the order of the labels."""
    drawn = {line.get_label(): line for line in ax.lines}
    figure.legend(handles=[drawn[label] for label in labels], labels=labels,
                  loc="outside right upper", frameon=False, fontsize=9, labelcolor=INK_SOFT)
