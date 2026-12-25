# Model notes

Measured results of the models: what was run, on which days, with which settings, what came out and what it cost. The reasons for each choice are in [DECISIONS.md](DECISIONS.md). This file holds the numbers.

Every number here comes from `reports/results/backtest_core.csv` or from the printed output of a command named beside it. Blocks in a fixed-width font are printed output, copied as it was.

SE_1 and SE_2 are near-duplicates (DECISIONS entry 48), so seven zones are not seven independent results. MAE and RMSE are in EUR/MWh. Zones differ several-fold in price level, so zones are compared on relative MAE only.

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

**The machine.** All runs were made on one laptop. The results rows name it as `AMD64 Family 26 Model 36 Stepping 0, AuthenticAMD | 12 cores, 24 threads | 59.6 GB RAM | Windows 11`. Python 3.12.10, `statsforecast` 2.1.1, seed 42. No GPU is used.

**Where the results are.** `reports/results/backtest_core.csv` holds 154 rows: one per run, zone and experiment. `reports/results/daily_core.csv` holds the losses per delivery day. The forecasts per market time unit are under `data/forecasts/{model}/{experiment}/{split}/{ZONE}.parquet`, which git ignores.

### 2. Season lengths, measured on train days

Measured on 25 Nov 2026 before any model ran, on train days only. Autocorrelation at chosen lags, an MSTL decomposition, and an ADF test. Strength is 1 minus the variance of the remainder over the variance of the component plus the remainder.

```
===== experiment H: train days, season lengths 24 and 168 =====
train period 2018-12-31 23:00:00+00:00 to 2026-06-22 21:00:00+00:00 UTC, step 0 days 01:00:00
zone     rows empty gaps    <=0       min       max
DE_LU   65519     0    0   2537   -500.00    936.28
FR      65519     0    0   2146   -496.86   2987.78
ES      65519     0    0   2430    -15.00    700.00
SE_1    65519     0    0   1846    -74.11    590.00
SE_2    65519     0    0   2159    -60.04    590.00
SE_3    65519     0    0   1718    -60.04    799.97
SE_4    65519     0    0   1666    -60.04    799.97

autocorrelation, all train days
zone       12     23     24     25     48    144    167    168    169    192    336   five highest local peaks (lag)
DE_LU   0.817  0.868  0.877  0.859  0.802  0.774  0.781  0.793  0.779  0.758  0.741   [24, 12, 48, 168, 144]
FR      0.890  0.915  0.921  0.911  0.877  0.855  0.859  0.866  0.857  0.835  0.806   [24, 12, 48, 168, 72]
ES      0.828  0.904  0.914  0.899  0.862  0.814  0.811  0.822  0.811  0.797  0.773   [24, 48, 72, 12, 168]
SE_1    0.791  0.782  0.781  0.770  0.658  0.551  0.540  0.544  0.541  0.515  0.422   [23, 47, 72, 96, 120]
SE_2    0.781  0.764  0.763  0.752  0.637  0.537  0.522  0.526  0.523  0.500  0.404   [23, 47, 72, 96, 120]
SE_3    0.632  0.770  0.782  0.759  0.639  0.608  0.627  0.641  0.624  0.586  0.556   [24, 168, 48, 10, 144]
SE_4    0.679  0.767  0.780  0.754  0.641  0.595  0.601  0.618  0.601  0.576  0.536   [24, 11, 48, 168, 72]

autocorrelation, last 364 train days
zone       12     23     24     25     48    144    167    168    169    192    336   five highest local peaks (lag)
DE_LU   0.198  0.615  0.659  0.591  0.498  0.471  0.448  0.490  0.441  0.460  0.462   [24, 48, 168, 144, 336]
FR      0.395  0.675  0.709  0.655  0.557  0.469  0.423  0.458  0.417  0.402  0.385   [24, 48, 72, 144, 120]
ES      0.171  0.784  0.825  0.770  0.717  0.616  0.587  0.629  0.583  0.582  0.571   [24, 48, 72, 96, 168]
SE_1    0.772  0.717  0.714  0.697  0.524  0.433  0.405  0.409  0.403  0.388  0.383   [23, 48, 72, 96, 120]
SE_2    0.763  0.704  0.701  0.684  0.511  0.425  0.396  0.400  0.395  0.384  0.381   [23, 48, 72, 96, 120]
SE_3    0.607  0.657  0.672  0.631  0.448  0.426  0.437  0.462  0.437  0.409  0.436   [24, 11, 168, 48, 336]
SE_4    0.485  0.625  0.648  0.599  0.442  0.417  0.434  0.465  0.433  0.413  0.429   [24, 12, 168, 48, 336]

MSTL with periods 24 and 168, and ADF with 168 lags, last 364 train days
zone    strength 24  strength 168  trend  ADF stat       p
DE_LU         0.672         0.333  0.369     -4.94  0.0000
FR            0.615         0.266  0.580     -4.05  0.0012
ES            0.797         0.343  0.707     -3.54  0.0071
SE_1          0.214         0.230  0.710     -3.43  0.0101
SE_2          0.201         0.219  0.699     -3.39  0.0111
SE_3          0.463         0.358  0.617     -3.51  0.0077
SE_4          0.539         0.357  0.543     -3.76  0.0034

===== experiment Q: train days, season lengths 96 and 672 =====
train period 2025-09-30 22:00:00+00:00 to 2026-06-22 21:45:00+00:00 UTC, step 0 days 00:15:00
zone     rows empty gaps    <=0       min       max
DE_LU   25440     0    0   1603   -499.99    544.75
FR      25440     0    0   2409   -498.65    291.10
ES      25440     0    0   3486    -10.00    250.00
SE_1    25440     0    0    432    -94.59    417.76
SE_2    25440     0    0    742    -11.68    471.97
SE_3    25440     0    0    529    -14.49    518.28
SE_4    25440     0    0    585    -15.59    519.08

autocorrelation, all train days
zone       48     95     96     97    192    576    671    672    673    768   1344   five highest local peaks (lag)
DE_LU   0.176  0.625  0.640  0.619  0.486  0.457  0.446  0.461  0.445  0.431  0.422   [96, 192, 672, 576, 768]
FR      0.405  0.674  0.687  0.668  0.547  0.448  0.414  0.426  0.412  0.371  0.346   [96, 192, 288, 480, 576]
ES      0.265  0.816  0.820  0.812  0.717  0.578  0.579  0.584  0.578  0.544  0.532   [96, 192, 288, 384, 672]
SE_1    0.744  0.693  0.695  0.687  0.495  0.399  0.370  0.374  0.370  0.347  0.359   [25, 29, 92, 96, 73]
SE_2    0.737  0.681  0.684  0.676  0.488  0.397  0.365  0.368  0.364  0.348  0.353   [29, 92, 96, 73, 79]
SE_3    0.539  0.628  0.633  0.621  0.399  0.367  0.399  0.405  0.399  0.354  0.388   [96, 44, 40, 31, 672]
SE_4    0.416  0.605  0.611  0.598  0.397  0.361  0.404  0.411  0.404  0.366  0.386   [96, 44, 672, 192, 1344]

last 364 train days: skipped, the train set of experiment Q is shorter

MSTL with periods 96 and 672, and ADF with 672 lags, last 265 train days
zone    strength 96  strength 672  trend  ADF stat       p
DE_LU         0.660         0.343  0.353     -4.35  0.0004
FR            0.592         0.251  0.571     -3.36  0.0125
ES            0.780         0.316  0.731     -2.93  0.0421
SE_1          0.234         0.245  0.694     -2.98  0.0369
SE_2          0.221         0.229  0.686     -2.98  0.0364
SE_3          0.471         0.375  0.573     -3.05  0.0307
SE_4          0.534         0.367  0.488     -3.39  0.0114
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
first call of the session (ets, 28 days): 0.12 s

===== DE_LU experiment H, 65519 train values, season 24 =====
family days values    fit s forward s   fc min   fc max nan  form
ets      28    672     0.08      0.00   156.01   156.01   0  ETS(A,N,N)
ets      56   1344     0.17      0.00   156.01   156.01   0  ETS(A,N,N)
ets      91   2184     0.27      0.00   156.01   156.01   0  ETS(A,N,N)
ets     182   4368     0.56      0.00   156.01   156.01   0  ETS(A,N,N)
ets     364   8736     2.12      0.00   156.01   156.01   0  ETS(A,N,N)
mstl     28    672     0.14      0.13    45.19   213.74   0  trend ETS(A,N,N)
mstl     56   1344     0.27      0.26    58.82   215.75   0  trend ETS(A,N,N)
mstl     91   2184     0.44      0.43    63.46   220.04   0  trend ETS(A,N,N)
mstl    182   4368     0.89      0.86    63.48   221.41   0  trend ETS(A,N,N)
mstl    364   8736     1.78      1.74    63.49   221.41   0  trend ETS(A,N,N)
arima    28    672    39.34      0.01    21.88   211.86   0  ARIMA(3,0,1)(0,1,1)[24] coef ['ar1', 'ar2', 'ar3', 'ma1', 'sma1']
arima    56   1344   277.39      0.07    20.13   212.37   0  ARIMA(1,0,4)(2,1,0)[24] coef ['ar1', 'ma1', 'ma2', 'ma3', 'ma4', 'sar1', 'sar2']
arima    91   2184   313.25      0.06    21.89   215.27   0  ARIMA(1,0,4)(2,1,0)[24] coef ['ar1', 'ma1', 'ma2', 'ma3', 'ma4', 'sar1', 'sar2']
arima: a fit took more than 300 s, longer histories are not timed

===== DE_LU experiment Q, 25440 train values, season 96 =====
family days values    fit s forward s   fc min   fc max nan  form
mstl     28   2688     2.12      2.25    42.84   231.03   0  trend ETS(A,N,N)
mstl     56   5376     4.27      4.20    58.00   237.74   0  trend ETS(A,Ad,N)
mstl     91   8736     6.91      6.79    63.36   243.04   0  trend ETS(A,Ad,N)
mstl    182  17472    13.68     13.36    63.36   244.27   0  trend ETS(A,Ad,N)
ets      28   2688     1.62      0.00   126.59   144.47   0  ETS(A,Ad,N)
ets      56   5376     3.15      0.00   126.30   144.42   0  ETS(A,Ad,N)
arima    28   2688  1034.24      0.99    18.78   251.54   0  ARIMA(0,0,0)(1,1,0)[96] coef ['sar1']
arima: a fit took more than 300 s, longer histories are not timed
```

Second round: ETS with fixed forms, the default ARIMA search in two more zones, and three faster ARIMA searches. "small" is `max_p=2, max_q=2, max_P=1, max_Q=1`, where the defaults are 5, 5, 2 and 2:

```
setting                      zone   days    fit s    fwd s   fc min   fc max nan  form
ets ANN                      DE_LU    28     0.00     0.00   156.01   156.01   0  ETS(A,N,N) aicc 8762
ets ANN                      DE_LU    56     0.00     0.00   156.01   156.01   0  ETS(A,N,N) aicc 18517
ets ANN                      DE_LU    91     0.00     0.00   156.01   156.01   0  ETS(A,N,N) aicc 31057
ets ANN                      DE_LU   182     0.00     0.00   156.01   156.01   0  ETS(A,N,N) aicc 63374
ets ANN                      DE_LU   364     0.01     0.00   156.01   156.01   0  ETS(A,N,N) aicc 133374
ets ANA                      DE_LU    28     0.03     0.00    56.57   221.06   0  ETS(A,N,A) aicc 9091
ets ANA                      DE_LU    56     0.05     0.00    53.92   221.93   0  ETS(A,N,A) aicc 19324
ets ANA                      DE_LU    91     0.08     0.00    57.64   239.10   0  ETS(A,N,A) aicc 32230
ets ANA                      DE_LU   182     0.17     0.00    32.35   246.94   0  ETS(A,N,A) aicc 65798
ets ANA                      DE_LU   364     0.67     0.00    24.49   244.82   0  ETS(A,N,A) aicc 136269
ets AZA                      DE_LU    28     0.08     0.00    56.57   221.06   0  ETS(A,N,A) aicc 9091
ets AZA                      DE_LU    56     0.16     0.00    53.92   221.93   0  ETS(A,N,A) aicc 19324
ets AZA                      DE_LU    91     0.25     0.00    57.64   239.10   0  ETS(A,N,A) aicc 32230
ets AZA                      DE_LU   182     0.53     0.00    32.35   246.94   0  ETS(A,N,A) aicc 65798
ets AZA                      DE_LU   364     2.05     0.00    24.49   244.82   0  ETS(A,N,A) aicc 136269
ets AZZ                      DE_LU    28     0.09     0.00   156.01   156.01   0  ETS(A,N,N) aicc 8762
ets AZZ                      DE_LU    56     0.17     0.00   156.01   156.01   0  ETS(A,N,N) aicc 18517
ets AZZ                      DE_LU    91     0.28     0.00   156.01   156.01   0  ETS(A,N,N) aicc 31057
ets AZZ                      DE_LU   182     0.56     0.00   156.01   156.01   0  ETS(A,N,N) aicc 63374
ets AZZ                      DE_LU   364     2.12     0.00   156.01   156.01   0  ETS(A,N,N) aicc 133374
ets AZZ                      FR       56     0.18     0.00   143.56   143.56   0  ETS(A,N,N) aicc 17927
ets AZA                      FR       56     0.16     0.00    47.57   171.63   0  ETS(A,N,A) aicc 18642
ets AZZ                      SE_1     56     0.18     0.00     5.54     5.54   0  ETS(A,N,N) aicc 15740
ets AZA                      SE_1     56     0.17     0.00    -4.02    15.17   0  ETS(A,N,A) aicc 16798
arima default                FR       28    34.39     0.02    16.74   150.12   0  ARIMA(1,0,1)(0,1,2)[24]
arima default                SE_1     28    26.80     0.01     4.69     6.92   0  ARIMA(1,1,1)(2,0,0)[24]
arima approximation          DE_LU    28     2.00     0.01    21.65   203.44   0  ARIMA(5,0,2)(1,1,1)[24]
arima approximation          DE_LU    56    29.47     0.04    18.22   211.05   0  ARIMA(4,0,1)(2,1,0)[24]
arima approximation          DE_LU    91    71.53     0.06    24.06   217.42   0  ARIMA(4,0,2)(2,1,0)[24]
arima small                  DE_LU    28     7.16     0.01    18.60   209.67   0  ARIMA(2,0,2)(0,1,1)[24]
arima small                  DE_LU    56    21.14     0.01    18.89   220.11   0  ARIMA(2,0,2)(1,1,0)[24]
arima small                  DE_LU    91    33.88     0.02    20.13   222.14   0  ARIMA(2,0,2)(1,1,0)[24]
arima small approximation    DE_LU    28     0.75     0.01    15.86   199.76   0  ARIMA(2,0,2)(1,1,1)[24]
arima small approximation    DE_LU    56     1.00     0.01    18.83   220.21   0  ARIMA(1,0,2)(1,1,0)[24]
arima small approximation    DE_LU    91     1.85     0.02    20.13   222.14   0  ARIMA(2,0,2)(1,1,0)[24]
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
1. forward on the fit window against predict, and forward on later windows (largest absolute difference)
model         fwd=predict  refit=fit   +24 h vs +25 h, shifted back  +24 h same start
ets AZA          0.00e+00   0.00e+00                         0.2912            0.2449
mstl             0.00e+00   0.00e+00                         1.7109            2.2978
arima small      0.00e+00   0.00e+00                         0.0000            0.0000

2. ETS with a season of 96 on the 15-minute prices, 28 train days
ANA: ETS(A,N,A), forecast min 22.88 max 215.16, distinct values 96
AZA: ETS(A,Ad,A), forecast min 42.91 max 236.96, distinct values 96
AZZ: ETS(A,Ad,N), forecast min 126.44 max 144.45, distinct values 81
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

60 validation days, 1440 hours per zone, runs of 25 Nov 2026. Every run passed every check. The rows are sorted by the mean.

Relative MAE:

| Setting | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean | Mean without SE_2 |
|---|---|---|---|---|---|---|---|---|---|
| `mstl_182` | 0.7106 | 0.6521 | 0.7165 | 0.7317 | 0.6666 | 0.6596 | 0.6837 | 0.6887 | 0.6924 |
| `mstl_364` | 0.7106 | 0.6520 | 0.7165 | 0.7373 | 0.6706 | 0.6596 | 0.6838 | 0.6901 | 0.6933 |
| `mstl_91` | 0.7133 | 0.6538 | 0.7161 | 0.7382 | 0.6647 | 0.6612 | 0.6839 | 0.6902 | 0.6944 |
| `mstl_56` | 0.7358 | 0.6686 | 0.7208 | 0.7645 | 0.6931 | 0.6771 | 0.6900 | 0.7071 | 0.7095 |
| `arima_28` | 0.7805 | 0.7380 | 0.8053 | 0.6925 | 0.6529 | 0.6711 | 0.6870 | 0.7182 | 0.7291 |
| `arima_small_28` | 0.7917 | 0.7353 | 0.8808 | 0.6527 | 0.6511 | 0.6806 | 0.6763 | 0.7241 | 0.7362 |
| `arima_small_56` | 0.7844 | 0.7321 | 0.8697 | 0.6961 | 0.6434 | 0.6793 | 0.6830 | 0.7269 | 0.7408 |
| `arima_small_91` | 0.8106 | 0.7786 | 0.8601 | 0.6550 | 0.6599 | 0.6691 | 0.6804 | 0.7305 | 0.7423 |
| `mstl_28` | 0.7764 | 0.6997 | 0.7378 | 0.8319 | 0.7824 | 0.6920 | 0.7020 | 0.7460 | 0.7400 |
| `ets_56` | 0.9255 | 0.7698 | 0.8481 | 0.6952 | 0.6586 | 0.6752 | 0.6868 | 0.7513 | 0.7667 |
| `ets_28` | 0.9607 | 0.7739 | 0.8522 | 0.6903 | 0.6693 | 0.6712 | 0.6934 | 0.7587 | 0.7736 |
| `ets_91` | 0.9894 | 0.7783 | 0.8419 | 0.6767 | 0.6539 | 0.6810 | 0.6960 | 0.7596 | 0.7772 |
| `ets_182` | 0.9674 | 0.7925 | 0.8538 | 0.6754 | 0.6657 | 0.7064 | 0.7547 | 0.7737 | 0.7917 |
| `ets_364` | 1.0155 | 0.8010 | 0.8646 | 0.6775 | 0.6668 | 0.6910 | 0.7520 | 0.7812 | 0.8003 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| `ets_auto_56` | 1.5910 | 1.5868 | 1.2686 | 0.7314 | 0.6902 | 0.8390 | 0.9348 | 1.0917 | 1.1586 |

MAE in EUR/MWh:

| Setting | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| `mstl_182` | 24.86 | 22.23 | 17.39 | 13.49 | 13.32 | 19.76 | 31.26 |
| `mstl_364` | 24.86 | 22.23 | 17.39 | 13.60 | 13.40 | 19.76 | 31.26 |
| `mstl_91` | 24.95 | 22.29 | 17.38 | 13.61 | 13.28 | 19.81 | 31.27 |
| `mstl_56` | 25.74 | 22.79 | 17.50 | 14.10 | 13.85 | 20.29 | 31.55 |
| `arima_28` | 27.30 | 25.16 | 19.55 | 12.77 | 13.04 | 20.11 | 31.41 |
| `arima_small_28` | 27.69 | 25.07 | 21.38 | 12.03 | 13.01 | 20.39 | 30.92 |
| `arima_small_56` | 27.44 | 24.96 | 21.11 | 12.84 | 12.85 | 20.35 | 31.23 |
| `arima_small_91` | 28.35 | 26.54 | 20.88 | 12.08 | 13.18 | 20.05 | 31.11 |
| `mstl_28` | 27.15 | 23.85 | 17.91 | 15.34 | 15.63 | 20.73 | 32.10 |
| `ets_56` | 32.37 | 26.24 | 20.59 | 12.82 | 13.16 | 20.23 | 31.40 |
| `ets_28` | 33.60 | 26.38 | 20.69 | 12.73 | 13.37 | 20.11 | 31.70 |
| `ets_91` | 34.61 | 26.54 | 20.44 | 12.48 | 13.06 | 20.40 | 31.82 |
| `ets_182` | 33.84 | 27.02 | 20.73 | 12.45 | 13.30 | 21.16 | 34.50 |
| `ets_364` | 35.52 | 27.31 | 20.99 | 12.49 | 13.32 | 20.70 | 34.38 |
| naive | 34.98 | 34.09 | 24.28 | 18.44 | 19.98 | 29.96 | 45.72 |
| `ets_auto_56` | 55.65 | 54.10 | 30.80 | 13.49 | 13.79 | 25.14 | 42.74 |

RMSE in EUR/MWh:

| Setting | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| `mstl_182` | 40.28 | 29.48 | 23.29 | 21.75 | 21.17 | 26.38 | 43.56 |
| `mstl_364` | 40.28 | 29.48 | 23.29 | 21.51 | 21.23 | 26.38 | 43.57 |
| `mstl_91` | 40.41 | 29.54 | 23.28 | 21.87 | 20.94 | 26.45 | 43.63 |
| `mstl_56` | 41.32 | 30.12 | 23.36 | 22.17 | 21.67 | 27.01 | 44.12 |
| `arima_28` | 43.66 | 34.67 | 26.66 | 21.48 | 20.89 | 28.12 | 45.58 |
| `arima_small_28` | 43.50 | 35.37 | 29.53 | 20.39 | 20.65 | 28.47 | 45.96 |
| `arima_small_56` | 44.22 | 34.51 | 29.34 | 21.47 | 20.74 | 29.17 | 46.82 |
| `arima_small_91` | 45.43 | 36.70 | 30.32 | 20.35 | 20.76 | 28.54 | 46.62 |
| `mstl_28` | 42.86 | 31.41 | 24.02 | 24.11 | 24.11 | 27.55 | 44.65 |
| `ets_56` | 47.66 | 34.33 | 27.41 | 20.99 | 20.58 | 27.11 | 43.35 |
| `ets_28` | 47.78 | 33.99 | 27.40 | 20.86 | 20.56 | 26.84 | 43.33 |
| `ets_91` | 51.70 | 34.31 | 27.21 | 20.37 | 20.13 | 27.14 | 44.27 |
| `ets_182` | 49.46 | 35.92 | 28.42 | 20.45 | 20.60 | 28.10 | 47.96 |
| `ets_364` | 52.37 | 36.11 | 28.84 | 20.31 | 20.82 | 27.74 | 47.92 |
| naive | 58.01 | 47.38 | 34.17 | 28.91 | 30.30 | 41.87 | 64.82 |
| `ets_auto_56` | 79.84 | 74.00 | 49.56 | 22.81 | 22.56 | 35.27 | 61.29 |

Time and memory. "Day loops per fit" is the sum of the day loops divided by the 63 fits of a run, with the forecasts in it. The naive row is the run of 24 Nov 2026.

| Setting | History days | Run started (UTC) | Day loops, sum (s) | Fastest zone (s) | Slowest zone (s) | Day loops per fit (s) | Peak memory (MB) | Command, start to end (min) |
|---|---|---|---|---|---|---|---|---|
| `mstl_182` | 182 | 06:53:20 | 565.9 | 60.4 | 94.9 | 8.98 | 248 | 9.5 |
| `mstl_364` | 364 | 07:02:50 | 1314.7 | 175.1 | 190.7 | 20.87 | 247 | 22.0 |
| `mstl_91` | 91 | 06:48:34 | 281.8 | 30.1 | 47.7 | 4.47 | 247 | 4.8 |
| `mstl_56` | 56 | 06:45:04 | 205.0 | 28.3 | 29.7 | 3.25 | 246 | 3.5 |
| `arima_28` | 28 | 08:58:21 | 5254.9 | 369.4 | 1577.9 | 83.41 | 241 | 87.6 |
| `arima_small_28` | 28 | 07:24:50 | 923.4 | 55.1 | 177.0 | 14.66 | 248 | 15.5 |
| `arima_small_56` | 56 | 07:40:18 | 1529.5 | 96.1 | 323.5 | 24.28 | 243 | 25.6 |
| `arima_small_91` | 91 | 08:05:52 | 3143.9 | 188.5 | 685.2 | 49.90 | 243 | 52.5 |
| `mstl_28` | 28 | 06:43:15 | 104.0 | 14.1 | 15.5 | 1.65 | 249 | 1.8 |
| `ets_56` | 56 | 06:38:37 | 10.5 | 1.4 | 1.5 | 0.17 | 248 | 0.2 |
| `ets_28` | 28 | 06:38:18 | 5.7 | 0.8 | 0.8 | 0.09 | 245 | not recorded |
| `ets_91` | 91 | 06:38:51 | 17.1 | 2.4 | 2.5 | 0.27 | 246 | 0.3 |
| `ets_182` | 182 | 06:39:11 | 34.0 | 4.8 | 5.1 | 0.54 | 247 | 0.6 |
| `ets_364` | 364 | 06:39:49 | 180.0 | 18.5 | 34.5 | 2.86 | 250 | 3.1 |
| naive | all | 14:52:26 | 2.1 | 0.2 | 0.3 | 0.03 | 155 | not recorded |
| `ets_auto_56` | 56 | 06:42:53 | 17.8 | 1.6 | 2.8 | 0.28 | 245 | 0.4 |

- The 14 queued commands ran from 12:08:35 to 15:55:56 local time, 227.3 minutes in all. `ets_28` ran before the queue as a first check and its command time was not recorded.
- The day loops of the 15 settings sum to 13588 seconds.
- ARIMA is slow and uneven: the day loop of `arima_28` took 369 seconds in its fastest zone and 1578 in its slowest.

By the rule the winner is `mstl_182`.

### 8. How firm the choice is

Printed by a script that reads `daily_core.csv` and the saved forecasts. The bootstrap draws whole validation days with replacement, 2000 times with seed 42, and computes the mean relative MAE over the seven zones for each draw.

```
1. Recompute from the forecast files, without the harness metrics
   105 model and zone pairs. Largest relative difference of MAE and relative MAE to the saved rows: 0.0e+00
   forecasts outside the validation days or not 1440 per zone: 0. Actual prices that differ from the processed table: 0
   mean of the 60 daily MAE values against the pooled MAE, largest relative difference: 2.7e-16. Days per model and zone: [60]

2. Are mstl_182 and mstl_364 really different runs?
   DE_LU  largest forecast difference 182 vs 364:    0.0605   182 vs 91:    4.0931
   FR     largest forecast difference 182 vs 364:    0.0268   182 vs 91:    4.6421
   ES     largest forecast difference 182 vs 364:    0.0270   182 vs 91:    2.2135
   SE_1   largest forecast difference 182 vs 364:   16.0993   182 vs 91:    4.1303
   SE_2   largest forecast difference 182 vs 364:    4.9758   182 vs 91:   12.0279
   SE_3   largest forecast difference 182 vs 364:    0.0357   182 vs 91:    2.8175
   SE_4   largest forecast difference 182 vs 364:    0.0562   182 vs 91:    3.2752

3. Mean relative MAE over the seven zones, by half of the validation days
                first 30 days  last 30 days  all 60 days
mstl_182               0.7135        0.6694       0.6887
mstl_364               0.7142        0.6715       0.6901
mstl_91                0.7171        0.6690       0.6902
mstl_56                0.7335        0.6877       0.7071
arima_28               0.7534        0.6891       0.7182
arima_small_28         0.7659        0.6910       0.7241
arima_small_56         0.7694        0.6925       0.7269
arima_small_91         0.7748        0.6975       0.7305
mstl_28                0.7898        0.7113       0.7460
ets_56                 0.7797        0.7265       0.7513
ets_28                 0.7880        0.7351       0.7587
ets_91                 0.7991        0.7222       0.7596
ets_182                0.8097        0.7420       0.7737
ets_364                0.8170        0.7484       0.7812
ets_auto_56            1.0766        1.1421       1.0917

4. How often is each setting the best of the 15 in a zone, and its rank by the median over zones
                zones won  median over zones    mean
mstl_182              2.0             0.6837  0.6887
mstl_364              1.0             0.6838  0.6901
mstl_91               1.0             0.6839  0.6902
mstl_56               0.0             0.6931  0.7071
arima_28              0.0             0.6925  0.7182
arima_small_28        2.0             0.6806  0.7241
arima_small_56        1.0             0.6961  0.7269
arima_small_91        0.0             0.6804  0.7305
mstl_28               0.0             0.7378  0.7460
ets_56                0.0             0.6952  0.7513
ets_28                0.0             0.6934  0.7587
ets_91                0.0             0.6960  0.7596
ets_182               0.0             0.7547  0.7737
ets_364               0.0             0.7520  0.7812
ets_auto_56           0.0             0.9348  1.0917
   best setting per zone: {'DE_LU': 'mstl_182', 'FR': 'mstl_364', 'ES': 'mstl_91', 'SE_1': 'arima_small_28', 'SE_2': 'arima_small_56', 'SE_3': 'mstl_182', 'SE_4': 'arima_small_28'}

5. Bootstrap over the 60 validation days (2000 resamples of whole days, seed 42):
   difference in mean relative MAE over the seven zones, other setting minus mstl_182
   mstl_364        mean +0.0015   95% interval -0.0032 to +0.0073   share of resamples where mstl_182 is better: 69.0%
   mstl_91         mean +0.0014   95% interval -0.0029 to +0.0056   share of resamples where mstl_182 is better: 74.3%
   mstl_56         mean +0.0185   95% interval +0.0047 to +0.0334   share of resamples where mstl_182 is better: 99.7%
   arima_28        mean +0.0286   95% interval -0.0218 to +0.0797   share of resamples where mstl_182 is better: 87.2%
   arima_small_28  mean +0.0350   95% interval -0.0148 to +0.0877   share of resamples where mstl_182 is better: 91.4%
   ets_56          mean +0.0638   95% interval +0.0043 to +0.1306   share of resamples where mstl_182 is better: 98.7%
```

- The top three are a tie. The intervals of `mstl_364` and `mstl_91` against `mstl_182` both hold zero. `mstl_182` is first in the first 30 days, and `mstl_91` is first in the last 30 days.
- MSTL against ARIMA is not settled on 60 days: the interval of `arima_28` holds zero. `mstl_56` and `ets_56` are behind `mstl_182`.
- The zones disagree. An MSTL setting is best in DE_LU, FR, ES and SE_3. An `arima_small` setting is best in SE_1, SE_2 and SE_4. SE_1 and SE_2 are the zones with the weakest daily season.
- Without SE_2 the order of the top three is the same: 0.6924, 0.6933 and 0.6944.

**Why not `mstl_364`.** Its mean is 0.6901 against 0.6887, so it lost by the rule with a gap of 0.0014. In DE_LU, FR, ES, SE_3 and SE_4 the two settings give the same relative MAE to three decimals, and their forecasts differ by at most 0.06 EUR/MWh there. The whole gap comes from SE_1 and SE_2, where `mstl_364` is worse by 0.0056 and 0.0040. Why the longer history hurts in those two zones was not looked into. `mstl_364` also takes 1315 seconds against 566, and on experiment Q it would get only 265 to 324 days, because the 15-minute table starts on 2025-10-01. Neither of these two points decided the choice.

### 9. Checks of the comparison

The same numbers on a second run. DE_LU was run twice in memory for one setting of each family, and nothing was written:

```
model            zone              MAE run 1            MAE run 2            MAE saved  largest forecast difference  run 1 = saved
mstl_182         DE_LU    24.855428051361589   24.855428051361589   24.855428051361589                    0.000e+00           True
ets_56           DE_LU    32.369763008777653   32.369763008777653   32.369763008777653                    0.000e+00           True
arima_small_28   DE_LU    27.690873353919272   27.690873353919272   27.690873353919272                    0.000e+00           True
```

Further checks, all on 25 Nov 2026:

- The MAE and the relative MAE of all 105 rows were computed again from the forecast files, without the metric code of the backtest. The largest relative difference to the saved rows is 0.0e+00 (first block of the output above).
- No forecast lies outside the validation days, every zone has 1440 forecasts per setting, and every actual price equals the processed table.
- The `naive_mae` of every row equals the saved naive row of its zone.
- Leakage. The lowest relative MAE of any setting in any zone is 0.6434. The published per-hour LightGBM values are about 0.42 to 0.48 (PROJECT_CONTEXT §7). A price-only model that beat them would be a leakage alarm. None comes near.
- The tests move the price cut on purpose: with the cut one day too late, 23 tests failed, 6 of them tests of the statistical models.

### 10. Experiment Q, validation

`mstl_182` with the same config entry, where the seasons are 96 and 672 quarter-hours. No other setting ran on experiment Q (entry 66). Every check passed.

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.6611 | 23.35 | 40.14 | 35.31 | 1483.7 | 216 | 5760 |
| FR | 0.6528 | 22.74 | 30.78 | 34.83 | 1489.4 | 219 | 5760 |
| ES | 0.7160 | 17.56 | 23.79 | 24.53 | 1341.1 | 219 | 5760 |
| SE_1 | 0.7267 | 13.67 | 21.68 | 18.81 | 1491.2 | 219 | 5760 |
| SE_2 | 0.6682 | 13.58 | 21.41 | 20.32 | 1509.3 | 219 | 5760 |
| SE_3 | 0.6617 | 20.10 | 27.09 | 30.37 | 1797.7 | 219 | 5760 |
| SE_4 | 0.6955 | 32.24 | 45.17 | 46.36 | 1490.9 | 219 | 5760 |
| Mean | 0.6831 | 20.46 | 30.01 | 30.08 |  |  |  |

- The day loops sum to 10603 seconds, 176.7 minutes. The command ran from 16:06:29 to 19:03:16 local time on 25 Nov 2026.
- That is about 19 times the 566 seconds of experiment H, because `forward` decomposes a window of 17472 values again on every delivery day.

For comparison, `mstl_182` on experiment H validation:

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.7106 | 24.86 | 40.28 | 34.98 | 94.7 | 221 | 1440 |
| FR | 0.6521 | 22.23 | 29.48 | 34.09 | 94.9 | 234 | 1440 |
| ES | 0.7165 | 17.39 | 23.29 | 24.28 | 94.8 | 239 | 1440 |
| SE_1 | 0.7317 | 13.49 | 21.75 | 18.44 | 86.1 | 242 | 1440 |
| SE_2 | 0.6666 | 13.32 | 21.17 | 19.98 | 60.4 | 244 | 1440 |
| SE_3 | 0.6596 | 19.76 | 26.38 | 29.96 | 69.6 | 246 | 1440 |
| SE_4 | 0.6837 | 31.26 | 43.56 | 45.72 | 65.4 | 248 | 1440 |
| Mean | 0.6887 | 20.33 | 29.42 | 29.63 |  |  |  |

### 11. Test run

Run once, on 25 Nov 2026 from 19:04:39 to 23:48:15 local time, from commit `31bfb35`, after the frozen setting was committed and the owner said yes (entry 67). 90 test days. Every check passed in all 14 runs. No other candidate has seen the test days.

Experiment H:

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.4831 | 33.30 | 47.13 | 68.92 | 156.1 | 222 | 2161 |
| FR | 0.5151 | 32.64 | 45.32 | 63.37 | 153.2 | 236 | 2161 |
| ES | 0.6137 | 28.21 | 39.65 | 45.97 | 153.0 | 241 | 2161 |
| SE_1 | 0.6439 | 20.12 | 30.28 | 31.25 | 148.6 | 241 | 2161 |
| SE_2 | 0.6486 | 23.64 | 35.72 | 36.44 | 145.5 | 241 | 2161 |
| SE_3 | 0.5499 | 31.84 | 42.93 | 57.91 | 144.3 | 244 | 2161 |
| SE_4 | 0.5116 | 40.90 | 57.43 | 79.95 | 146.9 | 248 | 2161 |
| Mean | 0.5666 | 30.09 | 42.64 | 54.83 |  |  |  |

Experiment Q:

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.4901 | 33.94 | 48.18 | 69.26 | 2491.8 | 249 | 8644 |
| FR | 0.5182 | 33.14 | 45.63 | 63.96 | 2212.9 | 249 | 8644 |
| ES | 0.6181 | 28.69 | 40.35 | 46.42 | 2246.0 | 249 | 8644 |
| SE_1 | 0.6496 | 20.77 | 31.03 | 31.98 | 2323.1 | 249 | 8644 |
| SE_2 | 0.6466 | 24.03 | 35.92 | 37.16 | 2080.7 | 249 | 8644 |
| SE_3 | 0.5512 | 32.15 | 43.44 | 58.33 | 2304.4 | 249 | 8644 |
| SE_4 | 0.5101 | 41.15 | 57.95 | 80.67 | 2300.9 | 249 | 8644 |
| Mean | 0.5691 | 30.55 | 43.21 | 55.39 |  |  |  |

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

## LightGBM features

Built on 26 Nov 2026 (DECISIONS entries 69 to 80). Everything in this section was measured and written before a LightGBM model was trained, and its text speaks of that moment. The trained models are in the section "LightGBM" below. This section holds what was measured to choose the features, and the checks of the built frames. Every measurement that chose a feature reads train delivery days only.

### In short

- `python -m epf.features.build` builds one frame per zone and experiment: one row per market time unit, 28 features on the hourly table and 29 on the 15-minute table.
- Each delivery day is built from inputs cut to that day by `day_inputs` of `src/epf/evaluation/cutoff.py`. The price of the delivery day is never in the frame.
- Every zone has the same columns. The Swedish zones have no solar forecast, so their three solar features are empty.
- The hourly frames have 69120 rows per zone and the 15-minute frames 39844. All 21635852 cells equal a plain pandas computation on the whole table.
- Weather exists from delivery day 2024-03-15 only.

### 1. The features

| Group | Features | Read from | Known through |
|---|---|---|---|
| `price` | `price_lag_1` to `price_lag_7` | The price at the same wall-clock time 1 to 7 days before | End of D-1 |
| `price` | `price_d1_mean`, `price_d1_min`, `price_d1_max`, `price_d1_last` | Every price of D-1. One number per day, repeated on its rows | End of D-1 |
| `calendar` | `hour`, `weekday`, `holiday`, and `quarter_hour` on the 15-minute frame | The delivery day in market time. `holiday` is a nationwide holiday of the country of the zone | Known in advance |
| `load_forecast` | `load_forecast`, `load_forecast_lag_1`, `load_forecast_lag_7` | The day-ahead load forecast at the target time and 1 and 7 days before | End of D |
| `wind_forecast` | `wind_forecast`, `wind_forecast_lag_1`, `wind_forecast_lag_7` | Onshore plus offshore wind forecast. Offshore exists in DE_LU only | End of D |
| `solar_forecast` | `solar_forecast`, `solar_forecast_lag_1`, `solar_forecast_lag_7` | The day-ahead solar forecast. Empty in SE_1 to SE_4 | End of D |
| `actual_load` | `actual_load_lag_2` | Actual load at the same wall-clock time 2 days before | End of D-2 |
| `weather` | `temperature_2m`, `wind_speed_10m`, `wind_speed_100m`, `shortwave_radiation` | The weather forecast of the hour, from the 00:00 UTC run of D-1 | End of D, and run of D-1 |

- A lag follows the wall clock in market time, as the seasonal naive forecast does. `price_lag_7` equals that forecast (entry 76).
- `shortwave_radiation` is taken one hour later than its timestamp, and the last hour of every day is empty (entry 79).
- Nothing is filled and no row is dropped (entry 77).
- The groups are switched in `features.groups` of the config (entry 74).

### 2. Price lags and inputs, measured on train days

The owner chose the features after seeing these numbers. A lag is the value at the same wall-clock time k days before. R2 is from a least-squares fit with an intercept, fitted and scored on the same rows. "fc" is the load, wind and solar forecast.

```
===== train tables: rows and empty values per column =====
hourly       DE_LU  rows 65519  steps ['0 days 01:00:00']  last 2026-06-22 21:00:00+00:00  empty: price 0, load_forecast 50, wind_onshore_forecast 3, wind_offshore_forecast 0, solar_forecast 3, actual_load 0
hourly       FR     rows 65519  steps ['0 days 01:00:00']  last 2026-06-22 21:00:00+00:00  empty: price 0, load_forecast 0, wind_onshore_forecast 350, solar_forecast 376, actual_load 50
hourly       ES     rows 65519  steps ['0 days 01:00:00']  last 2026-06-22 21:00:00+00:00  empty: price 0, load_forecast 1, wind_onshore_forecast 385, solar_forecast 169, actual_load 39
hourly       SE_1   rows 65519  steps ['0 days 01:00:00']  last 2026-06-22 21:00:00+00:00  empty: price 0, load_forecast 24, wind_onshore_forecast 192, actual_load 0
hourly       SE_2   rows 65519  steps ['0 days 01:00:00']  last 2026-06-22 21:00:00+00:00  empty: price 0, load_forecast 24, wind_onshore_forecast 192, actual_load 0
hourly       SE_3   rows 65519  steps ['0 days 01:00:00']  last 2026-06-22 21:00:00+00:00  empty: price 0, load_forecast 24, wind_onshore_forecast 192, actual_load 0
hourly       SE_4   rows 65519  steps ['0 days 01:00:00']  last 2026-06-22 21:00:00+00:00  empty: price 0, load_forecast 24, wind_onshore_forecast 192, actual_load 0
quarter_hour DE_LU  rows 25440  steps ['0 days 00:15:00']  last 2026-06-22 21:45:00+00:00  empty: price 0, load_forecast 0, wind_onshore_forecast 4, wind_offshore_forecast 0, solar_forecast 4, actual_load 0
quarter_hour FR     rows 25440  steps ['0 days 00:15:00']  last 2026-06-22 21:45:00+00:00  empty: price 0, load_forecast 0, wind_onshore_forecast 100, solar_forecast 100, actual_load 15
quarter_hour ES     rows 25440  steps ['0 days 00:15:00']  last 2026-06-22 21:45:00+00:00  empty: price 0, load_forecast 0, wind_onshore_forecast 1248, solar_forecast 192, actual_load 1
quarter_hour SE_1   rows 25440  steps ['0 days 00:15:00']  last 2026-06-22 21:45:00+00:00  empty: price 0, load_forecast 96, wind_onshore_forecast 384, actual_load 0
quarter_hour SE_2   rows 25440  steps ['0 days 00:15:00']  last 2026-06-22 21:45:00+00:00  empty: price 0, load_forecast 96, wind_onshore_forecast 384, actual_load 0
quarter_hour SE_3   rows 25440  steps ['0 days 00:15:00']  last 2026-06-22 21:45:00+00:00  empty: price 0, load_forecast 96, wind_onshore_forecast 384, actual_load 0
quarter_hour SE_4   rows 25440  steps ['0 days 00:15:00']  last 2026-06-22 21:45:00+00:00  empty: price 0, load_forecast 96, wind_onshore_forecast 384, actual_load 0

===== experiment H, all train days: 2018-12-31 23:00:00+00:00 to 2026-06-22 21:00:00+00:00 UTC, 65519 rows per zone =====

1. correlation of the price with the price at the same wall-clock time k days before
zone       D-1    D-2    D-3    D-4    D-5    D-6    D-7    D-8   D-14   D-21   D-28
DE_LU    0.878  0.802  0.774  0.757  0.757  0.775  0.794  0.759  0.742  0.691  0.660
FR       0.921  0.877  0.858  0.847  0.843  0.855  0.866  0.836  0.807  0.764  0.744
ES       0.914  0.863  0.840  0.819  0.805  0.814  0.823  0.798  0.774  0.764  0.748
SE_1     0.781  0.658  0.599  0.568  0.553  0.551  0.544  0.516  0.423  0.327  0.221
SE_2     0.763  0.637  0.580  0.551  0.546  0.537  0.527  0.500  0.405  0.330  0.234
SE_3     0.782  0.639  0.602  0.590  0.582  0.608  0.641  0.586  0.557  0.446  0.386
SE_4     0.780  0.642  0.598  0.585  0.579  0.596  0.618  0.576  0.537  0.454  0.370

2. R2 of the price on nested sets of day lags (same rows for every set of a zone)
zone              D-1         D-1,2       D-1,2,3       D-1,2,7     D-1,2,3,7        D-1..7  D-1,2,3,7,14     D-1..7,14    rows
DE_LU          0.7702        0.7746        0.7842        0.8032        0.8062        0.8085        0.8114        0.8129   65183
FR             0.8482        0.8538        0.8591        0.8722        0.8734        0.8754        0.8750        0.8765   65183
ES             0.8349        0.8395        0.8453        0.8546        0.8561        0.8575        0.8579        0.8590   65183
SE_1           0.6096        0.6156        0.6226        0.6304        0.6335        0.6376        0.6347        0.6383   65183
SE_2           0.5822        0.5894        0.5974        0.6040        0.6081        0.6139        0.6094        0.6145   65183
SE_3           0.6117        0.6137        0.6311        0.6554        0.6621        0.6662        0.6662        0.6694   65183
SE_4           0.6079        0.6108        0.6249        0.6447        0.6504        0.6551        0.6550        0.6584   65183

3. D-1 summaries: correlation with the price, and R2 when added to D-1,2,3,7
zone     corr mean D-1   corr min D-1   corr max D-1  corr last D-1   R2 base   +mean  +min,max   +last  +all 4
DE_LU            0.839          0.711          0.810          0.849    0.8062  0.8104    0.8113  0.8325  0.8378
FR               0.910          0.852          0.842          0.907    0.8734  0.8792    0.8764  0.8875  0.8879
ES               0.876          0.803          0.842          0.871    0.8561  0.8594    0.8619  0.8683  0.8721
SE_1             0.795          0.756          0.714          0.829    0.6335  0.6594    0.6572  0.7109  0.7126
SE_2             0.782          0.744          0.696          0.816    0.6081  0.6376    0.6356  0.6889  0.6897
SE_3             0.718          0.544          0.676          0.672    0.6621  0.6690    0.6693  0.6916  0.6971
SE_4             0.726          0.547          0.685          0.678    0.6504  0.6596    0.6606  0.6872  0.6893

4. inputs: R2 when added to the price lags D-1,2,3,7 (rows where every input has a value)
   fc = load forecast, total wind forecast and, where the zone has one, solar forecast, at the target time
   fc lags = the same forecasts at D-1 and D-7. load D-2, D-7 = actual load at the same wall-clock time
zone    solar  R2 lags  +load fc  +wind fc     +fc  +fc,fc lags  +fc,load D-2  +fc,load D-2,D-7  corr(load fc, load D-2)    rows
DE_LU     yes   0.8060    0.8102    0.8378  0.8545       0.8951        0.8617            0.8628                    0.579   65030
FR        yes   0.8735    0.8755    0.8823  0.8868       0.9058        0.8976            0.8989                    0.862   63776
ES        yes   0.8573    0.8600    0.8774  0.8836       0.9176        0.8906            0.8914                    0.659   63881
SE_1       no   0.6334    0.6360    0.6589  0.6682       0.6844        0.6687            0.6688                    0.786   64559
SE_2       no   0.6075    0.6107    0.6534  0.6628       0.6898        0.6651            0.6660                    0.769   64559
SE_3       no   0.6584    0.6638    0.6937  0.7057       0.7394        0.7195            0.7222                    0.893   64559
SE_4       no   0.6437    0.6478    0.6810  0.6904       0.7269        0.7050            0.7065                    0.849   64559

===== experiment H, last 364 train days: 2025-06-23 21:00:00+00:00 to 2026-06-22 21:00:00+00:00 UTC, 8737 rows per zone =====

1. correlation of the price with the price at the same wall-clock time k days before
zone       D-1    D-2    D-3    D-4    D-5    D-6    D-7    D-8   D-14   D-21   D-28
DE_LU    0.661  0.502  0.441  0.429  0.450  0.482  0.503  0.476  0.483  0.479  0.401
FR       0.712  0.561  0.494  0.452  0.476  0.478  0.468  0.414  0.401  0.394  0.260
ES       0.829  0.723  0.669  0.640  0.619  0.630  0.646  0.602  0.599  0.510  0.457
SE_1     0.716  0.526  0.489  0.475  0.456  0.436  0.412  0.392  0.390  0.334  0.172
SE_2     0.702  0.513  0.486  0.468  0.449  0.429  0.403  0.388  0.388  0.322  0.166
SE_3     0.674  0.451  0.388  0.380  0.392  0.433  0.470  0.417  0.450  0.358  0.303
SE_4     0.652  0.446  0.375  0.366  0.382  0.427  0.477  0.424  0.447  0.391  0.323

2. R2 of the price on nested sets of day lags (same rows for every set of a zone)
zone              D-1         D-1,2       D-1,2,3       D-1,2,7     D-1,2,3,7        D-1..7  D-1,2,3,7,14     D-1..7,14    rows
DE_LU          0.4356        0.4440        0.4529        0.4838        0.4876        0.5000        0.5083        0.5163    8401
FR             0.5039        0.5106        0.5183        0.5283        0.5329        0.5450        0.5390        0.5499    8401
ES             0.6831        0.6872        0.6932        0.7098        0.7113        0.7134        0.7160        0.7176    8401
SE_1           0.5043        0.5046        0.5265        0.5166        0.5323        0.5384        0.5438        0.5478    8401
SE_2           0.4854        0.4862        0.5111        0.4982        0.5166        0.5227        0.5277        0.5317    8401
SE_3           0.4450        0.4450        0.4584        0.4867        0.4931        0.5000        0.5125        0.5167    8401
SE_4           0.4177        0.4184        0.4269        0.4676        0.4709        0.4783        0.4884        0.4928    8401

3. D-1 summaries: correlation with the price, and R2 when added to D-1,2,3,7
zone     corr mean D-1   corr min D-1   corr max D-1  corr last D-1   R2 base   +mean  +min,max   +last  +all 4
DE_LU            0.309          0.192          0.212          0.293    0.4876  0.4880    0.4905  0.5180  0.5283
FR               0.511          0.328          0.438          0.443    0.5329  0.5361    0.5448  0.5653  0.5671
ES               0.521          0.387          0.463          0.504    0.7113  0.7121    0.7207  0.7242  0.7420
SE_1             0.718          0.706          0.648          0.804    0.5323  0.5539    0.5614  0.6582  0.6766
SE_2             0.709          0.707          0.623          0.799    0.5166  0.5396    0.5544  0.6498  0.6690
SE_3             0.578          0.548          0.488          0.636    0.4931  0.4987    0.5001  0.5580  0.5728
SE_4             0.501          0.433          0.420          0.534    0.4709  0.4743    0.4748  0.5218  0.5356

4. inputs: R2 when added to the price lags D-1,2,3,7 (rows where every input has a value)
   fc = load forecast, total wind forecast and, where the zone has one, solar forecast, at the target time
   fc lags = the same forecasts at D-1 and D-7. load D-2, D-7 = actual load at the same wall-clock time
zone    solar  R2 lags  +load fc  +wind fc     +fc  +fc,fc lags  +fc,load D-2  +fc,load D-2,D-7  corr(load fc, load D-2)    rows
DE_LU     yes   0.4874    0.4999    0.5884  0.7612       0.7965        0.7703            0.7720                    0.616    8398
FR        yes   0.5342    0.5513    0.5946  0.6906       0.7432        0.7226            0.7234                    0.870    8316
ES        yes   0.7000    0.7063    0.7594  0.8475       0.8792        0.8529            0.8550                    0.636    7656
SE_1       no   0.5410    0.5550    0.5990  0.6277       0.6527        0.6292            0.6301                    0.744    8065
SE_2       no   0.5242    0.5508    0.6383  0.6949       0.7343        0.6954            0.6963                    0.641    8065
SE_3       no   0.4971    0.5263    0.5974  0.6521       0.6839        0.6774            0.6774                    0.901    8065
SE_4       no   0.4734    0.4917    0.5572  0.6074       0.6645        0.6291            0.6292                    0.852    8065

===== experiment Q, all train days: 2025-09-30 22:00:00+00:00 to 2026-06-22 21:45:00+00:00 UTC, 25440 rows per zone =====

1. correlation of the price with the price at the same wall-clock time k days before
zone       D-1    D-2    D-3    D-4    D-5    D-6    D-7    D-8   D-14   D-21   D-28
DE_LU    0.644  0.490  0.418  0.405  0.443  0.474  0.480  0.450  0.450  0.460  0.375
FR       0.691  0.551  0.489  0.442  0.468  0.459  0.438  0.382  0.361  0.367  0.227
ES       0.825  0.724  0.672  0.631  0.598  0.595  0.605  0.568  0.566  0.449  0.373
SE_1     0.697  0.498  0.474  0.458  0.434  0.405  0.380  0.353  0.371  0.293  0.091
SE_2     0.685  0.490  0.477  0.457  0.431  0.402  0.373  0.355  0.364  0.284  0.085
SE_3     0.635  0.402  0.346  0.340  0.345  0.376  0.417  0.365  0.415  0.321  0.238
SE_4     0.615  0.401  0.329  0.314  0.337  0.372  0.425  0.380  0.414  0.372  0.293

2. R2 of the price on nested sets of day lags (same rows for every set of a zone)
zone              D-1         D-1,2       D-1,2,3       D-1,2,7     D-1,2,3,7        D-1..7  D-1,2,3,7,14     D-1..7,14    rows
DE_LU          0.4136        0.4296        0.4378        0.4612        0.4654        0.4807        0.4848        0.4956   24096
FR             0.4763        0.4887        0.4975        0.5013        0.5072        0.5198        0.5133        0.5249   24096
ES             0.6874        0.6938        0.6986        0.7086        0.7099        0.7107        0.7148        0.7156   24096
SE_1           0.4731        0.4733        0.5014        0.4844        0.5060        0.5114        0.5229        0.5260   24096
SE_2           0.4553        0.4559        0.4872        0.4666        0.4910        0.4967        0.5062        0.5096   24096
SE_3           0.4191        0.4198        0.4379        0.4524        0.4631        0.4677        0.4843        0.4869   24096
SE_4           0.3883        0.3908        0.4011        0.4303        0.4356        0.4411        0.4537        0.4568   24096

3. D-1 summaries: correlation with the price, and R2 when added to D-1,2,3,7
zone     corr mean D-1   corr min D-1   corr max D-1  corr last D-1   R2 base   +mean  +min,max   +last  +all 4
DE_LU            0.308          0.191          0.198          0.301    0.4654  0.4658    0.4673  0.4956  0.5051
FR               0.513          0.318          0.363          0.459    0.5072  0.5120    0.5108  0.5511  0.5535
ES               0.558          0.427          0.463          0.534    0.7099  0.7112    0.7162  0.7253  0.7433
SE_1             0.694          0.677          0.616          0.794    0.5060  0.5255    0.5415  0.6441  0.6720
SE_2             0.686          0.685          0.590          0.787    0.4910  0.5113    0.5352  0.6325  0.6594
SE_3             0.533          0.521          0.402          0.618    0.4631  0.4703    0.4808  0.5446  0.5640
SE_4             0.460          0.415          0.346          0.505    0.4356  0.4404    0.4437  0.4893  0.5073

4. inputs: R2 when added to the price lags D-1,2,3,7 (rows where every input has a value)
   fc = load forecast, total wind forecast and, where the zone has one, solar forecast, at the target time
   fc lags = the same forecasts at D-1 and D-7. load D-2, D-7 = actual load at the same wall-clock time
zone    solar  R2 lags  +load fc  +wind fc     +fc  +fc,fc lags  +fc,load D-2  +fc,load D-2,D-7  corr(load fc, load D-2)    rows
DE_LU     yes   0.4650    0.4779    0.5673  0.7348       0.7754        0.7488            0.7519                    0.614   24084
FR        yes   0.5090    0.5305    0.5681  0.6688       0.7158        0.6986            0.6992                    0.860   23766
ES        yes   0.6973    0.7024    0.7588  0.8365       0.8704        0.8424            0.8450                    0.661   21119
SE_1       no   0.5136    0.5259    0.6009  0.6212       0.6429        0.6228            0.6245                    0.721   22752
SE_2       no   0.4973    0.5221    0.6594  0.6975       0.7336        0.6981            0.6989                    0.582   22752
SE_3       no   0.4661    0.4993    0.5859  0.6353       0.6652        0.6654            0.6656                    0.875   22752
SE_4       no   0.4360    0.4579    0.5229  0.5752       0.6291        0.5959            0.5959                    0.819   22752
```

What it shows:

- D-1 is the strongest lag in every zone. D-7 rises again above D-4 to D-6 in DE_LU, FR, ES, SE_3 and SE_4. In SE_1 and SE_2 it does not.
- The lags D-1, 2, 3 and 7 reach an R2 within 0.001 to 0.006 of all seven lags on the hourly table, and within 0.002 to 0.012 on its last 364 days.
- The last price of D-1 adds the most of the four statistics: 0.012 to 0.081 on the hourly table. It matters most in SE_1 and SE_2, the zones with the weakest daily season.
- The forecasts at the target time add more on the recent days than on all train days. The forecasts of D-1 and D-7 add 0.016 to 0.041 on top.

Actual load at D-2 on top of the forecasts and their lags:

```
H, all train days: R2 on price lags D-1,2,3,7 plus
zone     fc + fc lags  + load D-2  + load D-2, D-7    rows
DE_LU          0.8951      0.8953           0.8957   65198
FR             0.9058      0.9065           0.9065   63944
ES             0.9175      0.9176           0.9176   64049
SE_1           0.6844      0.6845           0.6845   64727
SE_2           0.6898      0.6902           0.6902   64727
SE_3           0.7393      0.7402           0.7402   64727
SE_4           0.7268      0.7290           0.7290   64727

H, last 364 train days: R2 on price lags D-1,2,3,7 plus
zone     fc + fc lags  + load D-2  + load D-2, D-7    rows
DE_LU          0.7930      0.7958           0.7960    8566
FR             0.7441      0.7473           0.7476    8484
ES             0.8804      0.8805           0.8805    7824
SE_1           0.6556      0.6565           0.6582    8233
SE_2           0.7351      0.7354           0.7363    8233
SE_3           0.6862      0.6967           0.6971    8233
SE_4           0.6679      0.6748           0.6748    8233

Q, all train days: R2 on price lags D-1,2,3,7 plus
zone     fc + fc lags  + load D-2  + load D-2, D-7    rows
DE_LU          0.7722      0.7753           0.7757   24756
FR             0.7164      0.7197           0.7199   24438
ES             0.8713      0.8713           0.8713   21791
SE_1           0.6477      0.6486           0.6507   23424
SE_2           0.7369      0.7374           0.7384   23424
SE_3           0.6569      0.6714           0.6721   23424
SE_4           0.6272      0.6364           0.6364   23424
```

- Actual load adds 0.0001 to 0.002 on all train days of the hourly table and about 0.01 at most on its last 364 days, in SE_3. It is built as a group of its own, so the validation days can decide (entry 73).

### 3. Frame shape and weather, measured on train days

A least-squares stand-in for the model, since no LightGBM model is trained yet. It is fitted on the first 80% of the train days and scored on the last 20% of the train days. "per time" is one fit per time of day: 24 on the hourly table and 96 on the 15-minute table. "profile" is the 24 hourly prices of D-1.

```
===== experiment H: frame shape =====
MAE on the last 20% of the train days, EUR/MWh
       fit days  score days  fit rows per time  naive  pooled  pooled + profile  per time  per time + profile
DE_LU      2167         542               2166  34.05   14.58             14.98     14.17               14.50
FR         2137         535               2123  33.55   15.21             16.07     15.93               16.77
ES         2132         533               2131  29.13   12.74             13.30     12.88               13.46
SE_1       2151         538               2151  25.65   13.44             13.65     12.94               13.26
SE_2       2151         538               2151  26.18   12.92             13.16     12.28               12.55
SE_3       2151         538               2151  34.56   19.17             18.75     19.16               18.98
SE_4       2151         538               2151  38.84   20.98             21.04     20.24               20.23
the same as relative MAE against the D-7 price
       pooled  pooled + profile  per time  per time + profile
DE_LU  0.4284            0.4400    0.4163              0.4258
FR     0.4534            0.4788    0.4748              0.4999
ES     0.4375            0.4565    0.4422              0.4623
SE_1   0.5240            0.5323    0.5045              0.5169
SE_2   0.4934            0.5026    0.4690              0.4796
SE_3   0.5548            0.5427    0.5543              0.5491
SE_4   0.5402            0.5415    0.5211              0.5207
mean   0.4902            0.4992    0.4832              0.4935

===== experiment Q: frame shape =====
MAE on the last 20% of the train days, EUR/MWh
       fit days  score days  fit rows per time  naive  pooled  pooled + profile  per time  per time + profile
DE_LU       205          52                204  36.35   16.44             20.20     41.51               51.57
FR          203          51                202  42.82   18.87             19.98   1651.34             1455.08
ES          181          46                181  19.73   13.60             14.31     14.27               16.55
SE_1        194          49                194  44.21   20.59             19.19     20.80               21.05
SE_2        194          49                194  44.27   20.01             19.48     18.77               20.30
SE_3        194          49                194  37.00   19.92             19.20     20.78               20.80
SE_4        194          49                194  39.49   23.42             25.52     22.57               24.83
the same as relative MAE against the D-7 price
       pooled  pooled + profile  per time  per time + profile
DE_LU  0.4523            0.5558    1.1421              1.4190
FR     0.4406            0.4667   38.5641             33.9810
ES     0.6897            0.7257    0.7233              0.8388
SE_1   0.4657            0.4340    0.4706              0.4760
SE_2   0.4519            0.4401    0.4240              0.4586
SE_3   0.5384            0.5188    0.5615              0.5622
SE_4   0.5930            0.6462    0.5717              0.6287
mean   0.5188            0.5410    6.0653              5.4806


########## weather, train days from 2024-03-15 ##########

===== experiment H with weather: temperature, wind at 10 m and 100 m, radiation =====
MAE on the last 20% of the train days, EUR/MWh
       fit days  score days  fit rows per time  naive  pooled  pooled + weather  per time  per time + weather
DE_LU       661         166                660  35.85   14.98             15.16     14.24               14.35
FR          659         165                658  39.30   17.36             17.04     17.25               16.92
ES          624         156                623  26.07   13.49             13.48     13.05               12.96
SE_1        648         162                648  37.50   18.23             18.17     17.64               17.62
SE_2        648         162                648  37.54   15.93             16.09     15.57               15.65
SE_3        648         162                648  34.68   16.42             16.06     15.48               15.70
SE_4        648         162                648  37.99   20.49             19.84     18.58               18.40
the same as relative MAE against the D-7 price
       pooled  pooled + weather  per time  per time + weather
DE_LU  0.4179            0.4230    0.3973              0.4004
FR     0.4417            0.4337    0.4391              0.4305
ES     0.5174            0.5170    0.5004              0.4971
SE_1   0.4861            0.4844    0.4703              0.4698
SE_2   0.4243            0.4287    0.4146              0.4168
SE_3   0.4735            0.4630    0.4463              0.4527
SE_4   0.5395            0.5222    0.4891              0.4844
mean   0.4715            0.4674    0.4510              0.4503

shortwave_radiation stamped 00:00 market time, the mean of the hour 23:00 to 24:00, W/m2
       hours  above 0  mean  max  mean of all hours
DE_LU  830.0      0.0  0.00  0.0             147.08
FR     830.0      0.0  0.00  0.0             152.69
ES     830.0      0.0  0.00  0.0             206.83
SE_1   830.0     28.0  0.03  1.0             115.41
SE_2   830.0      0.0  0.00  0.0             124.08
SE_3   830.0      0.0  0.00  0.0             130.63
SE_4   830.0      0.0  0.00  0.0             141.91
```

What it shows:

- On the hourly table a fit per hour is ahead by 0.007 in the mean. It is better in five zones and worse in FR and ES.
- On the 15-minute table a fit per time of day breaks: each fit has about 200 rows.
- The hourly prices of D-1 make the mean worse in both experiments, so they are not features.
- The four weather values move the mean by 0.004 for one fit and by 0.001 for a fit per hour. They help in four zones both for one fit and for a fit per hour: in FR from 0.4417 to 0.4337 and from 0.4391 to 0.4305, in ES from 0.5174 to 0.5170 and from 0.5004 to 0.4971, in SE_1 from 0.4861 to 0.4844 and from 0.4703 to 0.4698, and in SE_4 from 0.5395 to 0.5222 and from 0.4891 to 0.4844. They hurt slightly in DE_LU and SE_2. In SE_3 they help for one fit, from 0.4735 to 0.4630, and not for a fit per hour, where SE_3 gets worse from 0.4463 to 0.4527.
- The radiation of the hour 23:00 to 24:00 is 0 on every train day in six zones, and at most 1.0 W/m2 in SE_1.
- Limit: a least-squares fit is not LightGBM. A tree model on one frame can learn a different behaviour per hour. These relative MAE values are on train days and are not results of a model of this project.

### 4. The built frames

`python -m epf.features.build` on 26 Nov 2026. The command took 230 seconds.

| Experiment | Rows per zone | Delivery days | Features | Seconds per zone |
|---|---|---|---|---|
| H | 69120 | 2880 | 28 | 24.8 to 31.2 |
| Q | 39844 | 415 | 29 | 3.6 to 4.5 |

Empty cells per feature and zone, experiment H, counted on the saved frames.

| Feature | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| `price_lag_1` | 24 | 24 | 24 | 24 | 24 | 24 | 24 |
| `price_lag_2` | 48 | 48 | 48 | 48 | 48 | 48 | 48 |
| `price_lag_3` | 72 | 72 | 72 | 72 | 72 | 72 | 72 |
| `price_lag_4` | 96 | 96 | 96 | 96 | 96 | 96 | 96 |
| `price_lag_5` | 120 | 120 | 120 | 120 | 120 | 120 | 120 |
| `price_lag_6` | 144 | 144 | 144 | 144 | 144 | 144 | 144 |
| `price_lag_7` | 168 | 168 | 168 | 168 | 168 | 168 | 168 |
| `price_d1_mean` | 24 | 24 | 24 | 24 | 24 | 24 | 24 |
| `price_d1_min` | 24 | 24 | 24 | 24 | 24 | 24 | 24 |
| `price_d1_max` | 24 | 24 | 24 | 24 | 24 | 24 | 24 |
| `price_d1_last` | 24 | 24 | 24 | 24 | 24 | 24 | 24 |
| `hour` | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `weekday` | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `holiday` | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `load_forecast` | 50 | 0 | 1 | 24 | 24 | 24 | 24 |
| `load_forecast_lag_1` | 74 | 24 | 24 | 48 | 48 | 48 | 48 |
| `load_forecast_lag_7` | 218 | 168 | 168 | 192 | 192 | 192 | 192 |
| `wind_forecast` | 3 | 351 | 553 | 216 | 216 | 216 | 216 |
| `wind_forecast_lag_1` | 27 | 375 | 576 | 240 | 240 | 240 | 240 |
| `wind_forecast_lag_7` | 171 | 519 | 720 | 384 | 384 | 384 | 384 |
| `solar_forecast` | 3 | 377 | 337 | 69120 | 69120 | 69120 | 69120 |
| `solar_forecast_lag_1` | 27 | 401 | 360 | 69120 | 69120 | 69120 | 69120 |
| `solar_forecast_lag_7` | 171 | 542 | 504 | 69120 | 69120 | 69120 | 69120 |
| `actual_load_lag_2` | 48 | 96 | 87 | 48 | 48 | 48 | 48 |
| `temperature_2m` | 45624 | 45624 | 45624 | 45624 | 45624 | 45624 | 45624 |
| `wind_speed_10m` | 45624 | 45624 | 45624 | 45624 | 45624 | 45624 | 45624 |
| `wind_speed_100m` | 45600 | 45600 | 45600 | 45600 | 45600 | 45600 | 45600 |
| `shortwave_radiation` | 46580 | 46580 | 46580 | 46580 | 46580 | 46580 | 46580 |

Empty cells per feature and zone, experiment Q:

| Feature | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| `price_lag_1` | 96 | 96 | 96 | 96 | 96 | 96 | 96 |
| `price_lag_2` | 192 | 192 | 192 | 192 | 192 | 192 | 192 |
| `price_lag_3` | 288 | 288 | 288 | 288 | 288 | 288 | 288 |
| `price_lag_4` | 384 | 384 | 384 | 384 | 384 | 384 | 384 |
| `price_lag_5` | 480 | 480 | 480 | 480 | 480 | 480 | 480 |
| `price_lag_6` | 576 | 576 | 576 | 576 | 576 | 576 | 576 |
| `price_lag_7` | 672 | 672 | 672 | 672 | 672 | 672 | 672 |
| `price_d1_mean` | 96 | 96 | 96 | 96 | 96 | 96 | 96 |
| `price_d1_min` | 96 | 96 | 96 | 96 | 96 | 96 | 96 |
| `price_d1_max` | 96 | 96 | 96 | 96 | 96 | 96 | 96 |
| `price_d1_last` | 96 | 96 | 96 | 96 | 96 | 96 | 96 |
| `hour` | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `quarter_hour` | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `weekday` | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `holiday` | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `load_forecast` | 0 | 0 | 0 | 96 | 96 | 96 | 96 |
| `load_forecast_lag_1` | 96 | 96 | 96 | 192 | 192 | 192 | 192 |
| `load_forecast_lag_7` | 672 | 672 | 672 | 768 | 768 | 768 | 768 |
| `wind_forecast` | 4 | 104 | 1920 | 480 | 480 | 480 | 480 |
| `wind_forecast_lag_1` | 100 | 200 | 2016 | 576 | 576 | 576 | 576 |
| `wind_forecast_lag_7` | 676 | 776 | 2592 | 1152 | 1152 | 1152 | 1152 |
| `solar_forecast` | 4 | 104 | 864 | 39844 | 39844 | 39844 | 39844 |
| `solar_forecast_lag_1` | 100 | 200 | 960 | 39844 | 39844 | 39844 | 39844 |
| `solar_forecast_lag_7` | 676 | 776 | 1536 | 39844 | 39844 | 39844 | 39844 |
| `actual_load_lag_2` | 192 | 207 | 193 | 192 | 192 | 192 | 192 |
| `temperature_2m` | 96 | 96 | 96 | 96 | 96 | 96 | 96 |
| `wind_speed_10m` | 96 | 96 | 96 | 96 | 96 | 96 | 96 |
| `wind_speed_100m` | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `shortwave_radiation` | 1660 | 1660 | 1660 | 1660 | 1660 | 1660 | 1660 |

Where the empty cells come from:

- A price lag of k days is empty on the first k days of a table: 24 hours or 96 quarter-hours per day.
- A forecast feature is empty where the processed table has a gap (DATA_NOTES, "Gaps that stay empty"), and its lags are empty one day and seven days later.
- The solar features of SE_1 to SE_4 are empty in every row.
- On the hourly frame the weather features are empty on the 45600 hours before 2024-03-15. `temperature_2m` and `wind_speed_10m` are also empty on the 24 hours of 2026-06-24. `shortwave_radiation` is also empty in the last hour of each of the 980 days with weather.
- The frames cover the validation and the test days too. Only counts were read there.

### 5. Checks

- Tests: 628 passed on 26 Nov 2026, before the LightGBM model was added. 130 of them were new with the feature builder: 17 for the weather cut, 9 for the weather in the backtest, 97 for the builder and 7 for the command.
- Every cell of the 14 saved frames was compared with a plain pandas computation on the whole table, which does not call the builder and does not go through `day_inputs`: 21635852 cells, 0 different, 0 empty in one of the two only. The largest difference is 1.1e-13.
- Each frame stands on exactly the time steps of its table, has no repeated timestamp and no infinite value, and ends with the last time step of 2026-11-19.
- The empty cells of the features at the target time equal what `config/approved_gaps.yaml` gives: 98 comparisons of zone, experiment and feature, 0 not equal.
- Value ranges on train days: 12 range rules on 14 frames, none broken. Hours are 0 to 23, quarter-hours 0 to 3, weekdays 0 to 6, and no load, wind, solar, wind speed or radiation value is below zero. Every price lag lies inside the price range of the train days.
- One thing stands out on train days: the actual load of SE_1 reaches 4428 MW where its load forecast never exceeds 2204, and that of SE_2 reaches 8477 against 3608. The values stay as they are.

Each cut was moved on purpose once, the tests were run, and the code was put back. The table was counted again on 2026-11-26, after the test for a weather run one hour after the run hour was added. This time each change was made in memory, no file was changed, and the whole suite of 628 tests was run. Every failed test is in one of the five test files that have a test that calls `day_inputs`: `tests/test_backtest.py`, `tests/test_cutoff.py`, `tests/test_features.py`, `tests/test_features_build.py` and `tests/test_stats.py`. Together these five files held 228 of the 628 tests. "Feature tests" are the failed tests of `tests/test_features.py` and `tests/test_features_build.py`. The changes behind the last two rows were chosen for this count: `skipna=True` instead of `skipna=False` in the sum of the forecast columns, and one comment line with a zone key added to the text read from `src/epf/features/builder.py`.

| Change | Failed tests | Of them feature tests |
|---|---|---|
| Price cut: end of D-1 to end of D | 55 | 31 |
| Day-ahead cut: end of D to end of D+1 | 18 | 2 |
| Actual load cut: end of D-2 to end of D-1 | 19 | 3 |
| Weather run cut: run of D-1 to run of D | 5 | 1 |
| Weather time cut: end of D to end of D+1 | 1 | 0 |
| Builder: every lag one day too short | 46 | 46 |
| Builder: radiation not moved by one hour | 3 | 3 |
| Builder: an empty wind column skipped in the sum | 2 | 2 |
| Builder: a zone name in the code | 1 | 1 |

- The weather time cut fails one test only. In a table like the real one the hours of D+1 come from the run of D, so the run cut removes them as well.

### 6. Limits

- No model has been trained. The evidence is linear and partly fitted and scored on the same rows.
- The features were not chosen on validation days. Which groups LightGBM uses is decided there.
- One feature list serves all seven zones. The weekly lag is weak in SE_1 and SE_2, and the Swedish zones have no solar feature.
- The French wind feature is onshore only, because the offshore forecast was dropped by the coverage gate (entry 32).
- 7 of the 90 ES test days, 6 to 12 November 2026, have no wind and no solar forecast, so those features are empty there.
- Weather has 830 train days, one point per zone, and a publication time taken from the Open-Meteo docs.
- The build takes about 28 seconds per zone on the hourly table. A model that builds its training rows at every weekly fit pays this each time.

### 7. How to run it again

```
.venv\Scripts\python -m epf.data.build_dataset
.venv\Scripts\python -m epf.features.build
```

- The second command prints the rows and the empty cells per feature and zone and writes `data/features/{experiment}/{ZONE}.parquet`, which git ignores.
- The evidence of sections 2 and 3, the cell comparison and the moved cuts were made with scripts outside the repo. Their printed output is in this file.

## LightGBM

Trained, compared, frozen and scored on 26 Nov 2026 (DECISIONS entries 82 to 91). The model is `src/epf/models/lgbm.py`. It reads the features of the section before this one and runs through the same backtest as the naive forecast and the statistical models. The results rows are in `reports/results/backtest_core.csv` (252 rows after this work), the losses per delivery day in `daily_core.csv` (16380 rows) and the quantile scores in `quantile_core.csv` (14 rows).

Two limits of the Swedish data hold for every table of this section. SE_4 has no usable solar forecast, and the three solar features are empty in SE_1 to SE_4. SE_1 and SE_2 are near-duplicates (DECISIONS entry 48), so the seven zones are not seven independent results.

### In short

- The LightGBM model is `lgbm_load_826_slow`: 400 trees with a learning rate of 0.025, grown on the squared error. It uses the price lags, the calendar, the load, wind and solar forecast and the actual load of D-2. That is 24 features on the hourly frame and 25 on the 15-minute frame. It uses no weather.
- On experiment H each weekly fit trains on a moving window: the 819 delivery days before the delivery day, which is `history_days: 826` minus the 7 days that the lags read. On experiment Q the 15-minute table is shorter than the window, and a fit trains on all of it: 258 to 314 days on the validation days (section 10).
- It was chosen from eleven settings. All eleven ran on the 60 validation days of experiment H for all seven zones. The rule was fixed before the runs: the lowest mean relative MAE over the seven zones wins (DECISIONS entries 87 and 88).
- The four best settings are a tie inside the noise of 60 days: 0.5316, 0.5359, 0.5379 and 0.5409. `lgbm_load_826_slow` won by the rule, not by a clear margin.
- Mean relative MAE over the seven zones: 0.5316 on validation H, 0.5782 on validation Q, 0.4716 on test H and 0.4792 on test Q. `mstl_182` has 0.6887, 0.6831, 0.5666 and 0.5691 on the same days.
- The load, wind and solar forecasts are what helps: they lower the mean from 0.6569 to 0.5539 against the price and the calendar alone. The actual load adds nothing. Weather is not settled.
- Quantile forecasts at five levels were added for the validation days. Their intervals are too narrow in every zone: the 90% interval holds 75% of the prices on experiment H and 73% on experiment Q. Nothing was recalibrated.
- Time: the eleven validation runs took 8164 seconds, which is 2 hours 16 minutes. The run on experiment Q took 220 seconds, the one test run 1179 seconds and the quantile run 1109 seconds.

### 1. How a fit builds its rows, and what the model sets

**The library.** `lightgbm` 4.7.0, pinned in `requirements.txt`. The model calls the native API, `lightgbm.train` on a `lightgbm.Dataset`. scikit-learn is not installed (DECISIONS entry 84).

**What a fit receives.** The backtest hands the model the inputs of delivery day D and nothing else. `day_inputs` of `src/epf/evaluation/cutoff.py` has cut them: prices through the end of D-1, the day-ahead forecasts through the end of D, the actual load through the end of D-2, and weather from runs that started at or before 00:00 UTC on D-1. The holiday dates of the country of the zone come with the inputs, so the model does not know its zone (entry 82). The model reads no file.

**The training rows** (entry 85).

- `known_table` sets the three table parts of the inputs side by side again. The result is one table that runs to the end of D. Its price is empty from 00:00 on D, and its actual load is empty from 00:00 on D-1.
- `training_days` lists the delivery days from the first day with a price plus 7 days, to D-1. The first 7 days are skipped because the longest lag reads them.
- `build_features` builds every training day T from that table. It cuts the table again with `day_inputs`, as if T were forecast on its own day. So a training row of T holds the prices through T-1, the forecasts through T and the actual load through T-2.
- There is one training row per market time unit of every training day. Its target is the price of that market time unit.
- A row without a price is dropped, because LightGBM would store its target as 0. An empty feature stays empty, and LightGBM handles it as a missing value. Nothing is filled and nothing is scaled.

**The window.** An entry with `history_days` receives that many days before D, as a moving window. The first 7 of them only feed the lags. So on the hourly table `history_days: 826` trains on 819 delivery days at every fit, and `history_days: 364` on 357. The 15-minute table is shorter than 826 days (section 10). An entry without `history_days` receives every day of its table. On experiment H it trains on 2723 delivery days at the first fit of the validation days and on 2779 at the last. A fit also trains on validation days that have already passed, up to the day before its own delivery day. No scored day is in the fit that forecasts it.

**Fit and forecast.** As for every model, a fit is made on the first scored day and then every 7th delivery day. That is 9 fits per zone on the validation days and 13 on the test days. Between two fits the trees stay as they are. The forecast of a day applies them to the features of that day, built from its own inputs.

**What the model sets itself** (entry 86).

- The objective of the entry: `regression` for the squared error or `regression_l1` for the absolute error. No other name is accepted.
- The number of trees of the entry, handed over as `num_boost_round`. It is fixed. There is no early stopping and no validation set inside a fit.
- `seed`: 42, the seed of the project.
- `deterministic: True` and `force_col_wise: True`, which the LightGBM docs name for the same result from the same rows and parameters.
- `verbosity: -1`, so a fit prints nothing.
- No `num_threads`. LightGBM uses its default number of threads.

**The ten allowed keys.** Under `params` an entry may set `learning_rate`, `num_leaves`, `max_depth`, `min_data_in_leaf`, `feature_fraction`, `bagging_fraction`, `bagging_freq`, `lambda_l1`, `lambda_l2` and `max_bin`. Every other key is refused before a fit: an alias of one of the ten, a round count, and a key that the model sets itself. An entry must hold `family`, `groups`, `objective`, `trees` and `params`, and may hold `history_days`. An unknown key of the entry is refused too. A value under `params` must be a number. An empty value, a list, a text, or true and false are refused when the model is built (added on 27 Nov 2026 after the final review).

**Calendar features as numbers.** `hour`, `weekday`, `holiday` and `quarter_hour` go in as numbers, not as categories.

**Two guards.** Before every forecast the model compares the feature names with those of the fit, in name and in order. At a fit, a refusal by LightGBM, for example for `num_leaves: 1`, becomes an error that names the config entry.

### 2. What the code relies on in `lightgbm` 4.7.0

Checked on 26 Nov 2026 before the model was written, against the installed package and the documentation of version 4.7.0. The runs used made-up data.

| Fact | Evidence | What the code does with it |
|---|---|---|
| The native API works without scikit-learn | `lightgbm.train` returned a `Booster`. `LGBMRegressor()` raised "scikit-learn is required" | Only `lightgbm.train`, `lightgbm.Dataset` and `Booster.predict` are called |
| `Booster.predict` takes the columns by their position. Names and order are not checked by default | Two swapped columns gave other numbers with no message. Renamed columns in the same order gave the same numbers | The model compares the names itself before every forecast |
| A missing label is stored as 0 | A fit with 3 empty labels equalled a fit with those labels set to 0.0, with no warning | Rows without a price are dropped before the fit |
| An unknown parameter key is ignored | `num_leafs: 4` left 31 leaves. With `verbosity: -1` no line was printed | Only the ten allowed keys pass |
| A round count among the parameters beats the number of trees | `num_boost_round=7` with `num_iterations: 3` gave 3 trees and no warning | Round counts and their aliases are refused |
| The level of a quantile fit is `alpha` | Default 0.9, no alias, one level per fit | The quantile model sets `alpha` for each level (section 12) |
| A feature that is empty in every row gets no split | The forecasts equalled those of a model trained without the column | The empty solar features of SE_1 to SE_4 need no special case |
| `verbosity` carries over to the next fit of the process | A fit without the key printed nothing after a quiet fit | The key is set in every fit |

Determinism, as measured: 13 settings were each fitted three times in one process, on 20000 rows with 28 columns. Every setting gave the same forecasts to the last bit on all three fits. The number of threads, `deterministic` and the histogram method did not change one bit. The seed changed a result only with `feature_fraction` or bagging switched on.

Determinism, as the docs state it: `deterministic` "should ensure the stable results when using the same data and the same parameters", and the docs ask for `force_col_wise` or `force_row_wise` with it. They also say that results "are expected to be different" between LightGBM versions, compilers and systems. So the same numbers are promised for one machine and one version only.

### 3. Timing of one zone before the plan

One whole zone was timed before the runs were planned, as the notes on `mstl_182` advise. The first zone of the config, validation days of experiment H, all seven feature groups, 100 trees, default parameters, all history. In memory, nothing written:

```
experiment H, first zone of the config, history_days None
entry: groups 7, trees 100, default parameters
checks all pass: True
fits: 9, seconds per fit: 26.9, 28.6, 32.4, 26.2, 25.5, 24.5, 24.3, 24.7, 25.8
  of which building the training rows: 26.6, 28.3, 32.1, 25.9, 25.2, 24.3, 24.0, 24.5, 25.4
  training rows and features at the first and the last fit: (65351, 28), (66695, 28)
forecast days: 60, seconds per forecast day: mean 0.030, max 0.042
sum of the fits 239.0 s, sum of the forecasts 1.8 s
day loop of the model (wall_seconds of the row): 241.2 s
backtest_zone in total, with reading and the naive reference: 242.0 s
peak memory: 364 MB
```

What it shows:

- A fit takes 24.3 to 32.4 seconds. Building the training rows takes 24.0 to 32.1 seconds of it. Growing the 100 trees takes the rest, about 0.3 seconds.
- A forecast takes 0.030 seconds per day.
- So `wall_seconds` of a LightGBM row is almost all feature building. It includes the rebuild of the training rows at every weekly fit: 9 times per zone on the validation days.
- This is why `wall_seconds` does not rank the settings by the cost of their trees. It follows the number of training days.
- The estimate from this zone was 241.2 seconds times seven zones, about 28 minutes for a setting on all history.

### 4. The eleven settings

Step 1 has eight settings with the defaults of LightGBM: a learning rate of 0.1 and 31 leaves. They differ in the feature groups and in the history. Step 2 has three settings. Each is the best setting of step 1, `lgbm_load_826`, with one change.

| Name | Step | Feature groups | Features on the hourly frame | History days | Training days per fit | Objective | Trees | Parameters |
|---|---|---|---|---|---|---|---|---|
| `lgbm_price` | 1 | price, calendar | 14 | all | 2723 to 2779 | `regression` | 100 | defaults |
| `lgbm_fcst` | 1 | price, calendar, load, wind and solar forecast | 23 | all | 2723 to 2779 | `regression` | 100 | defaults |
| `lgbm_load` | 1 | as `lgbm_fcst`, and actual load | 24 | all | 2723 to 2779 | `regression` | 100 | defaults |
| `lgbm_all` | 1 | as `lgbm_load`, and weather | 28 | all | 2723 to 2779 | `regression` | 100 | defaults |
| `lgbm_load_826` | 1 | as `lgbm_load` | 24 | 826 | 819 | `regression` | 100 | defaults |
| `lgbm_all_826` | 1 | as `lgbm_all` | 28 | 826 | 819 | `regression` | 100 | defaults |
| `lgbm_load_364` | 1 | as `lgbm_load` | 24 | 364 | 357 | `regression` | 100 | defaults |
| `lgbm_all_364` | 1 | as `lgbm_all` | 28 | 364 | 357 | `regression` | 100 | defaults |
| `lgbm_load_826_l1` | 2 | as `lgbm_load` | 24 | 826 | 819 | `regression_l1` | 100 | defaults |
| `lgbm_load_826_slow` | 2 | as `lgbm_load` | 24 | 826 | 819 | `regression` | 400 | `learning_rate: 0.025` |
| `lgbm_load_826_leaves15` | 2 | as `lgbm_load` | 24 | 826 | 819 | `regression` | 100 | `num_leaves: 15` |

- Each setting is an entry under `models` in `config/config.yaml`, and that entry is copied into every results row. The `features` section of the config is not copied (section 14).
- The weather table starts on 2024-03-15. A window of 826 days before the first validation day starts on 2024-03-19, so it lies inside the weather period. 826 days are 118 weeks.
- In `lgbm_load_826_slow` a quarter of the learning rate with four times the trees counts as one change.
- The owner approved the settings and the rule on 26 Nov 2026, before any full run (entry 87).

### 5. The rule

Fixed before the runs, in the words of the rule for the statistical baseline: the winner is the setting with the lowest mean relative MAE over the seven zones on the validation days of experiment H, among the settings whose run passes every check. Run time is reported and does not decide. All eleven settings compete. A mean clearly below 0.42 would start a search for leakage before anything else.

### 6. Validation results, experiment H

60 validation days, 1440 hours per zone, runs of 26 Nov 2026 on the machine of the statistical baseline. Python 3.12.10, `lightgbm` 4.7.0, seed 42. Every run passed every check.

Relative MAE, as `python -m epf.evaluation.tables --experiment H --split validation` prints it. The rows are sorted by the mean. The command prints every model of the results file. The other 14 statistical settings are left out here. They are in section 7 of the statistical baseline.

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4909 | 0.5548 | 0.5707 | 0.6235 | 0.5122 | 0.4890 | 0.4797 | 0.5316 |
| lgbm_load_826 | 0.5073 | 0.5625 | 0.5674 | 0.6271 | 0.5160 | 0.4881 | 0.4832 | 0.5359 |
| lgbm_load_826_l1 | 0.5125 | 0.5498 | 0.5855 | 0.5816 | 0.5477 | 0.5018 | 0.4861 | 0.5379 |
| lgbm_all | 0.5725 | 0.5940 | 0.5813 | 0.5557 | 0.4891 | 0.5053 | 0.4884 | 0.5409 |
| lgbm_all_826 | 0.5229 | 0.5697 | 0.5803 | 0.6417 | 0.5084 | 0.4851 | 0.4927 | 0.5430 |
| lgbm_fcst | 0.5741 | 0.6002 | 0.5936 | 0.5776 | 0.5022 | 0.5236 | 0.5062 | 0.5539 |
| lgbm_load | 0.5724 | 0.5962 | 0.5912 | 0.5834 | 0.4970 | 0.5254 | 0.5127 | 0.5540 |
| lgbm_load_826_leaves15 | 0.5362 | 0.5724 | 0.5900 | 0.6282 | 0.5411 | 0.5050 | 0.5193 | 0.5560 |
| lgbm_load_364 | 0.5312 | 0.5559 | 0.5851 | 0.6734 | 0.5751 | 0.5002 | 0.5148 | 0.5622 |
| lgbm_all_364 | 0.5410 | 0.5643 | 0.5816 | 0.6578 | 0.5871 | 0.5246 | 0.5024 | 0.5655 |
| lgbm_price | 0.7064 | 0.6547 | 0.7248 | 0.6277 | 0.5887 | 0.6617 | 0.6340 | 0.6569 |
| mstl_182 | 0.7106 | 0.6521 | 0.7165 | 0.7317 | 0.6666 | 0.6596 | 0.6837 | 0.6887 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

MAE in EUR/MWh:

| Setting | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| `lgbm_load_826_slow` | 17.17 | 18.92 | 13.86 | 11.50 | 10.23 | 14.65 | 21.93 | 15.46 |
| `lgbm_load_826` | 17.74 | 19.18 | 13.77 | 11.56 | 10.31 | 14.62 | 22.09 | 15.61 |
| `lgbm_load_826_l1` | 17.93 | 18.75 | 14.21 | 10.72 | 10.94 | 15.03 | 22.23 | 15.69 |
| `lgbm_all` | 20.02 | 20.25 | 14.11 | 10.25 | 9.77 | 15.14 | 22.33 | 15.98 |
| `lgbm_all_826` | 18.29 | 19.42 | 14.09 | 11.83 | 10.16 | 14.53 | 22.52 | 15.83 |
| `lgbm_fcst` | 20.08 | 20.46 | 14.41 | 10.65 | 10.03 | 15.69 | 23.14 | 16.35 |
| `lgbm_load` | 20.02 | 20.32 | 14.35 | 10.76 | 9.93 | 15.74 | 23.44 | 16.37 |
| `lgbm_load_826_leaves15` | 18.76 | 19.52 | 14.32 | 11.58 | 10.81 | 15.13 | 23.74 | 16.27 |
| `lgbm_load_364` | 18.58 | 18.95 | 14.20 | 12.42 | 11.49 | 14.98 | 23.54 | 16.31 |
| `lgbm_all_364` | 18.92 | 19.24 | 14.12 | 12.13 | 11.73 | 15.72 | 22.97 | 16.40 |
| `lgbm_price` | 24.71 | 22.32 | 17.60 | 11.57 | 11.76 | 19.82 | 28.99 | 19.54 |
| `mstl_182` | 24.86 | 22.23 | 17.39 | 13.49 | 13.32 | 19.76 | 31.26 | 20.33 |
| naive | 34.98 | 34.09 | 24.28 | 18.44 | 19.98 | 29.96 | 45.72 | 29.63 |

RMSE in EUR/MWh:

| Setting | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| `lgbm_load_826_slow` | 27.20 | 26.03 | 18.87 | 19.68 | 16.85 | 20.43 | 31.40 | 22.92 |
| `lgbm_load_826` | 27.91 | 26.23 | 18.81 | 19.83 | 16.95 | 20.43 | 31.73 | 23.13 |
| `lgbm_load_826_l1` | 33.03 | 26.52 | 20.23 | 19.00 | 18.58 | 21.47 | 33.55 | 24.62 |
| `lgbm_all` | 31.48 | 26.95 | 20.20 | 18.17 | 16.01 | 21.07 | 31.67 | 23.65 |
| `lgbm_all_826` | 27.21 | 26.45 | 19.26 | 20.44 | 16.49 | 20.39 | 31.99 | 23.18 |
| `lgbm_fcst` | 31.78 | 27.42 | 20.50 | 18.36 | 16.84 | 21.71 | 32.31 | 24.13 |
| `lgbm_load` | 32.32 | 27.11 | 20.41 | 18.52 | 16.89 | 21.69 | 32.64 | 24.23 |
| `lgbm_load_826_leaves15` | 28.46 | 26.75 | 19.67 | 19.83 | 17.98 | 21.02 | 33.33 | 23.86 |
| `lgbm_load_364` | 31.23 | 26.53 | 19.51 | 20.73 | 17.86 | 20.42 | 33.63 | 24.27 |
| `lgbm_all_364` | 30.98 | 26.41 | 19.31 | 19.61 | 18.24 | 21.28 | 32.01 | 23.98 |
| `lgbm_price` | 39.18 | 31.18 | 25.63 | 19.31 | 18.91 | 26.52 | 40.92 | 28.81 |
| `mstl_182` | 40.28 | 29.48 | 23.29 | 21.75 | 21.17 | 26.38 | 43.56 | 29.42 |
| naive | 58.01 | 47.38 | 34.17 | 28.91 | 30.30 | 41.87 | 64.82 | 43.64 |

Time and memory. "Day loop" is `wall_seconds` of the results file, as in the statistical baseline. "Day loops per fit" is the sum of the day loops divided by the 63 fits of a run, with the forecasts in it. Peak memory is the highest value of the seven zones. "Command, start to end" is the wall clock of the whole command, from the log of the run.

| Setting | History days | Trees | Run started (UTC) | Day loops, sum (s) | Fastest zone (s) | Slowest zone (s) | Day loops per fit (s) | Peak memory (MB) | Command, start to end (s) |
|---|---|---|---|---|---|---|---|---|---|
| `lgbm_load_826_slow` | 826 | 400 | 15:44:14 | 436.8 | 58.9 | 66.1 | 6.93 | 315 | 443 |
| `lgbm_load_826` | 826 | 100 | 13:44:35 | 524.0 | 40.1 | 141.6 | 8.32 | 303 | 530 |
| `lgbm_load_826_l1` | 826 | 100 | 15:39:50 | 257.9 | 31.0 | 57.2 | 4.09 | 329 | 263 |
| `lgbm_all` | all | 100 | 15:09:05 | 1642.6 | 174.1 | 293.0 | 26.07 | 419 | 1648 |
| `lgbm_all_826` | 826 | 100 | 13:53:26 | 485.7 | 60.0 | 80.0 | 7.71 | 316 | 492 |
| `lgbm_fcst` | all | 100 | 14:21:53 | 1304.3 | 176.1 | 196.7 | 20.70 | 408 | 1311 |
| `lgbm_load` | all | 100 | 14:43:44 | 1513.4 | 174.2 | 244.0 | 24.02 | 416 | 1520 |
| `lgbm_load_826_leaves15` | 826 | 100 | 15:51:38 | 394.5 | 46.7 | 64.8 | 6.26 | 310 | 400 |
| `lgbm_load_364` | 364 | 100 | 13:38:32 | 157.9 | 14.9 | 38.5 | 2.51 | 288 | 163 |
| `lgbm_all_364` | 364 | 100 | 13:41:36 | 173.1 | 15.4 | 41.4 | 2.75 | 293 | 181 |
| `lgbm_price` | all | 100 | 14:01:39 | 1207.1 | 112.5 | 356.7 | 19.16 | 362 | 1213 |

What it shows:

- By the rule the winner is `lgbm_load_826_slow`, with a mean of 0.5316. The best setting of step 1 is `lgbm_load_826` with 0.5359.
- The owner froze `lgbm_load_826_slow` on 26 Nov 2026. It stands under `backtest.lightgbm_model` in the config (entry 88).
- Every LightGBM setting has a lower mean than `mstl_182`. The winner is ahead of `mstl_182` in every zone.
- The winner is best in SE_4 with 0.4797 and worst in SE_1 with 0.6235. Its mean MAE is 15.46 EUR/MWh, against 20.33 for `mstl_182` and 29.63 for the naive forecast.
- `lgbm_load_826_l1` is grown on the absolute error. Its mean MAE is close to the winner, 15.69 against 15.46, and its mean RMSE is higher, 24.62 against 22.92.
- The day loops of the eleven settings sum to 8097 seconds. The eleven commands took 8164 seconds.
- The run times are noisy, because other processes ran on the machine. They do not rank the settings: the setting with 400 trees took 443 seconds and the same setting with 100 trees 530 seconds.
- The day loops follow the number of training days: 1207 to 1643 seconds on all history, 258 to 524 seconds on 826 days and 158 to 173 seconds on 364 days.

### 7. How firm the choice is

Printed by `python -m epf.evaluation.firmness`, which lives in the repo with tests (entry 83). It reads `backtest_core.csv`, `daily_core.csv` and the saved forecasts and writes nothing. The bootstrap draws whole validation days with replacement, 2000 times with seed 42, and computes the mean relative MAE over the seven zones for each draw. The command for this output is in section 15.

```
Experiment H, validation days 2026-06-23 to 2026-08-21, zones ['DE_LU', 'FR', 'ES', 'SE_1', 'SE_2', 'SE_3', 'SE_4']

1. Recompute from the forecast files, without the harness metrics
   84 model and zone pairs. Largest relative difference of MAE and relative MAE to the saved rows: 0.0e+00
   forecasts outside the validation days or not 1440 per zone: 0. Actual prices that differ from the processed table: 0. Empty forecasts: 0
   (these three counts are over the files of the given models and of naive)
   mean of the daily MAE values, weighted by their market time units, against the pooled MAE, largest relative difference: 3.6e-16. Days per model and zone: [60]
   largest difference of one daily MAE in the daily file to the forecast files: 0.0e+00 EUR/MWh

2. Mean relative MAE over the 7 zones, by half of the days
                        first 30 days  last 30 days  all 60 days
lgbm_load_826_slow             0.5375        0.5365       0.5316
lgbm_load_826                  0.5378        0.5462       0.5359
lgbm_load_826_l1               0.5273        0.5545       0.5379
lgbm_all                       0.5386        0.5509       0.5409
lgbm_all_826                   0.5436        0.5536       0.5430
lgbm_fcst                      0.5500        0.5674       0.5539
lgbm_load                      0.5504        0.5669       0.5540
lgbm_load_826_leaves15         0.5571        0.5674       0.5560
lgbm_load_364                  0.5850        0.5493       0.5622
lgbm_all_364                   0.5801        0.5605       0.5655
lgbm_price                     0.6824        0.6422       0.6569
mstl_182                       0.7135        0.6694       0.6887

3. How often is each model the best of the 12 in a zone, and its median and mean over the zones
                        zones won  median over zones   mean
lgbm_load_826_slow              2             0.5122 0.5316
lgbm_load_826                   1             0.5160 0.5359
lgbm_load_826_l1                1             0.5477 0.5379
lgbm_all                        2             0.5557 0.5409
lgbm_all_826                    1             0.5229 0.5430
lgbm_fcst                       0             0.5741 0.5539
lgbm_load                       0             0.5724 0.5540
lgbm_load_826_leaves15          0             0.5411 0.5560
lgbm_load_364                   0             0.5559 0.5622
lgbm_all_364                    0             0.5643 0.5655
lgbm_price                      0             0.6547 0.6569
mstl_182                        0             0.6837 0.6887
   best model per zone: {'DE_LU': 'lgbm_load_826_slow', 'FR': 'lgbm_load_826_l1', 'ES': 'lgbm_load_826', 'SE_1': 'lgbm_all', 'SE_2': 'lgbm_all', 'SE_3': 'lgbm_all_826', 'SE_4': 'lgbm_load_826_slow'}

4. Bootstrap over the 60 days (2000 resamples of whole days, seed 42):
   difference in mean relative MAE over the 7 zones, other model minus lgbm_load_826_slow
   lgbm_load_826           mean +0.0044   95% interval -0.0013 to +0.0093   share of resamples where lgbm_load_826_slow is better: 95.1%
   lgbm_load_826_l1        mean +0.0059   95% interval -0.0139 to +0.0229   share of resamples where lgbm_load_826_slow is better: 74.5%
   lgbm_all                mean +0.0093   95% interval -0.0152 to +0.0349   share of resamples where lgbm_load_826_slow is better: 76.3%
   lgbm_all_826            mean +0.0116   95% interval +0.0039 to +0.0196   share of resamples where lgbm_load_826_slow is better: 99.9%
   lgbm_fcst               mean +0.0223   95% interval -0.0036 to +0.0523   share of resamples where lgbm_load_826_slow is better: 94.7%
   lgbm_load               mean +0.0223   95% interval -0.0036 to +0.0537   share of resamples where lgbm_load_826_slow is better: 94.9%
   lgbm_load_826_leaves15  mean +0.0245   95% interval +0.0164 to +0.0322   share of resamples where lgbm_load_826_slow is better: 100.0%
   lgbm_load_364           mean +0.0309   95% interval +0.0135 to +0.0498   share of resamples where lgbm_load_826_slow is better: 100.0%
   lgbm_all_364            mean +0.0346   95% interval +0.0188 to +0.0512   share of resamples where lgbm_load_826_slow is better: 100.0%
   lgbm_price              mean +0.1260   95% interval +0.0887 to +0.1702   share of resamples where lgbm_load_826_slow is better: 100.0%
   mstl_182                mean +0.1588   95% interval +0.1167 to +0.2062   share of resamples where lgbm_load_826_slow is better: 100.0%

5. Mean relative MAE over the 6 zones without SE_2
lgbm_load_826_slow       0.5348
lgbm_load_826_l1         0.5362
lgbm_load_826            0.5393
lgbm_all_826             0.5487
lgbm_all                 0.5495
lgbm_load_826_leaves15   0.5585
lgbm_load_364            0.5601
lgbm_all_364             0.5620
lgbm_fcst                0.5626
lgbm_load                0.5635
lgbm_price               0.6682
mstl_182                 0.6924

6a. Relative MAE by hour of the day (Europe/Berlin), mean over the 7 zones
      lgbm_load_826_slow  lgbm_load_826  lgbm_load_826_l1  lgbm_all  lgbm_all_826  lgbm_fcst  lgbm_load  lgbm_load_826_leaves15  lgbm_load_364  lgbm_all_364  lgbm_price  mstl_182
hour
0                 0.5150         0.5224            0.4781    0.5133        0.5188     0.5184     0.5178                  0.5511         0.5200        0.5269      0.4538    0.4327
1                 0.5220         0.5244            0.4695    0.5327        0.5120     0.5290     0.5330                  0.5467         0.5251        0.5371      0.4738    0.4939
2                 0.5103         0.5210            0.4697    0.5095        0.5038     0.5175     0.5170                  0.5217         0.5131        0.5232      0.4965    0.5307
3                 0.4925         0.4969            0.4597    0.5013        0.4889     0.5108     0.5073                  0.5051         0.4788        0.4949      0.5116    0.5457
4                 0.4847         0.4849            0.4703    0.5028        0.4916     0.5125     0.5111                  0.5058         0.4969        0.5081      0.5174    0.5625
5                 0.4923         0.4884            0.4762    0.5091        0.4917     0.5015     0.5068                  0.5139         0.5144        0.5212      0.5434    0.5663
6                 0.5329         0.5340            0.5021    0.5208        0.5285     0.5137     0.5165                  0.5531         0.5639        0.5567      0.5748    0.5614
7                 0.5202         0.5314            0.5174    0.5241        0.5366     0.5096     0.5123                  0.5405         0.5637        0.5835      0.6162    0.6097
8                 0.5096         0.5232            0.5271    0.5211        0.5386     0.5145     0.5098                  0.5349         0.5681        0.5741      0.6316    0.6252
9                 0.5179         0.5256            0.5362    0.5234        0.5383     0.5290     0.5241                  0.5430         0.5497        0.5539      0.6860    0.6706
10                0.5549         0.5520            0.5597    0.5705        0.5756     0.5909     0.5855                  0.5759         0.5970        0.6016      0.7288    0.7670
11                0.5555         0.5570            0.5629    0.5887        0.5830     0.6076     0.6113                  0.5872         0.6051        0.6063      0.7479    0.8101
12                0.5873         0.5938            0.5889    0.6237        0.6107     0.6685     0.6649                  0.6275         0.6409        0.6386      0.8074    0.8833
13                0.5888         0.5932            0.5967    0.6443        0.6096     0.6956     0.6987                  0.6379         0.6470        0.6359      0.8509    0.9127
14                0.5661         0.5613            0.5721    0.6241        0.5854     0.6851     0.6842                  0.6242         0.6212        0.6205      0.8340    0.8891
15                0.5517         0.5521            0.5608    0.6080        0.5820     0.6411     0.6381                  0.5930         0.5968        0.6056      0.7800    0.8246
16                0.5453         0.5490            0.5539    0.5792        0.5619     0.5994     0.6041                  0.5712         0.5864        0.5809      0.7313    0.7661
17                0.5203         0.5329            0.5348    0.5303        0.5332     0.5395     0.5470                  0.5376         0.5519        0.5423      0.6911    0.7292
18                0.5066         0.5100            0.5233    0.4795        0.5055     0.4946     0.4990                  0.5152         0.5403        0.5361      0.6531    0.6940
19                0.5182         0.5243            0.5503    0.5070        0.5242     0.5116     0.5116                  0.5273         0.5390        0.5434      0.6511    0.7271
20                0.5339         0.5451            0.5636    0.5040        0.5393     0.5278     0.5233                  0.5438         0.5561        0.5553      0.6502    0.7342
21                0.5674         0.5690            0.6291    0.5375        0.5727     0.5414     0.5396                  0.5951         0.5852        0.5878      0.6720    0.7397
22                0.5910         0.5894            0.6165    0.5813        0.5855     0.5869     0.5854                  0.6160         0.6115        0.6270      0.6994    0.7526
23                0.6378         0.6409            0.6061    0.6526        0.6587     0.6471     0.6555                  0.6586         0.6506        0.6840      0.7434    0.7776

6b. Relative MAE of lgbm_load_826_slow by hour of the day (Europe/Berlin) and zone
      DE_LU     FR     ES   SE_1   SE_2   SE_3   SE_4   mean
hour
0    0.6135 0.7010 0.6077 0.4194 0.4243 0.4220 0.4170 0.5150
1    0.6117 0.7470 0.5331 0.4449 0.4705 0.4159 0.4311 0.5220
2    0.6291 0.6277 0.5438 0.4655 0.4623 0.4190 0.4247 0.5103
3    0.6126 0.5309 0.5040 0.5048 0.4589 0.4037 0.4326 0.4925
4    0.5427 0.5607 0.4547 0.5431 0.4269 0.4369 0.4280 0.4847
5    0.5127 0.6142 0.4428 0.5853 0.4536 0.4200 0.4178 0.4923
6    0.5997 0.6517 0.5038 0.6190 0.4836 0.4455 0.4273 0.5329
7    0.5336 0.6661 0.4382 0.6429 0.4888 0.4325 0.4390 0.5202
8    0.4982 0.6474 0.4290 0.6044 0.5016 0.4158 0.4707 0.5096
9    0.5199 0.5511 0.5035 0.6115 0.4572 0.4711 0.5111 0.5179
10   0.6057 0.5512 0.5900 0.6322 0.4709 0.4467 0.5872 0.5549
11   0.5369 0.5406 0.6345 0.6393 0.5006 0.4682 0.5685 0.5555
12   0.5228 0.5483 0.6894 0.6644 0.6002 0.5394 0.5469 0.5873
13   0.4890 0.5002 0.7050 0.6803 0.6169 0.5757 0.5549 0.5888
14   0.4303 0.4903 0.6909 0.6939 0.6003 0.5458 0.5109 0.5661
15   0.4437 0.4905 0.6922 0.7015 0.5633 0.4837 0.4870 0.5517
16   0.4322 0.4646 0.6242 0.6623 0.5492 0.5289 0.5555 0.5453
17   0.4163 0.4717 0.6119 0.6381 0.5561 0.5205 0.4272 0.5203
18   0.3957 0.4741 0.5600 0.6422 0.5454 0.4527 0.4760 0.5066
19   0.3658 0.5138 0.4682 0.6612 0.5426 0.5561 0.5197 0.5182
20   0.4015 0.5743 0.5288 0.6495 0.5312 0.5638 0.4884 0.5339
21   0.4738 0.6043 0.6608 0.6769 0.5080 0.5718 0.4762 0.5674
22   0.6097 0.6045 0.5793 0.6985 0.5111 0.6065 0.5276 0.5910
23   0.8059 0.7207 0.5780 0.7421 0.5373 0.5642 0.5165 0.6378

6c. Mean relative MAE over the 7 zones by calendar week (Monday to Sunday)
            days  lgbm_load_826_slow  lgbm_load_826  lgbm_load_826_l1  lgbm_all  lgbm_all_826  lgbm_fcst  lgbm_load  lgbm_load_826_leaves15  lgbm_load_364  lgbm_all_364  lgbm_price  mstl_182
week from
2026-06-22     6              0.6621         0.6783            0.6790    0.7408        0.6644     0.7544     0.7653                  0.6775         0.6882        0.6911      0.8606    0.9158
2026-06-29     7              0.5974         0.5886            0.5476    0.5402        0.5858     0.5655     0.5700                  0.6135         0.6659        0.6289      0.7510    0.8159
2026-07-06     7              0.3495         0.3502            0.3660    0.3717        0.3592     0.3815     0.3742                  0.3703         0.3953        0.3922      0.4929    0.5112
2026-07-13     7              0.6023         0.6059            0.5828    0.5870        0.6239     0.6080     0.6037                  0.6249         0.6682        0.7058      0.7093    0.7895
2026-07-20     7              0.6420         0.6467            0.6438    0.6686        0.6824     0.6767     0.6759                  0.6858         0.6810        0.7065      0.9047    0.8905
2026-07-27     7              0.5809         0.5821            0.5547    0.5760        0.5976     0.5949     0.5975                  0.6112         0.6114        0.6030      0.7521    0.8294
2026-08-03     7              0.5356         0.5542            0.5330    0.5306        0.5242     0.5533     0.5467                  0.5504         0.5771        0.5806      0.6941    0.7632
2026-08-10     7              0.4741         0.4877            0.4861    0.5045        0.4873     0.5194     0.5164                  0.5063         0.4536        0.4753      0.5181    0.4999
2026-08-17     5              0.5285         0.5342            0.5955    0.5437        0.5625     0.5489     0.5535                  0.5533         0.5567        0.5741      0.5627    0.6011

6d. Days of lgbm_load_826_slow: delivery days with a daily MAE above naive, and the share of its summed absolute error in its 6 worst days
       days above naive  of days share in the 6 worst days
DE_LU                 7       60                     21.9%
FR                   13       60                     18.9%
ES                    8       60                     18.7%
SE_1                 15       60                     40.2%
SE_2                 12       60                     35.7%
SE_3                  7       60                     22.9%
SE_4                  8       60                     22.0%
   daily MAE above naive on 70 of the 420 days of all zones
```

The same command with two models gives the bootstrap line of one pair. Eight pairs, each "other model minus the model named first":

```
   difference in mean relative MAE over the 7 zones, other model minus lgbm_load_826
   lgbm_all_826  mean +0.0072   95% interval -0.0022 to +0.0175   share of resamples where lgbm_load_826 is better: 92.6%
   difference in mean relative MAE over the 7 zones, other model minus lgbm_load_364
   lgbm_all_364  mean +0.0037   95% interval -0.0079 to +0.0144   share of resamples where lgbm_load_364 is better: 75.0%
   difference in mean relative MAE over the 7 zones, other model minus lgbm_load
   lgbm_all  mean -0.0131   95% interval -0.0308 to +0.0003   share of resamples where lgbm_load is better: 3.1%
   difference in mean relative MAE over the 7 zones, other model minus lgbm_fcst
   lgbm_load  mean +0.0001   95% interval -0.0035 to +0.0034   share of resamples where lgbm_fcst is better: 51.1%
   difference in mean relative MAE over the 7 zones, other model minus lgbm_price
   lgbm_fcst  mean -0.1037   95% interval -0.1398 to -0.0714   share of resamples where lgbm_price is better: 0.0%
   difference in mean relative MAE over the 7 zones, other model minus lgbm_load_826
   lgbm_load  mean +0.0179   95% interval -0.0065 to +0.0472   share of resamples where lgbm_load_826 is better: 91.4%
   difference in mean relative MAE over the 7 zones, other model minus lgbm_load_826
   lgbm_load_364  mean +0.0265   95% interval +0.0096 to +0.0461   share of resamples where lgbm_load_826 is better: 99.9%
   difference in mean relative MAE over the 7 zones, other model minus mstl_182
   lgbm_price  mean -0.0329   95% interval -0.0788 to +0.0131   share of resamples where mstl_182 is better: 8.1%
```

What it shows:

- The first place is not firm. `lgbm_load_826` is behind the winner by 0.0044, and its interval holds zero: -0.0013 to +0.0093. The intervals of `lgbm_load_826_l1` and `lgbm_all` hold zero too. So the four best settings are a tie.
- The intervals of `lgbm_fcst` and `lgbm_load` also reach just below zero, with -0.0036. `lgbm_all_826`, `lgbm_load_826_leaves15`, the two settings on 364 days, `lgbm_price` and `mstl_182` are behind the winner.
- The halves disagree about the first place. `lgbm_load_826_l1` is first in the first 30 days, with 0.5273 against 0.5375. The winner is first in the last 30 days, with 0.5365.
- The winner's mean over all 60 days, 0.5316, is below its mean in both halves, 0.5375 and 0.5365. This is arithmetic, not an error. In each zone the 60-day ratio lies between the two half ratios, nearer to the half with the larger naive error. That half is not the same in every zone.
- The zones disagree. The winner is best in DE_LU and SE_4 only. `lgbm_all` is best in SE_1 and SE_2, `lgbm_load_826_l1` in FR, `lgbm_load_826` in ES and `lgbm_all_826` in SE_3.
- Without SE_2 the winner stays first with 0.5348. `lgbm_load_826_l1` is then second with 0.5362.
- By hour of the day the winner is best at hour 4 with 0.4847 and worst at hour 23 with 0.6378. At hour 0 the two settings that read prices only are ahead of the winner: `mstl_182` has 0.4327 and `lgbm_price` 0.4538, against 0.5150. The cause was not looked into.
- By week the winner lies between 0.3495 and 0.6621.
- The winner is worse than the naive forecast on 70 of the 420 zone-days: 15 in SE_1, 13 in FR and 12 in SE_2. In SE_1 and SE_2 the 6 worst days hold 40.2% and 35.7% of the summed absolute error. In the other zones they hold 18.7% to 22.9%.

### 8. What the comparison says about the inputs and the history

This is the answer to RQ2 for LightGBM on the validation days of experiment H. The differences are those of the pair lines of section 7. Each is the mean over the 2000 resamples, not the difference of the two table values. The two differ by up to 0.0011 in this table.

| Question | Settings compared | Mean relative MAE | Difference | 95% interval | Reading |
|---|---|---|---|---|---|
| Do the load, wind and solar forecasts help? | `lgbm_fcst` against `lgbm_price` | 0.5539 against 0.6569 | -0.1037 | -0.1398 to -0.0714 | Yes, clearly, and in every zone |
| Does the actual load of D-2 help on top? | `lgbm_load` against `lgbm_fcst` | 0.5540 against 0.5539 | +0.0001 | -0.0035 to +0.0034 | No |
| Does weather help, on 826 days? | `lgbm_all_826` against `lgbm_load_826` | 0.5430 against 0.5359 | +0.0072 | -0.0022 to +0.0175 | Not settled. The mean is worse with weather |
| Does weather help, on 364 days? | `lgbm_all_364` against `lgbm_load_364` | 0.5655 against 0.5622 | +0.0037 | -0.0079 to +0.0144 | Not settled |
| Does weather help, on all history? | `lgbm_all` against `lgbm_load` | 0.5409 against 0.5540 | -0.0131 | -0.0308 to +0.0003 | Not settled. The mean is better with weather |
| Are 364 days enough? | `lgbm_load_364` against `lgbm_load_826` | 0.5622 against 0.5359 | +0.0265 | +0.0096 to +0.0461 | No. 364 days are worse |
| Is all history worse than 826 days? | `lgbm_load` against `lgbm_load_826` | 0.5540 against 0.5359 | +0.0179 | -0.0065 to +0.0472 | Not settled |
| Does LightGBM beat `mstl_182` on prices alone? | `lgbm_price` against `mstl_182` | 0.6569 against 0.6887 | -0.0329 | -0.0788 to +0.0131 | Not settled |

- The gain of LightGBM over the statistical baseline comes from the forecast inputs. With the price and the calendar alone it is not clearly ahead of `mstl_182`.
- The frozen setting keeps the actual load, although it adds nothing. The best setting of step 1 had it, and step 2 changed one thing at a time.
- **The limit of the weather comparison on all history.** Weather exists from 2024-03-15 only. On all history 1893 of the 2723 training days of the first fit have empty weather features. A tree can split on whether a weather value is empty, and that marks the days from 2024-03-15. So the gain of `lgbm_all` over `lgbm_load` cannot be told apart from a model that treats the recent years on their own. This is reasoning from how LightGBM treats an empty value. It was not measured. On 826 and on 364 days, where every training day lies in the weather period, the mean is worse with weather.
- **The window is a trade between zones.** From `lgbm_load` to `lgbm_load_826` DE_LU improves from 0.5724 to 0.5073, and FR, ES, SE_3 and SE_4 improve too. SE_1 gets worse from 0.5834 to 0.6271, and SE_2 from 0.4970 to 0.5160. One window serves all zones (PROJECT_CONTEXT §1).
- The Swedish zones have no solar feature with a value, so "the forecasts" are the load and the wind forecast there. In SE_1 and SE_2 the results differ on these days, 0.6235 against 0.5122 for the winner, although their prices were identical in almost every hour before 2024-10-30 (entry 48).

### 9. Checks

The saved numbers against the forecast files. This is the first block of the output in section 7, printed on 26 Nov 2026 and again on 27 Nov 2026 with the same numbers:

- The MAE and the relative MAE of the 84 model and zone pairs were computed again from the forecast files, without the metric code of the backtest. The largest relative difference to the saved rows is 0.0e+00.
- No forecast lies outside the validation days, every zone has 1440 forecasts per setting, no forecast is empty, and every actual price equals the processed table.
- The daily losses of `daily_core.csv` agree with the forecast files: the largest difference of one daily MAE is 0.0e+00 EUR/MWh.

The rows:

- Each of the twelve validation runs printed 28 passed checks, 4 for each of the seven zones. After each of them the results files had 7 and 420 new rows and no removed line.
- The `naive_mae` of all 98 LightGBM rows equals the MAE of the saved naive row of the same experiment, split and zone.

The cuts, moved on purpose on 26 Nov 2026 with the finished model. Each change was made, the tests were run, and the code was put back. The suite had 765 tests then:

| Change | Failed tests | Where |
|---|---|---|
| Price cut: end of D-1 to end of D | 63 | `tests/test_features.py` 31, `tests/test_cutoff.py` 14, `tests/test_lgbm.py` 8, `tests/test_stats.py` 6, `tests/test_backtest.py` 4 |
| Training days of a fit end one day later | 3 | all in `tests/test_lgbm.py` |

Recomputed by a reviewer's own code, not by the code of the repo:

- The eleven config entries equal the approved values. Both results files only grew: 77 and 4620 lines were added and none was changed.
- The printed table of section 6 has 0 cells that differ from the results file. The relative MAE from the forecast files agrees with the rows within 3.6e-15.
- The halves, the means and the bootstrap lines of section 7 came out the same at seed 42, and stayed stable at two other seeds.
- On a training day T the values behind the cuts of T were changed. The training rows of T stayed the same to the last bit. Weather from a run after T-1 left the temperature of T empty.
- A fresh fit for the first validation day of DE_LU on experiment H gave the saved forecast to the last bit: 24 hours, largest difference 0.0. The same holds for the first validation day of DE_LU on experiment Q.
- The final review of 27 Nov 2026 made the forecasts of two more validation days again from the real tables: 2026-07-07, a day with a fit, and 2026-07-10, a day between two fits. It did so for `lgbm_load_826_slow` in DE_LU and SE_2 on experiment H and in DE_LU on experiment Q, for `lgbm_all_826` in DE_LU on experiment H, and for the quantile model in DE_LU on experiment H. All 10 forecasts equal the saved files to the last bit.
- In the same 10 cases every value behind the cuts of the day was replaced by noise, and the forecast was made again. It did not change by one bit. As a control, noise in the price of D-1 of the fit day, which the rule allows, changed all 10.
- The firmness command was first a script outside the repo. On the 15 statistical settings it gave the halves, the zones won, the bootstrap lines and the means without SE_2 of section 8 of the statistical baseline to the printed digits. The command of the repo then gave the output of that script again, for the statistical settings and for the LightGBM settings: 1096 and 927 numbers were compared, and 0 differ.

Leakage:

- The lowest relative MAE of any LightGBM setting in any zone on the validation days is 0.4797. No value is below 0.42, the published value for per-hour LightGBM in DE_LU (PROJECT_CONTEXT §7).
- No forecast equals its actual price (a reviewer's own code).

### 10. Experiment Q, validation

`lgbm_load_826_slow` with the same config entry, on the 15-minute table. No other LightGBM setting ran on experiment Q (entry 89). Run of 26 Nov 2026, started 16:11:34 UTC. Every check passed. The command took 220 seconds.

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.5304 | 0.5784 | 0.6227 | 0.6911 | 0.6059 | 0.5040 | 0.5152 | 0.5782 |
| mstl_182 | 0.6611 | 0.6528 | 0.7160 | 0.7267 | 0.6682 | 0.6617 | 0.6955 | 0.6831 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.5304 | 18.73 | 34.39 | 35.31 | 30.5 | 281 | 5760 |
| FR | 0.5784 | 20.14 | 28.56 | 34.83 | 26.8 | 285 | 5760 |
| ES | 0.6227 | 15.28 | 20.89 | 24.53 | 26.7 | 292 | 5760 |
| SE_1 | 0.6911 | 13.00 | 21.58 | 18.81 | 33.5 | 292 | 5760 |
| SE_2 | 0.6059 | 12.31 | 19.42 | 20.32 | 35.7 | 296 | 5760 |
| SE_3 | 0.5040 | 15.31 | 21.29 | 30.37 | 31.1 | 299 | 5760 |
| SE_4 | 0.5152 | 23.88 | 34.66 | 46.36 | 30.9 | 301 | 5760 |
| Mean | 0.5782 | 16.95 | 25.83 | 30.08 |  |  |  |

For comparison, `lgbm_load_826_slow` on experiment H validation:

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.4909 | 17.17 | 27.20 | 34.98 | 63.1 | 285 | 1440 |
| FR | 0.5548 | 18.92 | 26.03 | 34.09 | 64.6 | 297 | 1440 |
| ES | 0.5707 | 13.86 | 18.87 | 24.28 | 60.5 | 302 | 1440 |
| SE_1 | 0.6235 | 11.50 | 19.68 | 18.44 | 60.3 | 306 | 1440 |
| SE_2 | 0.5122 | 10.23 | 16.85 | 19.98 | 58.9 | 307 | 1440 |
| SE_3 | 0.4890 | 14.65 | 20.43 | 29.96 | 63.2 | 312 | 1440 |
| SE_4 | 0.4797 | 21.93 | 31.40 | 45.72 | 66.1 | 315 | 1440 |
| Mean | 0.5316 | 15.46 | 22.92 | 29.63 |  |  |  |

- The day loops sum to 215.3 seconds on experiment Q and to 436.8 seconds on experiment H.
- **The 826-day window never applies on experiment Q.** The 15-minute table starts on 2025-10-01. The model trains on 258 delivery days at the first fit of the validation days and on 314 at the last. The whole table holds 415 delivery days, so no fit reaches 826 days, on the test days either. The Q rows still carry `history_days` 826, the value of the entry.
- The Q values are worse than the H values in every zone: 0.5782 against 0.5316 in the mean. The cause was not measured. The Q training rows hold no July and no August of an earlier year, and the model has about a third of the training days.
- `mstl_182` has 0.6831 on these days. LightGBM is ahead of it in every zone.
- The setting was chosen on the hourly table and was not tuned on the 15-minute table.

### 11. Test run

Run once, on 26 Nov 2026, started 16:23:58 UTC, from commit `2ee511a`, after the frozen setting was committed and the owner said yes (entry 90). 90 test days, experiments H and Q. Every check passed in all 14 runs: 56 passed checks. The command took 1179 seconds. No other LightGBM setting has seen the test days.

Relative MAE on the test days, as `python -m epf.evaluation.tables --experiment H --split test` prints it, and the same command with `--experiment Q`. Experiment H:

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4048 | 0.4854 | 0.5155 | 0.4752 | 0.4296 | 0.5061 | 0.4846 | 0.4716 |
| mstl_182 | 0.4831 | 0.5151 | 0.6137 | 0.6439 | 0.6486 | 0.5499 | 0.5116 | 0.5666 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Experiment Q:

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4028 | 0.4789 | 0.5245 | 0.4936 | 0.4440 | 0.5030 | 0.5079 | 0.4792 |
| mstl_182 | 0.4901 | 0.5182 | 0.6181 | 0.6496 | 0.6466 | 0.5512 | 0.5101 | 0.5691 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

`lgbm_load_826_slow`, experiment H:

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.4048 | 27.90 | 38.50 | 68.92 | 100.6 | 285 | 2161 |
| FR | 0.4854 | 30.76 | 41.13 | 63.37 | 100.6 | 296 | 2161 |
| ES | 0.5155 | 23.70 | 33.25 | 45.97 | 100.5 | 303 | 2161 |
| SE_1 | 0.4752 | 14.85 | 24.74 | 31.25 | 91.5 | 305 | 2161 |
| SE_2 | 0.4296 | 15.66 | 27.45 | 36.44 | 99.9 | 311 | 2161 |
| SE_3 | 0.5061 | 29.31 | 40.07 | 57.91 | 101.5 | 312 | 2161 |
| SE_4 | 0.4846 | 38.74 | 55.16 | 79.95 | 99.8 | 314 | 2161 |
| Mean | 0.4716 | 25.85 | 37.19 | 54.83 |  |  |  |

`lgbm_load_826_slow`, experiment Q:

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.4028 | 27.89 | 39.15 | 69.26 | 64.2 | 333 | 8644 |
| FR | 0.4789 | 30.63 | 40.87 | 63.96 | 71.0 | 333 | 8644 |
| ES | 0.5245 | 24.34 | 34.95 | 46.42 | 70.5 | 334 | 8644 |
| SE_1 | 0.4936 | 15.78 | 25.25 | 31.98 | 68.7 | 334 | 8644 |
| SE_2 | 0.4440 | 16.50 | 28.12 | 37.16 | 63.5 | 334 | 8644 |
| SE_3 | 0.5030 | 29.34 | 40.69 | 58.33 | 60.7 | 338 | 8644 |
| SE_4 | 0.5079 | 40.97 | 58.01 | 80.67 | 73.8 | 340 | 8644 |
| Mean | 0.4792 | 26.49 | 38.15 | 55.39 |  |  |  |

- The day loops sum to 694.5 seconds on H and 472.2 seconds on Q, 1166.7 seconds in all. The peak memory was 340 MB.
- After the run `backtest_core.csv` had 14 new rows and `daily_core.csv` 1260, and no line was removed.
- The `naive_mae` of the 14 new rows equals the MAE of the saved naive test rows.
- 7 of the 90 ES test days, 6 to 12 November 2026, have no wind and no solar forecast. The model uses these inputs, so its ES features are empty there.

**Why the test means are lower than the validation means.** It is the same as for `mstl_182`. On experiment H the mean relative MAE fell from 0.5316 to 0.4716. The model did not get more accurate: its mean MAE rose from 15.46 to 25.85. The naive forecast got much worse: its mean MAE rose from 29.63 to 54.83. So the ratio fell because the price of 7 days before was a poor forecast in the autumn.

**DE_LU against the published value.** DE_LU has 0.4048 on H and 0.4028 on Q. That is below the published 0.42 for per-hour LightGBM in that zone (PROJECT_CONTEXT §7). The gap is less than 0.02, and the published value is for another period and other inputs. On the validation days DE_LU had 0.4909. The final review of 27 Nov 2026 looked for a leak behind this value. It used its own code and read the saved files only:

- The 14 test rows were computed again from the saved forecast files. The largest relative difference to the saved rows is 0.0e+00, and each daily MAE equals `daily_core.csv`.
- No forecast equals its actual price in any zone.
- In DE_LU on experiment H `mstl_182` has the lower daily MAE on 34 of the 90 test days.
- From validation to test the naive MAE of DE_LU on H rose from 34.98 to 68.92 EUR/MWh, and the LightGBM MAE from 17.17 to 27.90.
- `mstl_182`, which reads prices only, fell from 0.7106 to 0.4831 in relative MAE in DE_LU on H.

No fit was repeated on a test day, so no test forecast was made a second time. The reading of these numbers: a fall of this size needs no leak to explain it, because a model that reads prices only fell further. This is a reading, not a proof. The mean of the seven zones, 0.4716, lies inside the published range of 0.42 to 0.48. The Swedish values are 0.43 to 0.51 on H, against the published 0.43 to 0.48.

The test run must not be run again without asking. The test numbers are known from now on, and they must not steer any later choice.

### 12. Quantile forecasts

**The design** (entry 91).

- Five levels: 0.05, 0.25, 0.5, 0.75 and 0.95, under `backtest.quantile_levels` in the config. The levels 0.25 and 0.75 give the 50% interval, 0.05 and 0.95 the 90% interval.
- One set of trees per level, `LgbmQuantileModel` in `src/epf/models/lgbm.py`. Each is grown with the objective `quantile` and `alpha` set to the level. Everything else is the frozen entry: the same features, the same 400 trees and learning rate, the same training rows, the same window and the same weekly fits.
- Each level is fitted on its own, so the five values of a market time unit can cross. They are sorted before they are scored. `crossing_share` is the share of market time units in which sorting moved a value.
- The command is `python -m epf.evaluation.quantiles --split validation`. It writes `reports/results/quantile_core.csv` and saves the sorted forecasts under `data/forecasts/`. It never opens the results files of the backtest.
- The model is named `lgbm_load_826_slow_quantiles`. That name is not under `backtest.test_models`, so the test days are refused. Quantiles on the test days need another yes of the owner.

**The scores.** With e as the actual price minus the forecast of a level q, the pinball loss is the mean of the larger of q times e and (q - 1) times e. Lower is better. Coverage is the share of actual prices inside an interval, and a price on a bound counts as inside. Width is the mean distance between the two bounds.

Run once on the validation days of experiments H and Q, started on 26 Nov 2026 at 17:04:56 UTC. Every check passed: 70 passed checks, 5 for each zone and experiment. The command took 1109 seconds. Pinball losses and widths are in EUR/MWh.

Experiment H:

| Zone | Pinball 0.05 | Pinball 0.25 | Pinball 0.5 | Pinball 0.75 | Pinball 0.95 | Mean pinball | Coverage 50% | Width 50% | Coverage 90% | Width 90% | Crossing share | Day loop (s) | Peak memory (MB) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DE_LU | 2.43 | 6.66 | 8.91 | 7.90 | 4.03 | 5.9865 | 0.3569 | 21.21 | 0.7361 | 66.11 | 0.3132 | 111.5 | 322 |
| FR | 3.39 | 8.02 | 9.29 | 8.00 | 4.01 | 6.5406 | 0.3660 | 23.16 | 0.6840 | 68.86 | 0.2021 | 113.6 | 331 |
| ES | 2.77 | 5.88 | 6.96 | 5.83 | 2.81 | 4.8508 | 0.3500 | 17.83 | 0.6896 | 59.75 | 0.2910 | 112.2 | 336 |
| SE_1 | 1.18 | 3.92 | 5.38 | 5.16 | 2.97 | 3.7212 | 0.4222 | 11.80 | 0.8035 | 30.08 | 0.0924 | 99.1 | 340 |
| SE_2 | 0.98 | 3.83 | 5.40 | 5.03 | 3.36 | 3.7210 | 0.3569 | 10.96 | 0.7493 | 27.21 | 0.1896 | 103.5 | 344 |
| SE_3 | 1.93 | 5.93 | 7.42 | 6.69 | 3.03 | 4.9996 | 0.4382 | 19.73 | 0.8069 | 53.90 | 0.1403 | 83.8 | 344 |
| SE_4 | 3.46 | 8.82 | 10.76 | 8.77 | 4.05 | 7.1718 | 0.4035 | 28.71 | 0.8069 | 83.72 | 0.1903 | 83.4 | 344 |
| Mean | 2.30 | 6.15 | 7.73 | 6.77 | 3.46 | 5.2845 | 0.3848 | 19.06 | 0.7538 | 55.66 | 0.2027 |  |  |

Experiment Q:

| Zone | Pinball 0.05 | Pinball 0.25 | Pinball 0.5 | Pinball 0.75 | Pinball 0.95 | Mean pinball | Coverage 50% | Width 50% | Coverage 90% | Width 90% | Crossing share | Day loop (s) | Peak memory (MB) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DE_LU | 2.49 | 6.64 | 9.10 | 8.52 | 4.83 | 6.3174 | 0.3387 | 19.34 | 0.7372 | 64.82 | 0.3913 | 62.1 | 359 |
| FR | 3.59 | 8.35 | 10.04 | 8.61 | 4.37 | 6.9902 | 0.3234 | 21.16 | 0.6845 | 66.96 | 0.2931 | 67.4 | 359 |
| ES | 2.91 | 6.63 | 7.81 | 6.64 | 3.39 | 5.4789 | 0.3061 | 17.34 | 0.6392 | 60.67 | 0.3648 | 64.7 | 359 |
| SE_1 | 1.20 | 4.24 | 6.27 | 6.10 | 3.30 | 4.2227 | 0.3533 | 12.78 | 0.7913 | 35.76 | 0.1875 | 52.5 | 359 |
| SE_2 | 1.04 | 4.13 | 6.14 | 6.01 | 3.20 | 4.1038 | 0.3241 | 13.00 | 0.7785 | 37.22 | 0.2514 | 52.1 | 359 |
| SE_3 | 2.40 | 6.13 | 7.54 | 6.48 | 3.17 | 5.1431 | 0.3828 | 17.26 | 0.7599 | 52.62 | 0.3200 | 51.9 | 360 |
| SE_4 | 3.79 | 9.82 | 11.61 | 9.70 | 5.12 | 8.0063 | 0.3566 | 25.57 | 0.7387 | 76.51 | 0.3111 | 46.3 | 360 |
| Mean | 2.49 | 6.56 | 8.36 | 7.44 | 3.91 | 5.7518 | 0.3407 | 18.06 | 0.7328 | 56.37 | 0.3027 |  |  |

Twice the pinball loss at the level 0.5 is the MAE of the median forecast. It is set beside the MAE of the point forecast of `lgbm_load_826_slow`, in EUR/MWh:

| Zone | Twice pinball 0.5, H | Point MAE, H | Difference, H | Twice pinball 0.5, Q | Point MAE, Q | Difference, Q |
|---|---|---|---|---|---|---|
| DE_LU | 17.8237 | 17.1695 | +0.6542 | 18.2015 | 18.7285 | -0.5270 |
| FR | 18.5883 | 18.9155 | -0.3272 | 20.0759 | 20.1444 | -0.0686 |
| ES | 13.9204 | 13.8554 | +0.0651 | 15.6293 | 15.2757 | +0.3537 |
| SE_1 | 10.7567 | 11.4968 | -0.7401 | 12.5490 | 12.9993 | -0.4504 |
| SE_2 | 10.8070 | 10.2315 | +0.5754 | 12.2817 | 12.3111 | -0.0294 |
| SE_3 | 14.8318 | 14.6502 | +0.1815 | 15.0737 | 15.3067 | -0.2330 |
| SE_4 | 21.5203 | 21.9330 | -0.4128 | 23.2196 | 23.8834 | -0.6639 |

What it shows:

- **The intervals are too narrow in every zone and in both experiments.** The 50% interval holds 35% to 44% of the prices on H and 31% to 38% on Q. The 90% interval holds 68% to 81% on H and 64% to 79% on Q. In the mean the 90% interval holds 75% on H and 73% on Q.
- Nothing was recalibrated. The intervals are reported as the model gives them.
- Crossing is common. Sorting changed 9% to 31% of the hours on H and 19% to 39% of the quarter-hours on Q.
- The check on the median: twice the pinball loss at 0.5 is set beside the point MAE in the table above. The largest difference is 0.74 EUR/MWh on H and 0.66 on Q. The two need not be equal, because the point forecast is grown on the squared error. A reviewer's own code found that the trees of the level 0.5 equal a `regression_l1` fit of the same entry.
- The day loops sum to 707.0 seconds on H and 397.0 seconds on Q. The peak memory was 360 MB.

### 13. Run time: estimate against measured

The owner approved an estimate and a ceiling before the eleven validation runs, before the test run and before the quantile run. For the run on experiment Q no estimate is recorded. It ran under the ceiling of 45 minutes per run. The estimate for a setting on all history came from the one timed zone of section 3.

| Part | Estimate | Ceiling | Measured, command start to end |
|---|---|---|---|
| The eleven validation runs, experiment H | 3 hours 45 minutes | 5 hours in all, 45 minutes per run | 8164 seconds, which is 2 hours 16 minutes. The longest run took 1648 seconds |
| One setting on all history | about 28 minutes | 45 minutes | 1213 to 1648 seconds, which is 20 to 27 minutes |
| `lgbm_load_826_slow` on experiment Q, validation | none recorded | 45 minutes | 220 seconds |
| `lgbm_load_826_slow` on the test days, H and Q | 20 minutes | 60 minutes | 1179 seconds, which is 20 minutes |
| Quantiles on the validation days, H and Q | 30 minutes | 60 minutes | 1109 seconds, which is 18 minutes |

- The eleven runs took 60% of the estimated time.
- The estimate for a setting on all history, made from one whole timed zone, held.
- Other processes ran on the machine during the runs, so the times are noisy.

### 14. Limits

- The winner was picked among eleven settings on the same 60 days of one summer, so its validation value of 0.5316 is somewhat optimistic.
- The four best settings cannot be told apart on 60 days.
- The bootstrap treats the days as independent. Errors of neighbouring days are related, so its intervals are likely too narrow.
- Three parameter changes were tried, each alone. No grid was searched, and the calendar features were not tried as categories.
- The window of 826 days is a trade between zones: better in DE_LU, worse in SE_1 and SE_2 (section 8).
- On experiment Q the window never applies, the setting was not tuned there, and the training rows start in October 2025 (section 10).
- The weather comparison is not settled, and on all history it cannot separate weather from the recent years (section 8). The frozen setting uses no weather.
- The quantile intervals are too narrow and are not recalibrated. In the mean 20% of the hours and 30% of the quarter-hours had crossed values that were sorted.
- The load forecast and the wind and solar forecast are taken as known before the gate closure. For wind and solar this is an assumption (PROJECT_CONTEXT §5). The gain from 0.6569 to 0.5539 rests on these inputs.
- SE_4 has no usable solar forecast, and the solar features are empty in all four Swedish zones. SE_1 and SE_2 are near-duplicates, so the seven zones are not seven independent results.
- 7 of the 90 ES test days have no wind and no solar forecast.
- Determinism was measured on made-up tables and on real validation days. A fresh fit gave the saved forecast to the last bit on the first validation day of DE_LU on experiments H and Q, and in the final review on 2026-07-07 and 2026-07-10 (section 9). LightGBM states it for one machine and one version only.
- On 26 Nov 2026 at about 18:15 local time (12:45 UTC) a Visual Studio installer replaced the Visual C++ runtime of the machine, and `import lightgbm` failed until it had finished. The determinism runs of section 2 were made before that, the backtest runs after it. Every backtest command imports `lightgbm` now, also for the naive forecast and `mstl_182`.
- `wall_seconds` measures feature building, not the cost of the trees, and the run times are noisy.
- The checks of section 9 were made on the validation days. For the test days there are the checks of the run and the row counts of section 11. The final review of 27 Nov 2026 also computed the 14 test rows and every daily MAE again from the saved forecast files, with its own code and with no difference. No fit was repeated on a test day.
- A results row holds the config entry of the model in `model_params`. It does not hold the feature settings under `features` in the config: the price lags, the forecast lags and the columns summed into each forecast feature. A test in `tests/test_config.py` pins that section to the values of the freeze.
- `src/epf/evaluation/quantiles.py` repeats about 70 lines of `backtest.py`: the day loop and the set-up of a run. The owner kept it so. A test compares the inputs that the quantile loop hands over with those of the backtest.
- The test numbers are known from now on. They must not steer any later choice.

### 15. How to run it again

```
.venv\Scripts\python -m epf.data.build_dataset
.venv\Scripts\python -m epf.evaluation.backtest --model lgbm_load_826_slow --split validation --experiment H
.venv\Scripts\python -m epf.evaluation.backtest --model lgbm_load_826_slow --split validation --experiment Q
.venv\Scripts\python -m epf.evaluation.tables --experiment H --split validation
.venv\Scripts\python -m epf.evaluation.firmness --winner lgbm_load_826_slow --models lgbm_load_826_slow lgbm_load_826 lgbm_load_826_l1 lgbm_all lgbm_all_826 lgbm_fcst lgbm_load lgbm_load_826_leaves15 lgbm_load_364 lgbm_all_364 lgbm_price mstl_182 --without SE_2
.venv\Scripts\python -m epf.evaluation.firmness --winner lgbm_load_826 --models lgbm_load_826 lgbm_all_826
.venv\Scripts\python -m epf.evaluation.quantiles --split validation
```

- Any of the eleven names of section 4 can stand in place of `lgbm_load_826_slow` in the backtest command. A run adds rows to `backtest_core.csv` and replaces the rows of the same model, experiment, split and zone in `daily_core.csv`. The table and the firmness command use the newest row of a model and zone.
- The table command takes `--experiment H` or `Q` and `--split validation` or `test`. It only reads the results file, so it may be run for the test days.
- The sixth line is one pair of section 7. The model named first is the one the other is compared with.
- The quantile command adds 14 rows to `quantile_core.csv` at every run and writes its forecast files again. Do not run it again without asking (CLAUDE.md, Commands).
- Do not run `--model lgbm_load_826_slow --split test` again without asking. The test run was done once, and the ten other LightGBM settings are refused there.
- Do not run the quantile command with `--split test`. It is refused.
- Do not run the firmness command with `--split test`. It was run on the validation days only, and it refuses the test days unless every named model stands under `backtest.test_models`.
- The timing of section 3, the counts of training days, the moved cuts and the reviewers' recomputes of section 9 were made with scripts outside the repo. Their printed output is in this file.

The commits behind the numbers of this section, of 26 and 27 Nov 2026:

| Commit | What it holds |
|---|---|
| `00fbf74` | the holiday dates of a zone handed to every model through `DayInputs` |
| `972595d` | the command that prints the results table |
| `91d5eed` | `lightgbm` 4.7.0 pinned |
| `24c1294` | `src/epf/models/lgbm.py` and its tests |
| `8171bc7` | LightGBM errors as clean refusals, tests of the training day cuts |
| `b0c0103` | the eight settings of step 1 in the config |
| `05a6ab7` | the validation rows of the eight settings, experiment H |
| `be06db3` | the three settings of step 2 in the config |
| `5d5a95e` | the validation rows of the three settings, experiment H |
| `2853866` | `backtest.lightgbm_model: lgbm_load_826_slow` |
| `62b28d6` | the validation rows of `lgbm_load_826_slow`, experiment Q |
| `2ee511a` | `lgbm_load_826_slow` added to `backtest.test_models` |
| `96d48ee` | the test rows of `lgbm_load_826_slow` |
| `4ad9a9c` | the firmness command |
| `bbb2211` | the quantile model and the quantile command |
| `8cbafbc` | the quantile rows |

## Chronos-2 zero-shot

Wrapped, compared, frozen and scored on the validation days on 27 Nov 2026 (DECISIONS entries 92 to 100, approved on the same day, entry 102). The model is `src/epf/models/chronos2.py`. It reads the price history only and runs through the same backtest as the other models. Nothing is fitted on the prices of the project. After the validation runs `reports/results/backtest_core.csv` held 322 rows and `daily_core.csv` 20580. After the test run they hold 350 and 23100.

The frozen setting was scored on the test days once, after the owner said yes (section 13). The three other settings were not. SE_1 and SE_2 are near-duplicates (DECISIONS entry 48), so the seven zones are not seven independent results.

### In short

- The frozen setting is `chronos2_84`: `amazon/chronos-2` at the commit `29ec3766d36d6f73f0696f85560a422f50e8498c`, with the prices of the last 84 days as context. That is 2016 hours on the hourly table and 8064 quarter-hours on the 15-minute table.
- It was chosen from four context lengths: 14, 28, 56 and 84 days. All four ran on the 60 validation days of experiment H for all seven zones. The rule was fixed and committed before the runs: the lowest mean relative MAE over the seven zones wins (entry 97).
- The three longer contexts are a tie inside the noise of 60 days: 0.5551, 0.5584 and 0.5616. 14 days are clearly worse with 0.5946. The winner is the longest candidate, so the best length may lie above 84 days.
- Mean relative MAE over the seven zones: 0.5551 on validation H, 0.5837 on validation Q, 0.5080 on test H and 0.5382 on test Q. `lgbm_load_826_slow` has 0.5316, 0.5782, 0.4716 and 0.4792 on the same days, and `mstl_182` has 0.6887, 0.6831, 0.5666 and 0.5691.
- Chronos-2 reads prices only and is clearly ahead of `mstl_182`, which also reads prices only. Against the frozen LightGBM setting, which also reads the load, wind and solar forecasts, the gap is not settled on these 60 days: the bootstrap interval of the difference reaches from -0.0546 to +0.0038.
- Time on the CPU: the four runs on experiment H took 205 seconds from start to end, and the run on experiment Q took 162 seconds. A forecast takes 0.075 to 0.140 seconds on the hourly table and 0.375 seconds on the 15-minute table. The peak memory was 1028 MB.

### 1. How a forecast is made

**The library.** `chronos-forecasting` 2.3.2 on `torch` 2.15.0+cpu, both pinned in `requirements.txt` (entry 92). `transformers` 5.24.1, `huggingface_hub` 2.5.0 and `accelerate` 1.16.0 came with them and are not pinned.

**The model.** `amazon/chronos-2`, 478 MB of weights. The config pins the commit under `foundation_models.chronos2` (entry 93). The model repo was last changed on 2026-06-05, before the first validation day, so the weights hold no price of a scored day.

**What the model receives.** The backtest hands the wrapper the inputs of delivery day D. The wrapper reads two things: the prices, which end before 00:00 market time on D, and the market time units of D. It reads no other column and no file.

**The context.** `price_context` in `src/epf/models/zero_shot.py` takes the last `context_days` times 24 hourly or 96 quarter-hour prices, oldest first (entry 94). The count is in market time units, not in clock time. A context with an empty price stops the run. The processed tables have no empty price, so this never happened.

**The forecast.** One call of `predict_quantiles` per zone and delivery day, with one series, the context length, and the number of market time units of D as the horizon: 24 hours or 96 quarter-hours on the validation days. The point forecast is the 0.5 quantile, the median (entry 95). The model scales the context itself. Nothing is scaled, filled or cut by the wrapper.

**Fit.** `fit` loads the weights the first time it is called and estimates nothing. The backtest still calls it on the first scored day and every 7th day, as for every model.

**The seed.** The seed of the project, 42, goes to `torch.manual_seed` when the weights are loaded. It changes nothing: the model gave the same forecast under two torch seeds.

### 2. What the code relies on in `chronos-forecasting` 2.3.2

Checked on 27 Nov 2026 before the wrapper was written, against the installed source, the model card and the loaded model.

| Fact | Evidence | What the code does with it |
|---|---|---|
| The model card gives a context of 8192 steps and a horizon of 1024 | The loaded model printed `context_length 8192`, `prediction_length 1024`, 64 output patches of 16 steps | Every candidate fits: the longest context is 8064 steps and the longest horizon 100 |
| A context length above the limit is shortened, with a warning only | Source of `Chronos2Pipeline.predict` | The wrapper reads `model_context_length` and stops the run instead |
| `from_pretrained` takes a revision and a device | Loaded with the commit and `device_map="cpu"`, the model printed `device cpu` | `load_pipeline` hands over both from the config |
| `predict_quantiles` answers per series with (variates, steps, levels) and with a "mean" of (variates, steps) | Printed shapes `(1, 25, 1)` and `(1, 25)` for a horizon of 25 | The wrapper takes variate 0 and level 0 of the first answer |
| The "mean" is the median | The source says "the median is returned as the mean here", and a check printed that both are equal | The wrapper asks for the level 0.5 and names it the median |
| The model has 21 quantile levels, 0.01 to 0.99 | Printed from the loaded model | The level 0.5 is one of them, so nothing is interpolated |
| A forecast draws no random number | The same forecast under `torch.manual_seed(1)` and `(2)` | The seed is set once and does not matter |
| A negative forecast needs no setting | A sine between -35 and 25 gave a lowest forecast of -34.40 | No option is set |
| `lightgbm` and torch run in one process | A LightGBM fit, a Chronos-2 forecast and a second LightGBM fit ran without an error | The backtest module imports both model families |

### 3. Timing before the runs

Timed on 27 Nov 2026 on train days only, for both models, at the shortest and the longest candidate. The script printed seconds, the number of values and memory, and no error measure. "First call" holds the loading of the weights where a model was loaded for the first time. Both models ran in one process here, so the peak memory rows are not those of one model.

```
zone DE_LU days ['2026-06-20', '2026-06-21', '2026-06-22'] torch threads 12
AMD64 Family 26 Model 36 Stepping 0, AuthenticAMD | 12 cores, 24 threads | 59.6 GB RAM | Windows 11
chronos2   context  14 days  H  first call   3.6 s  3 days   0.20 s  per forecast  0.067 s  values 72  peak 982 MB
chronos2   context  14 days  Q  first call   0.1 s  3 days   0.30 s  per forecast  0.101 s  values 288  peak 986 MB
chronos2   context  84 days  H  first call   0.6 s  3 days   0.40 s  per forecast  0.132 s  values 72  peak 1021 MB
chronos2   context  84 days  Q  first call   0.4 s  3 days   1.05 s  per forecast  0.351 s  values 288  peak 1034 MB
timesfm25  context  14 days  H  first call   1.3 s  3 days   0.66 s  per forecast  0.219 s  values 72  peak 2335 MB
timesfm25  context  14 days  Q  first call   0.3 s  3 days   1.04 s  per forecast  0.347 s  values 288  peak 2335 MB
timesfm25  context  84 days  H  first call   1.7 s  3 days   1.12 s  per forecast  0.372 s  values 72  peak 3265 MB
timesfm25  context  84 days  Q  first call   0.9 s  3 days   2.82 s  per forecast  0.940 s  values 288  peak 3265 MB
projection: 420 forecasts per run (7 zones, 60 days)
chronos2   H   14 days     0.5 min
chronos2   H   28 days     0.6 min
chronos2   H   56 days     0.7 min
chronos2   H   84 days     0.9 min
chronos2   Q  frozen setting, at most (84 days)     2.5 min
timesfm25  H   14 days     1.5 min
timesfm25  H   28 days     1.7 min
timesfm25  H   56 days     2.2 min
timesfm25  H   84 days     2.6 min
timesfm25  Q  frozen setting, at most (84 days)     6.6 min
whole comparison, 8 runs on H and 2 on Q: 20 min = 0.33 hours
```

The projection of 20 minutes is far below the limit of 4 hours that the owner set for the comparison.

### 4. The four settings

| Name | Context days | Hours of context | Quarter-hours of context | Weekly seasons in the context |
|---|---|---|---|---|
| `chronos2_14` | 14 | 336 | 1344 | 2 |
| `chronos2_28` | 28 | 672 | 2688 | 4 |
| `chronos2_56` | 56 | 1344 | 5376 | 8 |
| `chronos2_84` | 84 | 2016 | 8064 | 12 |

- Each setting is an entry under `models` in `config/config.yaml`. The entry and the section `foundation_models.chronos2` are copied into every results row.
- The seasons of the price were measured on train days for the statistical baseline (section 2 of that part). The daily season is the strong one and the weekly season is weaker. A context should hold the longest season at least twice, so the shortest candidate is two weeks. All four are whole weeks.
- 84 days are 8064 quarter-hours, the most whole weeks inside the 8192 steps of the model. The same entry must fit both tables (entry 94).

### 5. The rule

Fixed and committed before the runs (entry 97, commit `95b65b6`), in the words of the earlier freezes: the winner is the setting with the lowest mean relative MAE over the seven zones on the validation days of experiment H, among the settings whose run passes every check. Run time is reported and does not decide. The four candidates of a model compete with each other. A mean clearly below 0.42 would start a search for leakage before anything else. Two settings with the same mean to four decimals: the shorter context wins.

### 6. Validation results, experiment H

60 validation days, 2026-06-23 to 2026-08-21, 1440 hours per zone. Runs of 27 Nov 2026 on the machine of the other models: `AMD64 Family 26 Model 36 Stepping 0, AuthenticAMD | 12 cores, 24 threads | 59.6 GB RAM | Windows 11`, on the CPU with 12 torch threads. Python 3.12.10, seed 42. Every run ended with exit code 0 and passed its four checks in all seven zones.

The table of every model, as `python -m epf.evaluation.tables --experiment H --split validation` prints it:

```
Relative MAE, experiment H, validation days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4909 | 0.5548 | 0.5707 | 0.6235 | 0.5122 | 0.4890 | 0.4797 | 0.5316 |
| lgbm_load_826 | 0.5073 | 0.5625 | 0.5674 | 0.6271 | 0.5160 | 0.4881 | 0.4832 | 0.5359 |
| lgbm_load_826_l1 | 0.5125 | 0.5498 | 0.5855 | 0.5816 | 0.5477 | 0.5018 | 0.4861 | 0.5379 |
| lgbm_all | 0.5725 | 0.5940 | 0.5813 | 0.5557 | 0.4891 | 0.5053 | 0.4884 | 0.5409 |
| lgbm_all_826 | 0.5229 | 0.5697 | 0.5803 | 0.6417 | 0.5084 | 0.4851 | 0.4927 | 0.5430 |
| lgbm_fcst | 0.5741 | 0.6002 | 0.5936 | 0.5776 | 0.5022 | 0.5236 | 0.5062 | 0.5539 |
| lgbm_load | 0.5724 | 0.5962 | 0.5912 | 0.5834 | 0.4970 | 0.5254 | 0.5127 | 0.5540 |
| chronos2_84 | 0.5874 | 0.5071 | 0.5463 | 0.6217 | 0.5893 | 0.5335 | 0.5006 | 0.5551 |
| lgbm_load_826_leaves15 | 0.5362 | 0.5724 | 0.5900 | 0.6282 | 0.5411 | 0.5050 | 0.5193 | 0.5560 |
| chronos2_56 | 0.5859 | 0.5118 | 0.5519 | 0.6147 | 0.5912 | 0.5404 | 0.5129 | 0.5584 |
| chronos2_28 | 0.6080 | 0.5234 | 0.5527 | 0.6176 | 0.5995 | 0.5350 | 0.4950 | 0.5616 |
| lgbm_load_364 | 0.5312 | 0.5559 | 0.5851 | 0.6734 | 0.5751 | 0.5002 | 0.5148 | 0.5622 |
| lgbm_all_364 | 0.5410 | 0.5643 | 0.5816 | 0.6578 | 0.5871 | 0.5246 | 0.5024 | 0.5655 |
| chronos2_14 | 0.6292 | 0.5681 | 0.6246 | 0.6376 | 0.6145 | 0.5497 | 0.5383 | 0.5946 |
| timesfm25_84 | 0.6398 | 0.6308 | 0.6763 | 0.6796 | 0.6525 | 0.5787 | 0.5508 | 0.6298 |
| timesfm25_56 | 0.6571 | 0.6119 | 0.6806 | 0.6999 | 0.6580 | 0.5881 | 0.5563 | 0.6360 |
| timesfm25_28 | 0.6494 | 0.6129 | 0.6830 | 0.7128 | 0.6517 | 0.6056 | 0.5646 | 0.6400 |
| timesfm25_14 | 0.7126 | 0.6353 | 0.6908 | 0.6731 | 0.6417 | 0.6279 | 0.6092 | 0.6558 |
| lgbm_price | 0.7064 | 0.6547 | 0.7248 | 0.6277 | 0.5887 | 0.6617 | 0.6340 | 0.6569 |
| mstl_182 | 0.7106 | 0.6521 | 0.7165 | 0.7317 | 0.6666 | 0.6596 | 0.6837 | 0.6887 |
| mstl_364 | 0.7106 | 0.6520 | 0.7165 | 0.7373 | 0.6706 | 0.6596 | 0.6838 | 0.6901 |
| mstl_91 | 0.7133 | 0.6538 | 0.7161 | 0.7382 | 0.6647 | 0.6612 | 0.6839 | 0.6902 |
| mstl_56 | 0.7358 | 0.6686 | 0.7208 | 0.7645 | 0.6931 | 0.6771 | 0.6900 | 0.7071 |
| arima_28 | 0.7805 | 0.7380 | 0.8053 | 0.6925 | 0.6529 | 0.6711 | 0.6870 | 0.7182 |
| arima_small_28 | 0.7917 | 0.7353 | 0.8808 | 0.6527 | 0.6511 | 0.6806 | 0.6763 | 0.7241 |
| arima_small_56 | 0.7844 | 0.7321 | 0.8697 | 0.6961 | 0.6434 | 0.6793 | 0.6830 | 0.7269 |
| arima_small_91 | 0.8106 | 0.7786 | 0.8601 | 0.6550 | 0.6599 | 0.6691 | 0.6804 | 0.7305 |
| mstl_28 | 0.7764 | 0.6997 | 0.7378 | 0.8319 | 0.7824 | 0.6920 | 0.7020 | 0.7460 |
| ets_56 | 0.9255 | 0.7698 | 0.8481 | 0.6952 | 0.6586 | 0.6752 | 0.6868 | 0.7513 |
| ets_28 | 0.9607 | 0.7739 | 0.8522 | 0.6903 | 0.6693 | 0.6712 | 0.6934 | 0.7587 |
| ets_91 | 0.9894 | 0.7783 | 0.8419 | 0.6767 | 0.6539 | 0.6810 | 0.6960 | 0.7596 |
| ets_182 | 0.9674 | 0.7925 | 0.8538 | 0.6754 | 0.6657 | 0.7064 | 0.7547 | 0.7737 |
| ets_364 | 1.0155 | 0.8010 | 0.8646 | 0.6775 | 0.6668 | 0.6910 | 0.7520 | 0.7812 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| ets_auto_56 | 1.5910 | 1.5868 | 1.2686 | 0.7314 | 0.6902 | 0.8390 | 0.9348 | 1.0917 |
```

The four settings. The MAE and the RMSE are means over the seven zones in EUR/MWh. "Day loops" is the sum of `wall_seconds` over the seven zones. The first of them holds the loading of the weights.

| Setting | Context days | Context steps | Run started (UTC) | Mean relative MAE | Mean MAE | Mean RMSE | Day loops, sum (s) | Seconds per forecast | Peak memory (MB) |
|---|---|---|---|---|---|---|---|---|---|
| `chronos2_14` | 14 | 336 | 2026-11-27T04:30:23Z | 0.5946 | 17.38 | 27.79 | 31.4 | 0.075 | 1024 |
| `chronos2_28` | 28 | 672 | 2026-11-27T04:31:00Z | 0.5616 | 16.36 | 26.14 | 39.9 | 0.095 | 1020 |
| `chronos2_56` | 56 | 1344 | 2026-11-27T04:31:46Z | 0.5584 | 16.30 | 25.96 | 50.4 | 0.120 | 1025 |
| `chronos2_84` | 84 | 2016 | 2026-11-27T04:32:43Z | 0.5551 | 16.17 | 25.82 | 58.7 | 0.140 | 1028 |

By the rule the winner is `chronos2_84` with a mean of 0.5551.

`chronos2_84` per zone:

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.5874 | 20.55 | 36.94 | 34.98 | 12.1 | 1008 | 1440 |
| FR | 0.5071 | 17.29 | 25.45 | 34.09 | 7.8 | 1014 | 1440 |
| ES | 0.5463 | 13.26 | 19.50 | 24.28 | 7.9 | 1019 | 1440 |
| SE_1 | 0.6217 | 11.46 | 19.79 | 18.44 | 7.9 | 1022 | 1440 |
| SE_2 | 0.5893 | 11.77 | 19.61 | 19.98 | 7.7 | 1024 | 1440 |
| SE_3 | 0.5335 | 15.98 | 23.04 | 29.96 | 7.7 | 1026 | 1440 |
| SE_4 | 0.5006 | 22.89 | 36.39 | 45.72 | 7.6 | 1028 | 1440 |
| Mean | 0.5551 | 16.17 | 25.82 | 29.63 |  |  |  |

### 7. How firm the choice is

The output of `python -m epf.evaluation.firmness --winner chronos2_84 --models chronos2_84 chronos2_56 chronos2_28 chronos2_14 lgbm_load_826_slow mstl_182 --without SE_2`, printed on 27 Nov 2026:

```
Experiment H, validation days 2026-06-23 to 2026-08-21, zones ['DE_LU', 'FR', 'ES', 'SE_1', 'SE_2', 'SE_3', 'SE_4']

1. Recompute from the forecast files, without the harness metrics
   42 model and zone pairs. Largest relative difference of MAE and relative MAE to the saved rows: 0.0e+00
   forecasts outside the validation days or not 1440 per zone: 0. Actual prices that differ from the processed table: 0. Empty forecasts: 0
   (these three counts are over the files of the given models and of naive)
   mean of the daily MAE values, weighted by their market time units, against the pooled MAE, largest relative difference: 3.6e-16. Days per model and zone: [60]
   largest difference of one daily MAE in the daily file to the forecast files: 0.0e+00 EUR/MWh

2. Mean relative MAE over the 7 zones, by half of the days
                    first 30 days  last 30 days  all 60 days
lgbm_load_826_slow         0.5375        0.5365       0.5316
chronos2_84                0.5728        0.5446       0.5551
chronos2_56                0.5737        0.5502       0.5584
chronos2_28                0.5686        0.5627       0.5616
chronos2_14                0.6080        0.5891       0.5946
mstl_182                   0.7135        0.6694       0.6887

3. How often is each model the best of the 6 in a zone, and its median and mean over the zones
                    zones won  median over zones   mean
lgbm_load_826_slow          4             0.5122 0.5316
chronos2_84                 2             0.5463 0.5551
chronos2_56                 1             0.5519 0.5584
chronos2_28                 0             0.5527 0.5616
chronos2_14                 0             0.6145 0.5946
mstl_182                    0             0.6837 0.6887
   best model per zone: {'DE_LU': 'lgbm_load_826_slow', 'FR': 'chronos2_84', 'ES': 'chronos2_84', 'SE_1': 'chronos2_56', 'SE_2': 'lgbm_load_826_slow', 'SE_3': 'lgbm_load_826_slow', 'SE_4': 'lgbm_load_826_slow'}

4. Bootstrap over the 60 days (2000 resamples of whole days, seed 42):
   difference in mean relative MAE over the 7 zones, other model minus chronos2_84
   lgbm_load_826_slow  mean -0.0239   95% interval -0.0546 to +0.0038   share of resamples where chronos2_84 is better: 5.0%
   chronos2_56         mean +0.0033   95% interval -0.0025 to +0.0091   share of resamples where chronos2_84 is better: 85.6%
   chronos2_28         mean +0.0065   95% interval -0.0073 to +0.0215   share of resamples where chronos2_84 is better: 83.1%
   chronos2_14         mean +0.0395   95% interval +0.0161 to +0.0638   share of resamples where chronos2_84 is better: 99.9%
   mstl_182            mean +0.1349   95% interval +0.0975 to +0.1798   share of resamples where chronos2_84 is better: 100.0%

5. Mean relative MAE over the 6 zones without SE_2
lgbm_load_826_slow   0.5348
chronos2_84          0.5494
chronos2_56          0.5529
chronos2_28          0.5553
chronos2_14          0.5913
mstl_182             0.6924

6a. Relative MAE by hour of the day (Europe/Berlin), mean over the 7 zones
      lgbm_load_826_slow  chronos2_84  chronos2_56  chronos2_28  chronos2_14  mstl_182
hour                                                                                  
0                 0.5150       0.3523       0.3525       0.3489       0.3491    0.4327
1                 0.5220       0.3841       0.3838       0.3773       0.3778    0.4939
2                 0.5103       0.3979       0.4000       0.3874       0.4008    0.5307
3                 0.4925       0.4152       0.4169       0.4051       0.4184    0.5457
4                 0.4847       0.4363       0.4350       0.4324       0.4481    0.5625
5                 0.4923       0.4664       0.4662       0.4708       0.4828    0.5663
6                 0.5329       0.4983       0.4966       0.5075       0.5385    0.5614
7                 0.5202       0.5143       0.5187       0.5313       0.5720    0.6097
8                 0.5096       0.5182       0.5227       0.5311       0.5844    0.6252
9                 0.5179       0.5286       0.5327       0.5373       0.6032    0.6706
10                0.5549       0.5627       0.5613       0.5661       0.6342    0.7670
11                0.5555       0.5838       0.5874       0.5968       0.6457    0.8101
12                0.5873       0.5924       0.5941       0.6086       0.6524    0.8833
13                0.5888       0.5910       0.5922       0.6071       0.6510    0.9127
14                0.5661       0.5803       0.5823       0.6020       0.6448    0.8891
15                0.5517       0.5787       0.5799       0.5877       0.6332    0.8246
16                0.5453       0.5939       0.5985       0.6009       0.6352    0.7661
17                0.5203       0.6282       0.6316       0.6335       0.6661    0.7292
18                0.5066       0.6146       0.6182       0.6169       0.6542    0.6940
19                0.5182       0.6302       0.6311       0.6317       0.6711    0.7271
20                0.5339       0.6302       0.6323       0.6312       0.6657    0.7342
21                0.5674       0.6605       0.6690       0.6601       0.6829    0.7397
22                0.5910       0.6841       0.6974       0.6903       0.6949    0.7526
23                0.6378       0.6818       0.7016       0.7000       0.6957    0.7776

6b. Relative MAE of chronos2_84 by hour of the day (Europe/Berlin) and zone
      DE_LU     FR     ES   SE_1   SE_2   SE_3   SE_4   mean
hour                                                        
0    0.4351 0.4120 0.4389 0.3435 0.3087 0.2547 0.2734 0.3523
1    0.4938 0.4786 0.3493 0.3676 0.3458 0.3212 0.3324 0.3841
2    0.5143 0.4437 0.3663 0.3921 0.3654 0.3539 0.3499 0.3979
3    0.5426 0.4162 0.3974 0.4228 0.3988 0.3787 0.3499 0.4152
4    0.5658 0.4135 0.4102 0.4685 0.4334 0.4025 0.3600 0.4363
5    0.5575 0.5144 0.3728 0.5277 0.4944 0.4191 0.3790 0.4664
6    0.5600 0.5979 0.4227 0.5631 0.5335 0.4255 0.3853 0.4983
7    0.5464 0.5981 0.4625 0.5789 0.5465 0.4572 0.4107 0.5143
8    0.5975 0.5640 0.4773 0.5731 0.5585 0.4402 0.4168 0.5182
9    0.6345 0.5019 0.4757 0.5657 0.5245 0.4995 0.4982 0.5286
10   0.6475 0.4863 0.5494 0.6075 0.5576 0.5494 0.5410 0.5627
11   0.6655 0.4616 0.6133 0.6338 0.5926 0.5547 0.5651 0.5838
12   0.6259 0.4748 0.6087 0.6493 0.6421 0.5912 0.5549 0.5924
13   0.5667 0.4420 0.6262 0.6695 0.6567 0.6177 0.5584 0.5910
14   0.5305 0.4394 0.6624 0.6857 0.6598 0.5798 0.5046 0.5803
15   0.4877 0.4401 0.6700 0.7092 0.6856 0.5633 0.4953 0.5787
16   0.5426 0.4563 0.6646 0.6794 0.6704 0.5979 0.5462 0.5939
17   0.6258 0.5313 0.7234 0.7130 0.6737 0.5818 0.5487 0.6282
18   0.6202 0.5615 0.6318 0.7426 0.6713 0.5478 0.5269 0.6146
19   0.6089 0.5157 0.5424 0.7494 0.6850 0.6935 0.6167 0.6302
20   0.6125 0.5972 0.4879 0.7301 0.7025 0.6821 0.5994 0.6302
21   0.5928 0.6213 0.5990 0.7383 0.6796 0.7178 0.6747 0.6605
22   0.6368 0.6419 0.6104 0.7577 0.7040 0.7374 0.7008 0.6841
23   0.6448 0.6721 0.5741 0.7508 0.7407 0.6908 0.6992 0.6818

6c. Mean relative MAE over the 7 zones by calendar week (Monday to Sunday)
            days  lgbm_load_826_slow  chronos2_84  chronos2_56  chronos2_28  chronos2_14  mstl_182
week from                                                                                         
2026-06-22     6              0.6621       0.7525       0.7626       0.7774       0.7982    0.9158
2026-06-29     7              0.5974       0.6831       0.6759       0.6465       0.7020    0.8159
2026-07-06     7              0.3495       0.3926       0.3963       0.3994       0.4290    0.5112
2026-07-13     7              0.6023       0.5761       0.5714       0.5688       0.6237    0.7895
2026-07-20     7              0.6420       0.6083       0.6247       0.6671       0.6774    0.8905
2026-07-27     7              0.5809       0.6073       0.6099       0.6143       0.6012    0.8294
2026-08-03     7              0.5356       0.5885       0.5974       0.6293       0.6321    0.7632
2026-08-10     7              0.4741       0.4426       0.4576       0.4525       0.5089    0.4999
2026-08-17     5              0.5285       0.5578       0.5573       0.5794       0.5949    0.6011

6d. Days of chronos2_84: delivery days with a daily MAE above naive, and the share of its summed absolute error in its 6 worst days
       days above naive  of days share in the 6 worst days
DE_LU                10       60                     27.5%
FR                   13       60                     19.9%
ES                   11       60                     21.1%
SE_1                 13       60                     39.8%
SE_2                 13       60                     38.6%
SE_3                 10       60                     22.2%
SE_4                 10       60                     24.8%
   daily MAE above naive on 80 of the 420 days of all zones
```

What it shows:

- **The three longer contexts are a tie.** Against the winner `chronos2_56` is +0.0033 (95% interval -0.0025 to +0.0091) and `chronos2_28` is +0.0065 (-0.0073 to +0.0215). Both intervals hold zero. In the first 30 days `chronos2_28` is the best of the four with 0.5686.
- **14 days are clearly worse**: +0.0395 (+0.0161 to +0.0638).
- **The winner is the longest candidate.** The mean falls with every longer context: 0.5946, 0.5616, 0.5584, 0.5551. A longer context was not tried, because 84 days are the most that fits the 15-minute table.
- **Chronos-2 is clearly ahead of `mstl_182`**: +0.1349 for `mstl_182` (+0.0975 to +0.1798). Both read the price history only.
- **Chronos-2 against the frozen LightGBM setting is not settled.** `lgbm_load_826_slow` is -0.0239 (-0.0546 to +0.0038), so LightGBM is ahead in the mean and the interval holds zero. LightGBM is the best of the six in DE_LU, SE_2, SE_3 and SE_4, `chronos2_84` in FR and ES, and `chronos2_56` in SE_1.
- **The two models are good at different hours.** `chronos2_84` has the lower relative MAE in the hours 0 to 7, from 0.3523 at hour 0. `lgbm_load_826_slow` has the lower one in the hours 8 to 23. The first hours of D lie close to the last known price of D-1, and the error of Chronos-2 grows through the day to 0.6841 at hour 22.
- Without SE_2 the mean of the winner is 0.5494.
- The winner has a daily MAE above the naive forecast on 80 of the 420 days of all zones. Its 6 worst days hold 19.9% of its error in FR and 39.8% in SE_1.

### 8. Experiment Q, validation

`chronos2_84` with the same config entry, on the 15-minute table. No other Chronos-2 setting ran on experiment Q (entry 99). Every check passed. The command took 162 seconds.

```
Relative MAE, experiment Q, validation days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.5304 | 0.5784 | 0.6227 | 0.6911 | 0.6059 | 0.5040 | 0.5152 | 0.5782 |
| chronos2_84 | 0.6147 | 0.5272 | 0.5860 | 0.6436 | 0.6478 | 0.5550 | 0.5115 | 0.5837 |
| timesfm25_84 | 0.6820 | 0.6716 | 0.6992 | 0.6544 | 0.6268 | 0.6172 | 0.5568 | 0.6440 |
| mstl_182 | 0.6611 | 0.6528 | 0.7160 | 0.7267 | 0.6682 | 0.6617 | 0.6955 | 0.6831 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
```

| Setting | Context days | Context steps | Run started (UTC) | Mean relative MAE | Mean MAE | Mean RMSE | Day loops, sum (s) | Seconds per forecast | Peak memory (MB) |
|---|---|---|---|---|---|---|---|---|---|
| `chronos2_84` | 84 | 8064 | 2026-11-27T04:42:58Z | 0.5837 | 17.18 | 28.27 | 157.6 | 0.375 | 1022 |

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.6147 | 21.71 | 40.30 | 35.31 | 27.7 | 1008 | 5760 |
| FR | 0.5272 | 18.36 | 28.55 | 34.83 | 21.9 | 1014 | 5760 |
| ES | 0.5860 | 14.38 | 21.48 | 24.53 | 21.6 | 1016 | 5760 |
| SE_1 | 0.6436 | 12.11 | 20.98 | 18.81 | 21.4 | 1017 | 5760 |
| SE_2 | 0.6478 | 13.16 | 21.83 | 20.32 | 21.8 | 1019 | 5760 |
| SE_3 | 0.5550 | 16.86 | 25.22 | 30.37 | 21.5 | 1019 | 5760 |
| SE_4 | 0.5115 | 23.72 | 39.54 | 46.36 | 21.7 | 1022 | 5760 |
| Mean | 0.5837 | 17.18 | 28.27 | 30.08 |  |  |  |

- The context is 84 days here too, which is 8064 quarter-hours, close to the limit of 8192.
- The Q values are worse than the H values in every zone: 0.5837 against 0.5551 in the mean. The cause was not measured.
- `lgbm_load_826_slow` has 0.5782 on these days and `mstl_182` 0.6831. Chronos-2 is below LightGBM in FR, ES, SE_1 and SE_4, and above it in DE_LU, SE_2 and SE_3.
- The setting was chosen on the hourly table and was not tuned on the 15-minute table.

### 9. Checks

**The runs.** Each of the five runs printed 28 passed checks, 4 for each of the seven zones: the scored days, the market time units, no empty forecast, and every forecast finite.

**The forecast files.** A script outside the repo audited the 35 saved files with plain pandas: the four settings on experiment H and the frozen one on experiment Q. It checks 13 things per file: the two columns, no empty cell, no repeated timestamp, the order, one row per market time unit of the validation days, 60 delivery days, a full count on every day, the actual prices against the processed table, finite forecasts, no forecast equal to its actual price, the MAE and the relative MAE against the saved row, and the counts of the saved row. "Outside train range" counts forecasts below the lowest or above the highest train price of the zone on that table. It is shown for information and is no check.

```
validation days 2026-06-23 to 2026-08-21, zones ['DE_LU', 'FR', 'ES', 'SE_1', 'SE_2', 'SE_3', 'SE_4']
chronos2_14   H DE_LU  rows  1440  forecast    -5.62 to   576.26  actual   -12.28 to   665.82  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_14   H FR     rows  1440  forecast    -5.96 to   294.53  actual    -9.75 to   338.86  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_14   H ES     rows  1440  forecast    -8.45 to   227.67  actual    -1.43 to   255.16  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_14   H SE_1   rows  1440  forecast   -33.86 to   128.50  actual   -28.20 to   167.64  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_14   H SE_2   rows  1440  forecast    -2.27 to   122.57  actual    -2.72 to   177.76  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_14   H SE_3   rows  1440  forecast     0.87 to   184.84  actual    -0.02 to   210.82  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_14   H SE_4   rows  1440  forecast     1.44 to   230.81  actual    -0.00 to   470.53  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_28   H DE_LU  rows  1440  forecast   -10.42 to   591.73  actual   -12.28 to   665.82  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_28   H FR     rows  1440  forecast   -16.35 to   277.35  actual    -9.75 to   338.86  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_28   H ES     rows  1440  forecast    -7.84 to   226.40  actual    -1.43 to   255.16  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_28   H SE_1   rows  1440  forecast   -36.89 to   119.96  actual   -28.20 to   167.64  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_28   H SE_2   rows  1440  forecast    -0.76 to   126.38  actual    -2.72 to   177.76  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_28   H SE_3   rows  1440  forecast     0.48 to   181.57  actual    -0.02 to   210.82  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_28   H SE_4   rows  1440  forecast     0.84 to   216.70  actual    -0.00 to   470.53  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_56   H DE_LU  rows  1440  forecast   -10.47 to   603.02  actual   -12.28 to   665.82  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_56   H FR     rows  1440  forecast   -14.67 to   268.89  actual    -9.75 to   338.86  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_56   H ES     rows  1440  forecast    -4.78 to   230.34  actual    -1.43 to   255.16  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_56   H SE_1   rows  1440  forecast   -37.06 to   115.37  actual   -28.20 to   167.64  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_56   H SE_2   rows  1440  forecast    -1.15 to   131.34  actual    -2.72 to   177.76  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_56   H SE_3   rows  1440  forecast     1.03 to   180.64  actual    -0.02 to   210.82  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_56   H SE_4   rows  1440  forecast     2.11 to   227.98  actual    -0.00 to   470.53  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_84   H DE_LU  rows  1440  forecast   -12.22 to   605.33  actual   -12.28 to   665.82  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_84   H FR     rows  1440  forecast   -15.49 to   284.62  actual    -9.75 to   338.86  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_84   H ES     rows  1440  forecast    -3.02 to   229.60  actual    -1.43 to   255.16  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_84   H SE_1   rows  1440  forecast   -36.02 to   109.45  actual   -28.20 to   167.64  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_84   H SE_2   rows  1440  forecast    -1.40 to   130.48  actual    -2.72 to   177.76  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_84   H SE_3   rows  1440  forecast     1.89 to   175.54  actual    -0.02 to   210.82  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_84   H SE_4   rows  1440  forecast     2.54 to   225.94  actual    -0.00 to   470.53  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_84   Q DE_LU  rows  5760  forecast    -3.84 to   703.54  actual   -18.49 to   747.10  outside train range   8  equal to actual 0  all 13 checks pass
chronos2_84   Q FR     rows  5760  forecast    -2.99 to   465.33  actual   -11.32 to   487.38  outside train range   3  equal to actual 0  all 13 checks pass
chronos2_84   Q ES     rows  5760  forecast    -0.54 to   254.86  actual    -2.00 to   290.00  outside train range   1  equal to actual 0  all 13 checks pass
chronos2_84   Q SE_1   rows  5760  forecast   -30.52 to   128.65  actual   -29.49 to   178.62  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_84   Q SE_2   rows  5760  forecast    -2.06 to   140.21  actual    -2.72 to   192.23  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_84   Q SE_3   rows  5760  forecast     1.26 to   200.72  actual    -0.03 to   250.09  outside train range   0  equal to actual 0  all 13 checks pass
chronos2_84   Q SE_4   rows  5760  forecast     1.84 to   267.87  actual    -0.03 to   532.21  outside train range   0  equal to actual 0  all 13 checks pass

35 files, 0 failed checks
```

**The same forecast again, and noise behind the cut.** The frozen setting forecast three validation days again from the real tables. Then every price from the delivery day on was replaced by noise, and the forecast was made once more. As a control the last price of D-1, which the rule allows, was raised by 50 EUR/MWh.

```
chronos2_84   H DE_LU  2026-06-23  units 24  fresh minus saved, largest 0.0e+00  noise from D on, largest change 0.0e+00  last price of D-1 plus 50, largest change 31.36
chronos2_84   H SE_2   2026-07-10  units 24  fresh minus saved, largest 0.0e+00  noise from D on, largest change 0.0e+00  last price of D-1 plus 50, largest change 39.74
chronos2_84   Q DE_LU  2026-06-23  units 96  fresh minus saved, largest 0.0e+00  noise from D on, largest change 0.0e+00  last price of D-1 plus 50, largest change 29.15
```

- A fresh forecast equals the saved file exactly.
- Noise in every price from D on does not change one value. The control changes the forecast by 29 to 40 EUR/MWh.

**The results files.** The first 253 lines of `backtest_core.csv` and the first 16381 lines of `daily_core.csv` equal the files before the runs. The ten runs of both models added 70 and 4200 lines, all with the split `validation`. The `naive_mae` of the 70 new rows equals the MAE of the saved naive row of the same experiment and zone.

**The tests.** 79 new tests for the two wrappers and what they share, and 7 for the config. In the wrapper tests a stub stands in place of the loaded model, so they need no network and no download. The suite has 1043 tests.

**Lines broken on purpose.** Each change was made, the 79 new tests were run, and the file was put back:

| Change | Failed tests of the 79 | Where |
|---|---|---|
| Price cut in `cutoff.py`: end of D-1 to end of D | 14 | all three new test files |
| The context is not cut to its length | 7 | all three new test files |
| `infer_is_positive` is not handed to TimesFM | 23 | `tests/test_timesfm25.py` |
| Chronos-2 is asked for the 0.9 quantile | 1 | `tests/test_chronos2.py` |

**Leakage.** The lowest relative MAE of any zero-shot row is 0.4950, `chronos2_28` in SE_4. No mean is below 0.42 (PROJECT_CONTEXT §7). No forecast equals its actual price. The weights are older than the validation days (section 1).

### 10. Run time: estimate against measured

| Part | Projected from the three train days | Measured, day loops | Measured, command start to end |
|---|---|---|---|
| `chronos2_14`, experiment H | 0.5 minutes | 31.4 seconds | 37 seconds |
| `chronos2_28`, experiment H | 0.6 minutes | 39.9 seconds | 46 seconds |
| `chronos2_56`, experiment H | 0.7 minutes | 50.4 seconds | 57 seconds |
| `chronos2_84`, experiment H | 0.9 minutes | 58.7 seconds | 65 seconds |
| `chronos2_84`, experiment Q | 2.5 minutes | 157.6 seconds | 162 seconds |

- The ten commands of both models took 1267 seconds from start to end, which is 21 minutes, against a projection of 20 minutes for the day loops.
- The peak memory of the five Chronos-2 runs was 1020 to 1028 MB.

### 11. Limits

- The winner was picked among four settings on the same 60 days of one summer, so 0.5551 is somewhat optimistic.
- The three longer contexts cannot be told apart on 60 days. The rule picked 84 days.
- The winner is the longest candidate. On the hourly table Chronos-2 could read up to 341 days. That was not tried, because the same entry must fit the 15-minute table.
- The bootstrap treats the days as independent. Errors of neighbouring days are related, so its intervals are likely too narrow.
- The model reads the price only: no calendar, no load, wind or solar forecast. Each zone is forecast alone. Chronos-2 with covariates is planned for M3.
- The forecast is a median. The RMSE of these rows is that of a median forecast (entry 95).
- No quantile or interval forecast of the model was scored.
- Whether Chronos-2 was trained on European electricity prices of earlier years is not known. The scored days are later than the weights.
- The runs were made on the CPU of one laptop. Other processes ran on the machine, so the times are noisy. No GPU run was made.
- The first run needs the network to fetch the weights. A run without a network was not tried.
- Only `torch`, `chronos-forecasting` and `timesfm` are pinned. Their own dependencies are not.
- The test days were scored once, without a bootstrap. The gaps between the models on the test days have no interval (section 13).

### 12. How to run it again

```
.venv\Scripts\python -m epf.data.build_dataset
.venv\Scripts\python -m epf.evaluation.backtest --model chronos2_84 --split validation --experiment H
.venv\Scripts\python -m epf.evaluation.backtest --model chronos2_84 --split validation --experiment Q
.venv\Scripts\python -m epf.evaluation.tables --experiment H --split validation
.venv\Scripts\python -m epf.evaluation.firmness --winner chronos2_84 --models chronos2_84 chronos2_56 chronos2_28 chronos2_14 lgbm_load_826_slow mstl_182 --without SE_2
```

- Any of the four names of section 4 can stand in place of `chronos2_84` in the backtest command. A run adds rows to `backtest_core.csv` and replaces the rows of the same model, experiment, split and zone in `daily_core.csv`.
- The first run downloads 478 MB of weights to the Hugging Face cache of the user, outside the repo.
- Do not run `--model chronos2_84 --split test` again without asking. The test run was done once (section 13). The three other Chronos-2 settings are refused there.
- The timing of section 3 and the checks of section 9 were made with scripts outside the repo. Their printed output is in this file.

### 13. Test run

`chronos2_84` on the 90 test days, experiments H and Q, run once on 27 Nov 2026 after the owner said yes (DECISIONS entry 101). The run started at 06:46:44 UTC. It passed 56 checks, 4 for each of the seven zones on each experiment. The command took 318 seconds. The test days hold the 25-hour day 2026-10-25, so one forecast has 25 hours or 100 quarter-hours. The three other Chronos-2 settings have not seen the test days.

The tables of every model that has test rows, as `python -m epf.evaluation.tables --split test` prints them for `--experiment H` and `--experiment Q`:

```
Relative MAE, experiment H, test days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4048 | 0.4854 | 0.5155 | 0.4752 | 0.4296 | 0.5061 | 0.4846 | 0.4716 |
| chronos2_84 | 0.4568 | 0.4773 | 0.5446 | 0.5426 | 0.5496 | 0.5242 | 0.4608 | 0.5080 |
| timesfm25_84 | 0.4807 | 0.5127 | 0.6070 | 0.5548 | 0.5563 | 0.5679 | 0.4936 | 0.5390 |
| mstl_182 | 0.4831 | 0.5151 | 0.6137 | 0.6439 | 0.6486 | 0.5499 | 0.5116 | 0.5666 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, experiment Q, test days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4028 | 0.4789 | 0.5245 | 0.4936 | 0.4440 | 0.5030 | 0.5079 | 0.4792 |
| chronos2_84 | 0.4718 | 0.4914 | 0.5889 | 0.5945 | 0.5946 | 0.5344 | 0.4920 | 0.5382 |
| timesfm25_84 | 0.4915 | 0.5232 | 0.6433 | 0.5840 | 0.6008 | 0.5855 | 0.5236 | 0.5646 |
| mstl_182 | 0.4901 | 0.5182 | 0.6181 | 0.6496 | 0.6466 | 0.5512 | 0.5101 | 0.5691 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
```

Experiment H, per zone:

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.4568 | 31.48 | 46.70 | 68.92 | 14.8 | 1010 | 2161 |
| FR | 0.4773 | 30.24 | 45.49 | 63.37 | 10.8 | 1017 | 2161 |
| ES | 0.5446 | 25.04 | 37.65 | 45.97 | 11.5 | 1022 | 2161 |
| SE_1 | 0.5426 | 16.96 | 29.50 | 31.25 | 11.3 | 1026 | 2161 |
| SE_2 | 0.5496 | 20.03 | 33.95 | 36.44 | 11.3 | 1030 | 2161 |
| SE_3 | 0.5242 | 30.36 | 42.22 | 57.91 | 11.3 | 1033 | 2161 |
| SE_4 | 0.4608 | 36.84 | 53.55 | 79.95 | 11.4 | 1037 | 2161 |
| Mean | 0.5080 | 27.28 | 41.30 | 54.83 |  |  |  |

Experiment Q, per zone:

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.4718 | 32.68 | 49.45 | 69.26 | 32.1 | 1060 | 8644 |
| FR | 0.4914 | 31.43 | 46.46 | 63.96 | 32.0 | 1064 | 8644 |
| ES | 0.5889 | 27.34 | 42.13 | 46.42 | 31.7 | 1064 | 8644 |
| SE_1 | 0.5945 | 19.01 | 32.73 | 31.98 | 32.0 | 1064 | 8644 |
| SE_2 | 0.5946 | 22.09 | 37.42 | 37.16 | 31.9 | 1064 | 8644 |
| SE_3 | 0.5344 | 31.17 | 43.92 | 58.33 | 32.5 | 1064 | 8644 |
| SE_4 | 0.4920 | 39.69 | 58.46 | 80.67 | 32.1 | 1064 | 8644 |
| Mean | 0.5382 | 29.06 | 44.37 | 55.39 |  |  |  |

- The mean relative MAE is 0.5080 on H and 0.5382 on Q. On the validation days it was 0.5551 and 0.5837.
- The test means are lower for the reason of DECISIONS entries 67 and 90: the naive forecast was much worse in the autumn. On experiment H its mean MAE rose from 29.63 to 54.83 EUR/MWh, and that of Chronos-2 from 16.17 to 27.28. So the model did not become more accurate.
- The order of the four models is the same as on the validation days, on both experiments: `lgbm_load_826_slow`, `chronos2_84`, `timesfm25_84`, `mstl_182`.
- LightGBM is ahead of Chronos-2 by 0.0364 on H and by 0.0590 on Q. On the validation days the gaps were 0.0235 and 0.0055. Chronos-2 is below LightGBM in FR and SE_4 on H, and in SE_4 on Q. No bootstrap was run on the test days, so these gaps have no interval.
- Chronos-2 is below TimesFM in all seven zones on H, and in six on Q, all but SE_1.
- The day loops sum to 82.4 seconds on H and to 224.3 seconds on Q. The peak memory was 1064 MB.
- 7 of the 90 ES test days, 6 to 12 Nov 2026, have no wind and no solar forecast. Chronos-2 reads prices only, so its ES values do not depend on them.

Checks after the run, for both zero-shot models:

- `backtest_core.csv` has 28 new lines and `daily_core.csv` has 2520, and no earlier line changed. The files now hold 350 and 23100 rows.
- The 28 saved test forecast files passed the 13 checks of section 9, with 90 delivery days and the count of each day compared with its market time units. The `naive_mae` of each new row equals the MAE of the saved naive test row, and each model has one test run.
- The lowest relative MAE of a new row is 0.4568, `chronos2_84` in DE_LU on experiment H. No mean is below 0.42, and no forecast equals its actual price.
- No test forecast was made a second time, and the firmness command was not run on the test days.

```
test days 2026-08-22 to 2026-11-19, 90 days, zones ['DE_LU', 'FR', 'ES', 'SE_1', 'SE_2', 'SE_3', 'SE_4']
chronos2_84   H DE_LU  rows  2161  longest day  25  forecast    -9.20 to   462.21  actual   -19.00 to   697.31  equal to actual 0  all 13 checks pass
chronos2_84   H FR     rows  2161  longest day  25  forecast    -4.04 to   432.45  actual    -3.93 to   533.64  equal to actual 0  all 13 checks pass
chronos2_84   H ES     rows  2161  longest day  25  forecast    -3.08 to   303.60  actual    -2.10 to   319.45  equal to actual 0  all 13 checks pass
chronos2_84   H SE_1   rows  2161  longest day  25  forecast     1.47 to   153.26  actual    -2.17 to   250.02  equal to actual 0  all 13 checks pass
chronos2_84   H SE_2   rows  2161  longest day  25  forecast    -0.07 to   150.95  actual    -4.04 to   297.84  equal to actual 0  all 13 checks pass
chronos2_84   H SE_3   rows  2161  longest day  25  forecast     1.10 to   422.06  actual    -4.30 to   465.15  equal to actual 0  all 13 checks pass
chronos2_84   H SE_4   rows  2161  longest day  25  forecast     2.34 to   499.31  actual    -1.25 to   737.80  equal to actual 0  all 13 checks pass
chronos2_84   Q DE_LU  rows  8644  longest day 100  forecast    -2.69 to   545.47  actual   -19.00 to   740.01  equal to actual 0  all 13 checks pass
chronos2_84   Q FR     rows  8644  longest day 100  forecast    -0.35 to   391.14  actual    -4.90 to   624.18  equal to actual 0  all 13 checks pass
chronos2_84   Q ES     rows  8644  longest day 100  forecast    -0.04 to   317.73  actual    -2.10 to   326.49  equal to actual 0  all 13 checks pass
chronos2_84   Q SE_1   rows  8644  longest day 100  forecast     0.28 to   158.41  actual    -2.67 to   278.15  equal to actual 0  all 13 checks pass
chronos2_84   Q SE_2   rows  8644  longest day 100  forecast    -1.60 to   165.50  actual    -4.62 to   337.83  equal to actual 0  all 13 checks pass
chronos2_84   Q SE_3   rows  8644  longest day 100  forecast    -0.53 to   402.53  actual    -5.05 to   499.23  equal to actual 0  all 13 checks pass
chronos2_84   Q SE_4   rows  8644  longest day 100  forecast     0.83 to   442.00  actual    -1.68 to   797.48  equal to actual 0  all 13 checks pass
timesfm25_84  H DE_LU  rows  2161  longest day  25  forecast   -35.89 to   369.80  actual   -19.00 to   697.31  equal to actual 0  all 13 checks pass
timesfm25_84  H FR     rows  2161  longest day  25  forecast   -44.56 to   349.80  actual    -3.93 to   533.64  equal to actual 0  all 13 checks pass
timesfm25_84  H ES     rows  2161  longest day  25  forecast   -20.76 to   313.04  actual    -2.10 to   319.45  equal to actual 0  all 13 checks pass
timesfm25_84  H SE_1   rows  2161  longest day  25  forecast    -3.03 to   118.99  actual    -2.17 to   250.02  equal to actual 0  all 13 checks pass
timesfm25_84  H SE_2   rows  2161  longest day  25  forecast    -3.92 to   140.01  actual    -4.04 to   297.84  equal to actual 0  all 13 checks pass
timesfm25_84  H SE_3   rows  2161  longest day  25  forecast    -9.94 to   321.11  actual    -4.30 to   465.15  equal to actual 0  all 13 checks pass
timesfm25_84  H SE_4   rows  2161  longest day  25  forecast   -17.61 to   405.18  actual    -1.25 to   737.80  equal to actual 0  all 13 checks pass
timesfm25_84  Q DE_LU  rows  8644  longest day 100  forecast   -18.70 to   444.20  actual   -19.00 to   740.01  equal to actual 0  all 13 checks pass
timesfm25_84  Q FR     rows  8644  longest day 100  forecast   -21.13 to   361.88  actual    -4.90 to   624.18  equal to actual 0  all 13 checks pass
timesfm25_84  Q ES     rows  8644  longest day 100  forecast   -17.48 to   303.84  actual    -2.10 to   326.49  equal to actual 0  all 13 checks pass
timesfm25_84  Q SE_1   rows  8644  longest day 100  forecast    -0.74 to   152.90  actual    -2.67 to   278.15  equal to actual 0  all 13 checks pass
timesfm25_84  Q SE_2   rows  8644  longest day 100  forecast    -2.93 to   199.51  actual    -4.62 to   337.83  equal to actual 0  all 13 checks pass
timesfm25_84  Q SE_3   rows  8644  longest day 100  forecast    -3.12 to   384.01  actual    -5.05 to   499.23  equal to actual 0  all 13 checks pass
timesfm25_84  Q SE_4   rows  8644  longest day 100  forecast    -5.10 to   486.23  actual    -1.68 to   797.48  equal to actual 0  all 13 checks pass

28 files, 0 failed checks
```

The test numbers are known from now on. They must not steer any later choice. Do not run `--model chronos2_84 --split test` again without asking.

## TimesFM 2.5 zero-shot

Wrapped, compared, frozen and scored on the validation days on 27 Nov 2026, together with Chronos-2 (DECISIONS entries 92 to 100, approved on the same day, entry 102). The model is `src/epf/models/timesfm25.py`. It reads the price history only and runs through the same backtest. Nothing is fitted on the prices of the project. The context, the candidates, the rule, the machine and the timing before the runs are those of the section "Chronos-2 zero-shot", and are not repeated here.

The frozen setting was scored on the test days once, after the owner said yes (section 11). The three other settings were not. SE_1 and SE_2 are near-duplicates (DECISIONS entry 48).

### In short

- The frozen setting is `timesfm25_84`: `google/timesfm-2.5-200m-pytorch` at the commit `1d952420fba87f3c6dee4f240de0f1a0fbc790e3`, with the prices of the last 84 days as context.
- `infer_is_positive` is false, because prices go negative. The other options are fixed and were not tuned (entry 96).
- It was chosen from the same four context lengths, by the same rule. The three longer contexts are a tie inside the noise: 0.6298, 0.6360 and 0.6400. 14 days are clearly worse with 0.6558.
- Mean relative MAE over the seven zones: 0.6298 on validation H, 0.6440 on validation Q, 0.5390 on test H and 0.5646 on test Q.
- TimesFM is clearly behind Chronos-2, which has 0.5551 and 0.5837, and clearly ahead of `mstl_182` on experiment H, which has 0.6887. All three read the price history only.
- Time on the CPU: the four runs on experiment H took 506 seconds from start to end, and the run on experiment Q took 394 seconds. A forecast takes 0.214 to 0.366 seconds on the hourly table and 0.926 seconds on the 15-minute table. The peak memory was 2173 MB.

### 1. How a forecast is made

**The library.** `timesfm` 3.0.2 with its torch extra, on `torch` 2.15.0+cpu (entry 92). The package version is not the model version: package 3.0.2 holds the TimesFM 2.5 code under `timesfm.timesfm_2p5`.

**The model.** `google/timesfm-2.5-200m-pytorch`, 925 MB of weights. The config pins the commit under `foundation_models.timesfm25`. The model repo was last changed on 2025-10-02, before the first validation day.

**The context and the horizon.** As for Chronos-2: the last `context_days` times 24 or 96 prices before the price cut, and one value per market time unit of D. The wrapper hands the context to `forecast` as one series.

**The options.** `fit` loads the weights the first time it is called. On every call it sets the forecast options with `compile`, with the context length of the table of its inputs as `max_context`. So one model object serves the hourly and the 15-minute table of a run. Nothing is estimated.

| Option | Value | Why |
|---|---|---|
| `infer_is_positive` | false | With true every forecast is cut at 0 when its context holds no negative price. The default is true. A section with another value is refused |
| `normalize_inputs` | true | As in the example of the model card. Not tuned |
| `force_flip_invariance` | true | As in the example of the model card, and the default. Not tuned |
| `max_horizon` | 128 | One output patch of the model. The longest delivery day has 100 quarter-hours |
| `torch_compile` | false | With true the first forecast failed with "Compiler: cl is not found" |

**The forecast.** The point forecast is the first answer of `forecast`. In `timesfm` 3.0.2 that is index 5 of the full output, the 0.5 quantile, so it is a median as for Chronos-2 (entry 95).

### 2. What the code relies on in `timesfm` 3.0.2

Checked on 27 Nov 2026 before the wrapper was written, against the installed source, the model card, the repo of the library and the loaded model.

| Fact | Evidence | What the code does with it |
|---|---|---|
| The repo says "up to 16k context". The source allows 16384 steps for the context and the horizon together | `context_limit 16384` printed, and `compile` raises above it | A test checks every candidate: 8064 plus 128 steps at most |
| One input patch has 32 steps and one output patch 128 | Printed from the loaded model | `max_horizon: 128`, one pass per forecast |
| `compile` rounds `max_context` up to a multiple of 32 | Source of `compile` | 14 days of hours are 336 steps and become 352. The other three lengths are multiples of 32 |
| A context shorter than `max_context` is padded at the front and the padding is masked | Source of `forecast` | A short history needs no special case |
| An empty value inside a context is filled by linear interpolation, without a message | Source of `forecast` | The wrapper stops the run on an empty price |
| `forecast` answers with (series, steps) and (series, steps, 10): the mean, then the quantiles 0.1 to 0.9 | Printed shapes `(1, 25)` and `(1, 25, 10)` | The wrapper takes the first answer |
| The first answer is index 5 of the second, the 0.5 quantile | A check printed that both are equal | The point forecast is named a median |
| `infer_is_positive` is true by default | `timesfm.ForecastConfig().infer_is_positive` printed `True` | The config sets false, and the wrapper refuses anything else |
| `from_pretrained` takes a revision | Source of `_from_pretrained`, and the model loaded with the commit | `load_model` hands it over from the config |
| `torch_compile=True` needs a C++ compiler | The first forecast failed with "Compiler: cl is not found" | The config sets false |
| `timesfm` chooses the device itself | Source: the GPU when torch finds one, the CPU otherwise. The loaded model printed `device cpu` | No option exists, and none is set |
| A forecast draws no random number | The same forecast under `torch.manual_seed(1)` and `(2)` | The seed is set once and does not matter |
| A negative forecast comes out with `infer_is_positive=False` | A sine between -35 and 25 gave a lowest forecast of -34.76 | Nothing else is set |

### 3. The four settings and the rule

`timesfm25_14`, `timesfm25_28`, `timesfm25_56` and `timesfm25_84`: the same four context lengths as for Chronos-2, for the same reasons. A longer context would fit TimesFM alone: 168 days are 16128 quarter-hours. It was not tried, so that both models read the same days (entry 97). The rule is the one of section 5 of "Chronos-2 zero-shot".

### 4. Validation results, experiment H

60 validation days, 1440 hours per zone, runs of 27 Nov 2026 on the same machine. Every run ended with exit code 0 and passed its four checks in all seven zones. The full table of the table command is in section 6 of "Chronos-2 zero-shot". These are its rows for the four TimesFM settings and for the frozen settings of the other models:

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4909 | 0.5548 | 0.5707 | 0.6235 | 0.5122 | 0.4890 | 0.4797 | 0.5316 |
| chronos2_84 | 0.5874 | 0.5071 | 0.5463 | 0.6217 | 0.5893 | 0.5335 | 0.5006 | 0.5551 |
| timesfm25_84 | 0.6398 | 0.6308 | 0.6763 | 0.6796 | 0.6525 | 0.5787 | 0.5508 | 0.6298 |
| timesfm25_56 | 0.6571 | 0.6119 | 0.6806 | 0.6999 | 0.6580 | 0.5881 | 0.5563 | 0.6360 |
| timesfm25_28 | 0.6494 | 0.6129 | 0.6830 | 0.7128 | 0.6517 | 0.6056 | 0.5646 | 0.6400 |
| timesfm25_14 | 0.7126 | 0.6353 | 0.6908 | 0.6731 | 0.6417 | 0.6279 | 0.6092 | 0.6558 |
| mstl_182 | 0.7106 | 0.6521 | 0.7165 | 0.7317 | 0.6666 | 0.6596 | 0.6837 | 0.6887 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

| Setting | Context days | Context steps | Run started (UTC) | Mean relative MAE | Mean MAE | Mean RMSE | Day loops, sum (s) | Seconds per forecast | Peak memory (MB) |
|---|---|---|---|---|---|---|---|---|---|
| `timesfm25_14` | 14 | 336 | 2026-11-27T04:33:48Z | 0.6558 | 19.32 | 29.82 | 89.9 | 0.214 | 2171 |
| `timesfm25_28` | 28 | 672 | 2026-11-27T04:35:23Z | 0.6400 | 18.62 | 28.81 | 105.6 | 0.251 | 2170 |
| `timesfm25_56` | 56 | 1344 | 2026-11-27T04:37:15Z | 0.6360 | 18.50 | 28.80 | 133.5 | 0.318 | 2173 |
| `timesfm25_84` | 84 | 2016 | 2026-11-27T04:39:35Z | 0.6298 | 18.34 | 28.72 | 153.8 | 0.366 | 2170 |

By the rule the winner is `timesfm25_84` with a mean of 0.6298.

`timesfm25_84` per zone:

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.6398 | 22.38 | 39.48 | 34.98 | 24.3 | 2170 | 1440 |
| FR | 0.6308 | 21.51 | 29.42 | 34.09 | 21.5 | 2170 | 1440 |
| ES | 0.6763 | 16.42 | 22.73 | 24.28 | 21.9 | 2170 | 1440 |
| SE_1 | 0.6796 | 12.53 | 22.88 | 18.44 | 21.2 | 2170 | 1440 |
| SE_2 | 0.6525 | 13.03 | 23.27 | 19.98 | 21.5 | 2170 | 1440 |
| SE_3 | 0.5787 | 17.34 | 24.87 | 29.96 | 21.5 | 2170 | 1440 |
| SE_4 | 0.5508 | 25.18 | 38.40 | 45.72 | 21.8 | 2170 | 1440 |
| Mean | 0.6298 | 18.34 | 28.72 | 29.63 |  |  |  |

### 5. How firm the choice is

The output of `python -m epf.evaluation.firmness --winner timesfm25_84 --models timesfm25_84 timesfm25_56 timesfm25_28 timesfm25_14 chronos2_84 mstl_182 --without SE_2`, printed on 27 Nov 2026:

```
Experiment H, validation days 2026-06-23 to 2026-08-21, zones ['DE_LU', 'FR', 'ES', 'SE_1', 'SE_2', 'SE_3', 'SE_4']

1. Recompute from the forecast files, without the harness metrics
   42 model and zone pairs. Largest relative difference of MAE and relative MAE to the saved rows: 0.0e+00
   forecasts outside the validation days or not 1440 per zone: 0. Actual prices that differ from the processed table: 0. Empty forecasts: 0
   (these three counts are over the files of the given models and of naive)
   mean of the daily MAE values, weighted by their market time units, against the pooled MAE, largest relative difference: 2.8e-16. Days per model and zone: [60]
   largest difference of one daily MAE in the daily file to the forecast files: 0.0e+00 EUR/MWh

2. Mean relative MAE over the 7 zones, by half of the days
              first 30 days  last 30 days  all 60 days
chronos2_84          0.5728        0.5446       0.5551
timesfm25_84         0.6376        0.6274       0.6298
timesfm25_56         0.6505        0.6256       0.6360
timesfm25_28         0.6517        0.6342       0.6400
timesfm25_14         0.6556        0.6602       0.6558
mstl_182             0.7135        0.6694       0.6887

3. How often is each model the best of the 6 in a zone, and its median and mean over the zones
              zones won  median over zones   mean
chronos2_84           7             0.5463 0.5551
timesfm25_84          0             0.6398 0.6298
timesfm25_56          0             0.6571 0.6360
timesfm25_28          0             0.6494 0.6400
timesfm25_14          0             0.6417 0.6558
mstl_182              0             0.6837 0.6887
   best model per zone: {'DE_LU': 'chronos2_84', 'FR': 'chronos2_84', 'ES': 'chronos2_84', 'SE_1': 'chronos2_84', 'SE_2': 'chronos2_84', 'SE_3': 'chronos2_84', 'SE_4': 'chronos2_84'}

4. Bootstrap over the 60 days (2000 resamples of whole days, seed 42):
   difference in mean relative MAE over the 7 zones, other model minus timesfm25_84
   chronos2_84   mean -0.0737   95% interval -0.1019 to -0.0446   share of resamples where timesfm25_84 is better: 0.0%
   timesfm25_56  mean +0.0064   95% interval -0.0030 to +0.0158   share of resamples where timesfm25_84 is better: 90.5%
   timesfm25_28  mean +0.0106   95% interval -0.0010 to +0.0228   share of resamples where timesfm25_84 is better: 96.3%
   timesfm25_14  mean +0.0263   95% interval +0.0077 to +0.0460   share of resamples where timesfm25_84 is better: 99.9%
   mstl_182      mean +0.0612   95% interval +0.0176 to +0.1133   share of resamples where timesfm25_84 is better: 99.8%

5. Mean relative MAE over the 6 zones without SE_2
chronos2_84    0.5494
timesfm25_84   0.6260
timesfm25_56   0.6323
timesfm25_28   0.6380
timesfm25_14   0.6581
mstl_182       0.6924

6a. Relative MAE by hour of the day (Europe/Berlin), mean over the 7 zones
      chronos2_84  timesfm25_84  timesfm25_56  timesfm25_28  timesfm25_14  mstl_182
hour                                                                               
0          0.3523        0.3488        0.3507        0.3548        0.3483    0.4327
1          0.3841        0.3798        0.3834        0.3903        0.3826    0.4939
2          0.3979        0.4074        0.4123        0.4209        0.4172    0.5307
3          0.4152        0.4323        0.4419        0.4560        0.4402    0.5457
4          0.4363        0.4630        0.4710        0.4824        0.4698    0.5625
5          0.4664        0.4889        0.5017        0.5164        0.5134    0.5663
6          0.4983        0.5188        0.5359        0.5484        0.5640    0.5614
7          0.5143        0.5564        0.5758        0.6130        0.6226    0.6097
8          0.5182        0.6013        0.6209        0.6571        0.6616    0.6252
9          0.5286        0.6439        0.6544        0.6745        0.6986    0.6706
10         0.5627        0.7173        0.7238        0.7277        0.7580    0.7670
11         0.5838        0.7259        0.7332        0.7405        0.7631    0.8101
12         0.5924        0.7284        0.7324        0.7424        0.7570    0.8833
13         0.5910        0.7350        0.7335        0.7408        0.7565    0.9127
14         0.5803        0.7325        0.7301        0.7316        0.7501    0.8891
15         0.5787        0.7287        0.7307        0.7251        0.7332    0.8246
16         0.5939        0.7152        0.7162        0.6984        0.7100    0.7661
17         0.6282        0.7222        0.7212        0.6965        0.7204    0.7292
18         0.6146        0.6983        0.7011        0.6811        0.7058    0.6940
19         0.6302        0.6836        0.6826        0.6848        0.7094    0.7271
20         0.6302        0.6733        0.6814        0.6870        0.7195    0.7342
21         0.6605        0.6872        0.6979        0.6962        0.7252    0.7397
22         0.6841        0.7080        0.7169        0.7144        0.7380    0.7526
23         0.6818        0.7236        0.7211        0.7295        0.7609    0.7776

6b. Relative MAE of timesfm25_84 by hour of the day (Europe/Berlin) and zone
      DE_LU     FR     ES   SE_1   SE_2   SE_3   SE_4   mean
hour                                                        
0    0.4336 0.4130 0.4124 0.3141 0.2777 0.2859 0.3052 0.3488
1    0.4980 0.4477 0.3514 0.3399 0.3113 0.3415 0.3684 0.3798
2    0.5361 0.4926 0.4091 0.3662 0.3341 0.3456 0.3679 0.4074
3    0.5749 0.5073 0.4316 0.3924 0.3700 0.3758 0.3740 0.4323
4    0.6164 0.4808 0.4671 0.4552 0.4213 0.4046 0.3957 0.4630
5    0.5496 0.5616 0.4236 0.5197 0.4986 0.4368 0.4322 0.4889
6    0.5648 0.6428 0.4107 0.5691 0.5394 0.4700 0.4351 0.5188
7    0.5716 0.6861 0.4638 0.6075 0.5735 0.5131 0.4794 0.5564
8    0.6393 0.7169 0.6082 0.6345 0.6199 0.4999 0.4905 0.6013
9    0.7232 0.6944 0.6635 0.6638 0.6297 0.5564 0.5767 0.6439
10   0.7667 0.6904 0.8326 0.7026 0.6911 0.6450 0.6927 0.7173
11   0.7325 0.6700 0.8494 0.7439 0.7469 0.6592 0.6796 0.7259
12   0.6763 0.6517 0.8483 0.7448 0.7992 0.6924 0.6861 0.7284
13   0.6291 0.6145 0.8575 0.7885 0.8303 0.7230 0.7018 0.7350
14   0.6183 0.6343 0.8835 0.8145 0.8343 0.6929 0.6500 0.7325
15   0.6087 0.6659 0.8939 0.8280 0.8338 0.6553 0.6155 0.7287
16   0.6470 0.6654 0.8754 0.7744 0.7554 0.6727 0.6160 0.7152
17   0.7071 0.6733 0.9454 0.7786 0.7354 0.6297 0.5861 0.7222
18   0.7097 0.6545 0.7729 0.8269 0.7483 0.6064 0.5692 0.6983
19   0.6409 0.5709 0.6496 0.8417 0.7577 0.7079 0.6164 0.6836
20   0.6242 0.6267 0.5454 0.8206 0.7659 0.7067 0.6239 0.6733
21   0.5988 0.6619 0.6017 0.8071 0.7258 0.7365 0.6783 0.6872
22   0.6304 0.6855 0.6071 0.8210 0.7507 0.7610 0.7001 0.7080
23   0.7266 0.8074 0.5708 0.7772 0.7348 0.7361 0.7124 0.7236

6c. Mean relative MAE over the 7 zones by calendar week (Monday to Sunday)
            days  chronos2_84  timesfm25_84  timesfm25_56  timesfm25_28  timesfm25_14  mstl_182
week from                                                                                      
2026-06-22     6       0.7525        0.8263        0.8311        0.8476        0.7953    0.9158
2026-06-29     7       0.6831        0.7186        0.7361        0.7179        0.7067    0.8159
2026-07-06     7       0.3926        0.4516        0.4612        0.4719        0.4840    0.5112
2026-07-13     7       0.5761        0.6673        0.6828        0.7004        0.7491    0.7895
2026-07-20     7       0.6083        0.7407        0.7434        0.7344        0.7665    0.8905
2026-07-27     7       0.6073        0.6532        0.6571        0.6334        0.6355    0.8294
2026-08-03     7       0.5885        0.6284        0.6371        0.6544        0.6809    0.7632
2026-08-10     7       0.4426        0.4738        0.4744        0.4778        0.5188    0.4999
2026-08-17     5       0.5578        0.6806        0.6734        0.6926        0.7202    0.6011

6d. Days of timesfm25_84: delivery days with a daily MAE above naive, and the share of its summed absolute error in its 6 worst days
       days above naive  of days share in the 6 worst days
DE_LU                14       60                     25.1%
FR                   14       60                     16.3%
ES                   19       60                     18.2%
SE_1                 14       60                     42.4%
SE_2                 15       60                     42.0%
SE_3                 11       60                     23.7%
SE_4                 13       60                     25.1%
   daily MAE above naive on 100 of the 420 days of all zones
```

What it shows:

- **The three longer contexts are a tie.** Against the winner `timesfm25_56` is +0.0064 (95% interval -0.0030 to +0.0158) and `timesfm25_28` is +0.0106 (-0.0010 to +0.0228). Both intervals hold zero. In the last 30 days `timesfm25_56` is the best of the four with 0.6256.
- **14 days are clearly worse**: +0.0263 (+0.0077 to +0.0460). Still, `timesfm25_14` is the best of the four TimesFM settings in SE_1 and SE_2.
- **The winner is the longest candidate**, as for Chronos-2.
- **Chronos-2 is clearly ahead**: `chronos2_84` is -0.0737 (-0.1019 to -0.0446), and it is the best of the six in all seven zones.
- **TimesFM is clearly ahead of `mstl_182`**: +0.0612 for `mstl_182` (+0.0176 to +0.1133). It is below `mstl_182` in every zone.
- By hour TimesFM starts as low as Chronos-2, 0.3488 at hour 0, and is above it from hour 2 on. Its highest value is 0.7350 at hour 13.
- Without SE_2 the mean of the winner is 0.6260.
- The winner has a daily MAE above the naive forecast on 100 of the 420 days of all zones. Its 6 worst days hold 16.3% of its error in FR and 42.4% in SE_1.

### 6. Experiment Q, validation

`timesfm25_84` with the same config entry, on the 15-minute table. No other TimesFM setting ran on experiment Q (entry 99). Every check passed. The command took 394 seconds. The table of the table command is in section 8 of "Chronos-2 zero-shot".

| Setting | Context days | Context steps | Run started (UTC) | Mean relative MAE | Mean MAE | Mean RMSE | Day loops, sum (s) | Seconds per forecast | Peak memory (MB) |
|---|---|---|---|---|---|---|---|---|---|
| `timesfm25_84` | 84 | 8064 | 2026-11-27T04:45:40Z | 0.6440 | 19.18 | 30.33 | 389.0 | 0.926 | 2158 |

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.6820 | 24.08 | 43.41 | 35.31 | 55.3 | 2158 | 5760 |
| FR | 0.6716 | 23.39 | 33.47 | 34.83 | 52.7 | 2158 | 5760 |
| ES | 0.6992 | 17.15 | 24.47 | 24.53 | 54.4 | 2158 | 5760 |
| SE_1 | 0.6544 | 12.31 | 21.01 | 18.81 | 55.6 | 2158 | 5760 |
| SE_2 | 0.6268 | 12.74 | 21.45 | 20.32 | 57.3 | 2158 | 5760 |
| SE_3 | 0.6172 | 18.75 | 27.39 | 30.37 | 58.4 | 2158 | 5760 |
| SE_4 | 0.5568 | 25.81 | 41.13 | 46.36 | 55.2 | 2158 | 5760 |
| Mean | 0.6440 | 19.18 | 30.33 | 30.08 |  |  |  |

- The mean is 0.6440 against 0.6298 on experiment H. The Q value is worse in five zones and better in SE_1 and SE_2.
- `mstl_182` has 0.6831 on these days. TimesFM is below it in ES and in the four Swedish zones, and above it in DE_LU and FR.
- Chronos-2 has 0.5837 and is below TimesFM in every zone but SE_2.
- The setting was chosen on the hourly table and was not tuned on the 15-minute table.

### 7. Checks

The checks are those of section 9 of "Chronos-2 zero-shot", made for both models in the same runs of the same scripts. The audit of the 35 saved TimesFM files:

```
validation days 2026-06-23 to 2026-08-21, zones ['DE_LU', 'FR', 'ES', 'SE_1', 'SE_2', 'SE_3', 'SE_4']
timesfm25_14  H DE_LU  rows  1440  forecast   -12.48 to   408.51  actual   -12.28 to   665.82  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_14  H FR     rows  1440  forecast   -31.27 to   239.23  actual    -9.75 to   338.86  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_14  H ES     rows  1440  forecast   -25.25 to   234.25  actual    -1.43 to   255.16  outside train range  13  equal to actual 0  all 13 checks pass
timesfm25_14  H SE_1   rows  1440  forecast   -30.74 to    83.88  actual   -28.20 to   167.64  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_14  H SE_2   rows  1440  forecast    -2.95 to    83.86  actual    -2.72 to   177.76  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_14  H SE_3   rows  1440  forecast    -7.91 to   138.77  actual    -0.02 to   210.82  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_14  H SE_4   rows  1440  forecast   -24.39 to   225.83  actual    -0.00 to   470.53  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_28  H DE_LU  rows  1440  forecast   -24.30 to   372.17  actual   -12.28 to   665.82  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_28  H FR     rows  1440  forecast   -19.40 to   239.45  actual    -9.75 to   338.86  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_28  H ES     rows  1440  forecast   -11.61 to   232.33  actual    -1.43 to   255.16  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_28  H SE_1   rows  1440  forecast   -30.96 to    76.82  actual   -28.20 to   167.64  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_28  H SE_2   rows  1440  forecast    -3.71 to    79.51  actual    -2.72 to   177.76  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_28  H SE_3   rows  1440  forecast    -7.00 to   164.19  actual    -0.02 to   210.82  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_28  H SE_4   rows  1440  forecast   -12.24 to   221.11  actual    -0.00 to   470.53  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_56  H DE_LU  rows  1440  forecast   -25.83 to   333.29  actual   -12.28 to   665.82  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_56  H FR     rows  1440  forecast   -31.31 to   241.01  actual    -9.75 to   338.86  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_56  H ES     rows  1440  forecast   -14.23 to   236.96  actual    -1.43 to   255.16  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_56  H SE_1   rows  1440  forecast   -31.57 to    82.64  actual   -28.20 to   167.64  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_56  H SE_2   rows  1440  forecast    -3.14 to    88.48  actual    -2.72 to   177.76  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_56  H SE_3   rows  1440  forecast    -9.37 to   168.51  actual    -0.02 to   210.82  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_56  H SE_4   rows  1440  forecast   -24.56 to   215.00  actual    -0.00 to   470.53  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_84  H DE_LU  rows  1440  forecast   -26.36 to   339.53  actual   -12.28 to   665.82  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_84  H FR     rows  1440  forecast   -27.79 to   232.69  actual    -9.75 to   338.86  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_84  H ES     rows  1440  forecast   -10.50 to   233.44  actual    -1.43 to   255.16  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_84  H SE_1   rows  1440  forecast   -29.84 to    81.30  actual   -28.20 to   167.64  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_84  H SE_2   rows  1440  forecast    -3.24 to    83.41  actual    -2.72 to   177.76  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_84  H SE_3   rows  1440  forecast   -10.12 to   168.66  actual    -0.02 to   210.82  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_84  H SE_4   rows  1440  forecast   -20.44 to   220.42  actual    -0.00 to   470.53  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_84  Q DE_LU  rows  5760  forecast   -20.70 to   257.01  actual   -18.49 to   747.10  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_84  Q FR     rows  5760  forecast   -14.55 to   239.73  actual   -11.32 to   487.38  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_84  Q ES     rows  5760  forecast   -10.64 to   221.40  actual    -2.00 to   290.00  outside train range   1  equal to actual 0  all 13 checks pass
timesfm25_84  Q SE_1   rows  5760  forecast   -34.10 to   109.02  actual   -29.49 to   178.62  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_84  Q SE_2   rows  5760  forecast    -2.86 to   113.11  actual    -2.72 to   192.23  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_84  Q SE_3   rows  5760  forecast    -1.78 to   190.34  actual    -0.03 to   250.09  outside train range   0  equal to actual 0  all 13 checks pass
timesfm25_84  Q SE_4   rows  5760  forecast    -7.99 to   208.50  actual    -0.03 to   532.21  outside train range   0  equal to actual 0  all 13 checks pass

35 files, 0 failed checks
```

The same forecast again, and noise behind the cut:

```
timesfm25_84  H DE_LU  2026-06-23  units 24  fresh minus saved, largest 0.0e+00  noise from D on, largest change 0.0e+00  last price of D-1 plus 50, largest change 58.75
timesfm25_84  H SE_2   2026-07-10  units 24  fresh minus saved, largest 0.0e+00  noise from D on, largest change 0.0e+00  last price of D-1 plus 50, largest change 48.70
timesfm25_84  Q DE_LU  2026-06-23  units 96  fresh minus saved, largest 0.0e+00  noise from D on, largest change 0.0e+00  last price of D-1 plus 50, largest change 37.43
```

- A fresh forecast equals the saved file exactly.
- Noise in every price from D on does not change one value. The control changes the forecast by 37 to 59 EUR/MWh.
- `timesfm25_14` has 13 forecasts in ES below the lowest train price of that zone, -15.00 EUR/MWh. Its lowest forecast there is -25.25. The frozen setting has none on experiment H and one on experiment Q, also in ES.

### 8. Run time: estimate against measured

| Part | Projected from the three train days | Measured, day loops | Measured, command start to end |
|---|---|---|---|
| `timesfm25_14`, experiment H | 1.5 minutes | 89.9 seconds | 95 seconds |
| `timesfm25_28`, experiment H | 1.7 minutes | 105.6 seconds | 112 seconds |
| `timesfm25_56`, experiment H | 2.2 minutes | 133.5 seconds | 140 seconds |
| `timesfm25_84`, experiment H | 2.6 minutes | 153.8 seconds | 159 seconds |
| `timesfm25_84`, experiment Q | 6.6 minutes | 389.0 seconds | 394 seconds |

- The peak memory of the five TimesFM runs was 2158 to 2173 MB, about twice that of Chronos-2.
- A TimesFM forecast takes 2.5 to 2.9 times as long as a Chronos-2 forecast at the same context. `force_flip_invariance` runs the model twice per forecast.

### 9. Limits

The limits of section 11 of "Chronos-2 zero-shot" hold here too, with 0.6298 as the value of the winner. These are added:

- The options `normalize_inputs` and `force_flip_invariance` were set as in the example of the model card and were not tried the other way.
- TimesFM could read more than 84 days on both tables. That was not tried.
- `torch.compile` is off on this machine, so the run times are those of the plain model.
- `timesfm` picks the device itself. On a machine with a GPU that torch can use, the same config would run there.

### 10. How to run it again

```
.venv\Scripts\python -m epf.evaluation.backtest --model timesfm25_84 --split validation --experiment H
.venv\Scripts\python -m epf.evaluation.backtest --model timesfm25_84 --split validation --experiment Q
.venv\Scripts\python -m epf.evaluation.firmness --winner timesfm25_84 --models timesfm25_84 timesfm25_56 timesfm25_28 timesfm25_14 chronos2_84 mstl_182 --without SE_2
```

- Any of the four TimesFM names can stand in place of `timesfm25_84` in the backtest command.
- The first run downloads 925 MB of weights to the Hugging Face cache of the user, outside the repo.
- Do not run `--model timesfm25_84 --split test` again without asking. The test run was done once (section 11). The three other TimesFM settings are refused there.

### 11. Test run

`timesfm25_84` on the 90 test days, experiments H and Q, run once on 27 Nov 2026 after the owner said yes (DECISIONS entry 101). The run started at 06:52:02 UTC. It passed 56 checks, 4 for each of the seven zones on each experiment. The command took 856 seconds. The three other TimesFM settings have not seen the test days. The tables of the table command and the checks after the run are in section 13 of "Chronos-2 zero-shot".

Experiment H, per zone:

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.4807 | 33.13 | 47.60 | 68.92 | 37.1 | 2170 | 2161 |
| FR | 0.5127 | 32.49 | 46.27 | 63.37 | 34.1 | 2170 | 2161 |
| ES | 0.6070 | 27.91 | 40.09 | 45.97 | 34.3 | 2170 | 2161 |
| SE_1 | 0.5548 | 17.34 | 29.37 | 31.25 | 33.8 | 2170 | 2161 |
| SE_2 | 0.5563 | 20.27 | 33.87 | 36.44 | 33.6 | 2170 | 2161 |
| SE_3 | 0.5679 | 32.89 | 45.10 | 57.91 | 34.7 | 2170 | 2161 |
| SE_4 | 0.4936 | 39.46 | 55.72 | 79.95 | 36.3 | 2170 | 2161 |
| Mean | 0.5390 | 29.07 | 42.57 | 54.83 |  |  |  |

Experiment Q, per zone:

| Zone | Relative MAE | MAE | RMSE | Naive MAE | Day loop (s) | Peak memory (MB) | Market time units |
|---|---|---|---|---|---|---|---|
| DE_LU | 0.4915 | 34.04 | 50.14 | 69.26 | 82.6 | 2170 | 8644 |
| FR | 0.5232 | 33.46 | 48.22 | 63.96 | 83.9 | 2170 | 8644 |
| ES | 0.6433 | 29.86 | 43.18 | 46.42 | 88.1 | 2170 | 8644 |
| SE_1 | 0.5840 | 18.67 | 31.71 | 31.98 | 102.6 | 2170 | 8644 |
| SE_2 | 0.6008 | 22.32 | 37.44 | 37.16 | 79.9 | 2170 | 8644 |
| SE_3 | 0.5855 | 34.15 | 47.53 | 58.33 | 78.9 | 2170 | 8644 |
| SE_4 | 0.5236 | 42.24 | 60.27 | 80.67 | 83.2 | 2170 | 8644 |
| Mean | 0.5646 | 30.68 | 45.50 | 55.39 |  |  |  |

- The mean relative MAE is 0.5390 on H and 0.5646 on Q. On the validation days it was 0.6298 and 0.6440.
- The test values are lower because the naive forecast was much worse in the autumn. On experiment H its mean MAE rose from 29.63 to 54.83 EUR/MWh, and that of TimesFM from 18.34 to 29.07.
- TimesFM stays behind Chronos-2: by 0.0310 on H and by 0.0264 on Q. On the validation days the gaps were 0.0747 and 0.0603.
- TimesFM stays ahead of `mstl_182` in the mean, but the gap shrank: 0.0276 on H and 0.0045 on Q, against 0.0589 and 0.0391 on the validation days. On H it is below `mstl_182` in six zones, all but SE_3. On Q it is below `mstl_182` in SE_1 and SE_2 only.
- No bootstrap was run on the test days, so these gaps have no interval.
- The day loops sum to 243.8 seconds on H and to 599.2 seconds on Q. The peak memory was 2170 MB.

The test numbers are known from now on. They must not steer any later choice. Do not run `--model timesfm25_84 --split test` again without asking.

The commits behind the numbers of the two zero-shot sections, of 27 Nov 2026:

| Commit | What it holds |
|---|---|
| `b4aff28` | `torch`, `chronos-forecasting` and `timesfm` pinned |
| `37ada8e` | `src/epf/models/chronos2.py`, `zero_shot.py` and their tests |
| `3428808` | `src/epf/models/timesfm25.py` and its tests |
| `95b65b6` | the eight candidates in the config and the rule, before any validation run |
| `978f516` | the 70 results rows and the two frozen settings |
| `8ad4156` | the two frozen settings added to `backtest.test_models`, before the test run |
| `b84c615` | the 28 test rows |

## Model comparison

Built on 27 Nov 2026 (DECISIONS entries 103 to 105). The five models that were scored on the test days are set side by side here: `naive`, `mstl_182`, `lgbm_load_826_slow`, `chronos2_84` and `timesfm25_84`. No model was run for this section. Every number comes from the saved rows of `reports/results/backtest_core.csv`, through the commands named below. How each model was chosen and checked is in its own section above.

The test numbers of the five models are known. They are stated here as they are, and they must not steer any later choice. SE_1 and SE_2 are near-duplicates (DECISIONS entry 48).

### In short

- `python -m epf.evaluation.comparison` writes `reports/results/comparison_core.md`: four tables of relative MAE, a cost table and four notes. `python -m epf.evaluation.comparison_figures` writes two figures. Both only read.
- The order of the four models by their mean relative MAE is the same in all four tables: `lgbm_load_826_slow`, `chronos2_84`, `timesfm25_84`, `mstl_182`.
- Mean relative MAE over the seven zones, in that order: 0.5316, 0.5551, 0.6298 and 0.6887 on validation H. 0.5782, 0.5837, 0.6440 and 0.6831 on validation Q. 0.4716, 0.5080, 0.5390 and 0.5666 on test H. 0.4792, 0.5382, 0.5646 and 0.5691 on test Q.
- In every zone of every table the lowest value belongs to LightGBM or to Chronos-2.
- LightGBM is ahead of Chronos-2 in the mean by 0.0235 and 0.0055 on the validation days and by 0.0364 and 0.0590 on the test days. On the validation days of experiment H that gap is not settled (section 7 of "Chronos-2 zero-shot"). On the test days no bootstrap was run, so the gaps there have no interval.
- Cost: Chronos-2 has the fewest seconds of the four models in each of the four runs. `mstl_182` on experiment Q has the most, 10603.2 and 15959.8 seconds. The peak memory is 249 and 340 MB for `mstl_182` and LightGBM, and 1064 and 2170 MB for Chronos-2 and TimesFM.
- The comparison command took 1.6 seconds and the figures command 2.7 seconds.

### 1. How it is measured

**The rows.** `backtest_core.csv` holds 350 rows. 140 of them belong to the five models: 7 rows, one per zone, for each model on each of the four runs. So each of the five has one saved run per experiment and split, and no zone is missing.

**The models.** The names under `backtest.test_models` in the config. No model name stands in the code of the two commands.

**The four runs.** Experiments H and Q on the 60 validation days, 2026-06-23 to 2026-08-21, then H and Q on the 90 test days, 2026-08-22 to 2026-11-19. That is the order of `comparison.RUNS`.

**A table.** Each table is what `python -m epf.evaluation.tables --experiment E --split S --models ...` prints for the five models: the stored `relative_mae` of the newest row per model and zone, and the plain mean of the seven zone values. The models are sorted by that mean, the lowest first. Without `--models` the command prints every model of the file, 35 on the validation days of experiment H.

**The cost.** A seconds cell is the sum of `wall_seconds` over the seven zones of one run. `wall_seconds` is the day loop of section 1 of "Statistical baseline": the cuts, the fits and the forecasts of one zone, without reading the table, the naive reference, the scoring and the writing. The memory cell is the highest `peak_memory_mb` over all rows of the model. That is the peak working set of the whole process (DECISIONS entries 55 and 104).

**The file.** `reports/results/comparison_core.md` holds the four tables, the cost table, the hardware line and the notes of `comparison.notes` in the config. It holds no time stamp: no date and no time of the run that wrote it. A second run of the command wrote the same bytes. Two tests in `tests/test_comparison.py` compare the committed file with what the command builds and with what the `tables` command prints.

**The machine.** All 140 rows name one machine: `AMD64 Family 26 Model 36 Stepping 0, AuthenticAMD | 12 cores, 24 threads | 59.6 GB RAM | Windows 11`. Every run was made on the CPU.

### 2. The four tables

Printed on 27 Nov 2026 by `python -m epf.evaluation.tables --experiment E --split S --models naive mstl_182 lgbm_load_826_slow chronos2_84 timesfm25_84`, for the four pairs of experiment and split. Each table stands under the heading line that the command prints. None of the four commands printed a line "More than one run". The four tables of `comparison_core.md` are the same.

Relative MAE, experiment H, validation days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4909 | 0.5548 | 0.5707 | 0.6235 | 0.5122 | 0.4890 | 0.4797 | 0.5316 |
| chronos2_84 | 0.5874 | 0.5071 | 0.5463 | 0.6217 | 0.5893 | 0.5335 | 0.5006 | 0.5551 |
| timesfm25_84 | 0.6398 | 0.6308 | 0.6763 | 0.6796 | 0.6525 | 0.5787 | 0.5508 | 0.6298 |
| mstl_182 | 0.7106 | 0.6521 | 0.7165 | 0.7317 | 0.6666 | 0.6596 | 0.6837 | 0.6887 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, experiment Q, validation days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.5304 | 0.5784 | 0.6227 | 0.6911 | 0.6059 | 0.5040 | 0.5152 | 0.5782 |
| chronos2_84 | 0.6147 | 0.5272 | 0.5860 | 0.6436 | 0.6478 | 0.5550 | 0.5115 | 0.5837 |
| timesfm25_84 | 0.6820 | 0.6716 | 0.6992 | 0.6544 | 0.6268 | 0.6172 | 0.5568 | 0.6440 |
| mstl_182 | 0.6611 | 0.6528 | 0.7160 | 0.7267 | 0.6682 | 0.6617 | 0.6955 | 0.6831 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, experiment H, test days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4048 | 0.4854 | 0.5155 | 0.4752 | 0.4296 | 0.5061 | 0.4846 | 0.4716 |
| chronos2_84 | 0.4568 | 0.4773 | 0.5446 | 0.5426 | 0.5496 | 0.5242 | 0.4608 | 0.5080 |
| timesfm25_84 | 0.4807 | 0.5127 | 0.6070 | 0.5548 | 0.5563 | 0.5679 | 0.4936 | 0.5390 |
| mstl_182 | 0.4831 | 0.5151 | 0.6137 | 0.6439 | 0.6486 | 0.5499 | 0.5116 | 0.5666 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, experiment Q, test days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4028 | 0.4789 | 0.5245 | 0.4936 | 0.4440 | 0.5030 | 0.5079 | 0.4792 |
| chronos2_84 | 0.4718 | 0.4914 | 0.5889 | 0.5945 | 0.5946 | 0.5344 | 0.4920 | 0.5382 |
| timesfm25_84 | 0.4915 | 0.5232 | 0.6433 | 0.5840 | 0.6008 | 0.5855 | 0.5236 | 0.5646 |
| mstl_182 | 0.4901 | 0.5182 | 0.6181 | 0.6496 | 0.6466 | 0.5512 | 0.5101 | 0.5691 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

### 3. Cost

The cost table of `comparison_core.md`. The seconds are day loops added over the seven zones:

| Model | H validation, s | Q validation, s | H test, s | Q test, s | Peak memory, MB |
|---|---|---|---|---|---|
| naive | 2.1 | 1.0 | 3.0 | 1.3 | 161 |
| mstl_182 | 565.9 | 10603.2 | 1047.6 | 15959.8 | 249 |
| lgbm_load_826_slow | 436.8 | 215.3 | 694.5 | 472.2 | 340 |
| chronos2_84 | 58.7 | 157.6 | 82.4 | 224.3 | 1064 |
| timesfm25_84 | 153.8 | 389.0 | 243.8 | 599.2 | 2170 |

- The seconds are not the time of a command. Reading the tables, the loop of the naive reference, the scoring, the writing and the start of Python are left out.
- Chronos-2 and TimesFM load their weights once per command, on the first call of `fit`, and that call stands inside the day loop. So the loop of the first zone that a command runs also holds the import of `torch` and the loading of the weights.
- The memory is the peak of the whole process and never falls while it runs. It holds Python, the imported packages, the tables and what the model loads. For Chronos-2 and TimesFM these include `torch` and the loaded weights.
- A test column covers 90 days and a validation column 60.

### 4. The two figures

`python -m epf.evaluation.comparison_figures` wrote `reports/figures/results_relative_mae.png` and `reports/figures/results_forecast_week.png` in 2.7 seconds.

- The first figure draws the four tables of section 2 as four panels: the validation days above and the test days below, experiment H left and experiment Q right. It holds no number that the tables do not hold.
- The second figure shows the actual price and the five forecasts of one week on experiment H, one row per zone. The command printed "Forecast week 2026-08-24 to 2026-08-30, experiment H, test days", with 168 hours and 0 empty values for each of the seven zones.
- The week is the first whole week from Monday to Sunday inside the test days. The test days start on Saturday 2026-08-22. The rule was written before any forecast file was opened (DECISIONS entry 105).
- Every zone has its own price axis in the second figure. Price levels are not compared between zones.

### 5. What the numbers show

Gaps in the mean relative MAE. Each cell is the difference of two printed means of section 2, which have four decimals:

| Gap in the mean | Validation, H | Validation, Q | Test, H | Test, Q |
|---|---|---|---|---|
| `chronos2_84` minus `lgbm_load_826_slow` | 0.0235 | 0.0055 | 0.0364 | 0.0590 |
| `timesfm25_84` minus `chronos2_84` | 0.0747 | 0.0603 | 0.0310 | 0.0264 |
| `mstl_182` minus `timesfm25_84` | 0.0589 | 0.0391 | 0.0276 | 0.0045 |

- **The order is the same in all four tables**: `lgbm_load_826_slow`, `chronos2_84`, `timesfm25_84`, `mstl_182`. Every gap of the table above is positive.
- **Each of the four models is ahead of the naive forecast in every zone.** The highest value of the four models is 0.7317, `mstl_182` in SE_1 on validation H.
- **The lowest value of a zone belongs to LightGBM or to Chronos-2, in every zone of every table.** On validation H it is LightGBM in DE_LU, SE_2, SE_3 and SE_4 and Chronos-2 in FR, ES and SE_1. On validation Q it is LightGBM in DE_LU, SE_2 and SE_3 and Chronos-2 in FR, ES, SE_1 and SE_4. On test H it is Chronos-2 in FR and SE_4 and LightGBM in the other five zones. On test Q it is Chronos-2 in SE_4 and LightGBM in the other six.
- **LightGBM against Chronos-2.** LightGBM also reads the day-ahead load, wind and solar forecasts, and Chronos-2 reads prices only. The gap in the mean is 0.0235 and 0.0055 on the validation days and 0.0364 and 0.0590 on the test days. On validation H the bootstrap interval of the gap holds zero (section 7 of "Chronos-2 zero-shot"). That section gives this gap as -0.0239, LightGBM minus Chronos-2. That is the mean of the 2000 bootstrap resamples, not the difference of the two table means. On the other three runs no bootstrap was made.
- **TimesFM against `mstl_182`.** Both read prices only. TimesFM is below `mstl_182` in all seven zones on validation H, in ES and the four Swedish zones on validation Q, in six zones on test H, all but SE_3, and in SE_1 and SE_2 only on test Q. The gap in the mean on test Q is 0.0045.
- **Test against validation.** The mean of each of the four models is lower on the test days, on both experiments. The reason is the reference: the naive forecast was much worse on the test days (DECISIONS entries 67, 90 and 101). So the lower values do not show that a model became more accurate. Three zone values are higher on the test days: `lgbm_load_826_slow` in SE_3 and SE_4 on experiment H, and `chronos2_84` in ES on experiment Q.
- **Cost.** Of the four models Chronos-2 has the fewest seconds in each of the four runs. `mstl_182` has the most in each, and on experiment Q it has 10603.2 and 15959.8 seconds. LightGBM takes fewer seconds on experiment Q than on experiment H: 215.3 against 436.8 on the validation days and 472.2 against 694.5 on the test days. The two zero-shot models hold the most memory, 1064 and 2170 MB.

### 6. Limits

- ES: 7 of the 90 test days, 2026-11-06 to 2026-11-12, have no wind forecast and no solar forecast. `lgbm_load_826_slow` reads these inputs, so its ES test values include these days. The other four models read prices only.
- SE_1 and SE_2 give near-duplicate results. They are two zones, but not two independent pieces of evidence, and the mean counts the north of Sweden about twice.
- SE_4 has the most solar generation of the Swedish zones and no usable solar forecast.
- The 60 validation days, 2026-06-23 to 2026-08-21, are one summer.
- No bootstrap was run on the test days, so a gap there has no interval. The firmness command was not used on the test days. No bootstrap was run on experiment Q either. The Diebold-Mariano test is planned for M3 (PROJECT_CONTEXT §7).
- The gaps of section 5 are differences of rounded means, so their last digit can be off by one.
- The forecast figure shows one week of the 90 test days. It is an example and not a summary, and the command prints no error measure for that week.
- The seconds are day loops, not commands, and each cell comes from one run. The run times are noisy, because other processes ran on the machine.
- The comparison shows the frozen setting of each model. Each was chosen on the same 60 validation days, so its validation value is somewhat optimistic (the Limits sections of the models).
- The figures command reads the forecast files under `data/forecasts/`, which git ignores. It does not compare a forecast file with its results row.

### 7. How to run it again

```
.venv\Scripts\python -m epf.evaluation.tables --experiment H --split validation --models naive mstl_182 lgbm_load_826_slow chronos2_84 timesfm25_84
.venv\Scripts\python -m epf.evaluation.comparison
.venv\Scripts\python -m epf.evaluation.comparison_figures
```

- The first command prints one table. `--experiment Q` and `--split test` give the other three.
- None of the three runs a model. The first two need `backtest_core.csv` only, which is committed.
- The figures command also needs the forecast files of the five models on the test days of experiment H. They exist only on a machine that has made these test runs. Do not make a test run again without asking.
- After a new backtest run of one of the five models, run the comparison command again. Until then two tests of `tests/test_comparison.py` fail.

The commits behind this section, of 27 Nov 2026:

| Commit | What it holds |
|---|---|
| `cad2ef7` | `--models` on the `tables` command, `src/epf/evaluation/comparison.py`, the notes in the config and `comparison_core.md` |
| `973e36d` | `src/epf/evaluation/comparison_plots.py`, `comparison_figures.py` and the two figures |

## Significance test and error slices

Built on 18 Dec 2026 (DECISIONS entries 115 to 118, approved on 2026-12-19 in entry 120). Two commands look again at the five models of "Model comparison": `naive`, `mstl_182`, `lgbm_load_826_slow`, `chronos2_84` and `timesfm25_84`. `python -m epf.evaluation.significance` runs a Diebold-Mariano test for every pair of models. `python -m epf.evaluation.slices` gives the error of every model on parts of the days. A third command, `python -m epf.evaluation.diagnostic_figures`, draws both as figures. No model was run for this section.

Every table below is copied from one of four files under `reports/results/`: `significance_core_validation.md`, `significance_core_test.md`, `slices_core_validation.md` and `slices_core_test.md`. Each table names its file and heading.

Each of the first two commands read the test days once, on 18 Dec 2026, after the owner's go (DECISIONS entry 114). The test numbers are stated here as they are, and they must not steer any later choice. SE_1 and SE_2 are near-duplicates (DECISIONS entry 48).

### In short

- `significance` reads `reports/results/daily_core.csv` and writes `significance_core_{split}.csv` and `.md`. `slices` reads the forecast files under `data/forecasts/` and the price column of the processed tables, and writes `slices_core_{split}.csv` and `.md`. Both run no model. A second run of each on the validation days wrote the same bytes.
- In all four runs (validation and test days, experiments H and Q), each of the four models has a lower loss than `naive` with a p-value below 0.05 in all seven zones (section 2).
- `lgbm_load_826_slow` is better than `chronos2_84` at 0.05 in 2 zones on validation H, 1 on validation Q, 3 on test H and 4 on test Q. `chronos2_84` is better than `lgbm_load_826_slow` in no zone of any run (section 2). Two of the validation zones are close to 0.05: SE_2 on H (0.0496) and DE_LU on Q (0.0485). Under Student t with 59 degrees of freedom they are 0.0543 and 0.0532, so they are the only two of the 280 tests that change side of 0.05 (section 7).
- The lag-1 check: 18, 16, 23 and 26 of the 70 tests of each run lie outside the band (section 2).
- The slices: ES has no spike hour on experiment H on either split. Five zones have no holiday on the validation days. The negative slice of SE_3 and SE_4 on the validation days of experiment H has 2 and 1 hours, and its values there are noise (section 3).
- Run times: `significance` 1.8 and 2.0 seconds, `slices` 2.3 and 2.5 seconds, `diagnostic_figures` 3.0 and 3.4 seconds, on the validation and the test days (section 6).

### 1. How it is measured

**The models.** The names under `backtest.test_models` in the config. Every two of them form a pair, in the order of the config: 10 pairs.

**The Diebold-Mariano test.** In the sentences of the "## Method" part of both significance files:

- The test compares two models on the loss of each delivery day. The loss of a day is the sum of the absolute errors of its market time units, in EUR/MWh.
- d is the loss of the first model of a pair minus the loss of the second, per day. The statistic is the mean of d divided by the square root of its sample variance over the number of days. The variance has n-1 in its divisor and no autocovariance term.
- The p-value is two-sided and comes from the normal distribution. The null hypothesis is that both models have the same expected loss.
- A positive statistic means that the first model has the higher loss, so the second model is better. A negative statistic means that the first model is better.

The loss of a day is the daily MAE of `daily_core.csv` times the market time units of the day. The p-value comes from `math.erfc` (DECISIONS entry 114). The test runs per experiment, zone and pair: 70 tests per experiment, 140 per file. The source of this daily-sum form of the test is not verified yet, so no paper is cited.

**The count table.** A zone counts as "First better" when its p-value is below 0.05 and its statistic is negative, and as "Second better" when the statistic is positive. The rest are "Not significant" (`count_table` in `src/epf/evaluation/significance.py`). The counts do not use the lag-1 check.

**The lag-1 check.** Each file shows the lag-1 autocorrelation of d for every test. A value outside plus or minus 1.96 divided by the square root of the days does not fit the assumption that the days are unrelated. The line under each lag-1 table counts the tests outside this band.

**The small p-values.** A p-value below 0.0001 is written as `<0.0001` in the Markdown tables and in the heat map. The CSV file keeps the full number.

**The error slices.** In the sentences of the "## Rules" part of both slices files:

- all: every market time unit of the split.
- spike: the actual price is above the mean plus 3 standard deviations of the prices of the 28 days before it, in the table of the experiment (docs/DECISIONS.md, entry 38).
- negative: the actual price is below zero. A price of zero is not negative.
- weekend: the unit starts on a Saturday or Sunday in market time.
- holiday: the unit starts on a holiday of the country of the zone, on any weekday.
- hour: the hour of the day in market time in which the unit starts.

A unit can be in more than one slice. The relative MAE is the MAE of a model divided by the MAE of naive on the same units, and lower is better. An empty cell means that the slice has no unit in that zone, or that the MAE of naive is zero there. A mean is empty when one zone has an empty cell. The owner chose the empty mean over a mean of the zones that have a value.

The 28 days of the spike rule are 672 hours on experiment H and 2688 quarter-hours on experiment Q. The hour runs from 0 to 23 in market time, on experiment Q too. The CSV files hold the units, the MAE in EUR/MWh and the relative MAE of every slice, zone and model.

**The files.** One CSV file and one Markdown file per split and command. They hold no time stamp. One test rebuilds both significance files of a split from `daily_core.csv` and compares them with the committed files: `test_the_committed_files_equal_what_the_command_builds` in `tests/test_significance.py`. It has two cases, one per split. It compares the Markdown text exactly and the CSV as numbers within the default tolerance of pandas. The slices files have no such test, because their inputs lie under `data/`, which git ignores. SHA-256 of the files, first 12 characters:

| File | CSV | Markdown |
|---|---|---|
| `significance_core_validation` | `054bf7e2bb10` | `e9a8c48e84d2` |
| `significance_core_test` | `987e9f08302b` | `179679da8d6e` |
| `slices_core_validation` | `fecf31c9b121` | `95e5cb9d241a` |
| `slices_core_test` | `335964921e35` | `2993a1b2b64e` |

### 2. The Diebold-Mariano test

The p-value, the statistic and the lag-1 tables of each run stand in the two significance files. The p-value tables are also copied into `reports/m3/report_record.md`, part 6.2. Here are the four count tables.

Validation days, experiment H. Source: `significance_core_validation.md`, "## Experiment H, 60 days", "### Zones with a p-value below 0.05".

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

Validation days, experiment Q. Source: `significance_core_validation.md`, "## Experiment Q, 60 days", "### Zones with a p-value below 0.05".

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

Test days, experiment H. Source: `significance_core_test.md`, "## Experiment H, 90 days", "### Zones with a p-value below 0.05".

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

Test days, experiment Q. Source: `significance_core_test.md`, "## Experiment Q, 90 days", "### Zones with a p-value below 0.05".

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

The share of tests outside the band of the lag-1 check, from the line under each "### Lag-1 autocorrelation of d" table. The last column is a count made from the same lag-1 table: the tests outside the band that belong to the four pairs with `naive`, which are 28 of the 70 tests.

| Run | Band | Tests outside the band | Of these, in pairs with naive |
|---|---|---|---|
| Validation days, experiment H | 0.253 | 18 of 70 | 15 |
| Validation days, experiment Q | 0.253 | 16 of 70 | 11 |
| Test days, experiment H | 0.207 | 23 of 70 | 19 |
| Test days, experiment Q | 0.207 | 26 of 70 | 19 |

What the tables show:

- Each of the four models has a lower loss than `naive` at 0.05 in all seven zones of all four runs. The p-values of these pairs can be too small, and most tests outside the band of the lag-1 check are in these pairs.
- For every pair and run, the significant zones all favour the same model. No row has a zone in both "First better" and "Second better".
- Apart from `naive`, `mstl_182` is better than no other model in any zone at 0.05.
- `lgbm_load_826_slow` against `chronos2_84`: `lgbm_load_826_slow` is better in DE_LU and SE_2 on validation H, in DE_LU on validation Q, in DE_LU, SE_1 and SE_2 on test H, and in DE_LU, ES, SE_1 and SE_2 on test Q (the p-value tables of the files). In the other zones the gap is not significant. SE_2 on validation H has a p-value of 0.0496 and DE_LU on validation Q one of 0.0485. Under Student t with 59 degrees of freedom they are 0.0543 and 0.0532, above 0.05. These are the only two of the 280 tests that change side of 0.05, and no test of the test days changes side. The DE_LU test of Q also lies outside the band of the lag-1 check: -0.3401 against 0.253. DECISIONS entries 98 and 100 call the order of these two models not settled on the validation days. Source: a one-off check outside the repo (section 7).
- `lgbm_load_826_slow` is better than `timesfm25_84` in 6, 4, 5 and 5 zones, and `chronos2_84` is better than `timesfm25_84` in 4, 4, 3 and 2 zones. `timesfm25_84` is better than neither in any zone.
- `timesfm25_84` is better than `mstl_182` in 1, 1, 2 and 1 zones: SE_4, SE_4, SE_1 and SE_2, and SE_1 (the p-value tables of the files). On test Q, `chronos2_84` against `mstl_182` has no zone below 0.05.

### 3. The error slices

The tables of experiments H and Q follow in full for both splits, each copied from the file and heading that it names.

#### Validation days, experiment H

Market time units per slice. Source: `slices_core_validation.md`, "## Experiment H", "### Market time units per slice".

| Slice | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| all | 1440 | 1440 | 1440 | 1440 | 1440 | 1440 | 1440 |
| spike | 14 | 12 | 0 | 64 | 75 | 18 | 8 |
| negative | 108 | 96 | 69 | 22 | 19 | 2 | 1 |
| weekend | 384 | 384 | 384 | 384 | 384 | 384 | 384 |
| holiday | 0 | 48 | 24 | 0 | 0 | 0 | 0 |

Relative MAE, all. Source: `slices_core_validation.md`, "## Experiment H", "### Relative MAE, all".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4909 | 0.5548 | 0.5707 | 0.6235 | 0.5122 | 0.4890 | 0.4797 | 0.5316 |
| chronos2_84 | 0.5874 | 0.5071 | 0.5463 | 0.6217 | 0.5893 | 0.5335 | 0.5006 | 0.5551 |
| timesfm25_84 | 0.6398 | 0.6308 | 0.6763 | 0.6796 | 0.6525 | 0.5787 | 0.5508 | 0.6298 |
| mstl_182 | 0.7106 | 0.6521 | 0.7165 | 0.7317 | 0.6666 | 0.6596 | 0.6837 | 0.6887 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, spike. Source: `slices_core_validation.md`, "## Experiment H", "### Relative MAE, spike".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 | 0.7757 | 0.7564 |  | 0.6198 | 0.5696 | 0.5086 | 0.9288 |  |
| lgbm_load_826_slow | 0.5842 | 0.7550 |  | 0.5817 | 0.5141 | 0.4227 | 0.8820 |  |
| mstl_182 | 0.8006 | 0.7664 |  | 0.6404 | 0.5730 | 0.3611 | 0.9170 |  |
| naive | 1.0000 | 1.0000 |  | 1.0000 | 1.0000 | 1.0000 | 1.0000 |  |
| timesfm25_84 | 1.0278 | 0.8638 |  | 0.8347 | 0.8134 | 0.6715 | 0.9889 |  |

Relative MAE, negative. Source: `slices_core_validation.md`, "## Experiment H", "### Relative MAE, negative".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| lgbm_load_826_slow | 0.6740 | 0.8215 | 1.5002 | 3.4077 | 0.5676 | 1.2644 | 5.7963 | 2.0045 |
| chronos2_84 | 0.9472 | 0.4748 | 0.7149 | 3.0347 | 0.3752 | 4.7725 | 6.9182 | 2.4625 |
| timesfm25_84 | 1.0589 | 1.0556 | 3.2756 | 3.0527 | 0.5163 | 13.1007 | 25.4880 | 6.7925 |
| mstl_182 | 1.0855 | 0.9894 | 5.9570 | 4.3423 | 1.4789 | 92.4282 | 143.6400 | 35.7030 |

Relative MAE, weekend. Source: `slices_core_validation.md`, "## Experiment H", "### Relative MAE, weekend".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 | 0.6731 | 0.6271 | 0.5473 | 0.4163 | 0.3936 | 0.6380 | 0.6339 | 0.5613 |
| lgbm_load_826_slow | 0.6694 | 0.7308 | 0.6628 | 0.5030 | 0.3733 | 0.5788 | 0.6610 | 0.5970 |
| timesfm25_84 | 0.7611 | 0.8459 | 0.8594 | 0.4466 | 0.4196 | 0.7198 | 0.7605 | 0.6875 |
| mstl_182 | 0.9042 | 0.8236 | 1.0003 | 0.5799 | 0.4979 | 1.0820 | 1.1949 | 0.8690 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, holiday. Source: `slices_core_validation.md`, "## Experiment H", "### Relative MAE, holiday".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 |  | 0.3201 | 0.8438 |  |  |  |  |  |
| lgbm_load_826_slow |  | 0.3776 | 1.2228 |  |  |  |  |  |
| mstl_182 |  | 0.3893 | 1.0362 |  |  |  |  |  |
| naive |  | 1.0000 | 1.0000 |  |  |  |  |  |
| timesfm25_84 |  | 0.3235 | 1.0090 |  |  |  |  |  |

Relative MAE by hour of the day, mean over the zones. Source: `slices_core_validation.md`, "## Experiment H", "### Relative MAE by hour of the day, mean over the zones".

| Hour | naive | mstl_182 | lgbm_load_826_slow | chronos2_84 | timesfm25_84 |
|---|---|---|---|---|---|
| 0 | 1.0000 | 0.4327 | 0.5150 | 0.3523 | 0.3488 |
| 1 | 1.0000 | 0.4939 | 0.5220 | 0.3841 | 0.3798 |
| 2 | 1.0000 | 0.5307 | 0.5103 | 0.3979 | 0.4074 |
| 3 | 1.0000 | 0.5457 | 0.4925 | 0.4152 | 0.4323 |
| 4 | 1.0000 | 0.5625 | 0.4847 | 0.4363 | 0.4630 |
| 5 | 1.0000 | 0.5663 | 0.4923 | 0.4664 | 0.4889 |
| 6 | 1.0000 | 0.5614 | 0.5329 | 0.4983 | 0.5188 |
| 7 | 1.0000 | 0.6097 | 0.5202 | 0.5143 | 0.5564 |
| 8 | 1.0000 | 0.6252 | 0.5096 | 0.5182 | 0.6013 |
| 9 | 1.0000 | 0.6706 | 0.5179 | 0.5286 | 0.6439 |
| 10 | 1.0000 | 0.7670 | 0.5549 | 0.5627 | 0.7173 |
| 11 | 1.0000 | 0.8101 | 0.5555 | 0.5838 | 0.7259 |
| 12 | 1.0000 | 0.8833 | 0.5873 | 0.5924 | 0.7284 |
| 13 | 1.0000 | 0.9127 | 0.5888 | 0.5910 | 0.7350 |
| 14 | 1.0000 | 0.8891 | 0.5661 | 0.5803 | 0.7325 |
| 15 | 1.0000 | 0.8246 | 0.5517 | 0.5787 | 0.7287 |
| 16 | 1.0000 | 0.7661 | 0.5453 | 0.5939 | 0.7152 |
| 17 | 1.0000 | 0.7292 | 0.5203 | 0.6282 | 0.7222 |
| 18 | 1.0000 | 0.6940 | 0.5066 | 0.6146 | 0.6983 |
| 19 | 1.0000 | 0.7271 | 0.5182 | 0.6302 | 0.6836 |
| 20 | 1.0000 | 0.7342 | 0.5339 | 0.6302 | 0.6733 |
| 21 | 1.0000 | 0.7397 | 0.5674 | 0.6605 | 0.6872 |
| 22 | 1.0000 | 0.7526 | 0.5910 | 0.6841 | 0.7080 |
| 23 | 1.0000 | 0.7776 | 0.6378 | 0.6818 | 0.7236 |

#### Test days, experiment H

Market time units per slice. Source: `slices_core_test.md`, "## Experiment H", "### Market time units per slice".

| Slice | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| all | 2161 | 2161 | 2161 | 2161 | 2161 | 2161 | 2161 |
| spike | 17 | 3 | 0 | 52 | 48 | 36 | 22 |
| negative | 71 | 65 | 71 | 24 | 31 | 26 | 7 |
| weekend | 625 | 625 | 625 | 625 | 625 | 625 | 625 |
| holiday | 24 | 48 | 24 | 24 | 24 | 24 | 24 |

Relative MAE, all. Source: `slices_core_test.md`, "## Experiment H", "### Relative MAE, all".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4048 | 0.4854 | 0.5155 | 0.4752 | 0.4296 | 0.5061 | 0.4846 | 0.4716 |
| chronos2_84 | 0.4568 | 0.4773 | 0.5446 | 0.5426 | 0.5496 | 0.5242 | 0.4608 | 0.5080 |
| timesfm25_84 | 0.4807 | 0.5127 | 0.6070 | 0.5548 | 0.5563 | 0.5679 | 0.4936 | 0.5390 |
| mstl_182 | 0.4831 | 0.5151 | 0.6137 | 0.6439 | 0.6486 | 0.5499 | 0.5116 | 0.5666 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, spike. Source: `slices_core_test.md`, "## Experiment H", "### Relative MAE, spike".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 | 0.8749 | 0.9196 |  | 0.8072 | 0.8080 | 0.6655 | 0.8514 |  |
| lgbm_load_826_slow | 0.3793 | 0.9577 |  | 0.6293 | 0.6669 | 0.7782 | 0.9836 |  |
| mstl_182 | 0.8189 | 0.8200 |  | 0.6717 | 0.7105 | 0.6165 | 0.7750 |  |
| naive | 1.0000 | 1.0000 |  | 1.0000 | 1.0000 | 1.0000 | 1.0000 |  |
| timesfm25_84 | 0.9099 | 0.9794 |  | 0.7934 | 0.8159 | 0.8731 | 0.9568 |  |

Relative MAE, negative. Source: `slices_core_test.md`, "## Experiment H", "### Relative MAE, negative".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 | 0.3791 | 0.4289 | 1.0599 | 0.4228 | 0.1853 | 0.3996 | 0.1678 | 0.4348 |
| lgbm_load_826_slow | 0.4959 | 0.8331 | 1.4339 | 0.4910 | 0.2359 | 0.2030 | 0.0681 | 0.5373 |
| timesfm25_84 | 0.7445 | 1.1417 | 3.4928 | 0.4384 | 0.2759 | 0.4178 | 0.1509 | 0.9517 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| mstl_182 | 0.9840 | 1.3798 | 4.0743 | 0.7068 | 0.2068 | 0.4245 | 0.2946 | 1.1530 |

Relative MAE, weekend. Source: `slices_core_test.md`, "## Experiment H", "### Relative MAE, weekend".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.2862 | 0.4191 | 0.4585 | 0.5107 | 0.4754 | 0.5071 | 0.3817 | 0.4341 |
| chronos2_84 | 0.3386 | 0.3824 | 0.5076 | 0.4984 | 0.5212 | 0.5051 | 0.4346 | 0.4554 |
| timesfm25_84 | 0.3970 | 0.4550 | 0.6325 | 0.4884 | 0.5234 | 0.5524 | 0.4228 | 0.4959 |
| mstl_182 | 0.3626 | 0.4417 | 0.6116 | 0.8322 | 0.8097 | 0.5151 | 0.4521 | 0.5750 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, holiday. Source: `slices_core_test.md`, "## Experiment H", "### Relative MAE, holiday".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.7113 | 0.2687 | 0.5370 | 0.6334 | 1.3054 | 0.4920 | 0.0423 | 0.5700 |
| timesfm25_84 | 0.8556 | 0.1736 | 0.4816 | 1.2974 | 1.1599 | 0.1575 | 0.1972 | 0.6176 |
| chronos2_84 | 1.7102 | 0.1584 | 0.4773 | 0.7578 | 0.9832 | 0.2611 | 0.2666 | 0.6592 |
| mstl_182 | 0.6358 | 0.2397 | 0.7125 | 2.1701 | 2.1799 | 0.1193 | 0.1721 | 0.8899 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE by hour of the day, mean over the zones. Source: `slices_core_test.md`, "## Experiment H", "### Relative MAE by hour of the day, mean over the zones".

| Hour | naive | mstl_182 | lgbm_load_826_slow | chronos2_84 | timesfm25_84 |
|---|---|---|---|---|---|
| 0 | 1.0000 | 0.3135 | 0.3789 | 0.2702 | 0.2653 |
| 1 | 1.0000 | 0.3347 | 0.3773 | 0.2860 | 0.2873 |
| 2 | 1.0000 | 0.3591 | 0.3905 | 0.3076 | 0.3174 |
| 3 | 1.0000 | 0.3956 | 0.3994 | 0.3368 | 0.3460 |
| 4 | 1.0000 | 0.4171 | 0.4064 | 0.3567 | 0.3691 |
| 5 | 1.0000 | 0.4491 | 0.4176 | 0.3813 | 0.4073 |
| 6 | 1.0000 | 0.4788 | 0.4411 | 0.4203 | 0.4766 |
| 7 | 1.0000 | 0.5160 | 0.4751 | 0.4741 | 0.5448 |
| 8 | 1.0000 | 0.5522 | 0.5095 | 0.5040 | 0.5799 |
| 9 | 1.0000 | 0.5603 | 0.4740 | 0.5011 | 0.5619 |
| 10 | 1.0000 | 0.5734 | 0.4657 | 0.5168 | 0.5585 |
| 11 | 1.0000 | 0.5876 | 0.4663 | 0.5241 | 0.5650 |
| 12 | 1.0000 | 0.6064 | 0.4680 | 0.5309 | 0.5662 |
| 13 | 1.0000 | 0.6228 | 0.4674 | 0.5445 | 0.5818 |
| 14 | 1.0000 | 0.6178 | 0.4562 | 0.5409 | 0.5764 |
| 15 | 1.0000 | 0.6090 | 0.4519 | 0.5487 | 0.5824 |
| 16 | 1.0000 | 0.6148 | 0.4679 | 0.5591 | 0.5957 |
| 17 | 1.0000 | 0.6180 | 0.4949 | 0.5706 | 0.5921 |
| 18 | 1.0000 | 0.6401 | 0.5199 | 0.5986 | 0.6152 |
| 19 | 1.0000 | 0.6630 | 0.5483 | 0.6218 | 0.6403 |
| 20 | 1.0000 | 0.6737 | 0.5447 | 0.6269 | 0.6503 |
| 21 | 1.0000 | 0.6916 | 0.5390 | 0.6329 | 0.6499 |
| 22 | 1.0000 | 0.6985 | 0.5431 | 0.6365 | 0.6545 |
| 23 | 1.0000 | 0.7386 | 0.5432 | 0.6514 | 0.6811 |

#### Validation days, experiment Q

Market time units per slice. Source: `slices_core_validation.md`, "## Experiment Q", "### Market time units per slice".

| Slice | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| all | 5760 | 5760 | 5760 | 5760 | 5760 | 5760 | 5760 |
| spike | 55 | 47 | 3 | 264 | 305 | 73 | 25 |
| negative | 431 | 357 | 259 | 85 | 79 | 6 | 2 |
| weekend | 1536 | 1536 | 1536 | 1536 | 1536 | 1536 | 1536 |
| holiday | 0 | 192 | 96 | 0 | 0 | 0 | 0 |

Relative MAE, all. Source: `slices_core_validation.md`, "## Experiment Q", "### Relative MAE, all".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.5304 | 0.5784 | 0.6227 | 0.6911 | 0.6059 | 0.5040 | 0.5152 | 0.5782 |
| chronos2_84 | 0.6147 | 0.5272 | 0.5860 | 0.6436 | 0.6478 | 0.5550 | 0.5115 | 0.5837 |
| timesfm25_84 | 0.6820 | 0.6716 | 0.6992 | 0.6544 | 0.6268 | 0.6172 | 0.5568 | 0.6440 |
| mstl_182 | 0.6611 | 0.6528 | 0.7160 | 0.7267 | 0.6682 | 0.6617 | 0.6955 | 0.6831 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, spike. Source: `slices_core_validation.md`, "## Experiment Q", "### Relative MAE, spike".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| mstl_182 | 0.8284 | 0.7439 | 0.9071 | 0.6238 | 0.5947 | 0.4224 | 0.9662 | 0.7266 |
| lgbm_load_826_slow | 0.7818 | 0.8434 | 1.0492 | 0.6844 | 0.5960 | 0.4409 | 0.8943 | 0.7557 |
| chronos2_84 | 0.8905 | 0.8072 | 0.9247 | 0.6042 | 0.6031 | 0.5549 | 1.0492 | 0.7763 |
| timesfm25_84 | 1.1275 | 0.8006 | 1.0623 | 0.6846 | 0.6823 | 0.7167 | 1.1353 | 0.8870 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, negative. Source: `slices_core_validation.md`, "## Experiment Q", "### Relative MAE, negative".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| chronos2_84 | 0.8159 | 0.2278 | 0.5317 | 2.2052 | 0.5600 | 2.9606 | 5.5160 | 1.8310 |
| timesfm25_84 | 1.3345 | 1.1011 | 3.0798 | 2.3258 | 0.4903 | 4.5511 | 1.7184 | 2.0859 |
| lgbm_load_826_slow | 0.7021 | 0.8100 | 2.2867 | 2.3995 | 0.9209 | 5.3741 | 6.9547 | 2.7783 |
| mstl_182 | 1.0882 | 1.0049 | 6.4428 | 3.3145 | 1.3697 | 76.5788 | 175.4980 | 37.8995 |

Relative MAE, weekend. Source: `slices_core_validation.md`, "## Experiment Q", "### Relative MAE, weekend".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 | 0.7268 | 0.6213 | 0.6131 | 0.4758 | 0.4719 | 0.6446 | 0.6140 | 0.5954 |
| lgbm_load_826_slow | 0.6473 | 0.7318 | 0.7448 | 0.6628 | 0.5535 | 0.5961 | 0.6379 | 0.6534 |
| timesfm25_84 | 0.7976 | 0.8464 | 0.8653 | 0.5035 | 0.4571 | 0.7614 | 0.6405 | 0.6960 |
| mstl_182 | 0.9026 | 0.8524 | 1.0336 | 0.6326 | 0.5611 | 1.0652 | 1.1655 | 0.8876 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, holiday. Source: `slices_core_validation.md`, "## Experiment Q", "### Relative MAE, holiday".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 |  | 0.3785 | 1.0292 |  |  |  |  |  |
| lgbm_load_826_slow |  | 0.3272 | 1.0367 |  |  |  |  |  |
| mstl_182 |  | 0.3945 | 1.2509 |  |  |  |  |  |
| naive |  | 1.0000 | 1.0000 |  |  |  |  |  |
| timesfm25_84 |  | 0.3391 | 1.2945 |  |  |  |  |  |

Relative MAE by hour of the day, mean over the zones. Source: `slices_core_validation.md`, "## Experiment Q", "### Relative MAE by hour of the day, mean over the zones".

| Hour | naive | mstl_182 | lgbm_load_826_slow | chronos2_84 | timesfm25_84 |
|---|---|---|---|---|---|
| 0 | 1.0000 | 0.4376 | 0.5405 | 0.3758 | 0.3979 |
| 1 | 1.0000 | 0.4595 | 0.5226 | 0.3783 | 0.3885 |
| 2 | 1.0000 | 0.4899 | 0.5058 | 0.3929 | 0.3953 |
| 3 | 1.0000 | 0.4963 | 0.4815 | 0.3970 | 0.4223 |
| 4 | 1.0000 | 0.5151 | 0.4979 | 0.4158 | 0.4492 |
| 5 | 1.0000 | 0.5388 | 0.5343 | 0.4593 | 0.5065 |
| 6 | 1.0000 | 0.5522 | 0.5875 | 0.5047 | 0.5900 |
| 7 | 1.0000 | 0.5962 | 0.5857 | 0.5415 | 0.6334 |
| 8 | 1.0000 | 0.6234 | 0.5786 | 0.5571 | 0.6670 |
| 9 | 1.0000 | 0.6813 | 0.5640 | 0.5752 | 0.6755 |
| 10 | 1.0000 | 0.7630 | 0.6037 | 0.6117 | 0.7146 |
| 11 | 1.0000 | 0.8004 | 0.6139 | 0.6347 | 0.7234 |
| 12 | 1.0000 | 0.8599 | 0.6348 | 0.6456 | 0.7262 |
| 13 | 1.0000 | 0.8873 | 0.6429 | 0.6368 | 0.7096 |
| 14 | 1.0000 | 0.8600 | 0.6214 | 0.6322 | 0.7012 |
| 15 | 1.0000 | 0.8146 | 0.6233 | 0.6297 | 0.6911 |
| 16 | 1.0000 | 0.7696 | 0.6127 | 0.6420 | 0.6955 |
| 17 | 1.0000 | 0.7411 | 0.5923 | 0.6565 | 0.7214 |
| 18 | 1.0000 | 0.7017 | 0.5651 | 0.6388 | 0.7183 |
| 19 | 1.0000 | 0.7295 | 0.5652 | 0.6549 | 0.7095 |
| 20 | 1.0000 | 0.7393 | 0.5824 | 0.6719 | 0.7089 |
| 21 | 1.0000 | 0.7417 | 0.6040 | 0.6926 | 0.7266 |
| 22 | 1.0000 | 0.7570 | 0.6278 | 0.7026 | 0.7426 |
| 23 | 1.0000 | 0.7664 | 0.6780 | 0.7105 | 0.7576 |

#### Test days, experiment Q

Market time units per slice. Source: `slices_core_test.md`, "## Experiment Q", "### Market time units per slice".

| Slice | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| all | 8644 | 8644 | 8644 | 8644 | 8644 | 8644 | 8644 |
| spike | 68 | 13 | 0 | 201 | 196 | 143 | 96 |
| negative | 261 | 229 | 269 | 99 | 133 | 100 | 26 |
| weekend | 2500 | 2500 | 2500 | 2500 | 2500 | 2500 | 2500 |
| holiday | 96 | 192 | 96 | 96 | 96 | 96 | 96 |

Relative MAE, all. Source: `slices_core_test.md`, "## Experiment Q", "### Relative MAE, all".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4028 | 0.4789 | 0.5245 | 0.4936 | 0.4440 | 0.5030 | 0.5079 | 0.4792 |
| chronos2_84 | 0.4718 | 0.4914 | 0.5889 | 0.5945 | 0.5946 | 0.5344 | 0.4920 | 0.5382 |
| timesfm25_84 | 0.4915 | 0.5232 | 0.6433 | 0.5840 | 0.6008 | 0.5855 | 0.5236 | 0.5646 |
| mstl_182 | 0.4901 | 0.5182 | 0.6181 | 0.6496 | 0.6466 | 0.5512 | 0.5101 | 0.5691 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, spike. Source: `slices_core_test.md`, "## Experiment Q", "### Relative MAE, spike".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 | 0.8611 | 0.9653 |  | 0.8548 | 0.8471 | 0.6963 | 0.8389 |  |
| lgbm_load_826_slow | 0.5978 | 0.9825 |  | 0.5797 | 0.6326 | 0.8127 | 0.9626 |  |
| mstl_182 | 0.8270 | 0.8208 |  | 0.6823 | 0.7035 | 0.6221 | 0.7159 |  |
| naive | 1.0000 | 1.0000 |  | 1.0000 | 1.0000 | 1.0000 | 1.0000 |  |
| timesfm25_84 | 0.9365 | 0.9737 |  | 0.8453 | 0.8582 | 0.8185 | 0.8687 |  |

Relative MAE, negative. Source: `slices_core_test.md`, "## Experiment Q", "### Relative MAE, negative".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 | 0.3209 | 0.2820 | 1.8377 | 0.4015 | 0.1694 | 0.2989 | 0.1570 | 0.4953 |
| lgbm_load_826_slow | 0.5730 | 0.8728 | 2.1239 | 0.4709 | 0.2838 | 0.2556 | 0.0640 | 0.6634 |
| timesfm25_84 | 0.5725 | 0.7020 | 2.6183 | 0.4838 | 0.3036 | 0.5052 | 0.1799 | 0.7665 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| mstl_182 | 1.0965 | 1.7086 | 4.8007 | 0.6347 | 0.2598 | 0.4659 | 0.2641 | 1.3186 |

Relative MAE, weekend. Source: `slices_core_test.md`, "## Experiment Q", "### Relative MAE, weekend".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.2937 | 0.3949 | 0.5190 | 0.5734 | 0.5730 | 0.4890 | 0.3759 | 0.4598 |
| chronos2_84 | 0.3186 | 0.3787 | 0.5173 | 0.5297 | 0.5225 | 0.5199 | 0.4347 | 0.4602 |
| timesfm25_84 | 0.3776 | 0.4299 | 0.6019 | 0.5716 | 0.5846 | 0.6034 | 0.4783 | 0.5210 |
| mstl_182 | 0.3665 | 0.4479 | 0.6185 | 0.8093 | 0.7950 | 0.5292 | 0.4571 | 0.5748 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, holiday. Source: `slices_core_test.md`, "## Experiment Q", "### Relative MAE, holiday".

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_84 | 0.7945 | 0.1997 | 0.3069 | 0.7016 | 0.6725 | 0.1935 | 0.1246 | 0.4276 |
| timesfm25_84 | 0.8632 | 0.2106 | 0.4149 | 0.6470 | 0.6299 | 0.1573 | 0.1179 | 0.4344 |
| lgbm_load_826_slow | 0.7608 | 0.2390 | 0.5091 | 1.1285 | 1.4557 | 0.4149 | 0.1143 | 0.6603 |
| mstl_182 | 0.5746 | 0.2636 | 0.7123 | 1.5014 | 1.5128 | 0.1542 | 0.1876 | 0.7009 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE by hour of the day, mean over the zones. Source: `slices_core_test.md`, "## Experiment Q", "### Relative MAE by hour of the day, mean over the zones".

| Hour | naive | mstl_182 | lgbm_load_826_slow | chronos2_84 | timesfm25_84 |
|---|---|---|---|---|---|
| 0 | 1.0000 | 0.3277 | 0.3879 | 0.2817 | 0.2959 |
| 1 | 1.0000 | 0.3366 | 0.3735 | 0.2803 | 0.2866 |
| 2 | 1.0000 | 0.3540 | 0.3763 | 0.2929 | 0.3023 |
| 3 | 1.0000 | 0.3843 | 0.3909 | 0.3149 | 0.3326 |
| 4 | 1.0000 | 0.4104 | 0.3955 | 0.3356 | 0.3656 |
| 5 | 1.0000 | 0.4524 | 0.4202 | 0.3764 | 0.4154 |
| 6 | 1.0000 | 0.4934 | 0.4610 | 0.4456 | 0.4898 |
| 7 | 1.0000 | 0.5212 | 0.4941 | 0.5172 | 0.5584 |
| 8 | 1.0000 | 0.5531 | 0.5208 | 0.5573 | 0.6063 |
| 9 | 1.0000 | 0.5725 | 0.5036 | 0.5573 | 0.5918 |
| 10 | 1.0000 | 0.5786 | 0.4861 | 0.5603 | 0.5899 |
| 11 | 1.0000 | 0.5914 | 0.4826 | 0.5631 | 0.5967 |
| 12 | 1.0000 | 0.6028 | 0.4794 | 0.5661 | 0.5891 |
| 13 | 1.0000 | 0.6196 | 0.4865 | 0.5756 | 0.5994 |
| 14 | 1.0000 | 0.6168 | 0.4772 | 0.5819 | 0.6023 |
| 15 | 1.0000 | 0.6103 | 0.4660 | 0.5898 | 0.6087 |
| 16 | 1.0000 | 0.6206 | 0.4784 | 0.5943 | 0.6218 |
| 17 | 1.0000 | 0.6252 | 0.5053 | 0.6036 | 0.6292 |
| 18 | 1.0000 | 0.6471 | 0.5243 | 0.6369 | 0.6525 |
| 19 | 1.0000 | 0.6649 | 0.5371 | 0.6672 | 0.6836 |
| 20 | 1.0000 | 0.6797 | 0.5412 | 0.6785 | 0.7060 |
| 21 | 1.0000 | 0.6909 | 0.5392 | 0.6756 | 0.7063 |
| 22 | 1.0000 | 0.7011 | 0.5377 | 0.6763 | 0.7031 |
| 23 | 1.0000 | 0.7325 | 0.5476 | 0.6858 | 0.7130 |

#### What the tables show

- The "all" tables hold the same values as the tables of "Model comparison", section 2, for experiment H.
- Validation H, spike: ES has no spike hour, so the mean is empty. In the six other zones every value of the four models is below 1, except `timesfm25_84` in DE_LU, 1.0278.
- Validation H, negative: the mean of each of the four models is above 1. In SE_1, SE_3 and SE_4 each of the four models is above 1. SE_3 has 2 negative hours and SE_4 has 1.
- Validation H, weekend: `chronos2_84` has the lowest mean, 0.5613, before `lgbm_load_826_slow` with 0.5970. On all hours `lgbm_load_826_slow` has the lowest mean.
- Validation H, holiday: only FR and ES have holiday hours, so the mean is empty. In FR each of the four models beside naive is below 1. In ES only `chronos2_84` is below 1.
- Validation H, hour: the lowest value of an hour belongs to `timesfm25_84` in hours 0 and 1, to `chronos2_84` in hours 2 to 7, and to `lgbm_load_826_slow` in hours 8 to 23. Every value of the four models is below 1. The highest is 0.9127, `mstl_182` in hour 13.
- Test H, spike: ES has no spike hour and FR has 3. In the six zones with spike hours every value of the four models is below 1.
- Test H, negative: in ES all four models are above 1. In SE_1 to SE_4 all four models are below 1. `chronos2_84` has the lowest mean, 0.4348.
- Test H, weekend: every value of the four models is below 1. The order of the means is the order of the "all" table.
- Test H, holiday: six values are above 1: `chronos2_84` in DE_LU, `lgbm_load_826_slow` in SE_2, and `timesfm25_84` and `mstl_182` in SE_1 and SE_2.
- Test H, hour: the lowest value of an hour belongs to `timesfm25_84` in hour 0, to `chronos2_84` in hours 1 to 8, and to `lgbm_load_826_slow` in hours 9 to 23.

### 4. The figures

`python -m epf.evaluation.diagnostic_figures --split S` reads `significance_core_{S}.csv` and `slices_core_{S}.csv` and nothing else. It runs no model. It wrote six files to `reports/figures/`:

| File | What it shows |
|---|---|
| `results_significance_validation.png` | Heat map of the Diebold-Mariano test, validation days |
| `results_significance_test.png` | The same, test days |
| `results_slices_H_validation.png` | Bar chart of the five named slices, experiment H, validation days |
| `results_slices_Q_validation.png` | The same, experiment Q, validation days |
| `results_slices_H_test.png` | The same, experiment H, test days |
| `results_slices_Q_test.png` | The same, experiment Q, test days |

- The heat map has the pairs down and the zones across, one panel for experiment H and one for experiment Q. The colour is the statistic, from orange at -5 to blue at 5 (`STATISTIC_LIMIT = 5.0` in `src/epf/evaluation/diagnostic_plots.py`). A statistic beyond the limit has the colour of the limit. A cell with a p-value at or above 0.05 has no colour. The text of a cell is its p-value.
- The bar chart has one panel per zone. It shows the relative MAE of every model on the slices all, spike, negative, weekend and holiday. The value axis is logarithmic and the same in every panel. Every bar starts at the line at 1. The lower end of the axis is the next 1, 2, 5 step below the lowest bar.
- The owner asked for these two figures. The owner chose the logarithmic axis after the validation figures with a linear axis were unreadable: two cells of about 92 and 144 pressed every other bar flat. That was before any test-day file existed.
- A second run of the command wrote the same bytes, on the validation days and on the test days.

### 5. Checks

Printed on 18 Dec 2026:

- Significance, validation days: an independent script recomputed all 140 rows from `daily_core.csv` without the module. The largest relative difference was 0.00e+00 in statistic, p_value, lag1_autocorrelation, mae_a, mae_b and mean_difference.
- Significance, test days: 140 rows, 90 days, no empty cell. The sign of every statistic agrees with mae_a minus mae_b. The largest difference of mae_a and mae_b to the newest rows of `backtest_core.csv` was 1.42e-14.
- Slices, validation days: an independent script recomputed all 2030 rows from the validation forecast files without the module. The units were equal in every row, no cell was empty on one side only, and the largest relative difference was 0.00e+00. 55 relative MAE cells are empty: 11 empty zone-slices times 5 models (spike in ES on H, holiday in five zones on H and Q).
- Slices, test days: 2030 rows. The units of `all` are 2161 on H and 8644 on Q, as `len(split_index(config, experiment, "test"))` gives. The 25-hour day 2026-10-25 lies inside. The largest difference of the MAE and the relative MAE of `all` to `backtest_core.csv` was 0.00e+00. The 24 hour slices add up to `all`. 10 rows have 0 units: spike in ES on H and Q, five models each.
- The units per slice on the validation days are equal to a scratch count printed before the design was fixed.

The test suite:

- At the start of the day: `1152 passed`.
- After the test-day runs of both commands and the six figures: `1298 passed in 85.52s (0:01:25)`. No test failed.
- 146 tests are new since the start of the day: 39 in `tests/test_significance.py`, 45 in `tests/test_slices.py`, 40 in `tests/test_diagnostic_plots.py` and 22 in `tests/test_diagnostic_figures.py`. They were counted with `pytest --collect-only`.
- After the final review of the day, three tests were added: one in `tests/test_significance.py` (now 40) and two in `tests/test_diagnostic_figures.py` (now 24). The suite then printed `1301 passed in 81.10s (0:01:21)`, and 149 tests are new since the start of the day.

### 6. Run time

| Command | Validation days | Test days |
|---|---|---|
| `python -m epf.evaluation.significance --split ...` | 1.8 s | 2.0 s |
| `python -m epf.evaluation.slices --split ...` | 2.3 s | 2.5 s |
| `python -m epf.evaluation.diagnostic_figures --split ...` | 3.0 s | 3.4 s |

The `significance` and the `slices` command ran on the test days once and were not run there a second time.

### 7. Limits

The significance test, from the notes of both files:

- No p-value is corrected for the number of tests. This file holds 140 tests.
- The normal distribution gives p-values that are a little smaller than Student t with n-1 degrees of freedom.
- The variance has no autocovariance term. The reference model naive uses the price of 7 days before, so the loss differences of a pair with naive can be related over several days, and its p-values can be too small.
- Zones with nearly the same prices are not independent tests.
- The experiments cover the same days, so their tests are not independent of each other.

Further limits of the significance test:

- 18 of 70, 16 of 70, 23 of 70 and 26 of 70 tests lie outside the band of the lag-1 check, on validation H, validation Q, test H and test Q.
- 15, 11, 19 and 19 of these tests are in pairs with naive (section 2).
- The validation days are 60 days of one summer, 2026-06-23 to 2026-08-21.
- The source of the daily-sum form of the test is not verified yet.
- The gap between the normal distribution and Student t was printed by a one-off check outside the repo, with the standard library of Python. It read the four committed significance CSV files. At a statistic of 2.00 and 60 days the two-sided p-value is 0.0455 with the normal distribution and 0.0501 with Student t on 59 degrees of freedom. On the validation days 2 of the 140 tests change side of 0.05: `lgbm_load_826_slow` against `chronos2_84` in SE_2 on H (0.0496 against 0.0543) and in DE_LU on Q (0.0485 against 0.0532). On the test days none of the 140 tests changes side. No module and no test of the repo computes a t p-value. The owner decided the normal distribution (DECISIONS entry 114, D6).

The error slices, from the notes of both files:

- The spike and the negative slice are picked by the realised price, which no forecast knows in advance.
- The reference model naive repeats the price of 7 days before, so it is weak on spikes by its construction.
- A slice with few units gives a noisy value. The first table of each experiment shows the units.
- The hour values of each zone stand in the CSV file.

Further limits of the error slices:

- A slice with very few units gives a noisy relative MAE. On the validation days of experiment H the negative slice has 2 hours in SE_3 and 1 in SE_4, and `mstl_182` has 92.4282 and 143.6400 there.
- DE_LU, SE_1, SE_2, SE_3 and SE_4 have no holiday on the validation days. FR has two holidays there, 2026-07-14 and 2026-08-15, and ES one, 2026-08-15. On the test days each zone has one holiday and FR two: DE_LU 2026-10-03, FR 2026-11-01 and 2026-11-11, ES 2026-10-12, SE_1 to SE_4 2026-10-31. So a holiday cell rests on one or two days.
- The spike slice has 0 to 75 hours per zone on the validation days of experiment H and 0 to 52 on the test days. ES has no spike hour on experiment H on either split, and none on experiment Q on the test days.

For both:

- ES: 7 of the 90 test days, 2026-11-06 to 2026-11-12, have no wind forecast and no solar forecast. `lgbm_load_826_slow` reads these inputs, so its ES values on the test days include these days. The other four models read prices only.
- SE_1 and SE_2 give near-duplicate results. They are two zones, but not two independent pieces of evidence.
- SE_4 has no usable solar forecast.
- At a page width of about 17 cm the text inside the six figures comes out at about 3 to 4 points. This is open for the report.

### 8. How to run it again

```
.venv\Scripts\python -m epf.evaluation.significance --split validation
.venv\Scripts\python -m epf.evaluation.slices --split validation
.venv\Scripts\python -m epf.evaluation.diagnostic_figures --split validation
```

- `--split test` gives the test days. Do not run `significance` or `slices` with `--split test` again without asking. Each read the test days once, on 18 Dec 2026.
- None of the three runs a model. `significance` needs `daily_core.csv` only, which is committed. `slices` needs the forecast files under `data/forecasts/` and the processed tables, which git ignores. `diagnostic_figures` needs the two CSV files of the split.
- After a new backtest run of one of the five models, or a change of `backtest.test_models`, run `significance` again. Until then the two cases of `test_the_committed_files_equal_what_the_command_builds` in `tests/test_significance.py` fail.

## Chronos-2 with covariates and the price-only twin

Wrapped, compared, frozen and scored on the validation and the test days on 19 Dec 2026 (DECISIONS entries 124 to 128, 133 and 134). The owner picked the candidates, the rule, the twin and the two test-day runs in entry 120 (D8, D9 and D10). The other parts of these entries were proposed, and the owner approved them on 2026-12-20 (entry 137). The model is `src/epf/models/chronos2_cov.py`, the family `chronos2_cov`. It is the Chronos-2 of `chronos2_84`, with the calendar and other inputs beside the prices. Nothing is fitted on the prices of the project. The price-only twin `lgbm_price_826_slow` is `lgbm_load_826_slow` with the groups `price` and `calendar` only. It runs through `src/epf/models/lgbm.py`. After the validation runs `reports/results/backtest_core.csv` held 392 rows and `daily_core.csv` 25620. After the test runs they hold 420 and 28140.

The frozen setting and the twin were each scored on the test days once, after the owner said yes (section 9). The two covariate candidates that lost were not. SE_1 and SE_2 are near-duplicates (DECISIONS entry 48), so the seven zones are not seven independent results.

### In short

- The frozen setting is `chronos2_fcst_84`: `amazon/chronos-2` at the commit `29ec3766d36d6f73f0696f85560a422f50e8498c`, with 84 days of context. Beside the prices it reads the calendar and the day-ahead load, wind and solar forecast (entry 126).
- It was chosen from three nested candidates. `chronos2_load_84` adds actual load at D-2, and `chronos2_all_84` adds weather too. All three ran on the 60 validation days of experiment H for all seven zones. The rule was fixed and committed before the runs: the lowest mean relative MAE over the seven zones wins (entry 125).
- The three candidates are a tie inside the noise of 60 days: 0.4746, 0.4759 and 0.4760. The bootstrap intervals of both differences to the winner hold zero (section 6).
- Mean relative MAE over the seven zones: 0.4746 on validation H, 0.4912 on validation Q, 0.3896 on test H and 0.4248 on test Q. `chronos2_84` has 0.5551, 0.5837, 0.5080 and 0.5382 on the same days. `lgbm_load_826_slow` has 0.5316, 0.5782, 0.4716 and 0.4792, and `mstl_182` has 0.6887, 0.6831, 0.5666 and 0.5691.
- RQ2 for Chronos-2: on validation H, `chronos2_84` is +0.0809 against the winner (95% interval +0.0606 to +0.1030). Both read 84 days of prices. On the test days the winner is 0.1184 lower on H and 0.1134 lower on Q, in all seven zones on both experiments. The test gaps have no interval.
- RQ2 for LightGBM: the twin is +0.1087 (+0.0799 to +0.1404) against `lgbm_load_826_slow` on validation H and +0.1059 (+0.0766 to +0.1379) on validation Q. On the test days it is 0.1434 higher on H and 0.1361 higher on Q, in all seven zones on both experiments. The pair does not split the gain between the day-ahead forecasts and actual load at D-2 (entry 128).
- The test mean on H, 0.3896, is below 0.42, the bound that asks for a search for leakage first (PROJECT_CONTEXT §7). A read-only audit found no leak. The owner answered "No leak found, go on" (entry 133, section 10).
- Time on the CPU: the three runs on experiment H took 223, 259 and 396 seconds from start to end. The winner took 1060 seconds on experiment Q, and its test run took 1847 seconds for both experiments. The twin took 236 seconds on the validation days and 516 seconds on the test days (section 11).

### 1. How a forecast is made

**The library and the model.** `chronos-forecasting` 2.3.2 on `torch` 2.15.0+cpu, as for `chronos2_84`. The family `chronos2_cov` uses the model section `foundation_models.chronos2`, the section of `chronos2_84`: `amazon/chronos-2` at the pinned commit, on the CPU (entry 124).

**What the model receives.** The backtest hands the wrapper the cut inputs of delivery day D, `DayInputs` of `src/epf/evaluation/cutoff.py`. The wrapper reads no table and no file. For each zone and day it hands one dict to `predict_quantiles`:

- `target`: the last `context_days` times 24 hourly or 96 quarter-hour prices before the price cut, oldest first. This is the context of `chronos2_84` (entry 94).
- `past_covariates`: the covariates on the market time units of the target.
- `future_covariates`: the covariates on the market time units of D. Actual load has no future key.

**The covariates.** A config entry names its groups. Each group gives these covariates (entry 124, `covariates` in `src/epf/models/chronos2_cov.py` and the `features` section of `config/config.yaml`):

| Group | Covariates | Past | Future | Rule |
|---|---|---|---|---|
| `calendar` | `hour`, `quarter_hour` on Q only, `weekday` | yes | yes | Numbers in market time. `weekday` runs from 0 on Monday to 6 on Sunday. A holiday has the weekday 6 |
| `load_forecast` | `load_forecast` | yes | yes | The day-ahead load forecast |
| `wind_forecast` | `wind_forecast` | yes | yes | The sum of the onshore and the offshore day-ahead wind forecast. Only DE_LU has an offshore column, so in the other six zones it is the onshore forecast |
| `solar_forecast` | `solar_forecast` | yes | yes | The day-ahead solar forecast. All empty in SE_1 to SE_4 |
| `actual_load` | `actual_load` | yes | no | Actual load through D-2. The last day of the context, D-1, is empty because of the D-2 cut |
| `weather` | `temperature_2m`, `wind_speed_10m`, `wind_speed_100m`, `shortwave_radiation` | yes | yes | The forecast of the hour of the unit. `shortwave_radiation` is taken one hour later. On Q an hourly value stands on its four quarter-hours |

- The forecast groups come from `builder.forecast_features` without lags, and the weather from `builder.weather_features`. These are the functions of the LightGBM features. So both models read the forecast sums and the weather hour by one rule (entry 124).
- A forecast sum is empty where one of its summed columns is empty (`forecast_features` in `src/epf/features/builder.py`).

**Empty values.** An empty value is handed over as NaN, and the model masks it. Nothing is filled (entries 30 and 124). A covariate whose columns a zone lacks entirely is handed over all empty. So every zone has the same keys. The owner picked this rule (entry 120).

**The holiday as a Sunday.** The calendar has no 0/1 holiday column. A holiday gets the weekday 6, as a Sunday does. Chronos-2 scales each covariate, D included, by the mean and the spread of its context (section 2). A 0/1 column that is 0 for 84 days and 1 on D would enter at arcsinh(1e5), about 12.2. Usual values lie near plus or minus 2. With the holiday lists of the config this happens on ES 2026-08-15 (validation), on DE_LU 2026-10-03 (test) and on SE_1 to SE_4 on 2026-10-31 (test). As a Sunday, the weekday of a holiday stays inside the range of every context (entry 120). The cost: the calendar cannot tell a holiday from a Sunday.

**The forecast.** One call of `predict_quantiles` per zone and delivery day. The point forecast is the 0.5 quantile, the median (entry 95). A context longer than the model allows stops the run, as for `chronos2_84`.

**Fit.** `fit` loads the weights on its first call and estimates nothing. The backtest still calls it on the first scored day and every 7th day, as for every model.

### 2. What the code relies on in `chronos-forecasting` 2.3.2

Checked on 19 Dec 2026 before the first validation run, against the installed source, the cached model and a scratch probe (entries 120 and 124). The line numbers below were read again in the installed source for this section.

| Fact | Evidence | What the code does with it |
|---|---|---|
| Each covariate is scaled by the mean and the spread of its context, and arcsinh follows. The covariates of D are scaled with the mean and the spread of their context | `chronos2/model.py:408` scales the context. `chronos2/model.py:454` scales the future covariates with the same mean and spread. `InstanceNorm` in `chronos_bolt.py` applies arcsinh when `use_arcsinh` is set, and the `config.json` of the pinned revision has `"use_arcsinh": true` | No 0/1 holiday column. A holiday counts as a Sunday (section 1) |
| A spread of zero is replaced by 1e-5 | `InstanceNorm.forward` in `chronos_bolt.py`, line 113 | A column that is constant over the context and differs on D would enter at an extreme value. A holiday column would be such a column |
| An empty value is masked | `chronos2/model.py:395-417` builds a mask from `isnan` and sets a masked value to 0 after scaling. For an all-empty row `InstanceNorm` takes a mean of 0 and a spread of 1 (`chronos_bolt.py`, lines 111 and 112) | NaN is handed over as it is. Nothing is filled |
| A covariate with empty values gives a finite forecast | The probe forecast DE_LU on 2026-06-23 with the cached weights. All three cases gave a finite forecast: a covariate that is empty everywhere, one that is empty for its last 7 days and all of D, and actual load that is empty on its last day | The Swedish solar covariate is handed over all empty |
| An empty covariate is not the same as no covariate | In the probe an all-empty covariate moved the DE_LU forecast by up to 20.27 EUR/MWh against the call without it. An all-zero covariate moved it by 10.31 | Every zone gets the same keys, so the input has the same form in every zone |
| The input has fixed lengths, and the future keys are a subset of the past keys | `preprocess._validate_list_of_dicts` of the installed library (entry 124) | The past covariates stand on the market time units of the target. `actual_load` has no future key |

### 3. The candidates

| Name | Groups | Variates on H | Variates on Q |
|---|---|---|---|
| `chronos2_fcst_84` | `calendar`, `load_forecast`, `wind_forecast`, `solar_forecast` | 6 | 7 |
| `chronos2_load_84` | the groups of `chronos2_fcst_84`, and `actual_load` | 7 | 8 |
| `chronos2_all_84` | the groups of `chronos2_load_84`, and `weather` | 11 | 12 |

- Each candidate has 84 days of context: 2016 hours or 8064 quarter-hours, as `chronos2_84` has.
- The variates are the target and one per past covariate. A one-off check outside the repo printed the counts on 19 Dec 2026. It read the config only and called `covariates` of `chronos2_cov.py` on a synthetic day. On Q each candidate has one more variate, `quarter_hour`.
- Each candidate adds one kind of input to the one before it, as `lgbm_fcst`, `lgbm_load` and `lgbm_all` did (entry 125). `chronos2_load_84` holds the same kinds of input as `lgbm_load_826_slow` (entry 120).
- The candidates are entries under `models` in `config/config.yaml`, with the key `groups`. The two that lost stay there so that their rows can be reproduced (entry 126).
- 84 days before the first validation day is 2026-03-31. That is inside the weather period, which starts on 2024-03-15 (entry 125).

**The twin.** `lgbm_price_826_slow` has the groups `price` and `calendar`. Everything else is that of `lgbm_load_826_slow`: 400 trees, a learning rate of 0.025 and a window of 826 days. It was named in the config before any run (entry 125). It is no candidate, and no rule picks it.

### 4. The rule

Fixed and committed before the runs, in commit `f4c452e` at 2026-12-19T09:19:24Z. The first run started at 2026-12-19T09:32:01Z. The owner picked the rule (entries 120 and 125). It is the rule of entry 97, in the words of entry 87:

- The winner is the setting with the lowest mean relative MAE over the seven zones on the validation days of experiment H, among the settings whose run passes every check.
- Run time is reported and does not decide.
- The three candidates compete with each other.
- A mean clearly below 0.42 starts a search for leakage before a winner is named.
- Two settings with the same mean to four decimals: the one with fewer inputs wins, `chronos2_fcst_84` before `chronos2_load_84` before `chronos2_all_84`.
- The winner then runs on the validation days of experiment Q.

### 5. Validation results, experiment H

60 validation days, 2026-06-23 to 2026-08-21, 1440 hours per zone. Runs 1 to 3 of 19 Dec 2026, on the CPU of the laptop of the other models, with seed 42. Every run ended with exit code 0 and passed its four checks in all seven zones.

As `python -m epf.evaluation.tables --experiment H --split validation --models chronos2_fcst_84 chronos2_load_84 chronos2_all_84 chronos2_84 lgbm_load_826_slow mstl_182 naive` prints it:

```
Relative MAE, experiment H, validation days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.4353 | 0.4654 | 0.4775 | 0.6022 | 0.4688 | 0.4707 | 0.4022 | 0.4746 |
| chronos2_load_84 | 0.4334 | 0.4697 | 0.4841 | 0.5903 | 0.4742 | 0.4703 | 0.4090 | 0.4759 |
| chronos2_all_84 | 0.4368 | 0.4614 | 0.5027 | 0.5862 | 0.4721 | 0.4603 | 0.4126 | 0.4760 |
| lgbm_load_826_slow | 0.4909 | 0.5548 | 0.5707 | 0.6235 | 0.5122 | 0.4890 | 0.4797 | 0.5316 |
| chronos2_84 | 0.5874 | 0.5071 | 0.5463 | 0.6217 | 0.5893 | 0.5335 | 0.5006 | 0.5551 |
| mstl_182 | 0.7106 | 0.6521 | 0.7165 | 0.7317 | 0.6666 | 0.6596 | 0.6837 | 0.6887 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
```

The same models, as a read-only script of the day printed them from the newest rows of `backtest_core.csv`. "Day loops" is the sum of `wall_seconds` over the seven zones. The last number is the largest difference between the `naive_mae` of a row and the MAE of the saved naive row of the same zone:

```
chronos2_fcst_84 H validation: zones 7, mean relative MAE 0.4746, lowest 0.4022 in SE_4, day loops 217.2 s, peak 1078 MB, started 2026-12-19T09:32:02Z, largest difference of naive_mae to the naive rows 0.00e+00
chronos2_load_84 H validation: zones 7, mean relative MAE 0.4759, lowest 0.4090 in SE_4, day loops 253.6 s, peak 1082 MB, started 2026-12-19T09:36:16Z, largest difference of naive_mae to the naive rows 0.00e+00
chronos2_all_84 H validation: zones 7, mean relative MAE 0.4760, lowest 0.4126 in SE_4, day loops 388.8 s, peak 1111 MB, started 2026-12-19T09:40:53Z, largest difference of naive_mae to the naive rows 0.00e+00
chronos2_84 H validation: zones 7, mean relative MAE 0.5551, lowest 0.5006 in SE_4, day loops 58.7 s, peak 1028 MB, started 2026-11-27T04:32:43Z, largest difference of naive_mae to the naive rows 0.00e+00
lgbm_load_826_slow H validation: zones 7, mean relative MAE 0.5316, lowest 0.4797 in SE_4, day loops 436.8 s, peak 315 MB, started 2026-11-26T15:44:14Z, largest difference of naive_mae to the naive rows 0.00e+00
mstl_182 H validation: zones 7, mean relative MAE 0.6887, lowest 0.6521 in FR, day loops 565.9 s, peak 248 MB, started 2026-11-25T06:53:20Z, largest difference of naive_mae to the naive rows 0.00e+00
naive H validation: zones 7, mean relative MAE 1.0000, lowest 1.0000 in DE_LU, day loops 2.1 s, peak 155 MB, started 2026-11-24T14:52:26Z, largest difference of naive_mae to the naive rows 0.00e+00
```

By the rule the winner is `chronos2_fcst_84` with a mean of 0.4746. The tie-break did not decide, because the next candidate, `chronos2_load_84`, has 0.4759 (entry 126).

`chronos2_fcst_84` per zone, as run 1 printed it. The MAE and the RMSE are in EUR/MWh. The seconds are the day loop of the zone:

```
DE_LU  H  days 60  mtus 1440  empty 0  MAE 15.23  RMSE 31.81  relative MAE 0.4353  35.29 s  peak 1050 MB
FR     H  days 60  mtus 1440  empty 0  MAE 15.87  RMSE 22.21  relative MAE 0.4654  30.66 s  peak 1061 MB
ES     H  days 60  mtus 1440  empty 0  MAE 11.59  RMSE 16.27  relative MAE 0.4775  30.97 s  peak 1066 MB
SE_1   H  days 60  mtus 1440  empty 0  MAE 11.10  RMSE 19.61  relative MAE 0.6022  30.04 s  peak 1067 MB
SE_2   H  days 60  mtus 1440  empty 0  MAE 9.36  RMSE 15.76  relative MAE 0.4688  30.00 s  peak 1070 MB
SE_3   H  days 60  mtus 1440  empty 0  MAE 14.10  RMSE 20.12  relative MAE 0.4707  29.97 s  peak 1075 MB
SE_4   H  days 60  mtus 1440  empty 0  MAE 18.39  RMSE 28.70  relative MAE 0.4022  30.30 s  peak 1078 MB
```

The solar covariate of SE_1 to SE_4 is empty, like the solar feature of LightGBM (entry 71).

### 6. How firm the choice is

The output of `python -m epf.evaluation.firmness --winner chronos2_fcst_84 --models chronos2_fcst_84 chronos2_load_84 chronos2_all_84 chronos2_84 lgbm_load_826_slow mstl_182 --without SE_2`, printed on 19 Dec 2026 after the runs:

```
Experiment H, validation days 2026-06-23 to 2026-08-21, zones ['DE_LU', 'FR', 'ES', 'SE_1', 'SE_2', 'SE_3', 'SE_4']

1. Recompute from the forecast files, without the harness metrics
   42 model and zone pairs. Largest relative difference of MAE and relative MAE to the saved rows: 0.0e+00
   forecasts outside the validation days or not 1440 per zone: 0. Actual prices that differ from the processed table: 0. Empty forecasts: 0
   (these three counts are over the files of the given models and of naive)
   mean of the daily MAE values, weighted by their market time units, against the pooled MAE, largest relative difference: 3.6e-16. Days per model and zone: [60]
   largest difference of one daily MAE in the daily file to the forecast files: 0.0e+00 EUR/MWh

2. Mean relative MAE over the 7 zones, by half of the days
                    first 30 days  last 30 days  all 60 days
chronos2_fcst_84           0.4875        0.4662       0.4746
chronos2_load_84           0.4848        0.4712       0.4759
chronos2_all_84            0.4839        0.4723       0.4760
lgbm_load_826_slow         0.5375        0.5365       0.5316
chronos2_84                0.5728        0.5446       0.5551
mstl_182                   0.7135        0.6694       0.6887

3. How often is each model the best of the 6 in a zone, and its median and mean over the zones
                    zones won  median over zones   mean
chronos2_fcst_84            3             0.4688 0.4746
chronos2_load_84            1             0.4703 0.4759
chronos2_all_84             3             0.4614 0.4760
lgbm_load_826_slow          0             0.5122 0.5316
chronos2_84                 0             0.5463 0.5551
mstl_182                    0             0.6837 0.6887
   best model per zone: {'DE_LU': 'chronos2_load_84', 'FR': 'chronos2_all_84', 'ES': 'chronos2_fcst_84', 'SE_1': 'chronos2_all_84', 'SE_2': 'chronos2_fcst_84', 'SE_3': 'chronos2_all_84', 'SE_4': 'chronos2_fcst_84'}

4. Bootstrap over the 60 days (2000 resamples of whole days, seed 42):
   difference in mean relative MAE over the 7 zones, other model minus chronos2_fcst_84
   chronos2_load_84    mean +0.0012   95% interval -0.0035 to +0.0055   share of resamples where chronos2_fcst_84 is better: 71.2%
   chronos2_all_84     mean +0.0013   95% interval -0.0065 to +0.0091   share of resamples where chronos2_fcst_84 is better: 62.8%
   lgbm_load_826_slow  mean +0.0570   95% interval +0.0306 to +0.0817   share of resamples where chronos2_fcst_84 is better: 100.0%
   chronos2_84         mean +0.0809   95% interval +0.0606 to +0.1030   share of resamples where chronos2_fcst_84 is better: 100.0%
   mstl_182            mean +0.2158   95% interval +0.1771 to +0.2608   share of resamples where chronos2_fcst_84 is better: 100.0%

5. Mean relative MAE over the 6 zones without SE_2
chronos2_fcst_84     0.4756
chronos2_load_84     0.4761
chronos2_all_84      0.4767
lgbm_load_826_slow   0.5348
chronos2_84          0.5494
mstl_182             0.6924

6a. Relative MAE by hour of the day (Europe/Berlin), mean over the 7 zones
      chronos2_fcst_84  chronos2_load_84  chronos2_all_84  lgbm_load_826_slow  chronos2_84  mstl_182
hour                                                                                                
0               0.3428            0.3440           0.3480              0.5150       0.3523    0.4327
1               0.3688            0.3712           0.3760              0.5220       0.3841    0.4939
2               0.3760            0.3782           0.3815              0.5103       0.3979    0.5307
3               0.3867            0.3884           0.3874              0.4925       0.4152    0.5457
4               0.3994            0.4031           0.4009              0.4847       0.4363    0.5625
5               0.4168            0.4181           0.4193              0.4923       0.4664    0.5663
6               0.4587            0.4587           0.4586              0.5329       0.4983    0.5614
7               0.4743            0.4738           0.4762              0.5202       0.5143    0.6097
8               0.4757            0.4750           0.4761              0.5096       0.5182    0.6252
9               0.4624            0.4601           0.4590              0.5179       0.5286    0.6706
10              0.4971            0.4953           0.4951              0.5549       0.5627    0.7670
11              0.5153            0.5179           0.5147              0.5555       0.5838    0.8101
12              0.5203            0.5227           0.5229              0.5873       0.5924    0.8833
13              0.5265            0.5286           0.5258              0.5888       0.5910    0.9127
14              0.5166            0.5154           0.5116              0.5661       0.5803    0.8891
15              0.5116            0.5106           0.5114              0.5517       0.5787    0.8246
16              0.5061            0.5097           0.5072              0.5453       0.5939    0.7661
17              0.4884            0.4887           0.5004              0.5203       0.6282    0.7292
18              0.4682            0.4695           0.4731              0.5066       0.6146    0.6940
19              0.5038            0.5061           0.5100              0.5182       0.6302    0.7271
20              0.5086            0.5108           0.5092              0.5339       0.6302    0.7342
21              0.5320            0.5363           0.5336              0.5674       0.6605    0.7397
22              0.5491            0.5542           0.5430              0.5910       0.6841    0.7526
23              0.5449            0.5505           0.5482              0.6378       0.6818    0.7776

6b. Relative MAE of chronos2_fcst_84 by hour of the day (Europe/Berlin) and zone
      DE_LU     FR     ES   SE_1   SE_2   SE_3   SE_4   mean
hour                                                        
0    0.3596 0.4148 0.4184 0.3352 0.3186 0.2643 0.2887 0.3428
1    0.3832 0.4871 0.3398 0.3428 0.3406 0.3324 0.3554 0.3688
2    0.4296 0.4535 0.3510 0.3576 0.3532 0.3459 0.3412 0.3760
3    0.4425 0.4395 0.3558 0.3914 0.3786 0.3697 0.3296 0.3867
4    0.4617 0.4160 0.3318 0.4506 0.3905 0.3940 0.3510 0.3994
5    0.4361 0.5006 0.3176 0.5092 0.4319 0.3746 0.3474 0.4168
6    0.4493 0.6083 0.3751 0.5301 0.4591 0.4181 0.3708 0.4587
7    0.4522 0.6012 0.4215 0.5589 0.4678 0.4376 0.3810 0.4743
8    0.4798 0.6092 0.3892 0.5391 0.4858 0.4319 0.3952 0.4757
9    0.4807 0.4853 0.3977 0.5323 0.4487 0.4506 0.4413 0.4624
10   0.4854 0.4450 0.4749 0.5696 0.4890 0.5228 0.4930 0.4971
11   0.4667 0.4509 0.5559 0.6032 0.5163 0.5249 0.4889 0.5153
12   0.4185 0.4357 0.5614 0.6390 0.5592 0.5501 0.4781 0.5203
13   0.3987 0.4151 0.5899 0.6737 0.5684 0.5590 0.4806 0.5265
14   0.3836 0.4001 0.6106 0.6868 0.5648 0.5235 0.4467 0.5166
15   0.3812 0.4213 0.6284 0.6988 0.5490 0.4867 0.4156 0.5116
16   0.3594 0.4132 0.6128 0.6770 0.5296 0.5194 0.4314 0.5061
17   0.3565 0.4227 0.6044 0.7015 0.4870 0.4832 0.3633 0.4884
18   0.3368 0.4091 0.4866 0.7358 0.5064 0.4449 0.3576 0.4682
19   0.4416 0.4368 0.4278 0.7467 0.4735 0.5931 0.4072 0.5038
20   0.4812 0.5049 0.4371 0.7097 0.4578 0.5551 0.4141 0.5086
21   0.4984 0.5258 0.5175 0.7023 0.4706 0.5688 0.4406 0.5320
22   0.5400 0.5528 0.4999 0.7294 0.4565 0.5825 0.4822 0.5491
23   0.5141 0.6224 0.4575 0.7381 0.4568 0.5422 0.4832 0.5449

6c. Mean relative MAE over the 7 zones by calendar week (Monday to Sunday)
            days  chronos2_fcst_84  chronos2_load_84  chronos2_all_84  lgbm_load_826_slow  chronos2_84  mstl_182
week from                                                                                                       
2026-06-22     6            0.6874            0.6896           0.7101              0.6621       0.7525    0.9158
2026-06-29     7            0.5383            0.5280           0.5210              0.5974       0.6831    0.8159
2026-07-06     7            0.3290            0.3290           0.3489              0.3495       0.3926    0.5112
2026-07-13     7            0.4911            0.4924           0.4771              0.6023       0.5761    0.7895
2026-07-20     7            0.5236            0.5213           0.5353              0.6420       0.6083    0.8905
2026-07-27     7            0.5126            0.5136           0.5154              0.5809       0.6073    0.8294
2026-08-03     7            0.4802            0.4870           0.4660              0.5356       0.5885    0.7632
2026-08-10     7            0.3880            0.3987           0.4031              0.4741       0.4426    0.4999
2026-08-17     5            0.4751            0.4790           0.4768              0.5285       0.5578    0.6011

6d. Days of chronos2_fcst_84: delivery days with a daily MAE above naive, and the share of its summed absolute error in its 6 worst days
       days above naive  of days share in the 6 worst days
DE_LU                 8       60                     29.9%
FR                    9       60                     19.0%
ES                    6       60                     19.4%
SE_1                 14       60                     40.8%
SE_2                 12       60                     35.8%
SE_3                  5       60                     24.1%
SE_4                  5       60                     24.9%
   daily MAE above naive on 59 of the 420 days of all zones
```

What it shows:

- **The three candidates are a tie.** Against the winner `chronos2_load_84` is +0.0012 (95% interval -0.0035 to +0.0055) and `chronos2_all_84` is +0.0013 (-0.0065 to +0.0091). Both intervals hold zero. So adding actual load at D-2, or actual load and weather together, gives no difference that these 60 days can show (entry 126).
- **The order changes between the halves of the days.** In the first 30 days `chronos2_all_84` has 0.4839, `chronos2_load_84` 0.4848 and `chronos2_fcst_84` 0.4875. In the last 30 days the winner is first with 0.4662.
- **The zones disagree.** Of the six models the winner is the best in ES, SE_2 and SE_4, `chronos2_all_84` in FR, SE_1 and SE_3, and `chronos2_load_84` in DE_LU.
- **The covariates help Chronos-2 on these days.** `chronos2_84`, the price-only setting with the same context, is +0.0809 (+0.0606 to +0.1030).
- **The winner is ahead of the frozen LightGBM setting.** `lgbm_load_826_slow` is +0.0570 (+0.0306 to +0.0817). `mstl_182` is +0.2158 (+0.1771 to +0.2608).
- **By hour of the day** the mean of the winner is below those of `chronos2_84` and `lgbm_load_826_slow` in all 24 hours (block 6a). Its error grows from 0.3428 at hour 0 to 0.5491 at hour 22.
- Without SE_2 the three candidates have 0.4756, 0.4761 and 0.4767, and the winner stays first.
- The winner has a daily MAE above the naive forecast on 59 of the 420 days of all zones. `chronos2_84` had 80 on the same days (block 6d in section 7 of "Chronos-2 zero-shot"). The 6 worst days of the winner hold 19.0% of its error in FR and 40.8% in SE_1.
- So the freeze means that the rule picks this setting. It does not show that the setting is better than `chronos2_load_84` and `chronos2_all_84` (entry 126).

### 7. Experiment Q, validation

`chronos2_fcst_84` with the same config entry, on the 15-minute table (run 4). No other covariate candidate ran on experiment Q (entry 127). The run started at 2026-12-19T10:10:40Z, after the freeze commit `3326249` at 10:00:25Z. It ended with exit code 0 after 1060 seconds and passed its four checks in all seven zones.

As `python -m epf.evaluation.tables --experiment Q --split validation --models chronos2_fcst_84 chronos2_84 lgbm_load_826_slow mstl_182 naive` prints it:

```
Relative MAE, experiment Q, validation days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.4264 | 0.4656 | 0.4741 | 0.5987 | 0.5388 | 0.4861 | 0.4484 | 0.4912 |
| lgbm_load_826_slow | 0.5304 | 0.5784 | 0.6227 | 0.6911 | 0.6059 | 0.5040 | 0.5152 | 0.5782 |
| chronos2_84 | 0.6147 | 0.5272 | 0.5860 | 0.6436 | 0.6478 | 0.5550 | 0.5115 | 0.5837 |
| mstl_182 | 0.6611 | 0.6528 | 0.7160 | 0.7267 | 0.6682 | 0.6617 | 0.6955 | 0.6831 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
```

The same models, as the row script of section 5 printed them:

```
chronos2_fcst_84 Q validation: zones 7, mean relative MAE 0.4912, lowest 0.4264 in DE_LU, day loops 1054.9 s, peak 1186 MB, started 2026-12-19T10:10:42Z, largest difference of naive_mae to the naive rows 0.00e+00
chronos2_84 Q validation: zones 7, mean relative MAE 0.5837, lowest 0.5115 in SE_4, day loops 157.6 s, peak 1022 MB, started 2026-11-27T04:42:58Z, largest difference of naive_mae to the naive rows 0.00e+00
lgbm_load_826_slow Q validation: zones 7, mean relative MAE 0.5782, lowest 0.5040 in SE_3, day loops 215.3 s, peak 301 MB, started 2026-11-26T16:11:34Z, largest difference of naive_mae to the naive rows 0.00e+00
mstl_182 Q validation: zones 7, mean relative MAE 0.6831, lowest 0.6528 in FR, day loops 10603.2 s, peak 219 MB, started 2026-11-25T10:36:30Z, largest difference of naive_mae to the naive rows 0.00e+00
naive Q validation: zones 7, mean relative MAE 1.0000, lowest 1.0000 in DE_LU, day loops 1.0 s, peak 156 MB, started 2026-11-24T14:52:26Z, largest difference of naive_mae to the naive rows 0.00e+00
```

Run 4 per zone:

```
DE_LU  Q  days 60  mtus 5760  empty 0  MAE 15.06  RMSE 33.05  relative MAE 0.4264  151.90 s  peak 1173 MB
FR     Q  days 60  mtus 5760  empty 0  MAE 16.22  RMSE 24.71  relative MAE 0.4656  150.17 s  peak 1178 MB
ES     Q  days 60  mtus 5760  empty 0  MAE 11.63  RMSE 17.31  relative MAE 0.4741  152.11 s  peak 1180 MB
SE_1   Q  days 60  mtus 5760  empty 0  MAE 11.26  RMSE 20.81  relative MAE 0.5987  150.10 s  peak 1181 MB
SE_2   Q  days 60  mtus 5760  empty 0  MAE 10.95  RMSE 19.08  relative MAE 0.5388  149.84 s  peak 1182 MB
SE_3   Q  days 60  mtus 5760  empty 0  MAE 14.76  RMSE 22.14  relative MAE 0.4861  151.29 s  peak 1186 MB
SE_4   Q  days 60  mtus 5760  empty 0  MAE 20.79  RMSE 34.62  relative MAE 0.4484  149.49 s  peak 1186 MB
```

- The mean on Q is 0.4912, against 0.4746 on H. The Q value is higher than the H value in FR, SE_2, SE_3 and SE_4, and lower in DE_LU, ES and SE_1 (entry 127). The cause was not measured.
- On Q the mean of the winner is 0.0925 below that of `chronos2_84` and 0.0870 below that of `lgbm_load_826_slow`. The winner is lower than both in all seven zones. Its smallest gap is to `lgbm_load_826_slow` in SE_3, 0.0179 (entry 127).
- No bootstrap was run on experiment Q, so these gaps have no interval.
- The setting was chosen on the hourly table and was not tuned on the 15-minute table.

### 8. The price-only twin

`lgbm_price_826_slow` on the validation days of H and Q, in one run (run 5). It started at 2026-12-19T10:33:27Z and took 236 seconds for both experiments. Its config entry was committed in `f4c452e`, before any run of the day (entry 128). The run ended with exit code 0 and passed its four checks in all seven zones on both experiments.

As `python -m epf.evaluation.tables --split validation --models lgbm_price_826_slow lgbm_load_826_slow lgbm_price mstl_182 naive` prints it with `--experiment H`, and without `lgbm_price` with `--experiment Q`:

```
Relative MAE, experiment H, validation days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.4909 | 0.5548 | 0.5707 | 0.6235 | 0.5122 | 0.4890 | 0.4797 | 0.5316 |
| lgbm_price_826_slow | 0.7346 | 0.5989 | 0.6592 | 0.6517 | 0.6098 | 0.6336 | 0.5899 | 0.6397 |
| lgbm_price | 0.7064 | 0.6547 | 0.7248 | 0.6277 | 0.5887 | 0.6617 | 0.6340 | 0.6569 |
| mstl_182 | 0.7106 | 0.6521 | 0.7165 | 0.7317 | 0.6666 | 0.6596 | 0.6837 | 0.6887 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, experiment Q, validation days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| lgbm_load_826_slow | 0.5304 | 0.5784 | 0.6227 | 0.6911 | 0.6059 | 0.5040 | 0.5152 | 0.5782 |
| mstl_182 | 0.6611 | 0.6528 | 0.7160 | 0.7267 | 0.6682 | 0.6617 | 0.6955 | 0.6831 |
| lgbm_price_826_slow | 0.7754 | 0.6070 | 0.7364 | 0.7027 | 0.6751 | 0.6520 | 0.6353 | 0.6834 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
```

The twin, as the row script of section 5 printed it:

```
lgbm_price_826_slow H validation: zones 7, mean relative MAE 0.6397, lowest 0.5899 in SE_4, day loops 149.6 s, peak 300 MB, started 2026-12-19T10:33:29Z, largest difference of naive_mae to the naive rows 0.00e+00
lgbm_price_826_slow Q validation: zones 7, mean relative MAE 0.6834, lowest 0.6070 in FR, day loops 80.6 s, peak 306 MB, started 2026-12-19T10:33:29Z, largest difference of naive_mae to the naive rows 0.00e+00
```

Blocks 1 to 5 of `python -m epf.evaluation.firmness --winner lgbm_load_826_slow --models lgbm_load_826_slow lgbm_price_826_slow lgbm_price mstl_182 --without SE_2`:

```
Experiment H, validation days 2026-06-23 to 2026-08-21, zones ['DE_LU', 'FR', 'ES', 'SE_1', 'SE_2', 'SE_3', 'SE_4']

1. Recompute from the forecast files, without the harness metrics
   28 model and zone pairs. Largest relative difference of MAE and relative MAE to the saved rows: 0.0e+00
   forecasts outside the validation days or not 1440 per zone: 0. Actual prices that differ from the processed table: 0. Empty forecasts: 0
   (these three counts are over the files of the given models and of naive)
   mean of the daily MAE values, weighted by their market time units, against the pooled MAE, largest relative difference: 3.6e-16. Days per model and zone: [60]
   largest difference of one daily MAE in the daily file to the forecast files: 0.0e+00 EUR/MWh

2. Mean relative MAE over the 7 zones, by half of the days
                     first 30 days  last 30 days  all 60 days
lgbm_load_826_slow          0.5375        0.5365       0.5316
lgbm_price_826_slow         0.6508        0.6419       0.6397
lgbm_price                  0.6824        0.6422       0.6569
mstl_182                    0.7135        0.6694       0.6887

3. How often is each model the best of the 4 in a zone, and its median and mean over the zones
                     zones won  median over zones   mean
lgbm_load_826_slow           7             0.5122 0.5316
lgbm_price_826_slow          0             0.6336 0.6397
lgbm_price                   0             0.6547 0.6569
mstl_182                     0             0.6837 0.6887
   best model per zone: {'DE_LU': 'lgbm_load_826_slow', 'FR': 'lgbm_load_826_slow', 'ES': 'lgbm_load_826_slow', 'SE_1': 'lgbm_load_826_slow', 'SE_2': 'lgbm_load_826_slow', 'SE_3': 'lgbm_load_826_slow', 'SE_4': 'lgbm_load_826_slow'}

4. Bootstrap over the 60 days (2000 resamples of whole days, seed 42):
   difference in mean relative MAE over the 7 zones, other model minus lgbm_load_826_slow
   lgbm_price_826_slow  mean +0.1087   95% interval +0.0799 to +0.1404   share of resamples where lgbm_load_826_slow is better: 100.0%
   lgbm_price           mean +0.1260   95% interval +0.0887 to +0.1702   share of resamples where lgbm_load_826_slow is better: 100.0%
   mstl_182             mean +0.1588   95% interval +0.1167 to +0.2062   share of resamples where lgbm_load_826_slow is better: 100.0%

5. Mean relative MAE over the 6 zones without SE_2
lgbm_load_826_slow    0.5348
lgbm_price_826_slow   0.6446
lgbm_price            0.6682
mstl_182              0.6924
```

Blocks 1 to 5 of `python -m epf.evaluation.firmness --experiment Q --winner lgbm_load_826_slow --models lgbm_load_826_slow lgbm_price_826_slow mstl_182 --without SE_2`:

```
Experiment Q, validation days 2026-06-23 to 2026-08-21, zones ['DE_LU', 'FR', 'ES', 'SE_1', 'SE_2', 'SE_3', 'SE_4']

1. Recompute from the forecast files, without the harness metrics
   21 model and zone pairs. Largest relative difference of MAE and relative MAE to the saved rows: 0.0e+00
   forecasts outside the validation days or not 5760 per zone: 0. Actual prices that differ from the processed table: 0. Empty forecasts: 0
   (these three counts are over the files of the given models and of naive)
   mean of the daily MAE values, weighted by their market time units, against the pooled MAE, largest relative difference: 2.6e-16. Days per model and zone: [60]
   largest difference of one daily MAE in the daily file to the forecast files: 0.0e+00 EUR/MWh

2. Mean relative MAE over the 7 zones, by half of the days
                     first 30 days  last 30 days  all 60 days
lgbm_load_826_slow          0.5834        0.5795       0.5782
mstl_182                    0.7041        0.6701       0.6831
lgbm_price_826_slow         0.6958        0.6812       0.6834

3. How often is each model the best of the 3 in a zone, and its median and mean over the zones
                     zones won  median over zones   mean
lgbm_load_826_slow           7             0.5784 0.5782
mstl_182                     0             0.6682 0.6831
lgbm_price_826_slow          0             0.6751 0.6834
   best model per zone: {'DE_LU': 'lgbm_load_826_slow', 'FR': 'lgbm_load_826_slow', 'ES': 'lgbm_load_826_slow', 'SE_1': 'lgbm_load_826_slow', 'SE_2': 'lgbm_load_826_slow', 'SE_3': 'lgbm_load_826_slow', 'SE_4': 'lgbm_load_826_slow'}

4. Bootstrap over the 60 days (2000 resamples of whole days, seed 42):
   difference in mean relative MAE over the 7 zones, other model minus lgbm_load_826_slow
   mstl_182             mean +0.1063   95% interval +0.0663 to +0.1516   share of resamples where lgbm_load_826_slow is better: 100.0%
   lgbm_price_826_slow  mean +0.1059   95% interval +0.0766 to +0.1379   share of resamples where lgbm_load_826_slow is better: 100.0%

5. Mean relative MAE over the 6 zones without SE_2
lgbm_load_826_slow    0.5736
lgbm_price_826_slow   0.6848
mstl_182              0.6856
```

What it shows (entry 128):

- On H the twin is +0.1087 (95% interval +0.0799 to +0.1404) against `lgbm_load_826_slow`. On Q it is +0.1059 (+0.0766 to +0.1379). So on these days the load, wind and solar forecast and actual load at D-2 together lower the error of LightGBM on both experiments. This pair is the RQ2 answer for LightGBM on the validation days.
- `lgbm_load_826_slow` is the best of the models given in all seven zones on both experiments. The twin is behind it in both halves of the days.
- The pair does not split the gain between the day-ahead forecasts and actual load. Entry 88 found no difference from actual load beside the forecasts on experiment H, in another setting: all history, 100 trees and the default learning rate. Whether the same split holds on this window, or on experiment Q, was not measured.
- The bootstrap compares each model with `lgbm_load_826_slow` only. So the twin against `lgbm_price` and against `mstl_182` has no interval. On Q the twin and `mstl_182` lie 0.0003 apart, 0.6834 against 0.6831. `lgbm_price` differs from the twin in its window, its trees and its learning rate, so that pair says nothing about the inputs.

### 9. Test runs

Each of the two settings was scored on the 90 test days, 2026-08-22 to 2026-11-19, once, for experiments H and Q. The owner approved both runs in entry 120 (D9 and D10). The test days were opened to them by `backtest.new_test_models`, in commit `353d619` at 2026-12-19T12:51:14Z (entry 132).

- Run 9, `chronos2_fcst_84`, started at 12:55:38Z and took 1847 seconds. Its rows were committed in `02d2cff` at 13:30:54Z.
- Run 10, `lgbm_price_826_slow`, started at 13:31:26Z and took 516 seconds. Its rows were committed in `e029836`.
- Each run ended with exit code 0 and passed its 56 checks, 4 for each of the seven zones on each experiment.
- The test days hold the 25-hour day 2026-10-25, so one forecast has 25 hours or 100 quarter-hours.
- The two covariate candidates that lost have no test row.

As `python -m epf.evaluation.tables --split test --models chronos2_fcst_84 lgbm_price_826_slow lgbm_load_826_slow chronos2_84 timesfm25_84 mstl_182 naive` prints it with `--experiment H` and with `--experiment Q`:

```
Relative MAE, experiment H, test days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.2853 | 0.3787 | 0.4078 | 0.4367 | 0.4094 | 0.4292 | 0.3800 | 0.3896 |
| lgbm_load_826_slow | 0.4048 | 0.4854 | 0.5155 | 0.4752 | 0.4296 | 0.5061 | 0.4846 | 0.4716 |
| chronos2_84 | 0.4568 | 0.4773 | 0.5446 | 0.5426 | 0.5496 | 0.5242 | 0.4608 | 0.5080 |
| timesfm25_84 | 0.4807 | 0.5127 | 0.6070 | 0.5548 | 0.5563 | 0.5679 | 0.4936 | 0.5390 |
| mstl_182 | 0.4831 | 0.5151 | 0.6137 | 0.6439 | 0.6486 | 0.5499 | 0.5116 | 0.5666 |
| lgbm_price_826_slow | 0.6541 | 0.5883 | 0.6625 | 0.5784 | 0.6133 | 0.6287 | 0.5797 | 0.6150 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, experiment Q, test days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.2862 | 0.3836 | 0.4308 | 0.5097 | 0.4830 | 0.4703 | 0.4104 | 0.4248 |
| lgbm_load_826_slow | 0.4028 | 0.4789 | 0.5245 | 0.4936 | 0.4440 | 0.5030 | 0.5079 | 0.4792 |
| chronos2_84 | 0.4718 | 0.4914 | 0.5889 | 0.5945 | 0.5946 | 0.5344 | 0.4920 | 0.5382 |
| timesfm25_84 | 0.4915 | 0.5232 | 0.6433 | 0.5840 | 0.6008 | 0.5855 | 0.5236 | 0.5646 |
| mstl_182 | 0.4901 | 0.5182 | 0.6181 | 0.6496 | 0.6466 | 0.5512 | 0.5101 | 0.5691 |
| lgbm_price_826_slow | 0.6611 | 0.5837 | 0.6598 | 0.5702 | 0.6381 | 0.6036 | 0.5904 | 0.6153 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
```

Run 9, `chronos2_fcst_84`, per zone as printed:

```
DE_LU  H  days 90  mtus 2161  empty 0  MAE 19.66  RMSE 31.08  relative MAE 0.2853  50.06 s  peak 1056 MB
FR     H  days 90  mtus 2161  empty 0  MAE 24.00  RMSE 34.17  relative MAE 0.3787  44.28 s  peak 1056 MB
ES     H  days 90  mtus 2161  empty 0  MAE 18.75  RMSE 26.84  relative MAE 0.4078  44.54 s  peak 1061 MB
SE_1   H  days 90  mtus 2161  empty 0  MAE 13.65  RMSE 23.14  relative MAE 0.4367  44.75 s  peak 1065 MB
SE_2   H  days 90  mtus 2161  empty 0  MAE 14.92  RMSE 26.19  relative MAE 0.4094  44.81 s  peak 1070 MB
SE_3   H  days 90  mtus 2161  empty 0  MAE 24.85  RMSE 35.22  relative MAE 0.4292  44.69 s  peak 1073 MB
SE_4   H  days 90  mtus 2161  empty 0  MAE 30.38  RMSE 45.05  relative MAE 0.3800  45.11 s  peak 1075 MB
DE_LU  Q  days 90  mtus 8644  empty 0  MAE 19.82  RMSE 31.91  relative MAE 0.2862  215.82 s  peak 1243 MB
FR     Q  days 90  mtus 8644  empty 0  MAE 24.53  RMSE 35.78  relative MAE 0.3836  216.42 s  peak 1243 MB
ES     Q  days 90  mtus 8644  empty 0  MAE 20.00  RMSE 30.32  relative MAE 0.4308  216.81 s  peak 1243 MB
SE_1   Q  days 90  mtus 8644  empty 0  MAE 16.30  RMSE 27.63  relative MAE 0.5097  215.83 s  peak 1243 MB
SE_2   Q  days 90  mtus 8644  empty 0  MAE 17.95  RMSE 30.95  relative MAE 0.4830  216.34 s  peak 1243 MB
SE_3   Q  days 90  mtus 8644  empty 0  MAE 27.43  RMSE 39.41  relative MAE 0.4703  219.81 s  peak 1243 MB
SE_4   Q  days 90  mtus 8644  empty 0  MAE 33.11  RMSE 50.56  relative MAE 0.4104  216.62 s  peak 1243 MB
```

Run 10, `lgbm_price_826_slow`, per zone as printed:

```
DE_LU  H  days 90  mtus 2161  empty 0  MAE 45.08  RMSE 60.62  relative MAE 0.6541  46.34 s  peak 272 MB
FR     H  days 90  mtus 2161  empty 0  MAE 37.28  RMSE 50.72  relative MAE 0.5883  46.18 s  peak 281 MB
ES     H  days 90  mtus 2161  empty 0  MAE 30.45  RMSE 41.79  relative MAE 0.6625  45.64 s  peak 290 MB
SE_1   H  days 90  mtus 2161  empty 0  MAE 18.08  RMSE 29.47  relative MAE 0.5784  45.27 s  peak 291 MB
SE_2   H  days 90  mtus 2161  empty 0  MAE 22.35  RMSE 36.05  relative MAE 0.6133  44.72 s  peak 297 MB
SE_3   H  days 90  mtus 2161  empty 0  MAE 36.41  RMSE 48.34  relative MAE 0.6287  46.00 s  peak 301 MB
SE_4   H  days 90  mtus 2161  empty 0  MAE 46.35  RMSE 63.41  relative MAE 0.5797  46.68 s  peak 302 MB
DE_LU  Q  days 90  mtus 8644  empty 0  MAE 45.79  RMSE 63.24  relative MAE 0.6611  26.81 s  peak 312 MB
FR     Q  days 90  mtus 8644  empty 0  MAE 37.33  RMSE 51.31  relative MAE 0.5837  26.71 s  peak 313 MB
ES     Q  days 90  mtus 8644  empty 0  MAE 30.63  RMSE 42.43  relative MAE 0.6598  26.57 s  peak 313 MB
SE_1   Q  days 90  mtus 8644  empty 0  MAE 18.23  RMSE 28.94  relative MAE 0.5702  26.11 s  peak 313 MB
SE_2   Q  days 90  mtus 8644  empty 0  MAE 23.71  RMSE 36.48  relative MAE 0.6381  26.45 s  peak 313 MB
SE_3   Q  days 90  mtus 8644  empty 0  MAE 35.21  RMSE 47.46  relative MAE 0.6036  26.18 s  peak 313 MB
SE_4   Q  days 90  mtus 8644  empty 0  MAE 47.63  RMSE 64.62  relative MAE 0.5904  25.89 s  peak 313 MB
```

What the tables show:

- **The order.** On both experiments the order of the six models is `chronos2_fcst_84`, `lgbm_load_826_slow`, `chronos2_84`, `timesfm25_84`, `mstl_182`, `lgbm_price_826_slow`. Without the twin, the order of the five other models is the same as on the validation days (entry 133).
- **RQ2 for Chronos-2.** The mean of the winner is 0.1184 lower than that of `chronos2_84` on H and 0.1134 lower on Q. It is lower in all seven zones on both experiments. The smallest gap is 0.0808 in SE_4 on H and 0.0641 in SE_3 on Q. The largest is in DE_LU, 0.1715 on H and 0.1856 on Q (entry 133).
- **The winner against LightGBM.** The mean of the winner is 0.0820 below that of `lgbm_load_826_slow` on H and 0.0544 below on Q. On H it is lower in all seven zones. On Q it is higher in SE_1 by 0.0161 and in SE_2 by 0.0390 (entry 133).
- **RQ2 for LightGBM.** The mean of the twin is 0.1434 higher than that of `lgbm_load_826_slow` on H and 0.1361 higher on Q. It is higher in all seven zones on both experiments. The gaps run from 0.0951 in SE_4 to 0.2493 in DE_LU on H, and from 0.0766 in SE_1 to 0.2583 in DE_LU on Q (entry 134).
- **The twin against `mstl_182`.** On the test days `mstl_182` is below the twin on both experiments. The twin is below `mstl_182` in SE_1 and SE_2 only, on both experiments (entry 134).
- **The lower means.** All means are lower than on the validation days, for the reason of entries 67, 90 and 101: the naive forecast was much worse in the autumn. From the validation to the test days the MAE of the naive forecast rose in every zone on both experiments, and so did the MAE of the winner. On H, for example, the naive MAE rose from 34.98 to 68.92 EUR/MWh in DE_LU and from 18.44 to 31.25 in SE_1. The MAE of the winner rose from 15.23 to 19.66 in DE_LU and from 11.10 to 13.65 in SE_1. So the winner did not become more accurate in EUR/MWh. A read-only snippet printed these values from the newest rows of `backtest_core.csv`.
- No bootstrap was run on the test days, so none of these gaps has an interval.

**The ES look.** 7 of the 90 ES test days, 2026-11-06 to 2026-11-12, have no wind and no solar forecast. A read-only script of the day printed the relative MAE in ES inside and outside these days, pooled over the market time units of the days:

```
H outside (83 days): {'chronos2_84': 0.546, 'chronos2_fcst_84': 0.3875, 'lgbm_load_826_slow': 0.5101, 'lgbm_price_826_slow': 0.6726}
H inside (7 days): {'chronos2_84': 0.5326, 'chronos2_fcst_84': 0.5774, 'lgbm_load_826_slow': 0.5607, 'lgbm_price_826_slow': 0.5778}
Q outside (83 days): {'chronos2_84': 0.5928, 'chronos2_fcst_84': 0.4132, 'lgbm_load_826_slow': 0.5179, 'lgbm_price_826_slow': 0.6693}
Q inside (7 days): {'chronos2_84': 0.5566, 'chronos2_fcst_84': 0.5768, 'lgbm_load_826_slow': 0.5791, 'lgbm_price_826_slow': 0.581}
```

- `chronos2_fcst_84` reads the missing forecasts as empty covariates. In ES it has 0.5774 on H and 0.5768 on Q on the 7 days, against 0.3875 and 0.4132 on the other 83 days.
- `lgbm_load_826_slow` reads the same forecasts. It has 0.5607 and 0.5791 on the 7 days, against 0.5101 and 0.5179 on the other 83.
- `chronos2_84` and the twin read no forecast. On the 7 days `chronos2_84` has 0.5326 and 0.5566, and the twin 0.5778 and 0.581.
- These are 7 days of one zone. No cause was measured.

The test numbers are known from now on. They must not steer any later choice.

### 10. Checks

**The runs.** Runs 1 to 4 each printed 7 check lines with four passes: the scored days, the market time units, no empty forecast and every forecast finite. Runs 5, 9 and 10 each printed 14. `grep -c FAIL` printed 0 for every log.

**The results files.** Both files only grew. Before each run they were copied byte for byte. After each run their earlier lines equal the copy: `cmp` printed nothing. No other file under `reports/results/` changed. The lines of the two files, the header included:

| After | `backtest_core.csv` | `daily_core.csv` |
|---|---|---|
| The start of the day | 351 | 23101 |
| Run 1 | 358 | 23521 |
| Run 2 | 365 | 23941 |
| Run 3 | 372 | 24361 |
| Run 4 | 379 | 24781 |
| Run 5 | 393 | 25621 |
| Run 9 | 407 | 26881 |
| Run 10 | 421 | 28141 |

**The naive MAE.** The `naive_mae` of every new row equals the MAE of the saved naive row of the same split, experiment and zone. The largest difference is 0.00e+00 for each new model, split and experiment (the row script of sections 5, 7 and 8, and the same script on the test days).

**The forecast files.** Block 1 of the three firmness commands computed the MAE and the relative MAE again from the forecast files: 42 model and zone pairs, then 28 on H and 21 on Q for the twin. The largest relative difference to the saved rows is 0.0e+00. They found 0 forecasts outside the validation days, 0 actual prices that differ from the processed tables and 0 empty forecasts, with 60 days per model and zone.

**The commit before each run.** All times are of 2026-12-19, in UTC.

| Run | Model and split | Started | Commit before it |
|---|---|---|---|
| 1 to 3 | the three candidates, validation H | 09:32:01, 09:36:14 and 09:40:51 | `f4c452e` at 09:19:24, the candidates and the rule |
| 4 | `chronos2_fcst_84`, validation Q | 10:10:40 | `3326249` at 10:00:25, the freeze |
| 5 | `lgbm_price_826_slow`, validation H and Q | 10:33:27 | `f4c452e`, the twin in the config |
| 9 | `chronos2_fcst_84`, test H and Q | 12:55:38 | `353d619` at 12:51:14, the opening of the test days |
| 10 | `lgbm_price_826_slow`, test H and Q | 13:31:26 | `02d2cff` at 13:30:54, the rows of run 9 |

**The leakage look.** On the validation days the lowest relative MAE of a candidate in a zone is 0.4022, `chronos2_fcst_84` in SE_4. No candidate mean is below 0.42, so nothing started a search for leakage (entry 126). On the test days the lowest is 0.2853, `chronos2_fcst_84` in DE_LU on H. Its mean on H, 0.3896, is below 0.42. A read-only audit of 19 Dec then looked for a leak (entry 133). It ran no model and loaded no weights. It found:

- It built 8 inputs of the model: DE_LU on 2026-08-22, 2026-10-25 and 2026-11-19 and ES on 2026-11-09, each on H and Q. In all 8 the price context ends with the last market time unit of D-1 and holds no price of D.
- Every covariate array equals its own computation from the day-ahead columns of the processed table or from the calendar. 88 arrays were compared, 44 past and 44 future, and none differed. Actual load is no key of the winner.
- With every price, actual load and weather value of the zone replaced by noise, every covariate array stayed the same.
- A search between each covariate and the price, at shifts of up to one day either way, found no correlation above 0.999 in absolute value. At no shift did a covariate equal the price, or lie within 0.01 of it, at every unit where both values exist. These tests were on whole shifted vectors. A first version of the search printed one hit, a correlation of 0.9995 in absolute value that rested on 3 finite pairs of 24, so the search was rewritten to need at least half of the part as valid pairs (entry 133).
- In the saved test forecasts of `chronos2_fcst_84`, `lgbm_load_826_slow` and `chronos2_84`, no forecast equals its actual price, and no day has a daily MAE below 1 EUR/MWh.
- From the validation to the test days the winner fell by 0.0850 on H and by 0.0664 on Q. The four earlier models fell by 0.0471 to 0.1221 on H and by 0.0455 to 0.1140 on Q. So the fall of the winner lies inside their range.
- The weights are older than the test days: the pinned revision was last changed on 2026-06-05 (entry 93).

The owner answered "No leak found, go on" (entry 133). What the audit could not rule out stands in section 12. The lowest relative MAE of a row of the twin is 0.5702, SE_1 on Q, and no mean of the twin is below 0.42 (entry 134).

**The tests.** When the wrapper was added, `pytest tests/test_chronos2_cov.py` printed `81 passed`. A stub stands in place of the model, and one test with the real weights skips itself when the cache lacks the pinned revision. For a red run, actual load was cut at 00:00 on D in place of 00:00 on D-1 in `src/epf/evaluation/cutoff.py`. Then 18 tests failed. With the line put back they passed (entry 124). The full suite printed `1484 passed` after each test-day run (entries 133 and 134).

### 11. Run time

| Run | Model | Split and experiment | Command start to end (s) | Day loops (s) | Peak memory (MB) |
|---|---|---|---|---|---|
| 1 | `chronos2_fcst_84` | validation H | 223 | 217.2 | 1078 |
| 2 | `chronos2_load_84` | validation H | 259 | 253.6 | 1082 |
| 3 | `chronos2_all_84` | validation H | 396 | 388.8 | 1111 |
| 4 | `chronos2_fcst_84` | validation Q | 1060 | 1054.9 | 1186 |
| 5 | `lgbm_price_826_slow` | validation H and Q | 236 | 149.6 and 80.6 | 300 and 306 |
| 9 | `chronos2_fcst_84` | test H and Q | 1847 | 318.3 and 1517.7 | 1075 and 1243 |
| 10 | `lgbm_price_826_slow` | test H and Q | 516 | 320.8 and 184.7 | 302 and 313 |

- The start and the end are the first and the last line of each run log. The day loops and the peak memory come from the rows of `backtest_core.csv`.
- For scale, `chronos2_84` had day loops of 58.7 seconds on validation H and 157.6 on validation Q, and its test command took 318 seconds (entries 99 and 101). `lgbm_load_826_slow` had day loops of 436.8 and 215.3 seconds on the validation days, and its test command took 1179 seconds (entries 88, 90 and 99).
- Why the day loops of the winner took 1054.9 seconds on Q against 217.2 on H was not measured (entry 127).
- Every run ran alone. Before runs 1, 4, 5, 9 and 10 the only other Python processes were those of the editor's language server. Their share of the time was not measured.
- Everything ran on the CPU. The 70 rows of these runs in `backtest_core.csv` name the hardware `AMD64 Family 26 Model 36 Stepping 0, AuthenticAMD | 12 cores, 24 threads | 55.6 GB RAM | Windows 11`. The 350 rows written before 19 Dec name 59.6 GB RAM. Both come from `results.hardware()`. Why the total differs was not checked.

### 12. Limits

- Three settings were compared on the same 60 days of one summer, so the mean of the winner is somewhat optimistic.
- The three candidates cannot be told apart on 60 days. The rule picked `chronos2_fcst_84` (section 6).
- All three share one context of 84 days. Another context was not tried (entry 125).
- The bootstrap treats the days as independent. Errors of neighbouring days are related, so its intervals are likely too narrow.
- No bootstrap was run on experiment Q or on the test days. Those gaps have no interval.
- The solar covariate is empty in SE_1 to SE_4, and SE_4 has the most solar. An all-empty covariate still moves the forecast (section 2).
- The calendar cannot tell a holiday from a Sunday.
- The winner and `lgbm_load_826_slow` read the day-ahead wind and solar forecasts. ENTSO-E defines them as the last one submitted before 18:00 on D-1, after the 12:00 gate closure (PROJECT_CONTEXT §5). The files carry no publication time and no version history. They were downloaded on 22 and 24 Nov 2026, after the test days, and ENTSO-E can add a value days later. So a value sent after the origin cannot be told apart from the value known at the origin. The audit could not rule this out (entry 133). The RQ2 gaps of both models rest on these values.
- The audit built 8 of the 1260 inputs of H and Q (4 of the 630 zone-days), and it made no forecast again. Its search between covariates and price was linear and within one day of shift. It shows what goes into the model, not what Chronos-2 does with it (entry 133).
- The wind and solar forecasts could not be compared with any outcome, because the tables hold no actual wind or solar generation (entry 133).
- The twin pair does not split the gain between the day-ahead forecasts and actual load at D-2 (entry 128).
- On experiment Q the window of 826 days of the twin does not apply, because the 15-minute table starts on 2025-10-01 (entry 89).
- ES has no wind and no solar forecast on 7 of the 90 test days (section 9). The error of the clock-change day 2026-10-25 was not looked at alone.
- The forecast is a median (entry 95).
- A scratch probe of the design forecast the validation day 2026-06-23 before the rule was committed. It compared calendar numbers with strings on that day in DE_LU and SE_3 (entry 120). The pick of numbers rests on entry 86, not on that probe.
- SE_1 and SE_2 are near-duplicates (entry 48), so the mean counts the north of Sweden about twice.
- The run times are noisy. The runs were made on the CPU of one laptop. No GPU run was made.

### 13. How to run it again

```
.venv\Scripts\python -m epf.data.build_dataset
.venv\Scripts\python -m epf.evaluation.backtest --model chronos2_fcst_84 --split validation --experiment H
.venv\Scripts\python -m epf.evaluation.backtest --model chronos2_fcst_84 --split validation --experiment Q
.venv\Scripts\python -m epf.evaluation.backtest --model lgbm_price_826_slow --split validation
.venv\Scripts\python -m epf.evaluation.tables --experiment H --split validation --models chronos2_fcst_84 chronos2_load_84 chronos2_all_84 chronos2_84 lgbm_load_826_slow mstl_182 naive
.venv\Scripts\python -m epf.evaluation.firmness --winner chronos2_fcst_84 --models chronos2_fcst_84 chronos2_load_84 chronos2_all_84 chronos2_84 lgbm_load_826_slow mstl_182 --without SE_2
.venv\Scripts\python -m epf.evaluation.firmness --winner lgbm_load_826_slow --models lgbm_load_826_slow lgbm_price_826_slow lgbm_price mstl_182 --without SE_2
.venv\Scripts\python -m epf.evaluation.firmness --experiment Q --winner lgbm_load_826_slow --models lgbm_load_826_slow lgbm_price_826_slow mstl_182 --without SE_2
```

- `chronos2_load_84` or `chronos2_all_84` can stand in place of `chronos2_fcst_84` in the backtest command on the validation days. A run adds rows to `backtest_core.csv`.
- The weights are those of `chronos2_84`, in the Hugging Face cache of the user, outside the repo.
- Do not run `--model chronos2_fcst_84 --split test` or `--model lgbm_price_826_slow --split test` again without asking. Each test run was done once (section 9). The two covariate candidates that lost are refused there.
- The row checks, the ES look, the count of the variates and the leakage audit were made with scripts outside the repo. Their printed output is in this file and in entries 126 to 134.

## Prediction intervals

Built and scored on 19 Dec 2026 (DECISIONS entries 129 to 131 and 135). Four methods give a 50% and a 90% interval of the price for all seven zones on experiments H and Q. Two new commands serve them. `python -m epf.evaluation.zero_shot_quantiles` gives the quantiles of the Chronos-2 settings (entry 129). `python -m epf.evaluation.widening` widens the LightGBM intervals by split conformal prediction (entry 131). No model was fitted for this section. The owner picked the methods, their data and one scoring on the test days in entry 120 (D11). The other parts of these entries were proposed, and the owner approved them on 2026-12-20 (entry 137). The rows are in `reports/results/quantile_core.csv`. It held 14 rows before the day, 56 after the validation runs and 112 after the test runs. The widening of each zone is in `reports/results/widening_core.csv`, 28 rows.

Each method was scored on the test days once (section 4). For three of the four the owner had said yes before the run (entry 120, D11). The fourth, the LightGBM quantiles of run 11, was scored on the builder's reading of D11, which the owner approved after the run, on 2026-12-20 (entry 137). The LoRA timing trial of the same day stands in section 6 (entry 123). SE_1 and SE_2 are near-duplicates (DECISIONS entry 48).

### In short

- The four methods are `lgbm_load_826_slow_quantiles`, `lgbm_load_826_slow_quantiles_widened`, `chronos2_84_quantiles` and `chronos2_fcst_84_quantiles` (section 1).
- On the test days the mean coverage over the seven zones of the 50% and the 90% interval is:
  - `lgbm_load_826_slow_quantiles`: 0.3321 and 0.6794 on H, 0.3117 and 0.6639 on Q.
  - `lgbm_load_826_slow_quantiles_widened`: 0.4085 and 0.8094 on H, 0.4164 and 0.8238 on Q.
  - `chronos2_84_quantiles`: 0.4228 and 0.8275 on H, 0.4176 and 0.8378 on Q.
  - `chronos2_fcst_84_quantiles`: 0.4585 and 0.8714 on H, 0.5068 and 0.8965 on Q.
- The targets are 0.50 and 0.90. The first three methods are below both targets in the mean on both experiments. The zones of `chronos2_fcst_84_quantiles` fall on both sides of the target. DE_LU, FR and ES are below both targets on both experiments.
- The widening lifted the test coverage of LightGBM in every zone at both widths on both experiments. It lifted the pooled coverage, but not to the targets. Run 12 printed the pooled coverage before and after the widening: H 50% 0.3321 -> 0.4085, H 90% 0.6794 -> 0.8094, Q 50% 0.3117 -> 0.4164 and Q 90% 0.6639 -> 0.8238. On the validation days its coverage is in-sample and close to the target by construction (entry 131).
- On the test days `chronos2_fcst_84_quantiles` has the lowest mean pinball of the four methods in all seven zones on H and in six on Q. No gap of the mean pinball has an interval, so this does not show that one method is better.
- The LoRA timing trial measured 121.66 seconds per step on H at batch 256 and 52.69 seconds on Q at batch 32. 1000 steps of each would take 48.43 hours, against a night of 10 hours. So the trial stopped, and no fine-tune was started. D13 of `docs/M3_PLAN.md` §7 waited for the owner on 19 Dec, and the owner answered it on 2026-12-20 (entry 137).

### 1. The four methods

| Method | Point setting | Where the levels come from | Validation rows | Test rows |
|---|---|---|---|---|
| `lgbm_load_826_slow_quantiles` | `lgbm_load_826_slow` | One set of trees per level with the LightGBM objective `quantile`, sorted per market time unit (entry 91) | 2026-11-26 | run 11 |
| `lgbm_load_826_slow_quantiles_widened` | `lgbm_load_826_slow` | The levels of the row above, widened by split conformal prediction (section 2, entry 131) | run 8 | run 12 |
| `chronos2_84_quantiles` | `chronos2_84` | Five levels from one call of the Chronos-2 pipeline (entry 129) | run 6 | run 13 |
| `chronos2_fcst_84_quantiles` | `chronos2_fcst_84` | The same, with the covariates of `chronos2_fcst_84` | run 7 | run 14 |

- The levels are those of `backtest.quantile_levels`: 0.05, 0.25, 0.5, 0.75 and 0.95. The 50% interval runs from 0.25 to 0.75, and the 90% interval from 0.05 to 0.95.
- All five levels are trained levels of Chronos-2: the `config.json` of the pinned revision lists 21. So nothing is interpolated (entry 129).
- `zero_shot_quantiles` runs the day loop of the LightGBM quantile command, `quantiles.quantile_zone`. So the days, the cuts, the sort, the scores and the checks are those of the LightGBM quantile rows (entry 129).
- The median check: the 0.5 level, before the sort, must equal the saved point forecast of the same setting on the same split exactly. A failed check writes nothing for the zone group (entry 129).
- The coverage is the share of actual prices inside the interval. The width is the mean width of the interval, and the mean pinball is the mean pinball loss over the five levels, both in EUR/MWh. The crossing share is the share of market time units that sorting changed (entry 91).
- The width and the mean pinball are in EUR/MWh, so they are compared within a zone only. They have no mean over the zones.

### 2. The conformal widening

The method was picked by the owner (entry 120, D11 and the design picks). It is that of entry 131:

- The score of a market time unit is `max(low - y, y - high) / naive MAE`. Here y is the actual price, low and high are the bounds of the LightGBM interval, and the naive MAE is that of the zone on the validation days of the experiment. The score is negative inside the interval.
- Per experiment and interval the scores of the seven zones are pooled. With n scores and a miscoverage a, the rank is k = ceil((n + 1)(1 - a)), and q is the k-th smallest score. a is 0.5 for the 50% interval and 0.1 for the 90% interval. The code computes k in integers, as `((n + 1) * p + 99) // 100` with p the interval in percent. A rank above n is refused.
- A hand-worked case of `tests/test_widening.py`: the scores 3, -1, 2 and 0.5 with a = 0.5. n is 4, so k = ceil(5 × 0.5) = 3. Sorted, the scores are -1, 0.5, 2 and 3, so q = 2.
- The widening of a zone in EUR/MWh is q times its naive MAE on the validation days. The levels 0.05 and 0.95 move out by the widening of the 90% interval, and the levels 0.25 and 0.75 by that of the 50% interval. The level 0.5 stays. The rows are not sorted again.
- The validation days give q and the widening. `--split test` reads them from `widening_core.csv`, so the naive MAE of the test days is never read (entry 131).

`reports/results/widening_core.csv`, as a read-only command printed it with q to 6 decimals and the widening to 4. The widening is in EUR/MWh:

| Experiment | Interval | n | k | q | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| H | 50% | 10080 | 5041 | 0.077147 | 2.6983 | 2.6302 | 1.8729 | 1.4225 | 1.5411 | 2.3113 | 3.5272 |
| H | 90% | 10080 | 9073 | 0.302548 | 10.5819 | 10.3148 | 7.3448 | 5.5785 | 6.0436 | 9.0641 | 13.8328 |
| Q | 50% | 40320 | 20161 | 0.106006 | 3.7432 | 3.6922 | 2.6003 | 1.9940 | 2.1538 | 3.2198 | 4.9145 |
| Q | 90% | 40320 | 36289 | 0.354366 | 12.5132 | 12.3425 | 8.6926 | 6.6658 | 7.2000 | 10.7633 | 16.4287 |

The naive MAE of the validation days in EUR/MWh, the `naive_mae` column of the same file:

| Experiment | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| H | 34.9760 | 34.0931 | 24.2766 | 18.4385 | 19.9757 | 29.9594 | 45.7210 |
| Q | 35.3114 | 34.8297 | 24.5299 | 18.8104 | 20.3181 | 30.3734 | 46.3607 |

- n is 7 zones times 60 days times 24 hours on H, or times 96 quarter-hours on Q. The validation days hold no clock change (entry 131).
- These are the values that run 8 printed, and that run 12 printed again on the test days.

### 3. Validation results

60 validation days, 2026-06-23 to 2026-08-21, with 1440 hours and 5760 quarter-hours per zone. A read-only script outside the repo printed the tables below from `quantile_core.csv`, the newest row per model, split, experiment and zone. Its cells were compared with the output of the interval script of the day: 336 cells, none differ. The Mean is the mean over the seven zones. Every zone has the same number of market time units, so the Mean of a coverage row equals the pooled coverage.

Experiment H, coverage and crossing share:

| Method | Measure | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|---|
| `lgbm_load_826_slow_quantiles` | coverage 50% | 0.3569 | 0.3660 | 0.3500 | 0.4222 | 0.3569 | 0.4382 | 0.4035 | 0.3848 |
| `lgbm_load_826_slow_quantiles_widened` | coverage 50% | 0.4597 | 0.4611 | 0.4590 | 0.5500 | 0.4917 | 0.5375 | 0.5417 | 0.5001 |
| `chronos2_84_quantiles` | coverage 50% | 0.3993 | 0.4271 | 0.4576 | 0.4306 | 0.4417 | 0.4396 | 0.4611 | 0.4367 |
| `chronos2_fcst_84_quantiles` | coverage 50% | 0.4139 | 0.4104 | 0.4208 | 0.4125 | 0.4729 | 0.4903 | 0.5361 | 0.4510 |
| `lgbm_load_826_slow_quantiles` | coverage 90% | 0.7361 | 0.6840 | 0.6896 | 0.8035 | 0.7493 | 0.8069 | 0.8069 | 0.7538 |
| `lgbm_load_826_slow_quantiles_widened` | coverage 90% | 0.9167 | 0.8826 | 0.8597 | 0.9090 | 0.8924 | 0.9125 | 0.9278 | 0.9001 |
| `chronos2_84_quantiles` | coverage 90% | 0.8535 | 0.8799 | 0.8667 | 0.8493 | 0.8597 | 0.8667 | 0.8826 | 0.8655 |
| `chronos2_fcst_84_quantiles` | coverage 90% | 0.8167 | 0.8625 | 0.8611 | 0.8549 | 0.9104 | 0.9208 | 0.9292 | 0.8794 |
| `lgbm_load_826_slow_quantiles` | crossing share | 0.3132 | 0.2021 | 0.2910 | 0.0924 | 0.1896 | 0.1403 | 0.1903 | 0.2027 |
| `lgbm_load_826_slow_quantiles_widened` | crossing share | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `chronos2_84_quantiles` | crossing share | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `chronos2_fcst_84_quantiles` | crossing share | 0.0000 | 0.0000 | 0.0000 | 0.0007 | 0.0000 | 0.0000 | 0.0000 | 0.0001 |

Experiment H, width and mean pinball in EUR/MWh:

| Method | Measure | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|---|
| `lgbm_load_826_slow_quantiles` | width 50% | 21.2105 | 23.1597 | 17.8320 | 11.7992 | 10.9625 | 19.7288 | 28.7124 |
| `lgbm_load_826_slow_quantiles_widened` | width 50% | 26.6071 | 28.4201 | 21.5777 | 14.6442 | 14.0446 | 24.3514 | 35.7669 |
| `chronos2_84_quantiles` | width 50% | 26.1797 | 23.4816 | 19.7404 | 15.2177 | 15.7057 | 23.0139 | 31.9739 |
| `chronos2_fcst_84_quantiles` | width 50% | 17.8126 | 21.4348 | 16.5432 | 14.8027 | 14.4787 | 22.3112 | 31.1079 |
| `lgbm_load_826_slow_quantiles` | width 90% | 66.1119 | 68.8599 | 59.7484 | 30.0842 | 27.2150 | 53.9014 | 83.7210 |
| `lgbm_load_826_slow_quantiles_widened` | width 90% | 87.2757 | 89.4895 | 74.4381 | 41.2413 | 39.3022 | 72.0297 | 111.3865 |
| `chronos2_84_quantiles` | width 90% | 76.5044 | 67.5911 | 53.4257 | 39.1482 | 40.5101 | 59.6236 | 86.6839 |
| `chronos2_fcst_84_quantiles` | width 90% | 49.6094 | 58.3287 | 42.7633 | 40.4523 | 39.0732 | 59.9563 | 88.0865 |
| `lgbm_load_826_slow_quantiles` | mean pinball | 5.9865 | 6.5406 | 4.8508 | 3.7212 | 3.7210 | 4.9996 | 7.1718 |
| `lgbm_load_826_slow_quantiles_widened` | mean pinball | 5.8157 | 6.2770 | 4.6489 | 3.6898 | 3.6390 | 4.9497 | 7.0877 |
| `chronos2_84_quantiles` | mean pinball | 6.6543 | 5.5089 | 4.2477 | 3.7402 | 3.7768 | 5.0220 | 7.2991 |
| `chronos2_fcst_84_quantiles` | mean pinball | 5.0379 | 5.0114 | 3.6520 | 3.6454 | 2.9075 | 4.4469 | 6.1509 |

Experiment Q, coverage and crossing share:

| Method | Measure | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|---|
| `lgbm_load_826_slow_quantiles` | coverage 50% | 0.3387 | 0.3234 | 0.3061 | 0.3533 | 0.3241 | 0.3828 | 0.3566 | 0.3407 |
| `lgbm_load_826_slow_quantiles_widened` | coverage 50% | 0.5043 | 0.4778 | 0.4286 | 0.5297 | 0.5021 | 0.5286 | 0.5290 | 0.5000 |
| `chronos2_84_quantiles` | coverage 50% | 0.4267 | 0.4288 | 0.4344 | 0.3922 | 0.3707 | 0.3905 | 0.4179 | 0.4087 |
| `chronos2_fcst_84_quantiles` | coverage 50% | 0.4653 | 0.4821 | 0.4387 | 0.5318 | 0.5109 | 0.5427 | 0.5319 | 0.5005 |
| `lgbm_load_826_slow_quantiles` | coverage 90% | 0.7372 | 0.6845 | 0.6392 | 0.7913 | 0.7785 | 0.7599 | 0.7387 | 0.7328 |
| `lgbm_load_826_slow_quantiles_widened` | coverage 90% | 0.9302 | 0.8795 | 0.8620 | 0.9149 | 0.9151 | 0.8998 | 0.8986 | 0.9000 |
| `chronos2_84_quantiles` | coverage 90% | 0.8774 | 0.8896 | 0.8804 | 0.7845 | 0.7991 | 0.8431 | 0.8448 | 0.8456 |
| `chronos2_fcst_84_quantiles` | coverage 90% | 0.8806 | 0.9238 | 0.8583 | 0.8658 | 0.8939 | 0.9377 | 0.9288 | 0.8984 |
| `lgbm_load_826_slow_quantiles` | crossing share | 0.3913 | 0.2931 | 0.3648 | 0.1875 | 0.2514 | 0.3200 | 0.3111 | 0.3027 |
| `lgbm_load_826_slow_quantiles_widened` | crossing share | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `chronos2_84_quantiles` | crossing share | 0.0000 | 0.0003 | 0.0002 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0001 |
| `chronos2_fcst_84_quantiles` | crossing share | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |

Experiment Q, width and mean pinball in EUR/MWh:

| Method | Measure | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|---|
| `lgbm_load_826_slow_quantiles` | width 50% | 19.3398 | 21.1650 | 17.3414 | 12.7806 | 12.9956 | 17.2595 | 25.5676 |
| `lgbm_load_826_slow_quantiles_widened` | width 50% | 26.8262 | 28.5493 | 22.5420 | 16.7686 | 17.3033 | 23.6990 | 35.3966 |
| `chronos2_84_quantiles` | width 50% | 30.1334 | 26.0407 | 23.1734 | 15.1990 | 15.5979 | 23.3222 | 33.1627 |
| `chronos2_fcst_84_quantiles` | width 50% | 21.8301 | 26.2945 | 19.3754 | 17.2833 | 17.5959 | 28.6099 | 38.9978 |
| `lgbm_load_826_slow_quantiles` | width 90% | 64.8177 | 66.9609 | 60.6677 | 35.7621 | 37.2193 | 52.6235 | 76.5053 |
| `lgbm_load_826_slow_quantiles_widened` | width 90% | 89.8440 | 91.6459 | 78.0528 | 49.0936 | 51.6194 | 74.1501 | 109.3626 |
| `chronos2_84_quantiles` | width 90% | 87.5315 | 77.9184 | 62.6091 | 39.4578 | 40.5294 | 64.0203 | 95.3174 |
| `chronos2_fcst_84_quantiles` | width 90% | 61.3250 | 78.6719 | 52.9585 | 47.1523 | 47.6034 | 81.8619 | 119.9886 |
| `lgbm_load_826_slow_quantiles` | mean pinball | 6.3174 | 6.9902 | 5.4789 | 4.2227 | 4.1038 | 5.1431 | 8.0063 |
| `lgbm_load_826_slow_quantiles_widened` | mean pinball | 6.1567 | 6.6670 | 5.1790 | 4.1720 | 4.0255 | 5.0028 | 7.7676 |
| `chronos2_84_quantiles` | mean pinball | 6.9357 | 5.8667 | 4.5252 | 4.1495 | 4.3314 | 5.4833 | 7.9701 |
| `chronos2_fcst_84_quantiles` | mean pinball | 4.9404 | 5.2044 | 3.7264 | 3.9232 | 3.6163 | 4.8877 | 7.0993 |

What the tables show:

- **LightGBM.** Both intervals are below the target in all seven zones on both experiments, as entry 91 says.
- **The widened intervals.** The Mean is 0.5001 and 0.9001 on H, and 0.5000 and 0.9000 on Q. This coverage is in-sample: q was chosen on these very days, so it is close to the target by construction (entry 131). It does not show how the widening does on other days. FR and ES are below both targets on both experiments, ES down to 0.4286 at 50% on Q. SE_1 is above both targets on both experiments, up to 0.5500 at 50% on H.
- **`chronos2_84_quantiles`.** Both intervals are below the target in all seven zones on both experiments (entry 130).
- **`chronos2_fcst_84_quantiles`.** The zones fall on both sides of the target. DE_LU and ES are below both targets on both experiments. SE_3 and SE_4 are above 0.90 on both experiments (entry 130).
- **The width within a zone.** The widened intervals are wider than those of LightGBM in every zone on both experiments (entry 135).
- **The mean pinball within a zone.** `chronos2_fcst_84_quantiles` has the lowest mean pinball of the four methods in all seven zones on both experiments (entry 135). Two caveats hold. `chronos2_fcst_84` was picked on its point forecasts of these same days, so its rows here are not independent of that pick (entry 130, Limits). The widened rows rest on a q chosen on these days (entry 131). No gap of the mean pinball has an interval, so the tables do not show that one method is better.
- **The crossing share.** It is 0.2027 on H and 0.3027 on Q for LightGBM in the mean, because each level is fitted on its own (entry 91). The levels of Chronos-2 come from one pipeline call, and their crossing share is at most 0.0007. Why they so rarely cross was not checked (entry 130). The widened rows have 0.0000 in every zone.

### 4. Test results

90 test days, 2026-08-22 to 2026-11-19, with 2161 hours and 8644 quarter-hours per zone. Runs 11 to 14 were made once each, in this order (entry 135). Each started after the rows of the run before were committed. All four started after the widening commit `38e8f9f` at 2026-12-19T12:34:14Z and the opening commit `353d619` at 12:51:14Z.

| Run | Command | Start (UTC) | Rows committed |
|---|---|---|---|
| 11 | `python -m epf.evaluation.quantiles --split test` | 2026-12-19T14:32:39Z | `917a987` at 14:52:06Z |
| 12 | `python -m epf.evaluation.widening --split test` | 2026-12-19T14:52:41Z | `5cc1379` at 14:55:54Z |
| 13 | `python -m epf.evaluation.zero_shot_quantiles --model chronos2_84 --split test` | 2026-12-19T14:56:24Z | `77a261a` at 15:04:06Z |
| 14 | `python -m epf.evaluation.zero_shot_quantiles --model chronos2_fcst_84 --split test` | 2026-12-19T15:04:37Z | `799c634` at 15:38:50Z |

The owner approved one scoring of the Chronos-2 quantiles and the widened LightGBM intervals on the test days (entry 120, D11). Run 11 scored the LightGBM quantile forecasts of the test days, which the widened intervals are built from. The words of D11 do not name run 11. Entry 135 records it as the builder's reading of D11. The owner approved that reading on 2026-12-20, after the run (entry 137).

The tables come from the same read-only script as in section 3. Its cells were compared with the output of the interval script of the day: 336 cells, none differ.

Experiment H, coverage and crossing share:

| Method | Measure | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|---|
| `lgbm_load_826_slow_quantiles` | coverage 50% | 0.3124 | 0.2999 | 0.2809 | 0.3901 | 0.3822 | 0.3211 | 0.3378 | 0.3321 |
| `lgbm_load_826_slow_quantiles_widened` | coverage 50% | 0.3785 | 0.3591 | 0.3596 | 0.4729 | 0.4882 | 0.3892 | 0.4123 | 0.4085 |
| `chronos2_84_quantiles` | coverage 50% | 0.3808 | 0.3975 | 0.4165 | 0.4739 | 0.4516 | 0.4206 | 0.4188 | 0.4228 |
| `chronos2_fcst_84_quantiles` | coverage 50% | 0.3896 | 0.4044 | 0.3915 | 0.5359 | 0.5410 | 0.4688 | 0.4780 | 0.4585 |
| `lgbm_load_826_slow_quantiles` | coverage 90% | 0.6835 | 0.6312 | 0.6145 | 0.7335 | 0.7228 | 0.6640 | 0.7062 | 0.6794 |
| `lgbm_load_826_slow_quantiles_widened` | coverage 90% | 0.8038 | 0.7742 | 0.7663 | 0.8626 | 0.8431 | 0.7922 | 0.8237 | 0.8094 |
| `chronos2_84_quantiles` | coverage 90% | 0.7996 | 0.7922 | 0.8394 | 0.8441 | 0.8561 | 0.8311 | 0.8297 | 0.8275 |
| `chronos2_fcst_84_quantiles` | coverage 90% | 0.8070 | 0.8130 | 0.8214 | 0.9102 | 0.9283 | 0.9102 | 0.9098 | 0.8714 |
| `lgbm_load_826_slow_quantiles` | crossing share | 0.3225 | 0.2397 | 0.3026 | 0.1282 | 0.1328 | 0.1249 | 0.1698 | 0.2029 |
| `lgbm_load_826_slow_quantiles_widened` | crossing share | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `chronos2_84_quantiles` | crossing share | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `chronos2_fcst_84_quantiles` | crossing share | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |

Experiment H, width and mean pinball in EUR/MWh:

| Method | Measure | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|---|
| `lgbm_load_826_slow_quantiles` | width 50% | 31.2620 | 33.8030 | 24.1236 | 15.0546 | 15.8520 | 32.9490 | 46.0097 |
| `lgbm_load_826_slow_quantiles_widened` | width 50% | 36.6586 | 39.0634 | 27.8694 | 17.8996 | 18.9341 | 37.5716 | 53.0642 |
| `chronos2_84_quantiles` | width 50% | 39.1122 | 35.3696 | 32.3586 | 22.5688 | 26.7568 | 42.0666 | 49.3624 |
| `chronos2_fcst_84_quantiles` | width 50% | 23.9539 | 30.3757 | 24.4995 | 23.5658 | 25.8525 | 38.1673 | 48.0008 |
| `lgbm_load_826_slow_quantiles` | width 90% | 100.2603 | 96.1465 | 80.8763 | 40.3345 | 41.0528 | 79.0151 | 129.3233 |
| `lgbm_load_826_slow_quantiles_widened` | width 90% | 121.4241 | 116.7761 | 95.5660 | 51.4916 | 53.1399 | 97.1434 | 156.9888 |
| `chronos2_84_quantiles` | width 90% | 106.2734 | 100.3062 | 87.7208 | 63.0885 | 75.1406 | 105.5700 | 133.2121 |
| `chronos2_fcst_84_quantiles` | width 90% | 65.0162 | 81.6722 | 63.6357 | 68.3379 | 73.0921 | 100.3658 | 133.9847 |
| `lgbm_load_826_slow_quantiles` | mean pinball | 10.0638 | 11.2127 | 8.8046 | 5.4315 | 5.8949 | 10.6844 | 13.9668 |
| `lgbm_load_826_slow_quantiles_widened` | mean pinball | 9.6572 | 10.7310 | 8.4417 | 5.3152 | 5.7421 | 10.3242 | 13.5423 |
| `chronos2_84_quantiles` | mean pinball | 10.2486 | 10.1458 | 8.1459 | 5.6660 | 6.6027 | 9.5672 | 12.0044 |
| `chronos2_fcst_84_quantiles` | mean pinball | 6.4007 | 7.8802 | 5.9781 | 4.4934 | 4.8649 | 7.7412 | 9.7808 |

Experiment Q, coverage and crossing share:

| Method | Measure | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|---|
| `lgbm_load_826_slow_quantiles` | coverage 50% | 0.2884 | 0.2668 | 0.2478 | 0.3686 | 0.3800 | 0.2997 | 0.3303 | 0.3117 |
| `lgbm_load_826_slow_quantiles_widened` | coverage 50% | 0.3823 | 0.3523 | 0.3473 | 0.5064 | 0.5139 | 0.3885 | 0.4242 | 0.4164 |
| `chronos2_84_quantiles` | coverage 50% | 0.4109 | 0.4004 | 0.4017 | 0.4239 | 0.4129 | 0.4459 | 0.4278 | 0.4176 |
| `chronos2_fcst_84_quantiles` | coverage 50% | 0.4624 | 0.4818 | 0.4275 | 0.5094 | 0.5606 | 0.5448 | 0.5612 | 0.5068 |
| `lgbm_load_826_slow_quantiles` | coverage 90% | 0.6763 | 0.6296 | 0.5833 | 0.7288 | 0.7197 | 0.6370 | 0.6724 | 0.6639 |
| `lgbm_load_826_slow_quantiles_widened` | coverage 90% | 0.8329 | 0.7945 | 0.7674 | 0.8726 | 0.8651 | 0.8047 | 0.8294 | 0.8238 |
| `chronos2_84_quantiles` | coverage 90% | 0.8169 | 0.8407 | 0.8471 | 0.8294 | 0.8349 | 0.8515 | 0.8441 | 0.8378 |
| `chronos2_fcst_84_quantiles` | coverage 90% | 0.8622 | 0.8876 | 0.8598 | 0.8992 | 0.9169 | 0.9168 | 0.9332 | 0.8965 |
| `lgbm_load_826_slow_quantiles` | crossing share | 0.3323 | 0.2776 | 0.3834 | 0.2099 | 0.1963 | 0.2328 | 0.2406 | 0.2676 |
| `lgbm_load_826_slow_quantiles_widened` | crossing share | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `chronos2_84_quantiles` | crossing share | 0.0000 | 0.0000 | 0.0003 | 0.0000 | 0.0000 | 0.0002 | 0.0000 | 0.0001 |
| `chronos2_fcst_84_quantiles` | crossing share | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0005 | 0.0001 |

Experiment Q, width and mean pinball in EUR/MWh:

| Method | Measure | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|---|
| `lgbm_load_826_slow_quantiles` | width 50% | 27.3420 | 30.8250 | 21.9422 | 15.8951 | 16.4001 | 29.5975 | 43.2437 |
| `lgbm_load_826_slow_quantiles_widened` | width 50% | 34.8284 | 38.2093 | 27.1428 | 19.8831 | 20.7077 | 36.0370 | 53.0727 |
| `chronos2_84_quantiles` | width 50% | 43.9636 | 41.2743 | 37.5861 | 23.4444 | 27.3097 | 46.4759 | 55.7229 |
| `chronos2_fcst_84_quantiles` | width 50% | 30.2216 | 39.0473 | 29.8921 | 27.9869 | 31.3863 | 49.4906 | 61.9030 |
| `lgbm_load_826_slow_quantiles` | width 90% | 93.4427 | 88.0122 | 67.8567 | 41.8054 | 42.3262 | 75.2631 | 119.4075 |
| `lgbm_load_826_slow_quantiles_widened` | width 90% | 118.4690 | 112.6972 | 85.2419 | 55.1370 | 56.7263 | 96.7897 | 152.2649 |
| `chronos2_84_quantiles` | width 90% | 121.6206 | 119.0965 | 103.8053 | 66.2450 | 76.4847 | 119.0290 | 151.0247 |
| `chronos2_fcst_84_quantiles` | width 90% | 84.5848 | 112.4333 | 81.1365 | 79.6993 | 88.1430 | 134.4096 | 179.8767 |
| `lgbm_load_826_slow_quantiles` | mean pinball | 9.8453 | 11.1141 | 8.9928 | 5.4627 | 5.9400 | 10.4969 | 14.0778 |
| `lgbm_load_826_slow_quantiles_widened` | mean pinball | 9.3805 | 10.5199 | 8.5260 | 5.3402 | 5.7975 | 10.0430 | 13.5326 |
| `chronos2_84_quantiles` | mean pinball | 10.6327 | 10.2033 | 8.8959 | 6.2315 | 7.2513 | 9.9327 | 12.7265 |
| `chronos2_fcst_84_quantiles` | mean pinball | 6.5213 | 7.9448 | 6.3451 | 5.3362 | 5.8846 | 8.7838 | 10.8201 |

What the tables show (entry 135):

- **LightGBM.** Both intervals are below the target in all seven zones on both experiments. ES is furthest below the target in all four cases: 0.2809 and 0.6145 on H, 0.2478 and 0.5833 on Q.
- **The widened intervals.** The 90% interval is below the target in all seven zones on both experiments. The 50% interval is below the target in all seven zones on H. On Q it is below the target in five zones and above it in SE_1 (0.5064) and SE_2 (0.5139). The widening lifted the coverage in every zone at both widths on both experiments. It lifted the pooled coverage, but not to the targets. Run 12 printed:

```
H 50% pooled coverage 0.3321 -> 0.4085
H 90% pooled coverage 0.6794 -> 0.8094
Q 50% pooled coverage 0.3117 -> 0.4164
Q 90% pooled coverage 0.6639 -> 0.8238
```

- **`chronos2_84_quantiles`.** Both intervals are below the target in all seven zones on both experiments.
- **`chronos2_fcst_84_quantiles`.** The zones fall on both sides of the target. DE_LU, FR and ES are below both targets on both experiments. On Q the Mean of the 50% interval, 0.5068, is above the target. A Mean near the target here comes from zones below it and zones above it.
- **The cost of the widening.** The widened intervals are wider than those of LightGBM in every zone, on both splits and both experiments. In the test rows each widened width is the LightGBM width plus twice the widening of its zone in `widening_core.csv`: the largest difference is 1.87e-14 EUR/MWh. Within each zone the mean pinball of the widened intervals is lower than that of LightGBM, in all seven zones on both experiments, on both splits. The 0.5 level is not moved, and its pinball loss is the same for both methods: the largest difference is 0.00e+00. So the change of the mean pinball comes from the four other levels.
- **The covariates in the intervals.** `chronos2_fcst_84` and `chronos2_84` have the same context of 84 days. On the test days the covariate method holds a larger share of the prices in all seven zones at both widths on Q, and in six zones at both widths on H. In ES on H it holds less: 0.3915 against 0.4165 at 50%, and 0.8214 against 0.8394 at 90%. Its intervals are narrower in DE_LU, FR and ES at both widths on both experiments. A larger share is not always nearer the target. In SE_1 on H at 50% the covariate method holds 0.5359 against 0.4739, which is 0.0359 above the target against 0.0261 below it. This is the one case on the test days where its larger share lies farther from the target. Its mean pinball is lower than that of `chronos2_84` in all seven zones on both experiments.
- **The mean pinball within a zone.** `chronos2_fcst_84_quantiles` has the lowest mean pinball of the four methods in all seven zones on H and in six zones on Q. In SE_2 on Q the widened LightGBM intervals are lower: 5.7975 against 5.8846. In SE_1 on Q the two lie close: 5.3362 against 5.3402. No gap of the mean pinball has an interval, so none gives an order of the methods.
- Why the test coverage stays below the targets was not measured.

The test numbers are known from now on. They must not steer any later choice.

### 5. Checks

**The check lines.** Each run printed one check line per zone and experiment, and `grep -c FAIL` printed 0 for every log.

- Runs 6, 7, 13 and 14 printed six checks per line: the scored days, the market time units, no empty quantile, every quantile is finite, every row ascends after sorting, and "the 0.5 level equals the saved point forecast".
- Runs 8 and 12 printed the first five checks and "no empty actual price".
- Run 11 printed the first five checks.

**The median check.** It passed on all 14 lines of each of runs 6, 7, 13 and 14. So the 0.5 level, before the sort, equals the saved point forecast exactly. Run 13 compared it with the saved test forecasts of `chronos2_84` (entry 101), and run 14 with those of `chronos2_fcst_84` from run 9 (entry 133). The point files were not written again.

**The results file.** `quantile_core.csv` only grew, by 14 lines per run. Before each run it was copied byte for byte. After each run its earlier lines equal the copy: `cmp` printed nothing.

| After | Lines of `quantile_core.csv`, the header included |
|---|---|
| The start of the day | 15 |
| Run 6 | 29 |
| Run 7 | 43 |
| Run 8 | 57 |
| Run 11 | 71 |
| Run 12 | 85 |
| Run 13 | 99 |
| Run 14 | 113 |

- Run 8 also wrote `widening_core.csv`, with a header and 28 rows (entry 131).
- Before and after each of runs 11 to 14 a sha256 was taken of every file under `reports/results/`. Only `quantile_core.csv` differed.

**The widening file did not change on the test days.** Its sha256, `5d23280e4ee7fe20d36467a7468c8be1f1bf7750287a5f39ed5fb8fd49452970`, is the same before run 11 and after run 12. Run 12 printed no `Wrote` line for it.

**The naive MAE of the validation days.** Run 12 widened with the naive MAE of the validation days (entry 131). The naive MAE that it printed per zone equals the validation naive row of `backtest_core.csv` and the `naive_mae` of `widening_core.csv`, in all 14 zone-experiments. One example is 34.9760 for DE_LU on H, where the naive MAE of the test days is 68.9198. The rows of the widened intervals carry `"widening_days": "validation"` in `model_params`.

**The coverage before the widening.** The coverage before the widening that runs 8 and 12 printed equals the coverage of `lgbm_load_826_slow_quantiles` in the tables above (entries 131 and 135).

**The tests.** `tests/test_widening.py` has 24 tests on hand values and small synthetic files, without network and without a file under `data/` (entry 131). Entry 129 added 26 tests for the Chronos-2 quantiles, 20 of them in `tests/test_zero_shot_quantiles.py`. They use a stub pipeline. Among them is a test whose point file is changed by 0.001. It fails the median check and writes no file. The full suite printed `1484 passed` after each of runs 11 to 14 (entry 135).

### 6. The LoRA timing trial

`scripts/finetune_trial.py` runs LoRA fits of Chronos-2 through `Chronos2Pipeline.fit(finetune_mode="lora")` of `chronos-forecasting` 2.3.2, on the CPU (entry 123). `peft` 0.22.0 was pinned and installed for it after a scratch venv and a tiny fit (entry 122). The data are the train prices of the seven zones, one series per zone, on the hourly table for H and on the 15-minute table for Q. Each fit runs in its own process, so its peak memory is its own. The script writes no results row and scores no forecast. Its checkpoints go to `data/finetune_trial/`, which git ignores.

**The set-up.** The owner picked it on 2026-12-19 (entry 120):

- H at batch 256, with 1 warm-up step and 10 timed steps.
- Q on a ladder of batches, 32, 64, 128 and 256, with 1 warm-up step and 5 timed steps per batch. Before the next batch the peak of the last fit is doubled. Above 40 GB the ladder stops.
- The projection adds 1000 steps of H at batch 256 and 1000 steps of Q at the largest batch that ran. The night is 10 hours. Above it only the trial stops, and the numbers go to the owner. No run has a time limit.

The builder's calls, proposed in entry 123: a learning rate of 1e-5, the LoRA config of the library, the context of `chronos2_84` (2016 hours and 8064 quarter-hours), a horizon of one day (24 and 96) and 1000 steps in the projection. A step runs from the end of the step before to the end of this step.

**The result.** One run of `.venv\Scripts\python scripts/finetune_trial.py`. These lines of its output, as printed, without the progress bars, the trainer logs, the records and the peft warnings (entry 123):

```
start 2026-12-19T08:08:34Z
Hardware: AMD64 Family 26 Model 36 Stepping 0, AuthenticAMD | 12 cores, 24 threads | 55.6 GB RAM | Windows 11
H batch 256: step seconds 144.35, 122.85, 120.46, 119.85, 128.55, 116.88, 117.82, 131.77, 119.05, 121.60, 117.77
H batch 256: 121.66 s per step over 10 timed steps, peak 46762 MB, PeftModel, 1206912 of 120684576 parameters trainable
Q batch 32: step seconds 52.83, 53.10, 52.75, 52.64, 52.43, 52.55
Q batch 32: 52.69 s per step over 5 timed steps, peak 32080 MB, PeftModel, 1206912 of 120684576 parameters trainable
Q batch 32: twice its peak is 62.7 GB, above 40 GB. The ladder stops.
Projection: H at batch 256 and Q at batch 32: 1000 x (121.66 + 52.69) s / 3600 = 48.43 hours
FAIL: the projection is within the night of 10 hours
exit 0
end 2026-12-19T08:36:58Z
```

| Fit | Batch | Warm-up and timed steps | Seconds per timed step | Peak memory (MB) | Model type | Trainable parameters | Total parameters |
|---|---|---|---|---|---|---|---|
| H | 256 | 1 and 10 | 121.66 | 46762 | `PeftModel` | 1206912 | 120684576 |
| Q | 32 | 1 and 5 | 52.69 | 32080 | `PeftModel` | 1206912 | 120684576 |

- The first number of each list of step seconds is the warm-up step. The seconds per step are the mean over the timed steps.
- The Q ladder stopped after its first batch: twice 32080 MB is 62.7 GB, above 40 GB. So Q at the batches 64, 128 and 256 was not measured.
- The H fit had a peak of 46762 MB, above the 40 GB of the ladder. That rule is set for Q only, so it stopped nothing on H.
- The projection is 48.43 hours, against the night of 10 hours. The trial printed `FAIL`, a line that names the check that failed. Only the trial stops: the numbers went to the owner for D13, and no fine-tune was started.
- Both fits are `PeftModel`s, with 1206912 of 120684576 parameters trainable. So a LoRA adapter was attached, and the fit did not fall back to a full fine-tune (entry 122).
- The run took 28 minutes 24 seconds from its start to its end.
- The hardware line printed 55.6 GB RAM. The rows of `backtest_core.csv` and `quantile_core.csv` written on 19 Dec name 55.6 GB too. The rows written before 19 Dec name 59.6 GB. Both come from `results.hardware()`. Why the total differs was not checked.

### 7. Run time

| Run | Command | Split | Start (UTC) | Start to end (s) | Zone seconds, sum on H and on Q | Peak memory on H and on Q (MB) |
|---|---|---|---|---|---|---|
| 6 | `zero_shot_quantiles --model chronos2_84` | validation | 11:26:36 | 183 | 51.36 and 128.52 | 1024 and 1045 |
| 7 | `zero_shot_quantiles --model chronos2_fcst_84` | validation | 11:30:16 | 1210 | 195.27 and 1011.46 | 1066 and 1231 |
| 8 | `widening` | validation | 12:23:44 | about 2 | 0.06 and 0.05 | 211 and 218 |
| 11 | `quantiles` | test | 14:32:39 | 997 | 531.86 and 462.65 | 347 and 372 |
| 12 | `widening` | test | 14:52:41 | 2 | 0.06 and 0.05 | 206 and 223 |
| 13 | `zero_shot_quantiles --model chronos2_84` | test | 14:56:24 | 297 | 79.21 and 214.67 | 1028 and 1052 |
| 14 | `zero_shot_quantiles --model chronos2_fcst_84` | test | 15:04:37 | 1898 | 326.12 and 1568.73 | 1075 and 1228 |

- All runs are of 2026-12-19. The start and the end come from the run logs. For run 8 they come from the clock of the shell: from 12:23:44.98Z to 12:23:47.04Z (entry 131).
- The zone seconds are the sum of `wall_seconds` of the seven rows in `quantile_core.csv`, and the peak memory is the largest `peak_memory_mb` of those rows. A read-only command printed both. For the widened rows `wall_seconds` counts the own steps of a zone only. The pooled scores and q are not counted (entry 131).
- On the validation days the LightGBM quantile command of 2026-11-26 took 1109 seconds for both experiments (entry 91).
- The LoRA timing trial took 28 minutes 24 seconds, from 08:08:34Z to 08:36:58Z (section 6).
- Everything ran on the CPU. Why the run times differ was not measured. During runs 11 to 14 two processes of the editor's Python language server were running. Their share of the time was not measured (entry 135).

### 8. Limits

The interval scores, from entries 130, 131 and 135:

- The 60 validation days are one summer. The test days are in the autumn, when the naive forecast was much worse (entries 67 and 133). Whether this is why the widened coverage stays below the targets was not measured.
- The validation coverage of the widened intervals is in-sample. q was chosen on these very days and pooled over the zones, so the coverage is close to the target by construction. Only the test days check the method.
- One widening per experiment and interval serves seven zones. So a zone can be off the target while the pool is on it. On the test days the pool is below both targets as well.
- The widening of a zone is one amount in EUR/MWh for every market time unit, at every hour.
- `chronos2_fcst_84` was picked on its point forecasts of the validation days, so its validation interval rows are not independent of that pick.
- The Chronos-2 quantiles are those of the model. They were not calibrated or widened.
- No bootstrap was run on the interval scores, so no gap here has an interval, on either split.
- The width and the pinball loss are in EUR/MWh, so zones are not compared on them.
- The median check runs before the sort. So in the few market time units that sorting changed, the saved 0.5 level can differ from the point forecast. How many of them had their 0.5 level moved by the sort was not counted.
- ES has no wind and no solar forecast on 7 of the 90 test days, 2026-11-06 to 2026-11-12. LightGBM reads these forecasts, so its intervals and the widened ones do too, and so does `chronos2_fcst_84`. Their interval scores on those 7 days were not looked at alone. The error of the clock-change day 2026-10-25 was not looked at alone either.
- LightGBM and `chronos2_fcst_84` read the day-ahead wind and solar forecasts. ENTSO-E defines them as the last one submitted before 18:00 on D-1, after the 12:00 gate closure (PROJECT_CONTEXT §5). The files carry no publication time and no version history, and they were downloaded after the test days. So a value sent after the origin cannot be told apart from the value known at the origin (entry 133, Limits). The intervals of these three methods rest on these values.
- The comparison file, the significance test and the slices do not hold the interval methods (entry 132, Limits).
- SE_1 and SE_2 are near-duplicates (entry 48), so the Mean counts the north of Sweden about twice. The solar covariate of `chronos2_fcst_84` is empty in SE_1 to SE_4.

The LoRA timing trial, from entry 123:

- 10 timed steps on H and 5 per batch on Q. Each step draws random windows.
- The projection leaves out the load of the weights, the copy of the model, the set-up of the trainer and the save of the checkpoint.
- On Q the projection uses the largest batch that ran, 32, which is smaller than 256.
- Doubling the last peak is a rule of thumb, not a measurement.
- The laptop ran other programs. torch is the CPU build.
- The trial says nothing about accuracy. No fine-tune was run.

### 9. How to run it again

```
.venv\Scripts\python -m epf.evaluation.zero_shot_quantiles --model chronos2_84 --split validation
.venv\Scripts\python -m epf.evaluation.zero_shot_quantiles --model chronos2_fcst_84 --split validation
.venv\Scripts\python -m epf.evaluation.widening --split validation
.venv\Scripts\python scripts/finetune_trial.py
```

- `--experiment H` or `--experiment Q` runs one experiment of the first three commands only.
- `zero_shot_quantiles` needs the saved point forecasts of its setting on the same split, from the backtest. A missing file ends the command with one line, before any weights load.
- `widening` reads the sorted forecasts of `lgbm_load_826_slow_quantiles`, which `python -m epf.evaluation.quantiles` saves under `data/forecasts/`.
- A second validation run of either command appends a second set of 14 rows to `quantile_core.csv`. Do not run them again without asking.
- Runs 11 to 14 were made once each. Do not run `python -m epf.evaluation.quantiles --split test`, `python -m epf.evaluation.widening --split test` or `python -m epf.evaluation.zero_shot_quantiles --split test` for either setting again without asking.
- The trial writes no results row. Its checkpoints go to `data/finetune_trial/`. It took 28 minutes 24 seconds.
- The tables of sections 3 and 4, the zone seconds and the cross-checks were printed by read-only scripts outside the repo. Their printed output is in this file and in entries 130, 131 and 135.

## Chronos-2 LoRA fine-tune

Fitted, scored on the validation and the test days and brought into the comparison on 20 Dec 2026, in UTC (DECISIONS entries 137 to 146). The owner picked the one setting, the two fits, the test-day run and the eight models of the comparison in entry 137 (D13 to D16). The other parts of entries 142 to 146 were proposed, and the owner approved them on 2026-12-21 (entry 148). The setting is `chronos2_ft_84`, the family `chronos2_ft` in `src/epf/models/chronos2_ft.py` (entry 138). Its two adapters were fitted by `python -m epf.models.finetune` (entry 139). It is the Chronos-2 of `chronos2_84` with a LoRA adapter per experiment, fitted on the train prices of the seven zones. Like `chronos2_84` it reads the price history only.

The training cost is in `reports/results/finetune_core.csv`, one row per experiment. The forecast rows are in `reports/results/backtest_core.csv` and `daily_core.csv`. With the header, these two files had 421 and 28141 lines before the validation run, 435 and 28981 after it, and 449 and 30241 after the test run (`wc -l` of the two files and of the copies `backtest_core_before_val.csv`, `daily_core_before_val.csv`, `backtest_core_before_test.csv` and `daily_core_before_test.csv`).

The run logs of the day are committed in `reports/m3/runs_2026-12-20/`, copied byte for byte on 2026-12-21 UTC (DECISIONS entry 147): `fit_H.txt`, `fit_Q.txt`, `val.txt`, `test.txt`, `tables_val.txt`, `tables_test.txt`, `firmness_val.txt`, `gateE_red.txt`, `pytest_overlap.log`, the nine `cmd_*.txt` and the other logs that the README of the folder lists. Below they are named `runs/...`. The four copies of the results files named above stay in the run folder of the day, `.superpowers/sdd/2026-12-20-m3-day-3/runs/`, which is not committed. The ledger of the day is `.superpowers/sdd/plan/progress.md`, and the plan of day 3 is `.superpowers/sdd/2026-12-20-m3-day-3/plan.md`. Neither is committed. Each number below names its file. The commit times come from `git log`, in UTC.

The setting was scored on the test days once, after its validation rows were committed (section 5). SE_1 and SE_2 are near-duplicates (DECISIONS entry 48), so the seven zones are not seven independent results.

### In short

- The setting: `amazon/chronos-2` at the commit `29ec3766d36d6f73f0696f85560a422f50e8498c`, with a LoRA adapter of rank 8 and alpha 16, a learning rate of 1e-5 and 84 days of context. 200 steps on H at batch 256 and 200 steps on Q at batch 32, each fitted once on the train days of the seven zones together, with seed 42. 1206912 of 120684576 parameters are trainable (`finetune_core.csv`). One setting and no candidates. Its validation result picks nothing (entry 137, D14).
- The fits ran on the CPU of the laptop. H took 25774.38 seconds of training, 128.87 seconds per step, with a peak of 47298 MB. Q took 10342.70 seconds, 51.71 seconds per step, with a peak of 32080 MB (`finetune_core.csv`). The timing trial had measured 121.66 and 52.69 seconds per step (entry 123).
- Mean relative MAE over the seven zones: 0.5528 on validation H, 0.5796 on validation Q, 0.5046 on test H and 0.5328 on test Q. `chronos2_84` has 0.5551, 0.5837, 0.5080 and 0.5382 on the same days (`runs/tables_val.txt`, `runs/tables_test.txt`, `reports/results/comparison_core.md`).
- RQ3: the fine-tuned setting is lower than `chronos2_84` by 0.0023, 0.0041, 0.0034 and 0.0054, computed as differences of the table means. It is lower in all seven zones on validation H, test H and test Q, and in six on validation Q, where SE_4 is 0.0001 higher (sections 3 and 5).
- On validation H the bootstrap gives `chronos2_84` minus `chronos2_ft_84` as +0.0023 (95% interval -0.0005 to +0.0051). The interval holds zero. The fine-tuned setting is better in 95.4% of the resamples (`runs/firmness_val.txt`, block 4).
- The Diebold-Mariano test of the pair gives a p-value below 0.05 in no zone on validation H, in SE_2 on validation Q, in SE_3 and SE_4 on test H, and in DE_LU and SE_4 on test Q. Each of these zones favours the fine-tuned setting. The other zones are not significant (section 6).
- The test mean on H, 0.5046, is not below 0.42, so no search for leakage was needed (entry 137, D15).
- Day loops of the seven zones added up: 51.2 seconds on validation H, 139.3 on validation Q, 74.8 on test H and 207.4 on test Q, with a peak of 1516 MB. `chronos2_84` has 58.7, 157.6, 82.4 and 224.3 seconds and 1064 MB (`comparison_core.md`, "## Cost").
- Since 20 Dec 2026 `backtest.test_models` holds eight models, and the comparison, the significance test and the slices hold all eight (section 8).

### 1. The setting

The config entry, as `model_params` of `finetune_core.csv` holds it with the model section `foundation_models.chronos2`:

| Key | Value |
|---|---|
| `family` | `chronos2_ft` |
| `context_days` | 84 |
| `steps` | 200 |
| `batch_size` | 256 on H, 32 on Q |
| `learning_rate` | 1e-05 |
| `lora_rank` | 8 |
| `lora_alpha` | 16 |
| `model_id` | `amazon/chronos-2` |
| `revision` | `29ec3766d36d6f73f0696f85560a422f50e8498c` |
| `device` | `cpu` |

- The owner picked these values in entry 137, D14: one setting, no candidates, price only like `chronos2_84`, a context of 84 days, the LoRA settings of entry 123 and the library's other trainer settings. The config entry was committed in `36f4ed3` at 2026-12-20T07:43:55Z (entry 138), before the H fit started at 08:17:04Z (`runs/fit_H.txt`).
- The rows of `backtest_core.csv` also hold `"adapters": {"H": "chronos2_ft_84/H", "Q": "chronos2_ft_84/Q"}` (entry 138). A read-only snippet of 2026-12-21, which wrote no file, printed the `model_params` of the rows.
- The fit reads the train prices of the seven zones, one series per zone, to 2026-06-22. The cut is 00:00 market time on 2026-06-23. No validation price goes into the fit (entry 139).
- Each adapter was fitted once and is never fitted again. `chronos2_84` fits nothing (entry 138, Limits).
- The two adapters are committed under `data/finetuned/chronos2_ft_84/`, by the owner's decision of 2026-12-21 (entry 147): `adapter_model.safetensors`, `adapter_config.json` and `README.md` of each experiment. `.gitattributes` marks them `-text`, so a clone gets the same bytes. Their sizes and sha256, computed on 2026-12-21 UTC with Python hashlib (`runs/adapter_sha256.txt`), are pinned by `tests/test_finetuned_adapters.py`:

| Adapter | File | Bytes | sha256 |
|---|---|---|---|
| H | `adapter_model.safetensors` | 4854584 | `798da23c184c133111d1899d6d41095f4e4d3a897f1c6e026a527ff534fde175` |
| H | `adapter_config.json` | 1362 | `59f39a173f1c2997d6bc01f5a758517bea1ed01037034778842fecf2ced45f9a` |
| Q | `adapter_model.safetensors` | 4854584 | `b1d6dd5a043d7924740fd2b9c8d12926a8b01c1d0d4b195a6b0323dc070de269` |
| Q | `adapter_config.json` | 1362 | `30a6f0675b29d7ae3c7923f98ef62bb614b04b984ecab1e64d5b996ba4a053bb` |

- The loading: `load_finetuned` loads the base model at the pinned revision with the device of the config, attaches the adapter with `strict_adapter_check="error"`, merges it and wraps the result in `Chronos2Pipeline` (entry 138). `test_the_loader_merges_the_adapter_into_the_base_model_at_the_pinned_revision` in `tests/test_chronos2_ft.py` pins these calls with fakes (entry 147). The adapter config holds `"revision": null`. The file `refs/main` of the model in the local Hugging Face cache, `~/.cache/huggingface/hub/models--amazon--chronos-2/refs/main`, named `915ec4364a8c2ad819c5cbfaf17fb092943969b0` when it was read on 2026-12-21, not the pinned `29ec3766d36d6f73f0696f85560a422f50e8498c`. So the main branch of the model on the hub has moved past the pin. Whether the weights at main differ from the pinned ones was not checked. The snapshot folder of the cache holds the pinned commit only.
- The forecast is that of `chronos2_84`: the last 84 days of prices before the price cut as the context, and the 0.5 quantile as the point forecast (entry 138).
- The q and k weights of the group attention get no gradient, because the fit hands one series per group. After the smoke fit 24 of 97 target weights were unchanged, and all 24 are these q and k weights (entry 139).

### 2. The two fits

Each fit ran once, in Git Bash with `HF_HUB_OFFLINE=1 PYTHONUNBUFFERED=1`, in the background, one at a time: `.venv/Scripts/python -m epf.models.finetune --model chronos2_ft_84 --experiment H`, then the same with `--experiment Q` (the plan of day 3, Gate B). The lines of `runs/fit_H.txt` as printed, without the progress bar, the load bar and the peft warning:

```
start 2026-12-20T08:17:04Z
Start: the fit of chronos2_ft_84 on experiment H, 2026-12-20T08:17:13Z
Hardware: AMD64 Family 26 Model 36 Stepping 0, AuthenticAMD | 12 cores, 24 threads | 55.6 GB RAM | Windows 11
{'loss': '3.095', 'grad_norm': '0.6234', 'learning_rate': '5.05e-06', 'epoch': '0.5'}
{'loss': '3.038', 'grad_norm': '0.6791', 'learning_rate': '5e-08', 'epoch': '1'}
{'train_runtime': '2.577e+04', 'train_samples_per_second': '1.987', 'train_steps_per_second': '0.008', 'train_loss': '3.067', 'epoch': '1'}
Fit: 25774.38 s of training, peak 47298 MB, train loss 3.066538848876953
Wrote 1 row to C:\Repo\268490V-capstone-project\reports\results\finetune_core.csv
End: 2026-12-20T15:26:47Z
exit 0
end 2026-12-20T15:26:50Z
```

The lines of `runs/fit_Q.txt`, in the same way:

```
start 2026-12-20T15:27:01Z
Start: the fit of chronos2_ft_84 on experiment Q, 2026-12-20T15:27:11Z
Hardware: AMD64 Family 26 Model 36 Stepping 0, AuthenticAMD | 12 cores, 24 threads | 55.6 GB RAM | Windows 11
{'loss': '4.702', 'grad_norm': '2.189', 'learning_rate': '5.05e-06', 'epoch': '0.5'}
{'loss': '4.635', 'grad_norm': '3.447', 'learning_rate': '5e-08', 'epoch': '1'}
{'train_runtime': '1.034e+04', 'train_samples_per_second': '0.619', 'train_steps_per_second': '0.019', 'train_loss': '4.669', 'epoch': '1'}
Fit: 10342.70 s of training, peak 32080 MB, train loss 4.668597412109375
Wrote 1 row to C:\Repo\268490V-capstone-project\reports\results\finetune_core.csv
End: 2026-12-20T18:19:35Z
exit 0
end 2026-12-20T18:19:36Z
```

Each fit also printed a `Record:` line with the values of its row. The two rows of `finetune_core.csv`:

| Fit | Start and end of the row (UTC) | Steps | Batch | `train_seconds` | Seconds per step | Train loss | Peak memory (MB) |
|---|---|---|---|---|---|---|---|
| H | 08:17:14 to 15:26:47 | 200 | 256 | 25774.38 | 128.87 | 3.0665 | 47298 |
| Q | 15:27:12 to 18:19:34 | 200 | 32 | 10342.70 | 51.71 | 4.6686 | 32080 |

- `train_seconds` is the `perf_counter` time around `fit`, which holds the copy of the model and the save of the adapter. The seconds per step are `train_seconds` divided by the steps (entry 139). The trainer's own `train_runtime` is 2.577e+04 seconds on H and 1.034e+04 on Q. The progress bars ended at `200/200 [7:09:30<00:00, 128.85s/it]` and `200/200 [2:52:21<00:00, 51.71s/it]`.
- Both rows name the hardware line above, seed 42, 1206912 trainable and 120684576 total parameters.
- No epoch is defined for these fits. `Chronos2Dataset` is an `IterableDataset` (`chronos/chronos2/dataset.py`, line 86, `chronos-forecasting` 2.3.2), so the trainer has no length of the data and sets `steps_in_epoch` to `max_steps` times `gradient_accumulation_steps` (`transformers/trainer.py`, line 2554, `transformers` 5.24.1), and `Chronos2Pipeline.fit` sets `gradient_accumulation_steps=1`. So the logged `'epoch': '0.5'` and `'epoch': '1'` are the step divided by 200, not passes over the data. Each step draws its windows at random from the seven series (`_generate_train_batches` of the same file): 256 series per step on H and 32 on Q. These lines were read in the installed packages on 2026-12-21.
- The trainer logs the loss every 100 steps (entry 139). It fell from 3.095 at step 100 to 3.038 at step 200 on H, and from 4.702 to 4.635 on Q. The train loss is the mean that the trainer logs at the end. No validation loss was computed, because the command hands no `validation_inputs` to the fit (entry 139).
- Each log holds the peft warning of entry 122, Limits: "Could not find a config file in amazon/chronos-2 - will assume that the vocabulary was not modified."

**Against the timing trial.** The trial measured 121.66 seconds per step on H at batch 256, with a peak of 46762 MB, and 52.69 seconds per step on Q at batch 32, with a peak of 32080 MB (entry 123).

| Fit | Trial, seconds per step | Fit, seconds per step | Fit minus trial (s) | Trial peak (MB) | Fit peak (MB) |
|---|---|---|---|---|---|
| H | 121.66 | 128.87 | +7.21 | 46762 | 47298 |
| Q | 52.69 | 51.71 | -0.98 | 32080 | 32080 |

- The two differences are computed from the two named numbers of each row.
- The trial's step excludes the load of the weights, the copy of the model and the save (entry 123, Limits). The seconds per step of a fit hold the copy and the save. So the two are not measured in the same way.
- The owner put the two fits at "about 9.7 hours, plus loading and saving" (entry 137, D13). The log of H ran from 08:17:04Z to 15:26:50Z and that of Q from 15:27:01Z to 18:19:36Z. From the start of H to the end of Q is 10 hours 2 minutes 32 seconds, computed as the difference of the two times.

**The step times of the progress bars.** The bar of H showed 167.01 s/it after step 1, 163.84 after step 5 and 157.96 after step 8. It showed 127.64 after step 50, 147.36 after step 98, 150.15 after step 112, 123.82 after step 150 and 114.14 after step 199. The bar of Q showed 56.33 s/it after step 1, 56.70 after step 22, 51.65 after step 100 and 51.36 after step 200. These are the rates that the bar printed. Why some steps were slower was not measured.

**What else ran during the fits.** The owner allowed code and document work during the fits, and no other model (entry 137, D13). `runs/pytest_overlap.log` holds the start and the end of every pytest run of the day. 13 of them lie inside the H fit, from 08:17:04Z to 15:26:50Z:

| Run in the log | Start (UTC) | End (UTC) | Printed |
|---|---|---|---|
| task3-red | 08:22:52 | 08:23:02 | 2 errors in 5.63s |
| task3-red-diag | 08:23:07 | 08:23:13 | 1 failed, 23 deselected in 3.13s |
| task3-red-group | 08:24:30 | 08:24:44 | 1 error in 7.68s |
| task3-red-plots | 08:24:51 | 08:25:07 | 1 failed, 29 passed in 12.47s |
| task3-green | 08:25:48 | 08:26:19 | 151 passed in 28.17s |
| task3-full | 08:26:42 | 08:30:41 | 1586 passed, 1 skipped in 231.33s (0:03:51) |
| task3-fix-red | 08:38:25 | 08:38:45 | 13 failed, 30 passed in 15.40s |
| task3-fix-green | 08:39:17 | 08:39:41 | 159 passed in 21.50s |
| task3-fix-full | 08:39:47 | 08:43:04 | 1594 passed, 1 skipped in 189.91s (0:03:09) |
| task3-rereview | 08:45:24 | 08:45:38 | 43 passed in 10.77s |
| task3-commit | 08:46:07 | 08:49:26 | 1594 passed, 1 skipped in 193.11s (0:03:13) |
| task4-commit | 09:02:29 | 09:05:43 | 1594 passed, 1 skipped in 186.52s (0:03:06) |
| task6a-commit | 10:46:17 | 10:49:40 | 1594 passed, 1 skipped in 196.76s (0:03:16) |

- 5 of the 13 are full suites: task3-full, task3-fix-full, task3-commit, task4-commit and task6a-commit. The other 8 ran a few test files.
- The run before the H fit, task2-commit, ended at 08:09:47Z. The run after the Q fit, fits-commit, started at 18:19:53Z.
- No pytest run lies inside the Q fit, from 15:27:01Z to 18:19:36Z. The ledger rules that none ran: once the H adapter existed, the real-weights test of `tests/test_chronos2_ft.py` would load it and forecast a day, a model run that D13 rules out during a fit.
- Tasks 3, 4 and 6a of the plan, with their implementer and review subagents, ran during the H fit (ledger). The overlap log does not record them. Their share of the CPU was not measured.

**After the fits.** The ledger records that the H line of `finetune_core.csv` equals the copy made before the Q fit. The full suite printed `1595 passed in 103.86s (0:01:43)`, from 18:19:53Z to 18:21:39Z (fits-commit), and the real-weights test ran without a skip (ledger). The rows were committed in `054dc65` at 18:21:53Z.

### 3. Validation results

60 validation days, 2026-06-23 to 2026-08-21, 1440 hours or 5760 quarter-hours per zone. One run of `HF_HUB_OFFLINE=1 .venv/Scripts/python -m epf.evaluation.backtest --model chronos2_ft_84 --split validation`, for H and Q (the plan of day 3, Gate D). It started at 18:21:58Z, after `054dc65`, and ended at 18:25:15Z with exit code 0 (`runs/val.txt`). Its rows carry the run start 2026-12-20T18:21:59Z.

As `python -m epf.evaluation.tables --split validation --models chronos2_ft_84 chronos2_84 chronos2_fcst_84 lgbm_load_826_slow mstl_182 naive` printed it with `--experiment H` and with `--experiment Q` (`runs/tables_val.txt`):

```
Relative MAE, experiment H, validation days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.4353 | 0.4654 | 0.4775 | 0.6022 | 0.4688 | 0.4707 | 0.4022 | 0.4746 |
| lgbm_load_826_slow | 0.4909 | 0.5548 | 0.5707 | 0.6235 | 0.5122 | 0.4890 | 0.4797 | 0.5316 |
| chronos2_ft_84 | 0.5841 | 0.5028 | 0.5427 | 0.6209 | 0.5873 | 0.5332 | 0.4987 | 0.5528 |
| chronos2_84 | 0.5874 | 0.5071 | 0.5463 | 0.6217 | 0.5893 | 0.5335 | 0.5006 | 0.5551 |
| mstl_182 | 0.7106 | 0.6521 | 0.7165 | 0.7317 | 0.6666 | 0.6596 | 0.6837 | 0.6887 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, experiment Q, validation days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.4264 | 0.4656 | 0.4741 | 0.5987 | 0.5388 | 0.4861 | 0.4484 | 0.4912 |
| lgbm_load_826_slow | 0.5304 | 0.5784 | 0.6227 | 0.6911 | 0.6059 | 0.5040 | 0.5152 | 0.5782 |
| chronos2_ft_84 | 0.6053 | 0.5265 | 0.5792 | 0.6423 | 0.6398 | 0.5527 | 0.5116 | 0.5796 |
| chronos2_84 | 0.6147 | 0.5272 | 0.5860 | 0.6436 | 0.6478 | 0.5550 | 0.5115 | 0.5837 |
| mstl_182 | 0.6611 | 0.6528 | 0.7160 | 0.7267 | 0.6682 | 0.6617 | 0.6955 | 0.6831 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
```

Per zone, as the run printed it (`runs/val.txt`). The MAE and the RMSE are in EUR/MWh. The seconds are the day loop of the zone:

```
DE_LU  H  days 60  mtus 1440  empty 0  MAE 20.43  RMSE 36.82  relative MAE 0.5841  10.50 s  peak 1015 MB
FR     H  days 60  mtus 1440  empty 0  MAE 17.14  RMSE 25.29  relative MAE 0.5028  6.75 s  peak 1021 MB
ES     H  days 60  mtus 1440  empty 0  MAE 13.18  RMSE 19.33  relative MAE 0.5427  6.72 s  peak 1026 MB
SE_1   H  days 60  mtus 1440  empty 0  MAE 11.45  RMSE 19.86  relative MAE 0.6209  6.86 s  peak 1030 MB
SE_2   H  days 60  mtus 1440  empty 0  MAE 11.73  RMSE 19.65  relative MAE 0.5873  6.78 s  peak 1030 MB
SE_3   H  days 60  mtus 1440  empty 0  MAE 15.98  RMSE 23.03  relative MAE 0.5332  6.80 s  peak 1031 MB
SE_4   H  days 60  mtus 1440  empty 0  MAE 22.80  RMSE 36.18  relative MAE 0.4987  6.83 s  peak 1035 MB
DE_LU  Q  days 60  mtus 5760  empty 0  MAE 21.38  RMSE 40.40  relative MAE 0.6053  20.24 s  peak 1510 MB
FR     Q  days 60  mtus 5760  empty 0  MAE 18.34  RMSE 28.45  relative MAE 0.5265  19.73 s  peak 1514 MB
ES     Q  days 60  mtus 5760  empty 0  MAE 14.21  RMSE 21.23  relative MAE 0.5792  19.56 s  peak 1514 MB
SE_1   Q  days 60  mtus 5760  empty 0  MAE 12.08  RMSE 20.92  relative MAE 0.6423  19.70 s  peak 1514 MB
SE_2   Q  days 60  mtus 5760  empty 0  MAE 13.00  RMSE 21.57  relative MAE 0.6398  19.93 s  peak 1514 MB
SE_3   Q  days 60  mtus 5760  empty 0  MAE 16.79  RMSE 25.09  relative MAE 0.5527  19.89 s  peak 1514 MB
SE_4   Q  days 60  mtus 5760  empty 0  MAE 23.72  RMSE 39.21  relative MAE 0.5116  20.25 s  peak 1514 MB
```

`chronos2_84` minus `chronos2_ft_84`, per zone and for the Mean, computed from the two rows of each table above. A positive value means that the fine-tuned setting is lower:

| Run | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| Validation H | 0.0033 | 0.0043 | 0.0036 | 0.0008 | 0.0020 | 0.0003 | 0.0019 | 0.0023 |
| Validation Q | 0.0094 | 0.0007 | 0.0068 | 0.0013 | 0.0080 | 0.0023 | -0.0001 | 0.0041 |

What the tables show:

- On both experiments the fine-tuned setting stands third of the six, after `chronos2_fcst_84` and `lgbm_load_826_slow` and right before `chronos2_84`.
- It is lower than `chronos2_84` in all seven zones on H, by 0.0003 in SE_3 to 0.0043 in FR. On Q it is lower in six zones and 0.0001 higher in SE_4, 0.5116 against 0.5115. The largest gap on Q is 0.0094 in DE_LU.
- It is above `lgbm_load_826_slow` on both experiments, 0.5528 against 0.5316 on H and 0.5796 against 0.5782 on Q.
- The validation result is set against `chronos2_84` for RQ3 and picks nothing (entry 137, D14).

### 4. How firm the gap is

The output of `python -m epf.evaluation.firmness --winner chronos2_ft_84 --models chronos2_ft_84 chronos2_84 chronos2_fcst_84 lgbm_load_826_slow mstl_182 --without SE_2` (the plan of day 3, Gate D), printed from 2026-12-20T18:25:33Z to 18:25:37Z with exit code 0 (`runs/firmness_val.txt`). The flag `--winner` names the model that every other is compared with. Here it picks nothing.

```
Experiment H, validation days 2026-06-23 to 2026-08-21, zones ['DE_LU', 'FR', 'ES', 'SE_1', 'SE_2', 'SE_3', 'SE_4']

1. Recompute from the forecast files, without the harness metrics
   35 model and zone pairs. Largest relative difference of MAE and relative MAE to the saved rows: 0.0e+00
   forecasts outside the validation days or not 1440 per zone: 0. Actual prices that differ from the processed table: 0. Empty forecasts: 0
   (these three counts are over the files of the given models and of naive)
   mean of the daily MAE values, weighted by their market time units, against the pooled MAE, largest relative difference: 3.6e-16. Days per model and zone: [60]
   largest difference of one daily MAE in the daily file to the forecast files: 0.0e+00 EUR/MWh

2. Mean relative MAE over the 7 zones, by half of the days
                    first 30 days  last 30 days  all 60 days
chronos2_fcst_84           0.4875        0.4662       0.4746
lgbm_load_826_slow         0.5375        0.5365       0.5316
chronos2_ft_84             0.5695        0.5434       0.5528
chronos2_84                0.5728        0.5446       0.5551
mstl_182                   0.7135        0.6694       0.6887

3. How often is each model the best of the 5 in a zone, and its median and mean over the zones
                    zones won  median over zones   mean
chronos2_fcst_84            7             0.4688 0.4746
lgbm_load_826_slow          0             0.5122 0.5316
chronos2_ft_84              0             0.5427 0.5528
chronos2_84                 0             0.5463 0.5551
mstl_182                    0             0.6837 0.6887
   best model per zone: {'DE_LU': 'chronos2_fcst_84', 'FR': 'chronos2_fcst_84', 'ES': 'chronos2_fcst_84', 'SE_1': 'chronos2_fcst_84', 'SE_2': 'chronos2_fcst_84', 'SE_3': 'chronos2_fcst_84', 'SE_4': 'chronos2_fcst_84'}

4. Bootstrap over the 60 days (2000 resamples of whole days, seed 42):
   difference in mean relative MAE over the 7 zones, other model minus chronos2_ft_84
   chronos2_fcst_84    mean -0.0786   95% interval -0.1011 to -0.0583   share of resamples where chronos2_ft_84 is better: 0.0%
   lgbm_load_826_slow  mean -0.0216   95% interval -0.0527 to +0.0069   share of resamples where chronos2_ft_84 is better: 7.1%
   chronos2_84         mean +0.0023   95% interval -0.0005 to +0.0051   share of resamples where chronos2_ft_84 is better: 95.4%
   mstl_182            mean +0.1373   95% interval +0.1002 to +0.1815   share of resamples where chronos2_ft_84 is better: 100.0%

5. Mean relative MAE over the 6 zones without SE_2
chronos2_fcst_84     0.4756
lgbm_load_826_slow   0.5348
chronos2_ft_84       0.5471
chronos2_84          0.5494
mstl_182             0.6924

6a. Relative MAE by hour of the day (Europe/Berlin), mean over the 7 zones
      chronos2_fcst_84  lgbm_load_826_slow  chronos2_ft_84  chronos2_84  mstl_182
hour                                                                             
0               0.3428              0.5150          0.3528       0.3523    0.4327
1               0.3688              0.5220          0.3837       0.3841    0.4939
2               0.3760              0.5103          0.3984       0.3979    0.5307
3               0.3867              0.4925          0.4166       0.4152    0.5457
4               0.3994              0.4847          0.4377       0.4363    0.5625
5               0.4168              0.4923          0.4650       0.4664    0.5663
6               0.4587              0.5329          0.4995       0.4983    0.5614
7               0.4743              0.5202          0.5164       0.5143    0.6097
8               0.4757              0.5096          0.5188       0.5182    0.6252
9               0.4624              0.5179          0.5260       0.5286    0.6706
10              0.4971              0.5549          0.5585       0.5627    0.7670
11              0.5153              0.5555          0.5794       0.5838    0.8101
12              0.5203              0.5873          0.5890       0.5924    0.8833
13              0.5265              0.5888          0.5870       0.5910    0.9127
14              0.5166              0.5661          0.5762       0.5803    0.8891
15              0.5116              0.5517          0.5764       0.5787    0.8246
16              0.5061              0.5453          0.5909       0.5939    0.7661
17              0.4884              0.5203          0.6225       0.6282    0.7292
18              0.4682              0.5066          0.6108       0.6146    0.6940
19              0.5038              0.5182          0.6278       0.6302    0.7271
20              0.5086              0.5339          0.6278       0.6302    0.7342
21              0.5320              0.5674          0.6575       0.6605    0.7397
22              0.5491              0.5910          0.6796       0.6841    0.7526
23              0.5449              0.6378          0.6767       0.6818    0.7776

6b. Relative MAE of chronos2_ft_84 by hour of the day (Europe/Berlin) and zone
      DE_LU     FR     ES   SE_1   SE_2   SE_3   SE_4   mean
hour                                                        
0    0.4341 0.4121 0.4446 0.3426 0.3075 0.2552 0.2737 0.3528
1    0.4889 0.4738 0.3488 0.3671 0.3474 0.3248 0.3353 0.3837
2    0.5090 0.4421 0.3666 0.3951 0.3678 0.3559 0.3525 0.3984
3    0.5385 0.4163 0.3984 0.4264 0.4024 0.3802 0.3536 0.4166
4    0.5608 0.4144 0.4106 0.4714 0.4383 0.4039 0.3644 0.4377
5    0.5504 0.5100 0.3765 0.5282 0.4941 0.4159 0.3799 0.4650
6    0.5554 0.5979 0.4350 0.5636 0.5327 0.4251 0.3871 0.4995
7    0.5450 0.6013 0.4765 0.5796 0.5439 0.4566 0.4117 0.5164
8    0.5950 0.5646 0.4812 0.5745 0.5601 0.4406 0.4159 0.5188
9    0.6274 0.4986 0.4753 0.5649 0.5211 0.4988 0.4956 0.5260
10   0.6410 0.4771 0.5415 0.6096 0.5556 0.5472 0.5372 0.5585
11   0.6569 0.4544 0.6047 0.6337 0.5912 0.5526 0.5620 0.5794
12   0.6216 0.4669 0.6001 0.6468 0.6406 0.5947 0.5526 0.5890
13   0.5680 0.4350 0.6168 0.6664 0.6576 0.6158 0.5495 0.5870
14   0.5291 0.4310 0.6466 0.6839 0.6599 0.5800 0.5028 0.5762
15   0.4892 0.4331 0.6644 0.7100 0.6867 0.5602 0.4913 0.5764
16   0.5355 0.4518 0.6532 0.6841 0.6686 0.5971 0.5461 0.5909
17   0.6167 0.5293 0.7070 0.7119 0.6670 0.5816 0.5439 0.6225
18   0.6137 0.5565 0.6262 0.7417 0.6680 0.5494 0.5202 0.6108
19   0.6080 0.5116 0.5392 0.7486 0.6804 0.6949 0.6118 0.6278
20   0.6124 0.5916 0.4843 0.7282 0.6979 0.6809 0.5994 0.6278
21   0.5924 0.6152 0.6014 0.7302 0.6729 0.7176 0.6728 0.6575
22   0.6367 0.6365 0.6055 0.7507 0.6979 0.7348 0.6947 0.6796
23   0.6398 0.6742 0.5696 0.7430 0.7345 0.6870 0.6885 0.6767

6c. Mean relative MAE over the 7 zones by calendar week (Monday to Sunday)
            days  chronos2_fcst_84  lgbm_load_826_slow  chronos2_ft_84  chronos2_84  mstl_182
week from                                                                                    
2026-06-22     6            0.6874              0.6621          0.7456       0.7525    0.9158
2026-06-29     7            0.5383              0.5974          0.6875       0.6831    0.8159
2026-07-06     7            0.3290              0.3495          0.3871       0.3926    0.5112
2026-07-13     7            0.4911              0.6023          0.5685       0.5761    0.7895
2026-07-20     7            0.5236              0.6420          0.6117       0.6083    0.8905
2026-07-27     7            0.5126              0.5809          0.6076       0.6073    0.8294
2026-08-03     7            0.4802              0.5356          0.5878       0.5885    0.7632
2026-08-10     7            0.3880              0.4741          0.4352       0.4426    0.4999
2026-08-17     5            0.4751              0.5285          0.5567       0.5578    0.6011

6d. Days of chronos2_ft_84: delivery days with a daily MAE above naive, and the share of its summed absolute error in its 6 worst days
       days above naive  of days share in the 6 worst days
DE_LU                10       60                     27.5%
FR                   11       60                     20.2%
ES                   11       60                     21.1%
SE_1                 14       60                     40.2%
SE_2                 13       60                     39.2%
SE_3                  8       60                     22.4%
SE_4                 10       60                     24.6%
   daily MAE above naive on 77 of the 420 days of all zones
```

What it shows:

- **The RQ3 gap is not settled on these days.** `chronos2_84` minus the fine-tuned setting is +0.0023 (95% interval -0.0005 to +0.0051). The interval holds zero. The fine-tuned setting is better in 95.4% of the resamples (block 4).
- **The halves agree.** The fine-tuned setting is below `chronos2_84` in both halves of the days: 0.5695 against 0.5728 in the first 30 days and 0.5434 against 0.5446 in the last 30 (block 2).
- **Without SE_2** it has 0.5471 against 0.5494 for `chronos2_84` (block 5).
- **By hour of the day** it is lower than `chronos2_84` in 17 of the 24 hours: hours 1, 5 and 9 to 23. It is higher in hours 0, 2, 3, 4, 6, 7 and 8. Counted from block 6a.
- **By week** it is lower than `chronos2_84` in 6 of the 9 weeks. It is higher in the weeks from 2026-06-29, 2026-07-20 and 2026-07-27. Counted from block 6c.
- **Against the other models.** `chronos2_fcst_84` is -0.0786 (-0.1011 to -0.0583) and wins all seven zones. `lgbm_load_826_slow` is -0.0216 (-0.0527 to +0.0069), an interval that holds zero. `mstl_182` is +0.1373 (+0.1002 to +0.1815) (blocks 3 and 4).
- The fine-tuned setting has a daily MAE above the naive forecast on 77 of the 420 days of all zones. Its 6 worst days hold 20.2% of its error in FR and 40.2% in SE_1 (block 6d).
- The firmness command was not run on experiment Q or on the test days.

### 5. Test run

The test days were opened to the setting in `8457981` at 2026-12-20T18:29:45Z, after the validation rows were committed in `49a204a` at 18:27:22Z. That commit adds `chronos2_ft_84` to `backtest.new_test_models` (`git show 8457981`). The owner approved one backtest of the frozen setting on the test days of H and Q, after its validation rows are committed (entry 137, D15).

One run of `python -m epf.evaluation.backtest --model chronos2_ft_84 --split test`, for H and Q, on the 90 test days, 2026-08-22 to 2026-11-19 (the plan of day 3, Gate E). It started at 18:29:49Z and ended at 18:34:39Z with exit code 0 (`runs/test.txt`). Its rows carry the run start 2026-12-20T18:29:50Z. The test days hold the 25-hour day 2026-10-25, so a zone has 2161 hours and 8644 quarter-hours. The rows were committed in `8c6bebf` at 18:36:33Z.

The tables of the test days, as `python -m epf.evaluation.tables` printed them for the six models of section 3 (`runs/tables_test.txt`):

```
Relative MAE, experiment H, test days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.2853 | 0.3787 | 0.4078 | 0.4367 | 0.4094 | 0.4292 | 0.3800 | 0.3896 |
| lgbm_load_826_slow | 0.4048 | 0.4854 | 0.5155 | 0.4752 | 0.4296 | 0.5061 | 0.4846 | 0.4716 |
| chronos2_ft_84 | 0.4549 | 0.4763 | 0.5423 | 0.5394 | 0.5454 | 0.5187 | 0.4550 | 0.5046 |
| chronos2_84 | 0.4568 | 0.4773 | 0.5446 | 0.5426 | 0.5496 | 0.5242 | 0.4608 | 0.5080 |
| mstl_182 | 0.4831 | 0.5151 | 0.6137 | 0.6439 | 0.6486 | 0.5499 | 0.5116 | 0.5666 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, experiment Q, test days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.2862 | 0.3836 | 0.4308 | 0.5097 | 0.4830 | 0.4703 | 0.4104 | 0.4248 |
| lgbm_load_826_slow | 0.4028 | 0.4789 | 0.5245 | 0.4936 | 0.4440 | 0.5030 | 0.5079 | 0.4792 |
| chronos2_ft_84 | 0.4623 | 0.4895 | 0.5810 | 0.5887 | 0.5878 | 0.5343 | 0.4858 | 0.5328 |
| chronos2_84 | 0.4718 | 0.4914 | 0.5889 | 0.5945 | 0.5946 | 0.5344 | 0.4920 | 0.5382 |
| mstl_182 | 0.4901 | 0.5182 | 0.6181 | 0.6496 | 0.6466 | 0.5512 | 0.5101 | 0.5691 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
```

Per zone, as the run printed it (`runs/test.txt`):

```
DE_LU  H  days 90  mtus 2161  empty 0  MAE 31.35  RMSE 46.56  relative MAE 0.4549  13.85 s  peak 1015 MB
FR     H  days 90  mtus 2161  empty 0  MAE 30.18  RMSE 45.37  relative MAE 0.4763  10.06 s  peak 1018 MB
ES     H  days 90  mtus 2161  empty 0  MAE 24.93  RMSE 37.37  relative MAE 0.5423  10.11 s  peak 1022 MB
SE_1   H  days 90  mtus 2161  empty 0  MAE 16.86  RMSE 29.29  relative MAE 0.5394  10.32 s  peak 1026 MB
SE_2   H  days 90  mtus 2161  empty 0  MAE 19.88  RMSE 33.67  relative MAE 0.5454  10.15 s  peak 1026 MB
SE_3   H  days 90  mtus 2161  empty 0  MAE 30.03  RMSE 41.77  relative MAE 0.5187  10.21 s  peak 1027 MB
SE_4   H  days 90  mtus 2161  empty 0  MAE 36.38  RMSE 52.97  relative MAE 0.4550  10.11 s  peak 1027 MB
DE_LU  Q  days 90  mtus 8644  empty 0  MAE 32.02  RMSE 48.71  relative MAE 0.4623  30.10 s  peak 1513 MB
FR     Q  days 90  mtus 8644  empty 0  MAE 31.31  RMSE 46.15  relative MAE 0.4895  29.57 s  peak 1515 MB
ES     Q  days 90  mtus 8644  empty 0  MAE 26.97  RMSE 41.20  relative MAE 0.5810  29.46 s  peak 1515 MB
SE_1   Q  days 90  mtus 8644  empty 0  MAE 18.82  RMSE 32.52  relative MAE 0.5887  29.16 s  peak 1516 MB
SE_2   Q  days 90  mtus 8644  empty 0  MAE 21.84  RMSE 37.14  relative MAE 0.5878  29.65 s  peak 1516 MB
SE_3   Q  days 90  mtus 8644  empty 0  MAE 31.17  RMSE 43.78  relative MAE 0.5343  29.93 s  peak 1516 MB
SE_4   Q  days 90  mtus 8644  empty 0  MAE 39.19  RMSE 57.52  relative MAE 0.4858  29.55 s  peak 1516 MB
```

`chronos2_84` minus `chronos2_ft_84`, computed as in section 3:

| Run | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| Test H | 0.0019 | 0.0010 | 0.0023 | 0.0032 | 0.0042 | 0.0055 | 0.0058 | 0.0034 |
| Test Q | 0.0095 | 0.0019 | 0.0079 | 0.0058 | 0.0068 | 0.0001 | 0.0062 | 0.0054 |

What the tables show:

- On both experiments the fine-tuned setting stands third of the six, right before `chronos2_84`, as on the validation days.
- It is lower than `chronos2_84` in all seven zones on both experiments. On H the gaps run from 0.0010 in FR to 0.0058 in SE_4, and on Q from 0.0001 in SE_3 to 0.0095 in DE_LU.
- Against `lgbm_load_826_slow` its mean is higher, 0.5046 against 0.4716 on H and 0.5328 against 0.4792 on Q. It is lower in FR and SE_4 on H and in SE_4 on Q.
- Every mean of the tables but that of `naive`, which is 1.0000 on both splits, is lower than on the validation days. The fine-tuned setting fell by 0.0482 on H and by 0.0468 on Q, and `chronos2_84` by 0.0471 and 0.0455, computed as differences of the table means.
- No bootstrap was run on the test days, so these gaps have no interval. The significance test of section 6 gives a p-value per zone.
- The test numbers are known from now on. They must not steer any later choice.

**The leakage rule.** The owner's rule for this run: "If its mean relative MAE on the test days of H is below 0.42, stop for a leakage search before anything else" (entry 137, D15). The mean on H is 0.5046, so the rule did not stop the run, and no search for leakage was made. The lowest relative MAE of a row is 0.4549, DE_LU on H. The mean on Q is 0.5328. The adapters were fitted on train days only, to 2026-06-22, by a guard that ends a fit whose series reach 2026-06-23 (entry 139).

### 6. The Diebold-Mariano test of the pair

From `reports/results/significance_core_validation.md` and `significance_core_test.md`, which `python -m epf.evaluation.significance` wrote again on 2026-12-20 with eight models (section 8). The method, in the words of the files: the loss of a day is the sum of the absolute errors of its market time units. d is the loss of the first model of a pair minus the loss of the second. The p-value is two-sided and comes from the normal distribution. "A positive statistic means that the first model has the higher loss, so the second model is better." In the pair `chronos2_84 vs chronos2_ft_84` a positive statistic therefore favours the fine-tuned setting.

| Run | Row | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|---|
| Validation H, 60 days | p-value | 0.0889 | 0.0678 | 0.1810 | 0.8289 | 0.6697 | 0.9003 | 0.6069 |
| Validation H, 60 days | statistic | 1.7010 | 1.8260 | 1.3376 | 0.2161 | 0.4266 | 0.1253 | 0.5145 |
| Validation Q, 60 days | p-value | 0.2033 | 0.8503 | 0.0906 | 0.8112 | 0.0272 | 0.6177 | 0.9786 |
| Validation Q, 60 days | statistic | 1.2721 | 0.1887 | 1.6922 | 0.2389 | 2.2086 | 0.4992 | -0.0268 |
| Test H, 90 days | p-value | 0.1828 | 0.4623 | 0.1592 | 0.1777 | 0.0610 | 0.0049 | 0.0016 |
| Test H, 90 days | statistic | 1.3321 | 0.7351 | 1.4077 | 1.3478 | 1.8732 | 2.8164 | 3.1523 |
| Test Q, 90 days | p-value | 0.0162 | 0.5961 | 0.1882 | 0.1492 | 0.1425 | 0.9797 | 0.0228 |
| Test Q, 90 days | statistic | 2.4047 | 0.5301 | 1.3160 | 1.4422 | 1.4667 | 0.0254 | 2.2760 |

- Zones with a p-value below 0.05, from the row `chronos2_84 vs chronos2_ft_84` of the count tables: 0 on validation H, 1 on validation Q (SE_2), 2 on test H (SE_3 and SE_4) and 2 on test Q (DE_LU and SE_4). Each favours the fine-tuned setting. `chronos2_84` is better in no zone of any run.
- 27 of the 28 statistics are positive. The one negative is SE_4 on validation Q, -0.0268, with a p-value of 0.9786.
- The lag-1 autocorrelation of d lies inside the band of the files in 27 of the 28 tests of the pair. The one outside is SE_4 on test Q, -0.2547 against a band of plus or minus 0.207.

The other pairs with the fine-tuned setting, from the four tables "Zones with a p-value below 0.05". Each cell gives the zones where the first model is better, where the fine-tuned setting is better, and where the gap is not significant:

| Pair | Validation H | Validation Q | Test H | Test Q |
|---|---|---|---|---|
| naive vs chronos2_ft_84 | 0, 7, 0 | 0, 7, 0 | 0, 7, 0 | 0, 7, 0 |
| mstl_182 vs chronos2_ft_84 | 0, 7, 0 | 0, 4, 3 | 0, 5, 2 | 0, 0, 7 |
| lgbm_load_826_slow vs chronos2_ft_84 | 1, 0, 6 | 0, 0, 7 | 3, 0, 4 | 4, 0, 3 |
| lgbm_price_826_slow vs chronos2_ft_84 | 0, 5, 2 | 0, 5, 2 | 0, 6, 1 | 0, 5, 2 |
| chronos2_84 vs chronos2_ft_84 | 0, 0, 7 | 0, 1, 6 | 0, 2, 5 | 0, 2, 5 |
| timesfm25_84 vs chronos2_ft_84 | 0, 4, 3 | 0, 5, 2 | 0, 4, 3 | 0, 2, 5 |
| chronos2_fcst_84 vs chronos2_ft_84 | 5, 0, 2 | 6, 0, 1 | 7, 0, 0 | 7, 0, 0 |

The notes of the files hold: no p-value is corrected for the number of tests, and each file now holds 392 tests.

### 7. Error slices

From `reports/results/slices_core_validation.md` and `slices_core_test.md`, which `python -m epf.evaluation.slices` wrote again on 2026-12-20 with eight models. The Mean over the seven zones of the relative MAE per slice, for the two Chronos-2 settings that read prices only. An empty cell is an empty Mean of the file: a zone has no unit of the slice, or the MAE of naive is zero there.

| Slice | Model | Validation H | Validation Q | Test H | Test Q |
|---|---|---|---|---|---|
| all | `chronos2_ft_84` | 0.5528 | 0.5796 | 0.5046 | 0.5328 |
| all | `chronos2_84` | 0.5551 | 0.5837 | 0.5080 | 0.5382 |
| spike | `chronos2_ft_84` |  | 0.7930 |  |  |
| spike | `chronos2_84` |  | 0.7763 |  |  |
| negative | `chronos2_ft_84` | 2.5952 | 1.7554 | 0.4527 | 0.4866 |
| negative | `chronos2_84` | 2.4625 | 1.8310 | 0.4348 | 0.4953 |
| weekend | `chronos2_ft_84` | 0.5631 | 0.5790 | 0.4504 | 0.4570 |
| weekend | `chronos2_84` | 0.5613 | 0.5954 | 0.4554 | 0.4602 |
| holiday | `chronos2_ft_84` |  |  | 0.6667 | 0.3849 |
| holiday | `chronos2_84` |  |  | 0.6592 | 0.4276 |

- The lower error of the slice all does not hold on every slice. The fine-tuned setting is higher on the negative prices of validation H and test H, on the spikes of validation Q, on the weekends of validation H and on the holidays of test H.
- Some slices are small. On validation H, SE_3 has 2 negative units and SE_4 has 1, and their relative MAE on that slice is above 4 for both models. The per-zone values and the units per slice stand in the files.
- The relative MAE by hour of the day of both models stands in the files, "Relative MAE by hour of the day, mean over the zones".

### 8. The comparison of eight models

The owner decided in entry 137, D16: "backtest.test_models becomes naive plus 7 models". Task 5 of the plan of day 3 made the change, and it was committed in `76e1c0b` at 2026-12-20T18:43:20Z (`git show 76e1c0b`).

- `backtest.test_models` is `[naive, mstl_182, lgbm_load_826_slow, lgbm_price_826_slow, chronos2_84, timesfm25_84, chronos2_fcst_84, chronos2_ft_84]`, in the order of choice 6 of the plan. The colours of the figures follow this order (entry 140).
- `backtest.new_test_models` keeps its seven names. So `lgbm_price_826_slow`, `chronos2_fcst_84` and `chronos2_ft_84` stand in both lists (choice 5 of the plan).
- `comparison.week_models` is `[mstl_182, lgbm_load_826_slow, chronos2_fcst_84, chronos2_ft_84]`, the four of D16.
- The ES note of `comparison.notes` now reads: "lgbm_load_826_slow and chronos2_fcst_84 read these inputs. lgbm_price_826_slow reads prices and the calendar, and the other five models read prices only." Choice 8 of the plan wrote "the other four models". The ledger rules that "four" was a count slip of the plan: five models read prices only, `naive`, `mstl_182`, `chronos2_84`, `timesfm25_84` and `chronos2_ft_84`.
- A new note: "chronos2_ft_84 was fitted once on the train days before its runs. The cost table holds its day loops only, and its training cost is in reports/results/finetune_core.csv."

The nine commands of Task 5, each run once by the controller, each with exit code 0 (`runs/cmd_*.txt`). All times are of 2026-12-20, in UTC:

| Command | Start | End | What it wrote |
|---|---|---|---|
| `python -m epf.evaluation.comparison` | 18:38:58 | 18:39:00 | `comparison_core.md` |
| `python -m epf.evaluation.comparison_figures` | 18:39:00 | 18:39:03 | `results_relative_mae.png`, `results_forecast_week.png` |
| `python -m epf.evaluation.significance --split validation` | 18:39:03 | 18:39:05 | `significance_core_validation.csv` and `.md` |
| `python -m epf.evaluation.significance --split test` | 18:39:05 | 18:39:07 | `significance_core_test.csv` and `.md` |
| `python -m epf.evaluation.slices --split validation` | 18:39:07 | 18:39:10 | `slices_core_validation.csv` and `.md` |
| `python -m epf.evaluation.slices --split test` | 18:39:10 | 18:39:13 | `slices_core_test.csv` and `.md` |
| `python -m epf.evaluation.diagnostic_figures --split validation` | 18:39:13 | 18:39:17 | three PNG files of the validation days |
| `python -m epf.evaluation.diagnostic_figures --split test` | 18:39:17 | 18:39:21 | three PNG files of the test days |
| `python -m epf.architecture` | 18:39:21 | 18:39:23 | `docs/architecture.md` and `docs/architecture.png` |

- The three `--split test` runs are the once-more runs that the owner approved after D16 (entry 137): "these three commands each run once more on the test days".
- The architecture command changed no diagram (ledger).
- The figures were drawn again. The plan asks the controller to open the two comparison figures and the six diagnostic figures and check that the models are readable. The ledger records "Figures viewed: 7 models readable; week figure actual+naive+4."
- The four CSV files of the significance test and the slices only grew. `git show 76e1c0b` shows 0 removed lines in each, and 252 added lines in each significance CSV file and 1218 in each slices CSV file. In `comparison_core.md` the diff removes no table row. It changes the `Models:` line, the Hardware line and the ES note, and it adds the note on `chronos2_ft_84`. In the two significance Markdown files it changes the `Models:` line, the line under each lag-1 table, which now counts over 196 tests per experiment, and the note on the number of tests, from 140 to 392. In the two slices Markdown files it changes the `Models:` line and rewrites the tables by hour of the day, which gain three columns.
- The tests: with the new pins and the old config, `tests/test_config.py` printed `3 failed, 36 passed in 2.11s`, and after the config change `39 passed in 1.73s`. Before the commit the full suite printed `1596 passed in 93.45s (0:01:33)`, from 18:39:33Z to 18:41:09Z (task5 and task5-commit in `runs/pytest_overlap.log`). The suite holds the two tests that compare `comparison_core.md` with the saved rows and the test of the significance files (CLAUDE.md, Commands).
- The Hardware line of `comparison_core.md` now names two RAM totals, 55.6 GB and 59.6 GB, because the rows of different days name different totals. The processor, cores, threads and system are the same in both. Why the total differs was not checked (entry 123, Limits).

### 9. Checks

**The fits.** Both ended with exit code 0 and wrote one row each. The H line of `finetune_core.csv` equals the copy made before the Q fit (ledger).

**The runs.** Each backtest run printed 14 check lines with four passes: 60 or 90 scored days, the market time units, no empty forecast and every forecast finite (`runs/val.txt`, `runs/test.txt`). The ledger records 0 FAIL for both. Each run wrote 14 rows to `backtest_core.csv`. The validation run wrote 840 rows to `daily_core.csv` and the test run 1260. After each run the earlier lines of both files equal the copies made before it (ledger, Gates D and E).

**The naive MAE.** A read-only snippet of 2026-12-21, which wrote no file, compared the `naive_mae` of the 28 rows of `chronos2_ft_84` with the MAE of the newest naive row of the same split, experiment and zone. The largest difference is 0.00e+00 on each split and experiment. The same snippet printed the seed 42 and the hardware line with 55.6 GB in all 28 rows, and 420 daily rows per validation experiment and 630 per test experiment.

**The forecast files.** Block 1 of the firmness command computed the MAE and the relative MAE again from the forecast files of 35 model and zone pairs. The largest relative difference to the saved rows is 0.0e+00. It found 0 forecasts outside the validation days, 0 actual prices that differ from the processed tables and 0 empty forecasts, with 60 days per model and zone (section 4).

**The opening of the test days.** For the red run, the pins of `tests/test_config.py` were changed before the config. `runs/gateE_red.txt` holds `3 failed, 35 passed in 2.02s`. The three failed tests were `test_project_config_opens_the_test_days_to_the_fine_tuned_setting_through_the_second_list`, `test_project_config_opens_the_test_days_to_the_runs_of_19_and_20_dec` and `test_every_name_of_the_second_test_list_is_a_name_that_a_command_scores`. With the config changed, the controller's command `.venv/Scripts/python -m pytest tests/test_config.py tests/test_backtest.py -q -p no:cacheprovider` printed `98 passed in 4.75s` in the same log. The log does not show the arguments. The controller confirmed them in the review of this task. The ledger names this line "red 3 failed -> 98 passed", and the review of the commit approved it.

**The suite after each step.** From `runs/pytest_overlap.log`:

| Run in the log | Start (UTC) | End (UTC) | Printed | Commit after it |
|---|---|---|---|---|
| fits-commit | 18:19:53 | 18:21:39 | 1595 passed in 103.86s (0:01:43) | `054dc65` at 18:21:53 |
| val-commit | 18:25:45 | 18:27:22 | 1595 passed in 93.77s (0:01:33) | `49a204a` at 18:27:22 |
| gateE-open | 18:28:06 | 18:29:41 | 1595 passed in 93.39s (0:01:33) | `8457981` at 18:29:45 |
| test-commit | 18:34:57 | 18:36:33 | 1595 passed in 93.59s (0:01:33) | `8c6bebf` at 18:36:33 |
| task5-commit | 18:39:33 | 18:41:09 | 1596 passed in 93.45s (0:01:33) | `76e1c0b` at 18:43:20 |

**The commit before each run.** All times are of 2026-12-20, in UTC.

| Run | Started | Commit before it |
|---|---|---|
| Fit H | 08:17:04 | `36f4ed3` at 07:43:55, the config entry, and `9725f8d` at 08:09:52, the fine-tune command |
| Fit Q | 15:27:01 | `9c29a2d` at 10:49:41, entries 138 to 141. Between the two fits' code and the Q fit came `52ca4c9` at 08:49:32, `6838f03` at 09:05:43 and `9c29a2d`. `git show --stat` of the three lists no change to `src/epf/models/finetune.py` or `src/epf/models/chronos2_ft.py`. `52ca4c9` changed `config/config.yaml` by adding `comparison.week_models` only, not the entry `chronos2_ft_84` |
| Validation, H and Q | 18:21:58 | `054dc65` at 18:21:53, the two training rows |
| Test, H and Q | 18:29:49 | `8457981` at 18:29:45, the opening of the test days |
| The nine commands | 18:38:58 | `8c6bebf` at 18:36:33, the test rows |

### 10. Run time

| Step | Start to end (UTC) | Start to end (s) | Day loops (s) | Peak memory (MB) |
|---|---|---|---|---|
| Fit H | 08:17:04 to 15:26:50 | 25786 | none | 47298 |
| Fit Q | 15:27:01 to 18:19:36 | 10355 | none | 32080 |
| Validation, H and Q | 18:21:58 to 18:25:15 | 197 | 51.2 and 139.3 | 1035 and 1514 |
| Test, H and Q | 18:29:49 to 18:34:39 | 290 | 74.8 and 207.4 | 1027 and 1516 |
| Firmness, validation H | 18:25:33 to 18:25:37 | 4 | none | not printed |

- The start and the end are the first and the last line of each log. The seconds from start to end are computed as the differences of these times. The training seconds of the fits are 25774.38 and 10342.70 (section 2).
- The day loops are those of `comparison_core.md`, "## Cost". The peak memory of the fits comes from `finetune_core.csv`. That of the runs is the largest `peak_memory_mb` of the seven rows of a split and experiment, which the read-only snippet of section 9 printed.
- For scale, `chronos2_84` has day loops of 58.7, 157.6, 82.4 and 224.3 seconds and a peak of 1064 MB (`comparison_core.md`, "## Cost"). The fine-tuned setting has the same context and the same forecast call. Its peak of 1516 MB is the highest peak of the process over its rows. Why it is higher was not measured.
- Each of the nine commands of section 8 took 2 to 4 seconds.
- Everything ran on the CPU. The fits and the runs name the hardware `AMD64 Family 26 Model 36 Stepping 0, AuthenticAMD | 12 cores, 24 threads | 55.6 GB RAM | Windows 11`. No GPU was used.

### 11. Limits

- 200 steps per experiment, a fifth of the 1000 steps of the trial's projection and of the default of `Chronos2Pipeline.fit` (entry 137, Limits).
- One fit per experiment, with one seed, 42. No other seed, rank, learning rate or step count was tried, by the owner's decision of one setting (entry 137, D14).
- With one series per group the q and k weights of the group attention get no gradient, so LoRA leaves them as they are (entry 139).
- The CPU ran other work during the H fit: the 13 pytest runs of section 2 and the subagents of Tasks 3, 4 and 6a. Their share of the time was not measured. No pytest ran during the Q fit.
- The seconds per step of a fit hold the copy of the model and the save of the adapter, and those of the trial do not. So the comparison with the trial is rough.
- The train loss is measured on train windows. No validation loss was computed.
- The adapters were fitted on train days that end on 2026-06-22 and were never fitted again. The test days run to 2026-11-19.
- The 60 validation days, 2026-06-23 to 2026-08-21, are one summer. The bootstrap ran on validation H only, and it treats the days as independent, so its interval is likely too narrow. No bootstrap was run on validation Q or on the test days.
- The p-values of section 6 are not corrected for the 392 tests of each file. The normal distribution gives p-values that are a little smaller than Student t (the notes of the files).
- SE_1 and SE_2 give near-duplicate results. They are two zones, but not two independent pieces of evidence, and the mean counts the north of Sweden about twice (`comparison_core.md`, "## Notes").
- ES has no wind and no solar forecast on 7 of the 90 test days, 2026-11-06 to 2026-11-12. The fine-tuned setting reads prices only, so these days do not touch it (`comparison_core.md`, "## Notes").
- The Hardware line of `comparison_core.md` names 55.6 GB and 59.6 GB. The rows of different days name different totals, on one machine. Why was not checked (entry 123, Limits).
- No interval rows were made for the fine-tuned setting: `reports/results/quantile_core.csv` holds no row of `chronos2_ft_84` (`grep -c` printed 0 on 2026-12-21).
- The error of the clock-change day 2026-10-25 was not looked at alone.
- The forecast is a median.
- The run times are noisy. Everything ran on the CPU of one laptop.
- The test numbers are known from now on. They must not steer any later choice.

### 12. How to run it again

```
.venv\Scripts\python -m epf.models.finetune --model chronos2_ft_84 --experiment H
.venv\Scripts\python -m epf.models.finetune --model chronos2_ft_84 --experiment Q
.venv\Scripts\python -m epf.evaluation.backtest --model chronos2_ft_84 --split validation
.venv\Scripts\python -m epf.evaluation.tables --experiment H --split validation --models chronos2_ft_84 chronos2_84 chronos2_fcst_84 lgbm_load_826_slow mstl_182 naive
.venv\Scripts\python -m epf.evaluation.firmness --winner chronos2_ft_84 --models chronos2_ft_84 chronos2_84 chronos2_fcst_84 lgbm_load_826_slow mstl_182 --without SE_2
```

- The fine-tune command refuses to run when `finetuned-ckpt` already exists in its output folder (entry 139). A new fit needs the folder `data/finetuned/chronos2_ft_84/H` or `.../Q` moved away first, and a new fit may give other weights than those that the results rows name. The committed adapters and their sha256 are in section 1.
- A fit appends one row to `finetune_core.csv`. On the laptop the progress bar of H ended at 7:09:30 and that of Q at 2:52:21 (section 2). The logs of the day ran in Git Bash with `HF_HUB_OFFLINE=1 PYTHONUNBUFFERED=1`.
- A backtest run adds rows to `backtest_core.csv` and `daily_core.csv`.
- Do not run `--model chronos2_ft_84 --split test` again without asking. The test run was done once (section 5).
- After a new backtest run of a model under `backtest.test_models`, the comparison and the significance command must be run again, or their tests fail (CLAUDE.md, Commands).
