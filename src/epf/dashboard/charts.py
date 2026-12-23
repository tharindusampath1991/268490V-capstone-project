"""The chart of the dashboard: the forecast of one zone on one delivery day.

forecast_figure draws the frame that a loader of epf.dashboard.loaders
returned. It reads no file, writes none and never shows the figure: the page
does that. The figure is made through pyplot, which keeps it until it is
closed, so the page also closes it. point_forecast gives the line of the
chart, the same series that the page hands to the cheapest hours function.

A price holds for a whole market time unit, so every line and band is drawn as
steps: a flat part over each unit, from its start to its end.

Prices are in EUR/MWh. The index of the frame and the picked units are UTC.
The time axis shows market time, from 00:00 to 24:00 of the delivery day, which
has 23 or 25 hours on a clock-change day.
"""

from datetime import timedelta

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure

from epf.eda.price_plots import INK, INK_SOFT, UNIT, _finish, _panels
from epf.evaluation.backtest import ACTUAL, FORECAST
from epf.evaluation.comparison_plots import ACTUAL_WIDTH, ON_TOP
from epf.evaluation.quantiles import intervals
from epf.evaluation.widening import interval_percent
from epf.live.window import day_bounds

QUANTILE = "quantile_"    # a quantile column: this text, then its level
MEDIAN = 0.5              # the level that point_forecast takes when the frame has no forecast
WIDTH = 9.0               # inches
HEIGHT = 4.2
LINE_WIDTH = 2.0          # points
BAND_ALPHA = 0.15         # the widest band. The next band has twice this, and so on.
SHADE = "#d9d8d2"         # the cheapest units: a grey that is no model colour and no grid line
BEHIND = 0                # below the grid lines, which matplotlib draws at 0.5, and the bands at 1
HOUR = timedelta(hours=1)
TICK_HOURS = 3            # hours between two ticks of the time axis
HOUR_LABEL = "%H:%M"
DAY_END = "24:00"         # the label of the last tick, where HOUR_LABEL would give 00:00


def forecast_figure(frame: pd.DataFrame, picked: pd.DatetimeIndex, title: str, market_tz: str,
                    colour: str) -> Figure:
    """Draw the forecast of one delivery day, with its bands and the cheapest units.

    Input: a frame with a UTC index, one row per market time unit of the day,
        in EUR/MWh, the cheapest units in UTC, the title, the market time
        zone and the colour of the model.
    Output: a figure with one panel. The line is the column forecast when the
        frame has it, else the median quantile column. Every pair of quantile
        columns is a filled band, the widest below. The actual price is a
        second line when the frame has the column actual with a value. Every
        picked unit is one shaded column behind the bands and the lines. The
        legend is one row under the time axis. The figure is not shown and
        not saved. It is made through pyplot, so the caller closes it with
        plt.close(figure) after showing it.
    Raises KeyError when the frame has neither a forecast nor a median
        column, or when a picked unit is no row of the frame. Both are
        looked up before the figure is made, so an error leaves no open
        figure.
    """
    unknown = picked.difference(frame.index)
    if len(unknown) > 0:
        raise KeyError(f"These picked units are no rows of the frame: {list(unknown)}.")
    start, end = day_bounds(frame.index[0].tz_convert(market_tz).date(), market_tz)
    step = _unit_step(frame.index)
    steps = _as_steps(frame, start, end, step)
    line = point_forecast(steps)
    figure, axes = _panels(1, 1, (WIDTH, HEIGHT))
    ax = axes[0, 0]
    label = "Forecast" if line.name == FORECAST else "Median forecast"
    ax.plot(steps.index, line, color=colour, linewidth=LINE_WIDTH, label=label)
    if ACTUAL in steps and steps[ACTUAL].notna().any():
        ax.plot(steps.index, steps[ACTUAL], color=INK, linewidth=ACTUAL_WIDTH,
                label="Actual price", zorder=ON_TOP)
    _draw_bands(ax, steps, quantile_columns(steps), colour)
    _shade_units(ax, picked, step)
    _time_axis(ax, start, end)
    ax.set_ylabel(f"Price, {UNIT}")
    figure.legend(loc="outside lower center", ncols=len(ax.get_legend_handles_labels()[1]),
                  frameon=False, fontsize=9, labelcolor=INK_SOFT)
    return _finish(figure, title, None)


def point_forecast(frame: pd.DataFrame) -> pd.Series:
    """Return the point forecast of a frame: the line of the chart.

    Input: a frame that a loader of epf.dashboard.loaders returned, with a
        UTC index and prices in EUR/MWh.
    Output: the column forecast when the frame has it, else the median
        quantile column, as a live forecast has it. The series keeps the
        name of its column and the index of the frame.
    Raises KeyError when the frame has neither of the two columns.
    """
    if FORECAST in frame:
        return frame[FORECAST]
    return frame[quantile_columns(frame)[MEDIAN]]


def quantile_columns(frame: pd.DataFrame) -> dict[float, str]:
    """Return the quantile columns of a frame by their level, the lowest level first.

    Input: a frame. A quantile column is named quantile_ and then its level,
        such as quantile_0.05.
    Output: level to column name. Empty when the frame has no such column.
    """
    by_level = {float(name.removeprefix(QUANTILE)): name
                for name in frame.columns if name.startswith(QUANTILE)}
    return dict(sorted(by_level.items()))


def _unit_step(index: pd.DatetimeIndex) -> timedelta:
    """Return the length of one market time unit.

    Input: the units of one delivery day in UTC, sorted.
    Output: the smallest gap between two units, and at most one hour. A frame
        of one row shows no gap and gives one hour.
    """
    return min([HOUR, *(index[1:] - index[:-1])])


def _as_steps(frame: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp,
              step: timedelta) -> pd.DataFrame:
    """Return the frame with two rows per unit of the day: its start and its end.

    Input: the frame with a UTC index, the start and the end of the delivery
        day in market time, and the length of a unit.
    Output: a frame with a UTC index and the same columns. Both rows of a
        unit hold its prices, so a line through them is flat over the unit.
        A unit without a row in the frame gets empty prices, so it leaves a
        gap and the unit before it keeps its own width.
    """
    units = pd.date_range(start, end, freq=step, inclusive="left").tz_convert("UTC")
    steps = frame.reindex(units.repeat(2))
    steps.index = units.append(units + step).sort_values()
    return steps


def _draw_bands(ax: plt.Axes, steps: pd.DataFrame, columns: dict[float, str],
                colour: str) -> None:
    """Fill the band between each level and its mirror, the widest band first.

    Input: the panel, the frame of _as_steps, its quantile columns by level
        and the colour of the model. The lowest level pairs with the highest,
        the next lowest with the next highest. A median has no partner.
    Output: nothing. A band is named after the share it should hold, such as
        90% range. A narrower band is drawn later and less clear, so it
        lies on top and is darker.
    """
    widest_first = reversed(intervals(list(columns)))
    for number, (low, high) in enumerate(widest_first, start=1):
        ax.fill_between(steps.index, steps[columns[low]], steps[columns[high]], color=colour,
                        alpha=BAND_ALPHA * number, linewidth=0,
                        label=f"{interval_percent(low, high)}% range")


def _shade_units(ax: plt.Axes, picked: pd.DatetimeIndex, step: timedelta) -> None:
    """Shade the picked units: one column per unit, as high as the panel, behind everything.

    Input: the panel, the picked units in UTC and the length of a unit.
    Output: nothing. The columns share one entry of the legend.
    """
    for number, unit in enumerate(picked):
        ax.axvspan(unit, unit + step, color=SHADE, linewidth=0, zorder=BEHIND,
                   label="Cheapest times" if number == 0 else None)


def _time_axis(ax: plt.Axes, start: pd.Timestamp, end: pd.Timestamp) -> None:
    """Set the time axis to market time, from 00:00 to 24:00 of the delivery day.

    Input: the panel, whose lines stand on UTC times, and the start and the
        end of the delivery day in market time.
    Output: nothing. A tick stands at every third hour of the day in market
        time, with its hour and minute as the label, and at the end of the
        day. The label of the axis names the time zone by its abbreviation,
        and both abbreviations on a clock-change day, in their order.
    """
    hours = pd.date_range(start, end, freq=HOUR)
    ticks = hours[hours.hour % TICK_HOURS == 0]
    ax.set_xticks(ticks, [*ticks[:-1].strftime(HOUR_LABEL), DAY_END])
    ax.set_xlim(start, end)
    clocks = " and ".join(hours[:-1].strftime("%Z").unique())
    ax.set_xlabel(f"Hour of day (local time, {clocks})")
