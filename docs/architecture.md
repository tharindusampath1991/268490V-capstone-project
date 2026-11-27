# Architecture

This page shows how the code of the repo fits together: the commands, the modules they import and the files they read and write.

![Architecture](architecture.png)

The same diagram as Mermaid text. GitHub draws it as a picture.

<!-- diagram:start -->
```mermaid
flowchart LR
    config[/"Config<br/>config/config.yaml<br/>zones, dates, folders, models.<br/>Every command reads it."/]
    downloads["Download commands<br/>data/download_prices.py<br/>data/download_forecasts.py<br/>data/download_actual_load.py<br/>data/download_weather.py<br/>call ENTSO-E and Open-Meteo"]
    raw[("Raw downloads<br/>data/raw<br/>one Parquet file per dataset,<br/>zone and year")]
    checks["Data checks<br/>scripts/check_coverage.py<br/>calls ENTSO-E<br/>data/crosscheck_prices.py<br/>calls Energy-Charts"]
    check_reports[/"Check reports<br/>docs/coverage_gate.md<br/>docs/price_crosscheck.md"/]
    approved_gaps[/"Approved gaps<br/>config/approved_gaps.yaml<br/>the columns and empty values<br/>that each table may have"/]
    build["Build<br/>data/build_dataset.py<br/>data/clean.py<br/>data/validate.py<br/>cleans, writes, validates"]
    processed[("Modelling tables<br/>data/processed<br/>hourly, quarter_hour and<br/>weather, one file per zone")]
    eda["EDA figures<br/>eda/price_figures.py<br/>eda/driver_figures.py<br/>train days only"]
    figures[("Figures<br/>reports/figures<br/>PNG files")]
    features["Feature command<br/>features/build.py<br/>prints the counts and<br/>saves a copy of the frames"]
    feature_frames[("Feature frames<br/>data/features<br/>for inspection. The backtest<br/>never reads them.")]
    cutoff[["Leakage rule<br/>evaluation/cutoff.py<br/>what a model may see for<br/>one delivery day"]]
    backtest["Backtest<br/>evaluation/backtest.py<br/>evaluation/quantiles.py<br/>one forecast per zone and<br/>delivery day"]
    models[["Models<br/>models/naive.py, stats.py,<br/>lgbm.py, chronos2.py,<br/>timesfm25.py, zero_shot.py<br/>weights from Hugging Face"]]
    builder[["Feature builder<br/>features/builder.py<br/>the features of one<br/>delivery day"]]
    forecasts[("Forecasts<br/>data/forecasts<br/>forecast and actual price<br/>per market time unit")]
    results[("Results files<br/>reports/results/<br/>backtest_core.csv<br/>daily_core.csv<br/>quantile_core.csv")]
    firmness["Firmness<br/>evaluation/firmness.py<br/>prints, writes no file"]
    comparison_figures["Comparison figures<br/>evaluation/<br/>comparison_figures.py"]
    tables["Results table<br/>evaluation/tables.py<br/>prints, writes no file"]
    comparison["Comparison<br/>evaluation/comparison.py"]
    comparison_file[/"Comparison file<br/>reports/results/<br/>comparison_core.md"/]
    architecture["Architecture<br/>architecture.py<br/>writes both pictures"]
    architecture_doc[/"This diagram<br/>docs/architecture.md<br/>docs/architecture.png"/]
    config --> downloads
    downloads --> raw
    raw --> checks
    checks --> raw
    checks --> check_reports
    raw --> build
    approved_gaps --> build
    build --> processed
    processed --> eda
    eda --> figures
    processed --> features
    builder --> features
    features --> feature_frames
    processed --> backtest
    cutoff -->|"cut inputs"| backtest
    builder -->|"features"| models
    models -->|"forecast"| backtest
    backtest --> forecasts
    backtest --> results
    forecasts --> firmness
    results --> firmness
    forecasts --> comparison_figures
    results --> comparison_figures
    comparison_figures --> figures
    results --> tables
    results --> comparison
    comparison --> comparison_file
    architecture --> architecture_doc
```
<!-- diagram:end -->

Both pictures come from one source: the lists `NODES` and `EDGES` in `src/epf/architecture.py`. Neither picture is edited by hand. `tests/test_architecture.py` checks the boxes of `NODES` against the files of the repo and the arrows of `EDGES` against the boxes, and it checks that the Mermaid block above is the one the two lists give.

## How to read it

There are four kinds of box.

| Kind | What it is | In the PNG | In Mermaid |
|---|---|---|---|
| command | Modules with a `__main__` guard. They are run from the command line. | Square corners, filled blue | Rectangle |
| module | Code that a command imports. | Square corners, blue edge, no fill | Rectangle with double sides |
| data | A folder or files of data or results. | Round corners, filled orange | Cylinder |
| document | A text file that a person reads or writes. | Round corners, orange edge, no fill | Parallelogram |

- An arrow into a data or document box is a write.
- An arrow out of a data or document box is a read.
- An arrow out of a module box points to the code that imports it.
- The data checks read the raw downloads and write into them. In the PNG these two arrows lie on one line with a head at each end.

A box can stand for several files of one step. Its label names each of them. A module path in a label is written from `src/epf/`.

The four folders under `data/` are not in git. `NODES` names each of them by its key under `paths` in the config, and the label shows the value of that key.

The zones are not boxes. Every command takes the zones from the config and treats all seven alike.

An outside service is not a box either. The label of the box that calls it names it: ENTSO-E, Open-Meteo, Energy-Charts and Hugging Face.

## The layers, from left to right

**Config.** `config/config.yaml` holds the zones, the dates, the folders, the splits and the settings of every model. Every command reads it.

**Download commands.** Four commands fill the raw folder. Three of them call ENTSO-E: the prices, the day-ahead load, wind and solar forecasts, and the actual load. The fourth calls Open-Meteo for archived weather forecast runs. Each saves one Parquet file per dataset, zone and year. A file that is already saved for the same query is read from disk and not downloaded again.

**Data checks.** `scripts/check_coverage.py` downloads the ENTSO-E series through the same raw folder, measures how much of each series exists per zone and year, and writes `docs/coverage_gate.md`. `data/crosscheck_prices.py` reads the saved ENTSO-E prices, saves the Energy-Charts prices beside them in the raw folder, and compares the two. It writes the result to `docs/price_crosscheck.md` for the zones whose Energy-Charts prices have an open licence. An Energy-Charts price never goes into a table.

**Build.** `data/build_dataset.py` cleans the raw downloads with the functions of `data/clean.py`, writes the modelling tables and checks them with `data/validate.py`. The check compares the columns and the empty values of every table with `config/approved_gaps.yaml`. The build ends with an error when a count differs. `clean.py` and `validate.py` can also run alone. They write no table then.

**Modelling tables.** Three tables per zone: `hourly` for experiment H, `quarter_hour` for experiment Q, and `weather`. The index is UTC. Gaps stay empty. No command to the right of this box reads the raw downloads.

**EDA figures.** The two commands read the tables, keep the train days and write PNG files to `reports/figures`. The two notebooks call the same functions.

**Backtest.** `evaluation/backtest.py` makes one forecast per zone and delivery day and scores it. `evaluation/quantiles.py` does the same for the quantile forecasts of one model setting, with the functions of the backtest. The command reads the table of a zone once. For every delivery day the loop cuts it with the leakage rule and hands the result to the model. The actual prices of the day stay in the loop until the model has answered.

**Leakage rule.** `evaluation/cutoff.py` decides what a model may see for delivery day D: prices through D-1, day-ahead forecasts through D, actual load through D-2, and weather only from a run that started early enough. A model receives the cut inputs and nothing else.

**Models.** Every model of the backtest command has the same two methods, `fit` and `predict`. The quantile model, `LgbmQuantileModel` in `lgbm.py`, has `fit` and `predict_quantiles` and no `predict`. Only `evaluation/quantiles.py` uses it. `naive.py` is the reference. `stats.py` holds the statistical models. `lgbm.py` builds its training rows with the feature builder. `chronos2.py` and `timesfm25.py` are the two zero-shot models, and `zero_shot.py` holds what both share. The two zero-shot modules load their weights from Hugging Face.

**Feature builder and feature command.** `features/builder.py` builds the features of one delivery day from the cut inputs. `lgbm.py` calls it inside the backtest. `features/build.py` calls it for every day of every table, prints the counts and saves the frames for inspection. The backtest never reads these saved frames.

**Forecasts and results files.** The backtest and the quantile command write the forecast and the actual price of every market time unit to the forecasts folder, which is not in git. They write their rows to the CSV files under `reports/results`, which are in git: `backtest_core.csv` and `daily_core.csv` from the backtest, `quantile_core.csv` from the quantile command.

**Commands that read the results.** They run no model. `evaluation/tables.py` prints the results table. `evaluation/firmness.py` prints how firm a choice between settings is, from the results files and the forecast files. Both write no file. `evaluation/comparison.py` writes `reports/results/comparison_core.md`. `evaluation/comparison_figures.py` reads the results files and the forecast files and writes two PNG files to `reports/figures`.

**Architecture.** `architecture.py` writes this page's Mermaid block and `docs/architecture.png`.

## What the picture leaves out

The picture shows the main reads, writes and imports. It leaves these out:

- Every command reads the config. The arrow is drawn once, to the download commands.
- `evaluation/firmness.py` also reads the price column of the modelling tables, to check the actual prices in the forecast files.
- The build reads the modelling tables back to validate them. Only the write is drawn.
- The model modules, `features/builder.py` and `features/build.py` also import the leakage rule, because they work on its cut inputs. The arrow is drawn once, to the backtest.
- `evaluation/backtest.py` and `evaluation/quantiles.py` also import `feature_settings` from `features/builder.py`. With it they read the feature settings from the config and hand them to the LightGBM model. The arrow is not drawn, because a straight arrow from the feature builder to the backtest would run through the Models box.
- `features/builder.py` also imports `source_times` from `models/naive.py`. It lines up a lag with the same time some days before. This import runs against the drawn arrow from the feature builder to the models.
- `evaluation/firmness.py` also imports `SeasonalNaive` from `models/naive.py`, for the name of the reference model.
- The commands that read the results also import from the backtest and from each other. `tables.py` and `firmness.py` import from `backtest.py`. `firmness.py` imports from `tables.py`. `comparison.py` imports from `tables.py`, `backtest.py` and `firmness.py`. `comparison_figures.py` imports from these three and from `comparison.py`.
- `features/build.py` also imports from `evaluation/backtest.py`: the dictionary `EXPERIMENTS`, and the functions that read a table, the weather table and the holiday dates.
- The two EDA commands and `evaluation/backtest.py` also import the table names from `data/validate.py`. The backtest imports the path of a table from it too.
- `data/clean.py` also imports two names from `data/download_weather.py`: the name of the weather dataset and the name of its run column.
- `scripts/check_coverage.py` downloads with the fetch functions of `data/download_prices.py` and `data/download_forecasts.py`. It reaches them through the helper module `data/coverage_gate.py`.
- `data/crosscheck_prices.py` also writes a second report under `data/local/`, for the zones whose Energy-Charts prices are for private use only. That file is not in git.
- The helper modules are not boxes, and an import of a helper module or by one is not drawn: `config.py` and `seed.py`, in `data/` the modules `market_time.py`, `resolution.py`, `splits.py`, `entsoe_api.py`, `entsoe_cache.py`, `coverage_gate.py` and `download_energy_charts.py`, in `eda/` the modules `price_stats.py`, `price_plots.py`, `driver_stats.py`, `spread_stats.py` and `driver_plots.py`, then `features/holiday_calendar.py`, and in `evaluation/` the modules `metrics.py`, `results.py` and `comparison_plots.py`.
- The dashboard is not built yet, so it has no box.

## Draw it again

```
.venv\Scripts\python -m epf.architecture
```

The command reads the config for the folder names, writes the Mermaid block between the two marker lines of this page and draws `docs/architecture.png`. It runs no model and opens no data file. The text outside the two marker lines is written by hand and the command does not change it.

To change the diagram, change `NODES`, `EDGES` or `POSITIONS` in `src/epf/architecture.py` and run the command. A box of the PNG is placed by its column and row in `POSITIONS`. Mermaid places its boxes itself.
