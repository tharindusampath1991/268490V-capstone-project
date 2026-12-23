"""Tests for the chart of the dashboard.

Every frame is built here by hand: one delivery day with a UTC index and prices
in EUR/MWh. The figures are drawn in memory and no file is read or written. The
time axis is checked in market time, Europe/Berlin.
"""

import re
from datetime import date, timedelta
from io import BytesIO

import matplotlib

matplotlib.use("Agg")   # draws to memory, so no window opens

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.collections import PolyCollection
from matplotlib.colors import to_hex, to_rgb
from matplotlib.figure import Figure

from epf.config import REPO_ROOT, load_config
from epf.dashboard.charts import forecast_figure, point_forecast
from epf.data.market_time import hourly_index, quarter_hour_index
from epf.eda.price_plots import GRID, INK, SURFACE, UNIT
from epf.evaluation.backtest import ACTUAL, FORECAST
from epf.evaluation.comparison_plots import model_colours
from epf.evaluation.firmness import REFERENCE

MARKET_TZ = "Europe/Berlin"
MODELS = load_config()["backtest"]["test_models"]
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
WIDE, NARROW = "90% range", "50% range"
ACTUAL_LABEL, CHEAPEST_LABEL = "Actual price", "Cheapest times"
STREAMLIT_SAVE = {"dpi": 200, "bbox_inches": "tight"}   # how st.pyplot saves a figure
HOURS_OF_DAY = {SHORT_DAY: 23, SUMMER_DAY: 24, WINTER_DAY: 24, LONG_DAY: 25}
EVERY_DAY = [(day, make_index, hours * per_hour)       # each day on both time steps, with its units
             for make_index, per_hour in ((hourly_index, 1), (quarter_hour_index, 4))
             for day, hours in HOURS_OF_DAY.items()]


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
    """Label to line of the panel."""
    return {line.get_label(): line for line in panel(figure).lines}


def flat_parts(line: plt.Line2D) -> list[tuple[float, float, float]]:
    """The flat parts of a step line, one per unit: its start, its end and its price.

    The line holds two points per unit, at the start and at the end of the unit. A unit
    without a price is left out. Times are matplotlib date numbers.
    """
    times, prices = line.get_xdata(orig=False), line.get_ydata()
    assert np.array_equal(prices[::2], prices[1::2], equal_nan=True)
    return [(start, end, price) for start, end, price in zip(times[::2], times[1::2], prices[::2])
            if not np.isnan(price)]


def expected_parts(prices: pd.Series, minutes: int = 60) -> list[tuple[float, float, float]]:
    """What flat_parts should give for prices on a UTC index, with units of so many minutes."""
    ends = prices.index + timedelta(minutes=minutes)
    return list(zip(mdates.date2num(prices.index), mdates.date2num(ends), prices))


def shaded_columns(figure: Figure) -> list[tuple[float, float]]:
    """The start and the end of every shaded column, as matplotlib date numbers."""
    return [(column.get_x(), column.get_x() + column.get_width())
            for column in panel(figure).patches]


def expected_columns(picked: pd.DatetimeIndex, minutes: int = 60) -> np.ndarray:
    """What shaded_columns should give, about: a width is a difference of two date numbers."""
    ends = picked + timedelta(minutes=minutes)
    return np.column_stack([mdates.date2num(picked), mdates.date2num(ends)])


def band_range(band: PolyCollection) -> tuple[float, float]:
    """The lowest and the highest price that a band reaches."""
    [path] = band.get_paths()
    return path.vertices[:, 1].min(), path.vertices[:, 1].max()


def band_corners(band: PolyCollection) -> set[tuple[float, float]]:
    """Every corner of the outline of a band: a matplotlib date number and a price."""
    return {tuple(corner) for path in band.get_paths() for corner in path.vertices.tolist()}


def in_market_time(places) -> list[str]:
    """Matplotlib date numbers as day, hour and minute in market time, such as 01 07:00."""
    return [f"{place:%d %H:%M}" for place in mdates.num2date(places, MARKET_TZ)]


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
    assert list(drawn) == ["80% range"]
    assert band_range(drawn["80% range"]) == pytest.approx(
        (frame["quantile_0.1"].min(), frame["quantile_0.9"].max()))


@pytest.mark.parametrize("day, make_index, units", EVERY_DAY)
def test_a_band_covers_every_unit_over_its_whole_width(day, make_index, units):
    frame = quantile_frame(day_units(day, make_index))

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    for label, low, high in ((WIDE, "quantile_0.05", "quantile_0.95"),
                             (NARROW, "quantile_0.25", "quantile_0.75")):
        corners = band_corners(bands(figure)[label])
        minutes = 60 if make_index is hourly_index else 15
        for name in (low, high):
            parts = expected_parts(frame[name], minutes)
            assert len(parts) == units
            missing = [part for part in parts
                       if not {(part[0], part[2]), (part[1], part[2])} <= corners]
            assert missing == [], (label, name)
        assert max(time for time, _ in corners) == mdates.date2num(moment(day + timedelta(days=1)))


# The line of the forecast.

@pytest.mark.parametrize("day, make_index, units", EVERY_DAY)
def test_the_two_lines_are_steps_that_give_every_unit_its_width_up_to_the_end_of_the_day(
        day, make_index, units):
    frame = point_frame(day_units(day, make_index))

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    minutes = 60 if make_index is hourly_index else 15
    for label, column in (("Forecast", FORECAST), (ACTUAL_LABEL, ACTUAL)):
        parts = flat_parts(lines(figure)[label])
        assert len(parts) == units
        assert parts == expected_parts(frame[column], minutes)
        assert parts[0][0] == mdates.date2num(moment(day))
        assert parts[-1][1] == mdates.date2num(moment(day + timedelta(days=1)))


@pytest.mark.parametrize("gap", ["no row", "no value"])
def test_a_unit_without_a_price_leaves_a_gap_of_its_own_width(gap):
    whole = quantile_frame(day_units(SUMMER_DAY))
    frame = whole.drop(whole.index[5])
    if gap == "no value":
        frame = frame.reindex(whole.index)

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    kept = whole.drop(whole.index[5])
    assert flat_parts(lines(figure)["Median forecast"]) == expected_parts(kept[MEDIAN])
    # The band breaks in two, and the unit before the gap keeps its width.
    first, second = bands(figure)[WIDE].get_paths()
    assert in_market_time([first.vertices[:, 0].max(), second.vertices[:, 0].min()]) == [
        "01 05:00", "01 06:00"]


def test_the_line_is_the_point_forecast_when_the_frame_has_one():
    frame = full_frame(day_units(SUMMER_DAY))

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    line = lines(figure)["Forecast"]
    assert flat_parts(line) == expected_parts(frame[FORECAST])
    assert flat_parts(line) != expected_parts(frame[MEDIAN])
    assert to_hex(line.get_color()) == COLOUR
    assert "Median forecast" not in lines(figure)


def test_the_line_is_the_median_when_the_frame_has_no_point_forecast():
    frame = quantile_frame(day_units(SUMMER_DAY))

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert list(lines(figure)) == ["Median forecast"]
    line = lines(figure)["Median forecast"]
    assert flat_parts(line) == expected_parts(frame[MEDIAN])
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
    assert flat_parts(actual) == expected_parts(frame[ACTUAL])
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


def test_an_actual_column_with_one_value_draws_the_line_over_its_unit():
    frame = point_frame(day_units(SUMMER_DAY))
    frame.iloc[1:, frame.columns.get_loc(ACTUAL)] = np.nan

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert list(lines(figure)) == ["Forecast", ACTUAL_LABEL]
    assert flat_parts(lines(figure)[ACTUAL_LABEL]) == expected_parts(frame[ACTUAL].iloc[:1])


# The cheapest units.

@pytest.mark.parametrize("make_index, places, minutes", [
    (hourly_index, [2, 3, 14, 23], 60), (quarter_hour_index, [*range(12), 40, 41, 50, 95], 15)])
def test_every_picked_unit_gets_one_shaded_column_of_its_own_width(make_index, places, minutes):
    frame = full_frame(day_units(SUMMER_DAY, make_index))
    picked = frame.index[places]

    figure = forecast_figure(frame, picked, TITLE, MARKET_TZ, COLOUR)

    columns = shaded_columns(figure)
    assert len(columns) == len(places) == 4 * 60 // minutes
    assert np.array(columns) == pytest.approx(expected_columns(picked, minutes), abs=1e-9)
    # A column is as high as the panel, whatever the prices are.
    for column in panel(figure).patches:
        assert (column.get_y(), column.get_height()) == (0, 1)
        assert column.get_transform() != panel(figure).transData
    # The legend names the columns once, and the lines carry no marker.
    assert legend_texts(figure).count(CHEAPEST_LABEL) == 1
    assert list(lines(figure)) == ["Forecast", ACTUAL_LABEL]
    assert {line.get_marker() for line in panel(figure).lines} == {"None"}


def test_the_shaded_columns_lie_behind_the_bands_and_the_lines_and_are_no_price_colour():
    frame = full_frame(day_units(SUMMER_DAY))

    figure = forecast_figure(frame, frame.index[:4], TITLE, MARKET_TZ, COLOUR)

    ax = panel(figure)
    front = min(artist.get_zorder() for artist in (*ax.collections, *ax.lines))
    assert {column.get_zorder() < front for column in ax.patches} == {True}
    colours = {to_hex(column.get_facecolor()) for column in ax.patches}
    assert len(colours) == 1
    assert colours.isdisjoint({*model_colours(MODELS, REFERENCE).values(), INK, SURFACE, GRID})


def test_no_picked_unit_shades_nothing():
    figure = forecast_figure(full_frame(day_units(SUMMER_DAY)), NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert shaded_columns(figure) == []
    assert CHEAPEST_LABEL not in legend_texts(figure)


def test_the_two_units_at_two_on_the_day_of_25_hours_get_a_column_each():
    frame = point_frame(day_units(LONG_DAY))
    picked = pd.DatetimeIndex(["2026-10-25 00:00", "2026-10-25 01:00"], tz="UTC")

    figure = forecast_figure(frame, picked, TITLE, MARKET_TZ, COLOUR)

    assert picked.tz_convert(MARKET_TZ).hour.tolist() == [2, 2]
    first, second = shaded_columns(figure)
    assert [first, second] == pytest.approx(expected_columns(picked), abs=1e-9)


# The axes, the title and the legend.

@pytest.mark.parametrize("day, make_index, units", EVERY_DAY)
def test_the_time_axis_runs_from_00_00_to_24_00_in_market_time(day, make_index, units):
    frame = point_frame(day_units(day, make_index))

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)
    figure.canvas.draw()

    ax = panel(figure)
    start, end = moment(day), moment(day + timedelta(days=1))
    assert len(frame) == units
    assert ax.get_xlim() == (mdates.date2num(start), mdates.date2num(end))
    labels = [label.get_text() for label in ax.get_xticklabels()]
    assert labels == ["00:00", "03:00", "06:00", "09:00", "12:00", "15:00", "18:00", "21:00",
                      "24:00"]
    places = ax.get_xticks()
    assert in_market_time(places[:-1]) == [f"{day:%d} {label}" for label in labels[:-1]]
    assert places[-1] == mdates.date2num(end)


@pytest.mark.parametrize("day, clocks", [
    (SUMMER_DAY, "CEST"), (WINTER_DAY, "CET"), (SHORT_DAY, "CET and CEST"),
    (LONG_DAY, "CEST and CET")])
def test_the_x_label_names_the_time_zone_of_the_day_shown(day, clocks):
    for make_index in (hourly_index, quarter_hour_index):
        figure = forecast_figure(point_frame(day_units(day, make_index)), NO_UNITS, TITLE,
                                 MARKET_TZ, COLOUR)

        assert panel(figure).get_xlabel() == f"Hour of day (local time, {clocks})"


def test_the_x_label_follows_the_market_time_zone_of_the_caller():
    day = pd.date_range("2026-07-01", periods=24, freq="h", tz="Europe/Helsinki").tz_convert("UTC")

    figure = forecast_figure(point_frame(day), NO_UNITS, TITLE, "Europe/Helsinki", COLOUR)

    assert panel(figure).get_xlabel() == "Hour of day (local time, EEST)"


@pytest.mark.parametrize("place", [0, 7])
def test_a_frame_of_one_row_draws_one_hour_on_the_axis_of_its_whole_day(place):
    frame = full_frame(day_units(SUMMER_DAY)).iloc[[place]]

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)
    figure.canvas.draw()

    assert flat_parts(lines(figure)["Forecast"]) == expected_parts(frame[FORECAST])
    assert in_market_time(panel(figure).get_xlim()) == ["01 00:00", "02 00:00"]


def test_a_forecast_without_a_value_draws_an_empty_panel_with_the_axis_of_the_day():
    for frame in (full_frame(day_units(SUMMER_DAY)), quantile_frame(day_units(SUMMER_DAY))):
        frame[:] = np.nan

        figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)
        figure.canvas.draw()

        [line] = panel(figure).lines
        assert flat_parts(line) == []
        assert in_market_time(panel(figure).get_xlim()) == ["01 00:00", "02 00:00"]


def test_the_price_axis_names_the_unit_and_the_title_is_the_one_given():
    figure = forecast_figure(point_frame(day_units(SUMMER_DAY)), NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert panel(figure).get_ylabel() == f"Price, {UNIT}"
    assert UNIT == "EUR/MWh"
    assert figure.get_suptitle() == TITLE


def test_the_legend_names_the_line_the_bands_the_actual_price_and_the_cheapest_units():
    frame = full_frame(day_units(SUMMER_DAY))

    figure = forecast_figure(frame, frame.index[:4], TITLE, MARKET_TZ, COLOUR)

    assert legend_texts(figure) == ["Forecast", ACTUAL_LABEL, WIDE, NARROW, CHEAPEST_LABEL]


def test_the_legend_of_a_live_forecast_names_the_median_and_the_bands_only():
    frame = quantile_frame(day_units(SUMMER_DAY))

    figure = forecast_figure(frame, NO_UNITS, TITLE, MARKET_TZ, COLOUR)

    assert legend_texts(figure) == ["Median forecast", WIDE, NARROW]


@pytest.mark.parametrize("make_frame", [full_frame, quantile_frame, point_frame])
def test_the_legend_is_one_row_under_the_x_label_and_inside_the_saved_image(make_frame):
    frame = make_frame(day_units(LONG_DAY))
    figure = forecast_figure(frame, frame.index[:4], TITLE, MARKET_TZ, COLOUR)

    figure.set_dpi(STREAMLIT_SAVE["dpi"])
    figure.canvas.draw()
    [legend] = figure.legends
    texts = [text.get_window_extent() for text in legend.get_texts()]
    assert max(text.y0 for text in texts) < min(text.y1 for text in texts)      # one row
    assert legend.get_window_extent().y1 <= panel(figure).xaxis.label.get_window_extent().y0
    assert figure.bbox.x0 < legend.get_window_extent().x0
    assert legend.get_window_extent().x1 < figure.bbox.x1

    file = BytesIO()
    figure.savefig(file, **STREAMLIT_SAVE)
    file.seek(0)
    image = plt.imread(file)[:, :, :3]
    # Nothing touches an edge of the image, so nothing is cut off there.
    for edge in (image[:5], image[-5:], image[:, :5], image[:, -5:]):
        assert np.allclose(edge, to_rgb(SURFACE), atol=0.01)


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

        assert flat_parts(panel(figure).lines[0]) == expected_parts(point_forecast(frame))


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
