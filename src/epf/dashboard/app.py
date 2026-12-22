"""The dashboard page: the price forecast of one zone and one delivery day on screen.

Usage, from the repo root:
    .venv\\Scripts\\python -m streamlit run src/epf/dashboard/app.py

The page shows every zone of the config alike, by the name that zones.py
gives it, and each table by its name in TABLES, or by TABLE_WORDS inside a
sentence. Under the zone picker a map of zones.py shows the cities of every
zone and centres on the picked zone. A click on a city picks its zone. The
tab Next day shows the newest forecast of the daily update job,
python -m epf.live.update, with the status of its run, and a note when the
model read prices that the job filled. The tab Saved days shows a saved
forecast of the backtest beside the actual price. Both tabs show the bands of
the saved quantiles, the cheapest hours of the forecast and the measured
coverage of the bands. Under that coverage the tab Next day adds one sentence
when an input of the delivery day was empty.

Reads, through epf.dashboard.loaders: the live files under paths.live, the
saved forecasts under paths.forecasts and the quantile results file under
paths.results. The page writes no file, starts no download, runs no model and
scores nothing. It keeps nothing between two runs, so a new forecast of the
update job is on screen after the next click. It holds no rule of its own:
loaders.py reads, charts.py draws, cheapest.py picks the cheapest units and
zones.py names the zones and builds their map. The browser fetches the tiles of
the map from CARTO, so the map needs the internet.

Time zones: every frame has a UTC index. Every time on screen is market time,
market.timezone of the config. The page converts for display only.
"""

from functools import partial

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from epf.config import load_config, ordered_zones
from epf.dashboard.charts import forecast_figure, point_forecast, quantile_columns
from epf.dashboard.cheapest import cheapest_units, units_for_hours
from epf.dashboard.loaders import COVERAGE, coverage, live_days, read_live, read_saved, split_days
from epf.dashboard.zones import zone_from_selection, zone_labels, zone_map
from epf.eda.price_plots import UNIT
from epf.evaluation.backtest import ACTUAL
from epf.evaluation.comparison_plots import model_colours
from epf.evaluation.firmness import REFERENCE
from epf.live.tables import FIRST_COLUMNS, LAST_COLUMNS

TITLE = "Next-day electricity price forecast"
CAPTION = ("The price forecast of one zone for one delivery day, with its bands and its cheapest "
           "hours. The page only reads saved files: it downloads nothing and runs no model.")
TABLES = {"H": "Hourly", "Q": "15 minutes"}   # experiment name to its name on the page
TABLE_WORDS = {"H": "hourly", "Q": "15-minute"}   # experiment name to its word in a sentence
TITLE_SEPARATOR = " · "
RUN_FORMAT = "%Y-%m-%d %H:%M"
ORDER_COLUMN = "Order"
ORDER_HELP = "Place of the unit in the day, in time order"
TIME_COLUMN = "Time, market time"
# A momentJS format of st.dataframe. z gives CET or CEST: a day of 25 hours has 02:00 twice.
UNIT_FORMAT = "HH:mm z"
SORT_CAPTION = "Click a column header to sort."
MAP_CAPTION = "Click a city to pick its zone. Map tiles © CARTO, © OpenStreetMap."
MAP_HEIGHT = 280   # pixels
# The toolbar of a chart reaches 44 px above the chart. The space adds 24 px and one more
# gap of 16 px, so the toolbar ends below the zone picker.
MAP_GAP = 24       # pixels


def main(config: dict | None = None) -> None:
    """Draw the whole page: the title, the sidebar and the two tabs.

    Input: the config. None loads config/config.yaml.
    Output: nothing. Streamlit runs this from the top on every click.
    """
    # Streamlit runs the page in a thread that is not the main one. A backend that opens
    # windows fails there, so the figures are drawn in memory.
    matplotlib.use("Agg")
    config = load_config() if config is None else config
    st.set_page_config(page_title=TITLE)
    st.title(TITLE)
    st.caption(CAPTION)
    zone_key, experiment, hours = sidebar(config)
    next_day, saved_days = st.tabs(["Next day", "Saved days"])
    with next_day:
        show_next_day(config, zone_key, experiment, hours)
    with saved_days:
        show_saved_days(config, zone_key, experiment, hours)


def sidebar(config: dict) -> tuple[str, str, int]:
    """Draw the three pickers of the sidebar, with the zone map, and return what they hold.

    Input: the config.
    Output: the zone key, the experiment name, H or Q, and the number of
        cheapest hours to pick. The pickers show the name of each zone and
        table, and hold the zone key and the experiment name. The zone map
        stands under the zone picker, MAP_GAP pixels lower. A click on a city
        runs pick_zone_on_map before the page runs again, so the picker and
        the map show one zone. The key of the map holds the zone key, so the
        map is built anew, without a selection, whenever the zone changes.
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
    experiment = st.sidebar.radio("Table", list(TABLES), format_func=TABLES.get, key="table")
    hours = st.sidebar.slider("Cheapest hours", 1, settings["max_hours"],
                              settings["default_hours"], key="hours")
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
    """Show the newest forecast of the update job for one zone and table, with its status.

    Input: the config, the zone key, the experiment name and the hours to pick.
    Output: nothing. The text names the zone and the table by their names on
        the page. One line stands in place of the chart when no run was
        made yet, when the run has no row of the zone, or the zone no forecast.
        A zone that the status marks as not made gets the reason of its row.
        A zone that it marks as made, without a forecast file, gets the line
        that the file is missing. read_live reads made as True or False.
        When the coverage line is written, the note of show_empty_inputs
        follows it. Without a coverage line there is no such note.
    """
    zone, table = zone_labels(config)[zone_key], TABLE_WORDS[experiment]
    days = live_days(config, experiment)
    if not days:
        st.info(f"No live forecast exists yet for the {table} table. "
                "`python -m epf.live.update` makes one.")
        return
    day, model = days[-1], config["live"]["model"]
    frame, row = read_live(config, experiment, day, zone_key)
    if row is None:
        st.info(f"No live forecast exists for {zone} on the {table} table "
                f"for delivery day {day}.")
        return
    run_time = pd.Timestamp(row["run_utc"]).tz_convert(config["market"]["timezone"])
    st.markdown(f"Delivery day **{day}**. Model `{model}`. "
                f"Run at {run_time.strftime(RUN_FORMAT)} market time.")
    if frame is None:
        why = "Its forecast file is missing." if row["made"] else row["reason"]
        st.warning(f"{zone} has no forecast for this day. {why}")
        return
    show_status(config, row)
    show_fill(config, row)
    title = TITLE_SEPARATOR.join([zone, TABLES[experiment], str(day), model])
    show_forecast(config, frame, hours, title, model)
    if show_coverage(config, model, experiment, zone_key):
        show_empty_inputs(row)


def status_groups(row: dict) -> list[str]:
    """Return the forecast groups of a status row, in the order of the file.

    Input: the status row of read_live.
    Output: every key outside FIRST_COLUMNS and LAST_COLUMNS. Each is a
        forecast group of the model.
    """
    return [name for name in row if name not in [*FIRST_COLUMNS, *LAST_COLUMNS]]


def show_status(config: dict, row: dict) -> None:
    """Write the status of a forecast that was made: its context and its inputs.

    Input: the config and the status row of read_live. A value of the row can
        be a number, True or False, or a text, so it is written and compared
        as text. The value of a forecast group is written as the file holds
        it: a count, or the text of the update job for a group that has no
        column in the live table.
    """
    start = pd.Timestamp(row["context_start"]).date()
    st.markdown(f"Context: {row['context_days']} days of prices, from {start}.")
    for group in status_groups(row):
        st.markdown(f"Input `{group}`, market time units of the delivery day without a value: "
                    f"{row[group]}")
    if str(row["after_gate_closure"]) == "True":
        st.warning("This run was made after the gate closure of "
                   f"{config['live']['gate_closure_hour']}:00 market time on the day before "
                   "delivery. No price of the delivery day was saved or handed to the model.")


def show_fill(config: dict, row: dict) -> None:
    """Write one note on the filled prices that the model read for a forecast.

    Input: the config and the status row of read_live for a forecast that
        was made. filled_units is the count of these prices, a number or a
        text. filled_days names their delivery days in market time, as ISO
        dates with a space between them.
    Output: nothing. The note names the count, the days and the lag of the
        fill in days. The lag is lag_days of the seasonal naive forecast,
        the reference model, in the config. No note when the count is 0 or
        its cell is empty. No note either when the row has no filled_units:
        a status file without the two columns comes from a job that filled
        nothing.
    """
    units = str(row.get("filled_units", ""))
    if units in ("", "0"):
        return
    days = ", ".join(str(row["filled_days"]).split())
    lag_days = config["models"][REFERENCE]["lag_days"]
    noun = "price" if units == "1" else "prices"
    st.info(f"The model read {units} filled {noun}, on {days}. A filled price is an empty "
            f"price that was replaced by the price {lag_days} days before it. This is an "
            "assumption: the model read a filled price as if it were a real price. No forecast "
            "of the backtest was made this way.")


def show_empty_inputs(row: dict) -> None:
    """Write one sentence under the coverage line when an input of the delivery day was empty.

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
    names = ", ".join(f"`{group}`" for group in empty)
    st.info("The measured coverage may not hold for this forecast: the model made it with at "
            f"least one empty value of the delivery day in {names}, and on the test days the "
            "model had its inputs wherever the frozen tables hold them.")


def show_saved_days(config: dict, zone_key: str, experiment: str, hours: int) -> None:
    """Show a saved forecast of the backtest beside the actual price.

    Input: the config, the zone key, the experiment name and the hours to pick.
    Output: nothing. The text names the zone and the table by their names on
        the page. The split, the delivery day and the model are picked in
        the tab. One line stands in place of the chart when no forecast is
        saved for the choice.
    """
    zone, table = zone_labels(config)[zone_key], TABLE_WORDS[experiment]
    intervals = config["dashboard"]["intervals"]
    left, middle, right = st.columns(3)
    split = left.selectbox("Split", config["dashboard"]["history_splits"], key="split")
    day = middle.selectbox("Delivery day", split_days(config, split), key="day")
    model = right.selectbox("Model", config["backtest"]["test_models"], key="model")
    frame = read_saved(config, model, experiment, split, zone_key, day)
    if frame is None:
        st.info(f"No saved forecast exists for `{model}` in {zone} on the {table} table, "
                f"{split} day {day}.")
        return
    title = TITLE_SEPARATOR.join([zone, TABLES[experiment], str(day), model])
    show_forecast(config, frame, hours, title, model)
    if quantile_columns(frame):
        st.markdown(f"The bands are the saved quantile forecasts `{intervals[model]}`.")
    else:
        st.markdown(f"No bands are shown: no quantile forecast of `{model}` is saved for this "
                    f"day. The models with saved quantile forecasts are {', '.join(intervals)}.")
    show_coverage(config, model, experiment, zone_key)


def show_forecast(config: dict, frame: pd.DataFrame, hours: int, title: str, model: str) -> None:
    """Draw the chart of one delivery day and list its cheapest market time units.

    Input: the config, a frame of a loader with a UTC index and prices in
        EUR/MWh, the hours to pick, the title of the chart and the model,
        which gets its colour of the report figures.
    Output: nothing. The figure is closed after it is shown. The table has
        one row per picked unit and opens in rank order: Rank 1 is the
        cheapest unit, and of two units with the same forecast the earlier
        one ranks first. Order is the place of the unit among all the units
        of the frame, from 1 for the first unit of the day in UTC, so a sort
        by Order is in the order of the day. The time column holds the time
        of the unit in market time, shown as HH:mm with CET or CEST. The
        grid of st.dataframe sorts it by the wall-clock text, so on a day of
        25 hours a sort by time puts 02:00 CET before 02:00 CEST. The price
        columns hold numbers. A frame of fewer than two rows has no step
        between two units, so nothing is picked from it.
    """
    market_tz = config["market"]["timezone"]
    forecast = point_forecast(frame)
    picked = frame.index[:0]
    if len(frame) >= 2:
        picked = cheapest_units(forecast, units_for_hours(frame.index, hours))
    colour = model_colours(config["backtest"]["test_models"], REFERENCE)[model]
    figure = forecast_figure(frame, picked, title, market_tz, colour)
    st.pyplot(figure)
    plt.close(figure)
    if len(picked) == 0:
        st.info("No cheapest hours are marked: the forecast of this day holds fewer than two "
                "values.")
        return
    ranked = forecast[picked].sort_values(kind="stable")
    table = pd.DataFrame({"Rank": range(1, len(ranked) + 1),
                          ORDER_COLUMN: frame.index.get_indexer(ranked.index) + 1,
                          TIME_COLUMN: ranked.index.tz_convert(market_tz),
                          f"Forecast, {UNIT}": ranked.round(2).to_numpy()})
    if ACTUAL in frame:
        table[f"Actual price, {UNIT}"] = frame.loc[ranked.index, ACTUAL].round(2).to_numpy()
    st.markdown(f"Cheapest hours: the {len(picked)} market time units with the lowest forecast.")
    st.caption(SORT_CAPTION)
    time_column = st.column_config.DatetimeColumn(format=UNIT_FORMAT, timezone=market_tz)
    order_column = st.column_config.NumberColumn(help=ORDER_HELP)
    st.dataframe(table, hide_index=True,
                 column_config={ORDER_COLUMN: order_column, TIME_COLUMN: time_column})


def show_coverage(config: dict, model: str, experiment: str, zone_key: str) -> bool:
    """Write the measured coverage of the bands of a model, when it is saved.

    Input: the config, the model, the experiment name and the zone key.
    Output: True when the line was written, else False. One line with the
        share of the test-day prices of the zone that fell inside each
        band, read from the saved results rows. It names the zone and the
        table by their names on the page. No line for a model without
        a line under dashboard.intervals, and none when no such row is
        saved.
    """
    quantile_name = config["dashboard"]["intervals"].get(model)
    if quantile_name is None:
        return False
    shares = coverage(config, quantile_name, experiment, zone_key)
    if shares is None:
        return False
    inside = ", ".join(f"{share:.1%} for the {name.removeprefix(COVERAGE)}% band"
                       for name, share in shares.items())
    st.markdown(f"Measured on the test days for {zone_labels(config)[zone_key]} on the "
                f"{TABLE_WORDS[experiment]} table "
                f"(`{quantile_name}`), the share of the actual prices that fell inside each "
                f"band: {inside}.")
    return True


if __name__ == "__main__":
    main()
