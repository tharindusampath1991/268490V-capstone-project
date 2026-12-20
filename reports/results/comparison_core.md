# Model comparison, core zones

This file is written by `python -m epf.evaluation.comparison` from `backtest_core.csv` and is not edited by hand.

Models: naive, mstl_182, lgbm_load_826_slow, lgbm_price_826_slow, chronos2_84, timesfm25_84, chronos2_fcst_84, chronos2_ft_84.

## Relative MAE

The relative MAE is the MAE of the model divided by the MAE of the seasonal naive forecast on the same days, and lower is better.

Relative MAE, experiment H, validation days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.4353 | 0.4654 | 0.4775 | 0.6022 | 0.4688 | 0.4707 | 0.4022 | 0.4746 |
| lgbm_load_826_slow | 0.4909 | 0.5548 | 0.5707 | 0.6235 | 0.5122 | 0.4890 | 0.4797 | 0.5316 |
| chronos2_ft_84 | 0.5841 | 0.5028 | 0.5427 | 0.6209 | 0.5873 | 0.5332 | 0.4987 | 0.5528 |
| chronos2_84 | 0.5874 | 0.5071 | 0.5463 | 0.6217 | 0.5893 | 0.5335 | 0.5006 | 0.5551 |
| timesfm25_84 | 0.6398 | 0.6308 | 0.6763 | 0.6796 | 0.6525 | 0.5787 | 0.5508 | 0.6298 |
| lgbm_price_826_slow | 0.7346 | 0.5989 | 0.6592 | 0.6517 | 0.6098 | 0.6336 | 0.5899 | 0.6397 |
| mstl_182 | 0.7106 | 0.6521 | 0.7165 | 0.7317 | 0.6666 | 0.6596 | 0.6837 | 0.6887 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, experiment Q, validation days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.4264 | 0.4656 | 0.4741 | 0.5987 | 0.5388 | 0.4861 | 0.4484 | 0.4912 |
| lgbm_load_826_slow | 0.5304 | 0.5784 | 0.6227 | 0.6911 | 0.6059 | 0.5040 | 0.5152 | 0.5782 |
| chronos2_ft_84 | 0.6053 | 0.5265 | 0.5792 | 0.6423 | 0.6398 | 0.5527 | 0.5116 | 0.5796 |
| chronos2_84 | 0.6147 | 0.5272 | 0.5860 | 0.6436 | 0.6478 | 0.5550 | 0.5115 | 0.5837 |
| timesfm25_84 | 0.6820 | 0.6716 | 0.6992 | 0.6544 | 0.6268 | 0.6172 | 0.5568 | 0.6440 |
| mstl_182 | 0.6611 | 0.6528 | 0.7160 | 0.7267 | 0.6682 | 0.6617 | 0.6955 | 0.6831 |
| lgbm_price_826_slow | 0.7754 | 0.6070 | 0.7364 | 0.7027 | 0.6751 | 0.6520 | 0.6353 | 0.6834 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

Relative MAE, experiment H, test days, core zones

| Model | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 | Mean |
|---|---|---|---|---|---|---|---|---|
| chronos2_fcst_84 | 0.2853 | 0.3787 | 0.4078 | 0.4367 | 0.4094 | 0.4292 | 0.3800 | 0.3896 |
| lgbm_load_826_slow | 0.4048 | 0.4854 | 0.5155 | 0.4752 | 0.4296 | 0.5061 | 0.4846 | 0.4716 |
| chronos2_ft_84 | 0.4549 | 0.4763 | 0.5423 | 0.5394 | 0.5454 | 0.5187 | 0.4550 | 0.5046 |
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
| chronos2_ft_84 | 0.4623 | 0.4895 | 0.5810 | 0.5887 | 0.5878 | 0.5343 | 0.4858 | 0.5328 |
| chronos2_84 | 0.4718 | 0.4914 | 0.5889 | 0.5945 | 0.5946 | 0.5344 | 0.4920 | 0.5382 |
| timesfm25_84 | 0.4915 | 0.5232 | 0.6433 | 0.5840 | 0.6008 | 0.5855 | 0.5236 | 0.5646 |
| mstl_182 | 0.4901 | 0.5182 | 0.6181 | 0.6496 | 0.6466 | 0.5512 | 0.5101 | 0.5691 |
| lgbm_price_826_slow | 0.6611 | 0.5837 | 0.6598 | 0.5702 | 0.6381 | 0.6036 | 0.5904 | 0.6153 |
| naive | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |

## Cost

| Model | H validation, s | Q validation, s | H test, s | Q test, s | Peak memory, MB |
|---|---|---|---|---|---|
| naive | 2.1 | 1.0 | 3.0 | 1.3 | 161 |
| mstl_182 | 565.9 | 10603.2 | 1047.6 | 15959.8 | 249 |
| lgbm_load_826_slow | 436.8 | 215.3 | 694.5 | 472.2 | 340 |
| lgbm_price_826_slow | 149.6 | 80.6 | 320.8 | 184.7 | 313 |
| chronos2_84 | 58.7 | 157.6 | 82.4 | 224.3 | 1064 |
| timesfm25_84 | 153.8 | 389.0 | 243.8 | 599.2 | 2170 |
| chronos2_fcst_84 | 217.2 | 1054.9 | 318.3 | 1517.7 | 1243 |
| chronos2_ft_84 | 51.2 | 139.3 | 74.8 | 207.4 | 1516 |

The seconds are the day loops of the zones added up, not the whole command. What a model loads on its first fit, such as weights, is loaded once per command and counts in the loop of the first zone that the command runs.

The peak memory is the highest peak of the whole process over the rows of a model. It holds Python, the imported packages, the tables and what the model loads.

Hardware: AMD64 Family 26 Model 36 Stepping 0, AuthenticAMD | 12 cores, 24 threads | 55.6 GB RAM | Windows 11; AMD64 Family 26 Model 36 Stepping 0, AuthenticAMD | 12 cores, 24 threads | 59.6 GB RAM | Windows 11.

## Notes

- ES: 7 of the 90 test days, 2026-11-06 to 2026-11-12, have no wind forecast and no solar forecast. lgbm_load_826_slow and chronos2_fcst_84 read these inputs. lgbm_price_826_slow reads prices and the calendar, and the other five models read prices only.
- SE_1 and SE_2 give near-duplicate results. They are two zones, but not two independent pieces of evidence, and the mean counts the north of Sweden about twice.
- SE_4 has the most solar generation of the Swedish zones and no usable solar forecast.
- The 60 validation days, 2026-06-23 to 2026-08-21, are one summer.
- chronos2_ft_84 was fitted once on the train days before its runs. The cost table holds its day loops only, and its training cost is in reports/results/finetune_core.csv.
