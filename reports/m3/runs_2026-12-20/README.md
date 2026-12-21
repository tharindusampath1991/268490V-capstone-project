# Run logs of 20 Dec 2026

The files of this folder are copied byte for byte with `cp` from the run logs of day 3 of M3, 2026-12-20 in UTC, on 2026-12-21 UTC (DECISIONS entry 147). They hold the output as the commands printed it, with CRLF and LF lines mixed, so `.gitattributes` marks the folder `-text` and git does not convert them. All times in them are UTC.

| File | What it is |
|---|---|
| `adapter_sha256.txt` | The size and the sha256 of `adapter_model.safetensors` and `adapter_config.json` of the H and the Q adapter, computed on 2026-12-21 UTC with Python hashlib |
| `architecture_task2.txt` | The output of `python -m epf.architecture` after Task 2 of the day |
| `cmd_architecture.txt` | The output of `python -m epf.architecture`, the last of the nine commands of Task 5 |
| `cmd_comparison.txt` | The output of `python -m epf.evaluation.comparison` |
| `cmd_comparison_figures.txt` | The output of `python -m epf.evaluation.comparison_figures` |
| `cmd_diagnostic_test.txt` | The output of `python -m epf.evaluation.diagnostic_figures --split test` |
| `cmd_diagnostic_validation.txt` | The output of `python -m epf.evaluation.diagnostic_figures --split validation` |
| `cmd_significance_test.txt` | The output of `python -m epf.evaluation.significance --split test` |
| `cmd_significance_validation.txt` | The output of `python -m epf.evaluation.significance --split validation` |
| `cmd_slices_test.txt` | The output of `python -m epf.evaluation.slices --split test` |
| `cmd_slices_validation.txt` | The output of `python -m epf.evaluation.slices --split validation` |
| `firmness_val.txt` | The output of the firmness command for `chronos2_ft_84` on validation H |
| `fit_H.txt` | The log of the fine-tune of experiment H |
| `fit_Q.txt` | The log of the fine-tune of experiment Q |
| `gateE_red.txt` | The red and the green test run of the opening of the test days to `chronos2_ft_84` |
| `pytest_overlap.log` | The start, the end and the last line of every pytest run of the day, written by the pytest wrapper of the day |
| `red_demo.txt` | The red run of `tests/test_finetune.py` with the cut of the train series moved by one day, and the green run after the restore |
| `results_sha_before_smoke.txt` | The sha256 of eight results files before the smoke fit |
| `smoke_H.txt` | The log of the smoke fit of experiment H, 2 steps, with its three checks |
| `tables_test.txt` | The output of the tables command on the test days, H and Q |
| `tables_val.txt` | The output of the tables command on the validation days, H and Q |
| `test.txt` | The log of the backtest of `chronos2_ft_84` on the test days |
| `val.txt` | The log of the backtest of `chronos2_ft_84` on the validation days |

- `pytest_overlap.log` was copied last, after the full suite of the fix wave of 2026-12-21 UTC, so it also holds the runs of that wave. A pytest run after the copy is not in it.
- `scratch_clone.txt`, the log of the scratch clone run, is left out, because it names a local home folder. Its numbers stand in `docs/PROGRESS.md`, the row of 2026-12-20.
- The copies of the results files that were made before each run (`*.csv`) and the copy of `src/epf/models/finetune.py` made before the red run are not copied. They hold earlier states of committed files.
- The work ledger of the day and the plan of day 3 are not committed.
