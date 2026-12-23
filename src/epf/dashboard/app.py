"""The dashboard page: the price forecast of one zone and one delivery day on screen.

Usage, from the repo root:
    .venv\\Scripts\\python -m streamlit run src/epf/dashboard/app.py

The page shows every zone of the config alike, by the name that zones.py
gives it, and each time step by its name in TIME_STEPS, or by STEP_WORDS inside
a sentence. Under the zone picker a map of zones.py shows the cities of every
zone and centres on the picked zone. A click on a city picks its zone. The
tab Next day shows the newest forecast of the daily update job,
python -m epf.live.update. The tab Saved days shows a saved forecast of the
backtest beside the actual price, for a day and a model picked there. Above the
chart both tabs show a headline and three tiles: the cheapest and the most
expensive unit of the forecast and the average of the day. Between the tiles and
the chart the tab Next day names the model and the time of the run, with a run
after the gate closure, and adds one short line per limit: a forecast that is
not for tomorrow, prices that the job filled. Both tabs show the bands of the
saved quantiles, one line each when the day has a clock change or a price below 0,
the cheapest hours of the forecast and the measured coverage of the bands. Under
that coverage the tab Next day adds a note when an input of the delivery day was
empty, and its expander holds the full status of the run.

Reads, through epf.dashboard.loaders: the live files under paths.live, the
saved forecasts under paths.forecasts and the quantile results file under
paths.results. The page writes no file, starts no download, runs no model and
scores nothing. It keeps nothing between two runs, so a new forecast of the
update job is on screen after the next click. It holds no rule of its own:
loaders.py reads, charts.py draws, cheapest.py picks the cheapest units and
sums up the day, words.py names the models and the inputs and writes out the
day, and zones.py names the zones and builds their map. The browser fetches the
tiles of the map from CARTO, so the map needs the internet.

Time zones: every frame has a UTC index. Every time on screen is market time,
market.timezone of the config. The page converts for display only.
"""

from datetime import date
from functools import partial

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from epf.config import load_config, ordered_zones
from epf.dashboard.charts import forecast_figure, point_forecast, quantile_columns
from epf.dashboard.cheapest import cheapest_units, day_summary, units_for_hours
from epf.dashboard.loaders import COVERAGE, coverage, live_days, read_live, read_saved, split_days
from epf.dashboard.words import MONTHS, input_name, long_day, model_about, model_name
from epf.dashboard.zones import zone_from_selection, zone_labels, zone_map
from epf.data.splits import TEST
from epf.eda.price_plots import UNIT
from epf.evaluation.backtest import ACTUAL
from epf.evaluation.comparison_plots import model_colours
from epf.evaluation.firmness import REFERENCE
from epf.live.tables import FIRST_COLUMNS, LAST_COLUMNS
from epf.live.window import day_bounds

TITLE = "Next-day electricity price forecast"
CAPTION = ("The price forecast of one zone for one delivery day, with its bands and its cheapest "
           "hours. The page only reads saved files: it downloads nothing and runs no model.")
TIME_STEPS = {"H": "Hourly", "Q": "15 minutes"}   # experiment name to its name on the page
STEP_WORDS = {"H": "hourly", "Q": "15-minute"}   # experiment name to its word in a sentence
UNIT_WORDS = {"H": "hour", "Q": "quarter-hour"}   # experiment name to one market time unit
TITLE_SEPARATOR = " · "
TIME_FORMAT = "%H:%M %Z"   # %Z gives CET or CEST: a day of 25 hours has 02:00 twice
NO_VALUE = "The forecast of this day holds no value."
COVERAGE_HEADING = "How reliable are the ranges?"
ABOUT_FORECAST = "About this forecast"   # the label of the expander with the full status
ABOUT_PAGE = "About this page"           # the label of the expander with CAPTION
TIME_COLUMN = "Time, market time"
# A momentJS format of st.dataframe. z gives CET or CEST: a day of 25 hours has 02:00 twice.
UNIT_FORMAT = "HH:mm z"
PRICE_FORMAT = "%.2f"
SORT_CAPTION = "Click a column header to sort."
# Experiment name to the height of its table for st.dataframe: content shows every row, and
# auto shows at most AUTO_ROWS rows and scrolls.
TABLE_HEIGHTS = {"H": "content", "Q": "auto"}
AUTO_ROWS = 10
UNIT_CAPTION = (f"Prices are wholesale prices in {UNIT}. 100 {UNIT} is 10 cents per kWh, before "
                "taxes and fees.")
HOURS_HELP = ("How many of the cheapest hours of the day the table lists. The chart shades the "
              "same hours, but none when the slider is at its highest value. With a time step of "
              "15 minutes, one hour counts as four quarter-hours.")
PERIOD_HELP = ("Where a model had several settings, one was chosen on the days of the first "
               "period. The days of the second period were kept aside to check the models.")
NEGATIVE_PRICE = "A negative price means that the seller pays the buyer to take the electricity."
CLOCKS_FORWARD = ("The clocks go forward on this day, so it has 23 hours: there is no hour at "
                  "02:00.")
CLOCKS_BACK = ("The clocks go back on this day, so it has 25 hours: the hour at 02:00 comes twice, "
               "first in CEST and then in CET.")
MAP_CAPTION = "Click a city to pick its zone. Map tiles © CARTO, © OpenStreetMap."
MAP_HEIGHT = 280   # pixels
# The toolbar of a chart reaches 44 px above the chart. The space adds 24 px and one more
# gap of 16 px, so the toolbar ends below the zone picker.
MAP_GAP = 24       # pixels


def main(config: dict | None = None) -> None:
    """Draw the whole page: the title, the sidebar, the two tabs and the expander at the foot.

    Input: the config. None loads config/config.yaml.
    Output: nothing. Streamlit runs this from the top on every click.
    """
    # Streamlit runs the page in a thread that is not the main one. A backend that opens
    # windows fails there, so the figures are drawn in memory.
    matplotlib.use("Agg")
    config = load_config() if config is None else config
    st.set_page_config(page_title=TITLE)
    st.title(TITLE)
    zone_key, experiment, hours = sidebar(config)
    next_day, saved_days = st.tabs(["Next day", "Saved days"])
    with next_day:
        show_next_day(config, zone_key, experiment, hours)
    with saved_days:
        show_saved_days(config, zone_key, experiment, hours)
    with st.expander(ABOUT_PAGE):
        st.markdown(CAPTION)


def sidebar(config: dict) -> tuple[str, str, int]:
    """Draw the three pickers of the sidebar, with the zone map, and return what they hold.

    Input: the config.
    Output: the zone key, the experiment name, H or Q, and the number of
        cheapest hours to pick. The pickers show the name of each zone and
        time step, and hold the zone key and the experiment name. The zone map
        stands under the zone picker, MAP_GAP pixels lower. A click on a city
        runs pick_zone_on_map before the page runs again, so the picker and
        the map show one zone. The key of the map holds the zone key, so the
        map is built anew, without a selection, whenever the zone changes. One
        line on the price unit stands last.
    """
    settings = config["dashboard"]
    zone_keys = [zone.key for zone in ordered_zones(config)]
    labels = zone_labels(config)
    zone_key = st.sidebar.selectbox("Zone", zone_keys, format_func=labels.get, key="zone")
    map_key = f"zone_map_{zone_key}"
    st.sidebar.space(MAP_GAP)
    st.sidebar.pydeck_chart(zone_map(config, zone_key),
                            on_select=partial(pick_zone_on_map, map_key),
                            selection_mode="single-object", key=map_key, height=MAP_HEIGHT)
    st.sidebar.caption(MAP_CAPTION)
    experiment = st.sidebar.radio("Time step", list(TIME_STEPS), format_func=TIME_STEPS.get,
                                  key="table")
    hours = st.sidebar.slider("Cheapest hours", 1, settings["max_hours"],
                              settings["default_hours"], key="hours", help=HOURS_HELP)
    st.sidebar.caption(UNIT_CAPTION)
    return zone_key, experiment, hours


def pick_zone_on_map(map_key: str) -> None:
    """Set the zone picker to the zone of the city that was clicked on the zone map.

    Input: the key of the map. It reads the selection of the map from
        st.session_state[map_key].
    Output: nothing. It sets st.session_state["zone"] to the zone key of the
        clicked city, and leaves it as it is when no city is picked.
    """
    zone_key = zone_from_selection(st.session_state[map_key].selection)
    if zone_key is not None:
        st.session_state["zone"] = zone_key


def show_next_day(config: dict, zone_key: str, experiment: str, hours: int) -> None:
    """Show the newest forecast of the update job for one zone and time step, with its status.

    Input: the config, the zone key, the experiment name and the hours to pick.
    Output: nothing. From top to bottom: the headline, the tiles, the model,
        the short lines of status_lines, the chart, the lines on a clock
        change and on a price below 0, the cheapest units, the measured
        coverage and the expander with the full status. One line stands in
        place of all this when no run was made yet or the run has no row of
        the zone. A zone without a forecast gets the headline, the model and
        one line that says why. A zone that the status marks as not made
        gets the reason of its row. A zone that it marks as made, without a
        forecast file, gets the line that the file is missing. read_live
        reads made as True or False. When the coverage is written, the note
        of show_empty_inputs follows it. Without the coverage there is no
        such note.
    """
    zone, step = zone_labels(config)[zone_key], STEP_WORDS[experiment]
    days = live_days(config, experiment)
    if not days:
        st.info(f"No next-day forecast exists yet for the {step} time step. "
                "`python -m epf.live.update` makes one.")
        return
    day, model = days[-1], config["live"]["model"]
    frame, row = read_live(config, experiment, day, zone_key)
    if row is None:
        st.info(f"No forecast exists for {zone} on {long_day(day)}, on the {step} time step.")
        return
    show_headline(config, zone_key, experiment, day)
    if frame is None:
        show_model(config, model, row)
        why = "Its forecast file is missing." if row["made"] else row["reason"]
        st.warning(f"{zone} has no forecast for this day. {why}")
        return
    show_summary(config, point_forecast(frame), experiment)
    show_model(config, model, row)
    for line in status_lines(config, day, row):
        st.markdown(line)
    show_forecast(config, frame, hours, zone_key, experiment, day, model)
    if show_coverage(config, model, experiment, zone_key):
        show_empty_inputs(row)
    with st.expander(ABOUT_FORECAST):
        show_status(config, row, f"{len(frame)} {UNIT_WORDS[experiment]}s")


def market_today(market_tz: str) -> date:
    """Return the date of today by the clock of the market time zone."""
    return pd.Timestamp.now(tz=market_tz).date()


def show_model(config: dict, model: str, row: dict) -> None:
    """Write the line of the model: its name, its setting name and the time of the run.

    Input: the config, the setting name of the model and the status row of
        read_live. run_utc of the row is in UTC.
    Output: nothing. The setting name stands in small type, as the tables of
        the report name the model. The time is market time with CET or CEST.
        It has no year, because a run is made on the day before the day of
        the headline, also when a new year starts between the two. The line
        of a late run ends with the deadline that it missed. A zone that the
        row marks as not made gets the word Tried.
    """
    run = pd.Timestamp(row["run_utc"]).tz_convert(config["market"]["timezone"])
    done = "Made" if row["made"] else "Tried"
    late = (f", after the {config['live']['gate_closure_hour']}:00 deadline of the auction"
            if is_late(row) else "")
    st.markdown(f"Model: {model_name(config, model)} :small[`{model}`]. {done} on {run.day} "
                f"{MONTHS[run.month - 1][:3]} at {run.strftime(TIME_FORMAT)}{late}.")


def status_lines(config: dict, day: date, row: dict) -> list[str]:
    """Return the limits of a live forecast, one short plain line each.

    Input: the config, the delivery day in market time and the status row of
        read_live for a forecast that was made.
    Output: at most two lines: how old the forecast is, when its day is not
        tomorrow, and how many prices were filled. Empty when neither holds.
        show_status gives the second in full. A late run stands in the line
        of show_model.
    """
    lines = []
    age = (market_today(config["market"]["timezone"]) - day).days
    if age == 0:
        lines.append("This forecast is for today. No newer one exists.")
    elif age > 0:
        lines.append(f"This forecast is old: its day was {counted(age, 'day')} ago. "
                     "No newer one exists.")
    units, days = filled_prices(row)
    if units != "0":
        verb = "was" if units == "1" else "were"
        lines.append(f"{counted(units, 'missing past price')} {verb} filled, on "
                     f"{counted(len(days), 'day')}.")
    return lines


def counted(count: int | str, noun: str) -> str:
    """Return a count, a number or a text, with its noun, such as "1 day" or "2 days"."""
    return f"{count} {noun}" if str(count) == "1" else f"{count} {noun}s"


def is_late(row: dict) -> bool:
    """Say whether a run was made after the gate closure.

    Input: the status row of read_live. Its value can be True or False, or a text.
    """
    return str(row["after_gate_closure"]) == "True"


def filled_prices(row: dict) -> tuple[str, list[str]]:
    """Return how many filled prices the model read, and on which days.

    Input: the status row of read_live for a forecast that was made.
        filled_units is a number or a text. filled_days names the delivery
        days in market time, as ISO dates with a space between them.
    Output: the count as text and the days as ISO dates. "0" and no day when
        the count is 0, when its cell is empty, and when the row has no
        filled_units: a status file without the two columns comes from a job
        that filled nothing.
    """
    units = str(row.get("filled_units", ""))
    if units in ("", "0"):
        return "0", []
    return units, str(row["filled_days"]).split()


def status_groups(row: dict) -> list[str]:
    """Return the forecast groups of a status row, in the order of the file.

    Input: the status row of read_live.
    Output: every key outside FIRST_COLUMNS and LAST_COLUMNS. Each is a
        forecast group of the model.
    """
    return [name for name in row if name not in [*FIRST_COLUMNS, *LAST_COLUMNS]]


def show_status(config: dict, row: dict, units: str) -> None:
    """Write the full status of a forecast that was made: its limits, its prices and its inputs.

    Input: the config, the status row of read_live, and the units of the
        delivery day in words, such as "24 hours". A value of the row can be
        a number, True or False, or a text, so it is written and compared as
        text.
    Output: nothing. The note on a late run, the note on the filled prices,
        the days of prices that the model read, and one line per forecast
        group.
    """
    if is_late(row):
        st.markdown("This run was made after the gate closure of "
                    f"{config['live']['gate_closure_hour']}:00 market time on the day before "
                    "delivery. No price of the delivery day was saved or handed to the model.")
    show_fill(config, row)
    start = pd.Timestamp(row["context_start"]).date()
    st.markdown(f"The model read the prices of the {row['context_days']} days before the delivery "
                f"day, from {long_day(start)}.")
    for group in status_groups(row):
        st.markdown(f"{input_name(group)}: {input_status(str(row[group]), units)}")


def input_status(value: str, units: str) -> str:
    """Return in words whether an input of the delivery day was complete.

    Input: the value of a forecast group in the status row, as text, and the
        units of the delivery day in words. The value is the count of the
        units without a value, or a text of the update job for a group that
        has no column in the live table.
    """
    if not value.isdigit():
        return "not used for this zone"
    return "complete" if int(value) == 0 else f"missing for {value} of {units}"


def show_fill(config: dict, row: dict) -> None:
    """Write the full note on the filled prices that the model read for a forecast.

    Input: the config and the status row of read_live for a forecast that
        was made.
    Output: nothing. The note names the count, the days and the lag of the
        fill in days. The lag is lag_days of the seasonal naive forecast,
        the reference model, in the config. No note when filled_prices
        counts none.
    """
    units, days = filled_prices(row)
    if units == "0":
        return
    lag_days = config["models"][REFERENCE]["lag_days"]
    st.markdown(f"The model read {counted(units, 'filled price')}, on {', '.join(days)}. A filled "
                f"price is an empty price that was replaced by the price {lag_days} days before "
                "it. This is an assumption: the model read a filled price as if it were a real "
                "price. No forecast of the backtest was made this way.")


def show_empty_inputs(row: dict) -> None:
    """Write one note under the coverage when an input of the delivery day was empty.

    Input: the status row of read_live for a forecast that was made. The
        value of a forecast group is a count, as a number or as a text such
        as "24", or the text of the update job for a group that has no
        column in the live table.
    Output: nothing. One note that names every group with a count above 0.
        No note when no group has one. A group without a count is not
        named. The live table has no column of it, because the config drops
        the column, as it does for the frozen tables, or because ENTSO-E
        returned none in the window. The status row does not tell the two
        apart, so the second case gets no note either.
    """
    empty = [group for group in status_groups(row)
             if str(row[group]).isdigit() and int(row[group]) > 0]
    if not empty:
        return
    *others, last = [f"the {input_name(group).lower()}" for group in empty]
    names = f"{', '.join(others)} and {last}" if others else last
    st.info("These numbers may not hold for this forecast: at least one value of its day was "
            f"missing in {names}. On the test days the model had its inputs wherever the saved "
            "data holds them.")


def show_saved_days(config: dict, zone_key: str, experiment: str, hours: int) -> None:
    """Show a saved forecast of the backtest beside the actual price.

    Input: the config, the zone key, the experiment name and the hours to pick.
    Output: nothing. The text names the zone and the time step by their names
        on the page. The period, the delivery day and the model are picked in
        the tab. One line stands in place of the chart when no forecast is
        saved for the choice.
    """
    zone, step = zone_labels(config)[zone_key], STEP_WORDS[experiment]
    intervals = config["dashboard"]["intervals"]
    split, day, model = saved_day_pickers(config)
    frame = read_saved(config, model, experiment, split, zone_key, day)
    if frame is None:
        # A model name can hold a comma, so it stands last.
        st.info(f"No saved forecast exists for {zone} on {long_day(day)}, on the {step} time "
                f"step, from the model {model_name(config, model)}.")
        return
    show_headline(config, zone_key, experiment, day)
    show_summary(config, point_forecast(frame), experiment)
    show_forecast(config, frame, hours, zone_key, experiment, day, model)
    if quantile_columns(frame):
        st.markdown("The ranges on the chart come from the saved forecasts of the model "
                    f"{model_name(config, model)}.")
    else:
        # A model name can hold a comma, so the names are parted by semicolons.
        names = "; ".join(model_name(config, banded) for banded in intervals)
        st.markdown("No ranges are shown: none are saved for this day for the model "
                    f"{model_name(config, model)}. The models with saved ranges are: {names}.")
    show_coverage(config, model, experiment, zone_key)


def saved_day_pickers(config: dict) -> tuple[str, date, str]:
    """Draw the three pickers of Saved days and return what they hold.

    Input: the config.
    Output: the split name, the delivery day in market time and the setting
        name of the model. The period picker shows the dates of each split,
        and the model picker shows plain names and opens with the model of
        the live forecast. The setting name and the about line of the picked
        model stand under it in small type. The day picker takes the days of
        the period only. After a change of the period the day of the old one
        lies outside these limits, and st.date_input then goes back to its
        value, the first day of the new period.
    """
    left, right = st.columns(2)
    split = left.selectbox("Period", config["dashboard"]["history_splits"],
                           format_func=partial(period_name, config), key="split", help=PERIOD_HELP)
    days = split_days(config, split)
    day = right.date_input("Delivery day", value=days[0], min_value=days[0], max_value=days[-1],
                           key="day", format="DD/MM/YYYY")
    models = config["backtest"]["test_models"]
    model = st.selectbox("Model", models, index=models.index(config["live"]["model"]),
                         format_func=partial(model_name, config), key="model")
    st.caption(TITLE_SEPARATOR.join([f"`{model}`", model_about(config, model)]))
    return split, day, model


def period_name(config: dict, split: str) -> str:
    """Return the first and the last delivery day of a split, such as "1 May 2026 to 9 June 2026".

    Input: the config and the split name. The days are calendar dates in market time.
    """
    days = split_days(config, split)
    return " to ".join(f"{day.day} {MONTHS[day.month - 1]} {day.year}"
                       for day in (days[0], days[-1]))


def show_headline(config: dict, zone_key: str, experiment: str, day: date) -> None:
    """Show the headline of a delivery day in two lines: the zone, then the day and the time step.

    Input: the config, the zone key, the experiment name and the delivery day
        in market time.
    """
    st.subheader(zone_labels(config)[zone_key])
    st.markdown(TITLE_SEPARATOR.join([long_day(day), TIME_STEPS[experiment]]))


def show_summary(config: dict, forecast: pd.Series, experiment: str) -> None:
    """Show the three tiles of a day: the cheapest unit, the most expensive unit and the average.

    Input: the config, the point forecast of the day in EUR/MWh on a UTC
        index, and the experiment name, which gives the word for one unit.
    Output: nothing. A tile of a unit holds its start in market time with CET
        or CEST, and its price in small type. Of two units with the same
        price the earlier one is shown. One line stands in place of the tiles
        when the forecast holds no value.
    """
    summary = day_summary(forecast)
    if summary is None:
        st.markdown(NO_VALUE)
        return
    unit, market_tz = UNIT_WORDS[experiment], config["market"]["timezone"]
    cheapest, most_expensive = (
        time.tz_convert(market_tz).strftime(TIME_FORMAT)
        for time in (summary.cheapest_time, summary.most_expensive_time))
    left, middle, right = st.columns(3)
    show_tile(left, f"Cheapest {unit}", cheapest, f"{price_text(summary.cheapest_price)} {UNIT}")
    show_tile(middle, f"Most expensive {unit}", most_expensive,
              f"{price_text(summary.most_expensive_price)} {UNIT}")
    show_tile(right, "Average of the day", price_text(summary.mean), UNIT)


def price_text(price: float) -> str:
    """Return a price with two decimals. A price that rounds to 0 has no minus sign."""
    return f"{price:z.2f}"


def show_tile(column: DeltaGenerator, label: str, value: str, note: str) -> None:
    """Show one tile with a label, a large text and a small grey text under it.

    Input: the column of the page that gets the tile, and its three texts.
    Output: nothing. st.metric calls the small text a delta. It is no change
        of a value here, so it has no arrow and no colour.
    """
    column.metric(label, value, delta=note, delta_color="off", delta_arrow="off")


def show_forecast(config: dict, frame: pd.DataFrame, hours: int, zone_key: str, experiment: str,
                  day: date, model: str) -> None:
    """Show the chart of one delivery day, the lines of an unusual day and the cheapest units.

    Input: the config, a frame of a loader with a UTC index and prices in
        EUR/MWh, the hours to pick, the zone key, the experiment name, the
        delivery day in market time and the model, which gets its colour of
        the report figures.
    Output: nothing. The chart shades the picked units, and none when the
        slider is at its top, dashboard.max_hours, where the shading would
        cover about the whole day. The table ranks the picked units at every
        value of the slider. The figure is closed after it is shown. A frame
        of fewer than two rows has no step between two units, so nothing is
        picked from it, and a note says so. A forecast without any value
        gets no such note, because show_summary has said that it holds none.
    """
    market_tz = config["market"]["timezone"]
    forecast = point_forecast(frame)
    picked = frame.index[:0]
    if len(frame) >= 2:
        picked = cheapest_units(forecast, units_for_hours(frame.index, hours))
    shaded = picked if hours < config["dashboard"]["max_hours"] else picked[:0]
    colour = model_colours(config["backtest"]["test_models"], REFERENCE)[model]
    title = TITLE_SEPARATOR.join([zone_labels(config)[zone_key], long_day(day)])
    figure = forecast_figure(frame, shaded, title, market_tz, colour)
    st.pyplot(figure)
    plt.close(figure)
    for line in [clock_change_line(frame, picked, experiment, market_tz), negative_line(frame)]:
        if line:
            st.markdown(line)
    if len(picked) > 0:
        show_cheapest(frame, picked, experiment, market_tz)
    elif forecast.notna().any():
        st.info("No cheapest hours are marked: the forecast of this day holds fewer than two "
                "values.")


def clock_change_line(frame: pd.DataFrame, picked: pd.DatetimeIndex, experiment: str,
                      market_tz: str) -> str | None:
    """Return the line on a delivery day of 23 or 25 hours, or None for any other day.

    Input: the frame of the day on a UTC index, the picked units in UTC, the
        experiment name and the market time zone.
    Output: the line. The hours are those of the market day of the first
        row, so a day of 24 hours with a missing row gets no line. On a day
        of 25 hours the line also names the units that the table leaves out,
        when these are at most one hour: the slider ends at 24.
    """
    start, end = day_bounds(frame.index[0].tz_convert(market_tz).date(), market_tz)
    hours = (end - start).total_seconds() / 3600
    if hours == 23:
        return CLOCKS_FORWARD
    if hours != 25:
        return None
    left_out = point_forecast(frame).count() - len(picked)
    if len(picked) == 0 or not 0 < left_out <= units_for_hours(frame.index, 1):
        return CLOCKS_BACK
    most = "most expensive one is" if left_out == 1 else f"{left_out} most expensive ones are"
    return (f"{CLOCKS_BACK} The table holds {len(picked)} of the {len(frame)} "
            f"{UNIT_WORDS[experiment]}s: the {most} not in it.")


def negative_line(frame: pd.DataFrame) -> str | None:
    """Return the line on a delivery day with a price below 0, or None when no price is.

    Input: the frame of the day, with prices in EUR/MWh.
    Output: the line. It names the forecast, the actual price or both, and
        says what a negative price means. The bands do not count, and neither
        does a price just below 0 that the page shows as 0.00.
    """
    prices = {"forecast": point_forecast(frame)}
    if ACTUAL in frame:
        prices["actual price"] = frame[ACTUAL]
    below = [name for name, values in prices.items()
             if any(price < 0 for price in shown_prices(values))]
    if not below:
        return None
    verb = "falls" if len(below) == 1 else "fall"
    return f"The {' and the '.join(below)} {verb} below 0 on this day. {NEGATIVE_PRICE}"


def show_cheapest(frame: pd.DataFrame, picked: pd.DatetimeIndex, experiment: str,
                  market_tz: str) -> None:
    """Show the table of the cheapest units, with a sentence and a caption above it.

    Input: the frame of the day on a UTC index with prices in EUR/MWh, at
        least one picked unit in UTC, the experiment name and the market
        time zone.
    Output: nothing. The table has one row per picked unit and opens in rank
        order: Rank 1 is the cheapest unit, and of two units with the same
        forecast the earlier one ranks first. The time column holds the time
        of the unit in market time, shown as HH:mm with CET or CEST. The
        grid of st.dataframe sorts it by the wall-clock text, so on a day of
        25 hours a sort by time puts 02:00 CET before 02:00 CEST. The price
        columns hold numbers. The hourly table shows every row. The
        15-minute table scrolls when it has more than AUTO_ROWS rows, and
        the caption then says so.
    """
    ranked = point_forecast(frame)[picked].sort_values(kind="stable")
    table = pd.DataFrame({"Rank": range(1, len(ranked) + 1),
                          TIME_COLUMN: ranked.index.tz_convert(market_tz),
                          f"Forecast, {UNIT}": shown_prices(ranked)})
    if ACTUAL in frame:
        table[f"Actual price, {UNIT}"] = shown_prices(frame.loc[ranked.index, ACTUAL])
    height = TABLE_HEIGHTS[experiment]
    scroll = (f" Scroll inside the table to see all {len(table)} rows."
              if height == "auto" and len(table) > AUTO_ROWS else "")
    st.markdown(f"Ranked by price, the cheapest first: the "
                f"{counted(len(table), UNIT_WORDS[experiment])} with the lowest forecast.")
    st.caption(SORT_CAPTION + scroll)
    columns = {name: st.column_config.NumberColumn(format=PRICE_FORMAT)
               for name in table.columns[2:]}
    columns[TIME_COLUMN] = st.column_config.DatetimeColumn(format=UNIT_FORMAT, timezone=market_tz)
    st.dataframe(table, hide_index=True, column_config=columns, height=height)


def shown_prices(prices: pd.Series) -> list[float]:
    """Return prices as the numbers that price_text shows. An empty price stays empty."""
    return [float(price_text(price)) for price in prices]


def show_coverage(config: dict, model: str, experiment: str, zone_key: str) -> bool:
    """Write the measured coverage of the ranges of a model, when it is saved.

    Input: the config, the model, the experiment name and the zone key.
    Output: True when the block was written, else False. A heading and one
        line with the share of the test-day prices of the zone that fell
        inside each range, read from the saved results rows. The line names
        the test days, because the day on screen need not be one of them. No
        block for a model without a line under dashboard.intervals, and none
        when no such row is saved.
    """
    quantile_name = config["dashboard"]["intervals"].get(model)
    if quantile_name is None:
        return False
    shares = coverage(config, quantile_name, experiment, zone_key)
    if shares is None:
        return False
    inside = " and ".join(f"inside the {name.removeprefix(COVERAGE)}% range in {share:.1%} of the "
                          f"{UNIT_WORDS[experiment]}s" for name, share in shares.items())
    st.markdown(f"**{COVERAGE_HEADING}**")
    st.markdown(f"Measured for {zone_labels(config)[zone_key]} on the "
                f"{len(split_days(config, TEST))} test days, past days that were kept aside to "
                f"check the models: the real price was {inside}.")
    return True


if __name__ == "__main__":
    main()
