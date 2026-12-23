"""The words of the dashboard page: the names of the models, the inputs and the days.

Input: the config, with a name and one sentence per model under
dashboard.model_names, the name of an input column, or a date. Output: the text
that the page shows. The names of the models come from the config only, so the
code names no model. No function imports streamlit, reads a data file or writes
a file.
"""

from datetime import date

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
    return f"{WEEKDAYS[day.weekday()]} {day.day} {MONTHS[day.month - 1]} {day.year}"
