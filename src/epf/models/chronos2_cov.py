"""Chronos-2 with covariates as a model of the backtest.

The model is the pretrained Chronos-2 of the family chronos2, with the same
model section foundation_models.chronos2 of the config. Nothing is fitted on
the data of the project. For delivery day D it reads, from the cut inputs
(epf.evaluation.cutoff) and nothing else:

    target             the last prices before the price cut, its context
    past covariates    the covariates of its groups on the market time units
                       of the context
    future covariates  the same covariates on the market time units of D,
                       except actual load, which is known through D-2 only

The groups of a config entry choose the covariates: calendar, the day-ahead
forecast groups of features.forecasts, actual_load and weather. The forecast
sums and the weather hour come from the functions of epf.features.builder,
so LightGBM and Chronos-2 line them up by one rule. No lag is handed over.

An empty value is handed over as NaN, and the model masks it. A covariate
whose columns a zone lacks entirely is all empty. A forecast group sums the
columns the zone has, as in the feature builder. So every zone has the same
keys. Nothing is filled.

The answer is the 0.5 quantile of Chronos-2 for each market time unit of D,
in EUR/MWh, on a UTC index.

predict_quantiles gives several levels from the same pipeline call and serves
the zero-shot quantiles command, epf.evaluation.zero_shot_quantiles.

torch and chronos are imported inside chronos2.load_pipeline, on the first
call of fit.
"""

import dataclasses
from collections.abc import Callable
from datetime import date

import numpy as np
import pandas as pd

from epf.evaluation.cutoff import DayInputs
from epf.features import builder
from epf.features.builder import FeatureSettings
from epf.models.chronos2 import FAMILY as SOURCE_FAMILY
from epf.models.chronos2 import FORECAST, MEDIAN, SOURCE_KEYS, load_pipeline
from epf.models.zero_shot import CONTEXT, SECTION, context_steps, price_context

FAMILY = "chronos2_cov"
GROUPS_KEY = "groups"
CALENDAR = "calendar"
ENTRY_KEYS = ("family", CONTEXT, GROUPS_KEY)
SUNDAY = 6


def allowed_groups(features: FeatureSettings) -> tuple[str, ...]:
    """Return the groups an entry may name: calendar, the forecast groups, actual_load, weather.

    Input: the feature settings of the config. The forecast groups are the
        keys of features.forecasts, in their order.
    """
    return (CALENDAR, *features.forecasts, builder.ACTUAL_LOAD, builder.WEATHER)


def check_cov_entry(settings: dict, source: dict, allowed: tuple[str, ...]) -> None:
    """Refuse a config entry or a model section that the wrapper cannot run as written.

    Input: the settings of an entry under models, the section
        foundation_models.chronos2 of the config and the groups an entry may name.
    Raises ValueError with every problem in one line: a missing or an unknown
        key of the entry or of the section, another family, a context length
        that is not a whole number of days above 0, and a group list that is
        empty or not a list, or that holds an unknown or a repeated group.
    """
    source_name = f"{SECTION}.{SOURCE_FAMILY}"
    problems = [f"the key '{key}' is missing" for key in ENTRY_KEYS if key not in settings]
    problems += [f"the key '{key}' is unknown" for key in settings if key not in ENTRY_KEYS]
    problems += [f"the key '{key}' of {source_name} is missing"
                 for key in SOURCE_KEYS if key not in source]
    problems += [f"the key '{key}' of {source_name} is unknown"
                 for key in source if key not in SOURCE_KEYS]
    if "family" in settings and settings["family"] != FAMILY:
        problems.append(f"the family is '{settings['family']}', not '{FAMILY}'")
    days = settings.get(CONTEXT)
    # In Python a bool is an int, so True would pass as 1 day.
    if CONTEXT in settings and (not isinstance(days, int) or isinstance(days, bool) or days < 1):
        problems.append(f"{CONTEXT} must be a whole number of days above 0, not {days!r}")
    if GROUPS_KEY in settings:
        problems += group_problems(settings[GROUPS_KEY], allowed)
    if problems:
        raise ValueError(f"Entry of the family '{FAMILY}': " + "; ".join(problems) + ".")


def group_problems(groups: object, allowed: tuple[str, ...]) -> list[str]:
    """Return the problems of the group list of an entry, or an empty list.

    Input: the value of the key groups and the groups an entry may name.
    """
    if not isinstance(groups, list) or not groups:
        return [f"{GROUPS_KEY} must be a list of at least one group, not {groups!r}"]
    problems = [f"the group '{group}' is unknown" for group in groups if group not in allowed]
    repeated = [group for number, group in enumerate(groups) if group in groups[:number]]
    problems += [f"the group '{group}' is repeated" for group in dict.fromkeys(repeated)]
    return problems


def calendar_covariates(index: pd.DatetimeIndex, market_tz: str,
                        holidays: frozenset[date]) -> dict[str, np.ndarray]:
    """Return hour, quarter of the hour and weekday of each market time unit, in market time.

    Input: market time units in UTC, the market time zone and the holiday
        dates, as calendar dates in market time.
    Output: float arrays in this order. hour is the hour in market time.
        quarter_hour exists only when the units are shorter than one hour.
        weekday is 0 on Monday to 6 on Sunday, from the date in market time,
        and 6 on a holiday. No holiday column: a 0/1 column that is 0 over
        the whole context and 1 on D would be scaled to an extreme value.
    """
    local = index.tz_convert(market_tz)
    calendar = {"hour": local.hour.to_numpy(dtype=float)}
    step = index[1] - index[0]
    if step < builder.ONE_HOUR:
        calendar["quarter_hour"] = (local.minute.to_numpy() // (step.seconds // 60)).astype(float)
    holiday = np.array([day in holidays for day in local.date], dtype=bool)
    calendar["weekday"] = np.where(holiday, SUNDAY, local.weekday.to_numpy()).astype(float)
    return calendar


def covariates(inputs: DayInputs, context_index: pd.DatetimeIndex, groups: tuple[str, ...],
               features: FeatureSettings) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray]]:
    """Return the past and the future covariates of a delivery day.

    Input: the cut inputs of day D, the market time units of the context in
        UTC, the groups of the entry and the feature settings of the config.
    Output: the past arrays on context_index and the future arrays on
        inputs.target_index, keys in the order of the groups. A forecast
        group is the sum of its day-ahead columns, and the weather of a unit
        is the value of its hour, both by the rules of the feature builder.
        Actual load has no future key. An empty value stays NaN.
    """
    past_inputs = dataclasses.replace(inputs, target_index=context_index)
    past: dict[str, np.ndarray] = {}
    future: dict[str, np.ndarray] = {}
    for group in groups:
        if group == CALENDAR:
            past.update(calendar_covariates(context_index, inputs.market_tz, inputs.holidays))
            future.update(calendar_covariates(inputs.target_index, inputs.market_tz,
                                              inputs.holidays))
        elif group in features.forecasts:
            columns = features.forecasts[group]
            past.update(builder.forecast_features(past_inputs, group, columns, ()))
            future.update(builder.forecast_features(inputs, group, columns, ()))
        elif group == builder.ACTUAL_LOAD:
            past.update(delayed_covariates(inputs, context_index, features))
        elif group == builder.WEATHER:
            past.update(builder.weather_features(past_inputs, features))
            future.update(builder.weather_features(inputs, features))
    return past, future


def delayed_covariates(inputs: DayInputs, context_index: pd.DatetimeIndex,
                       features: FeatureSettings) -> dict[str, np.ndarray]:
    """Return each delayed column on the market time units of the context.

    Input: the cut inputs of day D, the context in UTC and the feature settings.
    Output: one float array per delayed column, all empty when the zone does
        not have the column. The inputs end with D-2, so the last day of the
        context, D-1, is empty.
    """
    arrays = {}
    for column in features.delayed:
        if column in inputs.delayed.columns:
            arrays[column] = inputs.delayed[column].reindex(context_index).to_numpy(dtype=float)
        else:
            arrays[column] = np.full(len(context_index), np.nan)
    return arrays


class Chronos2CovModel:
    """Chronos-2 with covariates as a model of the backtest, set up from its config entry."""

    def __init__(self, name: str, settings: dict, source: dict, features: FeatureSettings,
                 seed: int, load: Callable = load_pipeline):
        """Keep the name, the settings of a config entry and where the model comes from.

        Input: the name of the entry and its settings. family is chronos2_cov,
            context_days is the context length in days and groups lists the
            covariate groups. Then the section foundation_models.chronos2 of
            the config, the feature settings of the config, the seed of the
            project, and the function that loads the pipeline. The tests hand
            over one that loads nothing.
        Raises ValueError for an entry or a section that check_cov_entry refuses.
        """
        check_cov_entry(settings, source, allowed_groups(features))
        self.name = name
        self.settings = settings
        self.source = source
        self.features = features
        self.seed = seed
        self.load = load
        self.pipeline = None

    @property
    def params(self) -> dict:
        """The settings of the entry and the model section, for the results."""
        return {**self.settings, **self.source}

    def fit(self, inputs: DayInputs) -> None:
        """Load the pretrained pipeline on the first call. Nothing is estimated."""
        if self.pipeline is None:
            self.pipeline = self.load(self.source, self.seed)

    def pipeline_input(self, inputs: DayInputs) -> dict:
        """Return the dict that one call of predict_quantiles receives for a delivery day.

        Input: the cut inputs of day D.
        Output: target, the last prices before the price cut in EUR/MWh,
            oldest first; past_covariates on the market time units of the
            target; future_covariates on the market time units of D.
        Raises ValueError when price_context refuses the prices.
        """
        target = price_context(inputs, self.settings[CONTEXT])
        context_index = inputs.prices.index[-len(target):]
        past, future = covariates(inputs, context_index, tuple(self.settings[GROUPS_KEY]),
                                  self.features)
        return {"target": target, "past_covariates": past, "future_covariates": future}

    def predict(self, inputs: DayInputs) -> pd.Series:
        """Return the forecast for the market time units of the delivery day.

        Output: the 0.5 quantile of Chronos-2 for each market time unit, in
            EUR/MWh, on inputs.target_index (UTC).
        Raises ValueError when the pipeline has not been loaded, when the
            context is longer than the model allows, and when price_context
            refuses the prices.
        """
        if self.pipeline is None:
            raise ValueError(f"The model '{self.name}' has not been loaded, so it cannot "
                             f"forecast {inputs.delivery_day}.")
        steps = context_steps(self.settings[CONTEXT], inputs.target_index)
        limit = self.pipeline.model_context_length
        # Chronos-2 shortens a longer context to its limit with a warning only.
        if steps > limit:
            raise ValueError(f"The context of '{self.name}' is {steps} market time units. "
                             f"The model allows {limit}.")
        quantiles, _ = self.pipeline.predict_quantiles(
            [self.pipeline_input(inputs)], prediction_length=len(inputs.target_index),
            quantile_levels=[MEDIAN], context_length=steps)
        # One series with one variate and one level: (1, steps of the day, 1).
        return pd.Series(np.asarray(quantiles[0])[0, :, 0], index=inputs.target_index,
                         name=FORECAST)

    def predict_quantiles(self, inputs: DayInputs, levels: tuple[float, ...]) -> pd.DataFrame:
        """Return the forecasts of several quantile levels for the market time units of the day.

        Input: the cut inputs of day D and the levels, each the share of
            prices that should fall below its forecast.
        Output: a frame on inputs.target_index (UTC) with one column per
            level, named by the level and in the order given, in EUR/MWh.
            The values are as the pipeline gives them and are not sorted.
            The call is that of predict with more levels, so the 0.5 column
            is the forecast of predict.
        Raises ValueError as predict does: when the pipeline has not been
            loaded, when the context is longer than the model allows, and
            when price_context refuses the prices.
        """
        if self.pipeline is None:
            raise ValueError(f"The model '{self.name}' has not been loaded, so it cannot "
                             f"forecast {inputs.delivery_day}.")
        steps = context_steps(self.settings[CONTEXT], inputs.target_index)
        limit = self.pipeline.model_context_length
        # Chronos-2 shortens a longer context to its limit with a warning only.
        if steps > limit:
            raise ValueError(f"The context of '{self.name}' is {steps} market time units. "
                             f"The model allows {limit}.")
        quantiles, _ = self.pipeline.predict_quantiles(
            [self.pipeline_input(inputs)], prediction_length=len(inputs.target_index),
            quantile_levels=list(levels), context_length=steps)
        # One series with one variate: (1, steps of the day, levels).
        return pd.DataFrame(np.asarray(quantiles[0])[0], index=inputs.target_index,
                            columns=list(levels))
