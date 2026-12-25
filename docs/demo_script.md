# Demo script, Milestone 2

The script for the demo video of Milestone 2. It has six blocks, one per time slot of `docs/PROJECT_CONTEXT.md` §12, and runs 5 minutes 45 seconds in total. The video is recorded and was submitted with Milestone 2.

## How to use it

- Each block gives the time, what is on the screen, the commands to run, the spoken text in full and its word count.
- The limit is 130 spoken words per minute of a slot. The two slots that run a command, 3 and 5, are written to 120 words per minute, so that the typing and the run time fit.
- Words are counted by a script: every word of the spoken text counts as one, and a hyphen splits a word in two. Numbers are written the way they are spoken, so "zero point four seven" counts as four words.
- Every spoken number stands in the table under its block, with its value and its source. "Run of 2026-11-29" means the output of a command that ran on that day.
- Spoken numbers are rounded so that they can be remembered. The table gives the value behind each.

## The storyline

One message: on one leakage-safe backtest for seven zones, LightGBM with the day-ahead forecasts is the most accurate model, and Chronos-2, which reads prices only and is not fitted on them, comes second.

| Slot | Part of the story | Shown |
|---|---|---|
| 1 | The task and what is compared | README |
| 2 | How the repo is built | Architecture diagram |
| 3 | Why the comparison is fair: the data rules and the leakage rule | Build run, cleaning rules, `cutoff.py` |
| 4 | What the data looks like, and what follows from it | Four EDA figures |
| 5 | The answer | Results table, two figures |
| 6 | What the answer does not cover, and what comes next | Notes and limits |

## Commands of the script

Both commands took under 15 seconds when they were measured on 2026-11-29 in a new clone on the laptop of the README, "Environment".

| Slot | Command | Measured | What it changes |
|---|---|---|---|
| 3 | `.venv\Scripts\python -m epf.data.build_dataset` | 3.9 seconds | It writes the 21 tables under `data/processed/` again. In the clone the 21 built tables were equal to the tables of the working repo |
| 5 | `.venv\Scripts\python -m epf.evaluation.tables --experiment H --split test --models naive mstl_182 lgbm_load_826_slow chronos2_84 timesfm25_84` | 2.3 seconds | Nothing. It only reads `reports/results/backtest_core.csv` |

Do not run a backtest in the recording. A backtest adds rows to `backtest_core.csv`, and two tests then fail until the comparison command is run again. Do not run `python -m epf.eda.driver_figures` either: it took 15.4 seconds, which is over the limit of 15.

## Slot 1: 0:00 to 0:30. Problem, the seven zones, scope

- On screen: `README.md`, from the title to the end of the section "Zones".
- Commands: none.
- Word limit: 65. Words: 65.

Spoken text:

> This project forecasts the day-ahead electricity price for seven European bidding zones: Germany with Luxembourg, France, Spain, and four zones of Sweden. Each forecast is made one day before delivery. One backtest compares five models: a seasonal naive forecast, a statistical model, LightGBM, and two pretrained foundation models, used as they are, Chronos-2 and TimesFM. Each model has one setting for all zones.

| Spoken | Value | Source |
|---|---|---|
| seven zones, four of them in Sweden | DE_LU, FR, ES, SE_1, SE_2, SE_3, SE_4 | `reports/results/comparison_core.md`, line 13 |
| five models | naive, mstl_182, lgbm_load_826_slow, chronos2_84, timesfm25_84 | `reports/results/comparison_core.md`, line 5 |
| one day before delivery | Prices through the end of D-1 | `docs/MODEL_NOTES.md`, "Statistical baseline", section 1 |

## Slot 2: 0:30 to 1:30. Architecture diagram and repo tour

- On screen: `docs/architecture.png`. Then the folder `src/epf/` in the file explorer. Then `config/config.yaml`.
- Commands: none.
- Word limit: 130. Words: 130.

Spoken text:

> This is the architecture. Follow the numbers one to four. Step one downloads the raw files from ENTSO-E and Open-Meteo. Step two, the build, cleans them and writes the modelling tables. Step three is the backtest. For each delivery day the leakage rule cuts the data, and a model sees only what is left. Forecasts and results rows go to files. In step four the table, comparison and figure commands only read those files. The code has the same order: data, EDA, features, models and evaluation. Zones, dates and model settings stand in one config file, so no zone name stands in the code. A command writes the diagram from two lists, with twelve boxes and eleven arrows. A test fails when a command is missing from it.

| Spoken | Value | Source |
|---|---|---|
| the numbers one to four | The four step boxes: "1. Download and check", "2. Build", "3. Backtest" and "4. Compare" | `docs/architecture.md`, "The boxes and their files" |
| twelve boxes and eleven arrows | 12 and 11 | Run of 2026-11-30: the lengths of `NODES` and `EDGES` in `src/epf/architecture.py` |
| a test fails when a command is missing | Every module with a `__main__` guard must stand in a step box. The one exception is `src/epf/architecture.py`, which draws the diagram | `tests/test_architecture.py` |

While you speak, point at the boxes in this order: the four blue step boxes from left to right, each with the orange file box under it, then the white box "Leakage rule and models" above step 3.

## Slot 3: 1:30 to 2:30. Data pipeline run, cleaning rules, leakage rule

- On screen: the terminal. Then `docs/DATA_NOTES.md`, "Cleaning rules". Then the first lines of `src/epf/evaluation/cutoff.py`.
- Commands: `.venv\Scripts\python -m epf.data.build_dataset`
- Word limit: 130, written to 120. Words: 120.

Spoken text:

> I run the build now. It takes about four seconds and writes twenty-one tables, three per zone. The hourly table starts in twenty nineteen. The fifteen-minute table starts in October twenty twenty-five, when the market moved to fifteen-minute prices. The third holds weather forecasts. The last line says: validation passed. No value is filled, clipped or removed. Negative prices and spikes stay, and a gap stays empty. Next, the leakage rule. The forecast for delivery day D is made on the day before. A model gets prices through D minus one, the day-ahead forecasts for D, and actual load only through D minus two. I moved each cut on purpose, and tests failed each time.

| Spoken | Value | Source |
|---|---|---|
| about four seconds | 3.9 seconds | Run of 2026-11-29 in a new clone |
| twenty-one tables, three per zone | 21 tables for 7 zones | Run of 2026-11-29: the build printed 21 table rows. `docs/DATA_NOTES.md`, "Tables" |
| twenty nineteen | First delivery day 2019-01-01 | `docs/DATA_NOTES.md`, "Tables" |
| October twenty twenty-five | First delivery day 2025-10-01 | `docs/DATA_NOTES.md`, "Tables" |
| validation passed | The last printed line is "Validation passed." | Run of 2026-11-29 |
| D minus one | Prices through the end of D-1 | `docs/MODEL_NOTES.md`, "Statistical baseline", section 1 |
| D minus two | Actual load through D-2 | `docs/DATA_NOTES.md`, "Tables" |
| tests failed each time | 55, 18, 19, 5 and 1 tests failed for the five moved cuts | `docs/MODEL_NOTES.md`, "LightGBM features", section 5 |

## Slot 4: 2:30 to 3:30. EDA highlights

- On screen, one figure per finding, in this order: `reports/figures/eda1_price_distribution.png`, `reports/figures/eda1_price_by_hour.png`, `reports/figures/eda1_negative_prices.png`, `reports/figures/eda2_price_vs_drivers.png`.
- Commands: none.
- Word limit: 130. Words: 130.

Spoken text:

> Four findings from the data analysis, on training days only. First, price levels differ. The mean price is about ninety-five euros per megawatt hour in Germany and about thirty-five in the two northern zones of Sweden. So I compare zones on relative error only. Second, every zone has a daily shape, with a morning peak, a midday dip and an evening peak. Third, negative prices are real and growing. Spain had none before twenty twenty-four, and more than six hundred hours in the first half of twenty twenty-six. So I use no log transform and no percentage error. Fourth, the price follows the residual load, the load forecast minus wind and solar. Their rank correlation lies between zero point three nine and zero point five six.

| Spoken | Value | Source |
|---|---|---|
| about ninety-five euros per megawatt hour in Germany | Mean price of DE_LU 94.86 EUR/MWh | Run of 2026-11-29: `python -m epf.eda.price_figures`, "Summary" |
| about thirty-five in the two northern zones of Sweden | Mean price 34.84 in SE_1 and 35.15 in SE_2 | The same run, "Summary" |
| a morning peak, a midday dip and an evening peak | Median price by hour, for example DE_LU: 94.08 at hour 8, 49.16 at hour 13, 109.03 at hour 19 | The same run, "Median price" by hour |
| Spain had none before twenty twenty-four | ES: 0 negative hours in each year from 2019 to 2023, 247 in 2024 | The same run, negative prices, "Hours per year" |
| more than six hundred hours in the first half of twenty twenty-six | ES: 625 negative hours in 2026. The train days end on 2026-06-22 | The same run, negative prices, "Hours per year" |
| between zero point three nine and zero point five six | Rank correlation of the price with the residual load: 0.39 in FR, the lowest, and 0.56 in SE_2, the highest | Run of 2026-11-29: `python -m epf.eda.driver_figures`, "Rank correlation of the price with each input" |

## Slot 5: 3:30 to 5:00. Results

- On screen: the terminal with the printed table. Then `reports/figures/results_relative_mae.png`. Then `reports/figures/results_forecast_week.png`, scrolled from the first zone to the last.
- Commands: `.venv\Scripts\python -m epf.evaluation.tables --experiment H --split test --models naive mstl_182 lgbm_load_826_slow chronos2_84 timesfm25_84`
- Word limit: 195, written to 180. Words: 179.

Spoken text:

> Now the results. This command prints the table for the ninety test days, hourly prices, all seven zones in one table. The measure is the relative MAE: the error of a model divided by the error of the naive forecast, which repeats the price of seven days before. Below one is better than naive, and every model is below one in every zone. LightGBM is first, with a mean of zero point four seven. Only LightGBM also reads the load, wind and solar forecasts. Chronos-2 is second, with zero point five one. It reads prices only, and nothing is fitted on them. TimesFM has zero point five four, the statistical model zero point five seven. The order is the same on the validation days and on fifteen-minute prices. On the validation days the gap between LightGBM and Chronos-2 is not settled: its bootstrap interval holds zero. This figure shows all four tables. This one shows one week of forecasts, with the actual price in black. The calendar picked the week, before any forecast file was opened.

| Spoken | Value | Source |
|---|---|---|
| ninety test days | 90 | `reports/results/comparison_core.md`, line 69 |
| seven days before | The naive forecast is the price 168 hours earlier | Run of 2026-11-29: the checks of the naive backtest in a new clone |
| every model is below one in every zone | The highest value of the four models is 0.7317 | `docs/MODEL_NOTES.md`, "Model comparison", section 5 |
| zero point four seven | 0.4716, `lgbm_load_826_slow`, mean | `reports/results/comparison_core.md`, line 35 |
| zero point five one | 0.5080, `chronos2_84`, mean | `reports/results/comparison_core.md`, line 36 |
| zero point five four | 0.5390, `timesfm25_84`, mean | `reports/results/comparison_core.md`, line 37 |
| zero point five seven | 0.5666, `mstl_182`, mean | `reports/results/comparison_core.md`, line 38 |
| the order is the same | The same order of the four models in all four tables | `reports/results/comparison_core.md`, lines 15 to 18, 25 to 28, 35 to 38 and 45 to 48 |
| its bootstrap interval holds zero | The interval reaches from -0.0546 to +0.0038 | `docs/MODEL_NOTES.md`, "Chronos-2 zero-shot", "In short" |
| one week | 2026-08-24 to 2026-08-30 | `docs/MODEL_NOTES.md`, "Model comparison", section 4 |

## Slot 6: 5:00 to 5:45. What failed, trade-offs, next steps

- On screen: `docs/MODEL_NOTES.md`, "LightGBM", section 12, "Quantile forecasts". Then `reports/results/comparison_core.md`, "Notes".
- Commands: none.
- Word limit: 97. Words: 97.

Spoken text:

> What did not work. The prediction intervals of LightGBM are too narrow: the ninety percent interval held about seventy-five percent of the prices. Weather features did not clearly help LightGBM, and the frozen model does not use them. ENTSO-E had not published three zone-days of prices when I froze the data, so it ends on the nineteenth of November. The trade-offs: one setting per model for all zones, and sixty validation days from one summer, so close results are ties. Next come Chronos-2 with covariates, better intervals, significance tests and the dashboard.

| Spoken | Value | Source |
|---|---|---|
| the ninety percent interval held about seventy-five percent | Coverage 0.7538 on experiment H | `docs/MODEL_NOTES.md`, "LightGBM", "In short" and section 12. DECISIONS entry 91 |
| weather features did not clearly help | Three comparisons with and without weather, each "not settled" | `docs/MODEL_NOTES.md`, "LightGBM", section 8. DECISIONS entry 88 |
| three zone-days | DE_LU 2026-11-20 and 2026-11-21, FR 2026-11-21 | `docs/DATA_NOTES.md`, "Period and splits". DECISIONS entry 29 |
| the nineteenth of November | `DATA_END` is 2026-11-19 | `docs/DATA_NOTES.md`, "Period and splits" |
| sixty validation days from one summer | 60 days, 2026-06-23 to 2026-08-21 | `reports/results/comparison_core.md`, line 72 |
| close results are ties | The best settings of each model lie inside the noise of 60 days | `docs/MODEL_NOTES.md`, "In short" of each model section |
| next steps | Chronos-2 with covariates, intervals, Diebold-Mariano tests, dashboard | `docs/PROJECT_CONTEXT.md` §10. `docs/MODEL_NOTES.md`, "Model comparison", section 6. `docs/PROGRESS.md`, blockers of 2026-11-26 |
