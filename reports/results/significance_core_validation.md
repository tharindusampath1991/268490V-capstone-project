# Diebold-Mariano test, validation days, core zones

This file is written by `python -m epf.evaluation.significance --split validation` from `daily_core.csv` and is not edited by hand.

Models: naive, mstl_182, lgbm_load_826_slow, chronos2_84, timesfm25_84.

## Method

The test compares two models on the loss of each delivery day. The loss of a day is the sum of the absolute errors of its market time units, in EUR/MWh.

d is the loss of the first model of a pair minus the loss of the second, per day. The statistic is the mean of d divided by the square root of its sample variance over the number of days. The variance has n-1 in its divisor and no autocovariance term.

The p-value is two-sided and comes from the normal distribution. The null hypothesis is that both models have the same expected loss.

A positive statistic means that the first model has the higher loss, so the second model is better. A negative statistic means that the first model is better.

## Experiment H, 60 days

### p-value

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 0.0002 | <0.0001 | 0.0003 | 0.0110 | 0.0012 | 0.0003 | 0.0003 |
| naive vs lgbm_load_826_slow | <0.0001 | <0.0001 | <0.0001 | 0.0004 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs timesfm25_84 | <0.0001 | <0.0001 | <0.0001 | 0.0002 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs lgbm_load_826_slow | <0.0001 | 0.0012 | <0.0001 | 0.0424 | 0.0014 | <0.0001 | <0.0001 |
| mstl_182 vs chronos2_84 | 0.0005 | <0.0001 | <0.0001 | 0.0048 | 0.0079 | 0.0015 | <0.0001 |
| mstl_182 vs timesfm25_84 | 0.1287 | 0.3270 | 0.1083 | 0.2970 | 0.7808 | 0.0589 | 0.0005 |
| lgbm_load_826_slow vs chronos2_84 | 0.0123 | 0.0854 | 0.4746 | 0.9742 | 0.0496 | 0.1144 | 0.4618 |
| lgbm_load_826_slow vs timesfm25_84 | <0.0001 | 0.0040 | 0.0008 | 0.3533 | 0.0094 | 0.0028 | 0.0070 |
| chronos2_84 vs timesfm25_84 | 0.1416 | <0.0001 | <0.0001 | 0.1351 | 0.1147 | 0.0345 | 0.0143 |

### Statistic

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 3.6784 | 5.8166 | 3.5769 | 2.5442 | 3.2275 | 3.5770 | 3.6517 |
| naive vs lgbm_load_826_slow | 7.3469 | 7.7509 | 6.0235 | 3.5536 | 5.0927 | 6.1036 | 6.7757 |
| naive vs chronos2_84 | 5.5959 | 7.6368 | 5.8636 | 3.9262 | 4.3670 | 5.9832 | 6.4543 |
| naive vs timesfm25_84 | 5.5310 | 6.3766 | 4.1930 | 3.6652 | 4.2787 | 5.7121 | 6.0162 |
| mstl_182 vs lgbm_load_826_slow | 4.1257 | 3.2501 | 3.9603 | 2.0300 | 3.1917 | 3.9261 | 4.5096 |
| mstl_182 vs chronos2_84 | 3.4689 | 6.1063 | 5.3798 | 2.8170 | 2.6575 | 3.1816 | 4.5587 |
| mstl_182 vs timesfm25_84 | 1.5192 | 0.9801 | 1.6061 | 1.0430 | 0.2783 | 1.8888 | 3.5014 |
| lgbm_load_826_slow vs chronos2_84 | -2.5030 | 1.7204 | 0.7151 | 0.0324 | -1.9638 | -1.5787 | -0.7358 |
| lgbm_load_826_slow vs timesfm25_84 | -3.9317 | -2.8780 | -3.3699 | -0.9282 | -2.5981 | -2.9870 | -2.6980 |
| chronos2_84 vs timesfm25_84 | -1.4698 | -5.5028 | -5.4061 | -1.4944 | -1.5775 | -2.1139 | -2.4503 |

### Lag-1 autocorrelation of d

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 0.2040 | 0.4164 | 0.4763 | -0.0184 | -0.1318 | 0.2102 | 0.2029 |
| naive vs lgbm_load_826_slow | 0.3670 | 0.5091 | 0.5886 | -0.0906 | -0.2487 | 0.2580 | 0.3131 |
| naive vs chronos2_84 | 0.1871 | 0.4359 | 0.5057 | -0.1298 | -0.2071 | 0.2913 | 0.3203 |
| naive vs timesfm25_84 | 0.2773 | 0.4420 | 0.4726 | -0.0038 | -0.1246 | 0.2449 | 0.2605 |
| mstl_182 vs lgbm_load_826_slow | 0.1233 | -0.1907 | 0.2204 | -0.0155 | 0.0570 | 0.0959 | 0.0278 |
| mstl_182 vs chronos2_84 | 0.2500 | -0.0312 | -0.0256 | -0.2019 | -0.1311 | -0.1000 | -0.1126 |
| mstl_182 vs timesfm25_84 | -0.1972 | -0.1086 | 0.0986 | 0.1052 | 0.1689 | 0.0428 | -0.1569 |
| lgbm_load_826_slow vs chronos2_84 | 0.1415 | 0.1640 | 0.2197 | -0.0682 | -0.0571 | 0.0646 | -0.0113 |
| lgbm_load_826_slow vs timesfm25_84 | 0.2222 | 0.1510 | 0.2089 | 0.0116 | 0.0438 | 0.2139 | 0.0544 |
| chronos2_84 vs timesfm25_84 | -0.3548 | 0.1465 | 0.2289 | 0.2540 | 0.3060 | 0.1034 | 0.0718 |

A test whose value lies outside plus or minus 0.253 (1.96 divided by the square root of the days) does not fit the assumption that the days are unrelated. 18 of the 70 tests of this experiment lie outside.

### Zones with a p-value below 0.05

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

## Experiment Q, 60 days

### p-value

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | <0.0001 | <0.0001 | 0.0002 | 0.0058 | 0.0004 | 0.0002 | 0.0003 |
| naive vs lgbm_load_826_slow | <0.0001 | <0.0001 | <0.0001 | 0.0006 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_84 | <0.0001 | <0.0001 | <0.0001 | 0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs timesfm25_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs lgbm_load_826_slow | 0.0014 | 0.0088 | 0.0059 | 0.5520 | 0.2286 | <0.0001 | <0.0001 |
| mstl_182 vs chronos2_84 | 0.2106 | <0.0001 | <0.0001 | 0.0768 | 0.5564 | 0.0052 | <0.0001 |
| mstl_182 vs timesfm25_84 | 0.5715 | 0.6133 | 0.6070 | 0.0957 | 0.1648 | 0.3184 | 0.0009 |
| lgbm_load_826_slow vs chronos2_84 | 0.0485 | 0.1302 | 0.3373 | 0.4382 | 0.4272 | 0.1067 | 0.9013 |
| lgbm_load_826_slow vs timesfm25_84 | 0.0005 | 0.0353 | 0.0305 | 0.5250 | 0.6599 | 0.0002 | 0.1650 |
| chronos2_84 vs timesfm25_84 | 0.0771 | 0.0001 | 0.0008 | 0.5999 | 0.3230 | 0.0144 | 0.0296 |

### Statistic

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 5.2489 | 6.2099 | 3.6653 | 2.7582 | 3.5502 | 3.7117 | 3.6529 |
| naive vs lgbm_load_826_slow | 7.1025 | 7.5163 | 5.5331 | 3.4205 | 4.6639 | 6.2177 | 6.7240 |
| naive vs chronos2_84 | 5.1519 | 7.6215 | 5.3078 | 3.8721 | 4.0338 | 6.0604 | 6.6570 |
| naive vs timesfm25_84 | 4.4071 | 5.0264 | 4.1908 | 3.9433 | 4.5044 | 5.3124 | 6.2458 |
| mstl_182 vs lgbm_load_826_slow | 3.1936 | 2.6198 | 2.7556 | 0.5948 | 1.2041 | 4.0081 | 4.0753 |
| mstl_182 vs chronos2_84 | 1.2518 | 4.7405 | 4.1081 | 1.7698 | 0.5882 | 2.7920 | 5.2763 |
| mstl_182 vs timesfm25_84 | -0.5658 | -0.5054 | 0.5143 | 1.6658 | 1.3892 | 0.9978 | 3.3223 |
| lgbm_load_826_slow vs chronos2_84 | -1.9726 | 1.5133 | 0.9594 | 0.7753 | -0.7940 | -1.6131 | 0.1240 |
| lgbm_load_826_slow vs timesfm25_84 | -3.4705 | -2.1048 | -2.1637 | 0.6357 | -0.4401 | -3.6997 | -1.3885 |
| chronos2_84 vs timesfm25_84 | -1.7676 | -3.8124 | -3.3469 | -0.5245 | 0.9884 | -2.4477 | -2.1755 |

### Lag-1 autocorrelation of d

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 0.2685 | 0.4632 | 0.4804 | -0.0508 | -0.0545 | 0.1984 | 0.1571 |
| naive vs lgbm_load_826_slow | 0.3857 | 0.4971 | 0.5585 | -0.0198 | -0.0539 | 0.2422 | 0.3014 |
| naive vs chronos2_84 | 0.1277 | 0.3385 | 0.5077 | -0.1411 | -0.1341 | 0.1957 | 0.1847 |
| naive vs timesfm25_84 | 0.1966 | 0.3214 | 0.3943 | -0.1353 | -0.1737 | 0.1474 | 0.1629 |
| mstl_182 vs lgbm_load_826_slow | -0.1439 | -0.1557 | 0.1135 | 0.0439 | 0.1100 | 0.0339 | 0.0690 |
| mstl_182 vs chronos2_84 | 0.0161 | -0.0603 | -0.0113 | -0.4047 | -0.2115 | 0.1198 | 0.1310 |
| mstl_182 vs timesfm25_84 | 0.0273 | 0.0520 | -0.1432 | -0.3315 | -0.0979 | 0.0194 | -0.0990 |
| lgbm_load_826_slow vs chronos2_84 | -0.3401 | -0.0193 | 0.0714 | 0.0448 | 0.1501 | 0.0184 | 0.0991 |
| lgbm_load_826_slow vs timesfm25_84 | -0.2687 | 0.1190 | -0.0672 | 0.0884 | 0.1594 | 0.1055 | 0.0947 |
| chronos2_84 vs timesfm25_84 | -0.2776 | 0.2438 | 0.0025 | -0.0705 | -0.0495 | -0.1144 | -0.0692 |

A test whose value lies outside plus or minus 0.253 (1.96 divided by the square root of the days) does not fit the assumption that the days are unrelated. 16 of the 70 tests of this experiment lie outside.

### Zones with a p-value below 0.05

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

## Notes

- No p-value is corrected for the number of tests. This file holds 140 tests.
- The normal distribution gives p-values that are a little smaller than Student t with n-1 degrees of freedom.
- The variance has no autocovariance term. The reference model naive uses the price of 7 days before, so the loss differences of a pair with naive can be related over several days, and its p-values can be too small.
- Zones with nearly the same prices are not independent tests.
- The experiments cover the same days, so their tests are not independent of each other.
