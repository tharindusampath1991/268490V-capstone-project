"""Tests for the words of the dashboard page, src/epf/dashboard/words.py.

They use a small config built here and the project config. No network and no
file under data/.
"""

import locale
import re
from datetime import date

import numpy as np
import pandas as pd
import pytest

from epf.config import REPO_ROOT, load_config
from epf.dashboard.words import (
    counted,
    input_name,
    joined,
    long_day,
    model_about,
    model_name,
    period_name,
    price_text,
    shown_prices,
)

WORDS_PATH = REPO_ROOT / "src" / "epf" / "dashboard" / "words.py"
GERMAN = ("de_DE.UTF-8", "de_DE", "de-DE")   # the name of the locale differs by system
CONFIG = {"dashboard": {"model_names": {
    "first_7": {"name": "First model", "about": "It reads one week."},
    "second_84": {"name": "Second model", "about": "It reads twelve weeks."}}}}


@pytest.fixture
def german_locale():
    """Set the date names of the process to German, and set the old locale back after the test."""
    old = locale.setlocale(locale.LC_TIME)
    for name in GERMAN:
        try:
            locale.setlocale(locale.LC_TIME, name)
            break
        except locale.Error:
            continue
    else:
        pytest.skip("This computer has no German locale.")
    yield
    locale.setlocale(locale.LC_TIME, old)


def test_a_model_gets_the_name_and_the_sentence_of_its_own_entry():
    assert model_name(CONFIG, "first_7") == "First model"
    assert model_about(CONFIG, "first_7") == "It reads one week."
    assert model_name(CONFIG, "second_84") == "Second model"
    assert model_about(CONFIG, "second_84") == "It reads twelve weeks."


@pytest.mark.parametrize("words_of", [model_name, model_about])
def test_a_model_without_an_entry_is_refused_by_its_name(words_of):
    with pytest.raises(ValueError, match="third_1 has no entry under dashboard.model_names"):
        words_of(CONFIG, "third_1")


@pytest.mark.parametrize("group, name", [
    ("load_forecast", "Load forecast"),
    ("wind_forecast", "Wind forecast"),
    ("solar_forecast", "Solar forecast"),
    ("a_new_input", "A new input")])
def test_an_input_is_named_from_its_column_by_one_rule(group, name):
    assert input_name(group) == name


@pytest.mark.parametrize("day, text", [
    (date(2026, 12, 23), "Wednesday 23 December 2026"),
    (date(2026, 10, 25), "Sunday 25 October 2026"),
    (date(2026, 6, 1), "Monday 1 June 2026")])
def test_a_day_is_written_out_without_a_leading_zero(day, text):
    assert long_day(day) == text


def test_every_weekday_and_every_month_has_its_english_name():
    week = [long_day(date(2026, 6, day)).split()[0] for day in range(1, 8)]
    year = [long_day(date(2026, month, 1)).split()[2] for month in range(1, 13)]

    assert week == ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    assert year == ["January", "February", "March", "April", "May", "June", "July", "August",
                    "September", "October", "November", "December"]


def test_the_names_of_a_day_do_not_follow_the_locale_of_the_computer(german_locale):
    day = date(2026, 12, 23)

    assert day.strftime("%A") == "Mittwoch"
    assert long_day(day) == "Wednesday 23 December 2026"


def test_a_period_is_named_by_its_first_and_its_last_day_without_the_weekday():
    # Three test days end on the last day of the data, and two validation days stand before them.
    config = {"market": {"timezone": "Europe/Berlin"},
              "data": {"start": "2026-01-01", "end": "2026-03-01"},
              "splits": {"validation_start": "2026-02-25", "test_start": "2026-02-27"}}

    assert period_name(config, "validation") == "25 February 2026 to 26 February 2026"
    assert period_name(config, "test") == "27 February 2026 to 1 March 2026"


@pytest.mark.parametrize("count, text", [
    (0, "0 days"), (1, "1 day"), ("1", "1 day"), (2, "2 days"), ("96", "96 days")])
def test_a_count_gets_the_noun_for_one_only_when_it_is_1(count, text):
    assert counted(count, "day") == text


@pytest.mark.parametrize("parts, text", [
    (["one"], "one"), (["one", "two"], "one and two"),
    (["one", "two", "three"], "one, two and three")])
def test_a_list_has_and_before_its_last_part(parts, text):
    assert joined(parts) == text


@pytest.mark.parametrize("value, text", [
    (-0.004, "0.00"), (-0.0, "0.00"), (-0.006, "-0.01"), (0.0, "0.00"), (71.494, "71.49"),
    (-80.0, "-80.00")])
def test_a_price_just_below_0_is_never_shown_as_minus_0(value, text):
    assert price_text(value) == text


def test_the_shown_prices_are_the_numbers_of_the_texts_and_an_empty_price_stays_empty():
    shown = shown_prices(pd.Series([71.494, -0.004, np.nan, -80.0]))

    assert shown[:2] == [71.49, 0.0] and shown[3] == -80.0
    assert not np.signbit(shown[1])
    assert np.isnan(shown[2])


def test_the_words_code_names_no_model_and_no_zone_and_does_not_import_streamlit():
    config = load_config()
    names = list(config["models"])
    names += [str(zone[key]) for zone in config["zones"] for key in ("key", "energy_charts")]
    names += [zone["country"] for zone in config["zones"]]

    text = WORDS_PATH.read_text(encoding="utf-8")

    assert [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)] == []
    assert re.search(r"^\s*(import|from)\s+streamlit", text, flags=re.MULTILINE) is None
