# PROJECT_CONTEXT — CS5998 Capstone

Owner: A A T Sampath (268490V) · Last updated: 2026-12-20

## 0. Snapshot

| Item | Value |
|---|---|
| Module | CS5998 Capstone, MSc Data Science & AI, University of Moratuwa. 6 credits, individual |
| Title | Forecasting Next Day Electricity Prices in Europe with Time Series Foundation Models |
| Repo | https://github.com/tharindusampath1991/268490V-capstone-project (public) |
| Status on 19 Nov 2026 | M1 approved as submitted. ENTSO-E token in hand. No code yet. Roughly week 6 of 12 |
| Status on 24 Nov 2026 | Data pipeline built through preprocessing for all 7 zones: downloads, cleaning, validation and the modelling tables. `DATA_END` is frozen at 2026-11-19 (§4). EDA 1 is done: prices of the seven core zones on train days, six figures and `notebooks/01_eda_prices.ipynb`. EDA 2 is done: the price against the load, wind and solar forecast, the 15-minute prices, the high-price period and holidays for the seven core zones, and one section that compares the Swedish zones with each other, seven figures and `notebooks/01_eda_drivers.ipynb`. The backtest harness, the metrics and the seasonal naive forecast are done, with the leakage tests. The naive forecast is scored on the validation and the test days for all 7 zones on experiments H and Q, by owner decision (DECISIONS entry 50). The results of all seven zones are in `backtest_core.csv` and `daily_core.csv` under `reports/results/`. SARIMA or ETS is not started (§9) |
| Status on 25 Nov 2026 | The statistical baseline is done for all 7 zones. `statsforecast` 2.1.1 is pinned. AutoARIMA, AutoETS and MSTL run through the same backtest from `src/epf/models/stats.py`, on the price history only. 15 settings were compared on the validation days of experiment H, and by a rule fixed before the runs the winner is `mstl_182`: MSTL with a daily and a weekly season on 182 days of history (DECISIONS entries 62 to 65). Its mean relative MAE over the seven zones is 0.6887 on validation. The three best settings are a tie inside the noise. `mstl_182` was also scored on experiment Q validation (0.6831, entry 66) and once on the test days by owner decision: 0.5666 on H and 0.5691 on Q (entry 67). The lower test values come from a naive forecast that was much worse in the autumn. All rows are in `backtest_core.csv` and `daily_core.csv`. On 26 Nov 2026 I confirmed that `mstl_182` stays the baseline, and every measurement of the comparison, with the run times, was collected in `docs/MODEL_NOTES.md` (entry 68). LightGBM is not started (§9) |
| Status on 26 Nov 2026 | The LightGBM feature builder is done for all 7 zones on experiments H and Q, one day early. `src/epf/features/builder.py` builds each delivery day from inputs cut by `cutoff.py`, and `python -m epf.features.build` builds, prints and saves the frames: 28 features on the hourly table and 29 on the 15-minute table, in seven groups switched in the config (DECISIONS entries 69 to 80). I chose the features after measurements on train days, which are in `docs/MODEL_NOTES.md`. By my decision of the same day weather features are built too, with a fourth cut by run time in `cutoff.py`, and the backtest hands the weather table to every model (entries 78 and 80) |
| Status on 26 Nov 2026, LightGBM | LightGBM is done for all 7 zones on experiments H and Q, two days early. `lightgbm` 4.7.0 is pinned and used through its native API, without scikit-learn (DECISIONS entry 84). `src/epf/models/lgbm.py` runs through the same backtest and builds the training rows of every fit from the cut inputs (entry 85). 11 settings were compared on the validation days of experiment H, and by a rule fixed before the runs the winner is `lgbm_load_826_slow`: the price, calendar, load, wind and solar forecast features and actual load at D-2, with 400 trees at a learning rate of 0.025, on a moving window of 826 days (entries 86 to 88). Its mean relative MAE over the seven zones is 0.5316 on validation, against 0.6887 for `mstl_182`. The four best settings are a tie inside the noise. It was also scored on experiment Q validation (0.5782, entry 89) and once on the test days by owner decision: 0.4716 on H and 0.4792 on Q (entry 90). Quantile forecasts at five levels were scored on the validation days, and their intervals are too narrow in every zone (entry 91). The results table and the firmness analysis are commands of the repo (entry 83). All rows are in `backtest_core.csv`, `daily_core.csv` and `quantile_core.csv`, and the measurements are in `docs/MODEL_NOTES.md`. The documents were finished on 27 Nov 2026. Chronos-2 and TimesFM 2.5 are not started (§9) |
| Status on 27 Nov 2026 | Chronos-2 and TimesFM 2.5 zero-shot are done for all 7 zones on experiments H and Q, two days early. `torch` 2.15.0 in its CPU build, `chronos-forecasting` 2.3.2 and `timesfm` 3.0.2 are pinned, and the two model revisions are pinned in the config under `foundation_models` (DECISIONS entries 92 and 93). `src/epf/models/chronos2.py` and `timesfm25.py` run through the same backtest. They read the price history only and fit nothing. A context is given in days, and the point forecast of both is the median (entries 94 to 96). Four context lengths per model, 14, 28, 56 and 84 days, were compared on the validation days of experiment H by a rule fixed before the runs. The frozen settings are `chronos2_84` and `timesfm25_84` (entries 97 and 98). Mean relative MAE over the seven zones on validation: Chronos-2 0.5551 on H and 0.5837 on Q, TimesFM 0.6298 and 0.6440, against 0.5316 and 0.5782 for `lgbm_load_826_slow` and 0.6887 and 0.6831 for `mstl_182` (entry 99). The three longer contexts of each model are a tie inside the noise, and Chronos-2 against LightGBM is not settled on these 60 days. By my yes of the same day each frozen setting was then scored once on the test days: Chronos-2 0.5080 on H and 0.5382 on Q, TimesFM 0.5390 and 0.5646, against 0.4716 and 0.4792 for `lgbm_load_826_slow` and 0.5666 and 0.5691 for `mstl_182` (entry 101). The order of the four models is the same as on the validation days. Entries 92 to 100 were written as proposed entries, and I approved them on 2026-11-27 after a second validation (entry 102). The measurements are in `docs/MODEL_NOTES.md`. Comparison tables and plots and the architecture diagram are next (§9) |
| Status on 27 Nov 2026, comparison | The comparison tables, the two comparison figures and the architecture diagram are done for all 7 zones, three days early. `python -m epf.evaluation.comparison` writes `reports/results/comparison_core.md`: the relative MAE of the five models under `backtest.test_models` per zone, for experiments H and Q on the validation and the test days, their cost and four notes (DECISIONS entries 103 and 104). The `tables` command takes `--models` for this. `python -m epf.evaluation.comparison_figures` writes two figures to `reports/figures/`: the relative MAE by zone and model, and the actual price with the five forecasts over the week 2026-08-24 to 2026-08-30 on experiment H. That week is the first whole week from Monday to Sunday inside the test days, by a rule that I fixed before any forecast file was opened (entry 105). `python -m epf.architecture` writes the Mermaid block of `docs/architecture.md` and `docs/architecture.png` from the lists `NODES` and `EDGES` in `src/epf/architecture.py` (entry 106). No model was run and no results row changed. The order of the four models is the same in all four tables. No bootstrap was run on the test days, so the gaps there have no interval. I decided the comparison command and its file, the optional `--models` on the `tables` command, the two figures and no more, the week rule, and the one module of the diagram. The other parts of entries 103 to 106 are proposed and wait for my decision. The measurements are in `docs/MODEL_NOTES.md`, "Model comparison". README run steps, the fresh-clone run and the demo script are next (§9) |
| Status on 30 Nov 2026 | README run steps, the fresh-clone run and the demo script are done for all 7 zones, one day early. README has a section "Run it from a clone" with 17 steps from `git clone` to the comparison file, each with what it needs and about how long it takes, and a section "Demo video" without a link. `docs/demo_script.md` holds the script of the video: six blocks for the six slots of §12, 5 minutes 45 seconds in total, with the spoken text, its word count and the source of every number. On 30 Nov 2026 a fresh clone of commit `372653a`, made from the local repo folder, ran the README steps as written: the venv, the install and pytest, with 1150 passed. With the raw files and the forecast files copied in, it then ran the build, both validation tables, the comparison command, the comparison figures, the architecture command and the naive validation backtest. Every command passed. The 21 built tables equal those of the working repo, and git listed no changed tracked file before the naive backtest. No clone from GitHub, no download, no run on the test days and no other model run was made from the clone. A trial clone on 29 Nov had shown that git lists `comparison_core.md` and `docs/architecture.md` as changed in a Windows clone, with an empty diff. By my decision a `.gitattributes` now gives these two files LF line ends (DECISIONS entry 108). The 23 proposed parts of entries 83 to 86, 91 and 103 to 106 are recorded as approved on 29 Nov 2026, from my words "go ahead with further steps" (entry 107). I have not yet confirmed that the Mermaid block of `docs/architecture.md` renders. I approved the three parts of entry 109, on the README path and the demo script, on 30 Nov 2026 and closed the row (entry 110). Recording the demo video is next (§9) |
| Status on 30 Nov 2026, diagram and M2 document | By my request of 30 Nov 2026 the architecture diagram is simpler. It has 12 boxes and 11 arrows in place of 25 and 28: the four steps download, build, backtest and compare, the files between them, and the EDA as a side branch. Both pictures still come from `NODES` and `EDGES`, and `docs/architecture.md` now lists the files of every box (DECISIONS entry 111). README, CLAUDE.md and slot 2 of `docs/demo_script.md` follow the new picture. Slot 2 still has 130 spoken words. I asked for the simpler picture and for the documents to follow it. The other parts of entry 111 are proposed and wait for my decision. The M2 document is written as `reports/m2/M2_Technical_Checkpoint_268490V.docx` and `.pdf`, 10 pages, with the new diagram as Figure 1. Its row for the demo video has no link yet. No model was run and no results row changed |
| Status on 18 Dec 2026 | M2 is submitted with a demo video, as I confirmed on 18 Dec 2026. The date of the submission and the link of the video are not recorded in the repo yet. No commit and no PROGRESS row exists from 1 Dec to 17 Dec 2026. On 18 Dec the repo was audited against the Student Guide and this file, and the plan to the final submission was written: `docs/M3_PLAN.md`. It holds the audit table, the pre-flight results, six day rows from Fri 18 Dec to Wed 23 Dec 2026, the open decisions and the risks. The pre-flight passed: local `main` is level with `origin/main` at `04928e6`, `pip check` found no broken requirement, pytest printed `1152 passed`, the data folders and the two weight caches are present. The laptop has no GPU that torch can use, and `streamlit` and `peft` are not installed. No M3 code exists yet: no Chronos-2 with covariates, no fine-tune, no Diebold-Mariano test, no error slices beyond the hour of day, no wider intervals, no dashboard, no daily update job and no final report. I decided on 18 Dec that no item of the locked scope is cut. The M1 document and the Milestone 1 definition PDF were not at hand, so the requirement list rests on the Student Guide and on §1, §2, §6 and §10 of this file. The deadline and the smallest complete form of each item stand in DECISIONS entries 112 and 113. On the same day I answered the decisions D1 to D7 of the plan (entry 114): 23 Dec stays and I submit alone, the smallest forms are approved, the documents record that M2 is submitted and no date or link, `reports/m2/` stays untracked, the Diebold-Mariano test and the error slices may read the saved test-day files once each, the p-value comes from `math.erfc`, the format of the final report comes from me later and until then every day records its material in the repo, and the five parts of entry 111 are approved. No model was run and no results row changed |
| Status on 18 Dec 2026, day 1 of M3 | The row of Fri 18 Dec closed on the same day. README lines 5 and 56 now say that M2 is submitted, with no date and no link. `reports/m3/report_record.md` is the record for the final report, with twelve numbered parts and Appendix A, the eight items of the reproducibility checklist. Two new commands cover the five models under `backtest.test_models` for all 7 zones on experiments H and Q. `python -m epf.evaluation.significance` reads `daily_core.csv` and runs the Diebold-Mariano test of every pair of the five models per experiment and zone: the absolute error summed over each day, two-sided, the p-value from `math.erfc`. `python -m epf.evaluation.slices` reads the forecast files and the processed prices and gives the MAE and the relative MAE on the slices all, spike, negative price, weekend, holiday and each hour of the day. Each writes a CSV file and a Markdown file per split to `reports/results/`, and all of them are committed. By my request of the same day a third command, `python -m epf.evaluation.diagnostic_figures`, draws a p-value heat map and a slices bar chart per experiment: three PNG files per split in `reports/figures/`. The three commands run no model, and a second run writes the same bytes. Run times: 1.8 seconds on the validation days and 2.0 on the test days for the significance command, 2.3 and 2.5 for the slices, 3.0 and 3.4 for the figures. On my go of the same day the significance and the slices command each read the test days once. Neither is run there again without asking. The diagram and `docs/architecture.md` name the three commands and their files. The measurements are in `docs/MODEL_NOTES.md`, "Significance test and error slices". The five entries 115 to 119 of `docs/DECISIONS.md` are proposed and wait for my decision: the Diebold-Mariano test, the error slices, the result files, the two diagnostic figures, and the record with the README text. No model was run. The row of Sat 19 Dec is next: Chronos-2 with covariates, better intervals and a short timing trial of the fine-tune. The decisions D8 to D12 of `docs/M3_PLAN.md` §7 wait for me before it starts |
| Status on 19 Dec 2026, day 2 of M3 | The row of Sat 19 Dec closed on the same day. At the start I answered D8 to D12 of `docs/M3_PLAN.md` §7, approved entries 115 to 119, and picked 13 design points (DECISIONS entry 120). New code: a second list, `backtest.new_test_models`, that also opens the test days (entry 121). `peft` 0.22.0 is pinned after a scratch venv and a tiny LoRA fit (entry 122). `scripts/finetune_trial.py` is the LoRA timing trial (entry 123). `src/epf/models/chronos2_cov.py` is Chronos-2 with covariates, the family `chronos2_cov`, with its leakage tests (entry 124). `python -m epf.evaluation.zero_shot_quantiles` gives the quantiles of a Chronos-2 setting and checks its median against the saved point forecast (entry 129). `python -m epf.evaluation.widening` widens the LightGBM intervals by split conformal prediction and writes `reports/results/widening_core.csv` (entry 131). Fourteen runs were made on the CPU, each once. Every run passed every check in all seven zones on H and Q, 4 per zone and experiment in a backtest run and 5 or 6 in an interval run, and no log printed a FAIL. Validation days: the three covariate candidates had a mean relative MAE of 0.4746, 0.4759 and 0.4760 on H, a tie inside the noise, and by the rule of entry 125 `chronos2_fcst_84` is the frozen setting with covariates (entry 126). It had 0.4912 on Q (entry 127). The price-only LightGBM twin `lgbm_price_826_slow` had 0.6397 on H and 0.6834 on Q, against 0.5316 and 0.5782 for `lgbm_load_826_slow` (entry 128). The Chronos-2 quantiles of `chronos2_84` and `chronos2_fcst_84` passed the median check in all 28 zone-experiments (entry 130), and the widening was measured on the saved LightGBM quantiles of 26 Nov (entry 131). Then entry 132 opened the test days to six names, in one commit, as I answered before the first commit of the day. Six runs scored the test days once each. `chronos2_fcst_84` had 0.3896 on H and 0.4248 on Q (entry 133), and the twin 0.6150 and 0.6153 (entry 134). The H mean of `chronos2_fcst_84` is below 0.42, so the work stopped for a leakage search. A read-only audit found no leak. It could not rule out that an ENTSO-E day-ahead wind or solar value was published after the origin, because those forecasts carry no publication time (entry 133, Limits). I answered "No leak found, go on" (entry 133). Mean coverage of the 50% and the 90% interval on the test days, H then Q: the LightGBM quantiles 0.3321 and 0.6794, 0.3117 and 0.6639. Widened: 0.4085 and 0.8094, 0.4164 and 0.8238. `chronos2_84`: 0.4228 and 0.8275, 0.4176 and 0.8378. `chronos2_fcst_84`: 0.4585 and 0.8714, 0.5068 and 0.8965 (entry 135). The timing trial measured 121.66 seconds per step on H at batch 256 and 52.69 on Q at batch 32. It projected 1000 steps of each to 48.43 hours, above the night of 10 hours, and printed `FAIL: the projection is within the night of 10 hours`. Only the trial stopped, and no fine-tune was started (entry 123). Each task is committed on `main`, and nothing is pushed. The measurements are in `docs/MODEL_NOTES.md`, "Chronos-2 with covariates and the price-only twin" and "Prediction intervals", and `reports/m3/report_record.md` now holds parts 4, 5 and 6.1. Entries 121 to 136 are proposed and wait for my decision, except the parts that I picked on 19 Dec (entry 120), my answer on the one commit of the six names (entry 132), my answer after the audit (entry 133) and the two pins that I picked on 20 Dec (entry 136). Also waiting for me: D13 to D16, first D13, where the fine-tune runs. Run 11, the LightGBM quantiles on the test days, rests on the builder's reading of D11 (entry 135). The row of Sun 20 Dec is next: the LoRA fine-tune and all models in one comparison |
| Status on 20 Dec 2026, day 3 of M3 | The row of Sun 20 Dec closed on the same day. At the start I approved entries 121 to 136 with all their proposed parts and the builder's reading of D11, and answered D13 to D16 (DECISIONS entry 137). D13: the fine-tune runs on the laptop CPU, 200 steps of H at batch 256 and 200 steps of Q at batch 32. D14: one setting and no candidates, price only like `chronos2_84`, 84 days of context, LoRA rank 8, alpha 16 and a learning rate of 1e-5, trained once on the train days of all 7 core zones together, with its own weights for H and for Q. D15: one run on the test days, and a stop for a leakage search if the mean on test H is below 0.42. D16: `backtest.test_models` becomes naive plus 7 models. New code: the family `chronos2_ft` in `src/epf/models/chronos2_ft.py`, which loads the base model at the pinned revision and merges the LoRA adapter of the experiment, with the entry `chronos2_ft_84`, the key `backtest.chronos2_ft_model` and the folder `paths.finetuned`, all committed before any fit (entry 138). The command `python -m epf.models.finetune` fits one experiment on train days only and appends one row to the new committed file `reports/results/finetune_core.csv` (entry 139). The comparison figures take up to seven models beside naive, and the week figure takes its at most four models from `comparison.week_models` (entry 140). The runs, each once on the CPU. A smoke fit of 2 steps on H: 333.73 seconds of training and three passed checks (entry 139). The H fit: 25774.38 seconds of training, 128.87 seconds per step, a peak of 47298 MB and a train loss of 3.0665. The Q fit: 10342.70 seconds, 51.71 seconds per step, a peak of 32080 MB and a train loss of 4.6686. From the start of H to the end of Q took 10 hours 2 minutes 32 seconds. 13 pytest runs, 5 of them full suites, overlapped the H fit, and none overlapped the Q fit (entry 142). Mean relative MAE of `chronos2_ft_84` over the seven zones on the validation days: 0.5528 on H and 0.5796 on Q, against 0.5551 and 0.5837 for `chronos2_84`. The bootstrap on validation H gives `chronos2_84` minus `chronos2_ft_84` as +0.0023 (95% interval -0.0005 to +0.0051), so the gap is not settled. The validation result picks nothing (entry 143). After the validation rows were committed, the test days were opened to `chronos2_ft_84` in its own commit, and it was scored there once: 0.5046 on H and 0.5328 on Q, against 0.5080 and 0.5382 for `chronos2_84`. It is lower than `chronos2_84` in all seven zones on both experiments of the test days. The H mean is not below 0.42, so no leakage search was needed (entry 144). The validation run took 197 seconds from start to end and the test run 290 seconds. Both passed all their checks, 4 per zone and experiment. Then `backtest.test_models` became the eight models `naive`, `mstl_182`, `lgbm_load_826_slow`, `lgbm_price_826_slow`, `chronos2_84`, `timesfm25_84`, `chronos2_fcst_84` and `chronos2_ft_84`. The comparison command and the comparison figures, which take no split, ran once each. The significance test, the slices and the diagnostic figures ran once with `--split validation` and once with `--split test`, so these three read the test days once more, as I answered (entries 137 and 145). The significance files now hold 392 tests each. In all four tables of `reports/results/comparison_core.md` `chronos2_ft_84` has the third lowest mean of the eight models, after `chronos2_fcst_84` and `lgbm_load_826_slow`. On validation H the covariates of entry 126 lower the error of Chronos-2 more than the fine-tune does (entry 143). Documents: `docs/MODEL_NOTES.md` has the section "Chronos-2 LoRA fine-tune", and `reports/m3/report_record.md` holds parts 7, 8 and 9 (entries 141 and 146). pytest: `1484 passed` at the start of the day. Then `1529 passed, 1 skipped`, `1568 passed, 1 skipped` and `1594 passed, 1 skipped`, while the real-weights test skipped itself because the H adapter did not exist yet. Then `1595 passed`, and `1596 passed` at the last two commits, `76e1c0b` and `7120a4f`: 112 tests more than at the start. The full runs of the day took 93.39 to 231.33 seconds. Twelve commits on `main`, from `697869b` to `7120a4f`. Nothing of the day is pushed. Entries 138 to 146 are proposed and wait for my decision, except the parts that I picked on 20 Dec (entry 137, the plan of day 3 and my answers during Tasks 1 and 3). D17 to D22 wait for me, first D17, `streamlit` as a new pinned package. The row of Mon 21 Dec is next: the dashboard with the cheapest hours, the daily update job, and the diagram, README and CLAUDE.md brought up to the code |
| Next deadline | M3 final submission, Wed 23 Dec 2026, as I named it on 18 Dec 2026. No file of the module states this date or the submission channel (§11) |
| Grading | M1 25% · M2 25% · M3 50%. A viva can be called at any milestone |
| AI tools | Allowed. I must understand, justify and explain every decision and result |
| Zones | Seven core zones: DE-LU, FR, ES and SE1–SE4 (all of Sweden). All seven get the same analysis, tuning and reporting (§1, §3.1) |

## 1. Locked scope

- Problem: prediction of next-day (day-ahead) prices, with prediction intervals.
- Data: multivariate time series of prices, load, generation forecasts, weather.
- Techniques: statistical models, machine learning, deep learning foundation models.
- System: forecasting pipeline with a dashboard, plus an experimental comparison.
- Core zones: DE-LU, FR, ES, SE1, SE2, SE3, SE4. Seven zones in total. Rules:
  - Shown alike: README, results and report show the seven zones alike. Nothing marks or describes SE1–SE4 as added later (DECISIONS entry 81).
  - Same pipeline, one config entry per zone. Every analysis, model and results table covers all seven zones: preprocessing, EDA, baselines, LightGBM and the foundation models.
  - Coverage: the day-1 coverage check measured the series of every zone (§3.1).
  - Tuning: hyperparameters, history length and context lengths are chosen on the validation days of all seven zones. One setting per model for all zones, no setting per zone. No features that exist for one zone only.
  - Never cut: work on every zone has the same standing (§9). A delay in one zone delays M2.
  - Results: one table for all seven zones.
  - SE4 has no usable solar forecast, and SE1 and SE2 give near-duplicate results (§3.1). State both with the Swedish results.
- Research questions:
  - RQ1: How accurate are zero-shot foundation models versus seasonal naive, SARIMA/ETS and LightGBM?
  - RQ2: Do extra inputs (load, wind, solar forecasts, calendar) improve forecasts?
  - RQ3: Does fine-tuning a foundation model on local data help, and at what time and compute cost?
- Out of scope: intraday and balancing markets, beating professional trading forecasts, external LLM APIs, zones beyond the seven core zones, extra models.
- Success: the pipeline works end to end and the comparison is fair and repeatable, even if foundation models do not win.

## 2. Milestones mapped to artefacts

### M2 checklist (week 8, 25%)

| Guide requirement | Artefact | Done when |
|---|---|---|
| Data preprocessing completed | `src/epf/data/`, `docs/DATA_NOTES.md` | One command rebuilds clean tables for all 7 core zones, and validation checks pass |
| Exploratory Data Analysis | `notebooks/01_eda_*.ipynb`, `reports/figures/` | Covers seasonality, spikes, negative prices, price vs drivers, hourly vs 15-min |
| Baseline + improved method | Seasonal naive, SARIMA/ETS, LightGBM | All run through the same backtest, results table committed |
| System architecture diagram | `docs/architecture.md` (Mermaid) + PNG | Diagram matches the actual code |
| Code or system link | Repo URL, README with run steps | A fresh clone runs |
| Demo video, max 6 min | Link in README | Follows the outline in §12 |

Should-have for M2 (in the M1 plan for weeks 5–8): Chronos-2 and TimesFM 2.5 zero-shot.

### M3 (week 12, 50%)
- Final report, about 25–30 pages, with a short reflection on limitations and trade-offs.
- Code and/or system link.
- Reproducibility checklist (Appendix A). No draft review stage.

### Appendix A mapped to repo habits (do these from day 1)

| Checklist item | Where it lives |
|---|---|
| Dependencies listed | Pinned `requirements.txt` |
| Hardware specified | README "Environment" section: laptop CPU/RAM, Colab GPU type |
| Random seeds | `config/config.yaml`, set in one helper, reported in results |
| Data availability | README: sources, licences, ENTSO-E token steps, download commands |
| Splits defined | Absolute dates in config and `docs/DECISIONS.md` |
| Preprocessing described | `docs/DATA_NOTES.md` |
| Hyperparameters | Config files, copied into each results row |
| Architecture described or cited | Model IDs and pinned Hugging Face revisions, LightGBM params |

## 3. Data

| Source | Use | Access |
|---|---|---|
| ENTSO-E Transparency Platform | Day-ahead prices, actual load, day-ahead load forecast, day-ahead wind and solar forecast | Free API, needs registration and a security token. Python client: `entsoe-py` (area keys `DE_LU`, `FR`, `ES`, `SE_1`, `SE_2`, `SE_3`, `SE_4`) |
| Energy-Charts API (Fraunhofer ISE) | Prices and generation, backup and cross-check | Free, no key. The licence differs by zone: CC BY 4.0 for DE-LU, FR and SE4, private and internal use only for ES, SE1, SE2 and SE3 (checked 2026-11-20, DECISIONS entry 12) |
| Open-Meteo | Archived forecast runs of temperature, wind speed at 10 m and 100 m, and solar radiation. Single Runs API, ECMWF IFS HRES, the 00:00 UTC run of D-1 (DECISIONS entries 25 and 26) | Free for non-commercial use, no key, CC BY 4.0 |
| Python `holidays` | Public holidays per country. Sweden: `public` plus `de_facto` categories | Open source |

Raw data is never committed. Only the scripts that download and prepare it.

Known traps:
- Resolution switch: hourly until 30 Sep 2025, 15-min from delivery day 1 Oct 2025. ENTSO-E can return more than one resolution for the same period. Select explicitly and assert exactly one value per MTU.
- Covariate resolution differs by zone and variable. Align explicitly and log the rule.
- Clock-change days have 23 or 25 hours (92 or 100 quarter-hours). 25 Oct 2026 falls inside the test window.
- Negative prices are real. No log transform, no MAPE.
- 2022 crisis is a different regime inside the hourly training data.
- Weather must be forecasts with a known issue time, not reanalysis or measured weather. Archived ECMWF runs in Open-Meteo start on 14 March 2024, so the first delivery day with weather is 2024-03-15. Availability of the 00:00 UTC run before gate closure is taken from the Open-Meteo docs, not measured (DECISIONS entry 26).
- Energy-Charts forecast coverage outside Germany is unverified. ENTSO-E is the primary source for prices and covariates, Energy-Charts the cross-check.
- Weather uses one point per zone, set in the config: Kassel, Paris, Madrid, Luleå, Sundsvall, Stockholm and Malmö (DECISIONS entry 27). One point cannot stand for a whole zone. State it as a limitation, most of all for DE-LU.
- Run one ENTSO-E download at a time. The downloads share one cache manifest.
- ENTSO-E can lack a price day while later days are present. On 23 Nov 2026 DE_LU had no price for 20 and 21 Nov and FR none for 21 Nov, although both had 22 Nov (DATA_NOTES, "Raw price format"). `DATA_END` must be a day that is complete in all zones. Energy-Charts values are never used to fill ENTSO-E (DECISIONS entry 7). The three zone-days were still missing on 24 Nov 2026, so `DATA_END` was frozen at 2026-11-19 and no price was filled (DECISIONS entry 29).
- ENTSO-E can add a value days later. The ES actual load of 2026-11-17 05:00 UTC had three quarter-hour values on 22 Nov 2026 and four on 24 Nov. The reference is the raw files downloaded on 24 Nov 2026 together with `config/approved_gaps.yaml`. The build stops when a count differs (DECISIONS entry 34).
- Gaps stay empty in the processed tables. Nothing is filled (DECISIONS entry 30). 7 of the 90 ES test days, 6 to 12 Nov 2026, have no wind and no solar forecast. Say so with every ES result that uses these inputs.
- In the processed tables `actual_load` stands at its own delivery time, and `shortwave_radiation` is the mean of the hour before its timestamp. The feature builder applies the D-2 cut to the first and takes the second one hour later, so that it lines up with the delivery hour. The last hour of a day then has no radiation value (DECISIONS entries 33, 73 and 79).
- Energy-Charts now has `/v2` endpoints and lists FR, ES and SE1–SE4 as price zones, all in EUR/MWh. Check the endpoint catalogue before coding.
- `entsoe-py` 1.0.0: `query_day_ahead_prices` returns hourly values before 1 Oct 2025 and 15-min values after, in one series. Its `resolution` argument is deprecated. Load and wind/solar forecast queries are split by month, so a full pull is several hundred requests.
- ENTSO-E request URLs carry the token. Never print or log a raw request error.
- Sweden specifics are in §3.1.

### 3.1 Sweden (SE1–SE4) data check of 19 Nov 2026

Verdict: the Swedish data is usable for M2, and the day-1 coverage check confirmed it for each zone.

| Check | Finding |
|---|---|
| Prices | ENTSO-E areas `SE_1` to `SE_4`, EUR/MWh. Energy-Charts lists SE1–SE4 for the cross-check |
| 15-min switch | Same as DE-LU, FR and ES: delivery day 1 Oct 2025, all SDAC bidding zones |
| Auction and time zone | Same 12:00 CET day-ahead auction, CET/CEST. No protocol change |
| Load forecast, wind forecast | On ENTSO-E for all four. A Nov 2026 preprint (arXiv 2611.16657, public code) used both for SE1–SE4 over 2018–2025 |
| Solar forecast | Too sparse on ENTSO-E for Sweden; that study dropped it. Matters little in SE1–SE3, more in SE4 (see profiles) |
| Hydro | Reservoir inputs added nothing at the day-ahead horizon in that study. No hydro features needed |
| Holidays | `holidays` 0.109 covers Sweden, one calendar for all four zones. `public` gives 13 days in 2026. `de_facto` adds Julafton, Midsommarafton and Nyårsafton |
| Regime change | Nordic flow-based market coupling from delivery day 30 Oct 2024. Note it in the EDA |
| Cost (estimate) | No code of their own, since zones are config-driven. About 6–8 hours for their checks, EDA and tables |

Zone profiles from the same preprint: 2024 generation shares, and 2025 hourly results for its per-hour LightGBM. Reference values, not my results.

| Zone | Main generation | Solar | Mean price 2025, EUR/MWh | Relative MAE vs D-7 naive | Loss without load, wind, solar forecasts |
|---|---|---|---|---|---|
| SE1 | Hydro 69%, wind 31% | 0% | 16.7 | 0.46 | 0.03 |
| SE2 | Hydro 66%, wind 32% | 0% | 16.5 | 0.43 | 0.07 |
| SE3 | Nuclear 65%, hydro 15%, wind 13% | 1% | 46.2 | 0.47 | 0.08 |
| SE4 | Wind 64%, hydro 16% | 8% | 60.4 | 0.48 | 0.08 |
| DE-LU | Thermal 47%, wind 32% | 14% | 89.3 | 0.42 | 0.13 |

What this means:
- North (SE1, SE2) and south (SE3, SE4) differ in price level by a factor of about three. Compare zones on relative MAE, never on MAE in EUR.
- SE1 and SE2 are likely to give near-duplicate results: similar mix and almost the same mean price. EDA 2 measured it: their prices are identical in 98.61% of the train hours before 2024-10-30 and in 3.41% from that day (DECISIONS entry 48). Report them as two zones, but not as two independent pieces of evidence.
- SE4 has the most solar and no usable solar forecast. State it as a limitation.

The day-1 coverage check measured the series of all seven zones. `SE_1` to `SE_4` passed its rule in the runs of 21, 23 and 24 Nov 2026 (`docs/coverage_gate.md`). The Swedish solar forecast is marked drop, as expected. The columns marked drop are listed in the config under `coverage_gate.drop_columns` and are left out of the processed tables (DECISIONS entry 32).

Day-1 gate: `python scripts/check_coverage.py` (all 7 zones, 2019 onward, token from `.env`). It caches the raw downloads under `data/raw/entsoe/` and writes `docs/coverage_gate.md`, which is committed. The logic lives in `src/epf/data/coverage_gate.py` and has unit tests on synthetic data. It has run against the live API four times, last on 24 Nov 2026 for the frozen period 2019-01-01 to 2026-11-19. Rules:
- Prices: at least 99% of market time units present in every year. Days with gaps are counted.
- Load forecast and wind forecast: present on at least 95% of hours in every year.
- A forecast column below 95% is dropped for that zone and logged. Expected for Swedish solar.
- The gate gives a verdict only to a zone in the group `extra`. Such a zone is judged on its own, and one that fails on prices, load forecast or wind forecast leaves M2 and is retried in M3.
- Core zones are measured by the same rules but never cut. A forecast column below 95% is kept only by a logged decision. So far that is the ES wind forecast (DECISIONS entry 19).
- All seven zones are core zones, so a new gate run would give no zone a verdict. `docs/coverage_gate.md` is the report of 24 Nov 2026. It stays as the record of the measured coverage and is not written again. `DATA_END` is frozen, so the coverage cannot change.

The preprint is a reference and sanity range only. Do not copy its code. Cite it if its numbers are used.

## 4. Experiments and splits

- `DATA_END` is 2026-11-19. It was frozen on 24 Nov 2026 (DECISIONS entry 29). Never move it.
- Experiment H (hourly): 2019-01-01 to `DATA_END`. After 1 Oct 2025 the hourly price is the mean of the four quarter-hours (DECISIONS entry 21).
- Experiment Q (15-min): 2025-10-01 to `DATA_END`.
- Weather sub-experiment: from delivery day 2024-03-15 only.
- Split by time: test = last 90 days, validation = the 60 days before, train = the rest. The absolute dates are in the config and in DECISIONS entry 29. Never move them.

| Split | Delivery days | Count |
|---|---|---|
| Train, experiment H | 2019-01-01 to 2026-06-22 | 2730 |
| Train, experiment Q | 2025-10-01 to 2026-06-22 | 265 |
| Train, weather sub-experiment | 2024-03-15 to 2026-06-22 | 830 |
| Validation | 2026-06-23 to 2026-08-21 | 60 |
| Test | 2026-08-22 to 2026-11-19 | 90 |

- Modelling tables: `python -m epf.data.build_dataset` writes three Parquet tables per zone under `data/processed/` and validates them (DATA_NOTES, "Preprocessing"). `hourly/{ZONE}.parquet` is experiment H with 69120 rows, `quarter_hour/{ZONE}.parquet` is experiment Q with 39844 rows, and `weather/{ZONE}.parquet` has 23520 hourly rows with the run time of each forecast. The index is UTC. Calendar features and lags are not in these tables.
- The frozen snapshot is for experiments. The daily update job and dashboard use live data and are separate.

## 5. Forecast protocol and leakage rule

- Delivery day D runs 00:00–24:00 CET/CEST (Europe/Berlin, same offset in FR, ES and SE): 24 hourly or 96 quarter-hour MTUs.
- Forecast origin: day D-1, before the 12:00 CET gate closure. One forecast per zone per day.
- Known at origin:
  - Prices through the end of D-1 (cleared on D-2).
  - Calendar and holidays for D.
  - Day-ahead load forecast for D.
  - Day-ahead wind and solar forecast for D (see caveat).
  - Weather forecast runs issued before the origin.
  - Actual load and generation through D-2 only (conservative default).
- Not allowed: anything realised on D, measured weather for D, actuals from D-1 afternoon, scalers or statistics fitted on validation or test data.
- Caveat to document: ENTSO-E defines the day-ahead wind and solar forecast as the last one submitted before 18:00 on D-1, so the published value can postdate the 12:00 gate closure. The load forecast is due before gate closure under Regulation 543/2013 (verify). Check actual publication times per zone if the API exposes them. Otherwise state pre-noon availability as an assumption, as published studies do (arXiv 2611.16657 assumes it at 11:00 on D-1). RQ2's with/without comparison makes the dependency visible.
- Guard: the harness hands each model only data at or before the cutoff. A unit test asserts no feature timestamp is later than the cutoff.
- Weather cut, since 26 Nov 2026: a weather value is handed over when it stands before the end of D and its model run started at or before 00:00 UTC on D-1 (DECISIONS entry 78).
- Holidays, since 26 Nov 2026: the backtest hands the holiday dates of the country of the zone to every model in `DayInputs.holidays`. They are under no cut, because a calendar is known years ahead (DECISIONS entry 82).
- Refit default: statistical models and LightGBM refit weekly on an expanding window, foundation models run zero-shot daily. Cadence is configurable and logged.
- Windows of the frozen settings: the default is `backtest.history_days: null`, every day from the first row of the table. A model entry may set its own `history_days` and then gets a moving window of that many days. `mstl_182` is fitted on the last 182 days. `lgbm_load_826_slow` is fitted on the last 826 days on experiment H (819 training days, since the lags read the first 7). The 15-minute table starts on 2025-10-01 and is shorter than 826 days, so on experiment Q that setting trains on all the 15-minute history (DECISIONS entries 64, 85 and 89). Both refit every 7 days.
- Context of the zero-shot settings, since 27 Nov 2026: `chronos2_84` and `timesfm25_84` are not fitted. For each delivery day they read the last 84 days of prices before the price cut, counted in market time units: 2016 hours or 8064 quarter-hours (DECISIONS entries 94 and 98).

## 6. Models

| # | Model | Library | Notes | Stage |
|---|---|---|---|---|
| 1 | Seasonal naive, same local MTU on D-7 | Own code | Reference for relative MAE | M2 must |
| 2 | SARIMA or ETS | `statsforecast` | Fit on a trailing window. If SARIMA is too slow at 15-min, use ETS or MSTL. M1 wording allows either. Done on 25 Nov 2026: ARIMA, ETS and MSTL were compared, and the baseline is MSTL on 182 days, `mstl_182` (DECISIONS entry 64, `docs/MODEL_NOTES.md`) | M2 must |
| 3 | LightGBM | `lightgbm` | Lagged prices, calendar, day-ahead load/wind/solar forecasts. Weather later. Quantile regression for intervals. The feature builder is done since 26 Nov 2026 (DECISIONS entries 69 to 80, `docs/MODEL_NOTES.md`). It also builds actual load at D-2 and, by my decision of that day, the weather features. Done on 26 Nov 2026: 11 settings were compared on the validation days, and the frozen model is `lgbm_load_826_slow`, with the price, calendar, forecast and actual load features, without weather, on a moving window of 826 days (DECISIONS entries 84 to 90). Quantile forecasts at five levels are scored on the validation days, and their intervals are too narrow (entry 91). The numbers are in `docs/MODEL_NOTES.md` | M2 must (point), should (quantiles) |
| 4 | Chronos-2 zero-shot | `chronos-forecasting`, `amazon/chronos-2` | Univariate first. Done on 27 Nov 2026: the price history only, the 0.5 quantile as the point forecast, four context lengths compared on the validation days. The frozen setting is `chronos2_84`, with 84 days of context (DECISIONS entries 92 to 99, `docs/MODEL_NOTES.md`). Scored once on the test days (entry 101) | M2 should |
| 5 | TimesFM 2.5 zero-shot | `timesfm[torch]`, `google/timesfm-2.5-200m-pytorch` | Set `infer_is_positive=False` because prices go negative. Done on 27 Nov 2026: the price history only, with `infer_is_positive: false` in the config and refused otherwise (entry 96). The frozen setting is `timesfm25_84`, with 84 days of context (entries 92 to 99, `docs/MODEL_NOTES.md`). Scored once on the test days (entry 101) | M2 should |
| 6 | Chronos-2 with covariates | Same | Past and known-future covariates. Done on 19 Dec 2026: the family `chronos2_cov` in `src/epf/models/chronos2_cov.py` (DECISIONS entry 124). Three nested candidates were compared on the validation days of experiment H by a rule fixed before the runs. The frozen setting is `chronos2_fcst_84`: the calendar and the load, wind and solar forecast as covariates, with 84 days of context (entries 125 and 126). Scored on experiment Q (entry 127) and once on the test days (entry 133). The numbers are in `docs/MODEL_NOTES.md` | M3 |
| 7 | Chronos-2 LoRA fine-tune | Same | Optional. Report time and compute cost for RQ3. `peft` 0.22.0 is pinned (DECISIONS entry 122). Done on 19 Dec 2026: the timing trial `scripts/finetune_trial.py`. On the laptop CPU one step took 121.66 seconds on H at batch 256 and 52.69 seconds on Q at batch 32. 1000 steps of each project to 48.43 hours, above the night of 10 hours, so the trial printed `FAIL` and stopped (entry 123). Done on 20 Dec 2026, on the laptop CPU (entry 137, D13): one setting and no candidates, `chronos2_ft_84`, the family `chronos2_ft` in `src/epf/models/chronos2_ft.py`. Price only like `chronos2_84`, 84 days of context, LoRA rank 8, alpha 16, a learning rate of 1e-5, and its own adapter for H and for Q (entries 137, D14, and 138). `python -m epf.models.finetune` fitted each adapter once on the train days of all 7 core zones together: 200 steps of H at batch 256 in 25774.38 seconds of training with a peak of 47298 MB, and 200 steps of Q at batch 32 in 10342.70 seconds with a peak of 32080 MB. The cost rows are in `reports/results/finetune_core.csv` (entries 139 and 142). Mean relative MAE over the seven zones: 0.5528 on validation H, 0.5796 on validation Q, 0.5046 on test H and 0.5328 on test Q, against 0.5551, 0.5837, 0.5080 and 0.5382 for `chronos2_84`. The validation result picks nothing. Scored once on the test days (entries 143 and 144). The numbers are in `docs/MODEL_NOTES.md` | M3 optional |

For foundation models: pin the Hugging Face revision, treat context length as a hyperparameter chosen on validation, record run time and peak memory, verify context and horizon limits on the model card before coding.

All seven zones run every model. Hyperparameters, history length and context lengths are chosen on the validation days of all seven zones, one setting per model (§1).

## 7. Evaluation

- Point: MAE, RMSE, relative MAE = MAE of model / MAE of seasonal naive on the same set.
- Intervals: quantile (pinball) loss and empirical coverage. Since 19 Dec 2026 `python -m epf.evaluation.zero_shot_quantiles` gives the quantiles of a Chronos-2 setting at the same five levels as LightGBM (DECISIONS entry 129), and `python -m epf.evaluation.widening` widens the LightGBM intervals by split conformal prediction, measured on the validation days (entry 131). Four interval methods are scored on the validation and the test days (entry 135).
- Significance: Diebold-Mariano test on daily losses (M3). Since 18 Dec 2026 `python -m epf.evaluation.significance` runs it for every pair of the models under `backtest.test_models` (DECISIONS entry 115, approved in entry 120).
- Cost: wall-clock time, peak memory, hardware. Since 20 Dec 2026 the training cost of the fine-tune stands in `reports/results/finetune_core.csv`, one row per experiment with the training seconds, the seconds per step and the peak memory (DECISIONS entry 139).
- Error slices: spikes, negative prices, weekends, holidays, hour of day (M3). Since 18 Dec 2026 `python -m epf.evaluation.slices` gives them for the models under `backtest.test_models` (DECISIONS entry 116, approved in entry 120).
- Reported per zone and per experiment (H, Q), all seven zones in one table.
- Compare zones on relative MAE, not MAE in EUR. Price levels differ several-fold between zones.
- Sanity range: a published 2025 hourly benchmark puts per-hour LightGBM at a relative MAE of about 0.42 for DE-LU and 0.43–0.48 for SE1–SE4 against the D-7 naive (arXiv 2611.16657, table in §3.1). Different test period and inputs, so ballpark only. If my numbers are much better, check for leakage first.

## 8. Repo layout and conventions

```
268490V-capstone-project/
├── CLAUDE.md                 # Claude Code instructions, imports docs/PROJECT_CONTEXT.md
├── README.md
├── requirements.txt          # pinned
├── .gitignore                # data/ but the two LoRA adapters of entry 147, .env, model caches
├── .gitattributes            # LF line ends for the tracked files that a command writes with LF: comparison_core.md,
│                             # docs/architecture.md (entry 108), significance_*.csv and .md, slices_*.csv and .md,
│                             # widening_core.csv (entry 131). -text for data/finetuned/** and
│                             # reports/m3/runs_2026-12-20/**, so their bytes stay (entry 147)
├── .env.example              # ENTSOE_API_TOKEN=
├── config/config.yaml        # zones, DATA_END, splits, seeds, model revisions
├── config/approved_gaps.yaml # approved columns and empty values of the processed tables
├── data/finetuned/           # the two committed LoRA adapters of chronos2_ft_84, H and Q (entry 147).
│                             # Everything else under data/ is ignored
├── src/epf/
│   ├── data/                 # download_*.py, market_time.py, resolution.py, clean.py, validate.py, build_dataset.py, splits.py
│   ├── eda/                  # price_stats.py, price_plots.py, price_figures.py (DECISIONS entry 37),
│   │                         # driver_stats.py, spread_stats.py, driver_plots.py, driver_figures.py (entry 49)
│   ├── features/             # holiday_calendar.py, builder.py (the LightGBM features of one delivery day,
│   │                         # DECISIONS entry 69), build.py (the command that builds every zone)
│   ├── models/               # naive.py, stats.py (ARIMA, ETS and MSTL, DECISIONS entries 62 and 63),
│   │                         # lgbm.py (LightGBM and its quantile forecasts, entries 85, 86 and 91),
│   │                         # chronos2.py and timesfm25.py (the two zero-shot models, entries 93 to 96),
│   │                         # zero_shot.py (what both share: the context and the entry checks, entry 94),
│   │                         # chronos2_cov.py (Chronos-2 with covariates, the family chronos2_cov, entry 124),
│   │                         # chronos2_ft.py (Chronos-2 with a LoRA adapter, the family chronos2_ft, entry 138),
│   │                         # finetune.py (the LoRA fine-tune command, entry 139)
│   ├── evaluation/           # backtest.py, metrics.py, cutoff.py (the leakage rule, DECISIONS entry 51,
│   │                         # with the weather cut of entry 78 and the holiday dates of entry 82),
│   │                         # results.py (results files with the reader read_rows, run time, memory,
│   │                         # hardware, entries 54 and 55), tables.py (the results table) and
│   │                         # firmness.py (how firm a choice between settings is, entry 83),
│   │                         # quantiles.py (the quantile forecasts of the frozen LightGBM setting, entry 91),
│   │                         # comparison.py (the comparison file of the models scored on the test days,
│   │                         # entries 103 and 104), comparison_plots.py and comparison_figures.py
│   │                         # (the two comparison figures, entry 105),
│   │                         # significance.py (the Diebold-Mariano test, entry 115), slices.py (the error
│   │                         # slices, entry 116), diagnostic_plots.py and diagnostic_figures.py (the heat
│   │                         # map and the slices bar charts, entry 118),
│   │                         # zero_shot_quantiles.py (the quantiles of a Chronos-2 setting, entry 129),
│   │                         # widening.py (the conformal widening of the LightGBM intervals, entry 131)
│   ├── architecture.py       # the architecture diagram: the lists NODES and EDGES, written as Mermaid text and as a PNG (entry 106)
│   ├── seed.py               # the one seed helper (entry 57)
│   └── dashboard/            # Streamlit app (M3)
├── scripts/                  # check_coverage.py (day-1 gate), finetune_trial.py (the LoRA timing trial, entry 123)
├── notebooks/                # EDA only
├── reports/figures/  reports/results/   # results: backtest_core.csv, daily_core.csv, quantile_core.csv, comparison_core.md,
│                                        # significance_core_{validation,test}.csv and .md, slices_core_{validation,test}.csv and .md,
│                                        # widening_core.csv (the widening of the LightGBM intervals, entry 131),
│                                        # finetune_core.csv (the training cost of the fine-tune, entry 139)
├── reports/m3/               # report_record.md, the record for the final report (entry 119),
│                             # runs_2026-12-20/, the run logs of 20 Dec copied byte for byte (entry 147)
├── docs/                     # PROJECT_CONTEXT.md, DECISIONS.md, DATA_NOTES.md, MODEL_NOTES.md, PROGRESS.md,
│                             # architecture.md, architecture.png, demo_script.md
└── tests/
```

- Zones come from config. Adding a zone is a config entry, never a code change. No zone names in code.
- Each model setting is an entry under `models` in the config, and `--model` of the backtest takes its name. An entry may hold its own `history_days`. `backtest.statistical_baseline` names the frozen statistical model, `mstl_182`. The 14 candidates that lost stay in the config so that their rows can be reproduced (DECISIONS entries 64 and 65).
- `backtest.lightgbm_model` names the frozen LightGBM model, `lgbm_load_826_slow`, and `backtest.quantile_levels` holds the five levels of its quantile forecasts. The 10 LightGBM candidates that lost stay in the config too (DECISIONS entries 87, 88 and 91). `backtest.test_models` lists eight models, in this order: `naive`, `mstl_182`, `lgbm_load_826_slow`, `lgbm_price_826_slow`, `chronos2_84`, `timesfm25_84`, `chronos2_fcst_84` and `chronos2_ft_84`. Five of them were scored on the test days by 27 Nov 2026. `lgbm_price_826_slow`, `chronos2_fcst_84` and `chronos2_ft_84` were added on 20 Dec 2026, after each was scored there once (DECISIONS entries 137, D16, and 145). `backtest.new_test_models` lists seven names: the six that the test-day runs of 19 Dec 2026 needed, `chronos2_fcst_84`, `lgbm_price_826_slow`, `lgbm_load_826_slow_quantiles`, `lgbm_load_826_slow_quantiles_widened`, `chronos2_84_quantiles` and `chronos2_fcst_84_quantiles`, and `chronos2_ft_84`, added on 20 Dec 2026 after its validation rows were committed (entry 144). So `lgbm_price_826_slow`, `chronos2_fcst_84` and `chronos2_ft_84` stand in both lists. The guard opens the test days to a name in either list. The `comparison`, `comparison_figures`, `significance`, `slices` and `diagnostic_figures` commands read `test_models` only. Since 20 Dec 2026 their files hold the eight models, and none of the four interval models (DECISIONS entries 121, 132 and 145). `comparison.week_models` names the models that the week figure draws beside the actual price and naive, at most four: `mstl_182`, `lgbm_load_826_slow`, `chronos2_fcst_84` and `chronos2_ft_84`. Each model keeps the colour that its place in `test_models` gives it (entries 140 and 145). `lgbm_price_826_slow` is the price-only twin of `lgbm_load_826_slow`: the groups price and calendar, and everything else equal (entries 125 and 128).
- The config section `foundation_models` has one part per zero-shot family, `chronos2` and `timesfm25`: the model ID, the pinned Hugging Face revision and the fixed options. A model entry of such a family holds one setting, `context_days`. `backtest.chronos2_model` and `backtest.timesfm25_model` name the frozen settings, `chronos2_84` and `timesfm25_84`. The six candidates that lost stay in the config (DECISIONS entries 93, 97 and 98). Of the zero-shot settings only the two frozen ones stand under `backtest.test_models` (entry 101). Since 19 Dec 2026 the family `chronos2_cov` is Chronos-2 with covariates. Its entries have the keys `family`, `context_days` and `groups`, and they use the part `foundation_models.chronos2` (entry 124). `backtest.chronos2_cov_model` names the frozen setting, `chronos2_fcst_84`, which stands under `backtest.new_test_models`. The two candidates that lost, `chronos2_load_84` and `chronos2_all_84`, stay in the config and never see the test days (entries 125 and 126). Since 20 Dec 2026 the family `chronos2_ft` is Chronos-2 with a LoRA adapter per experiment. Its one entry, `chronos2_ft_84`, has the keys `family`, `context_days`, `steps`, `batch_size` with a value for H and one for Q, `learning_rate`, `lora_rank` and `lora_alpha`, and it uses the part `foundation_models.chronos2`. `backtest.chronos2_ft_model` names it. It had no candidates, and it stands under `backtest.test_models` and `backtest.new_test_models`. Its adapters lie under `paths.finetuned`, in `data/finetuned/chronos2_ft_84/H/finetuned-ckpt` and `.../Q/finetuned-ckpt`, which are committed by my decision of 21 Dec 2026, with their sha256 pinned by `tests/test_finetuned_adapters.py` (entry 147). The wrapper loads the base model at the pinned revision and merges the adapter of the experiment into it. A missing adapter folder is refused, and the wrapper never falls back to the pretrained weights (entries 137, D14, and 138).
- Every backtest command imports `torch`, `chronos` and `timesfm` only when a zero-shot model loads its weights. The family `chronos2_ft` also imports `peft` only then (entry 138). The fine-tune command, `src/epf/models/finetune.py`, imports `torch` and `transformers` at start. The weights go to the Hugging Face cache of the user, outside the repo.
- `python -m epf.models.finetune --model chronos2_ft_84 --experiment H`, or `--experiment Q`, fits the adapter of one experiment on the train prices of the 7 core zones, which end before 2026-06-23. A guard ends the command before any fit when a series reaches that day. A real fit appends one row with 15 columns to `reports/results/finetune_core.csv`, which is committed. The command refuses to fit when the adapter folder already exists. `--smoke` fits 2 steps into `data/finetune_trial/smoke/`, loads the adapter back, checks it and writes no row (entry 139). It ran once per experiment on 20 Dec 2026 and is not run again without asking (entry 142).
- Seven commands stand beside the backtest under `src/epf/evaluation/`: `tables`, `firmness`, `quantiles`, `zero_shot_quantiles`, `widening`, `comparison` and `comparison_figures`. `python -m epf.evaluation.tables` prints the results table from `backtest_core.csv`, and `python -m epf.evaluation.firmness` prints how firm a choice between settings is. Both only read. They read the results files through `results.read_rows`, and the firmness command also reads the forecast files and the processed tables (entry 83). With `--split test` the firmness command needs every named model under `backtest.test_models` or `backtest.new_test_models` (entry 121). `python -m epf.evaluation.quantiles` scores the quantile forecasts of the frozen LightGBM setting and writes its rows to `reports/results/quantile_core.csv` (entry 91). It ran on the validation days on 26 Nov 2026 and on the test days once on 19 Dec 2026 (entry 135). `python -m epf.evaluation.zero_shot_quantiles --model NAME` scores the quantiles of a Chronos-2 setting at the same five levels, under the name NAME plus `_quantiles`. Its unsorted 0.5 level must equal the saved point forecast of NAME exactly (entry 129). `python -m epf.evaluation.widening` widens the LightGBM intervals by split conformal prediction. `--split validation` measures the widening and writes `reports/results/widening_core.csv`, and `--split test` reads that file. Both add rows under `lgbm_load_826_slow_quantiles_widened` to `quantile_core.csv` (entry 131). The three interval commands append rows. On 19 Dec 2026 they scored the test days once per results name: `zero_shot_quantiles` twice, for `chronos2_84` and for `chronos2_fcst_84`, and the other two once each (entry 135). None is run again on the test days without asking, and a second run of any of them on the validation days appends a second set of rows.
- The two comparison commands of these seven read the results and run no model. `python -m epf.evaluation.comparison` writes `reports/results/comparison_core.md`: the relative MAE of the models under `backtest.test_models` per zone on the four runs, their cost and the notes. The notes stand in the config section `comparison`, under `comparison.notes`, because they name zones. The `tables` command takes `--models` and still writes no file. Two tests compare the committed file with the saved rows, so after a new backtest run of one of the models under `backtest.test_models` the command must be run again (entries 103 and 104). Since 20 Dec 2026 the file also has a note that the training cost of `chronos2_ft_84` stands in `reports/results/finetune_core.csv`, since its cost table holds the day loops only (entry 145). `python -m epf.evaluation.comparison_figures` writes `results_relative_mae.png` and `results_forecast_week.png` to `reports/figures/`. Its plot functions are in `comparison_plots.py`. It also reads the forecast files of experiment H on the test days (entry 105).
- Three more commands under `src/epf/evaluation/` take a split, `--split validation` or `--split test`, and run no model. A second run on the same inputs writes the same bytes. `python -m epf.evaluation.significance` reads `daily_core.csv` and runs the Diebold-Mariano test of every pair of the models under `backtest.test_models`, per experiment and zone. It writes `significance_core_{split}.csv` and `.md` to `reports/results/` (entry 115). One test, with one case per split, rebuilds both files of the split from `daily_core.csv` and compares them with the committed files, so after a new backtest run of one of these models, or a change of `backtest.test_models`, the command must be run again. `python -m epf.evaluation.slices` reads the forecast files and the price column of the processed tables. It writes the MAE and the relative MAE per slice to `slices_core_{split}.csv` and `.md` in `reports/results/` (entry 116). Its files have no such test, because the inputs lie under `data/`. These four files per split are committed (entry 117). `python -m epf.evaluation.diagnostic_figures` reads only the two CSV files of a split and writes three PNG files to `reports/figures/`: `results_significance_{split}.png` and `results_slices_{H,Q}_{split}.png`. Its plot functions are in `diagnostic_plots.py` (entry 118). The significance and the slices command each read the test days once on 18 Dec 2026, and once more on 20 Dec 2026, after `backtest.test_models` changed, as I answered. The diagnostic figures of the test days were drawn again on that day too (entries 137 and 145). Neither command is run there again without asking.
- `python -m epf.architecture` writes the architecture diagram from the lists `NODES` and `EDGES` in `src/epf/architecture.py`: the Mermaid block of `docs/architecture.md` and `docs/architecture.png`. Neither output is edited by hand. Since 30 Nov 2026 the picture has 12 boxes and 11 arrows: the four steps download, build, backtest and compare, the files that each step writes, one box for the leakage rule and the models, the config, and the EDA as a side branch. One box stands for all the modules of its step and its label names no module. `docs/architecture.md` lists the files of every box. `tests/test_architecture.py` fails when a module with a `__main__` guard stands in no command box, when a box names a file that does not exist, or when the page does not name a file of a box. `src/epf/architecture.py` itself is the one command that is not a box (entries 106 and 111).
- The LightGBM features are set under `features` in the config: the groups that are built, the lags in days and the columns summed into each forecast feature. A results row holds the entry of the model and not this section, so a test in `tests/test_config.py` pins the section to the values of the LightGBM freeze (entry 88, Limits). `python -m epf.features.build` saves a copy of the frames under `data/features/`, which git ignores and the backtest never reads (DECISIONS entries 74 and 75).
- Config marks each zone as `core` or `extra`. All seven zones are `core` and no zone is `extra`. A run processes core zones before extra zones, should a zone be marked `extra`.
- Tooling: Claude Code in the repo writes and runs code. Since 18 Dec 2026 planning, review, report and viva prep are done there too, and the Claude Project is no longer used.
- `docs/PROJECT_CONTEXT.md` is the only copy of this file. It is not uploaded anywhere.
- Commits: a plain subject without type prefixes, under 72 characters, starting with a verb. A short body only when the reason is not obvious. Written the way I would write it by hand (CLAUDE.md, Commits).
- `docs/PROGRESS.md`: one row per day with date, done, next, blockers.
- `docs/DECISIONS.md`: numbered entries with decision, reason, alternative rejected, date.
- README, "Run it from a clone": the 17 steps from `git clone` to the comparison file, each with what it needs and about how long it takes. The section names the date and the commit of the fresh-clone run that followed these steps.
- `docs/demo_script.md`: the script of the M2 demo video, one block per time slot of §12, with the spoken text, its word count and the source of every number. The limit is 130 spoken words per minute of a slot.
- `.gitattributes`: `comparison_core.md` and `docs/architecture.md` are checked out with LF line ends in every clone, because their commands write LF (entry 108). Since 18 Dec 2026 four more rules do the same for `reports/results/significance_*.csv`, `significance_*.md`, `slices_*.csv` and `slices_*.md`, and since 19 Dec 2026 one more for `reports/results/widening_core.csv` (entry 131). A new command that writes a tracked text file with LF needs a rule there. Since 21 Dec 2026 two `-text` rules keep the bytes of `data/finetuned/**`, the two LoRA adapters, and of `reports/m3/runs_2026-12-20/**`, the run logs of 20 Dec with their mixed CRLF and LF lines, so a clone gets the same bytes and the same sha256 (entry 147).
- `docs/MODEL_NOTES.md`: the measured results of each model, one section per model: how it was measured, the settings tried, the result tables, the run times and the checks. It holds numbers, and DECISIONS holds the reasons (entry 68). Its section "Model comparison" sets the five models that were scored on the test days side by side. Its section "Significance test and error slices" holds the Diebold-Mariano test and the error slices of these five models. Since 19 Dec 2026 two sections follow it: "Chronos-2 with covariates and the price-only twin" and "Prediction intervals", with the LoRA timing trial. Since 20 Dec 2026 the section "Chronos-2 LoRA fine-tune" follows them: the setting, the two fits, the validation and the test results of `chronos2_ft_84`, its significance test and slices, and the comparison of eight models (entry 146). Add a section when a model has run.

## 9. Plan to M2 (assumes submission Thu 3 Dec 2026)

| Date | Target | Commit-worthy output |
|---|---|---|
| Thu 19 Nov | Scaffold. Token smoke test. Coverage gate for 7 zones (§3.1) | Structure, CLAUDE.md, requirements, config, README stub, docs files, coverage table |
| Fri 20 Nov | Price ingestion, 7 zones, 2019 to now | ENTSO-E price downloader, raw to Parquet, Energy-Charts cross-check |
| Sat 21 Nov | Time handling and covariate ingestion | UTC index, clock-change tests, resolution split, covariate downloaders |
| Sun 22 Nov | Cleaning, validation, modelling tables. Freeze `DATA_END` | `clean.py`, `validate.py`, `build_dataset.py`, DATA_NOTES |
| Mon 23 Nov | EDA 1: distributions, daily and weekly patterns, spikes, negatives | Notebook and figures |
| Tue 24 Nov | EDA 2: price vs load, wind, solar. Hourly vs 15-min. 2022 regime. One Sweden north–south section | Notebook and figures |
| Wed 25 Nov | Backtest harness, metrics, seasonal naive end to end | `backtest.py`, `metrics.py`, leakage test, first results |
| Thu 26 Nov | SARIMA/ETS through the harness | `stats.py`, results |
| Fri 27 Nov | LightGBM features | Feature builder with cutoff test |
| Sat 28 Nov | LightGBM training, validation tuning, quantiles | `lgbm.py`, results |
| Sun 29 Nov | Chronos-2 and TimesFM 2.5 zero-shot | Wrappers, results |
| Mon 30 Nov | Comparison tables and plots. Architecture diagram | `reports/`, `docs/architecture.md` |
| Tue 1 Dec | README run steps, fresh-clone run, demo script | README, clean-up |
| Wed 2 Dec | Record demo. Buffer | Video link |
| Thu 3 Dec | Submit | |

Status on 24 Nov 2026: the rows up to Tue 24 Nov are done. The Sun 22 Nov row, the Mon 23 Nov row (EDA 1) and the Tue 24 Nov row (EDA 2) all closed on Tue 24 Nov. The row of Wed 25 Nov (backtest harness, metrics, seasonal naive end to end) also closed on Tue 24 Nov, one day early. The dates above are the original targets and have not been moved. SARIMA or ETS through the harness, the row of Thu 26 Nov, is next.

Status on 25 Nov 2026: the row of Thu 26 Nov closed on Wed 25 Nov, one day early. The statistical baseline is `mstl_182`, chosen from 15 settings of ARIMA, ETS and MSTL on the validation days of all seven zones, and scored once on the test days (DECISIONS entries 62 to 67). It was also run on experiment Q, so the cut "statistical baseline on experiment Q" was not needed. LightGBM features, the row of Fri 27 Nov, is next.

Status on 26 Nov 2026: the row of Fri 27 Nov closed on Thu 26 Nov, one day early. The feature builder with its cutoff tests covers all seven zones on experiments H and Q (DECISIONS entries 69 to 80). On the same day I decided to build the weather features now, so "weather features" in the cut order below now means their use in LightGBM, not their code. LightGBM training, the row of Sat 28 Nov, came next on the same day.

Status on 26 Nov 2026, LightGBM: the row of Sat 28 Nov also closed on Thu 26 Nov, two days early, quantiles included. `lightgbm` 4.7.0 is installed and pinned. The frozen model is `lgbm_load_826_slow`, chosen from 11 settings on the validation days of all seven zones, scored on experiment Q and once on the test days (DECISIONS entries 82 to 90). Its quantile forecasts are scored on the validation days, so the cut "LightGBM quantiles" was not needed. Their intervals are too narrow and were not widened (entry 91). Weather features were in three of the 11 settings and are not in the frozen one, so the cut "weather features" was not needed either. The documents of this work were finished on Fri 27 Nov. Chronos-2 and TimesFM 2.5 zero-shot, the row of Sun 29 Nov, is next.

Status on 27 Nov 2026: the row of Sun 29 Nov closed on Fri 27 Nov, two days early. Both models run zero-shot through the same backtest on the price history only. The frozen settings are `chronos2_84` and `timesfm25_84`, each chosen from four context lengths on the validation days of all seven zones and scored on experiment Q (DECISIONS entries 92 to 100, approved on the same day, entry 102). TimesFM ran, so the cut "TimesFM zero-shot" was not needed. By my yes of the same day each frozen setting was scored once on the test days (entry 101). Comparison tables and plots and the architecture diagram, the row of Mon 30 Nov, is next.

Status on 27 Nov 2026, comparison: the row of Mon 30 Nov also closed on Fri 27 Nov, three days early. I approved entries 92 to 100 after a second validation (DECISIONS entry 102). The comparison of the five models is a command that writes `reports/results/comparison_core.md`, with a cost table (entries 103 and 104). Two comparison figures are in `reports/figures/` (entry 105). The architecture diagram comes from the lists `NODES` and `EDGES` and is written as a Mermaid block in `docs/architecture.md` and as `docs/architecture.png` (entry 106). No model was run. The proposed parts of entries 103 to 106 wait for my decision. README run steps, the fresh-clone run and the demo script, the row of Tue 1 Dec, is next.

Status on 30 Nov 2026: the row of Tue 1 Dec closed on Mon 30 Nov, one day early. The 23 proposed parts of entries 83 to 86, 91 and 103 to 106 are recorded as approved (DECISIONS entry 107). README has the 17 steps from a clone to the comparison file and a section for the demo video. A fresh clone of commit `372653a` ran the steps that need no download, and the build, the tables, the comparison, the figures, the architecture command and the naive validation backtest on copied raw files and forecast files. Every command passed. A `.gitattributes` keeps two written files at LF line ends, by my decision (entry 108). `docs/demo_script.md` is the script of the video. No download, no run on the test days and no model but the naive one was run. Record demo, the row of Wed 2 Dec, is next.

Status on 30 Nov 2026, diagram and M2 document: no plan row closed. By my request the architecture diagram was drawn again with 12 boxes and 11 arrows, and the documents that describe it were updated (DECISIONS entry 111). The M2 document was written to `reports/m2/` as a Word file and a PDF. Record demo, the row of Wed 2 Dec, is still next. The link of the video then goes into the README and into the M2 document.

All seven zones are on every row through config, and both EDA parts cover all seven (DECISIONS entry 60).

Cut order if behind (first cut first): TimesFM zero-shot, LightGBM quantiles, statistical baseline on experiment Q, weather features. Never cut, for all 7 zones: preprocessing, EDA, naive + one statistical baseline + LightGBM. Also never cut: diagram, video. No zone is in the cut order.

## 10. Plan to M3 (final submission Wed 23 Dec 2026)

The detail of every row is in `docs/M3_PLAN.md`: files touched, commands with their run time, acceptance check, the tasks that only I can do and the decisions before each day.

| Date | Target | Commit-worthy output |
|---|---|---|
| Fri 18 Dec | Plan. Documents brought up to M2 as submitted. Record for the report and reproducibility checklist. Diebold-Mariano test. Error slices | `docs/M3_PLAN.md`, README, the record for the report with Appendix A, the significance and the slices command with their result files |
| Sat 19 Dec | Chronos-2 with covariates (RQ2). Better intervals. A short timing trial of the fine-tune | The covariate wrapper with its leakage test, results rows, interval rows, the trial time |
| Sun 20 Dec | Chronos-2 LoRA fine-tune (RQ3) with its time and compute cost. All models in one comparison | The fine-tune command, the cost record, results rows, `comparison_core.md` and the two figures with all scored models |
| Mon 21 Dec | Dashboard with cheapest hours. Daily update job. Diagram, README and CLAUDE.md brought up to the code | `src/epf/dashboard/`, the update command, `docs/architecture.md` and `.png`, README run steps |
| Tue 22 Dec | Final report complete. Script of the final video. Fresh clone from GitHub | The report in the format that I give, `docs/demo_script.md` for the final video, the final README, the record of the fresh-clone run |
| Wed 23 Dec | Submission and buffer only. I record the video and submit | The link of the video in README, the last PROGRESS row |

- All seven zones are on every row, with one setting per model.
- No commit exists from 1 Dec to 17 Dec 2026. The gap is stated and is not filled with backdated commits.
- No cut order. I decided on 18 Dec 2026 that no item of the locked scope is cut. In its place the plan names the smallest complete form of each item (`docs/M3_PLAN.md` §6, DECISIONS entry 113, approved in entry 114). An item that is not finished on its day moves to the start of the next day.
- Every submission is done by me. For the final video I get a script with the timing, the spoken text and what to show, and I record it alone (my words of 18 Dec 2026).
- The format of the final report is not fixed. I give it later. Until then every day writes its material for the report into the repo, under `reports/m3/`: what was done, each number with its source file, the figures and the limits (DECISIONS entry 114).
- First on every day, and never left for later: the final report, the reproducibility checklist, the code link with a passing fresh-clone run.
- A new model setting is chosen on the validation days by a rule written down before the runs. It is scored on the test days once, and only after my yes.
- Two new packages need my approval before they are installed: `peft` for the LoRA fine-tune and `streamlit` for the dashboard. I approved `peft` 0.22.0 on 19 Dec 2026 (DECISIONS entry 120, D12), and it is pinned and installed (entry 122). The LoRA fine-tune of 20 Dec 2026 ran with it (entries 138 and 139). `streamlit` still waits for my approval.
- The largest risk was the fine-tune. The laptop has no GPU that torch can use. A timing trial on its CPU measured the time per step on 19 Dec 2026, and 1000 steps of H and 1000 of Q project to 48.43 hours, above a night of 10 hours (entry 123). On 20 Dec 2026 I decided that it runs on the laptop CPU with 200 steps of each experiment (entry 137, D13). The H fit took 25774.38 seconds of training and the Q fit 10342.70 seconds, and from the start of H to the end of Q took 10 hours 2 minutes 32 seconds (entry 142). The fine-tune is done, and the row of Sun 20 Dec closed on the same day.

## 11. Open items (fill in)

- [x] M2: submitted (confirmed by me on 18 Dec 2026). No date, channel or video link is recorded, by my decision (DECISIONS entry 114)
- [x] M3: Wed 23 Dec 2026 (DECISIONS entries 112 and 114). I submit alone, and no channel is recorded
- [ ] Format of the final report. I give it later:
- [x] M1 feedback: approved as submitted, no scope changes
- [ ] M1 document and Milestone 1 definition PDF: not at hand on 18 Dec 2026. The Student Guide is at `data/guides/Capstone_Project_Student_Guide.pdf`, which git ignores
- [x] ENTSO-E token: in hand. Whether it is still valid was not checked on 18 Dec 2026
- [x] Laptop: Windows 11, AMD Ryzen AI 9 HX PRO 370 with 12 cores and 24 threads, AMD Radeon 890M integrated graphics, no GPU that torch can use (README, "Environment", and the pre-flight of 18 Dec 2026). RAM: 59.6 GB in README and in the results rows written before 19 Dec, 55.65 GB as PowerShell printed it on 18 Dec. The two were not compared by unit. The rows written on 19 Dec, 70 of `backtest_core.csv` and 98 of `quantile_core.csv`, name 55.6 GB, as the hardware line of the timing trial does (DECISIONS entry 123). The rows written on 20 Dec, the 28 rows of `chronos2_ft_84` in `backtest_core.csv` and the 2 rows of `finetune_core.csv`, name 55.6 GB too (counted on 21 Dec). Why the total changed was not checked
- [x] A GPU outside the laptop for the LoRA fine-tune: not needed. The fine-tune ran on the laptop CPU (DECISIONS entry 137, D13, and entry 142)
- [x] Python version and env tool: 3.12, venv + pip. `entsoe-py` 1.0.0 needs Python 3.12 or newer (DECISIONS entry 2)
- [x] Hours available: the plan to M3 is not written in hours (my decision of 18 Dec 2026)
- [x] Where code is written and run: Claude Code in the repo, for planning and review too. The Claude Project is no longer used (my decision of 18 Dec 2026)
- [ ] Whether the Mermaid block of `docs/architecture.md` renders. The five parts of DECISIONS entry 111 are approved (entry 114):
- [ ] The decisions D17 to D22 of `docs/M3_PLAN.md` §7. D1 to D16 are answered (entries 114, 120 and 137):

## 12. Demo video outline (max 6 min)

| Time | Content |
|---|---|
| 0:00–0:30 | Problem, the seven zones, scope |
| 0:30–1:30 | Architecture diagram and repo tour |
| 1:30–2:30 | Data pipeline run, cleaning rules, leakage rule |
| 2:30–3:30 | EDA highlights |
| 3:30–5:00 | Baseline vs LightGBM vs zero-shot results, one forecast plot. All seven zones in one table |
| 5:00–5:45 | What failed, trade-offs, next steps |
