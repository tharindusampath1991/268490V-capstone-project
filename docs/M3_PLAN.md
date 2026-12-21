# M3 plan: Fri 18 Dec to Wed 23 Dec 2026

Written on 2026-12-18. This file is a plan. It records no result of a model.

## 1. Where the project stands

- The last commit is `04928e6` of 2026-11-30. Local `main` is level with `origin/main`.
- There is no commit and no row in `docs/PROGRESS.md` from 1 Dec to 17 Dec 2026. This is a gap of 17 days. It is stated here and is not filled with backdated commits.
- M2: the owner confirmed on 2026-12-18 that M2 was submitted with a demo video. The date and the link were not given: not verified. No file in the repo records the submission. README line 56 and PROJECT_CONTEXT §0 still say that the video is not recorded. By the owner's answer to D3 the documents record that M2 is submitted, and no date and no link.
- M3: the owner named Wed 23 Dec 2026 as the day of the final submission. No file of the module states this date or a submission channel. The Student Guide says "Timing: Week 12" (page 3). By the owner's answer to D1 the date stays, the owner submits alone, and no channel is recorded.
- Six calendar days remain, today included.
- Owner decision of 2026-12-18: no item of the locked scope is cut or made smaller in scope, even though the time is short. So this plan has no cut order. §6 says what stands in its place.

### Sources of the requirement list

| Source | State |
|---|---|
| Student Guide | Read in full, 11 pages. A copy stands at `data/guides/Capstone_Project_Student_Guide.pdf`, which git ignores |
| Milestone 1 definition PDF | Not available. Not found in the repo |
| The owner's M1 document | Not available. So every promise of M1 is taken from PROJECT_CONTEXT §1, §6 and §10 |
| `docs/PROJECT_CONTEXT.md` | §1, §2, §6, §7, §10, §11 and Appendix A |
| `reports/m2/M2_Technical_Checkpoint_268490V.pdf` | Read by a subagent, 10 pages. Untracked in git |

## 2. Audit: requirements and status

Status is one of: done, partly done, not started.

| # | Requirement or promise | Source | Status | Evidence path |
|---|---|---|---|---|
| 1 | RQ1: zero-shot foundation models against naive, statistical model and LightGBM | PROJECT_CONTEXT §1 | Partly done | `reports/results/comparison_core.md`: five models until 2026-12-20, since then the eight models of `backtest.test_models`, experiments H and Q, validation and test days (DECISIONS entry 145). The Diebold-Mariano test of every pair of these models, since 2026-12-18 for the five and since 2026-12-20 for the eight: `reports/results/significance_core_validation.csv` and `.md`, `reports/results/significance_core_test.csv` and `.md`. Still no bootstrap interval on the test gaps |
| 2 | RQ2: do the extra inputs help | PROJECT_CONTEXT §1 | Partly done | `reports/results/backtest_core.csv`: `lgbm_price`, `lgbm_fcst`, `lgbm_load`, `lgbm_all` on experiment H, validation days only. Since 2026-12-19 also the price-only twin `lgbm_price_826_slow` and the Chronos-2 covariate setting `chronos2_fcst_84`, on the validation and the test days of H and Q (DECISIONS entries 126 to 128, 133 and 134). Part 7 of the record holds them since 2026-12-20 (entry 141) |
| 3 | RQ3: does fine-tuning help, and at what time and compute cost | PROJECT_CONTEXT §1, §6 row 7 | Done on 2026-12-20 | `peft` 0.22.0 is pinned and installed (DECISIONS entry 122). The timing trial `scripts/finetune_trial.py` measured the seconds per step on the CPU on 2026-12-19 (entry 123). The fine-tuned setting `chronos2_ft_84` and its training cost in `reports/results/finetune_core.csv` (entries 138, 139 and 142). Its rows in `reports/results/backtest_core.csv` on the validation and the test days of H and Q, set against `chronos2_84` (entries 143 and 144). Part 9 of the record (entry 146). No bootstrap interval on the test gaps |
| 4 | Prediction intervals | PROJECT_CONTEXT §1, §7 | Done on 2026-12-19 for four methods | `reports/results/quantile_core.csv`: the LightGBM quantiles, the LightGBM intervals widened by split conformal prediction, and the quantiles of `chronos2_84` and `chronos2_fcst_84`, on the validation and the test days of H and Q (DECISIONS entries 91, 129 to 131 and 135). `reports/results/widening_core.csv` holds the widening. Part 8 of the record holds them since 2026-12-20 (entry 141) |
| 5 | Dashboard with cheapest hours | PROJECT_CONTEXT §1, §8, §10 | Not started | `src/epf/dashboard/` does not exist. `streamlit` is not in `requirements.txt` and not installed |
| 6 | Daily update job on live data | PROJECT_CONTEXT §4, §10 | Not started | No module under `src/epf/` or `scripts/` |
| 7 | Chronos-2 with covariates | PROJECT_CONTEXT §6 row 6 | Done on 2026-12-19 | `src/epf/models/chronos2_cov.py`. The frozen setting `chronos2_fcst_84` on the validation and the test days of H and Q (DECISIONS entries 124 to 127 and 133) |
| 8 | Chronos-2 LoRA fine-tune | PROJECT_CONTEXT §6 row 7 ("M3 optional") | Done on 2026-12-20 | `src/epf/models/chronos2_ft.py` and the command `src/epf/models/finetune.py`. One setting, `chronos2_ft_84`, fitted once per experiment on the laptop CPU, as D13 says (DECISIONS entries 137 to 139 and 142). Its training time, peak memory and hardware are in `reports/results/finetune_core.csv`. Rows for all seven zones on the validation and the test days of H and Q (entries 143 and 144) |
| 9 | Weather inputs in Chronos-2 | PROJECT_CONTEXT §10 ("still open") | Done on 2026-12-19 | The weather tables exist: `data/processed/weather/`. The covariate candidate `chronos2_all_84` reads the weather, on the validation days of experiment H (DECISIONS entries 125 and 126) |
| 10 | Diebold-Mariano test on daily losses | PROJECT_CONTEXT §7 | Done on 2026-12-18 for the five models, and on 2026-12-20 for the eight models of `backtest.test_models` | `src/epf/evaluation/significance.py`. `reports/results/significance_core_validation.csv` and `.md`, `reports/results/significance_core_test.csv` and `.md`: every pair of the eight models since 2026-12-20, 392 tests per file, all seven zones, experiments H and Q (DECISIONS entry 145). The heat maps `results_significance_validation.png` and `results_significance_test.png` in `reports/figures/` |
| 11 | Error slices: spikes, negative prices, weekends, holidays, hour of day | PROJECT_CONTEXT §7. Student Guide page 7 | Done on 2026-12-18 for the five models, and on 2026-12-20 for the eight models of `backtest.test_models` | `src/epf/evaluation/slices.py`. `reports/results/slices_core_validation.csv` and `.md`, `reports/results/slices_core_test.csv` and `.md`: the five slices and the 24 hours, all seven zones, experiments H and Q, for the eight models since 2026-12-20 (DECISIONS entry 145). The bar charts `results_slices_{H,Q}_{validation,test}.png` in `reports/figures/` |
| 12 | Cost: run time, peak memory, hardware | PROJECT_CONTEXT §7 | Done for every scored model | `backtest_core.csv` and `quantile_core.csv`, columns `wall_seconds`, `peak_memory_mb`, `hardware`, filled in all 448 and all 112 rows (counted on 2026-12-21). The training cost of the fine-tune is in `reports/results/finetune_core.csv`, one row per experiment (DECISIONS entries 139 and 142). The cost table of `comparison_core.md` holds the eight models of `backtest.test_models`, with the day loops only. The timing trial wrote no row: its times stand in DECISIONS entry 123 |
| 13 | Final report, about 25 to 30 pages, with a short reflection on limitations and trade-offs | Student Guide page 3 | Not started | The record for the report exists since 2026-12-18: `reports/m3/report_record.md` (row 15). The report itself does not exist yet |
| 14 | Code and/or system link | Student Guide page 3 | Partly done | Public repo, URL in PROJECT_CONTEXT §0. `README.md` line 5 and line 56 say since 2026-12-18 that M2 is submitted, with no date and no link. README does not list the three commands of 2026-12-18 yet. No fresh clone from GitHub yet |
| 15 | Reproducibility checklist (Appendix A) inside the final report | Student Guide pages 3 and 4 | Partly done | `reports/m3/report_record.md`, "Appendix A. Reproducibility checklist": the eight items with their answers and sources. The final report does not exist yet. Rows 15a to 15h are its eight items |
| 15a | Dependencies listed | Student Guide page 4 | Done | `requirements.txt`. Only direct packages are pinned |
| 15b | Hardware specified | Student Guide page 4 | Done for the laptop | README, "Environment", line 536. No GPU run exists |
| 15c | Random seeds | Student Guide page 4 | Done | `config/config.yaml` (`seed: 42`), `src/epf/seed.py`, column `seed` in every results row |
| 15d | Data availability | Student Guide page 4 | Done | README, "Data sources", lines 84 to 93 |
| 15e | Splits defined | Student Guide page 4 | Done | `config/config.yaml`, DECISIONS entry 29, PROJECT_CONTEXT §4 |
| 15f | Preprocessing described | Student Guide page 4 | Done | `docs/DATA_NOTES.md`, "Preprocessing" |
| 15g | Hyperparameters | Student Guide page 4 | Done | `config/config.yaml` under `models`, copied into each results row. The models of 2026-12-19 have their entries there too. Since 2026-12-20 the fine-tuned model has its entry `chronos2_ft_84` there, copied into its rows of `backtest_core.csv` and `finetune_core.csv` (DECISIONS entries 138 and 139) |
| 15h | Architecture described or cited | Student Guide page 5 | Partly done | Model IDs and revisions in `config/config.yaml`. The citation text belongs to the report |
| 16 | Public repo with meaningful commits from the start | Student Guide page 2 | Done up to 30 Nov | `git log`. Then the gap of 17 days |
| 17 | Failures and trade-offs documented | Student Guide page 4 | Done so far | `docs/DECISIONS.md`, 146 entries (counted on 2026-12-21) |
| 18 | Viva, which can be called at any milestone and after submission | Student Guide pages 2 and 4 | No artefact | No viva notes in the repo |
| 19 | A final video, a presentation, a report template, an AI-use statement | Student Guide | Not asked for M3 | The Guide names a template for M1 only and a video for M2 only. The owner still asked on 2026-12-18 for the script of a final video and records it alone. `docs/demo_script.md` is the M2 script today |

Points where the sources disagree:

- The Student Guide gives two weights for M3 on page 3: "Weight: 25%" in the Milestone 3 block and "Final Submission 50%" in the summary. PROJECT_CONTEXT §0 uses 50%.
- RQ3 is a locked research question, but its only method is marked "M3 optional" in PROJECT_CONTEXT §6. By the owner decision of 2026-12-18 the fine-tune is done.
- The M2 document says on page 1 that the demo video is done. README and PROJECT_CONTEXT say it is not recorded. The repo documents are the ones out of date.
- `PROJECT_INSTRUCTIONS.md` line 24 still limits work to the M2 checklist, and line 7 names the guide file by another name. That file is outside the scope of this session.

## 3. Pre-flight of 2026-12-18

Every check was run by a read-only subagent. No check failed.

| # | Check | Result | Printed evidence |
|---|---|---|---|
| 1 | Git state | Pass | `git status --short`: `?? .vscode/` and `?? reports/m2/`. `git log -1`: `04928e6 2026-11-30 Bring the documents and the demo script up to the new diagram` |
| 2 | Remote state, fetch only | Pass | `git status -sb`: `## main...origin/main`. `git rev-list --left-right --count main...origin/main`: `0 0` |
| 3 | The venv against `requirements.txt` | Pass | `Python 3.12.10`. `pip check`: `No broken requirements found.` 18 pinned lines, 0 differ, 0 missing. `streamlit` and `peft`: `WARNING: Package(s) not found: peft, streamlit` |
| 4 | Full pytest run | Pass | `1152 passed in 114.88s (0:01:54)` |
| 5 | Data on disk | Pass | `data/raw` 304 files, `data/processed` 21 files, `data/forecasts` 364 files, `data/features` 14 files. Seven Parquet files in each of `hourly`, `quarter_hour` and `weather` |
| 6 | Hugging Face weight caches | Pass | `models--amazon--chronos-2` 455.8 MB and `models--google--timesfm-2.5-200m-pytorch` 882.3 MB. Both snapshot names equal the revisions in `config/config.yaml` |
| 7 | Free disk space | Info | Drive C: 295.11 GB free |
| 8 | CPU, RAM, GPU | Info | AMD Ryzen AI 9 HX PRO 370, 12 cores, 24 logical processors. `TotalPhysicalMemory` 55.65 GB. AMD Radeon 890M, integrated. `nvidia-smi` not found. `torch`: `2.15.0+cpu False` |
| 9 | `.env` exists | Pass | `Test-Path .env`: `True`. The content was not read |
| 10 | Git state after the checks | Pass | Same two untracked folders. No tracked file changed |

Not verified by the pre-flight:

- Whether the ENTSO-E token is still valid. No download was run.
- Whether the two cached models still load. Only the folders were checked.
- Whether any backtest, build or figure command still runs. None was run.
- The RAM figure: the check printed 55.65 GB, and README and the results rows say 59.6 GB. The two were not compared by unit.
- A GPU outside this laptop. No file names one.

## 4. The six days

Rules for every day:

- All seven zones are on every row, with one setting per model.
- A new model setting is chosen on the validation days by a rule that is written down before the runs. It is scored on the test days once, and only after the owner says yes.
- Before a call to `chronos-forecasting` is written, the installed version 2.3.2 and its source are read.
- No commit and no push without the owner's word. Commits carry the date of the day the work was done.
- A day ends with a row in `docs/PROGRESS.md`, the proposed DECISIONS entries, a full pytest run (about 100 to 120 seconds) and a suite run in a scratch clone.
- The format of the final report is not fixed. The owner gives it later (D7, DECISIONS entry 114). Until then every day writes its material into a record for the report under `reports/m3/` (file name proposed: `report_record.md`): what was done, each number with its source file, the figures and the limits. Where a day row below says "Report today", it means this record. The numbers in it are copied from files of the repo only.

| Date | Target | Commit-worthy output | Acceptance check |
|---|---|---|---|
| Fri 18 Dec | Plan. Documents brought up to M2 as submitted. Record for the report and reproducibility checklist. Diebold-Mariano test. Error slices | `docs/M3_PLAN.md`, README, the record for the report with Appendix A, `significance.py`, `slices.py`, their result files | Both new commands run on the saved rows and files and run no model. A second run writes the same bytes. pytest passes |
| Sat 19 Dec | Chronos-2 with covariates (RQ2). Better intervals. A short timing trial of the fine-tune | The covariate wrapper with its leakage test, new rows in `backtest_core.csv`, the interval rows, the trial time | The frozen covariate setting has rows for all seven zones on H and Q. Every interval method has coverage and pinball loss for all seven zones. The trial prints seconds per step |
| Sun 20 Dec | Chronos-2 LoRA fine-tune (RQ3) with its time and compute cost. All models in one comparison | The fine-tune command, the cost record, new rows, `comparison_core.md` and the two figures with all scored models | The fine-tuned setting has rows for all seven zones. Its training time, peak memory and hardware are saved. The comparison file names every model of `backtest.test_models` |
| Mon 21 Dec | Dashboard with cheapest hours. Daily update job. Diagram, README and CLAUDE.md brought up to the code | `src/epf/dashboard/`, the update command, `docs/architecture.md` and `.png`, README run steps | The dashboard starts and shows all seven zones alike. The update command writes a forecast for the next day for all seven zones. `tests/test_architecture.py` passes |
| Tue 22 Dec | Final report complete. Script of the final video. Fresh clone from GitHub | The report in the format that the owner gives, `docs/demo_script.md` for the final video, the final README, the record of the fresh-clone run | The report has 25 to 30 pages, a reflection and the eight checklist items. The script has a time slot, the spoken text, the screen and the source of every number for each block. The fresh clone passes pytest and the README steps that need no download |
| Wed 23 Dec | Submission and buffer only. The owner records the video and submits | The link of the video in README, and the last row of `docs/PROGRESS.md` | The owner has handed in the report, the repo link and the video. `git status` is clean and `main` is level with `origin/main` |

### Fri 18 Dec: plan, stale documents, report skeleton, significance, slices

- Target: the work is planned, the repo says the truth about M2, the report has a record that later days fill, and RQ1 has its test and its slices.
- Files touched: `docs/M3_PLAN.md`, `docs/PROJECT_CONTEXT.md`, `docs/PROGRESS.md`, `docs/DECISIONS.md`, `CLAUDE.md` (this session). Then `README.md` (line 5 and line 56), `reports/m3/` (new: the record for the report and the checklist), `src/epf/evaluation/significance.py` and `slices.py` (new, names proposed), their tests, `src/epf/architecture.py` (both commands must stand in a command box), `.gitattributes` (a line for every tracked text file that a command writes with LF).
- Commands and run time: pytest, about 100 to 120 seconds. `python -m epf.architecture`, about 2 seconds. The two new commands: measured, see the State bullet below. They read `daily_core.csv` and the forecast files under `data/forecasts/` and run no model.
- What is built: the Diebold-Mariano test compares the daily losses of two models per zone and per experiment. The slices give the error on spike hours, negative prices, weekends, holidays and by hour of day, for the five scored models.
- Report today: the record with one part per topic, the parts on the problem, the data and the forecast protocol, and Appendix A with the eight items filled from row 15 of §2.
- Acceptance check: as in the table. Also: README no longer says that M2 is in preparation. It says that M2 is submitted, without a date and without a link (D3). Each command reads the test days once (D5).
- Only the owner can: open `docs/architecture.md` on GitHub and say whether the Mermaid block is drawn, find the M1 document, give the format of the final report.
- Decisions before the day starts: D1 to D7 in §7. The owner answered all of them on 2026-12-18 (DECISIONS entry 114).
- State on 2026-12-18: the row closed on the same day. README line 5 and line 56 say that M2 is submitted, with no date and no link. `reports/m3/report_record.md` holds twelve numbered parts and Appendix A with the eight checklist items. `significance.py` and `slices.py` exist with their tests, and their CSV and Markdown files for the validation and the test days are in `reports/results/`. The owner added two figures on the day: `diagnostic_figures.py` and `diagnostic_plots.py` write six PNG files to `reports/figures/`. Measured run times: the significance command 1.8 seconds on the validation days and 2.0 on the test days, the slices command 2.3 and 2.5, the figures command 3.0 and 3.4, `python -m epf.architecture` about 2 seconds (1.6 and 1.7 seconds in two measurements). A second run of each command on the validation days wrote the same bytes. Each of the two commands read the test days once (D5). No model was run. pytest: `1152 passed` at the start of the day, `1 failed, 1297 passed` after the work on the validation days, the one failure being the test of the test-day significance file before that file could exist. After the test-day runs of both commands and the six figures: `1298 passed in 85.52s (0:01:25)`, and no test failed. 146 tests are new since the start of the day: 39 in `tests/test_significance.py`, 45 in `tests/test_slices.py`, 40 in `tests/test_diagnostic_plots.py` and 22 in `tests/test_diagnostic_figures.py`. After the final review three tests were added, and the suite printed `1301 passed in 81.10s (0:01:21)`: 149 tests are new since the start of the day. The six tasks of the day are committed on `main` as six commits, one per task. Nothing is pushed. The five entries 115 to 119 of `docs/DECISIONS.md` are proposed and wait for the owner.

### Sat 19 Dec: Chronos-2 with covariates, intervals, timing trial

- Target: RQ2 has an answer for a foundation model, and the intervals are no longer too narrow without a reason given.
- Files touched: a new wrapper under `src/epf/models/` (name proposed: `chronos2_cov.py`), `config/config.yaml` (new model entries), `src/epf/evaluation/backtest.py` (the new family), `src/epf/evaluation/quantiles.py` or a new module beside it, `tests/` (a leakage test for every covariate, `tests/test_config.py` where it pins families and names), `docs/MODEL_NOTES.md` (two new sections).
- Commands and run time: the backtest of each candidate on the validation days of experiment H, then the frozen one on experiment Q. Not measured when the plan was written. The measured times stand in the "State on 2026-12-19" bullet below. For scale: `chronos2_84` took about 1 minute on H and about 3 minutes on Q on the validation days, and about 5 minutes on the test days. The LightGBM quantile command took about 18 minutes on the validation days. A second run of it appends a second set of rows, so it is run only with the owner's yes.
- What is built: Chronos-2 reads the load, wind and solar forecast as covariates, with the calendar and, as one candidate, the weather. The installed source shows the inputs `past_covariates` and `future_covariates` in `chronos/chronos2/pipeline.py`. The context stays at 84 days. Intervals: the five quantile levels from Chronos-2, and wider LightGBM intervals whose widening is measured on the validation days.
- Traps to settle first: whether Chronos-2 accepts empty values inside a covariate is not verified. ES has days without a wind and solar forecast, and Sweden has no solar forecast. Actual load is known to D-2 only, so it is one day shorter than the price history.
- Report today: the sections on the models and on RQ1, with the test and the slices of Friday.
- Acceptance check: as in the table. Also: the leakage test fails when a covariate value after the cutoff is handed over.
- Only the owner can: read the report sections of Friday, say yes or no to each run on the test days.
- Decisions before the day starts: D8 to D12 in §7. The owner answered all of them on 2026-12-19 (DECISIONS entry 120).
- State on 2026-12-19: the row closed on the same day. The owner's answers stand in entry 120, which also approves entries 115 to 119 and holds 13 design picks. What exists now: the second list `backtest.new_test_models` (entry 121), `peft` 0.22.0 pinned and installed after a scratch venv (entry 122), the timing trial `scripts/finetune_trial.py` (entry 123), the covariate wrapper `src/epf/models/chronos2_cov.py` with its leakage tests (entry 124), four new config entries and `backtest.chronos2_cov_model` (entries 125 and 126), the command `python -m epf.evaluation.zero_shot_quantiles` (entry 129), and the command `python -m epf.evaluation.widening` with the committed file `reports/results/widening_core.csv` (entry 131). The leakage test of the wrapper failed when the cut of actual load was moved for one run: `18 failed`, then `18 passed` with the line put back (entry 124). 14 runs were made, each once. Measured from start to end: the three covariate candidates on the validation days of H 223, 259 and 396 seconds. The frozen setting `chronos2_fcst_84` on the validation days of Q 1060 seconds. The price-only twin `lgbm_price_826_slow` on the validation days of H and Q 236 seconds. The quantiles of `chronos2_84` and `chronos2_fcst_84` on the validation days 183 and 1210 seconds. The widening on the validation days about 2 seconds. On the test days: `chronos2_fcst_84` 1847 seconds, the twin 516 seconds, the LightGBM quantiles 997 seconds, the widening 2 seconds, and the quantiles of `chronos2_84` and `chronos2_fcst_84` 297 and 1898 seconds. Every run passed every check in all seven zones on both experiments, and `grep -c FAIL` printed 0 for every log. A backtest run has 4 checks per zone and experiment, the LightGBM quantile run 5, and the other interval runs 6. The median check of the Chronos-2 quantiles passed on all 14 lines of each of runs 6, 7, 13 and 14. After run 9 the mean of `chronos2_fcst_84` on the test days of H was below 0.42, so the work stopped for a leakage search. A read-only audit found no leak, and the owner answered "No leak found, go on" (entry 133). The timing trial took 28 minutes 24 seconds. It measured 121.66 seconds per step on H at batch 256 and 52.69 on Q at batch 32, where the ladder stopped. Its projection of 1000 steps of each is 48.43 hours, above the night of 10 hours, so it printed `FAIL` and only the trial stopped (entry 123). pytest: `1301 passed` at the start of the day, then 1310, 1337, 1429, 1432, 1433, 1458, 1459 and 1483 as the tasks were committed, and `1484 passed` at every commit from the opening of the test days to the documents commit `b3b2f69`, the last in 97.51 seconds. 183 tests are new since the start of the day. The tasks are committed on `main`, from `19b86e3` to the documents commit `b3b2f69`. The last commit of Task 14 is the fix `c389361` of entry 135. Nothing is pushed. Entries 121 to 135 are proposed and wait for the owner, except the parts that the owner picked or decided. The record for the report holds parts 4, 5 and 6.1. Parts 7 and 8 stay for Sun 20 Dec, as the row of that day says.

### Sun 20 Dec: LoRA fine-tune and the comparison of all models

- Target: RQ3 has an answer with its cost, and one table holds every scored model.
- Files touched: a fine-tune command and a wrapper under `src/epf/models/` (names proposed: `finetune.py`, `chronos2_ft.py`), `requirements.txt` (`peft`, only if approved), `config/config.yaml`, `src/epf/evaluation/comparison.py`, `comparison_plots.py` and `comparison_figures.py` (the figure code stops at four models beside the naive one), `src/epf/evaluation/results.py` if the run is on another machine, `tests/`, `docs/MODEL_NOTES.md`.
- Commands and run time: the fine-tune run: not measured. The trial of Saturday gives the seconds per step. Then the backtest of the fine-tuned setting, the comparison command (about 2 seconds), the comparison figures (about 3 seconds), and the two commands of Friday again with the new models.
- What is built: Chronos-2 is fine-tuned on train days only, for all seven zones together, and saved under `data/`, which git ignores (on 2026-12-21 the owner decided to commit the two adapters, DECISIONS entry 147). The installed source shows `fit(..., finetune_mode="lora", ...)`. It writes its checkpoint into the current folder unless `output_dir` is set, so the command sets it. The fine-tune is done once and is not repeated every week.
- This is the day with the largest risk. The laptop has no GPU that torch can use, and the installed torch is the CPU build. The timing trial of 2026-12-19 measured the time per step on this CPU and projected 48.43 hours for 1000 steps of H and 1000 of Q, against a night of 10 hours (DECISIONS entry 123). Where the fine-tune runs is D13, the owner's decision on Sunday. See R1 in §8.
- Report today: the sections on RQ2 and on the intervals.
- Acceptance check: as in the table. Also: the two tests that compare `comparison_core.md` with the saved rows pass.
- Only the owner can: decide where the fine-tune runs, start a GPU session if one is used, say yes or no to the run on the test days.
- Decisions before the day starts: D13 to D16 in §7. The owner answered all of them on 2026-12-20 (DECISIONS entry 137).
- State on 2026-12-20: the row closed on the same day. The owner's answers stand in entry 137, which also approves entries 121 to 136 with all their proposed parts. The fine-tune ran on the laptop CPU, so no GPU session was used (D13). What exists now: the family `chronos2_ft` in `src/epf/models/chronos2_ft.py`, with the config entry `chronos2_ft_84`, the key `backtest.chronos2_ft_model` and the folder `paths.finetuned`, committed in `36f4ed3` before any fit (entry 138). The command `python -m epf.models.finetune` with the committed cost file `reports/results/finetune_core.csv` (entry 139). The comparison figures for up to seven models beside naive, with the models of the week figure in `comparison.week_models` (entry 140). Parts 7 and 8 of the record (entry 141). With the cut of the train days moved one day later for one run, `tests/test_finetune.py` printed `12 failed, 23 passed`, and `35 passed` with the line put back (entry 139). The runs, each once, on the CPU. The smoke fit of H: 333.73 seconds of training and three passed checks (entry 139). The H fit, from 08:17:04Z to 15:26:50Z: 25774.38 seconds of training, 128.87 seconds per step, a peak of 47298 MB and a train loss of 3.0665. The Q fit, from 15:27:01Z to 18:19:36Z: 10342.70 seconds, 51.71 seconds per step, a peak of 32080 MB and a train loss of 4.6686. 13 pytest runs, 5 of them full suites, overlapped the H fit, and none overlapped the Q fit (entry 142). The validation run of `chronos2_ft_84`, 197 seconds from start to end: a mean relative MAE of 0.5528 on H and 0.5796 on Q, against 0.5551 and 0.5837 for `chronos2_84`. The bootstrap on validation H gives `chronos2_84` minus `chronos2_ft_84` as +0.0023 (95% interval -0.0005 to +0.0051), and the fine-tuned setting is better in 95.4% of the resamples. The result picks nothing (entry 143). The test days were opened to the setting in `8457981`, after its validation rows in `49a204a`. The test run, 290 seconds: 0.5046 on H and 0.5328 on Q, against 0.5080 and 0.5382 for `chronos2_84`. The H mean is not below 0.42, so the rule of D15 started no leakage search (entry 144). Each of the two runs passed its 56 checks, 4 for each zone on each experiment. Then `backtest.test_models` became the eight models of D16 and `comparison.week_models` the four of D16. Nine commands ran once each with exit 0: the comparison and the comparison figures, which take no split, the significance test, the slices and the diagnostic figures once with `--split validation` and once with `--split test`, and `python -m epf.architecture`, which changed no diagram (entry 145). The significance files hold 392 tests each. The acceptance check: the fine-tuned setting has rows for all seven zones on H and Q, on the validation and the test days. Its training time, peak memory and hardware are in `finetune_core.csv`. `comparison_core.md` names every model of `backtest.test_models`. The full suite at the commit of the comparison, which holds the two tests that compare `comparison_core.md` with the saved rows, printed `1596 passed in 93.45s` (entry 145). pytest: `1484 passed` at the commit of entry 137. Then `1529 passed, 1 skipped` and `1568 passed, 1 skipped`, `1594 passed, 1 skipped` at three commits, `1595 passed` at four, and `1596 passed` at the last two, the last in 95.55 seconds. The one skip is the real-weights test, which skips itself until the H adapter exists. 112 tests are new since the start of the day. The full runs of the day took 93.39 to 231.33 seconds. The tasks are committed on `main`, from `697869b` to the documents commit `7120a4f`. Nothing of the day is pushed. On 2026-12-21 the owner confirmed "five" in the ES note and approved entries 138 to 147 (entry 148). `docs/MODEL_NOTES.md` has the section "Chronos-2 LoRA fine-tune", and the record holds parts 7, 8 and 9. Part 9 is the RQ3 section that the row of Mon 21 Dec names, so only the system section stays for that day.

### Mon 21 Dec: dashboard, daily update job, diagram and run steps

- Target: the system part of the locked scope exists: a dashboard and a job that makes the forecast for the next day.
- Files touched: `src/epf/dashboard/` (new: the app and a plain function for the cheapest hours), a new update module (name proposed: `src/epf/live/update.py`), `requirements.txt` (`streamlit`, only if approved), `config/config.yaml` (a section for live data with its own folders), `src/epf/architecture.py`, `docs/architecture.md`, `docs/architecture.png`, `README.md`, `CLAUDE.md` (commands), `tests/`.
- Commands and run time: the update command: not measured. It downloads from ENTSO-E, and only one ENTSO-E download runs at a time. `python -m epf.architecture`, about 2 seconds. The dashboard is started by hand.
- What is built: the update job keeps live data apart from the frozen snapshot, in its own folders and with its own period, because the downloads end at the frozen `DATA_END` and the build stops when a gap count differs. The dashboard reads the saved forecasts and the forecast of the update job. It shows the price forecast, its interval and the cheapest hours of the day, for each of the seven zones.
- Report today: the sections on RQ3 and on the system.
- Acceptance check: as in the table. Also: the cheapest-hours function has tests with hand-worked values, and no ENTSO-E request error is printed or logged.
- Only the owner can: try the dashboard, take the screenshots for the report.
- Decisions before the day starts: D17 to D19 in §7.

### Tue 22 Dec: final report and fresh clone

- Target: the report is complete and the repo runs from a clone of GitHub.
- Files touched: `reports/m3/` (the report, put together from the record in the format that the owner gives), `docs/demo_script.md` (written again for the final video), `README.md`, `docs/PROGRESS.md`, `docs/DECISIONS.md`.
- The video script: the owner asked for it on 2026-12-18 and records the video alone. The script gives, block by block: the time slot, the spoken text with its word count, what is on the screen, the command to run and its run time, and the source of every spoken number. It is written on this day and not earlier, because its numbers must come from the final files. It keeps the rules of DECISIONS entry 109: at most 130 spoken words per minute, numbers written as they are spoken, and no command that adds a results row.
- Commands and run time: every results command once more so that the report holds the last numbers: tables, comparison, comparison figures, each about 2 to 3 seconds. Then a fresh clone from GitHub, the venv, the install and pytest. The install took 347.2 seconds and pytest 125.4 seconds in the trial clone of 29 Nov. No model is run on this day. A number in the report that no file prints is taken out.
- Report today: the reflection on limitations and trade-offs, the conclusion, the abstract, the references, Appendix A in its final form, and one read from start to end.
- Acceptance check: as in the table. Also: every number of the report has a file behind it, and every limitation of §9 stands in the report.
- Only the owner can: read the whole report and be able to explain every line, say the word for the push, read the video script against a clock, rehearse the viva.
- Decisions before the day starts: D20 to D22 in §7.

### Wed 23 Dec: submission and buffer

- Target: the final submission is handed in by the owner. No new work is planned for this day.
- Files touched: `README.md` (the link of the video), `docs/PROGRESS.md`, and the report only if the read of Tuesday found a fault.
- Commands and run time: pytest, about 100 to 120 seconds. `git status` and `git fetch`.
- Acceptance check: as in the table.
- Only the owner can: record the video from the script, upload it and give its link, and submit the report, the repo link and the video through the channel of the module. Every submission is done by the owner (owner, 2026-12-18).
- Decision before the day starts: none, if D1 is settled.

## 5. Run time against the days

- Fri 18 Dec: no model run. No risk from run time.
- Sat 19 Dec: several backtests of Chronos-2 and at least one quantile run. Measured on 2026-12-19: the run times stand in the State bullet of the Sat 19 Dec block in §4. By the times of `chronos2_84` and of the quantile command they fit into the day.
- Sun 20 Dec: flagged. The trial of Saturday projects 1000 steps of H and 1000 of Q on this CPU to 48.43 hours (DECISIONS entry 123). If the trial of Saturday shows that the run does not fit into the night from Saturday to Sunday, the run needs a GPU outside the laptop, and that is decision D13. Measured on 2026-12-20: by the owner's answer to D13 the fine-tune ran on the laptop CPU with 200 steps of each experiment (DECISIONS entry 137). The H fit took 25774.38 seconds of training and the Q fit 10342.70 seconds (`reports/results/finetune_core.csv`), and from the start of H to the end of Q took 10 hours 2 minutes 32 seconds (entry 142). The row closed on the same day.
- Mon 21 Dec: the live download is not measured. A full first download of prices took about 80 minutes, so the period of the live data must be short.
- Tue 22 Dec: no model run.
- Wed 23 Dec: no model run.

## 6. No cut order

The owner decided on 2026-12-18 that nothing is cut. So there is no list of items to drop.

In its place this plan fixes two things.

The order of safety. These three are finished first on every day and are never left for later: the final report, the reproducibility checklist, and the code link with a passing fresh-clone run. This is why the report skeleton and the checklist stand on the first day, and why Wednesday holds no new work.

The smallest complete form of each item. The owner approved it on 2026-12-18 (DECISIONS entries 113 and 114). An item counts as done when it reaches this form for all seven zones.

| Item | Smallest complete form | What the report then says |
|---|---|---|
| Diebold-Mariano test | One test per zone and experiment for each pair of scored models, on the daily losses | Which gaps of RQ1 are significant and which are not |
| Error slices | The five slices of PROJECT_CONTEXT §7 for every scored model | Where each model fails: spikes, negative prices, weekends, holidays, hours |
| Chronos-2 with covariates | One frozen setting, chosen from a short list on the validation days, scored on H and Q | The answer to RQ2 for a foundation model, next to the LightGBM answer |
| Weather in Chronos-2 | One candidate of the short list uses the weather | Whether the weather helped on the validation days, with the limit of one point per zone |
| Intervals | The Chronos-2 quantiles and one widening of the LightGBM intervals, with coverage and pinball loss | How far the coverage is from 50% and 90%, before and after |
| LoRA fine-tune | One fine-tuned setting for all seven zones, trained once on train days, with time, peak memory and hardware | The answer to RQ3: the change in relative MAE against `chronos2_84` and what it cost. It also says that the model was trained once and not every week |
| Dashboard | One Streamlit app that reads saved forecasts: forecast, interval and cheapest hours per zone | What the dashboard shows and that it runs on one laptop |
| Daily update job | One command that downloads live data and writes the forecast for the next day. It is started by hand or by the Windows task scheduler | How the job is kept apart from the frozen snapshot, and that no service runs it |
| Final report | 25 to 30 pages with the reflection and Appendix A | Not applicable |

If a day ends and an item has not reached this form, the item is not dropped. It moves to the start of the next day, and the row of that day in `docs/PROGRESS.md` says so.

## 7. Decisions that wait for the owner

Before Fri 18 Dec. The owner answered D1 to D7 on 2026-12-18, and DECISIONS entry 114 records the answers:

- D1. The M3 date and channel. Answer: Wed 23 Dec 2026 stays. The owner submits alone, and no channel is recorded. Entry 112 is approved.
- D2. The smallest complete forms of §6. Answer: all approved. Entry 113 is approved.
- D3. The M2 facts. Answer: the documents record that M2 is submitted. No date and no link of the video are recorded.
- D4. `reports/m2/`. Answer: the folder stays untracked.
- D5. The Diebold-Mariano test and the slices on the test days. Both read saved rows and saved forecasts and run no model. Answer: yes, each command once, after the code is tested on the validation days.
- D6. The p-value of the test. Answer: Python's own `math.erfc` with the normal distribution. No new package, and `scipy` is not pinned.
- D7. The report and the open points of 30 Nov. Answer: the format of the report is not fixed, and the owner gives it later. Until then everything that is done is recorded in the repo, so that the report can be put together in any format. The five parts of entry 111 are approved. Whether the Mermaid block is drawn is still not checked.

Before Sat 19 Dec. The owner answered D8 to D12 on 2026-12-19, and DECISIONS entry 120 records the answers:

- D8. The short list of covariate candidates and the rule that picks one, written down before the runs. Proposed: the rule of entries 97 and 98, the lowest mean relative MAE over the seven zones on the validation days of experiment H. Answer: three nested Chronos-2 candidates, each with a context of 84 days. A has the load, wind and solar forecast and the calendar. B adds actual load at D-2. C adds weather. The rule is that of entry 97, in the words of entry 87, and a mean clearly below 0.42 starts a leakage search before a winner is named. The winner is then scored on the validation days of experiment Q. In a separate design point the owner picked the tie-break: fewer inputs win.
- D9. One run of the frozen covariate setting on the test days. Answer: yes, one run on the test days of H and Q, after the pick is committed.
- D10. RQ2 for LightGBM on the test days. Its numbers exist on the validation days only. Proposed: one run of a price-only twin of the frozen LightGBM setting on the test days, named before the run. The other choice is no new run, and the report then says that the LightGBM answer rests on 60 summer days. Answer: a price-only twin of `lgbm_load_826_slow` with the groups price and calendar and everything else equal, named in the config before any run. It runs on the validation days of H and Q, then once on the test days of H and Q.
- D11. The interval method, and where its widening is measured. Proposed: measured on the validation days, scored once on the test days. This needs the yes that entry 91 asks for. Answer: Chronos-2 gives quantiles at `backtest.quantile_levels`, and the LightGBM intervals get a conformal widening: one quantile of the scores of the seven zones pooled, per interval width, times the naive MAE of each zone on the validation days. The widening is measured on the saved validation quantile forecasts of 2026-11-26, and the quantile command is not run on the validation days again. One scoring of the Chronos-2 quantiles and the widened LightGBM intervals on the test days, after the widening is committed.
- D12. `peft` as a new pinned package, for the timing trial and the fine-tune. PROJECT_CONTEXT §6 names the LoRA fine-tune, but the package is new. Whether a version fits the pinned `torch` and `transformers` is not verified. Answer: approved. `peft==0.22.0` is first installed in a scratch venv, with `pip check` and one tiny LoRA fit there, and only then pinned and installed in `.venv`.

Before Sun 20 Dec. The owner answered D13 to D16 on 2026-12-20, and DECISIONS entry 137 records them in the owner's words. Here they stand in short:

- D13. Where the fine-tune runs: on the laptop CPU, or on a GPU outside it. A GPU run needs a second torch build on that machine, a reading of peak memory that works there, and the GPU type in the report. Answer: on the laptop CPU at the trial's batches, 200 steps of H at batch 256 and 200 steps of Q at batch 32, about 9.7 hours by entry 123, plus loading and saving. The fits have no time limit and no overrun check. While they train, only code and document work runs, and no other model runs. The start and the end of every pytest run that overlaps a fit are logged.
- D14. The fine-tune settings that are compared, written down before the runs, and whether experiment Q gets its own fine-tuned weights. Proposed: yes, with the same setting, since every model runs on H and Q. Answer: one setting, no candidates. Price only, like `chronos2_84`. A context of 84 days. The LoRA settings of entry 123: rank 8, alpha 16, a learning rate of 1e-5 and the library's other trainer settings. Trained once on the train days of all 7 core zones together. H and Q each get their own weights from this setting. The config entry is committed before any fit. Its validation result is set against `chronos2_84` for RQ3 and picks nothing.
- D15. One run of the frozen fine-tuned setting on the test days. Answer: one backtest on the test days of H and Q, after its validation rows are committed. If its mean relative MAE on the test days of H is below 0.42, the work stops for a leakage search before anything else.
- D16. The models of the comparison figures. The figure code allows four models beside the naive one, and there will be six. Answer: `backtest.test_models` becomes naive plus 7 models: `mstl_182`, `lgbm_load_826_slow`, `lgbm_price_826_slow`, `chronos2_84`, `timesfm25_84`, `chronos2_fcst_84` and the fine-tuned setting. `results_relative_mae.png` shows all 7. `results_forecast_week.png` keeps its limit of four: `mstl_182`, `lgbm_load_826_slow`, `chronos2_fcst_84` and the fine-tuned setting. After `test_models` changes, `significance --split test`, `slices --split test` and `diagnostic_figures --split test` each run once more.

Before Mon 21 Dec:

- D17. `streamlit` as a new pinned package. PROJECT_CONTEXT §8 names a Streamlit app, but the package is new.
- D18. The model of the daily update job. Proposed: `chronos2_84` first, because it needs 84 days of prices only. The frozen LightGBM setting needs 826 days of four inputs beyond the frozen `DATA_END`.
- D19. The new boxes of the architecture diagram.

Before Tue 22 Dec:

- D20. The word for the push, so that the fresh clone can come from GitHub.
- D21. The freeze of the numbers: after the report copies them, no model is run again.
- D22. The final video: its longest length and what it must show. The Student Guide asks for a video for M2 only. Proposed: at most 6 minutes, as for M2, with the six slots of PROJECT_CONTEXT §12 and the final results, the dashboard and the fine-tune in place of the M2 content.

## 8. Risks

- R1. The fine-tune may not fit on this laptop. The trial of Saturday measured 121.66 seconds per step on H at batch 256 and 52.69 on Q at batch 32, and 1000 steps of each project to 48.43 hours (DECISIONS entry 123). torch is the CPU build, and the trial's fits ran on it with the optimizer that the library sets, `adamw_torch_fused` (entry 123). Sunday depends on the trial of Saturday. What happened on 2026-12-20: the owner decided that the fine-tune runs on the laptop CPU with 200 steps of H at batch 256 and 200 of Q at batch 32 (DECISIONS entry 137, D13). The fits took 25774.38 seconds of training on H, 128.87 seconds per step with a peak of 47298 MB, and 10342.70 seconds on Q, 51.71 seconds per step with a peak of 32080 MB (`reports/results/finetune_core.csv`, entry 142). The fine-tune fitted on this laptop.
- R2. Nothing is cut and six days remain. There is no spare day before Wednesday. One item that takes a day longer moves every item after it.
- R3. Two new packages, `peft` and `streamlit`. `peft` 0.22.0 is installed, after a scratch venv where `pip check` printed "No broken requirements found." (DECISIONS entry 122). `streamlit` is not installed, and its fit with the pinned packages is not verified. An install can change pinned packages, so it is done in a scratch venv first.
- R4. Many new runs on the test days: the covariate setting, the fine-tuned setting, the intervals, perhaps the LightGBM twin. Each is made once. The test numbers of the five models are known already and must not steer a choice (DECISIONS entry 101).
- R5. Every new setting is picked on the same 60 validation days of one summer. Earlier picks were ties inside the noise. The new ones may be too.
- R6. The live download needs a valid ENTSO-E token. This was not checked. The downloads share one cache manifest, and the frozen snapshot must not change.
- R7. The code pins what exists today: `tests/test_config.py` pins the families, the zero-shot candidates and the five names of `backtest.test_models`, and `tests/test_architecture.py` fails for a command that stands in no box. Every new model and command changes these tests first.
- R8. The report must hold 25 to 30 pages of text that the owner can defend, and every number must come from a file. The M1 document is not at hand, so the list of references has to be built again from sources that were really read.
- R9. The M3 date and channel stand in no file. If the real date is earlier or the channel needs a form, the plan changes.
- R10. A fresh clone from GitHub has not been made. The clone of 30 Nov came from the local folder.
- R11. The repo was not touched for 17 days. The pre-flight passed, but no model command was run, so the first backtest of Saturday is the first proof that the model code still runs.
- R12. The format of the final report is not known. The report is put together on Tue 22 Dec. If the format comes later than Mon 21 Dec, that day has no room for it. The page count of 25 to 30 can only be checked once the format is known.

## 9. Limitations the report must carry

Each one stands in a file already. The report states it with the result it belongs to.

- The wind and solar forecast is assumed to be known before the 12:00 gate closure. ENTSO-E allows it until 18:00 on D-1, and publication times were not checked (PROJECT_CONTEXT §5, entry 51).
- Weather: one point per zone, weakest for DE-LU. Data from 2024-03-15 only (entries 26, 27 and 78).
- ES: 7 of the 90 test days, 6 to 12 Nov 2026, have no wind and no solar forecast (entry 30).
- SE1 to SE4 have no solar forecast. SE4 has the most solar of the four (entry 32).
- SE1 and SE2 give near-duplicate results. They are two zones, but not two independent pieces of evidence (entry 48).
- The train data holds three regimes (entry 56). Two of the changes are the high-price period of 2021 and 2022 (entry 45) and the Nordic flow-based coupling from 2024-10-30 (entry 48).
- The validation days are 60 days of one summer. Winners were picked on them, so their values are somewhat optimistic, and several picks are ties inside the noise (entries 64, 88 and 98).
- The relative MAE is lower on the test days because the naive forecast got much worse in autumn (entries 67, 90 and 101).
- No setting was tuned on experiment Q. The 826-day window never applies there (entries 66 and 89).
- The clock change of 2026-10-25 lies in the test days and was not looked at alone (entries 62, 67, 90 and 101).
- The zero-shot models read the price only. Whether they were trained on European prices is not known (entries 94 to 100).
- The LightGBM intervals of 26 Nov are too narrow (entry 91).
- One laptop CPU. Cost seconds are day loops of one run each (entries 55 and 104).
- Only direct packages are pinned. `data/forecasts/` is not in git (entries 3, 68, 86, 88, 92 and 93, as a subagent read them. Not checked entry by entry).
- Energy-Charts: the licence differs by zone, and the cross-check is not an independent price source (entries 7 and 12).
- No value is filled. `DATA_END` is 2026-11-19 because three zone-days were missing (entries 29 and 30).
- Holidays are nationwide only (entry 46).
