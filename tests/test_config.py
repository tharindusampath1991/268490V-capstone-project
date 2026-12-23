"""Tests for the config loader. They use no network and no data files."""

import re
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from entsoe.entsoe import QUARTER_MTU_SDAC_GOLIVE
from entsoe.mappings import lookup_area

from epf.config import REPO_ROOT, load_config, ordered_zones
from epf.data.clean import ENTSOE_NAMES
from epf.data.market_time import split_starts
from epf.data.validate import HOURLY, QUARTER_HOUR, WEATHER_TABLE, load_approved_gaps
from epf.evaluation import quantiles, results, widening
from epf.evaluation.backtest import build_model
from epf.evaluation.cutoff import cut_columns
from epf.evaluation.quantiles import quantile_model
from epf.evaluation.zero_shot_quantiles import zero_shot_quantile_model
from epf.features.holiday_calendar import holiday_dates


def zone_entry(key: str, group: str) -> dict:
    """One zone entry shaped like those in config/config.yaml."""
    return {"key": key, "holiday_country": "XX", "group": group}


def test_ordered_zones_puts_core_zones_before_extra_zones():
    config = {"zones": [zone_entry("A", "extra"), zone_entry("B", "core"),
                        zone_entry("C", "extra"), zone_entry("D", "core")]}

    keys = [zone.key for zone in ordered_zones(config)]

    assert keys == ["B", "D", "A", "C"]


def test_ordered_zones_rejects_an_unknown_group():
    config = {"zones": [zone_entry("A", "core"), zone_entry("B", "optional")]}

    with pytest.raises(ValueError, match="B.*optional"):
        ordered_zones(config)


def test_project_config_zone_keys_are_entsoe_area_names():
    zones = ordered_zones(load_config())

    assert zones
    for zone in zones:
        assert lookup_area(zone.key).name == zone.key


def test_project_config_switch_instant_matches_the_entsoe_client():
    market = load_config()["market"]

    switch = pd.Timestamp(market["quarter_hour_start"], tz=market["timezone"])

    assert switch == QUARTER_MTU_SDAC_GOLIVE


def test_project_config_gives_every_zone_a_weather_point_on_the_globe():
    for zone in ordered_zones(load_config()):
        point = zone.weather_point

        assert point["place"]
        assert -90 <= point["latitude"] <= 90
        assert -180 <= point["longitude"] <= 180


def test_project_config_gives_every_zone_a_country_and_cities_on_the_globe():
    for zone in ordered_zones(load_config()):
        assert zone.country, zone.key
        assert len(zone.cities) >= 1, zone.key
        for city in zone.cities:
            assert set(city) == {"name", "latitude", "longitude"}, zone.key
            assert city["name"], zone.key
            assert -90 <= city["latitude"] <= 90, city["name"]
            assert -180 <= city["longitude"] <= 180, city["name"]


def test_project_config_names_no_city_in_two_zones():
    names = [city["name"] for zone in ordered_zones(load_config()) for city in zone.cities]

    assert len(names) == len(set(names))


def test_project_config_split_dates_follow_from_the_last_delivery_day():
    config = load_config()
    last_day, splits = config["data"]["end"], config["splits"]

    if last_day is None:
        assert splits["validation_start"] is None
        assert splits["test_start"] is None
        return
    validation_start, test_start = split_starts(
        date.fromisoformat(last_day), splits["test_days"], splits["validation_days"])
    assert splits["validation_start"] == validation_start.isoformat()
    assert splits["test_start"] == test_start.isoformat()


def test_project_config_drops_only_columns_of_configured_zones_that_are_not_kept():
    config = load_config()
    gate = config["coverage_gate"]
    zone_keys = {zone.key for zone in ordered_zones(config)}
    kept = {(mark["zone"], mark["column"]) for mark in gate["keep_columns"]}

    assert gate["drop_columns"]
    for mark in gate["drop_columns"]:
        assert mark["zone"] in zone_keys
        assert (mark["zone"], mark["column"]) not in kept


def test_project_approved_gaps_cover_every_zone_and_allow_no_empty_price():
    config = load_config()
    approved = load_approved_gaps(REPO_ROOT / config["paths"]["approved_gaps"])
    drops = {(mark["zone"], ENTSOE_NAMES[mark["column"]])
             for mark in config["coverage_gate"]["drop_columns"]}

    assert list(approved) == [zone.key for zone in ordered_zones(config)]
    for zone_key, tables in approved.items():
        assert list(tables) == [HOURLY, QUARTER_HOUR, WEATHER_TABLE]
        for name in (HOURLY, QUARTER_HOUR):
            assert tables[name]["price"] == 0
            assert not any((zone_key, column) in drops for column in tables[name])


def test_project_config_gives_every_zone_holiday_categories_the_package_supports():
    for zone in ordered_zones(load_config()):
        days = holiday_dates(zone.holiday_country, zone.holiday_categories, [2026])

        assert "public" in zone.holiday_categories
        assert days


def test_ordered_zones_uses_public_holidays_when_a_zone_names_no_category():
    zones = ordered_zones({"zones": [zone_entry("A", "core")]})

    assert zones[0].holiday_categories == ("public",)


def test_project_config_holds_the_backtest_defaults_of_the_forecast_protocol():
    config = load_config()

    assert config["backtest"]["refit_every_days"] == 7
    assert config["backtest"]["history_days"] is None
    assert build_model(config, "naive").params == {"lag_days": 7}


def test_project_config_opens_the_test_days_to_naive_and_the_frozen_models_only():
    backtest = load_config()["backtest"]

    # The order of the owner's answer D16 (docs/DECISIONS.md, entry 137). Colours follow it.
    assert backtest["test_models"] == ["naive", backtest["statistical_baseline"],
                                       backtest["lightgbm_model"], "lgbm_price_826_slow",
                                       backtest["chronos2_model"], backtest["timesfm25_model"],
                                       backtest["chronos2_cov_model"],
                                       backtest["chronos2_ft_model"]]


def test_project_config_shows_four_models_in_the_forecast_week():
    config = load_config()
    backtest = config["backtest"]

    assert config["comparison"]["week_models"] == [
        backtest["statistical_baseline"], backtest["lightgbm_model"],
        backtest["chronos2_cov_model"], backtest["chronos2_ft_model"]]


def test_project_config_keeps_the_forecasts_under_the_folder_that_git_ignores():
    paths = load_config()["paths"]

    assert Path(paths["forecasts"]).parts[0] == "data"
    assert Path(paths["finetune_trial"]).parts[0] == "data"
    assert Path(paths["finetuned"]).parts[0] == "data"
    assert Path(paths["results"]).parts[0] == "reports"


# The folders of the frozen snapshot. The daily update job must never write into one of them.
FROZEN_FOLDERS = ("raw", "processed", "forecasts", "finetuned", "finetune_trial", "features")


def test_project_config_keeps_the_live_files_outside_every_frozen_folder():
    paths = load_config()["paths"]
    live = Path(paths["live"])

    assert live.parts[0] == "data"
    for key in FROZEN_FOLDERS:
        frozen = Path(paths[key])
        assert live != frozen, key
        assert frozen not in live.parents, key
        # The job writes its own raw and forecasts folders under paths.live.
        assert live not in frozen.parents, key


def test_project_config_places_every_approved_column_under_exactly_one_cut():
    config = load_config()
    columns = cut_columns(config)
    listed = [columns.price, *columns.day_ahead, *columns.delayed]
    approved = load_approved_gaps(REPO_ROOT / config["paths"]["approved_gaps"])

    assert len(listed) == len(set(listed))
    for tables in approved.values():
        for name in (HOURLY, QUARTER_HOUR):
            assert set(tables[name]) <= set(listed)


def test_project_config_builds_every_model_entry_under_its_own_name():
    config = load_config()

    for name in config["models"]:
        assert build_model(config, name).name == name


def test_project_config_holds_candidates_of_every_model_family():
    entries = load_config()["models"].values()

    families = {entry["family"] for entry in entries if "family" in entry}

    assert families == {"arima", "ets", "mstl", "lgbm", "chronos2", "chronos2_cov", "chronos2_ft",
                        "timesfm25"}


PRICE_GROUPS = ["price", "calendar"]
FORECAST_GROUPS = [*PRICE_GROUPS, "load_forecast", "wind_forecast", "solar_forecast"]
LOAD_GROUPS = [*FORECAST_GROUPS, "actual_load"]
ALL_GROUPS = [*LOAD_GROUPS, "weather"]


def lgbm_entry(groups: list[str], history_days: int | None = None, objective: str = "regression",
               trees: int = 100, params: dict | None = None) -> dict:
    """One approved LightGBM entry as config/config.yaml holds it.

    Without history_days the entry has no such key and the model receives
    every day. Without params the entry holds an empty dictionary.
    """
    entry = {"family": "lgbm", "groups": groups, "objective": objective, "trees": trees,
             "params": params or {}}
    if history_days is not None:
        entry["history_days"] = history_days
    return entry


# The approved LightGBM candidates.
LGBM_CANDIDATES = {
    "lgbm_price": lgbm_entry(PRICE_GROUPS),
    "lgbm_fcst": lgbm_entry(FORECAST_GROUPS),
    "lgbm_load": lgbm_entry(LOAD_GROUPS),
    "lgbm_all": lgbm_entry(ALL_GROUPS),
    "lgbm_load_826": lgbm_entry(LOAD_GROUPS, 826),
    "lgbm_all_826": lgbm_entry(ALL_GROUPS, 826),
    "lgbm_load_364": lgbm_entry(LOAD_GROUPS, 364),
    "lgbm_all_364": lgbm_entry(ALL_GROUPS, 364),
    "lgbm_load_826_l1": lgbm_entry(LOAD_GROUPS, 826, objective="regression_l1"),
    "lgbm_load_826_slow": lgbm_entry(LOAD_GROUPS, 826, trees=400,
                                     params={"learning_rate": 0.025}),
    "lgbm_load_826_leaves15": lgbm_entry(LOAD_GROUPS, 826, params={"num_leaves": 15}),
    "lgbm_price_826_slow": lgbm_entry(PRICE_GROUPS, 826, trees=400,
                                      params={"learning_rate": 0.025}),
}


def test_project_config_holds_the_approved_lightgbm_candidates():
    models = load_config()["models"]

    found = {name: entry for name, entry in models.items() if entry.get("family") == "lgbm"}

    assert found == LGBM_CANDIDATES


def test_project_config_names_a_frozen_statistical_baseline_that_is_a_model_entry():
    config = load_config()

    name = config["backtest"]["statistical_baseline"]

    assert "family" in config["models"][name]
    assert build_model(config, name).name == name


def test_project_config_names_a_frozen_lightgbm_model_that_is_a_model_entry():
    config = load_config()

    name = config["backtest"]["lightgbm_model"]

    assert name == "lgbm_load_826_slow"
    assert config["models"][name]["family"] == "lgbm"
    assert build_model(config, name).name == name


# The features section as it stood when the LightGBM model was frozen. A results row holds
# the entry of the model, with its groups, but not these settings.
FROZEN_FEATURES = {
    "groups": ALL_GROUPS,
    "price_lag_days": [1, 2, 3, 4, 5, 6, 7],
    "price_day_stats": ["mean", "min", "max", "last"],
    "forecasts": {"load_forecast": ["load_forecast"],
                  "wind_forecast": ["wind_onshore_forecast", "wind_offshore_forecast"],
                  "solar_forecast": ["solar_forecast"]},
    "forecast_lag_days": [1, 7],
    "actual_load_lag_days": [2],
    "weather_hour_before": ["shortwave_radiation"],
}


def test_project_config_holds_the_feature_settings_that_the_frozen_lightgbm_model_reads():
    assert load_config()["features"] == FROZEN_FEATURES


def test_project_config_holds_the_five_quantile_levels():
    backtest = load_config()["backtest"]

    assert backtest["quantile_levels"] == [0.05, 0.25, 0.5, 0.75, 0.95]


def test_project_config_builds_a_quantile_model_from_the_frozen_lightgbm_entry():
    config = load_config()
    name = config["backtest"]["lightgbm_model"]

    model = quantile_model(config)

    assert model.name == f"{name}_quantiles"
    assert model.name not in config["backtest"]["test_models"]
    assert model.name not in config["models"]
    assert model.settings == config["models"][name]
    assert model.levels == (0.05, 0.25, 0.5, 0.75, 0.95)
    assert model.features == build_model(config, name).features
    assert model.seed == config["seed"]


ZERO_SHOT_FAMILIES = ("chronos2", "timesfm25")

# The zero-shot candidates: the same four context lengths for both models.
ZERO_SHOT_CANDIDATES = {
    "chronos2_14": {"family": "chronos2", "context_days": 14},
    "chronos2_28": {"family": "chronos2", "context_days": 28},
    "chronos2_56": {"family": "chronos2", "context_days": 56},
    "chronos2_84": {"family": "chronos2", "context_days": 84},
    "timesfm25_14": {"family": "timesfm25", "context_days": 14},
    "timesfm25_28": {"family": "timesfm25", "context_days": 28},
    "timesfm25_56": {"family": "timesfm25", "context_days": 56},
    "timesfm25_84": {"family": "timesfm25", "context_days": 84},
}


def test_project_config_holds_the_zero_shot_candidates():
    models = load_config()["models"]

    found = {name: entry for name, entry in models.items()
             if entry.get("family") in ZERO_SHOT_FAMILIES}

    assert found == ZERO_SHOT_CANDIDATES


def test_project_config_pins_each_foundation_model_to_a_full_commit_hash():
    sections = load_config()["foundation_models"]

    assert set(sections) == set(ZERO_SHOT_FAMILIES)
    for section in sections.values():
        # A branch name such as main can move. A full commit hash cannot.
        assert re.fullmatch(r"[0-9a-f]{40}", section["revision"])


def test_every_zero_shot_candidate_fits_its_model_on_the_15_minute_table():
    config = load_config()
    max_horizon = config["foundation_models"]["timesfm25"]["max_horizon"]
    # Read from the loaded models on 2026-11-27: Chronos-2 takes a context of 8192 steps,
    # and TimesFM 2.5 takes 16384 steps for the context and the horizon together.
    for entry in config["models"].values():
        steps = entry.get("context_days", 0) * 96
        if entry.get("family") in ("chronos2", "chronos2_cov", "chronos2_ft"):
            assert steps <= 8192
        if entry.get("family") == "timesfm25":
            assert steps + max_horizon <= 16384


def test_project_config_forbids_timesfm_to_cut_a_forecast_at_zero():
    assert load_config()["foundation_models"]["timesfm25"]["infer_is_positive"] is False


@pytest.mark.parametrize("key, family, name", [("chronos2_model", "chronos2", "chronos2_84"),
                                               ("timesfm25_model", "timesfm25", "timesfm25_84"),
                                               ("chronos2_cov_model", "chronos2_cov", "chronos2_fcst_84"),
                                               ("chronos2_ft_model", "chronos2_ft", "chronos2_ft_84")])
def test_project_config_names_the_frozen_setting_of_each_zero_shot_model(key, family, name):
    config = load_config()

    assert config["backtest"][key] == name
    assert config["models"][name]["family"] == family
    assert build_model(config, name).name == name


def test_project_config_opens_the_test_days_to_no_zero_shot_setting_that_lost():
    backtest = load_config()["backtest"]
    opened = backtest["test_models"] + backtest["new_test_models"]

    assert set(opened) & set(ZERO_SHOT_CANDIDATES) == {"chronos2_84", "timesfm25_84"}


FORECAST_COVARIATES = ["calendar", "load_forecast", "wind_forecast", "solar_forecast"]
LOAD_COVARIATES = [*FORECAST_COVARIATES, "actual_load"]
ALL_COVARIATES = [*LOAD_COVARIATES, "weather"]

# The Chronos-2 covariate candidates A, B and C: each adds inputs to the one before it.
COV_CANDIDATES = {
    "chronos2_fcst_84": {"family": "chronos2_cov", "context_days": 84,
                         "groups": FORECAST_COVARIATES},
    "chronos2_load_84": {"family": "chronos2_cov", "context_days": 84, "groups": LOAD_COVARIATES},
    "chronos2_all_84": {"family": "chronos2_cov", "context_days": 84, "groups": ALL_COVARIATES},
}


def test_project_config_holds_the_covariate_candidates():
    models = load_config()["models"]

    found = {name: entry for name, entry in models.items()
             if entry.get("family") == "chronos2_cov"}

    assert found == COV_CANDIDATES


# The one fine-tuned Chronos-2 setting of the owner's answer D14 (docs/DECISIONS.md, entry 137).
FINETUNED = {"chronos2_ft_84": {"family": "chronos2_ft", "context_days": 84, "steps": 200,
                                "batch_size": {"H": 256, "Q": 32}, "learning_rate": 1.0e-5,
                                "lora_rank": 8, "lora_alpha": 16}}


def test_project_config_holds_the_one_fine_tuned_setting():
    models = load_config()["models"]

    found = {name: entry for name, entry in models.items()
             if entry.get("family") == "chronos2_ft"}

    assert found == FINETUNED


def test_project_config_opens_the_test_days_to_the_fine_tuned_setting_through_both_lists():
    backtest = load_config()["backtest"]

    # new_test_models keeps the record of what opened on 19 and 20 Dec (entry 137, D16).
    assert "chronos2_ft_84" in backtest["test_models"]
    assert "chronos2_ft_84" in backtest["new_test_models"]
    both = set(backtest["test_models"]) & set(backtest["new_test_models"])
    assert both == {"lgbm_price_826_slow", "chronos2_fcst_84", "chronos2_ft_84"}


def test_the_price_only_twin_differs_from_the_frozen_lightgbm_setting_in_its_groups_only():
    config = load_config()
    frozen = config["models"][config["backtest"]["lightgbm_model"]]
    twin = config["models"]["lgbm_price_826_slow"]

    assert twin["groups"] == ["price", "calendar"]
    assert {**twin, "groups": frozen["groups"]} == frozen


WINNER = "chronos2_fcst_84"

# The candidates that lost, by family. None of them may see the test days.
STATISTICAL_LOSERS = {"ets_28", "ets_56", "ets_91", "ets_182", "ets_364", "ets_auto_56",
                      "mstl_28", "mstl_56", "mstl_91", "mstl_364", "arima_28",
                      "arima_small_28", "arima_small_56", "arima_small_91"}
LGBM_LOSERS = {"lgbm_price", "lgbm_fcst", "lgbm_load", "lgbm_all", "lgbm_load_826",
               "lgbm_all_826", "lgbm_load_364", "lgbm_all_364", "lgbm_load_826_l1",
               "lgbm_load_826_leaves15"}
ZERO_SHOT_LOSERS = {"chronos2_14", "chronos2_28", "chronos2_56",
                    "timesfm25_14", "timesfm25_28", "timesfm25_56"}
COV_LOSERS = {"chronos2_fcst_84", "chronos2_load_84", "chronos2_all_84"} - {WINNER}


def test_project_config_opens_the_test_days_to_the_runs_of_19_and_20_dec():
    backtest = load_config()["backtest"]

    assert backtest["chronos2_cov_model"] == WINNER
    assert backtest["new_test_models"] == [
        WINNER, "lgbm_price_826_slow", "lgbm_load_826_slow_quantiles",
        "lgbm_load_826_slow_quantiles_widened", "chronos2_84_quantiles", f"{WINNER}_quantiles",
        "chronos2_ft_84"]


def test_every_name_of_the_second_test_list_is_a_name_that_a_command_scores():
    config = load_config()
    backtest = config["backtest"]
    lightgbm = quantile_model(config).name

    scored = {backtest["chronos2_cov_model"], "lgbm_price_826_slow", lightgbm,
              lightgbm + widening.SUFFIX,
              zero_shot_quantile_model(config, backtest["chronos2_model"]).name,
              zero_shot_quantile_model(config, backtest["chronos2_cov_model"]).name,
              backtest["chronos2_ft_model"]}

    assert set(backtest["new_test_models"]) == scored


def test_project_config_opens_the_test_days_to_no_candidate_that_lost():
    config = load_config()
    backtest = config["backtest"]
    losers = STATISTICAL_LOSERS | LGBM_LOSERS | ZERO_SHOT_LOSERS | COV_LOSERS

    opened = set(backtest["test_models"]) | set(backtest["new_test_models"])

    assert len(losers) == 32
    assert losers <= set(config["models"])
    assert not opened & losers
    assert not opened & {name + "_quantiles" for name in losers}


def test_project_config_gives_the_live_job_the_frozen_chronos2_setting_with_covariates():
    config = load_config()

    name = config["live"]["model"]

    assert config["models"][name]["family"] == "chronos2_cov"
    assert name == config["backtest"]["chronos2_cov_model"]


def test_project_config_asks_the_live_job_for_no_more_context_than_its_model_reads():
    config = load_config()
    live = config["live"]

    days = live["min_context_days"]

    assert type(days) is int   # a bool is an int too, and true would pass as 1 day
    assert 1 <= days <= config["models"][live["model"]]["context_days"]


def test_project_config_holds_a_gate_closure_hour_of_the_day_for_the_live_job():
    hour = load_config()["live"]["gate_closure_hour"]

    assert type(hour) is int
    assert 0 <= hour <= 23


def test_project_config_gives_the_dashboard_intervals_that_have_saved_quantile_rows():
    config = load_config()
    intervals = config["dashboard"]["intervals"]
    folder = REPO_ROOT / config["paths"]["results"]

    assert intervals
    assert set(intervals) <= set(config["backtest"]["test_models"])
    for group in {zone.group for zone in ordered_zones(config)}:
        saved = results.read_rows(results.results_path(folder, quantiles.KIND, group))
        assert set(intervals.values()) <= set(saved["model"]), group


def test_project_config_holds_the_hours_and_the_splits_of_the_dashboard():
    dashboard = load_config()["dashboard"]

    assert 1 <= dashboard["default_hours"] <= dashboard["max_hours"] <= 24
    assert dashboard["history_splits"] == ["validation", "test"]


def test_project_config_names_every_model_that_the_dashboard_shows():
    config = load_config()
    entries = config["dashboard"]["model_names"]
    shown = {*config["backtest"]["test_models"], config["live"]["model"]}

    assert set(entries) == shown
    for model, entry in entries.items():
        assert set(entry) == {"name", "about"}, model
        assert entry["name"].strip() and entry["about"].strip(), model
    # Two models with one name could not be told apart in the picker of the page.
    assert len({entry["name"] for entry in entries.values()}) == len(entries)


@pytest.mark.parametrize("section, keys", [
    ("live", {"model", "min_context_days", "gate_closure_hour"}),
    ("dashboard", {"default_hours", "max_hours", "history_splits", "intervals", "model_names"})])
def test_project_config_holds_no_other_key_in_the_live_and_the_dashboard_section(section, keys):
    assert set(load_config()[section]) == keys
