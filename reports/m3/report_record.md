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

RQ1 holds the five models under `backtest.test_models` in the config: `naive`, `mstl_182`, `lgbm_load_826_slow`, `chronos2_84` and `timesfm25_84`. This part gives their relative MAE per zone, from `reports/results/comparison_core.md`. It then adds two things. The significance test asks if the gap between two models is larger than chance. The error slices show the error on parts of the days. The covariate setting `chronos2_fcst_84` and the twin `lgbm_price_826_slow` belong to RQ2, in part 7.

The validation days are 2026-06-23 to 2026-08-21, 60 days. The test days are 2026-08-22 to 2026-11-19, 90 days. Each of the two commands read the test days once, on 2026-12-18, after the owner's go (`docs/DECISIONS.md` entry 114). The test numbers must not steer any later choice.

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

#### Method

The method, in the sentences of `reports/results/significance_core_validation.md`, "## Method". The test file has the same text.

- The test compares two models on the loss of each delivery day. The loss of a day is the sum of the absolute errors of its market time units, in EUR/MWh.
- d is the loss of the first model of a pair minus the loss of the second, per day. The statistic is the mean of d divided by the square root of its sample variance over the number of days. The variance has n-1 in its divisor and no autocovariance term.
- The p-value is two-sided and comes from the normal distribution. The null hypothesis is that both models have the same expected loss.
- A positive statistic means that the first model has the higher loss, so the second model is better. A negative statistic means that the first model is better.

Every two of the five models form a pair, so there are 10 pairs. The test runs per experiment, zone and pair: 70 tests per experiment and 140 per file. The losses come from `reports/results/daily_core.csv`. A table "Zones with a p-value below 0.05" counts per pair the zones where the p-value is below 0.05. The zone counts for the first model when the statistic is negative, and for the second model when it is positive (the docstring of `count_table` in `src/epf/evaluation/significance.py`).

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

The notes of both files, word for word:

- No p-value is corrected for the number of tests. This file holds 140 tests.
- The normal distribution gives p-values that are a little smaller than Student t with n-1 degrees of freedom.
- The variance has no autocovariance term. The reference model naive uses the price of 7 days before, so the loss differences of a pair with naive can be related over several days, and its p-values can be too small.
- Zones with nearly the same prices are not independent tests.
- The experiments cover the same days, so their tests are not independent of each other.

The lag-1 check. Each file has a table of the lag-1 autocorrelation of d and states a band of 1.96 divided by the square root of the days. A test outside the band does not fit the assumption that the days are unrelated. The share outside the band, from the line under each lag-1 table:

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

Planned for Sun 20 Dec. The material exists since 19 Dec 2026: `docs/MODEL_NOTES.md`, "Chronos-2 with covariates and the price-only twin", and `docs/DECISIONS.md` entries 126 to 128, 133 and 134.

## 8. Prediction intervals

Planned for Sun 20 Dec. The material exists since 19 Dec 2026: `docs/MODEL_NOTES.md`, "Prediction intervals", and `docs/DECISIONS.md` entries 91, 129 to 131 and 135.

## 9. Results for RQ3

Planned for Sun 20 and Mon 21 Dec.

## 10. System

Planned for Sun 20 and Mon 21 Dec.

## 11. Limitations and trade-offs

Planned for Tue 22 Dec. The list to carry is `docs/M3_PLAN.md` §9.

## 12. Sources read

Planned for Tue 22 Dec. Only sources that were really read are listed.

## Appendix A. Reproducibility checklist

The eight items and their wording come from the Student Guide, Appendix A (`data/guides/Capstone_Project_Student_Guide.pdf`, pages 4 and 5). The source paths come from `docs/M3_PLAN.md` §2, rows 15a to 15h. Each path was opened on 2026-12-18 to confirm that it holds what the row says.

| Item | Answer | Where it stands |
|---|---|---|
| Dependencies listed. "Did you provide a requirements.txt or environment.yml file?" | Yes. `requirements.txt` pins 19 packages with exact versions (19 lines with `==`, counted on 2026-12-19), and installs the project's own package in editable mode. Python is 3.12. Limit: only direct packages are pinned. The packages that these bring in are not pinned | `requirements.txt`. README "Environment". `docs/DECISIONS.md` entry 3 |
| Hardware specified. "Did you list the GPU/CPU/RAM used?" | Yes, for the laptop: AMD Ryzen AI 9 HX PRO 370 with 12 cores and 24 threads, AMD Radeon 890M integrated graphics, Windows 11. The backtest runs on the CPU. No GPU run exists. Limit: the RAM figure is 59.6 GB in README "Environment" and 55.65 GB in the PowerShell reading of 18 Dec 2026. The two were not compared by unit. In the results files the rows written before 19 Dec 2026 name 59.6 GB: 350 rows of `backtest_core.csv` and 14 rows of `quantile_core.csv`. The rows written on 19 Dec 2026 name 55.6 GB: 70 rows of `backtest_core.csv` and 98 rows of `quantile_core.csv`. The timing trial printed 55.6 GB too (`docs/DECISIONS.md` entry 123). Why the total changed was not checked | README "Environment", which names the CPU model. Column `hardware` in `reports/results/backtest_core.csv`, which holds the processor family, the cores, the threads, the RAM and the OS, but not the CPU model name. `docs/M3_PLAN.md` §3, row 8 |
| Random seeds. "Did you set and report fixed random seeds?" | Yes. The seed is 42. One helper sets it for the Python and the numpy generators and returns it. LightGBM receives it as its `seed` parameter. Chronos-2 and TimesFM 2.5 pass it to `torch.manual_seed`. Their forecasts draw no random number, so there the seed changes nothing. Every results row holds it: all 420 rows of `backtest_core.csv` and all 112 rows of `quantile_core.csv` have the seed 42 (counted on 2026-12-19) | `config/config.yaml` (`seed`). `src/epf/seed.py`. `src/epf/models/lgbm.py`, `src/epf/models/chronos2.py`, `src/epf/models/timesfm25.py`. Column `seed` in `reports/results/backtest_core.csv` and `reports/results/quantile_core.csv` |
| Data availability. "Is the dataset public? If not, did you explain how to access it?" | Yes. All four sources are free to access. README says that the ENTSO-E API needs registration and a token, and how the token is set. Raw data is not in git. The download commands fetch it again | README "Data sources", "ENTSO-E token" and "Data downloads". Part 2 of this file |
| Splits defined. "Did you clearly state how much data was used for Training, Validation, and Testing?" | Yes. Split by time: test the last 90 days, validation the 60 days before, train the rest. Absolute dates and day counts are in the split table of part 2 | `config/config.yaml` (`splits`). `docs/DECISIONS.md` entry 29. `docs/PROJECT_CONTEXT.md` §4 |
| Preprocessing. "Are the cleaning and normalization steps fully described?" | Yes. The cleaning rules, the tables, the gaps that stay empty and the validation checks are described. No value is filled. The LightGBM features are not scaled (`docs/DECISIONS.md` entry 77). TimesFM 2.5 runs with its option `normalize_inputs: true`, which is set as in the example of the model card (`docs/DECISIONS.md` entry 96) | `docs/DATA_NOTES.md`, "Preprocessing". `config/config.yaml`, `foundation_models.timesfm25` |
| Hyperparameters. "Did you list the specific learning rate, batch size, and epoch count used for your final results?" | Yes, for the five models of Milestone 2 and the models of 19 Dec 2026. Every setting is an entry under `models` in the config and is copied into each results row (column `model_params`). For example `lgbm_load_826_slow`: 400 trees at a learning rate of 0.025 on 826 days. The settings of 19 Dec 2026 are in the config too: `chronos2_fcst_84` and its two candidates, the twin `lgbm_price_826_slow`, and `backtest.quantile_levels` for the four interval methods (`docs/DECISIONS.md` entries 125, 126 and 135). Limit: the fine-tuned model has no setting yet. The batch and the learning rate of the timing trial are in `docs/DECISIONS.md` entry 123, and the trial wrote no results row | `config/config.yaml`, `models`. Column `model_params` in `reports/results/backtest_core.csv` |
| Architecture. "Is the model structure (layers, units) fully described or cited?" | Partly. The model IDs and the pinned Hugging Face revisions are in the config: `amazon/chronos-2` and `google/timesfm-2.5-200m-pytorch`. The LightGBM parameters are in the config. Limit: the citation text of the model architectures is not written yet | `config/config.yaml`, `foundation_models` and `models` |
