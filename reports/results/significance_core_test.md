# Diebold-Mariano test, test days, core zones

This file is written by `python -m epf.evaluation.significance --split test` from `daily_core.csv` and is not edited by hand.

Models: naive, mstl_182, lgbm_load_826_slow, chronos2_84, timesfm25_84.

## Method

The test compares two models on the loss of each delivery day. The loss of a day is the sum of the absolute errors of its market time units, in EUR/MWh.

d is the loss of the first model of a pair minus the loss of the second, per day. The statistic is the mean of d divided by the square root of its sample variance over the number of days. The variance has n-1 in its divisor and no autocovariance term.

The p-value is two-sided and comes from the normal distribution. The null hypothesis is that both models have the same expected loss.

A positive statistic means that the first model has the higher loss, so the second model is better. A negative statistic means that the first model is better.

## Experiment H, 90 days

### p-value

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs lgbm_load_826_slow | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs timesfm25_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs lgbm_load_826_slow | 0.0032 | 0.2567 | <0.0001 | <0.0001 | <0.0001 | 0.1331 | 0.3851 |
| mstl_182 vs chronos2_84 | 0.1075 | 0.0232 | 0.0014 | 0.0011 | 0.0009 | 0.2137 | 0.0116 |
| mstl_182 vs timesfm25_84 | 0.8995 | 0.8918 | 0.7681 | 0.0071 | 0.0069 | 0.3850 | 0.4189 |
| lgbm_load_826_slow vs chronos2_84 | 0.0350 | 0.7801 | 0.2051 | 0.0136 | <0.0001 | 0.4677 | 0.3862 |
| lgbm_load_826_slow vs timesfm25_84 | 0.0037 | 0.2840 | 0.0001 | 0.0011 | <0.0001 | 0.0132 | 0.7008 |
| chronos2_84 vs timesfm25_84 | 0.1854 | 0.0382 | 0.0018 | 0.6256 | 0.7553 | 0.0239 | 0.0597 |

### Statistic

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 6.8899 | 6.4779 | 6.2862 | 5.1174 | 5.0343 | 6.7724 | 6.3337 |
| naive vs lgbm_load_826_slow | 7.9941 | 6.9575 | 9.1482 | 7.3039 | 8.6695 | 8.3708 | 7.0507 |
| naive vs chronos2_84 | 7.1921 | 7.0489 | 7.0692 | 6.5761 | 6.9538 | 7.2310 | 7.2166 |
| naive vs timesfm25_84 | 7.2515 | 6.7686 | 6.5674 | 6.4760 | 6.9648 | 6.7392 | 6.9963 |
| mstl_182 vs lgbm_load_826_slow | 2.9452 | 1.1343 | 3.9966 | 4.9404 | 6.2927 | 1.5021 | 0.8685 |
| mstl_182 vs chronos2_84 | 1.6097 | 2.2701 | 3.2001 | 3.2721 | 3.3125 | 1.2435 | 2.5232 |
| mstl_182 vs timesfm25_84 | 0.1263 | 0.1360 | 0.2949 | 2.6917 | 2.7029 | -0.8686 | 0.8084 |
| lgbm_load_826_slow vs chronos2_84 | -2.1088 | 0.2792 | -1.2671 | -2.4668 | -4.4425 | -0.7263 | 0.8665 |
| lgbm_load_826_slow vs timesfm25_84 | -2.9033 | -1.0713 | -3.8553 | -3.2512 | -5.1371 | -2.4776 | -0.3843 |
| chronos2_84 vs timesfm25_84 | -1.3243 | -2.0731 | -3.1295 | -0.4879 | -0.3117 | -2.2590 | -1.8829 |

### Lag-1 autocorrelation of d

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 0.5218 | 0.6226 | 0.3234 | 0.0394 | -0.0005 | 0.3994 | 0.5248 |
| naive vs lgbm_load_826_slow | 0.5432 | 0.6189 | 0.3236 | 0.0271 | 0.0685 | 0.3415 | 0.5628 |
| naive vs chronos2_84 | 0.5353 | 0.5859 | 0.2179 | -0.1006 | -0.0745 | 0.3224 | 0.5117 |
| naive vs timesfm25_84 | 0.5828 | 0.5975 | 0.1919 | -0.0615 | -0.0316 | 0.3563 | 0.5102 |
| mstl_182 vs lgbm_load_826_slow | 0.0102 | 0.2841 | 0.1013 | 0.0683 | -0.0288 | 0.3192 | -0.0163 |
| mstl_182 vs chronos2_84 | 0.0580 | 0.1309 | 0.1724 | 0.0371 | -0.0048 | 0.0709 | 0.0859 |
| mstl_182 vs timesfm25_84 | 0.1293 | 0.1786 | 0.1516 | 0.1845 | 0.0738 | 0.2466 | -0.0703 |
| lgbm_load_826_slow vs chronos2_84 | -0.0049 | 0.2697 | 0.0203 | 0.1689 | -0.1059 | 0.1472 | -0.1179 |
| lgbm_load_826_slow vs timesfm25_84 | 0.0269 | 0.1139 | -0.0975 | 0.0860 | 0.0704 | 0.1601 | -0.1162 |
| chronos2_84 vs timesfm25_84 | -0.0832 | 0.0717 | 0.1095 | 0.0242 | 0.0834 | 0.0382 | -0.0742 |

A test whose value lies outside plus or minus 0.207 (1.96 divided by the square root of the days) does not fit the assumption that the days are unrelated. 23 of the 70 tests of this experiment lie outside.

### Zones with a p-value below 0.05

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

## Experiment Q, 90 days

### p-value

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs lgbm_load_826_slow | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs timesfm25_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs lgbm_load_826_slow | 0.0007 | 0.0980 | 0.0002 | <0.0001 | <0.0001 | 0.1064 | 0.9473 |
| mstl_182 vs chronos2_84 | 0.3487 | 0.1404 | 0.2849 | 0.0978 | 0.1097 | 0.4748 | 0.3893 |
| mstl_182 vs timesfm25_84 | 0.9493 | 0.8132 | 0.3236 | 0.0224 | 0.0899 | 0.1266 | 0.5782 |
| lgbm_load_826_slow vs chronos2_84 | 0.0054 | 0.6258 | 0.0227 | 0.0028 | <0.0001 | 0.2765 | 0.5980 |
| lgbm_load_826_slow vs timesfm25_84 | 0.0011 | 0.0943 | <0.0001 | 0.0007 | <0.0001 | 0.0092 | 0.5968 |
| chronos2_84 vs timesfm25_84 | 0.3410 | 0.1201 | 0.0298 | 0.5940 | 0.7677 | 0.0139 | 0.1331 |

### Statistic

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 6.8785 | 6.5329 | 6.5101 | 5.1420 | 5.2594 | 6.9574 | 6.5761 |
| naive vs lgbm_load_826_slow | 8.1397 | 6.9554 | 9.5086 | 7.2495 | 8.0148 | 8.6685 | 6.9367 |
| naive vs chronos2_84 | 6.9185 | 6.8672 | 6.3305 | 5.8675 | 6.1106 | 7.0833 | 6.9223 |
| naive vs timesfm25_84 | 7.1657 | 6.7188 | 6.2642 | 6.3492 | 6.1647 | 6.2143 | 6.5563 |
| mstl_182 vs lgbm_load_826_slow | 3.3764 | 1.6544 | 3.7257 | 5.6244 | 6.4618 | 1.6146 | 0.0661 |
| mstl_182 vs chronos2_84 | 0.9372 | 1.4744 | 1.0695 | 1.6556 | 1.5997 | 0.7147 | 0.8609 |
| mstl_182 vs timesfm25_84 | -0.0635 | -0.2364 | -0.9870 | 2.2833 | 1.6958 | -1.5277 | -0.5560 |
| lgbm_load_826_slow vs chronos2_84 | -2.7834 | -0.4876 | -2.2779 | -2.9869 | -4.3138 | -1.0883 | 0.5273 |
| lgbm_load_826_slow vs timesfm25_84 | -3.2765 | -1.6730 | -4.8316 | -3.3907 | -4.9038 | -2.6052 | -0.5290 |
| chronos2_84 vs timesfm25_84 | -0.9521 | -1.5542 | -2.1726 | 0.5330 | -0.2954 | -2.4586 | -1.5022 |

### Lag-1 autocorrelation of d

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 0.5369 | 0.6347 | 0.3196 | 0.0019 | 0.0083 | 0.4015 | 0.5400 |
| naive vs lgbm_load_826_slow | 0.5893 | 0.6348 | 0.2874 | 0.0507 | 0.1254 | 0.3529 | 0.5515 |
| naive vs chronos2_84 | 0.5263 | 0.6377 | 0.2297 | -0.1218 | -0.0574 | 0.3071 | 0.4762 |
| naive vs timesfm25_84 | 0.5598 | 0.6190 | 0.1650 | -0.0393 | 0.0017 | 0.2976 | 0.4662 |
| mstl_182 vs lgbm_load_826_slow | 0.0434 | 0.2084 | 0.0958 | 0.1867 | 0.0286 | 0.2457 | 0.1605 |
| mstl_182 vs chronos2_84 | -0.0245 | 0.1045 | 0.3067 | -0.0075 | 0.0174 | 0.0799 | 0.1686 |
| mstl_182 vs timesfm25_84 | 0.0412 | 0.2233 | 0.2459 | -0.0381 | 0.0085 | 0.0129 | -0.0686 |
| lgbm_load_826_slow vs chronos2_84 | 0.1679 | 0.2088 | -0.0112 | 0.1157 | 0.1611 | -0.0277 | 0.0656 |
| lgbm_load_826_slow vs timesfm25_84 | 0.0753 | 0.0946 | 0.0491 | 0.1059 | 0.1153 | 0.0090 | 0.0780 |
| chronos2_84 vs timesfm25_84 | -0.0185 | 0.0069 | 0.2312 | -0.0949 | 0.0201 | 0.0541 | -0.0642 |

A test whose value lies outside plus or minus 0.207 (1.96 divided by the square root of the days) does not fit the assumption that the days are unrelated. 26 of the 70 tests of this experiment lie outside.

### Zones with a p-value below 0.05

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

## Notes

- No p-value is corrected for the number of tests. This file holds 140 tests.
- The normal distribution gives p-values that are a little smaller than Student t with n-1 degrees of freedom.
- The variance has no autocovariance term. The reference model naive uses the price of 7 days before, so the loss differences of a pair with naive can be related over several days, and its p-values can be too small.
- Zones with nearly the same prices are not independent tests.
- The experiments cover the same days, so their tests are not independent of each other.
