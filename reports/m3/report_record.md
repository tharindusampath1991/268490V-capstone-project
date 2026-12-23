# Record for the final report

This file holds the material for the final report. It has no fixed layout. The format of the report is not fixed yet, and the owner gives it later (`docs/DECISIONS.md`, entry 114, D7). The report is put together from this file when the format is known.

Every number in this file names its source file. A number that no file of the repo holds is not written here, or it is marked "not verified".

A part without text names the day on which it is planned.

## 1. Problem and research questions

Source of this part: `docs/PROJECT_CONTEXT.md` §1.

The problem is the prediction of next-day (day-ahead) electricity prices, with prediction intervals. The data is a multivariate time series of prices, load, generation forecasts and weather. The techniques are statistical models, machine learning and deep learning foundation models. The system is a forecasting pipeline with a dashboard, plus an experimental comparison.

The project covers seven bidding zones: DE-LU, FR, ES, SE1, SE2, SE3 and SE4. All seven are core zones. They are shown alike:

- The same pipeline runs for every zone. Each zone is one entry in the config (`config/config.yaml`, `zones`).
- Every analysis, model and results table covers all seven zones.
- Hyperparameters, history length and context length are chosen on the validation days of all seven zones. Each model has one setting for all zones. No feature exists for one zone only.
- The results of all seven zones stand in one table.

Two data limits belong to the Swedish results. SE4 has no usable solar forecast. SE1 and SE2 give near-duplicate results.

Research questions, word for word from `docs/PROJECT_CONTEXT.md` §1:

- RQ1: How accurate are zero-shot foundation models versus seasonal naive, SARIMA/ETS and LightGBM?
- RQ2: Do extra inputs (load, wind, solar forecasts, calendar) improve forecasts?
- RQ3: Does fine-tuning a foundation model on local data help, and at what time and compute cost?

Out of scope: intraday and balancing markets, beating professional trading forecasts, external LLM APIs, zones beyond the seven core zones, and models beyond the list of `docs/PROJECT_CONTEXT.md` §6.

Success: the pipeline works end to end, and the comparison is fair and repeatable, even if the foundation models do not win.

## 2. Data

Sources of this part: `docs/PROJECT_CONTEXT.md` §3 and §4, `docs/DATA_NOTES.md` ("Coverage gate results", "Time handling", "Preprocessing"), `config/config.yaml` (`data`, `splits`, `market`, `coverage_gate`), `docs/DECISIONS.md` entries 29 and 30.

### Sources and licences

| Source | Use | Access and licence |
|---|---|---|
| ENTSO-E Transparency Platform | Day-ahead prices, actual load, day-ahead load forecast, day-ahead wind and solar forecast. The primary source | Free API. It needs registration and a security token. The repo names no licence for this data: not verified |
| Energy-Charts API (Fraunhofer ISE) | Prices, as a cross-check only | Free, no key. The licence differs by zone: CC BY 4.0 for DE-LU, FR and SE4, private and internal use only for ES, SE1, SE2 and SE3 (checked on 2026-11-20, `docs/DECISIONS.md` entry 12) |
| Open-Meteo | Archived weather forecast runs: temperature, wind speed at 10 m and 100 m, solar radiation. Single Runs API, ECMWF IFS HRES, the 00:00 UTC run of D-1 | Free for non-commercial use, no key, CC BY 4.0 |
| Python `holidays` | Public holidays per country. For Sweden the categories `public` and `de_facto` | Open source. The repo names no licence: not verified |

Source of the table: `docs/PROJECT_CONTEXT.md` §3, and README "Data sources". Raw data is never committed. Only the scripts that download and prepare it are in git.

Weather uses one point per zone: Kassel, Paris, Madrid, Luleå, Sundsvall, Stockholm and Malmö (`config/config.yaml`, `zones`, `weather_point`). One point cannot stand for a whole zone. Archived runs of this weather model start on 2024-03-14, so the first delivery day with weather is 2024-03-15 (`docs/PROJECT_CONTEXT.md` §3).

### The frozen end of the data

`DATA_END` is delivery day 2026-11-19 (`config/config.yaml`, `data.end`). It was frozen on 24 Nov 2026 and is never moved (`docs/DECISIONS.md` entry 29).

Why this day: 2026-11-19 is the last delivery day with every price in every zone and no hole before it. ENTSO-E had no DE-LU price for 2026-11-20 and 2026-11-21, and no FR price for 2026-11-21. It was asked six times between 2026-11-23 02:55 and 2026-11-24 04:38 market time. The three zone-days stayed empty while later days were published. Filling them was rejected, because the price is the target and these days lie in the test set (`docs/DECISIONS.md` entry 29).

### Experiments and splits

- Experiment H, hourly: 2019-01-01 to `DATA_END`. From 2025-10-01 the hourly price is the mean of the four quarter-hour prices (`docs/PROJECT_CONTEXT.md` §4, `docs/DATA_NOTES.md` "Time handling").
- Experiment Q, 15-minute: 2025-10-01 to `DATA_END` (`docs/PROJECT_CONTEXT.md` §4).
- Weather sub-experiment: from delivery day 2024-03-15 only (`docs/PROJECT_CONTEXT.md` §4).

The split is by time. The test set is the last 90 delivery days. The validation set is the 60 days before it. Train is the rest (`config/config.yaml`, `splits.test_days` and `splits.validation_days`).

| Split | Delivery days | Count |
|---|---|---|
| Train, experiment H | 2019-01-01 to 2026-06-22 | 2730 |
| Train, experiment Q | 2025-10-01 to 2026-06-22 | 265 |
| Train, weather sub-experiment | 2024-03-15 to 2026-06-22 | 830 |
| Validation | 2026-06-23 to 2026-08-21 | 60 |
| Test | 2026-08-22 to 2026-11-19 | 90 |

Source of the table: `docs/DATA_NOTES.md`, "Period and splits", and `docs/DECISIONS.md` entry 29. The two start dates are also in `config/config.yaml` (`splits.validation_start`, `splits.test_start`). The 25-hour day 2026-10-25 lies in the test set (`docs/DATA_NOTES.md`, "Period and splits").

### The resolution switch

Prices are hourly until 30 Sep 2025. From delivery day 1 Oct 2025 they are 15-minute prices (`docs/PROJECT_CONTEXT.md` §3, `config/config.yaml` `market.quarter_hour_start`). A delivery day has 24 hours or 96 quarter-hours. A clock-change day has 23 or 25 hours, or 92 or 100 quarter-hours (`docs/PROJECT_CONTEXT.md` §3).

Covariates are put on the two grids per hour (`docs/DATA_NOTES.md`, "Time handling"):

- To the hourly grid: one value at minute 0 is kept, four quarter-hour values give their mean, anything else stays empty.
- To the 15-minute grid: one value at minute 0 is repeated on the four quarter-hours. Nothing is interpolated.

### The processed tables

One command, `python -m epf.data.build_dataset`, cleans the raw files, writes the tables and validates them (`docs/DATA_NOTES.md`, "Preprocessing"). It writes three Parquet tables per zone, 21 files in total (`docs/DATA_NOTES.md`, "Tables").

| Table | Time step | First delivery day | Rows per zone |
|---|---|---|---|
| Experiment H, `data/processed/hourly/{ZONE}.parquet` | 1 hour | 2019-01-01 | 69120 |
| Experiment Q, `data/processed/quarter_hour/{ZONE}.parquet` | 15 minutes | 2025-10-01 | 39844 |
| Weather, `data/processed/weather/{ZONE}.parquet` | 1 hour | 2024-03-15 | 23520 |

Source of the table: `docs/DATA_NOTES.md`, "Tables", and `docs/PROJECT_CONTEXT.md` §4. Every table has a UTC index.

### No gap is filled

Inside the data period the cleaning step fills no value, clips none and removes no day. An empty or missing value in the raw files stays empty in the processed tables. Negative prices and spikes stay (`docs/DECISIONS.md` entry 30, `docs/DATA_NOTES.md` "Cleaning rules"). The reason: no value is invented, and no rule uses information from after the forecast origin (`docs/DECISIONS.md` entry 30). The `price` column has no empty value in any zone or table (`docs/DATA_NOTES.md`, "Gaps that stay empty").

### The Swedish solar forecast is dropped

The coverage rule needs a forecast column on at least 95% of hours in every year (`config/config.yaml`, `coverage_gate.forecast_min_share`). The Swedish solar forecast has no data in 2019 and 2020 and 8.22% of hours in 2021 (`docs/DATA_NOTES.md`, "Coverage gate results"). So it is marked drop and left out of the processed tables of SE1, SE2, SE3 and SE4 (`config/config.yaml`, `coverage_gate.drop_columns`). The FR offshore wind forecast is dropped by the same rule. SE4 has the most solar generation of the Swedish zones, so this is a limit for SE4 most of all (`docs/PROJECT_CONTEXT.md` §3.1).

### The ES gap of 6 to 12 Nov 2026

7 of the 90 ES test days, 6 to 12 Nov 2026, have no wind forecast and no solar forecast (`docs/DATA_NOTES.md`, "Gaps that stay empty", and `docs/DECISIONS.md` entry 30). Every ES result that uses these inputs must say so.

## 3. Forecast protocol and leakage rule

Sources of this part: `docs/PROJECT_CONTEXT.md` §5, the docstring of `src/epf/evaluation/cutoff.py`, `docs/DECISIONS.md` entries 51, 78 and 82, `config/config.yaml` (`backtest`).

### Delivery day and forecast origin

Delivery day D runs from 00:00 to 24:00 CET/CEST (Europe/Berlin). FR, ES and Sweden have the same offset. The day has 24 hourly or 96 quarter-hour market time units.

The forecast is made on day D-1, before the 12:00 CET gate closure. There is one forecast per zone per day.

### What is known at the origin

- Prices through the end of D-1.
- The calendar and the holidays of D.
- The day-ahead load forecast for D.
- The day-ahead wind and solar forecast for D (see the caveat below).
- Weather forecast runs issued before the origin.
- Actual load through D-2 only. This is a conservative default.

### What is not allowed

Anything realised on D. Measured weather for D. Actual values from the afternoon of D-1. Scalers or statistics fitted on validation or test data.

### How the code applies the rule

`src/epf/evaluation/cutoff.py` holds the rule (`docs/DECISIONS.md` entry 51). A model receives one `DayInputs` object for each delivery day and nothing else. The rows after a cut are not in it. Each column stands under one cut. The three table cuts are each 00:00 of a calendar day in market time. The weather has a fourth cut by the start of its model run, in UTC:

| Input | Known through | Column in the config |
|---|---|---|
| Price | the end of D-1 | `backtest.price_column` |
| Load, wind and solar forecast | the end of D | `backtest.day_ahead_columns` |
| Actual load | the end of D-2 | `backtest.delayed_columns` |
| Weather | the end of D, and only from a model run that started at or before 00:00 UTC on D-1 | `backtest.weather_run_column`, `open_meteo.run_hour_utc` |
| Holiday dates | under no cut | none |

A table column that the config lists under no cut stops the run (`docs/DECISIONS.md` entry 51).

### The weather cut

Since 26 Nov 2026 a weather value is handed over when it stands before the end of D and its model run started at or before 00:00 UTC on D-1 (`docs/DECISIONS.md` entry 78). The run column stays in the inputs, so the run of every value can be read. That the 00:00 UTC run is published before gate closure is taken from the Open-Meteo docs. It was not measured (`docs/DECISIONS.md` entries 26 and 78).

### The holiday dates

Since 26 Nov 2026 the backtest hands the holiday dates of the country of the zone to every model, in `DayInputs.holidays` (`docs/DECISIONS.md` entry 82). The dates are under no cut, because a calendar is known years ahead. So the leakage tests of the table parts do not cover them. They are safe only because a holiday calendar holds nothing that is realised on D (`docs/DECISIONS.md` entry 82, Limit).

### The caveat of the wind and solar forecast

ENTSO-E defines the day-ahead wind and solar forecast as the last one submitted before 18:00 on D-1. So the published value can come after the 12:00 gate closure. The project assumes that this forecast is known before 12:00 (`docs/PROJECT_CONTEXT.md` §5, `docs/DECISIONS.md` entry 51). Publication times per zone were not checked (`docs/M3_PLAN.md` §9). A published study makes the same assumption at 11:00 on D-1 (arXiv 2611.16657, as cited in `docs/PROJECT_CONTEXT.md` §5).

### Refit and windows

The default refit: statistical models and LightGBM refit weekly, foundation models run zero-shot every day (`docs/PROJECT_CONTEXT.md` §5). In the config the refit is every 7 days (`config/config.yaml`, `backtest.refit_every_days`). The 7 days were not tuned (`config/config.yaml`, comment above that key).

The default window is every day from the first row of the table (`backtest.history_days: null`). A model entry may set its own `history_days` and then gets a moving window of that many days (`docs/PROJECT_CONTEXT.md` §5). The windows of the frozen settings:

- `mstl_182` is fitted on the last 182 days.
- `lgbm_load_826_slow` is fitted on the last 826 days on experiment H. That is 819 training days, since the lags read the first 7. The 15-minute table starts on 2025-10-01 and is shorter than 826 days, so on experiment Q this setting trains on all the 15-minute history.
- Both refit every 7 days.
- `chronos2_84` and `timesfm25_84` are not fitted. For each delivery day they read the last 84 days of prices before the price cut: 2016 hours or 8064 quarter-hours.

Source of the list: `docs/PROJECT_CONTEXT.md` §5, and `config/config.yaml` under `models`.

### The guard and its unit tests

The harness hands each model only data at or before its cut. Unit tests check this (`docs/PROJECT_CONTEXT.md` §5, `docs/DECISIONS.md` entry 51):

- A recording model shows that nothing it receives lies after its cut, on days around the 25-hour day, hourly and 15-minute. Test: `test_a_model_never_receives_a_value_after_its_cut` in `tests/test_backtest.py`.
- A model that sums every value it receives gives the same forecast after every value behind the cuts is changed. Test: `test_changing_every_value_after_the_cuts_leaves_the_forecast_unchanged` in `tests/test_backtest.py`.
- The same forecast changes when the last value before a cut is changed. Test: `test_changing_the_last_value_before_a_cut_changes_the_forecast` in `tests/test_backtest.py`.
- The weather cut has its own tests, for example `test_a_model_never_receives_weather_after_the_weather_cut` in `tests/test_backtest.py`.
- The cuts themselves are tested in `tests/test_cutoff.py`.
- The feature builder, the LightGBM model and its quantile forecasts have their own leakage tests: `tests/test_features.py`, `tests/test_lgbm.py`, `tests/test_lgbm_quantiles.py`.

When the code was built, each cut was moved on purpose once, and 16 or 17 tests failed each time (`docs/DECISIONS.md` entry 51).

## 4. Models

Sources of this part: `config/config.yaml` (`models`, `backtest`, `foundation_models`), `docs/DECISIONS.md` entries 50 to 52, 54, 64, 66, 67, 71, 87 to 91, 93 to 99, 101, 120, 121 and 124 to 135, and `docs/MODEL_NOTES.md`. The rows of every point forecast are in `reports/results/backtest_core.csv` and `reports/results/daily_core.csv`. The forecasts per market time unit are under `data/forecasts/`, which git ignores (`docs/DECISIONS.md` entry 54).

Every model below runs through the same backtest, for all seven zones on experiments H and Q. Each has one setting for all zones. Every model gets only the inputs of part 3, through `DayInputs` (`docs/DECISIONS.md` entry 51).

### `naive`, the seasonal naive forecast

- What it reads: the price only.
- Its setting: each market time unit of D gets the price at the same wall-clock time in Europe/Berlin 7 calendar days earlier (`models.naive.lag_days`). Where that time does not exist on D-7 or exists twice, it takes the price exactly 168 hours before the target (`docs/DECISIONS.md` entry 52).
- How the setting was chosen: it was not tuned. `lag_days` is the definition of the model (`docs/DECISIONS.md` entry 52, Limit).
- Its role: it is the reference of the relative MAE. It was scored on the validation and on the test days on 2026-11-24, each once (`docs/DECISIONS.md` entry 50).

### `mstl_182`, the statistical baseline

- What it reads: the price history only (`docs/DECISIONS.md` entry 64).
- Its setting: MSTL of `statsforecast` with a daily and a weekly season, fitted on the last 182 days and refitted every 7 days (`docs/PROJECT_CONTEXT.md` §5). On experiment Q the seasons are 96 and 672 quarter-hours (`docs/DECISIONS.md` entry 66).
- How the setting was chosen: from 15 settings of AutoARIMA, AutoETS and MSTL, on the validation days of experiment H, by the rule below (`docs/DECISIONS.md` entry 64).
- Its runs: the validation days of H and Q, and the test days once on 2026-11-25 (`docs/DECISIONS.md` entries 64, 66 and 67). The config names it under `backtest.statistical_baseline`.

### `lgbm_load_826_slow`, the LightGBM model

- What it reads: the feature groups price, calendar, load forecast, wind forecast, solar forecast and actual load at D-2. The solar features of the four Swedish zones are empty (`docs/DECISIONS.md` entries 71 and 88).
- Its setting: the squared error, 400 trees with a learning rate of 0.025, the other LightGBM defaults, and a moving window of 826 days, refitted every 7 days (`docs/DECISIONS.md` entry 88). On experiment Q the 15-minute table starts on 2025-10-01, so the window of 826 days does not apply there (`docs/DECISIONS.md` entry 89).
- How the setting was chosen: from 11 candidates, on the validation days of experiment H, by the rule below (`docs/DECISIONS.md` entries 87 and 88).
- Its runs: the validation days of H and Q, and the test days once on 2026-11-26 (`docs/DECISIONS.md` entries 88 to 90). The config names it under `backtest.lightgbm_model`.

### `lgbm_price_826_slow`, the price-only twin of the LightGBM model

- What it reads: the feature groups price and calendar only.
- Its setting: everything else is that of `lgbm_load_826_slow`: 400 trees, a learning rate of 0.025 and `history_days: 826` (`docs/DECISIONS.md` entries 120, D10, and 128).
- How the setting was chosen: no rule picked it. It is no candidate and replaces nothing. The owner named it in D10 (`docs/DECISIONS.md` entry 120). It was set in the config in commit `f4c452e`, before any run of 19 Dec 2026 (`docs/DECISIONS.md` entries 125 and 128).
- Its role: the twin against `lgbm_load_826_slow` is the RQ2 answer for LightGBM. The two differ in their feature groups only (`docs/DECISIONS.md` entries 128 and 134).
- Its runs: the validation days of H and Q, and the test days once, both on 2026-12-19 (`docs/DECISIONS.md` entries 128 and 134).

### `chronos2_84` and `timesfm25_84`, the zero-shot settings

- What they read: the price history only. They fit nothing. For each delivery day they read the last 84 days of prices before the price cut: 2016 hours or 8064 quarter-hours (`docs/DECISIONS.md` entry 94, `docs/PROJECT_CONTEXT.md` §5).
- Their setting: the context of 84 days. The point forecast is the median of each model (`docs/DECISIONS.md` entry 95). The options of TimesFM are fixed, with `infer_is_positive: false`, because prices go negative (`docs/DECISIONS.md` entry 96). The model IDs and the pinned revisions are in the config under `foundation_models`: `amazon/chronos-2` and `google/timesfm-2.5-200m-pytorch` (`docs/DECISIONS.md` entry 93).
- How the setting was chosen: from four context lengths per model, 14, 28, 56 and 84 days, on the validation days of experiment H, by the rule below (`docs/DECISIONS.md` entries 97 and 98).
- Their runs: the validation days of H and Q, and the test days once on 2026-11-27 (`docs/DECISIONS.md` entries 98, 99 and 101). The config names them under `backtest.chronos2_model` and `backtest.timesfm25_model`.

### `chronos2_fcst_84`, Chronos-2 with covariates

- What it reads: the price history of the last 84 days, and covariates. The covariates are the calendar and the day-ahead load, wind and solar forecast. They stand on the market time units of the context as past covariates, and on those of D as future covariates (`docs/DECISIONS.md` entries 124 and 126).
- The calendar: `hour`, `quarter_hour` on experiment Q only, and `weekday` from 0 on Monday to 6 on Sunday, all as numbers. A holiday counts as a Sunday. A 0/1 holiday column would enter the model at about 12.2 after its scaling, where usual values lie near plus or minus 2 (`docs/DECISIONS.md` entries 120 and 124).
- Empty values: NaN is handed over as it is, and the model masks it. A zone that lacks one of the summed columns gets the sum of the columns it has. Only DE_LU has an offshore wind column, so in the other six zones the wind covariate is the onshore forecast. The solar covariate of SE_1 to SE_4 is empty (`docs/DECISIONS.md` entry 124).
- Its setting: the family `chronos2_cov` in `src/epf/models/chronos2_cov.py`, with the groups `calendar`, `load_forecast`, `wind_forecast` and `solar_forecast` and 84 days of context. It uses the model section of `chronos2_84`, so the same pinned revision. The point forecast is the 0.5 quantile (`docs/DECISIONS.md` entries 124 and 126).
- How the setting was chosen: from three nested candidates, on the validation days of experiment H, by the rule below. `chronos2_load_84` adds actual load at D-2, and `chronos2_all_84` adds weather too (`docs/DECISIONS.md` entries 125 and 126). The three are a tie inside the noise, so the freeze means that the rule picks this setting (`docs/DECISIONS.md` entry 126).
- Its runs: the validation days of H and Q, and the test days once, all on 2026-12-19 (`docs/DECISIONS.md` entries 126, 127 and 133). The two candidates that lost have no test row. The config names it under `backtest.chronos2_cov_model`.

### How a setting was chosen

- The rule, in the words of `docs/DECISIONS.md` entry 64, which entries 87, 97 and 125 repeat: "The winner is the setting with the lowest mean relative MAE over the seven zones on the validation days of experiment H, among the settings whose run passes every check. Run time is reported and does not decide."
- Since entry 87 the rule adds, and entries 97 and 125 keep: "A mean clearly below 0.42, the low end of the published range (PROJECT_CONTEXT §7), starts a search for leakage before a winner is named."
- The tie-break, for two settings with the same mean to four decimals: the shorter context wins for the zero-shot settings (`docs/DECISIONS.md` entry 97), and fewer inputs win for the covariate candidates, A before B before C (`docs/DECISIONS.md` entry 125).
- The rule and the candidates were written down before the runs. For the covariate candidates they were committed in `f4c452e` at 2026-12-19T09:19:24Z, before the first run at 2026-12-19T09:32:01Z (`docs/DECISIONS.md` entries 125 and 126).
- After the pick, the winner is scored on the validation days of experiment Q with the same entry. No setting was tuned on experiment Q (`docs/DECISIONS.md` entries 66, 89, 99 and 127).
- A frozen setting is scored on the test days once, after the owner's yes (`docs/DECISIONS.md` entries 67, 90, 101, 133 and 134). The test days are open only to a name under `backtest.test_models` or `backtest.new_test_models` (`docs/DECISIONS.md` entries 121 and 132).
- One mean of a frozen setting has been below 0.42: that of `chronos2_fcst_84` on the test days of experiment H. The work then stopped, as `docs/PROJECT_CONTEXT.md` §7 asks. A read-only audit then looked for a leak, and the owner answered "No leak found, go on" (`docs/DECISIONS.md` entry 133). The result belongs to part 7.

### The interval models

Four interval methods were scored on the validation and the test days (`docs/DECISIONS.md` entry 135):

- `lgbm_load_826_slow_quantiles`: the quantile forecasts of the frozen LightGBM setting at the levels 0.05, 0.25, 0.5, 0.75 and 0.95, one set of trees per level (`docs/DECISIONS.md` entry 91).
- `lgbm_load_826_slow_quantiles_widened`: the same forecasts, widened by split conformal prediction on the validation days (`docs/DECISIONS.md` entry 131).
- `chronos2_84_quantiles` and `chronos2_fcst_84_quantiles`: the quantiles that the two Chronos-2 settings give at the same five levels (`docs/DECISIONS.md` entries 129 and 130).

Their rows are in `reports/results/quantile_core.csv`. Their results belong to part 8.

## 5. Evaluation method

Sources of this part: `docs/PROJECT_CONTEXT.md` §4 and §7, `docs/DECISIONS.md` entries 29, 53 to 55, 83, 91, 114 to 116, 129 and 131. This part gives the methods only. The results belong to parts 6 to 8.

### The split by time

The split is by time, with absolute dates (`docs/DECISIONS.md` entry 29). The validation days are 2026-06-23 to 2026-08-21, 60 days. The test days are 2026-08-22 to 2026-11-19, 90 days. Train is every day before the validation days. The table of the splits stands in part 2.

Settings are chosen on the validation days only. The test days are scored once per frozen setting, after the owner's yes (part 4, "How a setting was chosen").

### Point metrics

- MAE and RMSE are in EUR/MWh. Each is pooled over all market time units of one zone, experiment and split (`docs/DECISIONS.md` entry 53).
- The relative MAE is the MAE of the model divided by the MAE of the seasonal naive forecast `naive` on the same market time units (`docs/PROJECT_CONTEXT.md` §7, `docs/DECISIONS.md` entry 53). Lower is better. Below 1 means better than the naive forecast.
- Zones are compared on the relative MAE only, because their price levels differ several-fold (`docs/PROJECT_CONTEXT.md` §7).
- No metric divides by a price, because a price can be zero or negative. So there is no MAPE (`docs/PROJECT_CONTEXT.md` §3, `docs/DECISIONS.md` entry 53).
- The losses per delivery day stand in `reports/results/daily_core.csv`: the market time units, the MAE and the MSE of each day (`docs/DECISIONS.md` entry 53).

### How firm a choice is

`python -m epf.evaluation.firmness` computes the MAE again from the forecast files, the mean by half of the days, the zones each model wins, a bootstrap over whole delivery days, the mean without one zone, and the relative MAE by hour and by week (`docs/DECISIONS.md` entry 83). The bootstrap draws 2000 resamples of whole days with seed 42 (`docs/DECISIONS.md` entry 98). It treats the days as independent, so its intervals are likely too narrow (`docs/DECISIONS.md` entry 83, Limits). It was used on the validation days only.

### The Diebold-Mariano test

The test compares two models per experiment and zone on the loss of each delivery day: the sum of the absolute errors of its market time units. It is two-sided. The variance has n-1 in its divisor and no autocovariance term, and the lag-1 autocorrelation of the differences stands beside each test. The p-value comes from the normal distribution through `math.erfc` (`docs/DECISIONS.md` entries 114, D6, and 115). The details stand in part 6.2.

### The error slices

The slices cut the absolute error of each model by six rules: all, spike, negative price, weekend, holiday and each hour of the day. The relative MAE of a slice is the MAE of the model divided by the MAE of `naive` on the same market time units (`docs/DECISIONS.md` entry 116). The details stand in part 6.3.

### Intervals

- The interval models give five levels: 0.05, 0.25, 0.5, 0.75 and 0.95 (`config/config.yaml`, `backtest.quantile_levels`, `docs/DECISIONS.md` entry 91).
- The pinball loss at level q is the mean of max(q·e, (q − 1)·e), with e the actual price minus the forecast. The mean pinball is the mean over the five levels, in EUR/MWh (`docs/DECISIONS.md` entries 53 and 91).
- The coverage is the share of actual prices inside an interval, bounds included: 0.25 to 0.75 for the 50% interval, and 0.05 to 0.95 for the 90% interval (`docs/DECISIONS.md` entries 53 and 130).
- The width is the mean width of an interval in EUR/MWh, per zone. It has no mean over the zones, because the zones differ in price level (`docs/DECISIONS.md` entry 135). The crossing share is the share of market time units whose five values the sort changed (`docs/DECISIONS.md` entry 91).
- The pinball loss and the width are in EUR/MWh, so they are compared within a zone only (`docs/DECISIONS.md` entry 91, Limits).
- For the Chronos-2 quantiles, the unsorted 0.5 level must equal the saved point forecast exactly, or the command writes nothing for the zone group (`docs/DECISIONS.md` entry 129).

### The conformal widening

`python -m epf.evaluation.widening` widens the LightGBM intervals by split conformal prediction (`docs/DECISIONS.md` entry 131):

- The score of a market time unit is `max(low - y, y - high)` divided by the naive MAE of its zone on the validation days. Here y is the actual price, and low and high are the bounds of the interval. The score is negative inside the interval.
- Per experiment and interval, the scores of the seven zones are pooled. With n scores and an interval of p percent, k = ceil((n + 1) p / 100), and q is the k-th smallest score.
- The widening of a zone in EUR/MWh is q times its naive MAE on the validation days. The levels 0.05 and 0.95 move out by the widening of the 90% interval, and 0.25 and 0.75 by that of the 50% interval. The level 0.5 stays.
- q is measured on the validation days and saved in `reports/results/widening_core.csv`. The test days use the widening of that file, so the naive MAE of the test days is never read.

### Cost

Every results row holds the cost of its zone and experiment (`docs/DECISIONS.md` entries 54 and 55):

- `wall_seconds`: `time.perf_counter()` around the day loop of one zone and experiment. It holds the cuts, the fits and the forecasts, and not the read of the table or the write of the results.
- `peak_memory_mb`: the peak working set of the whole process, read after the loop, with `psutil`.
- `hardware`: one line from `platform` and `psutil`.

Every row also holds the config entry of the model and the seed (`docs/DECISIONS.md` entry 54).

## 6. Results for RQ1

Sources of this part: `reports/results/comparison_core.md`, which `python -m epf.evaluation.comparison` writes (`docs/DECISIONS.md` entries 103 and 104). Then `reports/results/significance_core_validation.md`, `reports/results/significance_core_test.md`, `reports/results/slices_core_validation.md` and `reports/results/slices_core_test.md`. Two commands wrote these four on 2026-12-18: `python -m epf.evaluation.significance` and `python -m epf.evaluation.slices`. The checks of these files and their run times are in `docs/MODEL_NOTES.md`, "Significance test and error slices".

Since 2026-12-20 `backtest.test_models` holds eight models, and `reports/results/comparison_core.md` and the significance and slices files hold all eight (`docs/DECISIONS.md` entries 137, D16, and 145). The rows of the five models of this part did not change. In commit `76e1c0b`, which brought in the three models, the diff of `comparison_core.md` removes no table row, and the diffs of the two significance and the two slices CSV files remove no line (`git show 76e1c0b`). Some lines around the tables did change. In `comparison_core.md` the Hardware line now names 55.6 GB and 59.6 GB, and the ES note names the new models. The significance files now hold 392 tests in place of 140, and the line under each lag-1 table counts 37, 32, 56 and 65 tests outside the band of 196 per experiment, in place of the 18, 16, 23 and 26 of 70 in 6.2. The tables by hour of the day in the slices files gained three columns. The three models added stand in part 7 (`lgbm_price_826_slow` and `chronos2_fcst_84`) and in part 9 (`chronos2_ft_84`). The tables of this part are not rewritten.

RQ1 holds five models: `naive`, `mstl_182`, `lgbm_load_826_slow`, `chronos2_84` and `timesfm25_84`. They were the five models under `backtest.test_models` in the config until 2026-12-20, and since then that list holds eight. This part gives their relative MAE per zone, from `reports/results/comparison_core.md`. It then adds two things. The significance test asks if the gap between two models is larger than chance. The error slices show the error on parts of the days. The covariate setting `chronos2_fcst_84` and the twin `lgbm_price_826_slow` belong to RQ2, in part 7.

The validation days are 2026-06-23 to 2026-08-21, 60 days. The test days are 2026-08-22 to 2026-11-19, 90 days. Each of the two commands read the test days once on 2026-12-18, after the owner's go (`docs/DECISIONS.md` entry 114), and once more on 2026-12-20, after `backtest.test_models` changed (answer 6 of `docs/DECISIONS.md` entry 137, and entry 145). The test numbers must not steer any later choice.

### 6.1 Relative MAE of the five models

#### Method

The relative MAE is the MAE of the model divided by the MAE of the seasonal naive forecast on the same days, and lower is better (part 5). Each of the five models has one setting for all seven zones (part 4). Each was scored once on the test days, between 24 and 27 Nov 2026 (`docs/DECISIONS.md` entries 50, 67, 90 and 101).

The four tables are those of `reports/results/comparison_core.md`, "## Relative MAE". On 2026-12-19 `python -m epf.evaluation.tables --models naive mstl_182 lgbm_load_826_slow chronos2_84 timesfm25_84`, with `--experiment H` or `Q` and `--split validation` or `test`, printed the same four tables. The rows are sorted by the mean, the lowest first.

#### Validation days, experiment H

Source: `reports/results/comparison_core.md`, "Relative MAE, experiment H, validation days, core zones".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4909 | 0.5548 | 0.5707 | 0.6235 | 0.5122 | 0.4890 | 0.4797 | 0.5316 |
| chronos2_84 | 0.5874 | 0.5071 | 0.5463 | 0.6217 | 0.5893 | 0.5335 | 0.5006 | 0.5551 |
| timesfm25_84 | 0.6398 | 0.6308 | 0.6763 | 0.6796 | 0.6525 | 0.5787 | 0.5508 | 0.6298 |
| mstl_182 | 0.7106 | 0.6521 | 0.7165 | 0.7317 | 0.6666 | 0.6596 | 0.6837 | 0.6887 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

#### Validation days, experiment Q

Source: the same file, "Relative MAE, experiment Q, validation days, core zones".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.5304 | 0.5784 | 0.6227 | 0.6911 | 0.6059 | 0.5040 | 0.5152 | 0.5782 |
| chronos2_84 | 0.6147 | 0.5272 | 0.5860 | 0.6436 | 0.6478 | 0.5550 | 0.5115 | 0.5837 |
| timesfm25_84 | 0.6820 | 0.6716 | 0.6992 | 0.6544 | 0.6268 | 0.6172 | 0.5568 | 0.6440 |
| mstl_182 | 0.6611 | 0.6528 | 0.7160 | 0.7267 | 0.6682 | 0.6617 | 0.6955 | 0.6831 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

#### Test days, experiment H

Source: the same file, "Relative MAE, experiment H, test days, core zones".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4048 | 0.4854 | 0.5155 | 0.4752 | 0.4296 | 0.5061 | 0.4846 | 0.4716 |
| chronos2_84 | 0.4568 | 0.4773 | 0.5446 | 0.5426 | 0.5496 | 0.5242 | 0.4608 | 0.5080 |
| timesfm25_84 | 0.4807 | 0.5127 | 0.6070 | 0.5548 | 0.5563 | 0.5679 | 0.4936 | 0.5390 |
| mstl_182 | 0.4831 | 0.5151 | 0.6137 | 0.6439 | 0.6486 | 0.5499 | 0.5116 | 0.5666 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

#### Test days, experiment Q

Source: the same file, "Relative MAE, experiment Q, test days, core zones".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4028 | 0.4789 | 0.5245 | 0.4936 | 0.4440 | 0.5030 | 0.5079 | 0.4792 |
| chronos2_84 | 0.4718 | 0.4914 | 0.5889 | 0.5945 | 0.5946 | 0.5344 | 0.4920 | 0.5382 |
| timesfm25_84 | 0.4915 | 0.5232 | 0.6433 | 0.5840 | 0.6008 | 0.5855 | 0.5236 | 0.5646 |
| mstl_182 | 0.4901 | 0.5182 | 0.6181 | 0.6496 | 0.6466 | 0.5512 | 0.5101 | 0.5691 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

#### Cost

Source: the same file, "## Cost".

| Model | H validation, s | Q validation, s | H test, s | Q test, s | Peak memory, MB |
|---|---|---|---|---|---|
| naive | 2.1 | 1.0 | 3.0 | 1.3 | 161 |
| mstl_182 | 565.9 | 10603.2 | 1047.6 | 15959.8 | 249 |
| lgbm_load_826_slow | 436.8 | 215.3 | 694.5 | 472.2 | 340 |
| chronos2_84 | 58.7 | 157.6 | 82.4 | 224.3 | 1064 |
| timesfm25_84 | 153.8 | 389.0 | 243.8 | 599.2 | 2170 |

The seconds are the day loops of the zones added up, not the whole command. What a model loads on its first fit, such as weights, is loaded once per command and counts in the loop of the first zone that the command runs.

The peak memory is the highest peak of the whole process over the rows of a model. It holds Python, the imported packages, the tables and what the model loads.

Hardware, from the same file: AMD64 Family 26 Model 36 Stepping 0, AuthenticAMD | 12 cores, 24 threads | 59.6 GB RAM | Windows 11.

#### What the numbers show

- The order of the four models beside `naive` is the same in all four tables: `lgbm_load_826_slow`, `chronos2_84`, `timesfm25_84`, `mstl_182` (`docs/DECISIONS.md` entry 101). Every value of the four models is below 1. Source: the four tables.
- The mean of `lgbm_load_826_slow` is below that of `chronos2_84` by 0.0235 on validation H, 0.0055 on validation Q, 0.0364 on test H and 0.0590 on test Q (`docs/DECISIONS.md` entry 101).
- The zones do not all keep that order. `chronos2_84` is below `lgbm_load_826_slow` in FR, ES and SE_1 on validation H, and in FR, ES, SE_1 and SE_4 on validation Q. On the test days it is below in FR and SE_4 on H, and in SE_4 on Q (`docs/DECISIONS.md` entries 99 and 101, and the four tables).
- On the validation days of experiment H the bootstrap does not settle `chronos2_84` against `lgbm_load_826_slow`. `lgbm_load_826_slow` is -0.0239 (95% interval -0.0546 to +0.0038) against `chronos2_84`, so the interval holds zero (`docs/DECISIONS.md` entry 98). `chronos2_84` is ahead of `timesfm25_84`: -0.0737 (-0.1019 to -0.0446). `mstl_182` is +0.1349 (+0.0975 to +0.1798) against `chronos2_84` (`docs/DECISIONS.md` entry 98).
- The mean of each of the four models is lower on the test days than on the validation days, on both experiments. The reason is that of `docs/DECISIONS.md` entries 67, 90 and 101: the price of 7 days before was a much worse forecast in the autumn. The MAE of the naive forecast rose from the validation to the test days in every zone on both experiments. On experiment H, for example, it rose from 34.98 to 68.92 EUR/MWh in DE_LU and from 18.44 to 31.25 EUR/MWh in SE_1. The MAE of each of the four models rose in every zone on both experiments too. So the models did not become more accurate in EUR/MWh. Source: the newest rows of `reports/results/backtest_core.csv`, read on 2026-12-19 by a read-only snippet that wrote no file.
- The cost: `mstl_182` has the longest day loops in all four columns, up to 10603.2 seconds on validation Q and 15959.8 on test Q. `chronos2_84` has the shortest beside `naive` in all four columns. `timesfm25_84` has the highest peak memory, 2170 MB. Source: the cost table.

#### Limits

The notes of the file, word for word:

- ES: 7 of the 90 test days, 2026-11-06 to 2026-11-12, have no wind forecast and no solar forecast. lgbm_load_826_slow reads these inputs. The other four models read prices only.
- SE_1 and SE_2 give near-duplicate results. They are two zones, but not two independent pieces of evidence, and the mean counts the north of Sweden about twice.
- SE_4 has the most solar generation of the Swedish zones and no usable solar forecast.
- The 60 validation days, 2026-06-23 to 2026-08-21, are one summer.

Further limits:

- No bootstrap was run on the test days, so the test gaps have no interval (`docs/DECISIONS.md` entry 101). The significance test of 6.2 gives a p-value per pair and zone instead.
- The bootstrap of the validation days treats the days as independent, so its intervals are likely too narrow (`docs/DECISIONS.md` entry 98).
- The seconds are day loops, not commands. Each cell comes from one run, and the run times are noisy, because other processes ran on the machine. A test column covers 90 days and a validation column 60, so the columns are not compared with each other directly (`docs/DECISIONS.md` entry 104).
- The error of the clock-change day 2026-10-25 was not looked at alone (`docs/DECISIONS.md` entry 101).

### 6.2 Significance test

This section describes the five models of RQ1, as the significance files of 2026-12-18 held them. So its counts of tests, 70 per experiment and 140 per file, and the lag-1 counts of 18, 16, 23 and 26 of 70, are those of the files of 2026-12-18. Since 2026-12-20 the files hold the eight models of `backtest.test_models`: 392 tests per file, and the line under each lag-1 table counts 37 and 32 of 196 tests on validation H and Q, and 56 and 65 of 196 on test H and Q (`reports/results/significance_core_validation.md` and `significance_core_test.md`). The p-values and the count rows of the pairs of the five models did not change (`docs/DECISIONS.md` entry 145).

#### Method

The method, in the sentences of `reports/results/significance_core_validation.md`, "## Method". The test file has the same text.

- The test compares two models on the loss of each delivery day. The loss of a day is the sum of the absolute errors of its market time units, in EUR/MWh.
- d is the loss of the first model of a pair minus the loss of the second, per day. The statistic is the mean of d divided by the square root of its sample variance over the number of days. The variance has n-1 in its divisor and no autocovariance term.
- The p-value is two-sided and comes from the normal distribution. The null hypothesis is that both models have the same expected loss.
- A positive statistic means that the first model has the higher loss, so the second model is better. A negative statistic means that the first model is better.

Every two of the five models form a pair, so there are 10 pairs. The test runs per experiment, zone and pair: 70 tests per experiment and 140 per file in the files of 2026-12-18. The losses come from `reports/results/daily_core.csv`. A table "Zones with a p-value below 0.05" counts per pair the zones where the p-value is below 0.05. The zone counts for the first model when the statistic is negative, and for the second model when it is positive (the docstring of `count_table` in `src/epf/evaluation/significance.py`).

The loss of a day is the sum of its absolute errors, so one test covers the whole day. The source of this form of the test is not verified yet, so no paper is cited here.

Each file also holds the statistic and the lag-1 autocorrelation of d for every test. Those tables stand in the files and are not copied here.

#### Validation days, experiment H

p-value. Source: `reports/results/significance_core_validation.md`, "## Experiment H, 60 days", "### p-value".

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 0.0002 | <0.0001 | 0.0003 | 0.0110 | 0.0012 | 0.0003 | 0.0003 |
| naive vs lgbm_load_826_slow | <0.0001 | <0.0001 | <0.0001 | 0.0004 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs timesfm25_84 | <0.0001 | <0.0001 | <0.0001 | 0.0002 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs lgbm_load_826_slow | <0.0001 | 0.0012 | <0.0001 | 0.0424 | 0.0014 | <0.0001 | <0.0001 |
| mstl_182 vs chronos2_84 | 0.0005 | <0.0001 | <0.0001 | 0.0048 | 0.0079 | 0.0015 | <0.0001 |
| mstl_182 vs timesfm25_84 | 0.1287 | 0.3270 | 0.1083 | 0.2970 | 0.7808 | 0.0589 | 0.0005 |
| lgbm_load_826_slow vs chronos2_84 | 0.0123 | 0.0854 | 0.4746 | 0.9742 | 0.0496 | 0.1144 | 0.4618 |
| lgbm_load_826_slow vs timesfm25_84 | <0.0001 | 0.0040 | 0.0008 | 0.3533 | 0.0094 | 0.0028 | 0.0070 |
| chronos2_84 vs timesfm25_84 | 0.1416 | <0.0001 | <0.0001 | 0.1351 | 0.1147 | 0.0345 | 0.0143 |

Zones with a p-value below 0.05. Source: the same file, "## Experiment H, 60 days", "### Zones with a p-value below 0.05".

| Pair | First better | Second better | Not significant |
|---|---|---|---|
| naive vs mstl_182 | 0 | 7 | 0 |
| naive vs lgbm_load_826_slow | 0 | 7 | 0 |
| naive vs chronos2_84 | 0 | 7 | 0 |
| naive vs timesfm25_84 | 0 | 7 | 0 |
| mstl_182 vs lgbm_load_826_slow | 0 | 7 | 0 |
| mstl_182 vs chronos2_84 | 0 | 7 | 0 |
| mstl_182 vs timesfm25_84 | 0 | 1 | 6 |
| lgbm_load_826_slow vs chronos2_84 | 2 | 0 | 5 |
| lgbm_load_826_slow vs timesfm25_84 | 6 | 0 | 1 |
| chronos2_84 vs timesfm25_84 | 4 | 0 | 3 |

#### Validation days, experiment Q

p-value. Source: `reports/results/significance_core_validation.md`, "## Experiment Q, 60 days", "### p-value".

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | <0.0001 | <0.0001 | 0.0002 | 0.0058 | 0.0004 | 0.0002 | 0.0003 |
| naive vs lgbm_load_826_slow | <0.0001 | <0.0001 | <0.0001 | 0.0006 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_84 | <0.0001 | <0.0001 | <0.0001 | 0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs timesfm25_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs lgbm_load_826_slow | 0.0014 | 0.0088 | 0.0059 | 0.5520 | 0.2286 | <0.0001 | <0.0001 |
| mstl_182 vs chronos2_84 | 0.2106 | <0.0001 | <0.0001 | 0.0768 | 0.5564 | 0.0052 | <0.0001 |
| mstl_182 vs timesfm25_84 | 0.5715 | 0.6133 | 0.6070 | 0.0957 | 0.1648 | 0.3184 | 0.0009 |
| lgbm_load_826_slow vs chronos2_84 | 0.0485 | 0.1302 | 0.3373 | 0.4382 | 0.4272 | 0.1067 | 0.9013 |
| lgbm_load_826_slow vs timesfm25_84 | 0.0005 | 0.0353 | 0.0305 | 0.5250 | 0.6599 | 0.0002 | 0.1650 |
| chronos2_84 vs timesfm25_84 | 0.0771 | 0.0001 | 0.0008 | 0.5999 | 0.3230 | 0.0144 | 0.0296 |

Zones with a p-value below 0.05. Source: the same file, "## Experiment Q, 60 days", "### Zones with a p-value below 0.05".

| Pair | First better | Second better | Not significant |
|---|---|---|---|
| naive vs mstl_182 | 0 | 7 | 0 |
| naive vs lgbm_load_826_slow | 0 | 7 | 0 |
| naive vs chronos2_84 | 0 | 7 | 0 |
| naive vs timesfm25_84 | 0 | 7 | 0 |
| mstl_182 vs lgbm_load_826_slow | 0 | 5 | 2 |
| mstl_182 vs chronos2_84 | 0 | 4 | 3 |
| mstl_182 vs timesfm25_84 | 0 | 1 | 6 |
| lgbm_load_826_slow vs chronos2_84 | 1 | 0 | 6 |
| lgbm_load_826_slow vs timesfm25_84 | 4 | 0 | 3 |
| chronos2_84 vs timesfm25_84 | 4 | 0 | 3 |

#### Test days, experiment H

p-value. Source: `reports/results/significance_core_test.md`, "## Experiment H, 90 days", "### p-value".

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs lgbm_load_826_slow | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs timesfm25_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs lgbm_load_826_slow | 0.0032 | 0.2567 | <0.0001 | <0.0001 | <0.0001 | 0.1331 | 0.3851 |
| mstl_182 vs chronos2_84 | 0.1075 | 0.0232 | 0.0014 | 0.0011 | 0.0009 | 0.2137 | 0.0116 |
| mstl_182 vs timesfm25_84 | 0.8995 | 0.8918 | 0.7681 | 0.0071 | 0.0069 | 0.3850 | 0.4189 |
| lgbm_load_826_slow vs chronos2_84 | 0.0350 | 0.7801 | 0.2051 | 0.0136 | <0.0001 | 0.4677 | 0.3862 |
| lgbm_load_826_slow vs timesfm25_84 | 0.0037 | 0.2840 | 0.0001 | 0.0011 | <0.0001 | 0.0132 | 0.7008 |
| chronos2_84 vs timesfm25_84 | 0.1854 | 0.0382 | 0.0018 | 0.6256 | 0.7553 | 0.0239 | 0.0597 |

Zones with a p-value below 0.05. Source: the same file, "## Experiment H, 90 days", "### Zones with a p-value below 0.05".

| Pair | First better | Second better | Not significant |
|---|---|---|---|
| naive vs mstl_182 | 0 | 7 | 0 |
| naive vs lgbm_load_826_slow | 0 | 7 | 0 |
| naive vs chronos2_84 | 0 | 7 | 0 |
| naive vs timesfm25_84 | 0 | 7 | 0 |
| mstl_182 vs lgbm_load_826_slow | 0 | 4 | 3 |
| mstl_182 vs chronos2_84 | 0 | 5 | 2 |
| mstl_182 vs timesfm25_84 | 0 | 2 | 5 |
| lgbm_load_826_slow vs chronos2_84 | 3 | 0 | 4 |
| lgbm_load_826_slow vs timesfm25_84 | 5 | 0 | 2 |
| chronos2_84 vs timesfm25_84 | 3 | 0 | 4 |

#### Test days, experiment Q

p-value. Source: `reports/results/significance_core_test.md`, "## Experiment Q, 90 days", "### p-value".

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs lgbm_load_826_slow | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs timesfm25_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs lgbm_load_826_slow | 0.0007 | 0.0980 | 0.0002 | <0.0001 | <0.0001 | 0.1064 | 0.9473 |
| mstl_182 vs chronos2_84 | 0.3487 | 0.1404 | 0.2849 | 0.0978 | 0.1097 | 0.4748 | 0.3893 |
| mstl_182 vs timesfm25_84 | 0.9493 | 0.8132 | 0.3236 | 0.0224 | 0.0899 | 0.1266 | 0.5782 |
| lgbm_load_826_slow vs chronos2_84 | 0.0054 | 0.6258 | 0.0227 | 0.0028 | <0.0001 | 0.2765 | 0.5980 |
| lgbm_load_826_slow vs timesfm25_84 | 0.0011 | 0.0943 | <0.0001 | 0.0007 | <0.0001 | 0.0092 | 0.5968 |
| chronos2_84 vs timesfm25_84 | 0.3410 | 0.1201 | 0.0298 | 0.5940 | 0.7677 | 0.0139 | 0.1331 |

Zones with a p-value below 0.05. Source: the same file, "## Experiment Q, 90 days", "### Zones with a p-value below 0.05".

| Pair | First better | Second better | Not significant |
|---|---|---|---|
| naive vs mstl_182 | 0 | 7 | 0 |
| naive vs lgbm_load_826_slow | 0 | 7 | 0 |
| naive vs chronos2_84 | 0 | 7 | 0 |
| naive vs timesfm25_84 | 0 | 7 | 0 |
| mstl_182 vs lgbm_load_826_slow | 0 | 4 | 3 |
| mstl_182 vs chronos2_84 | 0 | 0 | 7 |
| mstl_182 vs timesfm25_84 | 0 | 1 | 6 |
| lgbm_load_826_slow vs chronos2_84 | 4 | 0 | 3 |
| lgbm_load_826_slow vs timesfm25_84 | 5 | 0 | 2 |
| chronos2_84 vs timesfm25_84 | 2 | 0 | 5 |

#### Figures

- `reports/figures/results_significance_validation.png`: the validation days.
- `reports/figures/results_significance_test.png`: the test days.

Each figure is a heat map with the pairs down and the zones across, one panel for experiment H and one for experiment Q. The colour is the statistic, on a scale from orange at -5 to blue at 5. A statistic beyond -5 or 5 has the colour of the end of the scale. A cell with a p-value at or above 0.05 has no colour. The text of a cell is its p-value. Source: the docstrings of `src/epf/evaluation/diagnostic_plots.py` and `src/epf/evaluation/diagnostic_figures.py`.

#### What the numbers show

Each sentence names the count table or the p-value table it rests on. "Run" means one pair of experiment and split.

- In all four runs, each of the four models has a lower loss than `naive` with a p-value below 0.05 in all seven zones. Source: the four rows "naive vs ..." of the four count tables, 7 in "Second better". The p-values of these pairs can be too small (see the limits).
- For every pair and run, the significant zones all favour the same model. No row of the four count tables has a zone in both "First better" and "Second better".
- Apart from `naive`, `mstl_182` is better than no other model in any zone at 0.05. Its rows against `lgbm_load_826_slow`, `chronos2_84` and `timesfm25_84` have 0 in "First better" in all four count tables.
- `lgbm_load_826_slow` against `chronos2_84`: `lgbm_load_826_slow` is better at 0.05 in 2 zones on validation H (DE_LU 0.0123, SE_2 0.0496), 1 zone on validation Q (DE_LU 0.0485), 3 zones on test H (DE_LU 0.0350, SE_1 0.0136, SE_2 <0.0001) and 4 zones on test Q (DE_LU 0.0054, ES 0.0227, SE_1 0.0028, SE_2 <0.0001). `chronos2_84` is better in no zone of any run. In the other zones the gap is not significant: 5, 6, 4 and 3 zones. Source: the row "lgbm_load_826_slow vs chronos2_84" of the four p-value and count tables.
- The two validation zones close to 0.05 in this pair: SE_2 on H (0.0496) and DE_LU on Q (0.0485) are 0.0543 and 0.0532 under Student t with 59 degrees of freedom, above 0.05. They are the only two of the 280 tests that change side of 0.05, and no test of the test days changes side. The DE_LU test of Q also lies outside the band of the lag-1 check: -0.3401 against 0.253. `docs/DECISIONS.md` entries 98 and 100 call the order of these two models not settled on the validation days. Source: a one-off check outside the repo, with the standard library of Python, on the four committed significance CSV files. No file of the repo holds its output.
- `lgbm_load_826_slow` against `timesfm25_84`: `lgbm_load_826_slow` is better at 0.05 in 6, 4, 5 and 5 zones of validation H, validation Q, test H and test Q. `timesfm25_84` is better in no zone. Source: the row "lgbm_load_826_slow vs timesfm25_84" of the four count tables.
- `chronos2_84` against `timesfm25_84`: `chronos2_84` is better at 0.05 in 4, 4, 3 and 2 zones of the same four runs. `timesfm25_84` is better in no zone. Source: the row "chronos2_84 vs timesfm25_84" of the four count tables.
- `mstl_182` against `lgbm_load_826_slow`: `lgbm_load_826_slow` is better at 0.05 in 7, 5, 4 and 4 zones. On test H the 3 zones without a significant gap are FR, SE_3 and SE_4. On test Q they are FR, SE_3 and SE_4 too. Source: the row "mstl_182 vs lgbm_load_826_slow" of the four p-value and count tables.
- `mstl_182` against `chronos2_84`: `chronos2_84` is better at 0.05 in 7, 4 and 5 zones of validation H, validation Q and test H. On test Q no zone has a p-value below 0.05. Source: the row "mstl_182 vs chronos2_84" of the four p-value and count tables.
- `mstl_182` against `timesfm25_84`: `timesfm25_84` is better at 0.05 in SE_4 on validation H (0.0005), in SE_4 on validation Q (0.0009), in SE_1 and SE_2 on test H (0.0071 and 0.0069) and in SE_1 on test Q (0.0224). In every other zone the gap is not significant. Source: the row "mstl_182 vs timesfm25_84" of the four p-value tables.
- ES on the test days: 7 of the 90 test days, 2026-11-06 to 2026-11-12, have no wind forecast and no solar forecast. `lgbm_load_826_slow` reads these inputs, so its ES tests on the test days include these days. The other four models read prices only.
- SE_1 and SE_2 give near-duplicate results. Where both count in a row, they are two zones but not two independent pieces of evidence. This holds for example for `lgbm_load_826_slow` against `chronos2_84` on test H and test Q. SE_4 has no usable solar forecast.

#### Limits

The notes of both files of 2026-12-18, word for word. Since 2026-12-20 the first note reads "No p-value is corrected for the number of tests. This file holds 392 tests." The other four notes did not change.

- No p-value is corrected for the number of tests. This file holds 140 tests.
- The normal distribution gives p-values that are a little smaller than Student t with n-1 degrees of freedom.
- The variance has no autocovariance term. The reference model naive uses the price of 7 days before, so the loss differences of a pair with naive can be related over several days, and its p-values can be too small.
- Zones with nearly the same prices are not independent tests.
- The experiments cover the same days, so their tests are not independent of each other.

The lag-1 check. Each file has a table of the lag-1 autocorrelation of d and states a band of 1.96 divided by the square root of the days. A test outside the band does not fit the assumption that the days are unrelated. The share outside the band, from the line under each lag-1 table of the files of 2026-12-18:

| Run | Band | Tests outside the band |
|---|---|---|
| Validation days, experiment H | 0.253 | 18 of 70 |
| Validation days, experiment Q | 0.253 | 16 of 70 |
| Test days, experiment H | 0.207 | 23 of 70 |
| Test days, experiment Q | 0.207 | 26 of 70 |

Of these tests, 15, 11, 19 and 19 lie in the four pairs with `naive`. This is a count made from the lag-1 tables of the two files ("### Lag-1 autocorrelation of d"). The zone counts at 0.05 do not use this check.

Further limits:

- The validation days are 60 days of one summer, 2026-06-23 to 2026-08-21.
- The source of the daily-sum form of the test is not verified yet.
- The gap between the normal distribution and Student t: at a statistic of 2.00 and 60 days the two-sided p-value is 0.0455 with the normal distribution and 0.0501 with Student t on 59 degrees of freedom. On the validation days 2 of the 140 tests change side of 0.05, both in the pair `lgbm_load_826_slow` against `chronos2_84`. On the test days none changes side. Source: the one-off check named above, outside the repo. No module and no test of the repo computes a t p-value. The owner decided the normal distribution (`docs/DECISIONS.md` entry 114, D6).

### 6.3 Error slices

#### Method

The rules, in the sentences of `reports/results/slices_core_validation.md`, "## Rules". The test file has the same text.

- all: every market time unit of the split.
- spike: the actual price is above the mean plus 3 standard deviations of the prices of the 28 days before it, in the table of the experiment (docs/DECISIONS.md, entry 38).
- negative: the actual price is below zero. A price of zero is not negative.
- weekend: the unit starts on a Saturday or Sunday in market time.
- holiday: the unit starts on a holiday of the country of the zone, on any weekday.
- hour: the hour of the day in market time in which the unit starts.

A unit can be in more than one slice. The relative MAE is the MAE of a model divided by the MAE of naive on the same units, and lower is better. An empty cell means that the slice has no unit in that zone, or that the MAE of naive is zero there. A mean is empty when one zone has an empty cell.

The command reads the forecast files under `data/forecasts/` and the price column of the processed tables. The 28 days of the spike rule are 672 hours on experiment H and 2688 quarter-hours on experiment Q. The owner chose the empty mean over a mean of the zones that have a value. The CSV files also hold the MAE in EUR/MWh of every slice.

#### Validation days, experiment H

Market time units per slice. Source: `reports/results/slices_core_validation.md`, "## Experiment H", "### Market time units per slice".

| Slice | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| all | 1440 | 1440 | 1440 | 1440 | 1440 | 1440 | 1440 |
| spike | 14 | 12 | 0 | 64 | 75 | 18 | 8 |
| negative | 108 | 96 | 69 | 22 | 19 | 2 | 1 |
| weekend | 384 | 384 | 384 | 384 | 384 | 384 | 384 |
| holiday | 0 | 48 | 24 | 0 | 0 | 0 | 0 |

Relative MAE, all. Source: the same file, "## Experiment H", "### Relative MAE, all".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4909 | 0.5548 | 0.5707 | 0.6235 | 0.5122 | 0.4890 | 0.4797 | 0.5316 |
| chronos2_84 | 0.5874 | 0.5071 | 0.5463 | 0.6217 | 0.5893 | 0.5335 | 0.5006 | 0.5551 |
| timesfm25_84 | 0.6398 | 0.6308 | 0.6763 | 0.6796 | 0.6525 | 0.5787 | 0.5508 | 0.6298 |
| mstl_182 | 0.7106 | 0.6521 | 0.7165 | 0.7317 | 0.6666 | 0.6596 | 0.6837 | 0.6887 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, spike. Source: the same file, "## Experiment H", "### Relative MAE, spike".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 | 0.7757 | 0.7564 |  | 0.6198 | 0.5696 | 0.5086 | 0.9288 |  |
| lgbm_load_826_slow | 0.5842 | 0.7550 |  | 0.5817 | 0.5141 | 0.4227 | 0.8820 |  |
| mstl_182 | 0.8006 | 0.7664 |  | 0.6404 | 0.5730 | 0.3611 | 0.9170 |  |
| naive | 1.0000 | 1.0000 |  | 1.0000 | 1.0000 | 1.0000 | 1.0000 |  |
| timesfm25_84 | 1.0278 | 0.8638 |  | 0.8347 | 0.8134 | 0.6715 | 0.9889 |  |

Relative MAE, negative. Source: the same file, "## Experiment H", "### Relative MAE, negative".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| lgbm_load_826_slow | 0.6740 | 0.8215 | 1.5002 | 3.4077 | 0.5676 | 1.2644 | 5.7963 | 2.0045 |
| chronos2_84 | 0.9472 | 0.4748 | 0.7149 | 3.0347 | 0.3752 | 4.7725 | 6.9182 | 2.4625 |
| timesfm25_84 | 1.0589 | 1.0556 | 3.2756 | 3.0527 | 0.5163 | 13.1007 | 25.4880 | 6.7925 |
| mstl_182 | 1.0855 | 0.9894 | 5.9570 | 4.3423 | 1.4789 | 92.4282 | 143.6400 | 35.7030 |

Relative MAE, weekend. Source: the same file, "## Experiment H", "### Relative MAE, weekend".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 | 0.6731 | 0.6271 | 0.5473 | 0.4163 | 0.3936 | 0.6380 | 0.6339 | 0.5613 |
| lgbm_load_826_slow | 0.6694 | 0.7308 | 0.6628 | 0.5030 | 0.3733 | 0.5788 | 0.6610 | 0.5970 |
| timesfm25_84 | 0.7611 | 0.8459 | 0.8594 | 0.4466 | 0.4196 | 0.7198 | 0.7605 | 0.6875 |
| mstl_182 | 0.9042 | 0.8236 | 1.0003 | 0.5799 | 0.4979 | 1.0820 | 1.1949 | 0.8690 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, holiday. Source: the same file, "## Experiment H", "### Relative MAE, holiday".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 |  | 0.3201 | 0.8438 |  |  |  |  |  |
| lgbm_load_826_slow |  | 0.3776 | 1.2228 |  |  |  |  |  |
| mstl_182 |  | 0.3893 | 1.0362 |  |  |  |  |  |
| naive |  | 1.0000 | 1.0000 |  |  |  |  |  |
| timesfm25_84 |  | 0.3235 | 1.0090 |  |  |  |  |  |

#### Test days, experiment H

Market time units per slice. Source: `reports/results/slices_core_test.md`, "## Experiment H", "### Market time units per slice".

| Slice | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| all | 2161 | 2161 | 2161 | 2161 | 2161 | 2161 | 2161 |
| spike | 17 | 3 | 0 | 52 | 48 | 36 | 22 |
| negative | 71 | 65 | 71 | 24 | 31 | 26 | 7 |
| weekend | 625 | 625 | 625 | 625 | 625 | 625 | 625 |
| holiday | 24 | 48 | 24 | 24 | 24 | 24 | 24 |

Relative MAE, all. Source: the same file, "## Experiment H", "### Relative MAE, all".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4048 | 0.4854 | 0.5155 | 0.4752 | 0.4296 | 0.5061 | 0.4846 | 0.4716 |
| chronos2_84 | 0.4568 | 0.4773 | 0.5446 | 0.5426 | 0.5496 | 0.5242 | 0.4608 | 0.5080 |
| timesfm25_84 | 0.4807 | 0.5127 | 0.6070 | 0.5548 | 0.5563 | 0.5679 | 0.4936 | 0.5390 |
| mstl_182 | 0.4831 | 0.5151 | 0.6137 | 0.6439 | 0.6486 | 0.5499 | 0.5116 | 0.5666 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, spike. Source: the same file, "## Experiment H", "### Relative MAE, spike".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 | 0.8749 | 0.9196 |  | 0.8072 | 0.8080 | 0.6655 | 0.8514 |  |
| lgbm_load_826_slow | 0.3793 | 0.9577 |  | 0.6293 | 0.6669 | 0.7782 | 0.9836 |  |
| mstl_182 | 0.8189 | 0.8200 |  | 0.6717 | 0.7105 | 0.6165 | 0.7750 |  |
| naive | 1.0000 | 1.0000 |  | 1.0000 | 1.0000 | 1.0000 | 1.0000 |  |
| timesfm25_84 | 0.9099 | 0.9794 |  | 0.7934 | 0.8159 | 0.8731 | 0.9568 |  |

Relative MAE, negative. Source: the same file, "## Experiment H", "### Relative MAE, negative".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 | 0.3791 | 0.4289 | 1.0599 | 0.4228 | 0.1853 | 0.3996 | 0.1678 | 0.4348 |
| lgbm_load_826_slow | 0.4959 | 0.8331 | 1.4339 | 0.4910 | 0.2359 | 0.2030 | 0.0681 | 0.5373 |
| timesfm25_84 | 0.7445 | 1.1417 | 3.4928 | 0.4384 | 0.2759 | 0.4178 | 0.1509 | 0.9517 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| mstl_182 | 0.9840 | 1.3798 | 4.0743 | 0.7068 | 0.2068 | 0.4245 | 0.2946 | 1.1530 |

Relative MAE, weekend. Source: the same file, "## Experiment H", "### Relative MAE, weekend".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.2862 | 0.4191 | 0.4585 | 0.5107 | 0.4754 | 0.5071 | 0.3817 | 0.4341 |
| chronos2_84 | 0.3386 | 0.3824 | 0.5076 | 0.4984 | 0.5212 | 0.5051 | 0.4346 | 0.4554 |
| timesfm25_84 | 0.3970 | 0.4550 | 0.6325 | 0.4884 | 0.5234 | 0.5524 | 0.4228 | 0.4959 |
| mstl_182 | 0.3626 | 0.4417 | 0.6116 | 0.8322 | 0.8097 | 0.5151 | 0.4521 | 0.5750 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, holiday. Source: the same file, "## Experiment H", "### Relative MAE, holiday".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.7113 | 0.2687 | 0.5370 | 0.6334 | 1.3054 | 0.4920 | 0.0423 | 0.5700 |
| timesfm25_84 | 0.8556 | 0.1736 | 0.4816 | 1.2974 | 1.1599 | 0.1575 | 0.1972 | 0.6176 |
| chronos2_84 | 1.7102 | 0.1584 | 0.4773 | 0.7578 | 0.9832 | 0.2611 | 0.2666 | 0.6592 |
| mstl_182 | 0.6358 | 0.2397 | 0.7125 | 2.1701 | 2.1799 | 0.1193 | 0.1721 | 0.8899 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

#### Tables that stand only in the files

- Experiment Q, validation days: `reports/results/slices_core_validation.md`, "## Experiment Q", under the headings "### Market time units per slice", "### Relative MAE, all", "### Relative MAE, spike", "### Relative MAE, negative", "### Relative MAE, weekend" and "### Relative MAE, holiday".
- Experiment Q, test days: `reports/results/slices_core_test.md`, "## Experiment Q", under the same six headings.
- The hour of the day, mean over the zones: in each of the two files, under "## Experiment H" and "## Experiment Q", heading "### Relative MAE by hour of the day, mean over the zones". The hour values of each zone stand in `reports/results/slices_core_validation.csv` and `reports/results/slices_core_test.csv`.

#### Figures

- Validation days: `reports/figures/results_slices_H_validation.png` and `reports/figures/results_slices_Q_validation.png`.
- Test days: `reports/figures/results_slices_H_test.png` and `reports/figures/results_slices_Q_test.png`.

Each figure is a bar chart for one experiment and one split, with one panel per zone. It shows the relative MAE of every model on the five named slices: all, spike, negative, weekend and holiday. The value axis is logarithmic and the same for every panel. Every bar starts at the line at 1. So a bar that goes down is a value below 1, and a bar that goes up is a value above 1. The owner chose this axis after the validation figures with a linear axis were unreadable: two cells of about 92 and 144 pressed every other bar flat. Source: the docstring of `src/epf/evaluation/diagnostic_figures.py` and the owner's choice of 2026-12-18.

#### What the numbers show

Validation days, experiment H:

- ES has no spike hour, so the spike mean is empty. Only FR (48 hours) and ES (24 hours) have holiday hours, so the holiday mean is empty. Source: the units table.
- Spike: in the six zones with spike hours, every value of `mstl_182`, `lgbm_load_826_slow` and `chronos2_84` is below 1. `timesfm25_84` is above 1 in DE_LU, at 1.0278. Source: "Relative MAE, spike".
- Negative: the mean of each of the four models is above 1: 2.0045, 2.4625, 6.7925 and 35.7030. In SE_1, SE_3 and SE_4 each of the four models is above 1. SE_3 has 2 negative hours and SE_4 has 1. There `mstl_182` has 92.4282 and 143.6400. Source: "Relative MAE, negative" and the units table.
- Weekend: `chronos2_84` has the lowest mean, 0.5613, and `lgbm_load_826_slow` the second lowest, 0.5970. On all hours the order of these two is the other way round, 0.5316 and 0.5551. `mstl_182` is above 1 in ES, SE_3 and SE_4. Source: "Relative MAE, weekend" and "Relative MAE, all".
- Holiday: in FR each of the four models beside naive is below 1, from 0.3201 to 0.3893. In ES only `chronos2_84` is below 1, at 0.8438. The ES holiday slice is one day. Source: "Relative MAE, holiday" and the units table.

Test days, experiment H:

- ES has no spike hour and FR has 3. Every zone has holiday hours: 24 in each zone and 48 in FR. Source: the units table.
- Spike: in the six zones with spike hours, every value of the four models is below 1. Source: "Relative MAE, spike".
- Negative: the means are 0.4348 for `chronos2_84`, 0.5373 for `lgbm_load_826_slow`, 0.9517 for `timesfm25_84` and 1.1530 for `mstl_182`. In ES all four models are above 1. In SE_1 to SE_4 all four models are below 1. Source: "Relative MAE, negative".
- Weekend: every value of the four models is below 1. The order of the means is the same as on all hours: `lgbm_load_826_slow` 0.4341, `chronos2_84` 0.4554, `timesfm25_84` 0.4959, `mstl_182` 0.5750. Source: "Relative MAE, weekend" and "Relative MAE, all".
- Holiday: six values are above 1. They are `chronos2_84` in DE_LU (1.7102), `lgbm_load_826_slow` in SE_2 (1.3054), `timesfm25_84` in SE_1 and SE_2 (1.2974 and 1.1599), and `mstl_182` in SE_1 and SE_2 (2.1701 and 2.1799). The holiday slice of each zone is one day, two days in FR. Source: "Relative MAE, holiday" and the units table.
- ES on the test days: 7 of the 90 test days, 2026-11-06 to 2026-11-12, have no wind forecast and no solar forecast. `lgbm_load_826_slow` reads these inputs, so its ES values on the test days include these days.

Swedish zones: SE_1 and SE_2 give near-duplicate results. They are two zones but not two independent pieces of evidence. For example, SE_1 and SE_2 hold five of the six values above 1 in the test-day holiday table of experiment H. SE_4 has no usable solar forecast.

#### Limits

The notes of both files, word for word:

- The spike and the negative slice are picked by the realised price, which no forecast knows in advance.
- The reference model naive repeats the price of 7 days before, so it is weak on spikes by its construction.
- A slice with few units gives a noisy value. The first table of each experiment shows the units.
- The hour values of each zone stand in the CSV file.

The size of the holiday slice. By the calendar of the `holidays` package, the holiday dates inside the splits are:

- Validation days: FR 2026-07-14 (Tuesday) and 2026-08-15 (Saturday), ES 2026-08-15 (Saturday). DE_LU, SE_1, SE_2, SE_3 and SE_4 have no holiday on the validation days, so their holiday cells are empty.
- Test days: DE_LU 2026-10-03 (Saturday), FR 2026-11-01 (Sunday) and 2026-11-11 (Wednesday), ES 2026-10-12 (Monday), SE_1 to SE_4 2026-10-31 (Saturday).

So a holiday cell rests on one or two days: 24 or 48 hours on experiment H, 96 or 192 quarter-hours on experiment Q. A holiday on a Saturday or a Sunday is also in the weekend slice.

Few units. A slice with very few units gives a noisy relative MAE. Example: on the validation days of experiment H the negative slice has 2 hours in SE_3 and 1 hour in SE_4, and `mstl_182` has 92.4282 and 143.6400 there (`reports/results/slices_core_validation.md`). The spike slice has 0 to 75 hours per zone on the validation days of experiment H, and 0 to 52 on the test days.

The validation days are 60 days of one summer.

## 7. Results for RQ2

Sources of this part: `docs/MODEL_NOTES.md`, "Chronos-2 with covariates and the price-only twin", sections 3 to 12, and "LightGBM", sections 4, 6 and 8. `docs/DECISIONS.md` entries 48, 67, 71, 87, 89, 90, 93, 101, 120, 124 to 128, 133 and 134. The rows of every relative MAE are in `reports/results/backtest_core.csv`. The cost of `chronos2_84` and `lgbm_load_826_slow` comes from `reports/results/comparison_core.md`, "## Cost", as in part 6.1.

RQ2 asks if extra inputs improve the forecasts: the load, wind and solar forecast and the calendar (`docs/PROJECT_CONTEXT.md` §1). This part answers it twice, with two pairs. The two settings of a pair differ in their inputs only.

- LightGBM: `lgbm_load_826_slow` against its price-only twin `lgbm_price_826_slow`.
- Chronos-2: `chronos2_fcst_84` against `chronos2_84`.

The validation days are 2026-06-23 to 2026-08-21, 60 days. The test days are 2026-08-22 to 2026-11-19, 90 days. `chronos2_fcst_84` and `lgbm_price_826_slow` were each scored on the test days once, on 2026-12-19, after the owner's yes (`docs/DECISIONS.md` entries 120, D9 and D10, 133 and 134). The test numbers must not steer any later choice.

### 7.1 Method

- The LightGBM pair. `lgbm_load_826_slow` reads the feature groups price, calendar, load forecast, wind forecast, solar forecast and actual load at D-2. `lgbm_price_826_slow` reads price and calendar only. Everything else is equal: 400 trees, a learning rate of 0.025 and a window of 826 days (`docs/DECISIONS.md` entry 128). So this pair measures the day-ahead forecasts and actual load at D-2 together. Both read the calendar.
- The twin is no candidate, and no rule picked it. The owner named it in D10. It was set in the config in commit `f4c452e`, before any run of 19 Dec 2026 (`docs/DECISIONS.md` entries 120, 125 and 128).
- The Chronos-2 pair. Both settings read the last 84 days of prices and fit nothing. `chronos2_fcst_84` also reads the calendar and the day-ahead load, wind and solar forecast as covariates (part 4). So this pair measures the calendar and the day-ahead forecasts together (`docs/DECISIONS.md` entry 125, Reason).
- How `chronos2_fcst_84` was chosen. Three nested candidates ran on the validation days of experiment H: `chronos2_fcst_84`; `chronos2_load_84`, which adds actual load at D-2; and `chronos2_all_84`, which adds weather too. The rule is that of part 4, "How a setting was chosen": the lowest mean relative MAE over the seven zones wins, and in a tie the setting with fewer inputs wins. The rule and the candidates were committed in `f4c452e` at 2026-12-19T09:19:24Z, before the first run at 2026-12-19T09:32:01Z (`docs/DECISIONS.md` entries 125 and 126).
- After the pick, `chronos2_fcst_84` ran on the validation days of experiment Q with the same entry. The two candidates that lost ran on validation H only and have no test row (`docs/DECISIONS.md` entries 126, 127 and 133).
- The earlier LightGBM candidates. On 2026-11-26 four nested LightGBM settings ran on the validation days of experiment H: `lgbm_price`, `lgbm_fcst`, `lgbm_load` and `lgbm_all`. Each adds one kind of input to the one before it. They have the defaults of LightGBM (a learning rate of 0.1 and 31 leaves), 100 trees and all history (`docs/MODEL_NOTES.md`, "LightGBM", section 4, `docs/DECISIONS.md` entry 87). They ran on validation H only (`docs/DECISIONS.md` entries 87 and 89). They can split the gain between the inputs, which the twin pair cannot (7.3).
- How firm a gap is. `python -m epf.evaluation.firmness` draws 2000 resamples of whole validation days with seed 42 (part 5). It was run on validation H for both pairs and on validation Q for the LightGBM pair. No bootstrap was run on validation Q for the Chronos-2 pair, and none on the test days (`docs/DECISIONS.md` entries 127, 128, 133 and 134).

### 7.2 Relative MAE of the two pairs

The rows are sorted by the mean, the lowest first. Each row is copied as `python -m epf.evaluation.tables` printed it on 2026-12-19.

#### Validation days, experiment H

Source: `docs/MODEL_NOTES.md`, "Chronos-2 with covariates and the price-only twin", section 5 (all rows but the twin) and section 8 (the twin). The same rows are in `docs/DECISIONS.md` entries 126 and 128.

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.4353 | 0.4654 | 0.4775 | 0.6022 | 0.4688 | 0.4707 | 0.4022 | 0.4746 |
| chronos2_load_84 | 0.4334 | 0.4697 | 0.4841 | 0.5903 | 0.4742 | 0.4703 | 0.4090 | 0.4759 |
| chronos2_all_84 | 0.4368 | 0.4614 | 0.5027 | 0.5862 | 0.4721 | 0.4603 | 0.4126 | 0.4760 |
| lgbm_load_826_slow | 0.4909 | 0.5548 | 0.5707 | 0.6235 | 0.5122 | 0.4890 | 0.4797 | 0.5316 |
| chronos2_84 | 0.5874 | 0.5071 | 0.5463 | 0.6217 | 0.5893 | 0.5335 | 0.5006 | 0.5551 |
| lgbm_price_826_slow | 0.7346 | 0.5989 | 0.6592 | 0.6517 | 0.6098 | 0.6336 | 0.5899 | 0.6397 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

#### Validation days, experiment Q

Source: the same file and section, section 7 (all rows but the twin) and section 8 (the twin). The same rows are in `docs/DECISIONS.md` entries 127 and 128.

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.4264 | 0.4656 | 0.4741 | 0.5987 | 0.5388 | 0.4861 | 0.4484 | 0.4912 |
| lgbm_load_826_slow | 0.5304 | 0.5784 | 0.6227 | 0.6911 | 0.6059 | 0.5040 | 0.5152 | 0.5782 |
| chronos2_84 | 0.6147 | 0.5272 | 0.5860 | 0.6436 | 0.6478 | 0.5550 | 0.5115 | 0.5837 |
| lgbm_price_826_slow | 0.7754 | 0.6070 | 0.7364 | 0.7027 | 0.6751 | 0.6520 | 0.6353 | 0.6834 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

#### Test days, experiment H

Source: the same file and section, section 9. The same rows are in `docs/DECISIONS.md` entries 133 and 134. The rows of `timesfm25_84` and `mstl_182` stand there too and in part 6.1.

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.2853 | 0.3787 | 0.4078 | 0.4367 | 0.4094 | 0.4292 | 0.3800 | 0.3896 |
| lgbm_load_826_slow | 0.4048 | 0.4854 | 0.5155 | 0.4752 | 0.4296 | 0.5061 | 0.4846 | 0.4716 |
| chronos2_84 | 0.4568 | 0.4773 | 0.5446 | 0.5426 | 0.5496 | 0.5242 | 0.4608 | 0.5080 |
| lgbm_price_826_slow | 0.6541 | 0.5883 | 0.6625 | 0.5784 | 0.6133 | 0.6287 | 0.5797 | 0.6150 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

#### Test days, experiment Q

Source: the same file and section, section 9, and `docs/DECISIONS.md` entries 133 and 134.

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.2862 | 0.3836 | 0.4308 | 0.5097 | 0.4830 | 0.4703 | 0.4104 | 0.4248 |
| lgbm_load_826_slow | 0.4028 | 0.4789 | 0.5245 | 0.4936 | 0.4440 | 0.5030 | 0.5079 | 0.4792 |
| chronos2_84 | 0.4718 | 0.4914 | 0.5889 | 0.5945 | 0.5946 | 0.5344 | 0.4920 | 0.5382 |
| lgbm_price_826_slow | 0.6611 | 0.5837 | 0.6598 | 0.5702 | 0.6381 | 0.6036 | 0.5904 | 0.6153 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

#### The gaps of the two pairs

A gap is the mean of the setting without the extra inputs minus the mean of the setting with them. A positive gap means that the extra inputs lower the error. The bootstrap mean is the mean over the 2000 resamples, so it can differ a little from the gap of the table means (`docs/MODEL_NOTES.md`, "LightGBM", section 8).

| Pair | Run | Gap of the table means | Bootstrap mean (95% interval) | Zones where the extra inputs are lower | Source |
|---|---|---|---|---|---|
| chronos2_84 minus chronos2_fcst_84 | Validation H | 0.0805 | +0.0809 (+0.0606 to +0.1030) | 7 of 7 | `docs/DECISIONS.md` entries 126 and 133 |
| chronos2_84 minus chronos2_fcst_84 | Validation Q | 0.0925 | none | 7 of 7 | `docs/DECISIONS.md` entry 127 |
| chronos2_84 minus chronos2_fcst_84 | Test H | 0.1184 | none | 7 of 7 | `docs/DECISIONS.md` entry 133 |
| chronos2_84 minus chronos2_fcst_84 | Test Q | 0.1134 | none | 7 of 7 | `docs/DECISIONS.md` entry 133 |
| lgbm_price_826_slow minus lgbm_load_826_slow | Validation H | 0.1081 | +0.1087 (+0.0799 to +0.1404) | 7 of 7 | `docs/DECISIONS.md` entries 128 and 134 |
| lgbm_price_826_slow minus lgbm_load_826_slow | Validation Q | 0.1052 | +0.1059 (+0.0766 to +0.1379) | 7 of 7 | `docs/DECISIONS.md` entries 128 and 134 |
| lgbm_price_826_slow minus lgbm_load_826_slow | Test H | 0.1434 | none | 7 of 7 | `docs/DECISIONS.md` entry 134 |
| lgbm_price_826_slow minus lgbm_load_826_slow | Test Q | 0.1361 | none | 7 of 7 | `docs/DECISIONS.md` entry 134 |

#### Cost

Source: `docs/MODEL_NOTES.md`, "Chronos-2 with covariates and the price-only twin", section 11, for `chronos2_fcst_84` and `lgbm_price_826_slow`. `reports/results/comparison_core.md`, "## Cost", for `chronos2_84` and `lgbm_load_826_slow`. The seconds are the day loops of the seven zones added up (part 5, "Cost").

| Model | H validation, s | Q validation, s | H test, s | Q test, s |
|---|---|---|---|---|
| chronos2_fcst_84 | 217.2 | 1054.9 | 318.3 | 1517.7 |
| chronos2_84 | 58.7 | 157.6 | 82.4 | 224.3 |
| lgbm_load_826_slow | 436.8 | 215.3 | 694.5 | 472.2 |
| lgbm_price_826_slow | 149.6 | 80.6 | 320.8 | 184.7 |

The peak memory of `chronos2_fcst_84` was 1078 MB on validation H, 1186 MB on validation Q, and 1075 and 1243 MB on test H and Q. That of `lgbm_price_826_slow` was 300, 306, 302 and 313 MB (`docs/MODEL_NOTES.md`, the same section 11). The comparison file gives 1064 MB for `chronos2_84` and 340 MB for `lgbm_load_826_slow` (part 6.1). Everything ran on the CPU.

#### The ES days without a wind and solar forecast

7 of the 90 ES test days, 2026-11-06 to 2026-11-12, have no wind and no solar forecast. A read-only script of 2026-12-19 printed the relative MAE in ES inside and outside these days, pooled over the market time units of the days. Source: `docs/MODEL_NOTES.md`, "Chronos-2 with covariates and the price-only twin", section 9, "The ES look", and `docs/DECISIONS.md` entries 133 and 134, Limits.

| Model | H, the other 83 days | H, the 7 days | Q, the other 83 days | Q, the 7 days |
|---|---|---|---|---|
| chronos2_fcst_84 | 0.3875 | 0.5774 | 0.4132 | 0.5768 |
| lgbm_load_826_slow | 0.5101 | 0.5607 | 0.5179 | 0.5791 |
| chronos2_84 | 0.546 | 0.5326 | 0.5928 | 0.5566 |
| lgbm_price_826_slow | 0.6726 | 0.5778 | 0.6693 | 0.581 |

The values are copied with the decimals that the script printed.

#### What the numbers show

- RQ2 for Chronos-2: the setting with the calendar and the day-ahead forecasts has the lower mean on all four runs, and it is lower in all seven zones in each run. On validation H the bootstrap interval, +0.0606 to +0.1030, lies above zero. Source: the gap table.
- On the test days the smallest Chronos-2 gap of a zone is 0.0808 in SE_4 on H and 0.0641 in SE_3 on Q. The largest is in DE_LU, 0.1715 on H and 0.1856 on Q (`docs/DECISIONS.md` entry 133).
- RQ2 for LightGBM: the setting with the day-ahead forecasts and actual load at D-2 has the lower mean on all four runs, and it is lower in all seven zones in each run. On validation H and Q both bootstrap intervals lie above zero. Source: the gap table.
- On the test days the LightGBM gaps of the zones run from 0.0951 in SE_4 to 0.2493 in DE_LU on H, and from 0.0766 in SE_1 to 0.2583 in DE_LU on Q (`docs/DECISIONS.md` entry 134).
- Both test gaps of each pair are larger than its validation gaps. The test gaps have no interval (`docs/DECISIONS.md` entries 133 and 134).
- With the extra inputs, Chronos-2 is ahead of LightGBM. On validation H `lgbm_load_826_slow` is +0.0570 (95% interval +0.0306 to +0.0817) against `chronos2_fcst_84` (`docs/DECISIONS.md` entry 126). On validation Q `chronos2_fcst_84` is lower in all seven zones (`docs/DECISIONS.md` entry 127). On the test days its mean is 0.0820 below on H and 0.0544 below on Q. On test Q it is higher than `lgbm_load_826_slow` in SE_1 by 0.0161 and in SE_2 by 0.0390 (`docs/DECISIONS.md` entry 133).
- Without the forecasts and actual load, LightGBM falls behind `chronos2_84`. `lgbm_price_826_slow` has the highest mean of the four settings on all four runs. On the test days `mstl_182` is below the twin too, 0.5666 against 0.6150 on H and 0.5691 against 0.6153 on Q. The twin is below `mstl_182` in SE_1 and SE_2 only, on both experiments (`docs/DECISIONS.md` entry 134). None of these gaps has an interval.
- The lower test means. All means are lower on the test days than on the validation days, because the price of 7 days before was a much worse forecast in the autumn (`docs/DECISIONS.md` entries 67, 90, 101 and 133). Over the seven zones the mean MAE of the naive forecast rose from 29.63 to 54.83 EUR/MWh on H and from 30.08 to 55.39 on Q. That of `chronos2_fcst_84` rose from 13.66 to 20.89 on H and from 14.38 to 22.73 on Q. So it did not become more accurate in EUR/MWh (`docs/DECISIONS.md` entry 133).
- The cost of the covariates. On validation H the day loops of `chronos2_fcst_84` took 217.2 seconds against 58.7 for `chronos2_84`, and on validation Q 1054.9 against 157.6. Why the Q loops took so much longer than the H loops was not measured (`docs/DECISIONS.md` entry 127). The twin has shorter day loops than `lgbm_load_826_slow` in all four columns. Source: the cost table.
- The ES days. On the 7 days without a wind and solar forecast, `chronos2_fcst_84` has 0.5774 on H and 0.5768 on Q in ES, against 0.3875 and 0.4132 on the other 83 days. On those 7 days it is above `chronos2_84`, which reads no forecast, on both experiments. These are 7 days of one zone, and no cause was measured (`docs/MODEL_NOTES.md`, "Chronos-2 with covariates and the price-only twin", section 9).

### 7.3 Actual load and weather on top of the forecasts

#### The LightGBM candidates of 26 Nov 2026, validation days, experiment H

Source: `docs/MODEL_NOTES.md`, "LightGBM", section 6, the rows of the four nested settings and of `naive`, as `python -m epf.evaluation.tables --experiment H --split validation` printed them.

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_all | 0.5725 | 0.5940 | 0.5813 | 0.5557 | 0.4891 | 0.5053 | 0.4884 | 0.5409 |
| lgbm_fcst | 0.5741 | 0.6002 | 0.5936 | 0.5776 | 0.5022 | 0.5236 | 0.5062 | 0.5539 |
| lgbm_load | 0.5724 | 0.5962 | 0.5912 | 0.5834 | 0.4970 | 0.5254 | 0.5127 | 0.5540 |
| lgbm_price | 0.7064 | 0.6547 | 0.7248 | 0.6277 | 0.5887 | 0.6617 | 0.6340 | 0.6569 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

The pair lines of the bootstrap. Source: `docs/MODEL_NOTES.md`, "LightGBM", section 8, which takes them from section 7. Each difference is the first setting minus the second.

| Question | Settings compared | Mean relative MAE | Difference | 95% interval | Reading in the source |
|---|---|---|---|---|---|
| Do the load, wind and solar forecasts help? | lgbm_fcst against lgbm_price | 0.5539 against 0.6569 | -0.1037 | -0.1398 to -0.0714 | Yes, clearly, and in every zone |
| Does the actual load of D-2 help on top? | lgbm_load against lgbm_fcst | 0.5540 against 0.5539 | +0.0001 | -0.0035 to +0.0034 | No |
| Does weather help, on 826 days? | lgbm_all_826 against lgbm_load_826 | 0.5430 against 0.5359 | +0.0072 | -0.0022 to +0.0175 | Not settled. The mean is worse with weather |
| Does weather help, on 364 days? | lgbm_all_364 against lgbm_load_364 | 0.5655 against 0.5622 | +0.0037 | -0.0079 to +0.0144 | Not settled |
| Does weather help, on all history? | lgbm_all against lgbm_load | 0.5409 against 0.5540 | -0.0131 | -0.0308 to +0.0003 | Not settled. The mean is better with weather |

The rows of `lgbm_load_826`, `lgbm_all_826`, `lgbm_load_364` and `lgbm_all_364` stand in the same section 6.

#### The Chronos-2 candidates, validation days, experiment H

The rows of the three candidates stand in the first table of 7.2. The bootstrap, each candidate minus `chronos2_fcst_84`. Source: `docs/MODEL_NOTES.md`, "Chronos-2 with covariates and the price-only twin", section 6, block 4, and `docs/DECISIONS.md` entry 126.

| Candidate | Adds to chronos2_fcst_84 | Bootstrap mean | 95% interval |
|---|---|---|---|
| chronos2_load_84 | actual load at D-2 | +0.0012 | -0.0035 to +0.0055 |
| chronos2_all_84 | actual load at D-2 and weather | +0.0013 | -0.0065 to +0.0091 |

#### What the numbers show

- For LightGBM on these 60 days the gain over prices and the calendar comes from the day-ahead load, wind and solar forecast. Actual load at D-2 adds nothing that the days can show: +0.0001 (-0.0035 to +0.0034). Source: the pair table.
- Weather is not settled for LightGBM. Its interval holds zero on 826, 364 and all days. On 826 and 364 days the mean is worse with weather, and on all history it is better. Source: the pair table.
- For Chronos-2 the three candidates are a tie inside the noise. Both intervals hold zero. So actual load at D-2, or actual load and weather together, gives no difference that these 60 days can show (`docs/DECISIONS.md` entry 126).
- The zones disagree among the Chronos-2 candidates. Of the six models of the firmness command, `chronos2_fcst_84` is the best in ES, SE_2 and SE_4, `chronos2_all_84` in FR, SE_1 and SE_3, and `chronos2_load_84` in DE_LU. The order of the three also changes between the halves of the days (`docs/MODEL_NOTES.md`, "Chronos-2 with covariates and the price-only twin", section 6).
- So the freeze of `chronos2_fcst_84` means that the rule picks it. It does not show that it is better than the two other candidates (`docs/DECISIONS.md` entry 126).
- The twin pair of 7.2 does not split its gain between the day-ahead forecasts and actual load at D-2. The split above was measured in another setting: all history, 100 trees and the default learning rate. Whether it holds on the window of 826 days, or on experiment Q, was not measured (`docs/DECISIONS.md` entry 128).

### 7.4 The leakage search

The rule of part 4 asks for a search for leakage when a mean is clearly below 0.42, the low end of the published range (`docs/PROJECT_CONTEXT.md` §7, `docs/DECISIONS.md` entry 125).

- On the validation days no candidate mean is below 0.42. The lowest relative MAE of a candidate in a zone is 0.4022, `chronos2_fcst_84` in SE_4 on H (`docs/DECISIONS.md` entry 126).
- On the test days the mean of `chronos2_fcst_84` on H is 0.3896, below 0.42. Its lowest zone is DE_LU on H, 0.2853. Its mean on Q is 0.4248 (`docs/DECISIONS.md` entry 133).
- The work then stopped. A read-only audit of 2026-12-19 looked for a leak. It ran no model, no backtest and no pytest, and it loaded no weights. Its scripts are not committed (`docs/DECISIONS.md` entry 133).
- What the audit found (`docs/DECISIONS.md` entry 133, `docs/MODEL_NOTES.md`, "Chronos-2 with covariates and the price-only twin", section 10):
  - It built 8 inputs of the model: DE_LU on 2026-08-22, 2026-10-25 and 2026-11-19 and ES on 2026-11-09, each on H and Q. In all 8 the price context ends with the last market time unit of D-1 and holds no price of D.
  - Every covariate array equals its own computation from the day-ahead columns of the processed table or from the calendar. 88 arrays were compared, 44 past and 44 future, and none differed. Actual load is no key of `chronos2_fcst_84`.
  - With every price, actual load and weather value of the zone replaced by noise, every covariate array stayed the same.
  - A search between each covariate and the price, at shifts of up to one day either way, found no correlation above 0.999 in absolute value. At no shift did a covariate equal the price, or lie within 0.01 of it, at every unit where both values exist. A first version of the search printed one hit, a correlation of 0.9995 in absolute value that rested on 3 finite pairs of 24. The search was then rewritten to need at least half of the part as valid pairs.
  - In the saved test forecasts of `chronos2_fcst_84`, `lgbm_load_826_slow` and `chronos2_84`, no forecast equals its actual price, and no day has a daily MAE below 1 EUR/MWh. The smallest daily MAE of `chronos2_fcst_84` is 1.07 EUR/MWh, SE_1 on Q on 2026-08-29.
  - From the validation to the test days `chronos2_fcst_84` fell by 0.0850 on H and by 0.0664 on Q. The four earlier models fell by 0.0471 to 0.1221 on H and by 0.0455 to 0.1140 on Q. So its fall lies inside their range.
  - The load forecast is not a copy of actual load: on H the two are equal in at most 2 of the 2160 or 2161 hours of a zone.
  - The weights are older than the test days: the pinned revision was last changed on 2026-06-05 (`docs/DECISIONS.md` entry 93).
- The owner answered "No leak found, go on" on 2026-12-19. The audit counts as the search for leakage that `docs/PROJECT_CONTEXT.md` §7 asks for (`docs/DECISIONS.md` entry 133).
- The twin. Its lowest relative MAE in a row is 0.5702, SE_1 on Q, and no mean of the twin is below 0.42. The audit built no input of the twin (`docs/DECISIONS.md` entry 134).

What the audit could not rule out stands in 7.5.

### 7.5 Limits

- The publication time of the wind and solar forecast. `chronos2_fcst_84` and `lgbm_load_826_slow` read the ENTSO-E day-ahead wind and solar forecasts. ENTSO-E defines them as the last one submitted before 18:00 on D-1, after the 12:00 gate closure (`docs/PROJECT_CONTEXT.md` §5). The files carry no publication time and no version history. They were downloaded on 22 and 24 Nov 2026, after the test days, and ENTSO-E can add a value days later. So a value sent after the origin cannot be told apart from the value known at the origin. The RQ2 gaps of both pairs rest on these values (`docs/DECISIONS.md` entries 133 and 134).
- The audit shows what goes into the model, not what Chronos-2 does with it. It built 8 of the 1260 inputs of H and Q (4 of the 630 zone-days), and it made no forecast again. Its search between covariates and price was linear and within one day of shift. The wind and solar forecasts could not be compared with any outcome, because the tables hold no actual wind or solar generation (`docs/DECISIONS.md` entry 133, Limits, `docs/MODEL_NOTES.md`, "Chronos-2 with covariates and the price-only twin", section 12).
- ES has no wind and no solar forecast on 7 of the 90 test days, 2026-11-06 to 2026-11-12. `chronos2_fcst_84` reads them as empty covariates, and `lgbm_load_826_slow` reads the same forecasts. The ES test values of both include these days (7.2, "The ES days without a wind and solar forecast").
- The solar covariate of `chronos2_fcst_84`, and the solar feature of `lgbm_load_826_slow`, are empty in SE_1 to SE_4. SE_4 has the most solar of the Swedish zones and no usable solar forecast. An all-empty covariate still moves the forecast of Chronos-2 (`docs/MODEL_NOTES.md`, "Chronos-2 with covariates and the price-only twin", sections 2 and 12, `docs/DECISIONS.md` entry 71). The twin reads no solar feature (`docs/DECISIONS.md` entry 128).
- The 60 validation days, 2026-06-23 to 2026-08-21, are one summer. Three Chronos-2 settings were compared on the same days, so the mean of the winner is somewhat optimistic (`docs/DECISIONS.md` entry 126).
- SE_1 and SE_2 give near-duplicate results. They are two zones, but not two independent pieces of evidence, and the mean counts the north of Sweden about twice (`docs/DECISIONS.md` entry 48).
- The bootstrap treats the days as independent, so its intervals are likely too narrow. No bootstrap was run on experiment Q for the Chronos-2 pair, and none on the test days, so those gaps have no interval (`docs/MODEL_NOTES.md`, "Chronos-2 with covariates and the price-only twin", section 12).
- The two pairs measure different things. The LightGBM pair adds the day-ahead forecasts and actual load at D-2, and both of its settings read the calendar. The Chronos-2 pair adds the calendar and the day-ahead forecasts. Neither pair splits its gain between the inputs it adds (`docs/DECISIONS.md` entries 125 and 128).
- The calendar of Chronos-2 cannot tell a holiday from a Sunday (`docs/DECISIONS.md` entry 124).
- All three Chronos-2 candidates share one context of 84 days. Another context was not tried (`docs/DECISIONS.md` entry 125).
- On experiment Q the window of 826 days of both LightGBM settings does not apply, because the 15-minute table starts on 2025-10-01 (`docs/DECISIONS.md` entry 89).
- The weather comparison of LightGBM on all history: weather exists from 2024-03-15 only, so 1893 of the 2723 training days of the first fit have empty weather features. The gain of `lgbm_all` over `lgbm_load` cannot be told apart from a model that treats the recent years on their own. This is reasoning, not a measurement (`docs/MODEL_NOTES.md`, "LightGBM", section 8).
- The error of the clock-change day 2026-10-25 was not looked at alone (`docs/DECISIONS.md` entries 133 and 134).
- The run times are noisy. Everything ran on the CPU of one laptop (`docs/MODEL_NOTES.md`, "Chronos-2 with covariates and the price-only twin", section 12).

## 8. Prediction intervals

Sources of this part: `docs/MODEL_NOTES.md`, "Prediction intervals", sections 1 to 5, 7 and 8. `docs/DECISIONS.md` entries 48, 67, 91, 120, 129 to 133, 135 and 137. The rows are in `reports/results/quantile_core.csv`, and the widening of each zone is in `reports/results/widening_core.csv`. On 2026-12-20 a read-only snippet that wrote no file printed the coverage, the width and the mean pinball of the newest row per method, split, experiment and zone of `quantile_core.csv`. Every cell of the tables in 8.3 and 8.4 equals its print. The widening table of 8.2 was compared with `widening_core.csv` on the same day.

The validation days are 2026-06-23 to 2026-08-21, 60 days. The test days are 2026-08-22 to 2026-11-19, 90 days. Each method was scored on the test days once, on 2026-12-19 (`docs/DECISIONS.md` entry 135). The test numbers must not steer any later choice.

### 8.1 Method

The four methods give the levels 0.05, 0.25, 0.5, 0.75 and 0.95 (`backtest.quantile_levels`). The 50% interval runs from 0.25 to 0.75, and the 90% interval from 0.05 to 0.95. The coverage, the width, the mean pinball and the crossing share are defined in part 5, "Intervals".

| Method | Point setting | How the levels are made | Source |
|---|---|---|---|
| lgbm_load_826_slow_quantiles | lgbm_load_826_slow | One set of trees per level with the LightGBM objective `quantile` and `alpha` set to the level. The features, window, trees and learning rate are those of the frozen entry. The five values of a market time unit can cross, so they are sorted before they are scored | `docs/DECISIONS.md` entry 91 |
| lgbm_load_826_slow_quantiles_widened | lgbm_load_826_slow | The sorted levels of the row above, widened by split conformal prediction on the validation days (8.2) | `docs/DECISIONS.md` entry 131 |
| chronos2_84_quantiles | chronos2_84 | Five levels from one call of the Chronos-2 pipeline. All five are trained levels of the model, so nothing is interpolated | `docs/DECISIONS.md` entries 129 and 130 |
| chronos2_fcst_84_quantiles | chronos2_fcst_84 | The same, with the covariates of `chronos2_fcst_84` | `docs/DECISIONS.md` entries 129 and 130 |

- The Chronos-2 quantiles come from `python -m epf.evaluation.zero_shot_quantiles`. It runs the day loop of the LightGBM quantile command, so the days, the cuts, the sort, the scores and the checks are the same (`docs/DECISIONS.md` entry 129).
- The median check: the 0.5 level of Chronos-2, before the sort, must equal the saved point forecast of the same setting exactly. A failed check writes nothing for the zone group. It passed in all 28 zone-experiments on the validation days and on all 14 lines of each test run (`docs/DECISIONS.md` entries 129, 130 and 135).
- The Chronos-2 quantiles are those of the model. They were not calibrated or widened (`docs/DECISIONS.md` entry 130).
- The runs. The LightGBM quantile rows of the validation days are those of 2026-11-26 (`docs/DECISIONS.md` entry 91). Runs 6 to 8 of 2026-12-19 gave the validation rows of the other three methods (`docs/MODEL_NOTES.md`, "Prediction intervals", section 1). Runs 11 to 14 scored the test days once each:

| Run | Command | Start (UTC) | Start to end (s) |
|---|---|---|---|
| 11 | `python -m epf.evaluation.quantiles --split test` | 2026-12-19T14:32:39Z | 997 |
| 12 | `python -m epf.evaluation.widening --split test` | 2026-12-19T14:52:41Z | 2 |
| 13 | `python -m epf.evaluation.zero_shot_quantiles --model chronos2_84 --split test` | 2026-12-19T14:56:24Z | 297 |
| 14 | `python -m epf.evaluation.zero_shot_quantiles --model chronos2_fcst_84 --split test` | 2026-12-19T15:04:37Z | 1898 |

Source: `docs/MODEL_NOTES.md`, "Prediction intervals", sections 4 and 7, and `docs/DECISIONS.md` entry 135.

- The owner approved one scoring of the Chronos-2 quantiles and the widened LightGBM intervals on the test days (`docs/DECISIONS.md` entry 120, D11). Run 11 scored the LightGBM quantile forecasts of the test days, which the widened intervals are built from. The words of D11 do not name it. It rests on the builder's reading of D11 (`docs/DECISIONS.md` entry 135), which the owner approved on 2026-12-20 (`docs/DECISIONS.md` entry 137).
- Every run passed every check in every zone on both experiments, and no log printed a FAIL (`docs/DECISIONS.md` entry 135).

### 8.2 The conformal widening

The method stands in part 5, "The conformal widening". In short: the score of a market time unit is how far the price lies outside the LightGBM interval, in naive MAEs of its zone on the validation days. The scores of the seven zones are pooled per experiment and interval. q is the k-th smallest score. The widening of a zone is q times its naive MAE on the validation days (`docs/DECISIONS.md` entry 131).

Source: `reports/results/widening_core.csv`, q to 6 decimals and the widening to 4, as in `docs/MODEL_NOTES.md`, "Prediction intervals", section 2. The widening is in EUR/MWh.

| Experiment | Interval | n | k | q | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| H | 50% | 10080 | 5041 | 0.077147 | 2.6983 | 2.6302 | 1.8729 | 1.4225 | 1.5411 | 2.3113 | 3.5272 |
| H | 90% | 10080 | 9073 | 0.302548 | 10.5819 | 10.3148 | 7.3448 | 5.5785 | 6.0436 | 9.0641 | 13.8328 |
| Q | 50% | 40320 | 20161 | 0.106006 | 3.7432 | 3.6922 | 2.6003 | 1.9940 | 2.1538 | 3.2198 | 4.9145 |
| Q | 90% | 40320 | 36289 | 0.354366 | 12.5132 | 12.3425 | 8.6926 | 6.6658 | 7.2000 | 10.7633 | 16.4287 |

The naive MAE of the validation days in EUR/MWh, the column `naive_mae` of the same file:

| Experiment | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| H | 34.9760 | 34.0931 | 24.2766 | 18.4385 | 19.9757 | 29.9594 | 45.7210 |
| Q | 35.3114 | 34.8297 | 24.5299 | 18.8104 | 20.3181 | 30.3734 | 46.3607 |

- n is 7 zones times 60 days times 24 hours on H, or times 96 quarter-hours on Q. The validation days hold no clock change (`docs/DECISIONS.md` entry 131).
- The test days use the widening of this file, so the naive MAE of the test days is never read. Run 12 widened with the naive MAE of the validation days, for example 34.9760 for DE_LU on H, where the naive MAE of the test days is 68.9198. The file did not change on the test days: its sha256 is the same before run 11 and after run 12 (`docs/DECISIONS.md` entry 135).

The pooled coverage of the seven zones before and after the widening, as run 8 and run 12 printed it. Source: `docs/DECISIONS.md` entries 131 and 135.

| Split | Experiment | 50% before | 50% after | 90% before | 90% after |
|---|---|---|---|---|---|
| Validation | H | 0.3848 | 0.5001 | 0.7538 | 0.9001 |
| Validation | Q | 0.3407 | 0.5000 | 0.7328 | 0.9000 |
| Test | H | 0.3321 | 0.4085 | 0.6794 | 0.8094 |
| Test | Q | 0.3117 | 0.4164 | 0.6639 | 0.8238 |

The coverage after the widening on the validation days is in-sample: q was chosen on these very days, so it is close to the target by construction (`docs/DECISIONS.md` entry 131).

### 8.3 Validation days

The coverage Mean is the mean over the seven zones. Every zone has the same number of market time units, so it equals the pooled coverage. The mean pinball is in EUR/MWh and has no mean over the zones, because the zones differ in price level (`docs/DECISIONS.md` entry 135). The targets are 0.50 and 0.90.

#### Experiment H

Source: `docs/DECISIONS.md` entry 135, "Validation days, experiment H", and `docs/MODEL_NOTES.md`, "Prediction intervals", section 3.

| Method | Measure | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow_quantiles | coverage 50% | 0.3569 | 0.3660 | 0.3500 | 0.4222 | 0.3569 | 0.4382 | 0.4035 | 0.3848 |
| lgbm_load_826_slow_quantiles_widened | coverage 50% | 0.4597 | 0.4611 | 0.4590 | 0.5500 | 0.4917 | 0.5375 | 0.5417 | 0.5001 |
| chronos2_84_quantiles | coverage 50% | 0.3993 | 0.4271 | 0.4576 | 0.4306 | 0.4417 | 0.4396 | 0.4611 | 0.4367 |
| chronos2_fcst_84_quantiles | coverage 50% | 0.4139 | 0.4104 | 0.4208 | 0.4125 | 0.4729 | 0.4903 | 0.5361 | 0.4510 |
| lgbm_load_826_slow_quantiles | coverage 90% | 0.7361 | 0.6840 | 0.6896 | 0.8035 | 0.7493 | 0.8069 | 0.8069 | 0.7538 |
| lgbm_load_826_slow_quantiles_widened | coverage 90% | 0.9167 | 0.8826 | 0.8597 | 0.9090 | 0.8924 | 0.9125 | 0.9278 | 0.9001 |
| chronos2_84_quantiles | coverage 90% | 0.8535 | 0.8799 | 0.8667 | 0.8493 | 0.8597 | 0.8667 | 0.8826 | 0.8655 |
| chronos2_fcst_84_quantiles | coverage 90% | 0.8167 | 0.8625 | 0.8611 | 0.8549 | 0.9104 | 0.9208 | 0.9292 | 0.8794 |
| lgbm_load_826_slow_quantiles | mean pinball | 5.9865 | 6.5406 | 4.8508 | 3.7212 | 3.7210 | 4.9996 | 7.1718 |  |
| lgbm_load_826_slow_quantiles_widened | mean pinball | 5.8157 | 6.2770 | 4.6489 | 3.6898 | 3.6390 | 4.9497 | 7.0877 |  |
| chronos2_84_quantiles | mean pinball | 6.6543 | 5.5089 | 4.2477 | 3.7402 | 3.7768 | 5.0220 | 7.2991 |  |
| chronos2_fcst_84_quantiles | mean pinball | 5.0379 | 5.0114 | 3.6520 | 3.6454 | 2.9075 | 4.4469 | 6.1509 |  |

#### Experiment Q

Source: `docs/DECISIONS.md` entry 135, "Validation days, experiment Q", and `docs/MODEL_NOTES.md`, "Prediction intervals", section 3.

| Method | Measure | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow_quantiles | coverage 50% | 0.3387 | 0.3234 | 0.3061 | 0.3533 | 0.3241 | 0.3828 | 0.3566 | 0.3407 |
| lgbm_load_826_slow_quantiles_widened | coverage 50% | 0.5043 | 0.4778 | 0.4286 | 0.5297 | 0.5021 | 0.5286 | 0.5290 | 0.5000 |
| chronos2_84_quantiles | coverage 50% | 0.4267 | 0.4288 | 0.4344 | 0.3922 | 0.3707 | 0.3905 | 0.4179 | 0.4087 |
| chronos2_fcst_84_quantiles | coverage 50% | 0.4653 | 0.4821 | 0.4387 | 0.5318 | 0.5109 | 0.5427 | 0.5319 | 0.5005 |
| lgbm_load_826_slow_quantiles | coverage 90% | 0.7372 | 0.6845 | 0.6392 | 0.7913 | 0.7785 | 0.7599 | 0.7387 | 0.7328 |
| lgbm_load_826_slow_quantiles_widened | coverage 90% | 0.9302 | 0.8795 | 0.8620 | 0.9149 | 0.9151 | 0.8998 | 0.8986 | 0.9000 |
| chronos2_84_quantiles | coverage 90% | 0.8774 | 0.8896 | 0.8804 | 0.7845 | 0.7991 | 0.8431 | 0.8448 | 0.8456 |
| chronos2_fcst_84_quantiles | coverage 90% | 0.8806 | 0.9238 | 0.8583 | 0.8658 | 0.8939 | 0.9377 | 0.9288 | 0.8984 |
| lgbm_load_826_slow_quantiles | mean pinball | 6.3174 | 6.9902 | 5.4789 | 4.2227 | 4.1038 | 5.1431 | 8.0063 |  |
| lgbm_load_826_slow_quantiles_widened | mean pinball | 6.1567 | 6.6670 | 5.1790 | 4.1720 | 4.0255 | 5.0028 | 7.7676 |  |
| chronos2_84_quantiles | mean pinball | 6.9357 | 5.8667 | 4.5252 | 4.1495 | 4.3314 | 5.4833 | 7.9701 |  |
| chronos2_fcst_84_quantiles | mean pinball | 4.9404 | 5.2044 | 3.7264 | 3.9232 | 3.6163 | 4.8877 | 7.0993 |  |

#### What the numbers show

- LightGBM: both intervals are below the target in all seven zones on both experiments. The 50% interval holds 0.3500 to 0.4382 of the prices on H and 0.3061 to 0.3828 on Q. The 90% interval holds 0.6840 to 0.8069 on H and 0.6392 to 0.7913 on Q (`docs/DECISIONS.md` entry 91). Source: the two tables.
- The widened intervals: the Mean is 0.5001 and 0.9001 on H, and 0.5000 and 0.9000 on Q. This is in-sample. FR and ES are below both targets on both experiments, ES down to 0.4286 at 50% on Q. SE_1 is above both targets on both experiments, up to 0.5500 at 50% on H (`docs/DECISIONS.md` entry 131).
- `chronos2_84_quantiles`: both intervals are below the target in all seven zones on both experiments (`docs/DECISIONS.md` entry 130).
- `chronos2_fcst_84_quantiles`: the zones fall on both sides of the target. DE_LU and ES are below both targets on both experiments. SE_3 and SE_4 are above 0.90 on both experiments. On Q the Means, 0.5005 and 0.8984, come from zones below the target and zones above it (`docs/DECISIONS.md` entry 130).
- The mean pinball within a zone: `chronos2_fcst_84_quantiles` has the lowest of the four methods in all seven zones on both experiments. In SE_1 on H the gap is small: 3.6454 against 3.6898 for the widened intervals (`docs/DECISIONS.md` entry 135). `chronos2_fcst_84` was picked on its point forecasts of these same days, so its rows here are not independent of that pick (`docs/DECISIONS.md` entry 130, Limits).
- The crossing share: the mean over the zones is 0.2027 on H and 0.3027 on Q for LightGBM, because each level is fitted on its own (`docs/DECISIONS.md` entry 91). The levels of Chronos-2 come from one pipeline call, and their crossing share is at most 0.0007 in a zone. Why they so rarely cross was not checked. The widened rows have 0.0000 in every zone (`docs/MODEL_NOTES.md`, "Prediction intervals", section 3).
- No gap of a coverage or of a mean pinball has an interval, so these tables do not show that one method is better than another.

### 8.4 Test days

#### Experiment H

Source: `docs/DECISIONS.md` entry 135, "Test days, experiment H", and `docs/MODEL_NOTES.md`, "Prediction intervals", section 4.

| Method | Measure | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow_quantiles | coverage 50% | 0.3124 | 0.2999 | 0.2809 | 0.3901 | 0.3822 | 0.3211 | 0.3378 | 0.3321 |
| lgbm_load_826_slow_quantiles_widened | coverage 50% | 0.3785 | 0.3591 | 0.3596 | 0.4729 | 0.4882 | 0.3892 | 0.4123 | 0.4085 |
| chronos2_84_quantiles | coverage 50% | 0.3808 | 0.3975 | 0.4165 | 0.4739 | 0.4516 | 0.4206 | 0.4188 | 0.4228 |
| chronos2_fcst_84_quantiles | coverage 50% | 0.3896 | 0.4044 | 0.3915 | 0.5359 | 0.5410 | 0.4688 | 0.4780 | 0.4585 |
| lgbm_load_826_slow_quantiles | coverage 90% | 0.6835 | 0.6312 | 0.6145 | 0.7335 | 0.7228 | 0.6640 | 0.7062 | 0.6794 |
| lgbm_load_826_slow_quantiles_widened | coverage 90% | 0.8038 | 0.7742 | 0.7663 | 0.8626 | 0.8431 | 0.7922 | 0.8237 | 0.8094 |
| chronos2_84_quantiles | coverage 90% | 0.7996 | 0.7922 | 0.8394 | 0.8441 | 0.8561 | 0.8311 | 0.8297 | 0.8275 |
| chronos2_fcst_84_quantiles | coverage 90% | 0.8070 | 0.8130 | 0.8214 | 0.9102 | 0.9283 | 0.9102 | 0.9098 | 0.8714 |
| lgbm_load_826_slow_quantiles | mean pinball | 10.0638 | 11.2127 | 8.8046 | 5.4315 | 5.8949 | 10.6844 | 13.9668 |  |
| lgbm_load_826_slow_quantiles_widened | mean pinball | 9.6572 | 10.7310 | 8.4417 | 5.3152 | 5.7421 | 10.3242 | 13.5423 |  |
| chronos2_84_quantiles | mean pinball | 10.2486 | 10.1458 | 8.1459 | 5.6660 | 6.6027 | 9.5672 | 12.0044 |  |
| chronos2_fcst_84_quantiles | mean pinball | 6.4007 | 7.8802 | 5.9781 | 4.4934 | 4.8649 | 7.7412 | 9.7808 |  |

#### Experiment Q

Source: `docs/DECISIONS.md` entry 135, "Test days, experiment Q", and `docs/MODEL_NOTES.md`, "Prediction intervals", section 4.

| Method | Measure | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow_quantiles | coverage 50% | 0.2884 | 0.2668 | 0.2478 | 0.3686 | 0.3800 | 0.2997 | 0.3303 | 0.3117 |
| lgbm_load_826_slow_quantiles_widened | coverage 50% | 0.3823 | 0.3523 | 0.3473 | 0.5064 | 0.5139 | 0.3885 | 0.4242 | 0.4164 |
| chronos2_84_quantiles | coverage 50% | 0.4109 | 0.4004 | 0.4017 | 0.4239 | 0.4129 | 0.4459 | 0.4278 | 0.4176 |
| chronos2_fcst_84_quantiles | coverage 50% | 0.4624 | 0.4818 | 0.4275 | 0.5094 | 0.5606 | 0.5448 | 0.5612 | 0.5068 |
| lgbm_load_826_slow_quantiles | coverage 90% | 0.6763 | 0.6296 | 0.5833 | 0.7288 | 0.7197 | 0.6370 | 0.6724 | 0.6639 |
| lgbm_load_826_slow_quantiles_widened | coverage 90% | 0.8329 | 0.7945 | 0.7674 | 0.8726 | 0.8651 | 0.8047 | 0.8294 | 0.8238 |
| chronos2_84_quantiles | coverage 90% | 0.8169 | 0.8407 | 0.8471 | 0.8294 | 0.8349 | 0.8515 | 0.8441 | 0.8378 |
| chronos2_fcst_84_quantiles | coverage 90% | 0.8622 | 0.8876 | 0.8598 | 0.8992 | 0.9169 | 0.9168 | 0.9332 | 0.8965 |
| lgbm_load_826_slow_quantiles | mean pinball | 9.8453 | 11.1141 | 8.9928 | 5.4627 | 5.9400 | 10.4969 | 14.0778 |  |
| lgbm_load_826_slow_quantiles_widened | mean pinball | 9.3805 | 10.5199 | 8.5260 | 5.3402 | 5.7975 | 10.0430 | 13.5326 |  |
| chronos2_84_quantiles | mean pinball | 10.6327 | 10.2033 | 8.8959 | 6.2315 | 7.2513 | 9.9327 | 12.7265 |  |
| chronos2_fcst_84_quantiles | mean pinball | 6.5213 | 7.9448 | 6.3451 | 5.3362 | 5.8846 | 8.7838 | 10.8201 |  |

#### Tables that stand only in the files

- The width of the 50% and the 90% interval per zone, on both splits and both experiments: `docs/MODEL_NOTES.md`, "Prediction intervals", sections 3 and 4, and the columns `width_50` and `width_90` of `reports/results/quantile_core.csv`.
- The crossing share per zone: the same sections, and the column `crossing_share`.

#### What the numbers show

- LightGBM: both intervals are below the target in all seven zones on both experiments. ES is furthest below the target in all four cases: 0.2809 and 0.6145 on H, 0.2478 and 0.5833 on Q (`docs/DECISIONS.md` entry 135).
- The widened intervals: the 90% interval is below the target in all seven zones on both experiments. The 50% interval is below the target in all seven zones on H. On Q it is below the target in five zones and above it in SE_1 (0.5064) and SE_2 (0.5139) (`docs/DECISIONS.md` entry 135).
- The widening lifted the test coverage of LightGBM in every zone at both widths on both experiments. It lifted the pooled coverage, but not to the targets: 0.3321 to 0.4085 and 0.6794 to 0.8094 on H, 0.3117 to 0.4164 and 0.6639 to 0.8238 on Q (8.2). Why the test coverage stays below the targets was not measured (`docs/DECISIONS.md` entry 135).
- The cost of the widening: the widened intervals are wider than those of LightGBM in every zone, on both splits and both experiments. In the test rows each widened width is the LightGBM width plus twice the widening of its zone: the largest difference is 1.87e-14 EUR/MWh. Within each zone the mean pinball of the widened intervals is lower than that of LightGBM, in all seven zones on both experiments and on both splits. The 0.5 level is not moved, and its pinball loss is the same for both methods, so the change comes from the four other levels (`docs/DECISIONS.md` entry 135).
- `chronos2_84_quantiles`: both intervals are below the target in all seven zones on both experiments. The Mean is 0.4228 and 0.8275 on H, and 0.4176 and 0.8378 on Q (`docs/DECISIONS.md` entry 135).
- `chronos2_fcst_84_quantiles`: the zones fall on both sides of the target. DE_LU, FR and ES are below both targets on both experiments. On Q the Mean of the 50% interval, 0.5068, is above the target. A Mean near the target here comes from zones below it and zones above it (`docs/DECISIONS.md` entry 135).
- The covariates in the intervals, `chronos2_fcst_84` against `chronos2_84` with the same context of 84 days: the covariate method holds a larger share of the prices in all seven zones at both widths on Q, and in six zones at both widths on H. In ES on H it holds less: 0.3915 against 0.4165 at 50%, and 0.8214 against 0.8394 at 90%. Its intervals are narrower in DE_LU, FR and ES at both widths on both experiments. A larger share is not always nearer the target: in SE_1 on H at 50% it holds 0.5359 against 0.4739, which is 0.0359 above the target against 0.0261 below it. Its mean pinball is lower than that of `chronos2_84` in all seven zones on both experiments (`docs/DECISIONS.md` entry 135).
- The mean pinball within a zone: `chronos2_fcst_84_quantiles` has the lowest of the four methods in all seven zones on H and in six zones on Q. In SE_2 on Q the widened LightGBM intervals are lower: 5.7975 against 5.8846. In SE_1 on Q the two lie close: 5.3362 against 5.3402 (`docs/DECISIONS.md` entry 135).
- No gap of a coverage or of a mean pinball has an interval, so none gives an order of the methods (`docs/DECISIONS.md` entry 135).

Swedish zones: SE_1 and SE_2 give near-duplicate results, so the Mean counts the north of Sweden about twice. For example, SE_1 and SE_2 are the two zones where the widened 50% interval of test Q is above the target. The solar covariate of `chronos2_fcst_84` is empty in SE_1 to SE_4, and SE_4 has no usable solar forecast (`docs/DECISIONS.md` entries 48 and 135).

### 8.5 Limits

From `docs/MODEL_NOTES.md`, "Prediction intervals", section 8, and `docs/DECISIONS.md` entries 130, 131 and 135:

- The 60 validation days are one summer. The test days are in the autumn, when the naive forecast was much worse (`docs/DECISIONS.md` entries 67 and 133). Whether this is why the widened coverage stays below the targets was not measured.
- The validation coverage of the widened intervals is in-sample. q was chosen on these very days and pooled over the zones, so the coverage is close to the target by construction. Only the test days check the method.
- One widening per experiment and interval serves seven zones. So a zone can be off the target while the pool is on it. On the test days the pool is below both targets as well.
- The widening of a zone is one amount in EUR/MWh for every market time unit, at every hour.
- `chronos2_fcst_84` was picked on its point forecasts of the validation days, so its validation interval rows are not independent of that pick.
- The Chronos-2 quantiles are those of the model. They were not calibrated or widened.
- No bootstrap was run on the interval scores, so no gap here has an interval, on either split.
- The width and the pinball loss are in EUR/MWh, so zones are not compared on them.
- The median check runs before the sort. So in the few market time units that sorting changed, the saved 0.5 level can differ from the point forecast. How many of them had their 0.5 level moved by the sort was not counted.
- ES has no wind and no solar forecast on 7 of the 90 test days, 2026-11-06 to 2026-11-12. LightGBM reads these forecasts, so its intervals and the widened ones do too, and so does `chronos2_fcst_84`. Their interval scores on those 7 days were not looked at alone. The error of the clock-change day 2026-10-25 was not looked at alone either.
- LightGBM and `chronos2_fcst_84` read the day-ahead wind and solar forecasts. ENTSO-E defines them as the last one submitted before 18:00 on D-1, after the 12:00 gate closure (`docs/PROJECT_CONTEXT.md` §5). The files carry no publication time and no version history, and they were downloaded after the test days. So a value sent after the origin cannot be told apart from the value known at the origin (`docs/DECISIONS.md` entry 133, Limits). The intervals of three methods rest on these values: the LightGBM quantiles, the widened intervals and `chronos2_fcst_84_quantiles`.
- The comparison file, the significance test and the slices do not hold the interval methods (`docs/DECISIONS.md` entry 132, Limits).
- SE_1 and SE_2 are near-duplicates (`docs/DECISIONS.md` entry 48), so the Mean counts the north of Sweden about twice. The solar covariate of `chronos2_fcst_84` is empty in SE_1 to SE_4.
- Everything ran on the CPU. Why the run times differ was not measured (`docs/MODEL_NOTES.md`, "Prediction intervals", section 7).

## 9. Results for RQ3

Sources of this part: `docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", sections 1 to 11. `reports/results/finetune_core.csv`, the two training rows. `reports/results/comparison_core.md`, the tables and "## Cost". `reports/results/significance_core_validation.md` and `significance_core_test.md`. `reports/results/slices_core_validation.md` and `slices_core_test.md`. `docs/DECISIONS.md` entries 48, 123, 137 to 139 and 142 to 145. The rows of every relative MAE are in `reports/results/backtest_core.csv`. The run logs of the day are committed in `reports/m3/runs_2026-12-20/`, copied byte for byte (`docs/DECISIONS.md` entry 147). `docs/MODEL_NOTES.md` copies their lines and names each log. The ledger of the day is not committed.

RQ3 asks if fine-tuning a foundation model on local data helps, and at what time and compute cost (`docs/PROJECT_CONTEXT.md` §1). This part answers it with one pair. The two settings differ only in the LoRA adapter.

- `chronos2_ft_84`: Chronos-2 with a LoRA adapter per experiment, fitted on the train prices of the seven zones.
- `chronos2_84`: the same Chronos-2 zero-shot, with no fit.

The validation days are 2026-06-23 to 2026-08-21, 60 days. The test days are 2026-08-22 to 2026-11-19, 90 days. `chronos2_ft_84` was scored on the test days once, on 2026-12-20, after its validation rows were committed, as the owner decided (`docs/DECISIONS.md` entries 137, D15, and 144). The test numbers must not steer any later choice.

### 9.1 Method

- One setting, no candidates. The owner fixed it before any fit: price only like `chronos2_84`, a context of 84 days, LoRA rank 8, alpha 16, a learning rate of 1e-5 and the library's other trainer settings. 200 steps of H at batch 256 and 200 steps of Q at batch 32. Trained once on the train days of all 7 core zones together, with its own weights for H and for Q (`docs/DECISIONS.md` entry 137, D13 and D14). The config entry was committed in `36f4ed3` before any fit (`docs/DECISIONS.md` entry 138).
- The weights are those of `chronos2_84`: `amazon/chronos-2` at the commit `29ec3766d36d6f73f0696f85560a422f50e8498c`. The wrapper loads them at this commit, attaches the adapter and merges it (`docs/DECISIONS.md` entry 138). The forecast is that of `chronos2_84`: the last 84 days of prices before the price cut as the context, and the 0.5 quantile as the point forecast.
- The fit reads train days only, to 2026-06-22. A guard ends a fit whose series reach 2026-06-23 (`docs/DECISIONS.md` entry 139). Each adapter was fitted once and never again.
- The two adapters are committed under `data/finetuned/chronos2_ft_84/H/finetuned-ckpt` and `.../Q/finetuned-ckpt`, by the owner's decision of 2026-12-21. The sha256 of `adapter_model.safetensors` is `798da23c184c133111d1899d6d41095f4e4d3a897f1c6e026a527ff534fde175` for H and `b1d6dd5a043d7924740fd2b9c8d12926a8b01c1d0d4b195a6b0323dc070de269` for Q. The sha256 of the two `adapter_config.json` and the test that pins all four are in `docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", section 1 (`docs/DECISIONS.md` entry 147).
- The setting was not chosen on the validation days. Its validation result is set against `chronos2_84` for RQ3 and picks nothing (`docs/DECISIONS.md` entry 137, D14).
- How firm a gap is: `python -m epf.evaluation.firmness` drew 2000 resamples of whole validation days with seed 42, on validation H only. No bootstrap was run on validation Q or on the test days (`docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", section 4).
- The significance test and the error slices are those of part 6, now with eight models (part 6, first paragraphs).

### 9.2 Training cost

Source: `reports/results/finetune_core.csv`. The trial row comes from `docs/DECISIONS.md` entry 123.

| Fit | Steps | Batch | Training seconds | Seconds per step | Peak memory (MB) | Train loss | Trainable of total parameters |
|---|---|---|---|---|---|---|---|
| H | 200 | 256 | 25774.38 | 128.87 | 47298 | 3.0665 | 1206912 of 120684576 |
| Q | 200 | 32 | 10342.70 | 51.71 | 32080 | 4.6686 | 1206912 of 120684576 |
| Trial H, 10 timed steps | 10 | 256 | not a fit | 121.66 | 46762 | not compared | 1206912 of 120684576 |
| Trial Q, 5 timed steps | 5 | 32 | not a fit | 52.69 | 32080 | not compared | 1206912 of 120684576 |

- The training seconds are the time around the fit, with the copy of the model and the save of the adapter. The seconds per step are the training seconds divided by the steps (`docs/DECISIONS.md` entry 139). The trial's step leaves out the copy and the save (`docs/DECISIONS.md` entry 123, Limits).
- The progress bars ended at 7:09:30 on H and at 2:52:21 on Q. The log of H ran from 2026-12-20T08:17:04Z to 15:26:50Z, and that of Q from 15:27:01Z to 18:19:36Z (`docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", section 2).
- The owner put the two fits at "about 9.7 hours, plus loading and saving" (`docs/DECISIONS.md` entry 137, D13). From the start of H to the end of Q is 10 hours 2 minutes 32 seconds, computed as the difference of the two log times.
- The trainer logged the loss at steps 100 and 200: 3.095 and 3.038 on H, 4.702 and 4.635 on Q. No validation loss was computed (`docs/MODEL_NOTES.md`, the same section 2).
- Hardware of both rows: AMD64 Family 26 Model 36 Stepping 0, AuthenticAMD | 12 cores, 24 threads | 55.6 GB RAM | Windows 11. Everything ran on the CPU of the laptop. Seed 42.
- During the H fit 13 pytest runs overlapped it, 5 of them full suites, and the subagents of three tasks of the day ran. No pytest run overlapped the Q fit (`docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", section 2, from `reports/m3/runs_2026-12-20/pytest_overlap.log` and the ledger of the day, which is not committed).

### 9.3 Relative MAE of the pair

The rows are sorted by the mean, the lowest first. They are the rows of six models in `reports/results/comparison_core.md`, "## Relative MAE". `python -m epf.evaluation.tables` printed the same rows on 2026-12-20 (`docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", sections 3 and 5).

#### Validation days, experiment H

Source: `reports/results/comparison_core.md`, "Relative MAE, experiment H, validation days, core zones".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.4353 | 0.4654 | 0.4775 | 0.6022 | 0.4688 | 0.4707 | 0.4022 | 0.4746 |
| lgbm_load_826_slow | 0.4909 | 0.5548 | 0.5707 | 0.6235 | 0.5122 | 0.4890 | 0.4797 | 0.5316 |
| chronos2_ft_84 | 0.5841 | 0.5028 | 0.5427 | 0.6209 | 0.5873 | 0.5332 | 0.4987 | 0.5528 |
| chronos2_84 | 0.5874 | 0.5071 | 0.5463 | 0.6217 | 0.5893 | 0.5335 | 0.5006 | 0.5551 |
| mstl_182 | 0.7106 | 0.6521 | 0.7165 | 0.7317 | 0.6666 | 0.6596 | 0.6837 | 0.6887 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

#### Validation days, experiment Q

Source: the same file, "Relative MAE, experiment Q, validation days, core zones".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.4264 | 0.4656 | 0.4741 | 0.5987 | 0.5388 | 0.4861 | 0.4484 | 0.4912 |
| lgbm_load_826_slow | 0.5304 | 0.5784 | 0.6227 | 0.6911 | 0.6059 | 0.5040 | 0.5152 | 0.5782 |
| chronos2_ft_84 | 0.6053 | 0.5265 | 0.5792 | 0.6423 | 0.6398 | 0.5527 | 0.5116 | 0.5796 |
| chronos2_84 | 0.6147 | 0.5272 | 0.5860 | 0.6436 | 0.6478 | 0.5550 | 0.5115 | 0.5837 |
| mstl_182 | 0.6611 | 0.6528 | 0.7160 | 0.7267 | 0.6682 | 0.6617 | 0.6955 | 0.6831 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

#### Test days, experiment H

Source: the same file, "Relative MAE, experiment H, test days, core zones".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.2853 | 0.3787 | 0.4078 | 0.4367 | 0.4094 | 0.4292 | 0.3800 | 0.3896 |
| lgbm_load_826_slow | 0.4048 | 0.4854 | 0.5155 | 0.4752 | 0.4296 | 0.5061 | 0.4846 | 0.4716 |
| chronos2_ft_84 | 0.4549 | 0.4763 | 0.5423 | 0.5394 | 0.5454 | 0.5187 | 0.4550 | 0.5046 |
| chronos2_84 | 0.4568 | 0.4773 | 0.5446 | 0.5426 | 0.5496 | 0.5242 | 0.4608 | 0.5080 |
| mstl_182 | 0.4831 | 0.5151 | 0.6137 | 0.6439 | 0.6486 | 0.5499 | 0.5116 | 0.5666 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

#### Test days, experiment Q

Source: the same file, "Relative MAE, experiment Q, test days, core zones".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.2862 | 0.3836 | 0.4308 | 0.5097 | 0.4830 | 0.4703 | 0.4104 | 0.4248 |
| lgbm_load_826_slow | 0.4028 | 0.4789 | 0.5245 | 0.4936 | 0.4440 | 0.5030 | 0.5079 | 0.4792 |
| chronos2_ft_84 | 0.4623 | 0.4895 | 0.5810 | 0.5887 | 0.5878 | 0.5343 | 0.4858 | 0.5328 |
| chronos2_84 | 0.4718 | 0.4914 | 0.5889 | 0.5945 | 0.5946 | 0.5344 | 0.4920 | 0.5382 |
| mstl_182 | 0.4901 | 0.5182 | 0.6181 | 0.6496 | 0.6466 | 0.5512 | 0.5101 | 0.5691 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

#### The gaps of the pair

A gap is the relative MAE of `chronos2_84` minus that of `chronos2_ft_84`. A positive gap means that the fine-tune lowers the error. Each cell is computed from the two rows of the four tables above. The bootstrap is that of `docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", section 4, block 4.

| Run | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean | Bootstrap mean (95% interval) |
|---|---|---|---|---|---|---|---|---|---|
| Validation H | 0.0033 | 0.0043 | 0.0036 | 0.0008 | 0.0020 | 0.0003 | 0.0019 | 0.0023 | +0.0023 (-0.0005 to +0.0051) |
| Validation Q | 0.0094 | 0.0007 | 0.0068 | 0.0013 | 0.0080 | 0.0023 | -0.0001 | 0.0041 | none |
| Test H | 0.0019 | 0.0010 | 0.0023 | 0.0032 | 0.0042 | 0.0055 | 0.0058 | 0.0034 | none |
| Test Q | 0.0095 | 0.0019 | 0.0079 | 0.0058 | 0.0068 | 0.0001 | 0.0062 | 0.0054 | none |

#### Cost of the forecasts

Source: `reports/results/comparison_core.md`, "## Cost". The seconds are the day loops of the seven zones added up (part 5, "Cost"). The training cost of 9.2 is not in this table.

| Model | H validation, s | Q validation, s | H test, s | Q test, s | Peak memory, MB |
|---|---|---|---|---|---|
| chronos2_84 | 58.7 | 157.6 | 82.4 | 224.3 | 1064 |
| chronos2_ft_84 | 51.2 | 139.3 | 74.8 | 207.4 | 1516 |

The validation command of `chronos2_ft_84` took 197 seconds from start to end for H and Q, and the test command 290 seconds, computed from the first and the last line of each log (`docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", section 10).

### 9.4 Significance test of the pair

Source: `reports/results/significance_core_validation.md` and `significance_core_test.md`, the row "chronos2_84 vs chronos2_ft_84" of the tables "### p-value", "### Statistic" and "Zones with a p-value below 0.05". The method is that of 6.2. In this pair a positive statistic means that `chronos2_84` has the higher loss, so the fine-tuned setting is better.

| Run | Row | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|---|
| Validation H | p-value | 0.0889 | 0.0678 | 0.1810 | 0.8289 | 0.6697 | 0.9003 | 0.6069 |
| Validation H | statistic | 1.7010 | 1.8260 | 1.3376 | 0.2161 | 0.4266 | 0.1253 | 0.5145 |
| Validation Q | p-value | 0.2033 | 0.8503 | 0.0906 | 0.8112 | 0.0272 | 0.6177 | 0.9786 |
| Validation Q | statistic | 1.2721 | 0.1887 | 1.6922 | 0.2389 | 2.2086 | 0.4992 | -0.0268 |
| Test H | p-value | 0.1828 | 0.4623 | 0.1592 | 0.1777 | 0.0610 | 0.0049 | 0.0016 |
| Test H | statistic | 1.3321 | 0.7351 | 1.4077 | 1.3478 | 1.8732 | 2.8164 | 3.1523 |
| Test Q | p-value | 0.0162 | 0.5961 | 0.1882 | 0.1492 | 0.1425 | 0.9797 | 0.0228 |
| Test Q | statistic | 2.4047 | 0.5301 | 1.3160 | 1.4422 | 1.4667 | 0.0254 | 2.2760 |

Zones with a p-value below 0.05. Source: the same row of the four tables "Zones with a p-value below 0.05".

| Run | chronos2_84 better | chronos2_ft_84 better | Not significant |
|---|---|---|---|
| Validation H | 0 | 0 | 7 |
| Validation Q | 0 | 1 | 6 |
| Test H | 0 | 2 | 5 |
| Test Q | 0 | 2 | 5 |

The lag-1 autocorrelation of d lies inside the band of the files in 27 of the 28 tests of this pair. The one outside is SE_4 on test Q, -0.2547 against plus or minus 0.207. Source: the tables "### Lag-1 autocorrelation of d" of the two files.

### 9.5 Error slices

Source: `reports/results/slices_core_validation.md` and `slices_core_test.md`, the Mean column of the tables "### Relative MAE, all", "spike", "negative", "weekend" and "holiday". The rules are those of 6.3. An empty cell is an empty Mean of the file.

| Slice | Model | Validation H | Validation Q | Test H | Test Q |
|---|---|---|---|---|---|
| all | chronos2_ft_84 | 0.5528 | 0.5796 | 0.5046 | 0.5328 |
| all | chronos2_84 | 0.5551 | 0.5837 | 0.5080 | 0.5382 |
| spike | chronos2_ft_84 |  | 0.7930 |  |  |
| spike | chronos2_84 |  | 0.7763 |  |  |
| negative | chronos2_ft_84 | 2.5952 | 1.7554 | 0.4527 | 0.4866 |
| negative | chronos2_84 | 2.4625 | 1.8310 | 0.4348 | 0.4953 |
| weekend | chronos2_ft_84 | 0.5631 | 0.5790 | 0.4504 | 0.4570 |
| weekend | chronos2_84 | 0.5613 | 0.5954 | 0.4554 | 0.4602 |
| holiday | chronos2_ft_84 |  |  | 0.6667 | 0.3849 |
| holiday | chronos2_84 |  |  | 0.6592 | 0.4276 |

The per-zone values, the units per slice and the tables by hour of the day stand in the two files.

### 9.6 What the numbers show

- RQ3, the accuracy: the fine-tuned setting has a lower mean than `chronos2_84` on all four runs, by 0.0023 on validation H, 0.0041 on validation Q, 0.0034 on test H and 0.0054 on test Q. It is lower in all seven zones on validation H, test H and test Q. On validation Q it is lower in six zones and 0.0001 higher in SE_4. Source: the gap table.
- The gap is small and not settled on the validation days. The bootstrap interval of validation H, -0.0005 to +0.0051, holds zero, and the fine-tuned setting is better in 95.4% of the resamples (`docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", section 4).
- The Diebold-Mariano test finds the gap significant at 0.05 in no zone on validation H, in SE_2 on validation Q, in SE_3 and SE_4 on test H, and in DE_LU and SE_4 on test Q. Every significant zone favours the fine-tuned setting, and `chronos2_84` is better in no zone. No p-value is corrected for the 392 tests of a file. Source: 9.4.
- The firmness command shows the same small gap in both halves of the validation days, 0.5695 against 0.5728 and 0.5434 against 0.5446, and without SE_2, 0.5471 against 0.5494. By hour of the day the fine-tuned setting is lower in 17 of the 24 hours, and by week in 6 of the 9 weeks, counted from blocks 6a and 6c (`docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", section 4).
- The gain of the slice all does not hold on every slice. The fine-tuned setting is higher on the negative prices of validation H and test H, on the spikes of validation Q, on the weekends of validation H and on the holidays of test H. Source: 9.5.
- Against the other models: the fine-tuned setting stands third in all four tables, after `chronos2_fcst_84` and `lgbm_load_826_slow`. On validation H `lgbm_load_826_slow` is -0.0216 (95% interval -0.0527 to +0.0069) against it, an interval that holds zero, and `chronos2_fcst_84` is -0.0786 (-0.1011 to -0.0583) (`docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", section 4). So on validation H the covariates of part 7 lower the error of Chronos-2 more than the fine-tune does. On the test days the mean of `chronos2_fcst_84` is lower too, with no interval. Source: the four tables.
- RQ3, the cost: the two fits took 25774.38 and 10342.70 seconds of training on the CPU, with peaks of 47298 and 32080 MB (9.2). On H the seconds per step were 7.21 higher than in the trial, and on Q 0.98 lower, computed from 9.2. The two are measured differently: the fit's seconds per step hold the copy of the model and the save of the adapter, and the trial's do not (9.2). The forecasts of the fitted model had day loops of 51.2, 139.3, 74.8 and 207.4 seconds, against 58.7, 157.6, 82.4 and 224.3 for `chronos2_84`, and a peak of 1516 MB against 1064 MB. Source: the cost table.
- The lower test means. Every mean of the four tables but that of `naive`, which is 1.0000 on both splits, is lower on the test days than on the validation days. The fine-tuned setting fell by 0.0482 on H and by 0.0468 on Q, and `chronos2_84` by 0.0471 and 0.0455, computed from the tables. For the four models of RQ1, part 6.1 gives the reason: the price of 7 days before was a much worse forecast in the autumn. The MAE of the fine-tuned setting in EUR/MWh rose in every zone on both experiments, for example from 20.43 to 31.35 in DE_LU on H (`docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", sections 3 and 5). So it did not become more accurate in EUR/MWh.

### 9.7 The leakage rule

The owner's rule for the test-day run: "If its mean relative MAE on the test days of H is below 0.42, stop for a leakage search before anything else" (`docs/DECISIONS.md` entry 137, D15).

- The mean on test H is 0.5046, so the rule did not stop the run, and no search for leakage was made. The mean on test Q is 0.5328. The lowest relative MAE of a row is 0.4549, DE_LU on test H (`reports/results/comparison_core.md`, `docs/DECISIONS.md` entry 144).
- The fit reads train prices to 2026-06-22 only, through a guard that a red run of the tests checked (`docs/DECISIONS.md` entry 139). The forecasts read the price history only, through the price cut, as `chronos2_84` does (`docs/DECISIONS.md` entry 138).

### 9.8 Limits

- 200 steps per experiment, a fifth of the 1000 steps of the trial's projection (`docs/DECISIONS.md` entries 123 and 137, Limits). More steps were not tried.
- One fit per experiment, with one seed, 42. No other seed, rank, learning rate or step count was tried, by the owner's decision of one setting (`docs/DECISIONS.md` entry 137, D14).
- With one series per group the q and k weights of the group attention of Chronos-2 get no gradient, so LoRA leaves them as they are (`docs/DECISIONS.md` entry 139).
- The CPU ran other work during the H fit: 13 pytest runs and the subagents of three tasks. Their share of the time was not measured. No pytest ran during the Q fit (9.2).
- The seconds per step of a fit hold the copy of the model and the save of the adapter, and those of the trial do not, so the comparison with the trial is rough (9.2).
- The Hardware line of `comparison_core.md` names two RAM totals, 55.6 GB and 59.6 GB, because rows of different days name different totals. It is one machine. Why the total differs was not checked (`docs/DECISIONS.md` entry 123, Limits, `docs/PROJECT_CONTEXT.md` §11).
- The 60 validation days, 2026-06-23 to 2026-08-21, are one summer. The bootstrap ran on validation H only, and it treats the days as independent, so its interval is likely too narrow. The test gaps have no interval.
- SE_1 and SE_2 give near-duplicate results. They are two zones, but not two independent pieces of evidence, and the mean counts the north of Sweden about twice (`docs/DECISIONS.md` entry 48).
- ES has no wind and no solar forecast on 7 of the 90 test days, 2026-11-06 to 2026-11-12. The fine-tuned setting reads prices only, so these days do not touch it (`reports/results/comparison_core.md`, "## Notes").
- The adapters were fitted on train days that end on 2026-06-22 and were never fitted again. The train loss is measured on train windows, and no validation loss was computed.
- No interval rows were made for the fine-tuned setting. `reports/results/quantile_core.csv` holds no row of it (`docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", section 11).
- The error of the clock-change day 2026-10-25 was not looked at alone.

## 10. System

Sources of this part: the code at commit `03b2af2`, the last code commit of 2026-12-21 before the documents of the day: `src/epf/live/update.py`, `window.py`, `tables.py` and `fill.py`, `src/epf/dashboard/app.py`, `loaders.py`, `charts.py` and `cheapest.py`, `config/config.yaml` (`paths.live`, `live` and `dashboard`), `.streamlit/config.toml`, `src/epf/architecture.py` and `docs/architecture.md`. `docs/DECISIONS.md` entries 149 to 162. `reports/results/comparison_core.md` and part 8.4 of this file, for the numbers of the model. The numbers of the three live runs come from the printed log of each run and from the `status.csv` files under `data/live/forecasts/`. The logs and these files are not in git. `docs/DECISIONS.md` entry 158 is their record in the repo. The changes to the page of 2026-12-22, in the commits `9e7ff8f` to `027f059`, are described from that code, `src/epf/dashboard/zones.py` and the zone entries of `config/config.yaml` included, and from `docs/DECISIONS.md` entry 166. The changes to the page of 2026-12-23, in the code commits `a1e1ea8` to `5346b72` and `13da570`, are described from that code, `src/epf/dashboard/words.py` and `status.py` and the key `dashboard.model_names` included, and from `docs/DECISIONS.md` entry 169.

The system of the locked scope is a forecasting pipeline with a dashboard (`docs/PROJECT_CONTEXT.md` §1). Two pieces of it were built on 2026-12-21. The daily update job forecasts the next delivery day from live data. The dashboard shows forecasts on a page. Both take the zones from the config and treat all seven alike.

Neither piece is part of the comparison of parts 6 to 9. A live forecast is not scored, and it adds no results row. The owner froze the numbers on 2026-12-21: no backtest, fit or scoring command runs again from that day (`docs/DECISIONS.md` entry 149, answer 16, D21).

Many details of this part are the builder's calls. They stand in `docs/DECISIONS.md` entries 151 to 162 as proposed and wait for the owner's decision. Where a rule below is the owner's pick, the sentence names the answer.

### 10.1 What the system does

The update job is one command, `python -m epf.live.update`, and it takes no argument. It works in these steps.

- It takes delivery day D as tomorrow by the clock of the market time zone, Europe/Berlin (owner, `docs/DECISIONS.md` entry 149, answer 4).
- For every zone of the config it asks ENTSO-E for a window of days before D: the prices before D, and the load forecast and the wind and solar forecast through the end of D. The window is as long as the context of the model, 84 days (`config/config.yaml`, `context_days` of the entry `chronos2_fcst_84`).
- Each run downloads the whole window again (owner, entry 149, answer 7). Every zone is downloaded before the first forecast is made.
- From the downloads it builds the hourly table and the 15-minute table of each zone in memory. It uses the cleaning and the resolution functions of the snapshot build, so a live table has the column names of a processed table (`docs/DECISIONS.md` entry 154).
- The model gives its quantile forecasts of D on both tables (owner, entry 149, answer 8), at the five levels 0.05, 0.25, 0.5, 0.75 and 0.95 (`config/config.yaml`, `backtest.quantile_levels`). So a full run makes 14 forecasts, 7 zones times 2 tables.

What the job writes, all under `data/live/` (`docs/DECISIONS.md` entry 157):

- `raw/{dataset}/{zone}.parquet`: the downloads of the run, for the prices, the load forecast and the wind and solar forecast.
- `forecasts/{model}/{H|Q}/{D}/{zone}.parquet`: the quantile forecast of one zone on one table, sorted in every row, in EUR/MWh on a UTC index.
- `forecasts/{model}/{H|Q}/{D}/status.csv`: one file per table with one row per zone. A row says whether the forecast was made and, if not, why. It holds the start and the length of the price context, the number of filled prices that the model read and their days (10.4), the count of the market time units of D without a value per forecast input (10.5), the time of the run in UTC, and whether the run started at or after the gate closure hour.

How a run ends:

- The exit code is 0 when every zone has a forecast on both tables. Else it is 1, and the last line counts the forecasts that were not made (owner, `docs/DECISIONS.md` entry 150, answer 26).
- A zone whose downloads cannot be cleaned gets no forecast. Its status row gives the reason, and the other zones are still forecast (owner, entry 150, answer 23).
- A failed request to ENTSO-E stops the whole job with one line, before any forecast. The line holds the class name of the error and the HTTP status, and no token and no request URL (`docs/DECISIONS.md` entry 157).
- A second run for the same D replaces the downloads, `status.csv` and every forecast file that it makes. The job deletes no file: a forecast file of a zone that gets no forecast in the second run is kept, and its status row says not made (owner, entry 150, answer 25).

The job is started by hand (owner, entry 149, answer 14). No scheduler task exists for it.

The dashboard is a Streamlit page, started by hand with `python -m streamlit run src/epf/dashboard/app.py`. It shows the price forecast of one zone for one delivery day, with its ranges and its cheapest hours. It only reads saved files. It downloads nothing, runs no model, scores nothing and writes no file. It never starts the update job. Since 2026-12-22 the browser fetches the tiles of its zone map from CARTO, outside the laptop. 10.7 describes it.

#### The model of the live forecast

The live forecast is made by `chronos2_fcst_84` (`config/config.yaml`, `live.model`). This is the frozen Chronos-2 setting with covariates of part 7: a context of 84 days, with the calendar and the load, wind and solar forecast beside the prices. A test pins `live.model` to `backtest.chronos2_cov_model`, so the job cannot run a model that was not scored (`tests/test_config.py`, `test_project_config_gives_the_live_job_the_frozen_chronos2_setting_with_covariates`). Nothing is estimated for it: the model loads its pretrained weights, on the live path as in the backtest.

The owner picked this model (`docs/DECISIONS.md` entry 149, answer 5). The builder had recommended `chronos2_84`, which reads the prices only and so needs one download per zone. Before the pick the owner asked whether `chronos2_fcst_84` would be slow to build, and whether its results suffer because Sweden has no solar forecast (entry 149, answer 2). The builder answered with the test-day rows of experiment H:

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.2853 | 0.3787 | 0.4078 | 0.4367 | 0.4094 | 0.4292 | 0.3800 | 0.3896 |
| chronos2_84 | 0.4568 | 0.4773 | 0.5446 | 0.5426 | 0.5496 | 0.5242 | 0.4608 | 0.5080 |

Source: `reports/results/comparison_core.md`, "Relative MAE, experiment H, test days, core zones". The builder's answer named the values of SE_1 to SE_4 of both rows (`docs/DECISIONS.md` entry 149).

- In the backtest the model already ran with an empty solar forecast in SE_1 to SE_4, because these zones have no solar forecast column (part 2, "The Swedish solar forecast is dropped"). Its relative MAE is lower than that of `chronos2_84` in each of the seven zones of the table.
- It is not slow to run. Its day loops of the 90 test days of experiment H took 318.3 seconds for the seven zones together, against 82.4 seconds for `chronos2_84` (`reports/results/comparison_core.md`, "## Cost"). The live job forecasts one day.
- It is more to build: two more downloads per zone, and a rule for an input of D that ENTSO-E has not published yet (10.5).
- This pick chose one frozen setting for the live path, after its test-day numbers were known. It changed no setting, and the live path gives no result of the comparison.

### 10.2 Live data is kept apart from the frozen snapshot

The experiments of parts 6 to 9 run on a frozen snapshot that ends on 2026-11-19 (part 2). The update job must never change it. These points keep the two apart.

- One folder. The config has one key for the live files, `paths.live: data/live`. The folder lies under `data/`, which git ignores. Its two subfolders, `raw` and `forecasts`, and the name `status.csv` are constants of `src/epf/live/tables.py`. The owner picked `data/live/` (`docs/DECISIONS.md` entry 149, answer 7).
- Two config sections. `live` holds the model, `min_context_days: 14` and `gate_closure_hour: 12`. `dashboard` holds `default_hours: 24` and `max_hours: 24`, 4 and 12 before 2026-12-22 (`docs/DECISIONS.md` entry 166), the splits of the saved days, the models with saved ranges and, since 2026-12-23, the plain name of each model (`config/config.yaml`). `live` holds no context length and no lag of its own: the job reads the 84 days from the model entry and the 7 days of the fill from `models.naive.lag_days`. So each number stands in the config once (`docs/DECISIONS.md` entry 152).
- A test on the config. `paths.live` is none of the folders `raw`, `processed`, `forecasts`, `features`, `finetune_trial` and `finetuned`, it lies inside none of them, and none of them lies inside it (`tests/test_config.py`, `test_project_config_keeps_the_live_files_outside_every_frozen_folder`).
- No cache of the snapshot. The job calls the fetch functions of the snapshot downloads directly, and not through their cache. So it reads and writes no cache manifest and does not touch `data/raw/` (`docs/DECISIONS.md` entry 153).
- No command of the live path writes a frozen folder. The job writes under `paths.live` only and adds no results row (`tests/test_live_update.py`, `test_run_appends_no_results_row_and_writes_no_frozen_folder`). The page and its loaders write no file (`tests/test_dashboard_app.py`, `test_the_page_writes_no_file`, and `tests/test_dashboard_loaders.py`, `test_no_loader_writes_a_file`).
- A hash check around each real run. The sha256 of every file under `data/raw`, `data/processed`, `data/forecasts`, `data/finetuned` and `reports/results` was listed before and after each of the three live runs of 2026-12-21, 906 files each time. The lists are equal: the list after run 3 equals the list after run 2 and the list before run 1. No frozen file changed. After run 1 and after run 3 `git status` showed no tracked file changed by the run. The lists are not in git (`docs/DECISIONS.md` entry 158).

The window of a live run is a new download of its own. The window of the runs of 2026-12-21 starts on 2026-09-29 (10.8), so it holds days of the test period, 2026-08-22 to 2026-11-19, once more. Nothing is fitted or tuned on the live path.

### 10.3 The leakage rule on the live path

The rule is that of part 3, and the same function applies it. Every model input comes from `day_inputs` of `src/epf/evaluation/cutoff.py`, as in the backtest (`docs/DECISIONS.md` entry 153).

What the model reads for delivery day D:

- The prices before 00:00 market time on D. Of these it reads the newest 84 days at most, counted as 84 times 24 hours or 84 times 96 quarter-hours.
- The load forecast and the wind and solar forecast before 00:00 on D+1, as ENTSO-E holds them when the job runs.
- The calendar of D and the holiday dates of the country of the zone.

What it does not read:

- No actual load. The job asks ENTSO-E for none, and a live table has no such column (`tests/test_live_tables.py`, `test_download_zone_asks_prices_up_to_d_and_forecasts_through_d_and_no_actual_load`, and `tests/test_live_update.py`, `test_the_inputs_have_no_delayed_column_and_no_weather`).
- No weather. `chronos2_fcst_84` has no weather group, and the job hands over no weather table.
- No price of D. The price of D is what the job forecasts.

The price of D needs care, because the download can return it. `entsoe-py` 1.0.0 asks ENTSO-E for one day more on each side of a price request. So an answer of ENTSO-E can hold prices of D. They are cut in four places:

- `entsoe-py` cuts the answer to the asked period, the end included.
- `fetch_prices` drops the end itself. So no price at or after 00:00 on D is returned or saved in a raw file.
- `live_table` cleans the prices for the window up to 00:00 on D again. The rows of D in a table have an empty price.
- `day_inputs` keeps the prices before 00:00 on D.

The fill of 10.4 changes no price at or after 00:00 on D.

One real run was made after the gate closure hour, at a time of day when the day-ahead prices of D are normally published already. Run 3 of 2026-12-21 started at 14:33:58 in market time (10.8). In every raw price file of that run the last price stands at 23:45 market time on 2026-12-21, the last quarter-hour of D-1. So no price of D was saved. Whether ENTSO-E held prices of D at that time was not checked by a request, so this run alone does not show the cut at work. The tests below do, with a fake answer that holds prices of D.

The origin of part 3 is D-1 before the gate closure at 12:00. A run in the morning stands at that origin. A run that starts at or after 12:00 market time prints one line that says so, its status rows hold `after_gate_closure` as True, and the dashboard says so. The job refuses no run because of its hour: the cuts above hold at every hour.

The tests that pin the rule use a fake client and a stub in place of the model, with no network and no file under `data/`:

- `tests/test_live_tables.py`: `test_entsoe_py_asks_for_one_day_more_on_each_side_and_the_module_text_says_so` reads the installed source of `entsoe-py`. `test_a_price_of_d_in_the_answer_is_not_saved_and_not_returned` and `test_a_price_of_d_in_the_raw_frame_does_not_reach_the_table` pin the cuts of the download and of the table.
- `tests/test_live_update.py`: `test_a_price_of_d_in_the_table_does_not_reach_the_target`, `test_no_covariate_value_at_or_after_the_end_of_d_reaches_the_pipeline` and `test_no_price_of_d_and_no_later_forecast_reaches_the_pipeline_from_the_download` pin what reaches the model. `test_the_fill_reads_no_price_of_d_and_does_not_change_what_day_inputs_cuts` pins the fill against the cut.
- `tests/test_live_fill.py`: `test_an_empty_price_of_d_is_never_filled_also_when_the_unit_7_days_before_has_a_price` and `test_no_filled_value_comes_from_a_time_at_or_after_d_and_a_price_of_d_is_not_changed`.
- `tests/test_live_window.py` pins the delivery day, the day bounds on days of 23, 24 and 25 hours, and the start of the window.

### 10.4 An empty price in the window

ENTSO-E can lack the price of a day inside the window (part 2, "The frozen end of the data"). The model code refuses a context with an empty price. On the live path such a price is filled. This is an assumption, and the owner asked for it (`docs/DECISIONS.md` entry 150, answer 29).

- The rule. An empty price before D is replaced by the price of the same wall-clock time in market time 7 days before. This is the rule of the seasonal naive forecast, and the fill calls its function `source_times`. The 7 days are `models.naive.lag_days` of the config, so the fill has no setting of its own.
- Never from a filled value. The source price is read from the prices as they were downloaded. An empty price whose price 7 days before is empty too stays empty.
- Never at or after D. No price at or after 00:00 market time on D is filled or changed.
- In memory. The job fills a copy of the table. The raw files of the run keep the gap.
- Only the price. A load, wind or solar forecast value that is empty goes to the model empty (10.5).
- What the status file counts. `filled_units` counts the filled prices that the model read for a forecast that was made, and `filled_days` names their days. A filled price that the model does not read is not counted (owner, entry 150, answer 30). The printed line of the zone and the dashboard name the count and the days.
- The fallback. A price that cannot be filled moves the start of the context to the day after it. A zone with fewer than 14 whole days of prices left gets no forecast (`config/config.yaml`, `live.min_context_days`), and its status row gives the reason. The shorter context was the owner's first pick for an empty price (entry 149, answer 6). Since answer 29 the fill comes first, and the shorter context is what is left for a price that cannot be filled.
- Which price cannot be filled: one whose price 7 days before is empty too, and one in the first 7 days of the window, whose source lies before the window.

No forecast of the backtest was made with a filled price. The frozen tables keep every gap empty (part 2, "No gap is filled"), and every result of parts 6 to 9 comes from them. The fill lives in `src/epf/live/fill.py`, and only the update job calls it.

The tests are in `tests/test_live_fill.py`, `tests/test_live_tables.py` and `tests/test_live_update.py` (`docs/DECISIONS.md` entry 155). They cover an empty day on both tables, a source that is empty too, the last unit before D and the first unit of D, the clock-change days, and the count of the status file.

The fill ran on real ENTSO-E data once, in run 3 of 2026-12-21. It filled two days of DE_LU and one day of FR, and the raw files of the run kept the gaps. 10.8 gives the counts.

### 10.5 An input of D that is not published yet

`chronos2_fcst_84` reads the load forecast and the wind and solar forecast of D. ENTSO-E takes the day-ahead wind and solar forecast until 18:00 on D-1 (part 3, "The caveat of the wind and solar forecast"). So a run before the gate closure can find them empty. On 2026-12-21 a run after it found them empty too (10.8).

The owner picked "Forecast anyway and mark it" (`docs/DECISIONS.md` entry 149, answer 9):

- An empty value goes to the model as empty, as on the 7 ES test days without a wind and a solar forecast (part 2, "The ES gap of 6 to 12 Nov 2026"). Nothing of these inputs is filled.
- The zone still gets a forecast.
- The job counts, per zone and per input, the market time units of D without a value. The three counts, for the load forecast, the wind forecast and the solar forecast, are columns of `status.csv`. The job prints them, and the dashboard writes one line per input.
- When the live table of a zone has no column of an input, the status holds the text "no data in the window" in place of a count. A table has no such column in two cases: ENTSO-E returned none for the window, or the config leaves the column out (`config/config.yaml`, `coverage_gate.drop_columns`). The second case holds for the solar forecast of SE_1 to SE_4. The config leaves it out as it does for the frozen tables, because the coverage gate marked it drop over the frozen period (part 2, "The Swedish solar forecast is dropped"). This is the frozen setting of the model and the locked scope.
- For these four zones the words "no data" are not exact. In the raw files of run 3 the solar forecast of each of SE_1, SE_2, SE_3 and SE_4 has a value on 8068 of the 8068 quarter-hours of the window before D, as their onshore wind forecast has (`data/live/raw/wind_solar_forecast/`, not in git). Like every wind and solar forecast of that run, it holds no value of D (10.8). The model does not read it, on the live path as in the backtest. On 2026-12-21 the owner chose to keep the text on the status and on the page, and to correct the documents (`docs/DECISIONS.md` entry 164, answer 35). Since 2026-12-23 the page no longer shows it, by a later answer of the owner. An input that the config drops reads "not used for this zone, because some of the past years measured had too few values of it", and one that ENTSO-E did not return reads "no data received". The status file keeps its text. The wording of the reason waits for the owner's confirmation (entry 169).

The count covers D only. An empty forecast value before D also goes to the model empty and is not counted (`docs/DECISIONS.md` entry 156, Limits).

On 2026-12-21 this rule was needed in every zone. Both runs that made forecasts found the wind forecast of D empty in all seven zones (10.8). 10.10 says what that means for the results of the backtest.

### 10.6 The cheapest hours

The rule is the owner's pick (`docs/DECISIONS.md` entry 149, answer 11), and `src/epf/dashboard/cheapest.py` holds it.

- The page picks the N hours of the day with the lowest forecast price. They need not stand in a row.
- N comes from a slider. It runs from 1 to 24 and opens at 24 (`config/config.yaml`, `dashboard.max_hours` and `dashboard.default_hours`). So the table opens with the whole day ranked by price. On the 15-minute table 24 hours are 96 quarter-hours. A day of 23 hours gives 23 rows on the hourly table and all its 92 quarter-hours on the 15-minute table. A day of 25 hours leaves out its dearest hour, or its 4 dearest of 100 quarter-hours. On 2026-12-21 the slider ran from 1 to 12 and opened at 4. The owner asked for 24 on 2026-12-22 (`docs/DECISIONS.md` entry 166).
- A tie goes to the earlier time. An empty value is never picked.
- On the 15-minute table the page picks 4 times N quarter-hours. They are single quarter-hours and need not make N whole hours.
- The forecast is the line of the chart: the saved point forecast on a saved day, and the 0.5 level of the live forecast for the next day.
- The picked units are shaded on the chart and listed in a table, with their time in market time. Since 2026-12-23 the chart shades nothing while the slider stands at 24, as the owner answered. So the page opens without a shaded hour (`docs/DECISIONS.md` entry 169). On the clock-change day of 25 hours the two hours at 02:00 stay apart, as CEST and CET.
- The table has the columns "Rank", "Time, local time", "Forecast, EUR/MWh" and, on a saved day, "Actual price, EUR/MWh". It opens in rank order, and a click on a column header sorts it. Rank 1 is the cheapest unit, and of two units with the same forecast the earlier one ranks first. A click on Time sorts by the text of the time in market time, so on 2026-10-25 it puts 02:00 CET before 02:00 CEST. The builder saw this in a browser on 2026-12-22. No option of the grid of Streamlit 1.68.0 both shows CET or CEST and sorts by the instant. So the owner first picked a column Order, the place of the unit in the day, whose header sorted the day in time order. Later on 2026-12-22 the owner asked to remove it, so this limit of the header Time stands (`docs/DECISIONS.md` entry 166).

The pick is made on a forecast. The page scores nothing, so no number says how often the picked hours were the cheapest of the day. The tests with hand values are in `tests/test_dashboard_cheapest.py` (`docs/DECISIONS.md` entry 159).

### 10.7 The dashboard

The page has a sidebar with three pickers: the zone, the time step, "Hourly" or "15 minutes", and the slider of the cheapest hours. Under the zone picker stands a map of the zones. It has two tabs (`docs/DECISIONS.md` entry 160).

The plain words, since 2026-12-23. The owner approved a plan that reworks the page for a reader who is not an expert. The page now answers in this order: what the price is, when it is cheapest and how far the forecast can be trusted (`docs/DECISIONS.md` entry 169). Both tabs open with the zone, the day written out with the time step, and three tiles: the cheapest hour, the most expensive hour and the average of the day. Every price on the chart is a step over its whole unit, up to 24:00.

The names and the map, since 2026-12-22. The owner asked for both, so that a reader who is not an expert can read the page (`docs/DECISIONS.md` entry 166).

- The page names no zone by its code and no table by its letter. Each zone entry of the config holds `country` and `cities`, three main cities with their places. One rule names every zone: a zone that is the only zone of its country gets the name of the country, and a zone that shares its country gets the country and its first two cities. The seven names are "Germany and Luxembourg", "France", "Spain", "Sweden – Luleå, Kiruna", "Sweden – Sundsvall, Umeå", "Sweden – Stockholm, Gothenburg" and "Sweden – Malmö, Helsingborg". The pickers, the headline, the chart title and the notes use them. The chart title joins the zone and the day with " · ". Since 2026-12-23 each model has a plain name and one sentence from the config, such as "Chronos-2, prices only" for `chronos2_84`, and its setting name stands in small type.
- The map under the zone picker shows a dot for each main city of the seven zones. It centres on the picked zone, draws its cities larger and in colour and names them. When two names of the zone would overlap, only its first city is named. A click on a city picks its zone, and the map is built anew, without a selection, whenever the zone changes. The map is drawn with `pydeck` 0.9.4, which came with `streamlit` and is pinned since 2026-12-22.
- The browser fetches the map tiles from CARTO, basemaps.cartocdn.com. So the map needs the internet, and this is the first request of the page to a server outside the laptop. The server of the page makes no request, and `.streamlit/config.toml` did not change for the map.
- The places of the cities come from the English Wikipedia, and the zone of each Swedish city from boio.se, both read on 2026-12-22.

- The tab "Next day" shows the newest forecast of the update job for the picked zone and time step. Under the tiles it names the model and the time of the run in market time. When the run was made after the gate closure hour, this line ends with "after the 12:00 deadline of the auction". One short line says how old the forecast is when its day is not after today, and one how many missing past prices were filled. Then come the chart, the cheapest hours and the coverage, and under the coverage one note when an input of D was empty (see "The note under the coverage line" below). The expander "About this forecast" holds the full status of the run: the days of the price context and one line per forecast input, with the units of D without a value. A zone without a forecast gets the reason of its status row, and no chart.
- The tab "Saved days" shows a saved forecast of the backtest beside the actual price. It has three pickers: the period, shown by the dates of the validation or the test days, the delivery day in a calendar, and the model, one of the eight models of `backtest.test_models`. The owner picked this view with a model picker (entry 149, answer 10). So test-day forecasts and actual prices stand on screen, and the page scores nothing. A small line says that the tiles show the forecast, not the actual price.

The bands. The page calls them ranges since 2026-12-23. The owner picked two shaded bands, 50% and 90%, around the line (entry 149, answer 12). The 50% band runs from the 0.25 to the 0.75 level and the 90% band from 0.05 to 0.95. A live forecast always has both. A saved day has them for the three models with saved quantile forecasts: `chronos2_84`, `chronos2_fcst_84` and `lgbm_load_826_slow`, the last with its widened intervals of part 8.2 (`config/config.yaml`, `dashboard.intervals`). The other five models are drawn without bands, and the page says so. The forecast line of `lgbm_load_826_slow` comes from another fit than its bands. It lies outside its own 50% band on 3039 of the 25207 hours of the validation and the test days, counted on 2026-12-23 over the seven zones. Since that day the page says that this can happen (`docs/DECISIONS.md` entry 169).

The measured coverage. Under the table, with the heading "How reliable are the ranges?", one line gives the share of the test-day prices of the picked zone that fell inside each band. The page reads the two shares from the newest saved row of `reports/results/quantile_core.csv`, and computes nothing. For `chronos2_fcst_84` these are the values of the rows `chronos2_fcst_84_quantiles` in part 8.4. Their mean over the seven zones is 0.4585 for the 50% band and 0.8714 for the 90% band on experiment H, and 0.5068 and 0.8965 on experiment Q (part 8.4). So a band need not hold the share of its name, and the line tells the reader what it held on the test days.

The note under the coverage line. Under a live forecast one more note can follow the coverage line. The owner picked it after the final review of 2026-12-21 (`docs/DECISIONS.md` entry 164, answer 36). It is shown when the status row of the zone holds a count above 0 for at least one forecast input. Then the forecast was made with at least one empty value of D in that input. Since 2026-12-23 it is also shown when no data of an input was received, and it has plainer words (entry 169). For an empty wind and an empty solar forecast the page writes: "These numbers may not hold for this forecast: at least one value of its day was missing in the wind forecast and the solar forecast. On the test days the model had its inputs wherever the saved data holds them." The new note was not seen on real files. The older words were read from the page on 2026-12-21, run in memory with `AppTest` on the live files of run 3, without a server.

- An input that the config drops is not named. The frozen tables of the zone do not have it either, so the test-day forecasts did not have it.
- When the page writes no coverage line, it writes no such note. So the note never points at a line that is not on the page.
- The note says "wherever the saved data holds them", and not that the model had these inputs on every test day: 7 of the 90 ES test days have no wind and no solar forecast (part 2, "The ES gap of 6 to 12 Nov 2026").
- Tests of `tests/test_dashboard_app.py` pin the note: a count as a number and as a text, more than one input in one note, every count 0, an input without data that the config keeps or drops, and a page without a coverage line.

The note on the filled prices. When the model read filled prices for a live forecast, the tab "Next day" shows one short line with their number and the number of days. The full note stands in "About this forecast". It names the number of filled prices and their days, says that a filled price is an empty price replaced by the price 7 days before it, and says that this is an assumption and that no forecast of the backtest was made this way. The owner asked for this text on the page (entry 150, answer 29). A status file without the two fill columns shows no note. Such a file comes from a job that filled nothing, as the files of run 1 did (10.8). Before this guard the tab stopped with `KeyError: 'filled_units'` on such a file. The owner picked the guard (entry 150, answer 34), and it was committed in `03b2af2` with two tests.

Every time on screen is market time, for display only. Every frame has a UTC index. The chart is drawn with matplotlib, and a model has the colour that it has in the figures of the report.

The page is served to the laptop only: `.streamlit/config.toml` sets `address = "localhost"`, as the owner picked (entry 150, answer 28). The same file switches off the email prompt of the first start and the usage statistics. Since 2026-12-23 it also hides the developer options of Streamlit, the Deploy button among them (entry 169).

On 2026-12-21 the page was started twice by the builder, each time headless, so no browser opened it (`docs/DECISIONS.md` entries 160 and 161).

| | Start 1 | Start 2 |
|---|---|---|
| Commit | `f6ce6a3` | `03b2af2` |
| The server answered after | 1.8 seconds | 3.8 seconds, counted from the start of the command, while live run 3 was running |
| The page returned | HTTP 200 | HTTP 200 |
| Where Streamlit listened | on every network interface, and it printed network addresses | on localhost only |

- Start 1 was made before `address = "localhost"` stood in the config file. After it the owner picked localhost.
- Start 2 is the check of that pick. It ran on a test port (`--server.headless true --server.port 8765`). The log of the server holds one address line, a localhost URL, and no "Network URL" and no "External URL" line. `netstat` showed the listener on 127.0.0.1 only. Then the server was stopped.
- Start 2 loaded the shell of the page only. No browser opened the page, so the builder did not see the tabs drawn in a browser. HTTP 200 shows that the server answers, and not what the page shows. The page tests run every tab with `AppTest`.
- The owner checked the page and closed the row of Mon 21 Dec on 2026-12-22 (`docs/DECISIONS.md` entry 165, answer 40). No file records what the owner saw, and the screenshots are not in the repo.

On 2026-12-22 the builder opened the page twice in Chrome, on a test port, for the changes of that day. In the second check, at `027f059`, one click on a city of another zone picked that zone, also after the zone picker had changed, the toolbar of the map stood clear of the zone picker, and a click on Order sorted 2026-10-25 in time order (`docs/DECISIONS.md` entry 166).

What the first browser check found, at `6efbb2b`. All the tests passed at that commit, and the reviews of the code had found no defect. The browser still showed four points that `AppTest` cannot see, because `AppTest` runs the page without the grid and the map of the browser:

| Seen in the browser | Cause | Fix | Commit |
|---|---|---|---|
| On 2026-10-25 a click on the header Time put 02:00 CET before 02:00 CEST | The grid of Streamlit 1.68.0 sorts a time column by its text, not by the instant. No option of the column both shows CET or CEST and sorts by the instant | The column Order, the place of the unit in the day. The owner picked it. The header Time keeps the limit on that one day. Later on 2026-12-22 the owner asked to remove the column Order, so the limit stands without it | `027f059`, removed later |
| After a click on a city and a change of the zone picker, the old city stayed selected and the cities of the picked zone were dimmed. A click on the selected city cleared the selection and picked no zone | The map kept one key, so Streamlit kept its selection when the zone changed | The key of the map holds the zone, so the map is built anew, without a selection, whenever the zone changes | `281d878` |
| The toolbar of the map covered the lower right corner of the zone picker | The toolbar stands above the top right corner of the map | A gap of 24 pixels between the picker and the map | `281d878` |
| The names of close cities overlapped, Helsingborg and Malmö in SE_4 | At zoom 4 these cities stand 14 to 19 pixels apart | When two names of a zone would overlap, only its first city is named. The owner picked this or a smaller text, and the builder picked the first name | `281d878` |

So for a page with a map and a sortable grid, a browser check found what the tests and the reviews did not. The tests now pin what `AppTest` can reach: the tie order of the two units at 02:00 on 2026-10-25, the key of the map per zone and the rule of the names (`tests/test_dashboard_app.py`, `tests/test_dashboard_zones.py`). The click on the map and the sort of the grid stay checked in the browser only.

The check of the reworked page on 2026-12-23, at `7fd1a8b` (`docs/DECISIONS.md` entry 169). The Chrome extension was not connected, so the page was viewed with headless Chrome driven by a script, not by a person. It covered all seven zones on both tabs, the slider at 1, 4 and 24, the day of 25 hours, the light and the dark theme, and three widths of the window. The 15-minute time step of "Saved days" was seen for DE_LU only. No error was logged in the sessions whose log was printed, which are all but one. The check found eleven points of wording and layout, and `5346b72` changed ten of them. The open one is a window of 420 pixels, where the text of the chart is too small and a column of the table is cut. After `5346b72` only a part of the page was viewed again. The final page, at `a9c8a4d`, was viewed in the same way, in the light theme at 1440 pixels, and the browser reported no error. That view covered DE_LU on the hourly time step only: "Next day" with the slider at 24 and at 4 and both expanders open, and "Saved days" as it opens, with the slider at 4. Three of the texts that `13da570` changed were on screen. The new sentence on `chronos2_84` and `timesfm25_84` was not, because neither model was picked. No other zone, no 15-minute view, no dark theme and no narrow window were viewed after `13da570`. A day of 23 hours, a zone without a forecast, the note on an empty input and a forecast older than today were never seen on real files. Only tests cover them. The owner has not looked at the reworked page yet. The pictures lie outside the repo and are not committed.

The tests are in `tests/test_dashboard_app.py`, `tests/test_dashboard_loaders.py`, `tests/test_dashboard_charts.py` and `tests/test_dashboard_cheapest.py`, since 2026-12-22 also in `tests/test_dashboard_zones.py`, and since 2026-12-23 also in `tests/test_dashboard_status.py` and `tests/test_dashboard_words.py`. `test_dashboard_app.py` runs the page through Streamlit's `AppTest`, without a server and without a browser, on small files built in a temporary folder. The other files test the functions of their module without the page. The layout of the page has no test. `AppTest` cannot click the map, so `tests/test_dashboard_zones.py` tests the names, the map and the zone of a clicked city.

### 10.8 The live runs of 21 Dec 2026

Source of this section: the printed log of each run, the `status.csv` files of the runs under `data/live/forecasts/` and the raw files under `data/live/raw/`, all not in git, and `docs/DECISIONS.md` entry 158. Each request and each run was made after the owner's yes (`docs/DECISIONS.md` entry 150, answers 21, 27, 28, 32 and 33).

The token. On 2026-12-21 one request through `fetch_prices` asked for the DE_LU prices of 2026-11-20 to 2026-11-22. It printed OK, with 0 prices for 2026-11-20, 96 for 2026-11-21 and 96 for 2026-11-22. So the token is valid, and the DE_LU price of 2026-11-20 was still missing at ENTSO-E on 2026-12-21.

Three runs of the update job were made on 2026-12-21. Each was started with `.venv\Scripts\python -m epf.live.update`, in Git Bash with `HF_HUB_OFFLINE=1` and `PYTHONUNBUFFERED=1`. Run 1 made 12 of 14 forecasts, before the fill existed. Run 2 failed on a request error. Run 3 made all 14 forecasts, after the gate closure hour.

The requests. One run sends at least 56 requests to ENTSO-E: for each of the 7 zones at least 2 for the prices and 3 for each of the two forecast queries. `entsoe-py` cuts a forecast query into blocks of one month from the start of the window. Every retry adds one request. The count comes from a check of the installed `entsoe-py` 1.0.0 with the network call replaced, so that no request was sent (`docs/DECISIONS.md` entry 158).

#### The three runs side by side

| | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| Commit | `0173913`, before the fill existed | `ccb7060`, with the fill | `2a189e4`, with the fill. Its update job is the code of `ccb7060` |
| Start (UTC) | 2026-12-21T08:07:49Z | 2026-12-21T09:26:32Z | 2026-12-21T13:33:58Z |
| Start in market time | 09:07:49 | 10:26:32 | 14:33:58 |
| Against the gate closure hour, 12:00 | before | before | after |
| End (UTC) | 08:37:30Z | 09:48:33Z | 14:00:06Z |
| Start to end (s) | 1781 | 1321 | 1568 |
| Exit code | 1 | 1 | 0 |
| Lines "HTTP 599, retrying in 60 seconds" | 7 | 5 | 3 |
| Lines "HTTP 527, retrying in 60 seconds" | none recorded | 1 | 0 |
| Forecasts made, of 14 | 12 | 0 | 14 |
| Days of price context | DE_LU: no forecast. FR: 31, from 2026-11-21. ES, SE_1, SE_2, SE_3 and SE_4: 84 | no forecast | all seven zones: 84, from 2026-09-29 |
| Filled prices that the model read | none: the fill did not exist | no forecast | DE_LU: 48 on H and 192 on Q. FR: 24 on H and 96 on Q. The other five zones: 0 |
| Load forecast of D | empty in DE_LU, SE_1, SE_2, SE_3 and SE_4. There in FR and ES | no status file | there in all seven zones |
| Wind forecast of D | empty in all seven zones | no status file | empty in all seven zones |
| Solar forecast of D | empty in DE_LU, FR and ES. "no data in the window" in SE_1, SE_2, SE_3 and SE_4 | no status file | empty in DE_LU, FR and ES. "no data in the window" in SE_1, SE_2, SE_3 and SE_4 |

- "Empty" means empty on all of D: 24 of 24 hours on the hourly table, and in run 3 also 96 of 96 quarter-hours on the 15-minute table. "There" means that no unit of D is empty. The counts of run 1 are those of its hourly table.
- "no data in the window" is the text of the status file, copied as it stands. It says that the live table has no solar column for these four zones, because the config leaves it out. It does not say that ENTSO-E returned none: in run 3 it returned 8068 of 8068 quarter-hours for each of them (10.5).
- Run 1 and run 3 took delivery day 2026-12-22 and a window that starts on 2026-09-29, 84 days before it. Run 2 started on the same day in market time, so by the rule of 10.1 it took the same delivery day and the same window.
- The run times. In run 1 at least 7 minutes of the 1781 seconds were waits of `entsoe-py`, 60 seconds after each of its 7 retry lines. The times of run 2 and run 3 are no clean timings. Pytest runs overlapped run 2, one of them a full suite from 09:37:53Z to 09:41:32Z. One full pytest run from 13:37:08Z to 13:40:41Z, focused test runs and a start of the page overlapped run 3.

#### Run 1

Run 1 made 12 of 14 forecasts. It ran under the first rule for an empty price, the shorter context, because the fill was not built yet.

| Zone | Forecast on H and Q | Price context | Load forecast | Wind forecast | Solar forecast |
|---|---|---|---|---|---|
| DE_LU | not made | 2 whole days after the newest empty price, and 14 are needed | 24 | 24 | 24 |
| FR | made | 31 days, from 2026-11-21 | 0 | 24 | 24 |
| ES | made | 84 days | 0 | 24 | 24 |
| SE_1 | made | 84 days | 24 | 24 | no data in the window |
| SE_2 | made | 84 days | 24 | 24 | no data in the window |
| SE_3 | made | 84 days | 24 | 24 | no data in the window |
| SE_4 | made | 84 days | 24 | 24 | no data in the window |

The three columns at the right give the hours of D without a value on the hourly table, of 24.

- The price gaps. In the raw prices of the run DE_LU lacks all 96 quarter-hours of 2026-11-20 and of 2026-12-19, and FR lacks all 96 of 2026-11-20. Each of the other five zones has 8068 of 8068 quarter-hours.
- A check request after the run asked for the DE_LU prices of 2026-12-18 to 2026-12-21. It returned 96, 0, 96 and 96 prices. So ENTSO-E had no DE_LU price for 2026-12-19, in two requests.
- The inputs of D. At the run time, about 09:08 in market time on D-1, the wind forecast of D was empty in all seven zones. The solar forecast was empty in DE_LU, FR and ES. The load forecast was there in FR and ES, and empty in the other five zones. 10.10 says what this means.
- The owner then asked to fill empty days from past data, with a text on the dashboard (entry 150, answer 29). The fill of 10.4 was built after this run.

#### Run 2

Run 2 failed. A request to ENTSO-E failed after the retries of `entsoe-py`, and the job printed its one line: "ENTSO-E call failed: HTTPError, HTTP status 599. The update job stopped before it made a forecast." This is the rule of 10.1: a failed request stops the whole job.

- The run made no forecast and wrote no `status.csv`.
- The request failed while the job downloaded the fifth zone of the config. By the write times of the files, the raw files of DE_LU, FR, ES and SE_1 were those of run 2 afterwards. The raw files of SE_2, SE_3 and SE_4, the 12 forecast files and both `status.csv` files were those of run 1. So the live folder held files of two runs, until run 3 replaced them.
- The `status.csv` files of run 1 had the layout of the morning, without the columns `filled_units` and `filled_days`. The page stopped on them, and it got a guard (10.7).
- After run 2 DE_LU had no live forecast, and the fill had not run on real data. So the owner picked one more run on the same day, marked as late (entry 150, answer 33).

#### Run 3

Run 3 made all 14 forecasts: all seven zones on H and on Q, each with a context of 84 days from 2026-09-29. Its exit code was 0.

It was made after the gate closure hour. It started at 14:33:58 in market time, because the run before noon had failed. The job printed: "This run is after the gate closure of 12:00 market time on D-1, the origin of the forecast protocol. No price of D is saved or handed to the model." Every status row of the run holds `after_gate_closure` as True. So this forecast does not keep the origin of the forecast protocol of part 3. It is a late run, and it is marked as one in the status files and on the dashboard.

| Zone | Days of price context | Filled prices on H | Filled prices on Q | Days of the filled prices | Rows of the raw price file | Load forecast of D | Wind forecast of D | Solar forecast of D |
|---|---|---|---|---|---|---|---|---|
| DE_LU | 84 | 48 | 192 | 2026-11-20 and 2026-12-19 | 7876 | 0 | all of D | all of D |
| FR | 84 | 24 | 96 | 2026-11-20 | 7972 | 0 | all of D | all of D |
| ES | 84 | 0 | 0 | none | 8068 | 0 | all of D | all of D |
| SE_1 | 84 | 0 | 0 | none | 8068 | 0 | all of D | no data in the window |
| SE_2 | 84 | 0 | 0 | none | 8068 | 0 | all of D | no data in the window |
| SE_3 | 84 | 0 | 0 | none | 8068 | 0 | all of D | no data in the window |
| SE_4 | 84 | 0 | 0 | none | 8068 | 0 | all of D | no data in the window |

The three columns at the right give the market time units of D without a value. 0 is 0 of 24 hours on H and 0 of 96 quarter-hours on Q. "all of D" is 24 of 24 on H and 96 of 96 on Q.

- The fill ran on real data. For DE_LU the job printed: "DE_LU H: forecast made, context of 84 days. 48 prices were filled from 7 days before (2026-11-20 2026-12-19)." and "DE_LU Q: forecast made, context of 84 days. 192 prices were filled from 7 days before (2026-11-20 2026-12-19)." FR had 24 hourly and 96 quarter-hour prices filled, all of 2026-11-20. These are the gaps that run 1 found.
- The raw files keep the gaps. The raw price file of the run has 7876 rows for DE_LU, 7972 for FR and 8068 for each of the other five zones. 7876 is 8068 less 192, and 7972 is 8068 less 96. So the fill is in memory only, as the tests pin.
- No price of D was saved. The last price in every raw price file stands at 23:45 market time on 2026-12-21, the last quarter-hour of D-1. At that time of day the day-ahead prices of D are normally published already. Whether ENTSO-E held prices of D at 14:34 was not checked by a request.
- The load forecast of D was there in all seven zones. In run 1 it was empty in five of them.
- The wind forecast of D was empty in all seven zones, and the solar forecast of D in DE_LU, FR and ES, as in run 1. In the raw files of run 3 the wind and solar forecast of every zone has its last value at 23:45 market time on 2026-12-21, the end of D-1. The load forecast of every zone runs to 23:45 on 2026-12-22, the end of D. The same job asks for both through the end of D. 10.10 says what this means.
- After run 3 the live folder holds 37 files: 21 raw files and, for each of the two tables, 7 forecast files and `status.csv`.

So no run of the day made all 14 forecasts before the gate closure hour. Run 1 and run 2 started before 12:00 market time. Run 1 made 12 of 14 forecasts, and run 2 failed and made none. Run 3 made all 14 and started after 12:00.

#### Run 4, of 22 Dec 2026, before the gate closure

Source: the printed log of the run, its two `status.csv` files under `data/live/forecasts/chronos2_fcst_84/{H|Q}/2026-12-23/` and its raw files, all not in git, and `docs/DECISIONS.md` entry 167.

Run 4 was made at commit `432e5e4`, after the owner's word. It started at 11:15:22 in market time on 2026-12-22, before the gate closure hour, and took 1397 seconds, with 3 waits after HTTP 599. No pytest run overlapped it. Its exit code was 0. Delivery day D was 2026-12-23, and the window started on 2026-09-30.

- It made all 14 forecasts, each with a context of 84 days, and `after_gate_closure` is False in every status row. So it is the first run that made all 14 forecasts and keeps the origin of the forecast protocol.
- The fill: 48 hourly and 192 quarter-hour prices in DE_LU, of 2026-11-20 and 2026-12-19, and 24 and 96 in FR, of 2026-11-20. None in the other five zones. These are the gaps of run 3.
- The load forecast of D was there in all seven zones. The wind forecast of D was empty on all of D in all seven zones, and the solar forecast in DE_LU, FR and ES. For SE_1 to SE_4 the status says "no data in the window" (10.5).
- No price of D was saved: the last price in every raw price file stands at 23:45 market time on 2026-12-22. The sha256 of the 906 frozen files was the same before and after the run.

In the evening of the same day one request asked ENTSO-E for the DE_LU wind and solar forecast of 2026-12-22 and 2026-12-23. It was sent at 18:30:01 in market time. Solar, Wind Offshore and Wind Onshore each had 96 of 96 quarter-hours on both days. 10.10 says what this means.

#### Run 5, of the evening of 22 Dec 2026, with the wind and solar forecast

Source: the log, the `status.csv` files and the raw files of runs 4 and 5, not in git, and `docs/DECISIONS.md` entry 167.

Run 5 was made for the same delivery day, 2026-12-23, after the wind and solar forecast had arrived. It started at 19:05:29 in market time, took 1442 seconds and made all 14 forecasts. It is after the gate closure hour, so it does not keep the origin of the forecast protocol. No value of the load, wind or solar forecast of D was empty, but for the solar column that the config leaves out for SE_1 to SE_4. The 906 frozen files did not change.

The two runs show how much the live forecast depends on these inputs. The numbers are the median forecast on H, in EUR/MWh.

| Zone | Mean of the day, run 4 | Mean of the day, run 5 | Mean absolute change | Inputs that differ |
|---|---|---|---|---|
| DE_LU | 176.79 | 135.20 | 41.89 | wind and solar of D new, load of D revised by 0.16% |
| FR | 181.95 | 169.52 | 12.43 | wind and solar of D new, load of D revised by 0.84% |
| ES | 133.05 | 153.06 | 20.01 | wind and solar of D new, load of D revised by 0.70% |
| SE_1 | 51.99 | 55.36 | 5.61 | wind of D new |
| SE_2 | 58.63 | 59.10 | 9.04 | wind of D new |
| SE_3 | 139.98 | 135.10 | 4.88 | wind of D new |
| SE_4 | 182.78 | 175.10 | 7.68 | wind of D new |

The load percentages are mean absolute changes over the quarter-hours of D. The prices of the two runs are equal. The table shows a change of the forecast on one day. It does not show which forecast is better, because no live forecast is scored.

### 10.9 The architecture picture

The figure of this part is `docs/architecture.png`. `python -m epf.architecture` writes it, and the Mermaid block of `docs/architecture.md`, from the lists `NODES` and `EDGES` in `src/epf/architecture.py`.

- The picture has 15 boxes and 15 arrows, counted from the two lists on 2026-12-21. It shows six steps: download, build, backtest, compare, daily update and dashboard.
- Steps 1 to 4 are the pipeline of the experiments. Step 5, the daily update, forecasts the next day from live data. Step 6, the dashboard, shows the forecasts.
- Three boxes are new on 2026-12-21: "5. Daily update", "Live files" and "6. Dashboard". The other twelve stand where they stood in the picture of M2. The owner picked this layout on the drawn picture (`docs/DECISIONS.md` entry 150, answer 31, D19).
- Four arrows are new. The box "Leakage rule and models" points to the daily update, with the same label as its arrow to the backtest. The daily update writes the live files. The dashboard reads the live files and the box "Forecasts and results".
- No arrow leads from the live files to a box of the frozen files, and a test fails if one is added (`tests/test_architecture.py`, `test_no_arrow_leads_from_the_live_files_to_a_box_of_the_frozen_files`). Two more tests fail when an arrow of the PNG runs through a box or a label lies over one (`docs/DECISIONS.md` entry 162).

`docs/architecture.md` lists the files of every box and what the picture leaves out.

### 10.10 Limits

#### The wind and solar forecast of D was not at ENTSO-E at 09:08 and at 14:34 on 21 Dec 2026

This is the finding of the day that matters most for the results of parts 6 to 9.

What was seen:

- Run 1 asked ENTSO-E from about 09:08 in market time on D-1, and run 3 from about 14:34. D was 2026-12-22 (10.8). The two times are the start times of the runs. The downloads of a run go on after its start: run 1 ended at 08:37:30Z and run 3 at 14:00:06Z, which is 09:37:30 and 15:00:06 in market time. Nothing was asked after run 3 ended.
- In both runs the wind forecast of D was empty in all seven zones. The solar forecast of D was empty in DE_LU, FR and ES, the three zones that have a solar forecast column.
- In the raw files of run 3 the wind and solar forecast of every zone ends at 23:45 market time on D-1. The load forecast of every zone runs to the end of D. The same job asks for both through the end of D. So the job asked for D, and no wind and no solar value of D came back.
- So both live forecasts of the day, the 12 of run 1 and the 14 of run 3, were made without any wind or solar value of D.

What it bears on:

- The backtest hands `chronos2_fcst_84` the wind and solar forecast of D for every delivery day on which the frozen tables hold it. ES has neither forecast on 7 of the 90 test days, and SE_1 to SE_4 have no solar forecast (part 7.5). It does so on an assumption: these forecasts are known before the origin, D-1 before 12:00 (`docs/PROJECT_CONTEXT.md` §5, and part 3, "The caveat of the wind and solar forecast").
- That assumption was named as a limit before. The saved files carry no publication time, so a value sent after the origin cannot be told apart from a value known at the origin. The audit of 2026-12-19 could not rule this out (part 7.5, first point, and `docs/DECISIONS.md` entry 133, Limits).
- On 2026-12-21 the assumption did not hold for the next day, at either run time. In the run that started at 09:08, before the origin, and in the run that started at 14:34, after it, ENTSO-E returned no wind and no solar forecast of D to the job, for any zone.
- The test-day result of `chronos2_fcst_84` rests on the assumption: a mean relative MAE of 0.3896 on experiment H and 0.4248 on experiment Q (part 7.2). The same holds for its validation result, for the RQ2 gaps of part 7, for its intervals in part 8, and for `lgbm_load_826_slow`, which reads the same forecasts (part 7.5). It also holds for the LightGBM intervals of part 8, `lgbm_load_826_slow_quantiles` and the widened `lgbm_load_826_slow_quantiles_widened`. They come from the same LightGBM setting, `backtest.lightgbm_model` in `config/config.yaml`, whose groups hold the load, wind and solar forecast.
- If the wind and solar forecast of D was not at ENTSO-E at the origin on the test days either, these numbers describe a forecast whose wind and solar inputs of D were not at ENTSO-E at the origin. How much of the gain of the covariates is left without the wind and solar forecast of D was not measured.

The limits of the finding:

- It is two observations on one day, in the runs that started at 09:08 and at 14:34 in market time. It is not a rule.
- It says what ENTSO-E returned to this job through its API. It does not say what another source held at these times.
- No request was made after 18:00, the hour until which ENTSO-E takes these forecasts. So nothing is shown about when they are published, on this day or on any other.
- Nothing is shown about the 60 validation days and the 90 test days. The finding does not say that a value of the backtest was published after its origin. It shows one day on which the assumption did not hold at either run time.
- No result was changed, and no run was made again. The numbers froze on 2026-12-21 (`docs/DECISIONS.md` entry 149, answer 16, D21).
- A check on more days, with requests before 12:00 and after 18:00, was not made.
- On the same day ENTSO-E answered requests with HTTP 599 in all three runs, and with HTTP 527 once in run 2 (10.8). No link between these answers and the empty forecasts was shown, and none is claimed here.

The load forecast of D: at 09:08 it was empty in DE_LU, SE_1, SE_2, SE_3 and SE_4 and there in FR and ES. At 14:34 it was there in all seven zones (10.8). So on this day the load forecast of D of five zones was not there at 09:08 either. When it came between the two runs is not known, so this does not show whether it was there at the origin.

#### What 22 Dec 2026 added to this finding

Source: `docs/DECISIONS.md` entry 167, and 10.8, "Run 4".

- Run 4 started at 11:15:22 in market time on 2026-12-22 and again got no wind forecast of D for any zone, and no solar forecast of D for DE_LU, FR and ES. D was 2026-12-23. The raw DE_LU file was written at 11:18:33.
- At 18:30:01 on the same day the DE_LU forecast of D was there in full: 96 of 96 quarter-hours for solar, for wind offshore and for wind onshore.
- So on this day the DE_LU forecast of D arrived between 11:18:33 and 18:30:01. Whether it was there at 12:00 is not known. On 2026-12-21 it is known: run 3 started after 12:00 and found none.
- Run 5 started at 19:05:29 on the same day and found the wind forecast of D in full in all seven zones, and the solar forecast in DE_LU, FR and ES. So on this day they arrived in every zone after the downloads of run 4.
- With these inputs the live forecast changed in every zone, most in DE_LU, by 41.89 EUR/MWh on average over the hours of the day (10.8, "Run 5").
- The load forecast of D was revised between run 4 and run 5 in DE_LU, FR and ES, by 0.16%, 0.84% and 0.70% on average. So a load forecast that was there before 12:00 can change after it. Whether the frozen tables hold such later values is not known.
- What is said above stands, and it is stronger now: on both days a run before 12:00 did not get the wind and solar forecast of D, and the forecast came later. So the results of `chronos2_fcst_84` and `lgbm_load_826_slow` must be read as results with inputs that a forecaster may not have at the origin.
- The models that read prices only do not depend on these forecasts: `naive`, `mstl_182`, `lgbm_price_826_slow`, `chronos2_84`, `timesfm25_84` and `chronos2_ft_84`. The lowest mean relative MAE among them on the test days is that of `chronos2_ft_84`, 0.5046 on H and 0.5328 on Q (part 9, and `reports/results/comparison_core.md`).
- The limits: two days are not a rule. Nothing is shown about the 60 validation days and the 90 test days. The size of the effect on the results was not measured, and no result was changed. The two bullets above on "two observations" and on "No request was made after 18:00" describe 2026-12-21.

#### Other limits

- One laptop. The job and the page run on the laptop of Appendix A, "Hardware specified". The page is served on localhost only when its command is started in the repo folder, because Streamlit reads `.streamlit/config.toml` from the folder in which it is started (entry 161). Nothing is deployed.
- The zone map needs the internet. The browser fetches its tiles, their style, sprites and fonts from CARTO, basemaps.cartocdn.com. These were the only outside requests seen in the first browser check of 22 Dec 2026, and no full capture of the network was made. Without the internet the map has no tiles, and what it shows then was not checked (`docs/DECISIONS.md` entry 166).
- Started by hand. A person starts the update job and the page. No scheduler task exists, and no service runs the job (owner, `docs/DECISIONS.md` entry 149, answer 14).
- No live forecast is scored. A live forecast file holds no actual price. The live forecast is no result of the comparison and adds no results row. The coverage line under a live forecast is the coverage of the saved backtest quantiles of `chronos2_fcst_84` on the test days. With a filled price, a shorter context or an empty input of D the live input is not the input of those rows. For an empty input of D, and since 2026-12-23 for an input of which no data was received, the page says so in one note under the line (10.7). For a filled price the note in "About this forecast" says that no forecast of the backtest was made this way. For a shorter context the page has no such note.
- No run of 21 Dec 2026 made all 14 forecasts before the gate closure hour. Run 4 of 22 Dec 2026 did (10.8). Run 1 and run 2 started before 12:00 market time. Run 1 gave DE_LU no forecast, and run 2 failed and made none. Run 3 made all 14 forecasts and started at 14:33:58 in market time, after the gate closure hour, because run 2 had failed (10.8). So the complete live forecast of 2026-12-22 does not keep the origin of the forecast protocol.
- The fill was never evaluated. It ran on real data three times, in runs 3, 4 and 5, for the same two days of DE_LU and the same day of FR (10.8). No number of this project says how a filled price changes the error. The other way that the owner was offered, the gap handed to the model as empty, was not scored either (`docs/DECISIONS.md` entry 155, Limits).
- One failed request stops the whole job, and the job has no resume. `entsoe-py` tries a request that ends with HTTP 527, HTTP 599 or a connection error 3 times, and waits 60 seconds between two tries (the defaults `retry_count=3` and `retry_delay=60` of its client in the installed `entsoe/entsoe.py`. The job sets neither). When the last try fails, the job stops, and a new run downloads every zone again. So on 2026-12-21 the 1321 seconds of downloads of run 2 gave no forecast (10.8).
- ENTSO-E answered several requests with HTTP 599 in every run. `entsoe-py` waited 60 seconds each time: 7 times in run 1, 6 times in run 2, one of them after HTTP 527, and 3 times in run 3 (10.8).
- A run is long for one day of forecasts. The three runs took 1781, 1321 and 1568 seconds, and a full run sends at least 56 requests. Run 2 stopped while it downloaded the fifth zone (10.8), so the count does not hold for it. The times of run 2 and run 3 are no clean timings, because pytest runs overlapped them, and the time of run 1 holds at least 7 minutes of waits (10.8).
- A failed run can leave files of two runs in the live folder, as run 2 did until run 3 replaced them (10.8). The raw files are not kept per day: every run replaces them.
- The live table of SE_1 to SE_4 has no solar forecast column, because the config leaves it out, as it does for the frozen tables. The model gets the solar input empty, on the live path as in the backtest. The status file says "no data in the window" there. These words are not exact: in run 3 ENTSO-E returned a solar forecast for 8068 of 8068 quarter-hours of the window before D in each of the four zones. The owner chose to keep the text (10.5, `docs/DECISIONS.md` entry 164, answer 35). Since 2026-12-23 the page says "not used for this zone" with a reason in its place, and the status file keeps its words (entry 169).
- A zone with a shorter context does not get the frozen 84-day setting. In run 1 this held for FR, with 31 days (10.8).
- On the hourly table an hour with one missing quarter-hour has an empty price. The fill then replaces the whole hour by the hourly price of 7 days before, although three of its quarter-hours had a price (`docs/DECISIONS.md` entry 155, Limits).
- The job reads the clock once, at its start. A run that starts before 12:00 and downloads past it is not marked as late (`docs/DECISIONS.md` entry 153, Limits).
- Whether ENTSO-E held prices of D when run 3 ran was not checked by a request. So no real run shows the cut of the price of D at work. The tests show it (10.3).
- On 2026-12-21 the page was started headless twice, by the builder (10.7). Both times the page returned HTTP 200. This shows that the server answers. It does not show what the page looks like: no browser opened it. The owner checked the page and closed the row of Mon 21 Dec on 2026-12-22 (`docs/DECISIONS.md` entry 165, answer 40). No file records what the owner saw, and the screenshots are not in the repo. The layout of the page has no test. On 2026-12-22 the builder opened the page twice in Chrome, for the changes of that day (10.7). The page as it is since 2026-12-23 was viewed with a script in headless Chrome only, and the owner has not looked at it yet (10.7).
- The tab "Next day" shows the newest delivery day only. An older live day stays on disk and has no picker.
- Unpinned indirect packages. `requirements.txt` pins direct packages only. Nine packages came with `streamlit` 1.68.0 and were not pinned. Since 2026-12-22 one of them, `pydeck` 0.9.4, is pinned, because `src/epf/dashboard/zones.py` imports it (`docs/DECISIONS.md` entry 166). A fresh clone gets the versions of the unpinned packages that are newest on its day: 22 unpinned packages already differed between the scratch venv of 2026-12-21 and `.venv` (`docs/DECISIONS.md` entry 151, Limits).
- Whether the Mermaid block of `docs/architecture.md` renders on GitHub is still not confirmed. The two geometry tests check the PNG only (`docs/DECISIONS.md` entry 162, Limits).

## 11. Limitations and trade-offs

Planned for Tue 22 Dec. The list to carry is `docs/M3_PLAN.md` §9.

## 12. Sources read

Planned for Tue 22 Dec. Only sources that were really read are listed.

## Appendix A. Reproducibility checklist

The eight items and their wording come from the Student Guide, Appendix A (`data/guides/Capstone_Project_Student_Guide.pdf`, pages 4 and 5). The source paths come from `docs/M3_PLAN.md` §2, rows 15a to 15h. Each path was opened on 2026-12-18 to confirm that it holds what the row says.

| Item | Answer | Where it stands |
|---|---|---|
| Dependencies listed. "Did you provide a requirements.txt or environment.yml file?" | Yes. `requirements.txt` pins 23 packages with exact versions (23 lines with `==`, counted on 2026-12-22, after the pin of `pydeck`). `huggingface_hub` and `transformers` were pinned on 2026-12-20 (`docs/DECISIONS.md` entry 136, commit `9b87a79`). `streamlit` 1.68.0 was pinned on 2026-12-21, for the dashboard (`docs/DECISIONS.md` entry 151, commit `7949119`). `pydeck` 0.9.4, which came with `streamlit`, was pinned on 2026-12-22, because the zone map of the dashboard imports it (`docs/DECISIONS.md` entry 166, commit `6efbb2b`). It also installs the project's own package in editable mode. Python is 3.12. Limit: only direct packages are pinned. The packages that these bring in are not pinned. Nine such packages came with `streamlit`, and one of them, `pydeck`, is pinned since 2026-12-22. A fresh clone gets the versions of the unpinned packages that are newest on its day: 22 unpinned packages differed between the scratch venv of 2026-12-21 and `.venv` (`docs/DECISIONS.md` entry 151, Limits) | `requirements.txt`. README "Environment". `docs/DECISIONS.md` entries 3, 151 and 166 |
| Hardware specified. "Did you list the GPU/CPU/RAM used?" | Yes, for the laptop: AMD Ryzen AI 9 HX PRO 370 with 12 cores and 24 threads, AMD Radeon 890M integrated graphics, Windows 11. The backtest runs on the CPU. No GPU run exists. Limit: the RAM figure is 59.6 GB in README "Environment" and 55.65 GB in the PowerShell reading of 18 Dec 2026. The two were not compared by unit. In the results files the rows written before 19 Dec 2026 name 59.6 GB: 350 rows of `backtest_core.csv` and 14 rows of `quantile_core.csv`. The rows written on 19 Dec 2026 name 55.6 GB: 70 rows of `backtest_core.csv` and 98 rows of `quantile_core.csv`. The timing trial printed 55.6 GB too (`docs/DECISIONS.md` entry 123). The rows written on 20 Dec 2026 name 55.6 GB as well: the 28 rows of `chronos2_ft_84` in `backtest_core.csv` and the 2 rows of `reports/results/finetune_core.csv` (counted on 2026-12-21). So 350 rows of `backtest_core.csv` name 59.6 GB and 98 name 55.6 GB. The fine-tune ran on the same CPU (`docs/DECISIONS.md` entry 142). Why the total changed was not checked | README "Environment", which names the CPU model. Column `hardware` in `reports/results/backtest_core.csv`, which holds the processor family, the cores, the threads, the RAM and the OS, but not the CPU model name. `docs/M3_PLAN.md` §3, row 8 |
| Random seeds. "Did you set and report fixed random seeds?" | Yes. The seed is 42. One helper sets it for the Python and the numpy generators and returns it. LightGBM receives it as its `seed` parameter. Chronos-2 and TimesFM 2.5 pass it to `torch.manual_seed`. Their forecasts draw no random number, so there the seed changes nothing. The fine-tune command hands the seed to the trainer of Chronos-2, and the loader of the fine-tuned model passes it to `torch.manual_seed` (`docs/DECISIONS.md` entries 138 and 139). Every results row holds it: all 448 rows of `backtest_core.csv`, all 112 rows of `quantile_core.csv` and both rows of `finetune_core.csv` have the seed 42 (counted on 2026-12-21) | `config/config.yaml` (`seed`). `src/epf/seed.py`. `src/epf/models/lgbm.py`, `src/epf/models/chronos2.py`, `src/epf/models/timesfm25.py`, `src/epf/models/chronos2_ft.py`, `src/epf/models/finetune.py`. Column `seed` in `reports/results/backtest_core.csv`, `reports/results/quantile_core.csv` and `reports/results/finetune_core.csv` |
| Data availability. "Is the dataset public? If not, did you explain how to access it?" | Yes. All four sources are free to access. README says that the ENTSO-E API needs registration and a token, and how the token is set. Raw data is not in git. The download commands fetch it again. The two LoRA adapters of `chronos2_ft_84` are in git since 2026-12-21, by the owner's decision, with their sha256 pinned by a test, so its forecasts can be made again without a new fit, with the base weights of the pinned revision from Hugging Face. The run logs of 2026-12-20 are in git too, copied byte for byte (`docs/DECISIONS.md` entry 147). The live data of the daily update job comes from the same ENTSO-E API, with the same token. It lies under `data/live/`, which is not in git, and every run downloads its window again. The job always forecasts the next day, so no command makes the live forecast of a past day again. The logs of the three live runs of 2026-12-21 and their `status.csv` files are not in git. `docs/DECISIONS.md` entry 158 is their record (part 10 of this file) | README "Data sources", "ENTSO-E token" and "Data downloads". Part 2 and part 10 of this file. `config/config.yaml`, `paths.live`. `data/finetuned/chronos2_ft_84/`. `reports/m3/runs_2026-12-20/`. `docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", section 1 |
| Splits defined. "Did you clearly state how much data was used for Training, Validation, and Testing?" | Yes. Split by time: test the last 90 days, validation the 60 days before, train the rest. Absolute dates and day counts are in the split table of part 2 | `config/config.yaml` (`splits`). `docs/DECISIONS.md` entry 29. `docs/PROJECT_CONTEXT.md` §4 |
| Preprocessing. "Are the cleaning and normalization steps fully described?" | Yes. The cleaning rules, the tables, the gaps that stay empty and the validation checks are described. No value is filled in the frozen tables, and no forecast of the backtest was made with a filled price. On the live path of the daily update job an empty price is filled since 2026-12-21, from the same time 7 days before, as an assumption that was never scored (`docs/DECISIONS.md` entry 155, part 10.4 of this file). The LightGBM features are not scaled (`docs/DECISIONS.md` entry 77). TimesFM 2.5 runs with its option `normalize_inputs: true`, which is set as in the example of the model card (`docs/DECISIONS.md` entry 96) | `docs/DATA_NOTES.md`, "Preprocessing". `config/config.yaml`, `foundation_models.timesfm25` |
| Hyperparameters. "Did you list the specific learning rate, batch size, and epoch count used for your final results?" | Yes, for every scored model. Every setting is an entry under `models` in the config and is copied into each results row (column `model_params`). For example `lgbm_load_826_slow`: 400 trees at a learning rate of 0.025 on 826 days. The settings of 19 Dec 2026 are in the config too: `chronos2_fcst_84` and its two candidates, the twin `lgbm_price_826_slow`, and `backtest.quantile_levels` for the four interval methods (`docs/DECISIONS.md` entries 125, 126 and 135). The fine-tuned model has the entry `chronos2_ft_84` since 2026-12-20: 200 steps, a batch of 256 on H and 32 on Q, a learning rate of 1e-5, LoRA rank 8 and alpha 16, and 84 days of context. Each experiment was trained once for 200 steps (`docs/DECISIONS.md` entries 138 and 142). No epoch is defined: `Chronos2Dataset` is an `IterableDataset` (`chronos/chronos2/dataset.py`, line 86), so the trainer sets `steps_in_epoch` to `max_steps` (`transformers/trainer.py`, line 2554, with `gradient_accumulation_steps=1`), and the logged "epoch 1" is the 200 steps divided by `max_steps`. The 200 steps draw their windows at random, 256 series per step on H and 32 on Q (`docs/MODEL_NOTES.md`, "Chronos-2 LoRA fine-tune", section 2). The entry is copied into both rows of `reports/results/finetune_core.csv` and into its rows of `backtest_core.csv`. The batch and the learning rate of the timing trial are in `docs/DECISIONS.md` entry 123, and the trial wrote no results row | `config/config.yaml`, `models`. Column `model_params` in `reports/results/backtest_core.csv` and `reports/results/finetune_core.csv` |
| Architecture. "Is the model structure (layers, units) fully described or cited?" | Partly. The model IDs and the pinned Hugging Face revisions are in the config: `amazon/chronos-2` and `google/timesfm-2.5-200m-pytorch`. The LightGBM parameters are in the config. Limit: the citation text of the model architectures is not written yet | `config/config.yaml`, `foundation_models` and `models` |
