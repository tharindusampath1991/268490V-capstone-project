"""The chart of the dashboard: the forecast of one zone on one delivery day.

forecast_figure draws the frame that a loader of epf.dashboard.loaders
returned. It reads no file, writes none and never shows the figure: the page
does that. The figure is made through pyplot, which keeps it until it is
closed, so the page also closes it. point_forecast gives the line of the
chart, the same series that the page hands to the cheapest hours function.

Prices are in EUR/MWh. The index of the frame and the picked units are UTC.
The time axis shows market time, so the ticks stand at hours of the delivery
day, which has 23 or 25 hours on a clock-change day.
"""

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure

from epf.eda.price_plots import INK, INK_SOFT, SURFACE, UNIT, _finish, _panels
from epf.evaluation.backtest import ACTUAL, FORECAST
from epf.evaluation.comparison_plots import ACTUAL_WIDTH, ON_TOP
from epf.evaluation.quantiles import intervals
from epf.evaluation.widening import interval_percent

QUANTILE = "quantile_"    # a quantile column: this text, then its level
MEDIAN = 0.5              # the level that point_forecast takes when the frame has no forecast
WIDTH = 9.0               # inches
HEIGHT = 4.2
LINE_WIDTH = 2.0          # points
MARKER_SIZE = 8
BAND_ALPHA = 0.15         # the widest band. The next band has twice this, and so on.
TICK_HOURS = 3            # hours between two ticks of the time axis
HOUR_LABEL = "%H:%M"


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
        picked unit is one marker on the line. The figure is not shown and
        not saved. It is made through pyplot, so the caller closes it with
        plt.close(figure) after showing it.
    Raises KeyError when the frame has neither a forecast nor a median
        column, or when a picked unit is no row of the frame. Both are
        looked up before the figure is made, so an error leaves no open
        figure.
    """
    line = point_forecast(frame)
    cheapest = line.loc[picked]
    figure, axes = _panels(1, 1, (WIDTH, HEIGHT))
    ax = axes[0, 0]
    _draw_bands(ax, frame, quantile_columns(frame), colour)
    label = "Forecast" if line.name == FORECAST else "Median forecast"
    ax.plot(frame.index, line, color=colour, linewidth=LINE_WIDTH, label=label)
    if ACTUAL in frame and frame[ACTUAL].notna().any():
        ax.plot(frame.index, frame[ACTUAL], color=INK, linewidth=ACTUAL_WIDTH,
                label="Actual price", zorder=ON_TOP)
    if len(cheapest) > 0:
        ax.plot(cheapest.index, cheapest, linestyle="none", marker="o", markersize=MARKER_SIZE,
                color=colour, markeredgecolor=SURFACE, markeredgewidth=1.5,
                label="Cheapest units", zorder=ON_TOP + 1)
    _time_axis(ax, market_tz)
    ax.set_ylabel(f"Price, {UNIT}")
    figure.legend(loc="outside right upper", frameon=False, fontsize=9, labelcolor=INK_SOFT)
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


def _draw_bands(ax: plt.Axes, frame: pd.DataFrame, columns: dict[float, str],
                colour: str) -> None:
    """Fill the band between each level and its mirror, the widest band first.

    Input: the panel, the frame, its quantile columns by level and the colour
        of the model. The lowest level pairs with the highest, the next
        lowest with the next highest. A median has no partner.
    Output: nothing. A band is named after the share it should hold, such as
        90% interval. A narrower band is drawn later and less clear, so it
        lies on top and is darker.
    """
    widest_first = reversed(intervals(list(columns)))
    for number, (low, high) in enumerate(widest_first, start=1):
        ax.fill_between(frame.index, frame[columns[low]], frame[columns[high]], color=colour,
                        alpha=BAND_ALPHA * number, linewidth=0,
                        label=f"{interval_percent(low, high)}% interval")


def _time_axis(ax: plt.Axes, market_tz: str) -> None:
    """Set the time axis to market time, from the first to the last unit of the day.

    Input: the panel, whose lines stand on UTC times, and the market time zone.
    Output: nothing. A tick stands at every third hour of the day in market
        time, with its hour and minute as the label.
    """
    ax.margins(x=0)
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=range(0, 24, TICK_HOURS), tz=market_tz))
    ax.xaxis.set_major_formatter(mdates.DateFormatter(HOUR_LABEL, tz=market_tz))
    ax.set_xlabel(f"Hour of day, market time ({market_tz})")
