"""Tests for the chart of the dashboard.

Every frame is built here by hand: one delivery day with a UTC index and prices
in EUR/MWh. The figures are drawn in memory and no file is read or written. The
time axis is checked in market time, Europe/Berlin.
"""

import re
from datetime import date, timedelta

import matplotlib

matplotlib.use("Agg")   # draws to memory, so no window opens

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.collections import PolyCollection
from matplotlib.colors import to_hex
from matplotlib.figure import Figure

from epf.config import REPO_ROOT, load_config
from epf.dashboard.charts import forecast_figure, point_forecast
from epf.data.market_time import hourly_index, quarter_hour_index
from epf.eda.price_plots import INK, UNIT
from epf.evaluation.backtest import ACTUAL, FORECAST

MARKET_TZ = "Europe/Berlin"
COLOUR = "#eda100"
TITLE = "A zone, 1 July 2026"
QUANTILE_COLUMNS = ["quantile_0.05", "quantile_0.25", "quantile_0.5", "quantile_0.75",
                    "quantile_0.95"]
MEDIAN = "quantile_0.5"
SUMMER_DAY = date(2026, 7, 1)
WINTER_DAY = date(2026, 12, 22)
SHORT_DAY = date(2026, 3, 29)    # 23 hours in market time
LONG_DAY = date(2026, 10, 25)    # 25 hours in market time
NO_UNITS = pd.DatetimeIndex([], tz="UTC")
WIDE, NARROW = "90% interval", "50% interval"
ACTUAL_LABEL, CHEAPEST_LABEL = "Actual price", "Cheapest units"


@pytest.fixture(autouse=True)
def close_figures():
    """Close the figures a test opened."""
    yield
    plt.close("all")


def moment(day: date) -> pd.Timestamp:
    """00:00 market time on a day."""
    return pd.Timestamp(day, tz=MARKET_TZ)


def day_units(day: date, make_index=hourly_index) -> pd.DatetimeIndex:
    """The market time units of one delivery day, in UTC."""
    return make_index(moment(day), moment(day + timedelta(days=1)))


def wave(index: pd.DatetimeIndex) -> np.ndarray:
    """A price that goes up and down once over the day, around 60 EUR/MWh."""
    return 60.0 + 20.0 * np.sin(np.arange(len(index)) * 2 * np.pi / len(index))


def point_frame(index: pd.DatetimeIndex) -> pd.DataFrame:
    """What read_saved gives for a model without quantiles: forecast and actual."""
    return pd.DataFrame({FORECAST: wave(index), ACTUAL: wave(index) + 5.0}, index=index)


def quantile_frame(index: pd.DatetimeIndex) -> pd.DataFrame:
    """What read_live gives: the five quantile columns, 4 EUR/MWh apart, and nothing else."""
    columns = {name: wave(index) + 4.0 * (place - 2) for place, name in enumerate(QUANTILE_COLUMNS)}
    return pd.DataFrame(columns, index=index)


def full_frame(index: pd.DatetimeIndex) -> pd.DataFrame:
    """What read_saved gives for a model with quantiles. The forecast lies 1 above the median."""
    frame = point_frame(index).join(quantile_frame(index))
    frame[FORECAST] = frame[MEDIAN] + 1.0
    return frame


def panel(figure: Figure) -> plt.Axes:
    """The one panel of the figure."""
    [ax] = figure.axes
    return ax


def bands(figure: Figure) -> dict[str, PolyCollection]:
    """Label to filled band of the panel."""
    return {band.get_label(): band for band in panel(figure).collections
            if isinstance(band, PolyCollection)}


def lines(figure: Figure) -> dict[str, plt.Line2D]:
    """Label to line of the panel. The markers of the cheapest units are a line without a stroke."""
    return {line.get_label(): line for line in panel(figure).lines}


def band_range(band: PolyCollection) -> tuple[float, float]:
    """The lowest and the highest price that a band reaches."""
    [path] = band.get_paths()
    return path.vertices[:, 1].min(), path.vertices[:, 1].max()


def legend_texts(figure: Figure) -> list[str]:
    """The entries of the one legend of the figure."""
    [legend] = figure.legends
    return [text.get_text() for text in legend.get_texts()]


# The bands.

def test_a_frame_with_quantile_columns_gets_two_filled_bands():
    frame = full_frame(day_units(SUMMER_DAY))

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    drawn = bands(figure)
    assert len(panel(figure).collections) == 2
    assert set(drawn) == {WIDE, NARROW}
    assert band_range(drawn[WIDE]) == pytest.approx(
        (frame["quantile_0.05"].min(), frame["quantile_0.95"].max()))
    assert band_range(drawn[NARROW]) == pytest.approx(
        (frame["quantile_0.25"].min(), frame["quantile_0.75"].max()))


def test_the_narrow_band_is_drawn_after_the_wide_one_and_is_darker():
    figure = forecast_figure(full_frame(day_units(SUMMER_DAY)), NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    first, second = panel(figure).collections

    assert [first.get_label(), second.get_label()] == [WIDE, NARROW]
    assert first.get_alpha() < second.get_alpha()
    for band in (first, second):
        assert to_hex(band.get_facecolor()[0]) == COLOUR


def test_a_frame_without_quantile_columns_gets_no_band():
    figure = forecast_figure(point_frame(day_units(SUMMER_DAY)), NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert list(panel(figure).collections) == []
    assert bands(figure) == {}


def test_the_bands_and_their_width_come_from_the_levels_in_the_column_names():
    index = day_units(SUMMER_DAY)
    frame = pd.DataFrame({"quantile_0.1": wave(index) - 9.0, MEDIAN: wave(index),
                          "quantile_0.9": wave(index) + 9.0}, index=index)

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    drawn = bands(figure)
    assert list(drawn) == ["80% interval"]
    assert band_range(drawn["80% interval"]) == pytest.approx(
        (frame["quantile_0.1"].min(), frame["quantile_0.9"].max()))


# The line of the forecast.

def test_the_line_is_the_point_forecast_when_the_frame_has_one():
    frame = full_frame(day_units(SUMMER_DAY))

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    line = lines(figure)["Forecast"]
    assert np.array_equal(line.get_ydata(), frame[FORECAST].to_numpy())
    assert not np.array_equal(line.get_ydata(), frame[MEDIAN].to_numpy())
    assert to_hex(line.get_color()) == COLOUR
    assert "Median forecast" not in lines(figure)


def test_the_line_is_the_median_when_the_frame_has_no_point_forecast():
    frame = quantile_frame(day_units(SUMMER_DAY))

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert list(lines(figure)) == ["Median forecast"]
    line = lines(figure)["Median forecast"]
    assert np.array_equal(line.get_ydata(), frame[MEDIAN].to_numpy())
    assert to_hex(line.get_color()) == COLOUR
    assert len(bands(figure)) == 2


def test_the_line_has_the_colour_that_the_caller_names():
    frame = point_frame(day_units(SUMMER_DAY))

    for colour in ("#2a78d6", "#008300"):
        figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, colour)
        assert to_hex(lines(figure)["Forecast"].get_color()) == colour


# The actual price.

def test_the_actual_price_is_a_second_line_in_ink_on_top():
    frame = point_frame(day_units(SUMMER_DAY))

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert list(lines(figure)) == ["Forecast", ACTUAL_LABEL]
    actual = lines(figure)[ACTUAL_LABEL]
    assert np.array_equal(actual.get_ydata(), frame[ACTUAL].to_numpy())
    assert to_hex(actual.get_color()) == INK
    assert actual.get_zorder() > lines(figure)["Forecast"].get_zorder()


def test_a_frame_without_an_actual_column_gets_one_line():
    frame = point_frame(day_units(SUMMER_DAY)).drop(columns=ACTUAL)

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert list(lines(figure)) == ["Forecast"]


def test_an_actual_column_without_a_value_draws_no_line():
    frame = point_frame(day_units(SUMMER_DAY))
    frame[ACTUAL] = np.nan

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert list(lines(figure)) == ["Forecast"]
    assert ACTUAL_LABEL not in legend_texts(figure)


def test_an_actual_column_with_one_value_draws_the_line():
    frame = point_frame(day_units(SUMMER_DAY))
    frame.iloc[1:, frame.columns.get_loc(ACTUAL)] = np.nan

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert list(lines(figure)) == ["Forecast", ACTUAL_LABEL]


# The cheapest units.

def test_every_picked_unit_gets_one_marker_on_the_line():
    frame = full_frame(day_units(SUMMER_DAY))
    picked = frame.index[[2, 3, 14, 23]]

    figure = forecast_figure(frame, picked, TITLE, MARKET_TZ, COLOUR)

    assert list(lines(figure)) == ["Forecast", ACTUAL_LABEL, CHEAPEST_LABEL]
    markers = lines(figure)[CHEAPEST_LABEL]
    assert len(markers.get_xdata()) == 4
    assert np.array_equal(markers.get_xdata(orig=False), mdates.date2num(picked))
    assert np.array_equal(markers.get_ydata(), frame.loc[picked, FORECAST].to_numpy())
    assert markers.get_marker() == "o" and markers.get_linestyle() == "None"
    # The other lines carry no marker, so the markers on the panel are the picked units.
    assert [line.get_marker() for line in panel(figure).lines[:2]] == ["None", "None"]


def test_the_markers_stand_on_the_median_when_the_frame_has_no_point_forecast():
    frame = quantile_frame(day_units(SUMMER_DAY, quarter_hour_index))
    picked = frame.index[[0, 1, 2, 3, 40, 41, 42, 43]]

    figure = forecast_figure(frame, picked, TITLE, MARKET_TZ, COLOUR)

    markers = lines(figure)[CHEAPEST_LABEL]
    assert len(markers.get_xdata()) == 8
    assert np.array_equal(markers.get_ydata(), frame.loc[picked, MEDIAN].to_numpy())


def test_no_picked_unit_draws_no_marker():
    figure = forecast_figure(full_frame(day_units(SUMMER_DAY)), NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert list(lines(figure)) == ["Forecast", ACTUAL_LABEL]
    assert CHEAPEST_LABEL not in legend_texts(figure)


def test_the_two_units_at_two_on_the_day_of_25_hours_get_a_marker_each():
    frame = point_frame(day_units(LONG_DAY))
    picked = pd.DatetimeIndex(["2026-10-25 00:00", "2026-10-25 01:00"], tz="UTC")

    figure = forecast_figure(frame, picked, TITLE, MARKET_TZ, COLOUR)

    markers = lines(figure)[CHEAPEST_LABEL]
    assert picked.tz_convert(MARKET_TZ).hour.tolist() == [2, 2]
    assert len(frame) == 25 and len(lines(figure)["Forecast"].get_xdata()) == 25
    assert markers.get_xdata(orig=False).tolist() == mdates.date2num(picked).tolist()
    assert markers.get_xdata(orig=False)[0] != markers.get_xdata(orig=False)[1]


# The axes, the title and the legend.

@pytest.mark.parametrize("day, make_index, units", [
    (SUMMER_DAY, hourly_index, 24), (WINTER_DAY, hourly_index, 24),
    (SHORT_DAY, hourly_index, 23), (LONG_DAY, hourly_index, 25),
    (SUMMER_DAY, quarter_hour_index, 96),
])
def test_the_tick_labels_are_market_time(day, make_index, units):
    frame = point_frame(day_units(day, make_index))

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)
    figure.canvas.draw()

    ax = panel(figure)
    assert len(lines(figure)["Forecast"].get_xdata()) == units
    places = ax.get_xticks()
    labels = [label.get_text() for label in ax.get_xticklabels()]
    in_market_time = [moment_.strftime("%H:%M") for moment_ in mdates.num2date(places, MARKET_TZ)]
    assert labels == in_market_time
    # The first tick is the start of the delivery day: 00:00 market time, 22:00 or 23:00 UTC.
    assert labels[0] == "00:00"
    assert places[0] == mdates.date2num(moment(day))
    assert len(labels) >= 6
    assert MARKET_TZ in ax.get_xlabel()


def test_the_time_axis_runs_from_the_first_to_the_last_unit_of_the_day():
    frame = point_frame(day_units(SHORT_DAY))

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    low, high = panel(figure).get_xlim()
    assert (low, high) == tuple(mdates.date2num(frame.index[[0, -1]]))


def test_the_price_axis_names_the_unit_and_the_title_is_the_one_given():
    figure = forecast_figure(point_frame(day_units(SUMMER_DAY)), NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert panel(figure).get_ylabel() == f"Price, {UNIT}"
    assert UNIT == "EUR/MWh"
    assert figure.get_suptitle() == TITLE


def test_the_legend_names_the_line_the_bands_the_actual_price_and_the_cheapest_units():
    frame = full_frame(day_units(SUMMER_DAY))

    figure = forecast_figure(frame, frame.index[:4], TITLE, MARKET_TZ, COLOUR)

    assert sorted(legend_texts(figure)) == sorted(["Forecast", WIDE, NARROW, ACTUAL_LABEL,
                                                   CHEAPEST_LABEL])


def test_the_legend_of_a_live_forecast_names_the_median_and_the_bands_only():
    frame = quantile_frame(day_units(SUMMER_DAY))

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert sorted(legend_texts(figure)) == sorted(["Median forecast", WIDE, NARROW])


# The figure itself.

def test_the_figure_is_returned_and_neither_shown_nor_saved(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("The chart must not show or save the figure.")

    monkeypatch.setattr(plt, "show", refuse)
    monkeypatch.setattr(Figure, "savefig", refuse)
    frame = full_frame(day_units(SUMMER_DAY))

    figure = forecast_figure(frame, frame.index[:2], TITLE, MARKET_TZ, COLOUR)

    assert isinstance(figure, Figure)
    assert len(figure.axes) == 1


def test_the_frame_and_the_picked_units_stay_as_they_were():
    frame = full_frame(day_units(SUMMER_DAY))
    picked = frame.index[[5, 6]]
    frame_before, picked_before = frame.copy(), picked.copy()

    forecast_figure(frame, picked, TITLE, MARKET_TZ, COLOUR)

    assert frame.equals(frame_before) and list(frame.columns) == list(frame_before.columns)
    assert picked.equals(picked_before)


def test_the_figure_stays_open_in_pyplot_until_the_caller_closes_it():
    assert plt.get_fignums() == []

    figure = forecast_figure(point_frame(day_units(SUMMER_DAY)), NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert plt.get_fignums() == [figure.number]

    plt.close(figure)

    assert plt.get_fignums() == []


def test_a_frame_without_a_forecast_and_without_a_median_is_refused_and_leaves_no_figure():
    index = day_units(SUMMER_DAY)
    only_actual = point_frame(index).drop(columns=FORECAST)
    no_median = quantile_frame(index).drop(columns=MEDIAN)

    for frame in (only_actual, no_median):
        with pytest.raises(KeyError):
            forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)
        assert plt.get_fignums() == []


def test_a_picked_unit_that_is_no_row_of_the_frame_is_refused_and_leaves_no_figure():
    frame = full_frame(day_units(SUMMER_DAY))
    day_after = frame.index[[3, 4]] + timedelta(days=1)

    with pytest.raises(KeyError):
        forecast_figure(frame, day_after, TITLE, MARKET_TZ, COLOUR)

    assert plt.get_fignums() == []


# The point forecast: the line of the chart, and what the cheapest units are picked from.

def test_the_point_forecast_is_the_forecast_column_when_the_frame_has_one():
    frame = full_frame(day_units(SUMMER_DAY))

    series = point_forecast(frame)

    assert series.equals(frame[FORECAST])
    assert series.name == FORECAST
    assert not series.equals(frame[MEDIAN].rename(FORECAST))
    assert series.index.equals(frame.index) and str(series.index.tz) == "UTC"


def test_the_point_forecast_of_a_live_frame_is_its_median():
    frame = quantile_frame(day_units(SUMMER_DAY, quarter_hour_index))

    series = point_forecast(frame)

    assert list(frame.columns) == QUANTILE_COLUMNS          # no forecast and no actual column
    assert series.equals(frame[MEDIAN])
    assert series.name == MEDIAN
    assert len(series) == 96 and series.index.equals(frame.index)


def test_the_point_forecast_of_a_frame_with_neither_column_is_refused():
    frame = quantile_frame(day_units(SUMMER_DAY)).drop(columns=MEDIAN)

    with pytest.raises(KeyError):
        point_forecast(frame)


def test_the_line_of_the_chart_is_the_point_forecast():
    for frame in (full_frame(day_units(SUMMER_DAY)), quantile_frame(day_units(SUMMER_DAY))):
        figure = forecast_figure(frame, frame.index[:3], TITLE, MARKET_TZ, COLOUR)

        series = point_forecast(frame)
        line, *_, markers = panel(figure).lines
        assert np.array_equal(line.get_ydata(), series.to_numpy())
        assert np.array_equal(markers.get_ydata(), series.iloc[:3].to_numpy())


# The code.

def test_the_chart_code_names_no_zone_and_does_not_import_streamlit():
    # The same check as test_the_widening_code_names_no_zone of tests/test_widening.py,
    # on src/epf/dashboard/charts.py.
    config = load_config()
    names = [str(zone[key]) for zone in config["zones"] for key in ("key", "energy_charts")]
    names += [zone["weather_point"]["place"] for zone in config["zones"]]

    text = (REPO_ROOT / "src" / "epf" / "dashboard" / "charts.py").read_text(encoding="utf-8")

    found = [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)]
    assert found == []
    assert re.search(r"^\s*(import|from)\s+streamlit", text, flags=re.MULTILINE) is None
