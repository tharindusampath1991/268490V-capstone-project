"""Tests for the words of the dashboard page, src/epf/dashboard/words.py.

They use a small config built here and the project config. No network and no
file under data/.
"""

import locale
import re
from datetime import date

import pytest

from epf.config import REPO_ROOT, load_config
from epf.dashboard.words import input_name, long_day, model_about, model_name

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


def test_the_words_code_names_no_model_and_no_zone_and_does_not_import_streamlit():
    config = load_config()
    names = list(config["models"])
    names += [str(zone[key]) for zone in config["zones"] for key in ("key", "energy_charts")]
    names += [zone["country"] for zone in config["zones"]]

    text = WORDS_PATH.read_text(encoding="utf-8")

    assert [name for name in names if re.search(rf"\b{re.escape(name)}\b", text)] == []
    assert re.search(r"^\s*(import|from)\s+streamlit", text, flags=re.MULTILINE) is None
