# Model notes

Measured results of the models: what was run, on which days, with which settings, what came out and what it cost. The reasons for each choice are in [DECISIONS.md](DECISIONS.md). This file holds the numbers.

Every number here comes from `reports/results/backtest_core.csv` or from the printed output of a command named beside it. Blocks in a fixed-width font are printed output, copied as it was.

Milestone 1 approved DE_LU, FR and ES only. SE_1 to SE_4 were added on 19 Nov 2026 and made core zones on 24 Nov 2026 (DECISIONS entries 1 and 59). SE_1 and SE_2 are near-duplicates (entry 48), so seven zones are not seven independent results. MAE and RMSE are in EUR/MWh. Zones differ several-fold in price level, so zones are compared on relative MAE only.

## Statistical baseline: `mstl_182`

### In short

- The statistical baseline is `mstl_182`: `MSTL(season_length=[24, 168], trend_forecaster=AutoETS(model="AZN"))` from `statsforecast` 2.1.1, fitted on the prices of the 182 days before the delivery day. It reads the price history only.
- It was chosen on 25 Nov 2026 from 15 settings of AutoARIMA, AutoETS and MSTL. All 15 ran on the 60 validation days of experiment H for all seven zones. The rule was fixed before the runs: the lowest mean relative MAE over the seven zones wins.
- The three best settings, MSTL on 91, 182 and 364 days, are a tie inside the noise of 60 days. `mstl_182` won by the rule, not by a clear margin.
- The owner approved the frozen setting on 25 Nov 2026 and confirmed on 26 Nov 2026, after the test run, that `mstl_182` stays the baseline.
- Mean relative MAE over the seven zones: 0.6887 on validation H, 0.6831 on validation Q, 0.5666 on test H and 0.5691 on test Q.
- Time: the 14 queued validation commands took 3 hours 47 minutes. The validation run on experiment Q took 2 hours 57 minutes. The one test run took 4 hours 44 minutes.

### 1. How a forecast is measured

**The backtest.** Every model runs through `python -m epf.evaluation.backtest`. For each delivery day D and zone it makes one forecast per market time unit of D. The model receives prices only up to 00:00 Europe/Berlin on D, so through the end of D-1 (DECISIONS entry 51). The statistical models read nothing but these prices.

**The days.**

| Split | Delivery days | Days | Hours per zone (H) | Quarter-hours per zone (Q) |
|---|---|---|---|---|
| Train | 2019-01-01 to 2026-06-22 (H), 2025-10-01 to 2026-06-22 (Q) | 2730 and 265 | | |
| Validation | 2026-06-23 to 2026-08-21 | 60 | 1440 | 5760 |
| Test | 2026-08-22 to 2026-11-19 | 90 | 2161 | 8644 |

The test days hold the 25-hour day 2026-10-25. The validation days hold no clock change.

**Fit and forecast.** A model is fitted on the first scored day and then every 7th delivery day. That is 9 fits per zone on the validation days, so 63 fits and 420 forecasts in one run of seven zones, and 13 fits per zone on the test days. The fit uses the `history_days` calendar days of prices that end at the price cut. On every day the forecast applies the fitted model to the window that ends at that day's price cut, with `forward` (entry 63).

**The metrics.** With e as the actual price minus the forecast:

- MAE is the mean of |e| over all market time units of one zone, experiment and split.
- RMSE is the root of the mean of e².
- Relative MAE is the MAE of the model divided by the MAE of the seasonal naive forecast on the same market time units. The naive forecast is the price at the same local time 7 days before (entries 52 and 53). A value below 1 beats the naive forecast.
- "Mean" in a table is the plain mean of the seven zone values.

**The checks of every run.** The number of scored days, the number of market time units, no empty forecast, and every forecast is a finite number. A run with a failed check writes nothing.

**Time and memory.** "Day loop" is `wall_seconds` of the results file: the time around the loop over the delivery days of one zone, with the cuts, the fits and the forecasts, and without reading the table or writing results. "Command, start to end" is the wall clock of the whole command, read from the log of the run queue. It also holds the naive reference, the reading and the writing. Peak memory is the highest working set of the process (entry 55).

**The machine.** {{hardware}} Python 3.12.10, `statsforecast` 2.1.1, seed 42. No GPU is used.

**Where the results are.** `reports/results/backtest_core.csv` holds 154 rows: one per run, zone and experiment. `reports/results/daily_core.csv` holds the losses per delivery day. The forecasts per market time unit are under `data/forecasts/{model}/{experiment}/{split}/{ZONE}.parquet`, which git ignores.

### 2. Season lengths, measured on train days

Measured on 25 Nov 2026 before any model ran, on train days only. Autocorrelation at chosen lags, an MSTL decomposition, and an ADF test. Strength is 1 minus the variance of the remainder over the variance of the component plus the remainder.

```
{{season_evidence}}
```

What it shows:

- No zone has a gap or an empty price. Prices at or below zero occur in every zone, so no transform that needs positive prices can be used.
- The daily season is clear in DE_LU, FR, ES, SE_3 and SE_4: strength 0.46 to 0.80, with the autocorrelation peaking at lag 24 or 96.
- The daily season is weak in SE_1 and SE_2: strength 0.20 to 0.23. On the hourly table the autocorrelation at lag 24 is not above lag 23.
- The weekly season is weaker everywhere: strength 0.22 to 0.38.
- The ADF test rejects a unit root at the 5% level in every zone on these windows.

So season lengths of 24 and 168 hours, and 96 and 672 quarter-hours, are backed for five zones and weak for the two northern Swedish zones. One setting serves all zones (entry 59).

### 3. Timing before the runs

One fit and one forecast between two fits per candidate, on train days, to size the comparison. "forward" is the forecast on the window one day later.

DE_LU, both experiments, 25 Nov 2026:

```
{{timing_first}}
```

Second round: ETS with fixed forms, the default ARIMA search in two more zones, and three faster ARIMA searches. "small" is `max_p=2, max_q=2, max_P=1, max_Q=1`, where the defaults are 5, 5, 2 and 2:

```
{{timing_second}}
```

ETS with the form `AZA` and a season of 96 on the 15-minute train prices of DE_LU:

```
  28 days   2688 values  fit    1.61 s  forward  0.00 s  ETS(A,Ad,A)  forecast 42.52 to 236.99
  56 days   5376 values  fit    3.24 s  forward  0.00 s  ETS(A,Ad,A)  forecast 38.82 to 229.74
  91 days   8736 values  fit    4.94 s  forward  0.00 s  ETS(A,Ad,A)  forecast 39.03 to 229.80
 182 days  17472 values  fit    9.88 s  forward  0.00 s  ETS(A,Ad,A)  forecast 38.40 to 229.76
```

What it shows:

- Fully automatic ETS (`AZZ`) chooses no season: `ETS(A,N,N)` in DE_LU, FR and SE_1. Its forecast is one flat value for the whole day. Its AICc is lower than with a season (18517 against 19324 in DE_LU at 56 days), because the criterion scores one step ahead. So the ETS candidates fix the additive season (`AZA`), and one `AZZ` setting stays in the comparison as the record of this.
- The default ARIMA search takes 27 to 39 seconds per fit on 28 days and 277 seconds on 56 days. So the default search runs on 28 days only, and a smaller search runs on 28, 56 and 91 days.
- `approximation=True` is faster but printed 243 "possible convergence problem" warnings in these six fits. It is not used.
- On the 15-minute table one default ARIMA fit took 1034 seconds. A comparison of all settings on experiment Q was not affordable.

### 4. What `forward` does between two fits

Read from the installed source of `statsforecast` 2.1.1:

- ARIMA: the orders stay, and the coefficients are passed as fixed values.
- ETS: the form, the smoothing parameters and the initial state stay.
- MSTL: the window is decomposed again, and only the fitted trend model stays.

Checked on DE_LU train days, 56 days of history. The columns are the largest absolute difference between two forecasts:

```
{{forward_checks}}
```

- `forward` on the fit window gives exactly the forecast of `predict`, so the model has one code path.
- A second fit on the same window gives the same forecast.
- The last two columns show how much a forecast moves when the window starts one hour earlier, or at the same point as the fit.

### 5. The 15 settings

| Name | Model | History days |
|---|---|---|
| `ets_28`, `ets_56`, `ets_91`, `ets_182`, `ets_364` | `AutoETS(season_length=24, model="AZA")` | 28, 56, 91, 182, 364 |
| `ets_auto_56` | `AutoETS(season_length=24, model="AZZ")` | 56 |
| `mstl_28`, `mstl_56`, `mstl_91`, `mstl_182`, `mstl_364` | `MSTL(season_length=[24, 168], trend_forecaster=AutoETS(model="AZN"))` | 28, 56, 91, 182, 364 |
| `arima_28` | `AutoARIMA(season_length=24)`, default search | 28 |
| `arima_small_28`, `arima_small_56`, `arima_small_91` | `AutoARIMA(season_length=24, max_p=2, max_q=2, max_P=1, max_Q=1)` | 28, 56, 91 |

- Each setting is an entry under `models` in `config/config.yaml`, and its settings are copied into every results row.
- History lengths are whole weeks. No history above 364 days was tried, and ARIMA none above 91.
- No Box-Cox argument is set. Every ETS form has an additive error, so no multiplicative form can be chosen (entry 62).
- The owner approved the 15 settings and the rule on 25 Nov 2026, before any full run.

### 6. The rule

Fixed before the runs: the winner is the setting with the lowest mean relative MAE over the seven zones on the validation days of experiment H, among the settings whose run passes every check. Run time is reported and does not decide.

### 7. Validation results, experiment H

60 validation days, 1440 hours per zone, runs of 25 Nov 2026. Every run passed every check. The rows are sorted by the mean. SE_1 to SE_4 were added after Milestone 1, which approved DE_LU, FR and ES only.

Relative MAE:

{{validation_relative}}

MAE in EUR/MWh:

{{validation_mae}}

RMSE in EUR/MWh:

{{validation_rmse}}

Time and memory. "Day loops per fit" is the sum of the day loops divided by the 63 fits of a run, with the forecasts in it. The naive row is the run of 24 Nov 2026.

{{validation_cost}}

- The 14 queued commands ran from 12:08:35 to 15:55:56 local time, 227.3 minutes in all. `ets_28` ran before the queue as a first check and its command time was not recorded.
- The day loops of the 15 settings sum to 13588 seconds.
- ARIMA is slow and uneven: the day loop of `arima_28` took 369 seconds in its fastest zone and 1578 in its slowest.

By the rule the winner is `mstl_182`.

### 8. How firm the choice is

Printed by a script that reads `daily_core.csv` and the saved forecasts. The bootstrap draws whole validation days with replacement, 2000 times with seed 42, and computes the mean relative MAE over the seven zones for each draw.

```
{{qa_comparison}}
```

- The top three are a tie. The intervals of `mstl_364` and `mstl_91` against `mstl_182` both hold zero. `mstl_182` is first in the first 30 days, and `mstl_91` is first in the last 30 days.
- MSTL against ARIMA is not settled on 60 days: the interval of `arima_28` holds zero. `mstl_56` and `ets_56` are behind `mstl_182`.
- The zones disagree. An MSTL setting is best in DE_LU, FR, ES and SE_3. An `arima_small` setting is best in SE_1, SE_2 and SE_4. SE_1 and SE_2 are the zones with the weakest daily season.
- Without SE_2 the order of the top three is the same: 0.6924, 0.6933 and 0.6944.

**Why not `mstl_364`.** Its mean is 0.6901 against 0.6887, so it lost by the rule with a gap of 0.0014. In DE_LU, FR, ES, SE_3 and SE_4 the two settings give the same relative MAE to three decimals, and their forecasts differ by at most 0.06 EUR/MWh there. The whole gap comes from SE_1 and SE_2, where `mstl_364` is worse by 0.0056 and 0.0040. Why the longer history hurts in those two zones was not looked into. `mstl_364` also takes 1315 seconds against 566, and on experiment Q it would get only 265 to 324 days, because the 15-minute table starts on 2025-10-01. Neither of these two points decided the choice.

### 9. Checks of the comparison

The same numbers on a second run. DE_LU was run twice in memory for one setting of each family, and nothing was written:

```
{{run_twice}}
```

Further checks, all on 25 Nov 2026:

- The MAE and the relative MAE of all 105 rows were computed again from the forecast files, without the metric code of the backtest. The largest relative difference to the saved rows is 0.0e+00 (first block of the output above).
- No forecast lies outside the validation days, every zone has 1440 forecasts per setting, and every actual price equals the processed table.
- The `naive_mae` of every row equals the saved naive row of its zone.
- Leakage. The lowest relative MAE of any setting in any zone is 0.6434. The published per-hour LightGBM values are about 0.42 to 0.48 (PROJECT_CONTEXT §7). A price-only model that beat them would be a leakage alarm. None comes near.
- The tests move the price cut on purpose: with the cut one day too late, 23 tests failed, 6 of them tests of the statistical models.

### 10. Experiment Q, validation

`mstl_182` with the same config entry, where the seasons are 96 and 672 quarter-hours. No other setting ran on experiment Q (entry 66). Every check passed. SE_1 to SE_4 were added after Milestone 1.

{{mstl_182_validation_Q}}

- The day loops sum to 10603 seconds, 176.7 minutes. The command ran from 16:06:29 to 19:03:16 local time on 25 Nov 2026.
- That is about 19 times the 566 seconds of experiment H, because `forward` decomposes a window of 17472 values again on every delivery day.

For comparison, `mstl_182` on experiment H validation:

{{mstl_182_validation_H}}

### 11. Test run

Run once, on 25 Nov 2026 from 19:04:39 to 23:48:15 local time, from commit `31bfb35`, after the frozen setting was committed and the owner said yes (entry 67). 90 test days. Every check passed in all 14 runs. No other candidate has seen the test days. SE_1 to SE_4 were added after Milestone 1.

Experiment H:

{{mstl_182_test_H}}

Experiment Q:

{{mstl_182_test_Q}}

- The day loops sum to 1048 seconds on H and 15960 seconds on Q, 17007 seconds in all. The command took 283.6 minutes.
- The peak memory was 249 MB.

Checks after the run:

- The `naive_mae` of all 14 new rows equals the MAE of the saved naive test rows.
- `git diff` showed 14 added lines in `backtest_core.csv` and 1260 in `daily_core.csv`, and no removed line.
- Three DE_LU forecasts were made again from a table that holds no row from the price cut of the day on:

```
   fit day 2026-08-22, delivery day 2026-08-22: 24 hours, last price seen 2026-08-21 21:00:00+00:00, largest difference to the saved forecast 0.00e+00
   fit day 2026-10-24, delivery day 2026-10-25: 25 hours, last price seen 2026-10-24 21:00:00+00:00, largest difference to the saved forecast 0.00e+00
   fit day 2026-10-24, delivery day 2026-10-29: 24 hours, last price seen 2026-10-28 22:00:00+00:00, largest difference to the saved forecast 0.00e+00
```

**Why the test values are lower than the validation values.** On experiment H the mean relative MAE fell from 0.6887 to 0.5666. The model did not get more accurate: its mean MAE rose from 20.33 to 30.09. The naive forecast got much worse: its mean MAE rose from 29.63 to 54.83. So the ratio fell because the price of 7 days before was a poor forecast in the autumn. The DE_LU value of 0.4831 is above the published LightGBM value of about 0.42 for that zone, and the Swedish values of 0.51 to 0.65 are above the published 0.43 to 0.48. These published values are for another period.

### 12. Run time: estimate against measured

The estimates came from the single timed fits of section 3.

| Part | Estimate | Measured, command start to end |
|---|---|---|
| ETS settings | about 4 minutes for 6 | 4.6 minutes for 5. `ets_28` was not recorded, and its day loops took 5.7 seconds |
| 5 MSTL settings | about 32 minutes | 41.6 minutes |
| `arima_28` | about 35 minutes | 87.6 minutes |
| 3 `arima_small` settings | about 66 minutes | 93.6 minutes |
| All 14 queued commands | about 2.3 hours for all 15 | 227.3 minutes, which is 3 hours 47 minutes |
| `mstl_182` on experiment Q, validation | about 2 hours, later about 2.5 hours | 176.8 minutes |
| `mstl_182` on the test days, H and Q | about 3.5 hours, later about 4.6 hours | 283.6 minutes |

- The ARIMA estimates were too low by a factor of 1.4 to 2.5. One timed fit on one zone and one window does not stand for 63 fits: the search takes a different time on every window.
- The MSTL estimates were too low by a factor of about 1.3.
- For the next models, time one whole zone before estimating a run.

### 13. Limits

- The winner was picked among 15 settings on the same 60 days, so its validation value of 0.6887 is somewhat optimistic. The 60 days are one summer.
- The top three settings cannot be told apart on 60 days.
- The models count steps, not clock hours. After the clock change of 2026-10-25 the daily pattern sits one step off until the model has adapted. The error of those days was not looked at separately.
- The setting was chosen on the hourly table and not tuned on the 15-minute table.
- The baseline uses no load, wind, solar or weather input.
- The forms that the models chose in each fit, such as the ARIMA orders, were not saved.
- The test numbers are known from now on. They must not steer any later choice.

### 14. How to run it again

```
.venv\Scripts\python -m epf.data.build_dataset
.venv\Scripts\python -m epf.evaluation.backtest --model mstl_182 --split validation --experiment H
.venv\Scripts\python -m epf.evaluation.backtest --model mstl_182 --split validation --experiment Q
```

- Any of the 15 names of section 5 can stand in place of `mstl_182`. A run adds rows to `backtest_core.csv` and replaces the rows of the same model, experiment, split and zone in `daily_core.csv`.
- Do not run `--split test` again. The test run of `mstl_182` was done once, and the 14 other settings are refused there.
- The season evidence, the timing and the checks of sections 2, 3, 4, 8 and 9 were made with scripts outside the repo. Their printed output is in this file.

The commits of 25 Nov 2026:

| Commit | What it holds |
|---|---|
| `6776034` | `statsforecast` 2.1.1 pinned |
| `6f7424b` | `--experiment`, a history length per model entry, the finite check |
| `c98dd38` | `src/epf/models/stats.py` and its tests |
| `2a4e95a` | the 15 settings in the config |
| `9cb1983` | the validation rows of the 15 settings, experiment H |
| `bdf41d5` | `backtest.statistical_baseline: mstl_182` |
| `8ce11f9` | the validation rows of `mstl_182`, experiment Q |
| `31bfb35` | `mstl_182` added to `backtest.test_models` |
| `ab6d1ec` | the test rows of `mstl_182` |
| `59ff2fb` | DECISIONS entries 62 to 67, README, PROJECT_CONTEXT, PROGRESS |
