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

Planned for Sat 19 Dec.

## 5. Evaluation method

Planned for Sat 19 Dec.

## 6. Results for RQ1

The significance test and the error slices follow today, after their commands have run.

## 7. Results for RQ2

Planned for Sat 19 and Sun 20 Dec.

## 8. Prediction intervals

Planned for Sat 19 and Sun 20 Dec.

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
| Dependencies listed. "Did you provide a requirements.txt or environment.yml file?" | Yes. `requirements.txt` pins 18 packages with exact versions, and installs the project's own package in editable mode. Python is 3.12. Limit: only direct packages are pinned. The packages that these bring in are not pinned | `requirements.txt`. README "Environment". `docs/DECISIONS.md` entry 3 |
| Hardware specified. "Did you list the GPU/CPU/RAM used?" | Yes, for the laptop: AMD Ryzen AI 9 HX PRO 370 with 12 cores and 24 threads, AMD Radeon 890M integrated graphics, Windows 11. The backtest runs on the CPU. No GPU run exists. Limit: the RAM figure is 59.6 GB in README "Environment" and 55.65 GB in the PowerShell reading of 18 Dec 2026. The two were not compared by unit | README "Environment", which names the CPU model. Column `hardware` in `reports/results/backtest_core.csv`, which holds the processor family, the cores, the threads, the RAM and the OS, but not the CPU model name. `docs/M3_PLAN.md` §3, row 8 |
| Random seeds. "Did you set and report fixed random seeds?" | Yes. The seed is 42. One helper sets it for the Python and the numpy generators and returns it. LightGBM receives it as its `seed` parameter. Chronos-2 and TimesFM 2.5 pass it to `torch.manual_seed`. Their forecasts draw no random number, so there the seed changes nothing. Every results row holds it: all 350 rows of `backtest_core.csv` and all 14 rows of `quantile_core.csv` have the seed 42 | `config/config.yaml` (`seed`). `src/epf/seed.py`. `src/epf/models/lgbm.py`, `src/epf/models/chronos2.py`, `src/epf/models/timesfm25.py`. Column `seed` in `reports/results/backtest_core.csv` and `reports/results/quantile_core.csv` |
| Data availability. "Is the dataset public? If not, did you explain how to access it?" | Yes. All four sources are free to access. README says that the ENTSO-E API needs registration and a token, and how the token is set. Raw data is not in git. The download commands fetch it again | README "Data sources", "ENTSO-E token" and "Data downloads". Part 2 of this file |
| Splits defined. "Did you clearly state how much data was used for Training, Validation, and Testing?" | Yes. Split by time: test the last 90 days, validation the 60 days before, train the rest. Absolute dates and day counts are in the split table of part 2 | `config/config.yaml` (`splits`). `docs/DECISIONS.md` entry 29. `docs/PROJECT_CONTEXT.md` §4 |
| Preprocessing. "Are the cleaning and normalization steps fully described?" | Yes. The cleaning rules, the tables, the gaps that stay empty and the validation checks are described. No value is filled. The LightGBM features are not scaled (`docs/DECISIONS.md` entry 77). TimesFM 2.5 runs with its option `normalize_inputs: true`, which is set as in the example of the model card (`docs/DECISIONS.md` entry 96) | `docs/DATA_NOTES.md`, "Preprocessing". `config/config.yaml`, `foundation_models.timesfm25` |
| Hyperparameters. "Did you list the specific learning rate, batch size, and epoch count used for your final results?" | Yes, for the five models of Milestone 2. Every setting is an entry under `models` in the config and is copied into each results row (column `model_params`). For example `lgbm_load_826_slow`: 400 trees at a learning rate of 0.025 on 826 days. Limit: hyperparameters are open for every model of Milestone 3 | `config/config.yaml`, `models`. Column `model_params` in `reports/results/backtest_core.csv` |
| Architecture. "Is the model structure (layers, units) fully described or cited?" | Partly. The model IDs and the pinned Hugging Face revisions are in the config: `amazon/chronos-2` and `google/timesfm-2.5-200m-pytorch`. The LightGBM parameters are in the config. Limit: the citation text of the model architectures is not written yet | `config/config.yaml`, `foundation_models` and `models` |
