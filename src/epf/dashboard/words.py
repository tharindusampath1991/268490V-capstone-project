"""The words of the dashboard page: names, days, periods, counts, lists and prices as text.

Input: the config, with a name and one sentence per model under
dashboard.model_names, the name of an input column, a date in market time, a
count, a list of texts or a price in EUR/MWh. Output: the text that the page
shows, or for shown_prices the numbers that it shows. The names of the models
come from the config only, so the code names no model. No function imports
streamlit, reads a data file or writes a file.
"""

from datetime import date

import pandas as pd

from epf.dashboard.loaders import split_days

UNIT_WORDS = {"H": "hour", "Q": "quarter-hour"}   # experiment name to one market time unit
# Written out here, because strftime and the calendar module follow the locale of the computer.
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December")


def _model_entry(config: dict, model: str) -> dict:
    """Return the entry of a model under dashboard.model_names.

    Raises ValueError, naming the model, when it has no entry.
    """
    entries = config["dashboard"]["model_names"]
    if model not in entries:
        raise ValueError(f"Model {model} has no entry under dashboard.model_names in the config.")
    return entries[model]


def model_name(config: dict, model: str) -> str:
    """Return the name of a model as the page shows it.

    Input: the dictionary returned by load_config and the setting name of the model.
    Output: its plain name.
    Raises ValueError, naming the model, when it has no entry under dashboard.model_names.
    """
    return _model_entry(config, model)["name"]


def model_about(config: dict, model: str) -> str:
    """Return the one sentence that says what a model is.

    Input: the dictionary returned by load_config and the setting name of the model.
    Output: its about line.
    Raises ValueError, naming the model, when it has no entry under dashboard.model_names.
    """
    return _model_entry(config, model)["about"]


def input_name(group: str) -> str:
    """Return the name of a model input as words.

    Input: the name of an input column of the status file, such as "load_forecast".
    Output: the same words with spaces and one capital letter, such as "Load forecast".
    """
    return group.replace("_", " ").capitalize()


def long_day(day: date) -> str:
    """Return a date written out in English, whatever the locale of the computer is.

    Input: a delivery day. It is a calendar date in market time and is not converted.
    Output: the weekday, the day, the month and the year, such as "Wednesday 23 December 2026".
    """
    return f"{WEEKDAYS[day.weekday()]} {_day_month_year(day)}"


def period_name(config: dict, split: str) -> str:
    """Return the first and the last delivery day of a split, such as "1 May 2026 to 9 June 2026".

    Input: the config and the split name.
    Output: the two days, calendar dates in market time, with "to" between them.
    """
    days = split_days(config, split)
    return f"{_day_month_year(days[0])} to {_day_month_year(days[-1])}"


def counted(count: int | str, noun: str) -> str:
    """Return a count with its noun, such as "1 day" or "2 days".

    Input: the count, a number or a text, and the noun for one.
    Output: the count and the noun, with an s unless the count is 1.
    """
    return f"{count} {noun}" if str(count) == "1" else f"{count} {noun}s"


def joined(parts: list[str]) -> str:
    """Return a list as one text, such as "a, b and c".

    Input: at least one text.
    Output: the texts with commas between them, and with "and" before the last.
    """
    *others, last = parts
    return f"{', '.join(others)} and {last}" if others else last


def price_text(price: float) -> str:
    """Return a price as the page shows it.

    Input: a price in EUR/MWh.
    Output: the price with two decimals. A price that rounds to 0 has no minus sign.
    """
    return f"{price:z.2f}"


def shown_prices(prices: pd.Series) -> list[float]:
    """Return prices as the numbers that price_text shows.

    Input: prices in EUR/MWh.
    Output: one number per price, in the same order. An empty price stays empty.
    """
    return [float(price_text(price)) for price in prices]


def _day_month_year(day: date) -> str:
    """Return a calendar date with its English month, such as "23 December 2026"."""
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"
