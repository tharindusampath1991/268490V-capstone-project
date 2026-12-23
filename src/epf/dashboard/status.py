"""The rules of the dashboard page on the status of a run, on the ranges and on an unusual day.

Input: the status row of one zone, as read_live of epf.dashboard.loaders
returns it, a delivery day in market time, the frame of a delivery day with a
UTC index and prices in EUR/MWh, or the config, which names the columns that a
zone does not use and the models with saved ranges. Output: the line that the
page shows, or the answer that the page needs to write it. The other rows of a
status file decide whether a value of a row is a number, True or False, or a
text, so every value is compared as text. The clock is not read here: the page
hands over the day of today. No function imports streamlit, reads a data file or
writes a file.
"""

from datetime import date

import pandas as pd

from epf.dashboard.charts import point_forecast, quantile_columns, unit_step
from epf.dashboard.cheapest import units_for_hours
from epf.dashboard.words import UNIT_WORDS, counted, model_name, shown_prices
from epf.data.clean import ENTSOE_NAMES, dropped_columns
from epf.evaluation.backtest import ACTUAL
from epf.live.tables import FIRST_COLUMNS, LAST_COLUMNS
from epf.live.window import day_bounds

NOT_USED = ("not used for this zone, because some of the past years measured had too few values "
            "of it")
SEPARATE_FITS = ("The line and the ranges come from separate fits, so the line can lie outside the "
                 "50% range.")
NEGATIVE_PRICE = "A negative price means that the seller pays the buyer to take the electricity."
CLOCKS_FORWARD = ("The clocks go forward on this day, so it has 23 hours: there is no hour at "
                  "02:00.")
CLOCKS_BACK = ("The clocks go back on this day, so it has 25 hours: the hour at 02:00 comes twice, "
               "first in CEST and then in CET.")


def is_late(row: dict) -> bool:
    """Say whether a run was made after the gate closure.

    Input: the status row of read_live.
    Output: True when after_gate_closure of the row is True or the text "True".
        An empty cell is no late run.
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


def status_lines(day: date, today: date, row: dict) -> list[str]:
    """Return the limits of a live forecast, one short plain line each.

    Input: the delivery day and the day of today, both in market time, and
        the status row of read_live for a forecast that was made.
    Output: at most two lines: how old the forecast is, when its day is not
        tomorrow, and how many prices were filled. Empty when neither holds.
    """
    age = age_line(day, today, has_forecast=True)
    lines = [age] if age else []
    units, days = filled_prices(row)
    if units != "0":
        verb = "was" if units == "1" else "were"
        lines.append(f"{counted(units, 'missing past price')} {verb} filled, on "
                     f"{counted(len(days), 'day')}.")
    return lines


def age_line(day: date, today: date, has_forecast: bool) -> str | None:
    """Return the line on the age of the newest run, or None when its day is after today.

    Input: the delivery day of the run and the day of today, both in market
        time, and whether the zone on screen has a forecast of that run.
    Output: the line. It speaks of the forecast when the zone has one, and
        of the run when it has none. A run that stopped on an error leaves no
        folder, so the page knows the saved runs only, and the line says so.
    """
    age = (today - day).days
    if age < 0:
        return None
    how_old = f"is old: its day was {counted(age, 'day')} ago."
    if has_forecast:
        return f"This forecast {how_old if age else 'is for today.'} No newer one exists."
    return f"The newest saved run {how_old if age else 'was for today.'}"


def status_groups(row: dict) -> list[str]:
    """Return the forecast groups of a status row, in the order of the file.

    Input: the status row of read_live.
    Output: every key outside FIRST_COLUMNS and LAST_COLUMNS. Each is a
        forecast group of the model.
    """
    return [name for name in row if name not in [*FIRST_COLUMNS, *LAST_COLUMNS]]


def input_status(config: dict, row: dict, group: str, units: str) -> str:
    """Return in words whether an input of the delivery day was complete.

    Input: the config, the status row of read_live, which names its zone, a
        forecast group of the row, and the units of the delivery day in
        words, such as "24 hours".
    Output: the words. The value of the group is the count of the units
        without a value, or a text of the update job when the live table of
        the zone had no column of the group. Such an input is not used when
        dropped_by_config says so. NOT_USED gives the reason, the measured
        coverage of docs/coverage_gate.md: at least two years of every
        dropped column are below coverage_gate.forecast_min_share. Else
        ENTSO-E returned none of the columns that the config keeps, and no
        data was received.
    """
    value = str(row[group])
    if value.isdigit():
        return "complete" if int(value) == 0 else f"missing for {value} of {units}"
    if dropped_by_config(config, row["zone"], group):
        return NOT_USED
    return "no data received"


def dropped_by_config(config: dict, zone_key: str, group: str) -> bool:
    """Say whether the config leaves a zone without any column of a forecast group.

    Input: the config, the zone key and the name of a forecast group.
    Output: True when coverage_gate.drop_columns drops, for this zone, every
        column that features.forecasts sums into the group. The first list
        holds raw ENTSO-E names, and ENTSOE_NAMES gives their names in the
        tables. False when one column of the group is kept: the job then
        uses the group as soon as ENTSO-E returns that column. False too for
        a group that features.forecasts does not hold.
    """
    columns = config["features"]["forecasts"].get(group, [])
    dropped = {ENTSOE_NAMES.get(name) for name in dropped_columns(config, zone_key)}
    return bool(columns) and dropped.issuperset(columns)


def empty_groups(config: dict, row: dict) -> list[str]:
    """Return the forecast groups with at least one empty value on the delivery day.

    Input: the config and the status row of read_live for a forecast that was
        made.
    Output: every group of status_groups for which has_empty_value holds, in
        the order of the file.
    """
    return [group for group in status_groups(row) if has_empty_value(config, row, group)]


def has_empty_value(config: dict, row: dict, group: str) -> bool:
    """Say whether a forecast group has at least one empty value on the delivery day.

    Input: the config, the status row of read_live, which names its zone, and
        a forecast group of the row.
    Output: True when the count of the group is above 0. True too for a group
        without a count, because no value of it was received, unless
        dropped_by_config says that the zone does not use it.
    """
    value = str(row[group])
    if value.isdigit():
        return int(value) > 0
    return not dropped_by_config(config, row["zone"], group)


def ranges_line(config: dict, frame: pd.DataFrame, model: str) -> str:
    """Return the line on the ranges of a saved day.

    Input: the config, the frame of the day that read_saved returned, and the
        setting name of its model.
    Output: the model that the ranges come from, with SEPARATE_FITS when
        has_separate_fits says so. For a frame without ranges, the names of
        the models that have saved ones.
    """
    name = model_name(config, model)
    if quantile_columns(frame):
        line = f"The ranges on the chart come from the saved forecasts of the model {name}."
        return f"{line} {SEPARATE_FITS}" if has_separate_fits(frame) else line
    # A model name can hold a comma, so the names are parted by semicolons.
    banded = "; ".join(model_name(config, each) for each in config["dashboard"]["intervals"])
    return (f"No ranges are shown: none are saved for this day for the model {name}. The models "
            f"with saved ranges are: {banded}.")


def has_separate_fits(frame: pd.DataFrame) -> bool:
    """Say whether the forecast of a day comes from another fit than its ranges.

    Input: a frame with quantile columns, in EUR/MWh.
    Output: True when the forecast of one unit equals no quantile value of
        that unit. A forecast from the fit of the ranges is their median. The
        levels of a unit are sorted before they are saved, so this median can
        stand at the level beside its own. A unit with an empty value does
        not count.
    """
    columns = list(quantile_columns(frame).values())
    forecast = point_forecast(frame)
    complete = forecast.notna() & frame[columns].notna().all(axis=1)
    from_ranges = frame[columns].eq(forecast, axis=0).any(axis=1)
    return bool((complete & ~from_ranges).any())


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
    if len(picked) == 0 or not 0 < left_out <= units_for_hours(unit_step(frame.index), 1):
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
