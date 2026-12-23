# Architecture

This page shows how the project runs from end to end, in six steps: download, build, backtest, compare, daily update and dashboard. Steps 1 to 4 are the pipeline of the experiments. Each of them is a group of commands that writes files, and steps 2 to 4 read the files of the step before. Step 5, the daily update, forecasts the next day from live data. Step 6, the dashboard, shows the forecasts on a page.

![Architecture](architecture.png)

The same diagram as Mermaid text. GitHub draws it as a picture.

<!-- diagram:start -->
```mermaid
flowchart LR
    config[/"Config<br/>config/config.yaml<br/>zones, dates, splits, models.<br/>Every step reads it."/]
    downloads["1. Download and check<br/>prices, forecasts, load and<br/>weather from ENTSO-E and<br/>Open-Meteo, two data checks"]
    raw[("Raw files<br/>data/raw<br/>one file per dataset,<br/>zone and year")]
    build["2. Build<br/>clean the raw files,<br/>write the tables,<br/>validate them"]
    processed[("Modelling tables<br/>data/processed<br/>hourly, 15-minute and<br/>weather, one file per zone")]
    rule_and_models[["Leakage rule and models<br/>a model sees only what is<br/>known on the day before.<br/>naive, MSTL, LightGBM,<br/>Chronos-2, TimesFM"]]
    backtest["3. Backtest<br/>one forecast per zone and<br/>delivery day, then its score,<br/>and the LoRA fine-tune"]
    results[("Forecasts and results<br/>data/forecasts<br/>reports/results, CSV files")]
    compare["4. Compare<br/>results table, comparison<br/>file, figures, firmness,<br/>significance test, slices,<br/>widening of the intervals"]
    report[("Comparison files<br/>comparison_core.md,<br/>significance and slices<br/>files, result figures")]
    explore["Explore (EDA)<br/>price and driver figures,<br/>train days only, and<br/>feature frames to look at"]
    explore_files[("EDA files<br/>reports/figures<br/>data/features")]
    update["5. Daily update<br/>download a short window<br/>from ENTSO-E, forecast the<br/>next day for every zone"]
    live[("Live files<br/>data/live<br/>the raw window, the forecast<br/>and the status of each run")]
    dashboard["6. Dashboard<br/>forecast, bands and cheapest<br/>hours per zone, for the next<br/>day and for saved days"]
    config --> downloads
    downloads --> raw
    raw --> build
    build --> processed
    processed --> backtest
    rule_and_models -->|"cut inputs, forecast"| backtest
    backtest --> results
    results --> compare
    compare --> report
    processed --> explore
    explore --> explore_files
    rule_and_models -->|"cut inputs, forecast"| update
    update --> live
    live --> dashboard
    results --> dashboard
```
<!-- diagram:end -->

Both pictures come from one source: the lists `NODES` and `EDGES` in `src/epf/architecture.py`. Neither picture is edited by hand. `tests/test_architecture.py` checks the files of `NODES` against the files of the repo and the arrows of `EDGES` against the boxes. It also checks that the Mermaid block above is the one the two lists give, and that this page names every file of every box.

## How to read it

Follow the numbers 1 to 6. In the PNG steps 1 to 4 stand in one row, and the files that a step writes stand under it. So the path goes down from a step to its files and then up to the next step. Step 5 stands in the top row, to the right of the module box that it uses, and its live files stand under it, in the row of the files. Step 6 stands in the bottom row, between the two data boxes that it reads. Mermaid draws the same boxes from left to right and places them itself.

There are four kinds of box.

| Kind | What it is | In the PNG | In Mermaid |
|---|---|---|---|
| command | A step: modules with a `__main__` guard. They are run from the command line. | Square corners, filled blue | Rectangle |
| module | Code that a step imports. | Square corners, blue edge, no fill | Rectangle with double sides |
| data | Files that a step writes. | Round corners, filled orange | Cylinder |
| document | A text file that a person writes. | Round corners, orange edge, no fill | Parallelogram |

- An arrow into a data box is a write.
- An arrow out of a data box or the document box is a read.
- An arrow out of the module box points to a step that imports it. There are two: to the backtest and to the daily update.

One box stands for all the modules of its step. Its label says what the step does and names no module. The table below lists the files of every box.

The zones are not boxes. Every command takes the zones from the config and treats all seven alike.

An outside service is not a box either. The label of the box that calls it names it: ENTSO-E and Open-Meteo. Energy-Charts and Hugging Face are named in the text below.

## The boxes and their files

A folder under `data/` is not in git. `NODES` names it by its key under `paths` in the config, and the label shows the value of that key.

| Box | Kind | Files |
|---|---|---|
| Config | document | `config/config.yaml`, `config/approved_gaps.yaml` |
| 1. Download and check | command | `src/epf/data/download_prices.py`, `src/epf/data/download_forecasts.py`, `src/epf/data/download_actual_load.py`, `src/epf/data/download_weather.py`, `scripts/check_coverage.py`, `src/epf/data/crosscheck_prices.py` |
| Raw files | data | The folder of the config key `raw`, `data/raw` |
| 2. Build | command | `src/epf/data/build_dataset.py`, `src/epf/data/clean.py`, `src/epf/data/validate.py` |
| Modelling tables | data | The folder of the config key `processed`, `data/processed` |
| Leakage rule and models | module | `src/epf/evaluation/cutoff.py`, `src/epf/models/naive.py`, `src/epf/models/stats.py`, `src/epf/models/lgbm.py`, `src/epf/models/chronos2.py`, `src/epf/models/chronos2_cov.py`, `src/epf/models/chronos2_ft.py`, `src/epf/models/timesfm25.py`, `src/epf/models/zero_shot.py`, `src/epf/features/builder.py` |
| 3. Backtest | command | `src/epf/evaluation/backtest.py`, `src/epf/evaluation/quantiles.py`, `src/epf/evaluation/zero_shot_quantiles.py`, `src/epf/models/finetune.py`, `scripts/finetune_trial.py` |
| Forecasts and results | data | The folder of the config key `forecasts`, `data/forecasts`, and `reports/results/backtest_core.csv`, `reports/results/daily_core.csv`, `reports/results/quantile_core.csv` |
| 4. Compare | command | `src/epf/evaluation/tables.py`, `src/epf/evaluation/comparison.py`, `src/epf/evaluation/comparison_figures.py`, `src/epf/evaluation/firmness.py`, `src/epf/evaluation/significance.py`, `src/epf/evaluation/slices.py`, `src/epf/evaluation/diagnostic_figures.py`, `src/epf/evaluation/widening.py` |
| Comparison files | data | `reports/results/comparison_core.md`, `reports/results/significance_core_validation.csv`, `reports/results/significance_core_validation.md`, `reports/results/significance_core_test.csv`, `reports/results/significance_core_test.md`, `reports/results/slices_core_validation.csv`, `reports/results/slices_core_validation.md`, `reports/results/slices_core_test.csv`, `reports/results/slices_core_test.md`, `reports/results/widening_core.csv`, and `results_relative_mae.png`, `results_forecast_week.png`, `results_significance_validation.png`, `results_significance_test.png`, `results_slices_H_validation.png`, `results_slices_Q_validation.png`, `results_slices_H_test.png` and `results_slices_Q_test.png` in `reports/figures` |
| Explore (EDA) | command | `src/epf/eda/price_figures.py`, `src/epf/eda/driver_figures.py`, `src/epf/features/build.py` |
| EDA files | data | The `eda1_*.png` and `eda2_*.png` files in `reports/figures`, and the folder of the config key `features`, `data/features` |
| 5. Daily update | command | `src/epf/live/update.py` |
| Live files | data | The folder of the config key `live`, `data/live` |
| 6. Dashboard | command | `src/epf/dashboard/app.py` |

## The steps, one by one

**Config.** `config/config.yaml` holds the zones, the dates, the folders, the splits and the settings of every model. Every command reads it. `config/approved_gaps.yaml` holds the columns and the empty values that each table may have. Only the build reads that file.

**1. Download and check.** Four commands fill the raw folder. Three of them call ENTSO-E: the prices, the day-ahead load, wind and solar forecasts, and the actual load. The fourth calls Open-Meteo for archived weather forecast runs. Each saves one Parquet file per dataset, zone and year. A file that is already saved for the same query is read from disk and not downloaded again. Two more commands check the data. `scripts/check_coverage.py` measures how much of each ENTSO-E series exists per zone and year. `src/epf/data/crosscheck_prices.py` compares the saved ENTSO-E prices with the prices of Energy-Charts. An Energy-Charts price never goes into a table.

**2. Build.** `build_dataset.py` cleans the raw files with the functions of `clean.py`, writes the modelling tables and checks them with `validate.py`. The check compares the columns and the empty values of every table with `config/approved_gaps.yaml`. The build ends with an error when a count differs. `clean.py` and `validate.py` can also run alone. They write no table then.

**Modelling tables.** Three tables per zone: `hourly` for experiment H, `quarter_hour` for experiment Q, and `weather`. The index is UTC. Gaps stay empty. No step after the build reads the raw files.

**3. Backtest.** `backtest.py` makes one forecast per zone and delivery day and scores it. `quantiles.py` does the same for the quantile forecasts of one model setting, with the functions of the backtest. `zero_shot_quantiles.py` scores the quantile forecasts of a Chronos-2 setting with the functions of `quantiles.py`, and checks that their 0.5 level equals the saved point forecast of the setting. The command reads the table of a zone once. For every delivery day the loop cuts it with the leakage rule and hands the result to the model. The actual prices of the day stay in the loop until the model has answered. `scripts/finetune_trial.py` stands in this box but makes no forecast. It times a few steps of a LoRA fine-tune of Chronos-2 on the train prices, on this CPU, and prints the seconds per step and the peak memory. It writes no results row. `models/finetune.py` makes no forecast either. It fits the LoRA adapter of the one fine-tuned Chronos-2 setting, once per experiment, on the train prices of all seven zones, and refuses a series that reaches the first validation day. It saves the adapter to the folder of the config key `finetuned` and adds one row of the training cost to `reports/results/finetune_core.csv`. With `--smoke` it fits 2 steps into `data/finetune_trial/smoke`, loads the adapter back, checks it and writes no row. A second fit into a folder that holds an adapter is refused.

**Leakage rule and models.** This box is the code that the backtest uses for every delivery day. The daily update uses the same rule and one of these models, `chronos2_cov.py`, for the next day.

- `evaluation/cutoff.py` is the leakage rule. It decides what a model may see for delivery day D: prices through D-1, day-ahead forecasts through D, actual load through D-2, and weather only from a run that started early enough. A model receives the cut inputs and nothing else.
- Every model of the backtest command has the same two methods, `fit` and `predict`. `naive.py` is the reference. `stats.py` holds the statistical models. `lgbm.py` is the LightGBM model. `chronos2.py` and `timesfm25.py` are the two zero-shot models, and `zero_shot.py` holds what both share. `chronos2_cov.py` is Chronos-2 with covariates: the calendar, the load, wind and solar forecasts, actual load and weather of the cut inputs, beside the prices. It builds the forecast and weather covariates with the functions of `features/builder.py`. `chronos2_ft.py` is Chronos-2 fine-tuned by LoRA, on the prices only. It forecasts as `chronos2.py` does, with the adapter of the experiment of the day, which `models/finetune.py` saved. It loads the base weights at the pinned revision and merges the adapter into them, and a missing adapter folder is refused. The two zero-shot modules load their weights from Hugging Face.
- `features/builder.py` builds the features of one delivery day from the cut inputs. `lgbm.py` calls it inside the backtest.
- The quantile model, `LgbmQuantileModel` in `lgbm.py`, has `fit` and `predict_quantiles` and no `predict`. Only `quantiles.py` uses it.
- The two Chronos-2 wrappers, `chronos2.py` and `chronos2_cov.py`, also have `predict_quantiles`, and `chronos2_ft.py` inherits it from `chronos2.py`. Only `zero_shot_quantiles.py` calls it. That command takes an entry of the family `chronos2` or `chronos2_cov` only, so it makes no quantiles of `chronos2_ft.py`.

**Forecasts and results.** The backtest and the two quantile commands write their forecasts and the actual price of every market time unit to the forecasts folder, which is not in git. They write their rows to the CSV files under `reports/results`, which are in git. The backtest writes `backtest_core.csv` and `daily_core.csv`. The two quantile commands, `quantiles.py` and `zero_shot_quantiles.py`, both add their rows to `quantile_core.csv`. The fine-tune command, `models/finetune.py`, writes no forecast. A real fit adds one row of its training cost to `reports/results/finetune_core.csv`. That file does not exist before the first fit, so the box does not name it yet.

**4. Compare.** The eight commands of this step run no model. `tables.py` prints the results table. `firmness.py` prints how firm a choice between settings is. Both write no file. `comparison.py` writes `reports/results/comparison_core.md`. `comparison_figures.py` writes two PNG files to `reports/figures`. The other four commands take a split, the validation or the test days. `significance.py` runs the Diebold-Mariano test of every pair of models. It reads `daily_core.csv` and writes one CSV file and one Markdown file per split to `reports/results`. `slices.py` cuts the absolute errors into slices: spike, negative price, weekend, holiday and hour of the day. It reads the forecast files and the price column of the modelling tables, and writes one CSV file and one Markdown file per split to `reports/results`. `diagnostic_figures.py` reads the two CSV files of a split that these two commands wrote. It writes three PNG files per split to `reports/figures`: one heat map of the significance test and one bar chart of the slices per experiment. `widening.py` measures on the validation days how far the LightGBM intervals must be widened, from the saved quantile forecasts and the naive rows of `backtest_core.csv`, and writes `reports/results/widening_core.csv`. On the test days it reads that file. On both it adds the rows of the widened intervals to `quantile_core.csv` and saves their forecasts in the forecasts folder.

**5. Daily update.** `live/update.py` is one command, `python -m epf.live.update`, and a person starts it by hand. It forecasts delivery day D, which is tomorrow by the clock of the market time zone, for every zone of the config. It asks ENTSO-E for a short window of days before D: the prices before D, and the load forecast and the wind and solar forecast through the end of D. The window is as long as the context of the model that the config key `live.model` names, the frozen Chronos-2 setting with covariates. The leakage rule is that of the backtest. Every model input comes from `evaluation/cutoff.py`, and no price of D is saved or handed to the model. An empty price before D is filled in memory with the price of the same wall-clock time in market time 7 days before, the lag of the seasonal naive forecast in the config, never from a filled value and never at or after 00:00 of D. The downloads on disk keep the gap, and a price that cannot be filled moves the start of the context to the day after it. The fill is an assumption: the model reads a filled value as if it were a price, and no forecast of the backtest was made with a filled price. The model gives its quantile forecasts on the hourly table and on the 15-minute table. The job writes under the folder of the config key `live` only. It adds no results row and writes no folder of the frozen snapshot. A request error stops the whole job with one line, before any forecast.

**Live files.** The update job writes three kinds of file to the live folder, which is not in git: the downloads of the run, one file per dataset and zone, the sorted quantile forecasts of D, one file per zone and table, and `status.csv`, one file per table with one row per zone. The forecast files and the `status.csv` of a table lie in the same folder, `forecasts/{model}/{H|Q}/{D}/`. A second run for the same D replaces the downloads, `status.csv` and every forecast file that it makes. The job deletes no file. The dashboard reads this folder, and none of the steps 1 to 4 does.

**6. Dashboard.** `dashboard/app.py` is a Streamlit page, started by hand with `python -m streamlit run src/epf/dashboard/app.py`. It shows every zone of the config alike, by the name of its country and, for a zone that shares its country, two main cities, and a map under the zone picker picks a zone by a click on a city. The tab Next day shows the newest forecast of the daily update, with the status of its run. The tab Saved days shows a saved forecast of the backtest beside the actual price. Both tabs show the bands of the saved quantiles, the cheapest hours of the forecast and the measured coverage of the bands. The page reads the live files, the saved forecasts in the forecasts folder and the quantile results file under `reports/results`. It writes no file, starts no download, runs no model and scores nothing. The browser fetches the tiles of the map from CARTO, outside the laptop, and no box shows them (DECISIONS entry 166).

**Explore (EDA).** This is a side branch. It reads the modelling tables, and no later step reads what it writes. The two EDA commands keep the train days and write PNG files to `reports/figures`. The two notebooks call the same functions. `features/build.py` builds the LightGBM features for every day of every table, prints the counts and saves the frames, so that a person can look at them. The backtest never reads these saved frames.

## What the picture leaves out

The picture shows the main path of the data. It leaves these out:

- `src/epf/architecture.py` has a `__main__` guard and is not a box. It writes this page's Mermaid block and `docs/architecture.png`, and it is no step of the pipeline.
- Every command reads the config. The arrow is drawn once, to the first step. `config/approved_gaps.yaml` stands in the config box, and only the build reads it.
- The two data checks also write. `scripts/check_coverage.py` downloads through the raw folder and writes `docs/coverage_gate.md`. `src/epf/data/crosscheck_prices.py` saves the Energy-Charts prices in the raw folder and writes `docs/price_crosscheck.md`, for the zones whose Energy-Charts prices have an open licence. It writes a second report under `data/local/`, for the zones whose prices are for private use only. That file is not in git.
- The build reads the modelling tables back to validate them. Only the write is drawn.
- `scripts/finetune_trial.py` writes its checkpoints to the folder of the config key `finetune_trial`, `data/finetune_trial`, which git ignores. No box shows that folder, because no step reads it. The script loads Chronos-2 through `models/chronos2.py` and reads the modelling tables through `evaluation/backtest.py`.
- `src/epf/models/finetune.py` writes the LoRA adapter of each experiment to the folder of the config key `finetuned`, `data/finetuned`, where the two adapters of `chronos2_ft_84` are committed and everything else is ignored (DECISIONS entry 147), and its smoke fit to `data/finetune_trial/smoke`. No box shows `data/finetuned`. The backtest reads it through `models/chronos2_ft.py`, and the arrow from that folder to step 3 is not drawn.
- `zero_shot_quantiles.py` also reads the saved point forecasts of its setting in the forecasts folder. The arrow from Forecasts and results back to step 3 is not drawn. It imports from `quantiles.py` and `backtest.py` in step 3, from `cutoff.py`, `chronos2.py`, `chronos2_cov.py` and `lgbm.py` in the module box, and from the helper modules `config.py`, `data/splits.py` and `evaluation/results.py`.
- In step 4, `firmness.py`, `comparison_figures.py` and `slices.py` also read the forecast files. `firmness.py` and `slices.py` read the price column of the modelling tables: `firmness.py` to check the actual prices in the forecast files, `slices.py` to find the spike and the negative prices. The arrow from the modelling tables to step 4 is not drawn. `diagnostic_figures.py` reads only the two CSV files of a split that `significance.py` and `slices.py` wrote. They stand in the box Comparison files, and the arrow from that box back to step 4 is not drawn.
- `widening.py` reads the saved LightGBM quantile forecasts and `backtest_core.csv`, and writes rows to `quantile_core.csv` and forecast files, all in the box Forecasts and results. Only the arrow into Comparison files is drawn. It imports from `quantiles.py`, `backtest.py`, `tables.py`, `metrics.py` and `results.py`, and takes the name of the reference model from `models/naive.py`.
- `features/build.py` stands in the Explore box and imports `features/builder.py`, the leakage rule and parts of `evaluation/backtest.py`. The arrows of the module box are drawn to the backtest and to the daily update only.
- Inside the module box, the model modules and `features/builder.py` import the leakage rule, `lgbm.py` imports `features/builder.py`, and `features/builder.py` imports `source_times` from `models/naive.py`. `chronos2_cov.py` imports `chronos2.py`, `zero_shot.py` and `features/builder.py`. `chronos2_ft.py` imports `chronos2.py`, `zero_shot.py` and the leakage rule.
- `evaluation/backtest.py` and `evaluation/quantiles.py` also import `feature_settings` from `features/builder.py`. With it they read the feature settings from the config. `backtest.py` hands them to the LightGBM model and to Chronos-2 with covariates. `quantiles.py` hands them to the LightGBM quantile model.
- The commands of step 4 also import from the backtest and from each other. `tables.py` and `firmness.py` import from `backtest.py`. `firmness.py` imports from `tables.py` and takes the name of the reference model from `models/naive.py`. `comparison.py` imports from `tables.py`, `backtest.py` and `firmness.py`. `comparison_figures.py` imports from these three and from `comparison.py`. `significance.py` imports from `backtest.py`, `firmness.py`, `tables.py` and `results.py`. `slices.py` imports from `backtest.py`, `firmness.py` and `tables.py`, and the two flag functions `spike_flags` and `negative_flags` from `eda/price_stats.py`. `diagnostic_figures.py` imports its plot functions from `diagnostic_plots.py`, and imports from `significance.py`, `slices.py`, `backtest.py`, `firmness.py`, `comparison_plots.py` and `results.py`.
- The two EDA commands, `evaluation/backtest.py` and `live/tables.py`, the helper module of the daily update, also import the table names from `data/validate.py`. The backtest imports the path of a table from it too.
- `data/clean.py` also imports two names from `data/download_weather.py`: the name of the weather dataset and the name of its run column.
- `scripts/check_coverage.py` downloads with the fetch functions of `data/download_prices.py` and `data/download_forecasts.py`. It reaches them through the helper module `data/coverage_gate.py`.
- The helper modules are not boxes: `config.py` and `seed.py`, in `data/` the modules `market_time.py`, `resolution.py`, `splits.py`, `entsoe_api.py`, `entsoe_cache.py`, `coverage_gate.py` and `download_energy_charts.py`, in `eda/` the modules `price_stats.py`, `price_plots.py`, `driver_stats.py`, `spread_stats.py` and `driver_plots.py`, then `features/holiday_calendar.py`, and in `evaluation/` the modules `metrics.py`, `results.py`, `comparison_plots.py` and `diagnostic_plots.py`. The helper modules of the daily update are `src/epf/live/window.py`, the time functions of the job, `src/epf/live/tables.py`, the live download and the live tables, and `src/epf/live/fill.py`, which fills an empty live price from the same wall-clock time 7 days before. The helper modules of the dashboard are `src/epf/dashboard/loaders.py`, which reads the saved files, `src/epf/dashboard/charts.py`, which draws the chart, `src/epf/dashboard/cheapest.py`, which picks the cheapest market time units and sums up the day, `src/epf/dashboard/zones.py`, which names the zones and builds the zone map from the config, `src/epf/dashboard/words.py`, which gives the plain names of the models and the inputs and writes out days, periods, counts and prices, and `src/epf/dashboard/status.py`, which reads the status row of a run and gives the lines on its age, its inputs, the ranges and an unusual day.
- The helper module `live/tables.py` of the daily update downloads with the fetch functions of `data/download_prices.py` and `data/download_forecasts.py` in step 1, and builds its tables with functions of `data/clean.py` and `data/build_dataset.py` in step 2. `live/update.py` itself also imports from `data/clean.py` in step 2 and from `evaluation/backtest.py` and `evaluation/quantiles.py` in step 3. It takes the name of the seasonal naive model from `models/naive.py` in the module box, to read its lag from the config, and its helper module `live/fill.py` imports `source_times` from the same module. The update reads no file that these steps wrote, so no arrow from them to step 5 is drawn.
- `dashboard/app.py` imports names and colours from `data/splits.py`, `evaluation/backtest.py`, `evaluation/firmness.py`, `evaluation/comparison_plots.py` and `eda/price_plots.py`, and nothing from `live/`. Its helper module `dashboard/status.py` imports the column names of the status file from `live/tables.py`. The helper modules also import from `evaluation/`, `data/`, `eda/` and `live/`. Only the two reads of the page are drawn.

## Draw it again

```
.venv\Scripts\python -m epf.architecture
```

The command reads the config for the folder names, writes the Mermaid block between the two marker lines of this page and draws `docs/architecture.png`. It runs no model and opens no data file. The text outside the two marker lines is written by hand and the command does not change it.

To change the diagram, change `NODES`, `EDGES` or `POSITIONS` in `src/epf/architecture.py` and run the command. A box of the PNG is placed by its column and row in `POSITIONS`. Mermaid places its boxes itself. When a file is added to a box, add it to the table of this page too. A test fails until the page names it.
