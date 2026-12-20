# Diebold-Mariano test, test days, core zones

This file is written by `python -m epf.evaluation.significance --split test` from `daily_core.csv` and is not edited by hand.

Models: naive, mstl_182, lgbm_load_826_slow, lgbm_price_826_slow, chronos2_84, timesfm25_84, chronos2_fcst_84, chronos2_ft_84.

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
| naive vs lgbm_price_826_slow | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs timesfm25_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_ft_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs lgbm_load_826_slow | 0.0032 | 0.2567 | <0.0001 | <0.0001 | <0.0001 | 0.1331 | 0.3851 |
| mstl_182 vs lgbm_price_826_slow | <0.0001 | 0.0037 | 0.0559 | 0.0392 | 0.2899 | 0.0044 | 0.0239 |
| mstl_182 vs chronos2_84 | 0.1075 | 0.0232 | 0.0014 | 0.0011 | 0.0009 | 0.2137 | 0.0116 |
| mstl_182 vs timesfm25_84 | 0.8995 | 0.8918 | 0.7681 | 0.0071 | 0.0069 | 0.3850 | 0.4189 |
| mstl_182 vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs chronos2_ft_84 | 0.0826 | 0.0200 | 0.0006 | 0.0006 | 0.0004 | 0.1252 | 0.0037 |
| lgbm_load_826_slow vs lgbm_price_826_slow | <0.0001 | <0.0001 | <0.0001 | 0.0002 | <0.0001 | <0.0001 | 0.0002 |
| lgbm_load_826_slow vs chronos2_84 | 0.0350 | 0.7801 | 0.2051 | 0.0136 | <0.0001 | 0.4677 | 0.3862 |
| lgbm_load_826_slow vs timesfm25_84 | 0.0037 | 0.2840 | 0.0001 | 0.0011 | <0.0001 | 0.0132 | 0.7008 |
| lgbm_load_826_slow vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | 0.0683 | 0.3436 | 0.0020 | <0.0001 |
| lgbm_load_826_slow vs chronos2_ft_84 | 0.0430 | 0.7542 | 0.2372 | 0.0193 | <0.0001 | 0.6164 | 0.2755 |
| lgbm_price_826_slow vs chronos2_84 | <0.0001 | <0.0001 | <0.0001 | 0.1161 | 0.0163 | 0.0001 | <0.0001 |
| lgbm_price_826_slow vs timesfm25_84 | <0.0001 | 0.0001 | 0.0085 | 0.4031 | 0.0387 | 0.0143 | 0.0012 |
| lgbm_price_826_slow vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| lgbm_price_826_slow vs chronos2_ft_84 | <0.0001 | <0.0001 | <0.0001 | 0.0831 | 0.0105 | <0.0001 | <0.0001 |
| chronos2_84 vs timesfm25_84 | 0.1854 | 0.0382 | 0.0018 | 0.6256 | 0.7553 | 0.0239 | 0.0597 |
| chronos2_84 vs chronos2_fcst_84 | <0.0001 | 0.0002 | <0.0001 | 0.0001 | <0.0001 | <0.0001 | <0.0001 |
| chronos2_84 vs chronos2_ft_84 | 0.1828 | 0.4623 | 0.1592 | 0.1777 | 0.0610 | 0.0049 | 0.0016 |
| timesfm25_84 vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| timesfm25_84 vs chronos2_ft_84 | 0.1482 | 0.0328 | 0.0009 | 0.5455 | 0.6211 | 0.0113 | 0.0223 |
| chronos2_fcst_84 vs chronos2_ft_84 | <0.0001 | 0.0002 | <0.0001 | 0.0002 | <0.0001 | 0.0001 | 0.0001 |

### Statistic

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 6.8899 | 6.4779 | 6.2862 | 5.1174 | 5.0343 | 6.7724 | 6.3337 |
| naive vs lgbm_load_826_slow | 7.9941 | 6.9575 | 9.1482 | 7.3039 | 8.6695 | 8.3708 | 7.0507 |
| naive vs lgbm_price_826_slow | 4.5846 | 5.9749 | 6.1004 | 5.9000 | 5.8820 | 6.2115 | 5.6092 |
| naive vs chronos2_84 | 7.1921 | 7.0489 | 7.0692 | 6.5761 | 6.9538 | 7.2310 | 7.2166 |
| naive vs timesfm25_84 | 7.2515 | 6.7686 | 6.5674 | 6.4760 | 6.9648 | 6.7392 | 6.9963 |
| naive vs chronos2_fcst_84 | 9.8446 | 7.9979 | 10.0376 | 7.5103 | 8.3792 | 8.3209 | 8.6015 |
| naive vs chronos2_ft_84 | 7.2380 | 7.1074 | 7.1325 | 6.6440 | 7.0081 | 7.3284 | 7.3147 |
| mstl_182 vs lgbm_load_826_slow | 2.9452 | 1.1343 | 3.9966 | 4.9404 | 6.2927 | 1.5021 | 0.8685 |
| mstl_182 vs lgbm_price_826_slow | -5.1352 | -2.9020 | -1.9117 | 2.0616 | 1.0584 | -2.8461 | -2.2580 |
| mstl_182 vs chronos2_84 | 1.6097 | 2.2701 | 3.2001 | 3.2721 | 3.3125 | 1.2435 | 2.5232 |
| mstl_182 vs timesfm25_84 | 0.1263 | 0.1360 | 0.2949 | 2.6917 | 2.7029 | -0.8686 | 0.8084 |
| mstl_182 vs chronos2_fcst_84 | 8.6344 | 5.5437 | 6.7993 | 5.8348 | 7.1139 | 4.6976 | 5.0963 |
| mstl_182 vs chronos2_ft_84 | 1.7356 | 2.3255 | 3.4141 | 3.4521 | 3.5162 | 1.5334 | 2.9002 |
| lgbm_load_826_slow vs lgbm_price_826_slow | -6.8030 | -5.1062 | -7.3258 | -3.7691 | -6.4582 | -5.8621 | -3.7872 |
| lgbm_load_826_slow vs chronos2_84 | -2.1088 | 0.2792 | -1.2671 | -2.4668 | -4.4425 | -0.7263 | 0.8665 |
| lgbm_load_826_slow vs timesfm25_84 | -2.9033 | -1.0713 | -3.8553 | -3.2512 | -5.1371 | -2.4776 | -0.3843 |
| lgbm_load_826_slow vs chronos2_fcst_84 | 6.7570 | 5.1174 | 5.1325 | 1.8233 | 0.9470 | 3.0956 | 5.0967 |
| lgbm_load_826_slow vs chronos2_ft_84 | -2.0238 | 0.3131 | -1.1820 | -2.3402 | -4.2202 | -0.5010 | 1.0906 |
| lgbm_price_826_slow vs chronos2_84 | 5.2267 | 4.5470 | 4.8259 | 1.5715 | 2.4027 | 3.8888 | 4.0626 |
| lgbm_price_826_slow vs timesfm25_84 | 4.9740 | 3.8323 | 2.6321 | 0.8361 | 2.0672 | 2.4500 | 3.2317 |
| lgbm_price_826_slow vs chronos2_fcst_84 | 10.6724 | 6.9266 | 8.8821 | 4.5164 | 6.8203 | 6.4440 | 6.5436 |
| lgbm_price_826_slow vs chronos2_ft_84 | 5.3100 | 4.5640 | 5.0334 | 1.7331 | 2.5588 | 4.1248 | 4.3199 |
| chronos2_84 vs timesfm25_84 | -1.3243 | -2.0731 | -3.1295 | -0.4879 | -0.3117 | -2.2590 | -1.8829 |
| chronos2_84 vs chronos2_fcst_84 | 7.6704 | 3.7557 | 4.6179 | 3.7921 | 4.9567 | 4.0256 | 4.0532 |
| chronos2_84 vs chronos2_ft_84 | 1.3321 | 0.7351 | 1.4077 | 1.3478 | 1.8732 | 2.8164 | 3.1523 |
| timesfm25_84 vs chronos2_fcst_84 | 10.2201 | 5.2624 | 6.4938 | 4.3880 | 5.0788 | 5.0128 | 5.6140 |
| timesfm25_84 vs chronos2_ft_84 | 1.4461 | 2.1346 | 3.3067 | 0.6045 | 0.4943 | 2.5338 | 2.2860 |
| chronos2_fcst_84 vs chronos2_ft_84 | -7.7079 | -3.7392 | -4.6059 | -3.7438 | -4.8248 | -3.8309 | -3.8643 |

### Lag-1 autocorrelation of d

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 0.5218 | 0.6226 | 0.3234 | 0.0394 | -0.0005 | 0.3994 | 0.5248 |
| naive vs lgbm_load_826_slow | 0.5432 | 0.6189 | 0.3236 | 0.0271 | 0.0685 | 0.3415 | 0.5628 |
| naive vs lgbm_price_826_slow | 0.5044 | 0.5667 | 0.2479 | -0.0345 | -0.1046 | 0.3881 | 0.5167 |
| naive vs chronos2_84 | 0.5353 | 0.5859 | 0.2179 | -0.1006 | -0.0745 | 0.3224 | 0.5117 |
| naive vs timesfm25_84 | 0.5828 | 0.5975 | 0.1919 | -0.0615 | -0.0316 | 0.3563 | 0.5102 |
| naive vs chronos2_fcst_84 | 0.6336 | 0.6452 | 0.3045 | 0.0377 | 0.0901 | 0.4119 | 0.5835 |
| naive vs chronos2_ft_84 | 0.5379 | 0.5883 | 0.2210 | -0.0932 | -0.0672 | 0.3296 | 0.5156 |
| mstl_182 vs lgbm_load_826_slow | 0.0102 | 0.2841 | 0.1013 | 0.0683 | -0.0288 | 0.3192 | -0.0163 |
| mstl_182 vs lgbm_price_826_slow | 0.5824 | 0.4474 | -0.1148 | 0.1106 | 0.1266 | 0.2672 | 0.0581 |
| mstl_182 vs chronos2_84 | 0.0580 | 0.1309 | 0.1724 | 0.0371 | -0.0048 | 0.0709 | 0.0859 |
| mstl_182 vs timesfm25_84 | 0.1293 | 0.1786 | 0.1516 | 0.1845 | 0.0738 | 0.2466 | -0.0703 |
| mstl_182 vs chronos2_fcst_84 | -0.0024 | -0.0285 | 0.2093 | 0.0681 | 0.1046 | 0.0057 | 0.0060 |
| mstl_182 vs chronos2_ft_84 | 0.0672 | 0.1267 | 0.1778 | 0.0550 | 0.0009 | 0.0908 | 0.0871 |
| lgbm_load_826_slow vs lgbm_price_826_slow | 0.2900 | 0.2495 | 0.0432 | 0.2273 | 0.0221 | 0.0363 | -0.0110 |
| lgbm_load_826_slow vs chronos2_84 | -0.0049 | 0.2697 | 0.0203 | 0.1689 | -0.1059 | 0.1472 | -0.1179 |
| lgbm_load_826_slow vs timesfm25_84 | 0.0269 | 0.1139 | -0.0975 | 0.0860 | 0.0704 | 0.1601 | -0.1162 |
| lgbm_load_826_slow vs chronos2_fcst_84 | 0.0786 | 0.2135 | 0.0468 | -0.1357 | 0.0327 | 0.2630 | -0.1394 |
| lgbm_load_826_slow vs chronos2_ft_84 | -0.0038 | 0.2625 | 0.0288 | 0.1570 | -0.1014 | 0.1625 | -0.1194 |
| lgbm_price_826_slow vs chronos2_84 | 0.5466 | 0.3539 | -0.0957 | -0.0107 | 0.0511 | 0.0084 | -0.1284 |
| lgbm_price_826_slow vs timesfm25_84 | 0.6412 | 0.2450 | -0.1797 | 0.0897 | 0.0785 | 0.0710 | -0.0956 |
| lgbm_price_826_slow vs chronos2_fcst_84 | 0.4166 | 0.2433 | 0.1209 | -0.0142 | 0.1741 | 0.1448 | -0.0454 |
| lgbm_price_826_slow vs chronos2_ft_84 | 0.5516 | 0.3443 | -0.0815 | -0.0013 | 0.0676 | 0.0243 | -0.1369 |
| chronos2_84 vs timesfm25_84 | -0.0832 | 0.0717 | 0.1095 | 0.0242 | 0.0834 | 0.0382 | -0.0742 |
| chronos2_84 vs chronos2_fcst_84 | -0.1145 | 0.1028 | 0.0835 | 0.0330 | 0.0449 | 0.0804 | -0.0613 |
| chronos2_84 vs chronos2_ft_84 | -0.0820 | 0.0412 | -0.0594 | -0.1735 | -0.1177 | 0.0333 | 0.0744 |
| timesfm25_84 vs chronos2_fcst_84 | 0.0148 | 0.0185 | 0.1255 | -0.0274 | 0.1397 | 0.1390 | -0.0763 |
| timesfm25_84 vs chronos2_ft_84 | -0.0764 | 0.0791 | 0.1179 | 0.0167 | 0.0677 | 0.0445 | -0.0885 |
| chronos2_fcst_84 vs chronos2_ft_84 | -0.1166 | 0.0966 | 0.0961 | 0.0414 | 0.0555 | 0.0821 | -0.0550 |

A test whose value lies outside plus or minus 0.207 (1.96 divided by the square root of the days) does not fit the assumption that the days are unrelated. 56 of the 196 tests of this experiment lie outside.

### Zones with a p-value below 0.05

| Pair | First better | Second better | Not significant |
|---|---|---|---|
| naive vs mstl_182 | 0 | 7 | 0 |
| naive vs lgbm_load_826_slow | 0 | 7 | 0 |
| naive vs lgbm_price_826_slow | 0 | 7 | 0 |
| naive vs chronos2_84 | 0 | 7 | 0 |
| naive vs timesfm25_84 | 0 | 7 | 0 |
| naive vs chronos2_fcst_84 | 0 | 7 | 0 |
| naive vs chronos2_ft_84 | 0 | 7 | 0 |
| mstl_182 vs lgbm_load_826_slow | 0 | 4 | 3 |
| mstl_182 vs lgbm_price_826_slow | 4 | 1 | 2 |
| mstl_182 vs chronos2_84 | 0 | 5 | 2 |
| mstl_182 vs timesfm25_84 | 0 | 2 | 5 |
| mstl_182 vs chronos2_fcst_84 | 0 | 7 | 0 |
| mstl_182 vs chronos2_ft_84 | 0 | 5 | 2 |
| lgbm_load_826_slow vs lgbm_price_826_slow | 7 | 0 | 0 |
| lgbm_load_826_slow vs chronos2_84 | 3 | 0 | 4 |
| lgbm_load_826_slow vs timesfm25_84 | 5 | 0 | 2 |
| lgbm_load_826_slow vs chronos2_fcst_84 | 0 | 5 | 2 |
| lgbm_load_826_slow vs chronos2_ft_84 | 3 | 0 | 4 |
| lgbm_price_826_slow vs chronos2_84 | 0 | 6 | 1 |
| lgbm_price_826_slow vs timesfm25_84 | 0 | 6 | 1 |
| lgbm_price_826_slow vs chronos2_fcst_84 | 0 | 7 | 0 |
| lgbm_price_826_slow vs chronos2_ft_84 | 0 | 6 | 1 |
| chronos2_84 vs timesfm25_84 | 3 | 0 | 4 |
| chronos2_84 vs chronos2_fcst_84 | 0 | 7 | 0 |
| chronos2_84 vs chronos2_ft_84 | 0 | 2 | 5 |
| timesfm25_84 vs chronos2_fcst_84 | 0 | 7 | 0 |
| timesfm25_84 vs chronos2_ft_84 | 0 | 4 | 3 |
| chronos2_fcst_84 vs chronos2_ft_84 | 7 | 0 | 0 |

## Experiment Q, 90 days

### p-value

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs lgbm_load_826_slow | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs lgbm_price_826_slow | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs timesfm25_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_ft_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs lgbm_load_826_slow | 0.0007 | 0.0980 | 0.0002 | <0.0001 | <0.0001 | 0.1064 | 0.9473 |
| mstl_182 vs lgbm_price_826_slow | <0.0001 | 0.0174 | 0.1116 | 0.0081 | 0.7980 | 0.0598 | 0.0172 |
| mstl_182 vs chronos2_84 | 0.3487 | 0.1404 | 0.2849 | 0.0978 | 0.1097 | 0.4748 | 0.3893 |
| mstl_182 vs timesfm25_84 | 0.9493 | 0.8132 | 0.3236 | 0.0224 | 0.0899 | 0.1266 | 0.5782 |
| mstl_182 vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | 0.0012 | <0.0001 |
| mstl_182 vs chronos2_ft_84 | 0.1409 | 0.1033 | 0.1432 | 0.0607 | 0.0649 | 0.4518 | 0.2442 |
| lgbm_load_826_slow vs lgbm_price_826_slow | <0.0001 | <0.0001 | <0.0001 | 0.0002 | <0.0001 | <0.0001 | <0.0001 |
| lgbm_load_826_slow vs chronos2_84 | 0.0054 | 0.6258 | 0.0227 | 0.0028 | <0.0001 | 0.2765 | 0.5980 |
| lgbm_load_826_slow vs timesfm25_84 | 0.0011 | 0.0943 | <0.0001 | 0.0007 | <0.0001 | 0.0092 | 0.5968 |
| lgbm_load_826_slow vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | 0.5686 | 0.1516 | 0.2224 | 0.0003 |
| lgbm_load_826_slow vs chronos2_ft_84 | 0.0140 | 0.6698 | 0.0368 | 0.0038 | <0.0001 | 0.2644 | 0.4431 |
| lgbm_price_826_slow vs chronos2_84 | <0.0001 | 0.0014 | 0.0302 | 0.5256 | 0.2207 | 0.0179 | 0.0011 |
| lgbm_price_826_slow vs timesfm25_84 | <0.0001 | 0.0187 | 0.5513 | 0.6529 | 0.2612 | 0.5551 | 0.0152 |
| lgbm_price_826_slow vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | 0.1051 | <0.0001 | <0.0001 | <0.0001 |
| lgbm_price_826_slow vs chronos2_ft_84 | <0.0001 | 0.0008 | 0.0123 | 0.6179 | 0.1506 | 0.0132 | 0.0003 |
| chronos2_84 vs timesfm25_84 | 0.3410 | 0.1201 | 0.0298 | 0.5940 | 0.7677 | 0.0139 | 0.1331 |
| chronos2_84 vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | 0.0038 | <0.0001 |
| chronos2_84 vs chronos2_ft_84 | 0.0162 | 0.5961 | 0.1882 | 0.1492 | 0.1425 | 0.9797 | 0.0228 |
| timesfm25_84 vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | 0.0044 | <0.0001 | <0.0001 | <0.0001 |
| timesfm25_84 vs chronos2_ft_84 | 0.1284 | 0.0835 | 0.0100 | 0.7951 | 0.5045 | 0.0092 | 0.0577 |
| chronos2_fcst_84 vs chronos2_ft_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | 0.0040 | <0.0001 |

### Statistic

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 6.8785 | 6.5329 | 6.5101 | 5.1420 | 5.2594 | 6.9574 | 6.5761 |
| naive vs lgbm_load_826_slow | 8.1397 | 6.9554 | 9.5086 | 7.2495 | 8.0148 | 8.6685 | 6.9367 |
| naive vs lgbm_price_826_slow | 4.4304 | 6.0613 | 6.5497 | 6.0148 | 5.1505 | 6.9340 | 5.8835 |
| naive vs chronos2_84 | 6.9185 | 6.8672 | 6.3305 | 5.8675 | 6.1106 | 7.0833 | 6.9223 |
| naive vs timesfm25_84 | 7.1657 | 6.7188 | 6.2642 | 6.3492 | 6.1647 | 6.2143 | 6.5563 |
| naive vs chronos2_fcst_84 | 9.6661 | 8.0488 | 10.1860 | 6.8311 | 7.8076 | 7.7326 | 7.9392 |
| naive vs chronos2_ft_84 | 7.0802 | 6.9084 | 6.5933 | 6.0250 | 6.3292 | 7.2304 | 7.0903 |
| mstl_182 vs lgbm_load_826_slow | 3.3764 | 1.6544 | 3.7257 | 5.6244 | 6.4618 | 1.6146 | 0.0661 |
| mstl_182 vs lgbm_price_826_slow | -4.1380 | -2.3785 | -1.5909 | 2.6484 | 0.2560 | -1.8821 | -2.3834 |
| mstl_182 vs chronos2_84 | 0.9372 | 1.4744 | 1.0695 | 1.6556 | 1.5997 | 0.7147 | 0.8609 |
| mstl_182 vs timesfm25_84 | -0.0635 | -0.2364 | -0.9870 | 2.2833 | 1.6958 | -1.5277 | -0.5560 |
| mstl_182 vs chronos2_fcst_84 | 10.5322 | 5.9814 | 6.1695 | 4.4442 | 5.0175 | 3.2455 | 5.1430 |
| mstl_182 vs chronos2_ft_84 | 1.4726 | 1.6289 | 1.4640 | 1.8759 | 1.8459 | 0.7524 | 1.1647 |
| lgbm_load_826_slow vs lgbm_price_826_slow | -6.3081 | -4.5822 | -7.2554 | -3.7404 | -5.7945 | -5.3096 | -4.1353 |
| lgbm_load_826_slow vs chronos2_84 | -2.7834 | -0.4876 | -2.2779 | -2.9869 | -4.3138 | -1.0883 | 0.5273 |
| lgbm_load_826_slow vs timesfm25_84 | -3.2765 | -1.6730 | -4.8316 | -3.3907 | -4.9038 | -2.6052 | -0.5290 |
| lgbm_load_826_slow vs chronos2_fcst_84 | 6.5079 | 4.4041 | 4.1167 | -0.5700 | -1.4338 | 1.2201 | 3.6277 |
| lgbm_load_826_slow vs chronos2_ft_84 | -2.4582 | -0.4264 | -2.0880 | -2.8973 | -4.2097 | -1.1162 | 0.7669 |
| lgbm_price_826_slow vs chronos2_84 | 4.0164 | 3.1959 | 2.1668 | -0.6348 | 1.2247 | 2.3670 | 3.2715 |
| lgbm_price_826_slow vs timesfm25_84 | 3.9337 | 2.3510 | 0.5958 | -0.4498 | 1.1235 | 0.5901 | 2.4287 |
| lgbm_price_826_slow vs chronos2_fcst_84 | 8.7738 | 6.1826 | 8.1506 | 1.6208 | 4.4487 | 3.9197 | 6.1691 |
| lgbm_price_826_slow vs chronos2_ft_84 | 4.3083 | 3.3644 | 2.5035 | -0.4989 | 1.4374 | 2.4791 | 3.6498 |
| chronos2_84 vs timesfm25_84 | -0.9521 | -1.5542 | -2.1726 | 0.5330 | -0.2954 | -2.4586 | -1.5022 |
| chronos2_84 vs chronos2_fcst_84 | 9.3044 | 4.5037 | 4.9556 | 4.3737 | 5.5991 | 2.8977 | 4.7897 |
| chronos2_84 vs chronos2_ft_84 | 2.4047 | 0.5301 | 1.3160 | 1.4422 | 1.4667 | 0.0254 | 2.2760 |
| timesfm25_84 vs chronos2_fcst_84 | 9.2818 | 5.0931 | 7.0417 | 2.8476 | 4.2977 | 4.2834 | 4.9852 |
| timesfm25_84 vs chronos2_ft_84 | 1.5205 | 1.7308 | 2.5774 | -0.2597 | 0.6674 | 2.6040 | 1.8978 |
| chronos2_fcst_84 vs chronos2_ft_84 | -8.8314 | -4.5552 | -4.8112 | -3.9093 | -5.3119 | -2.8763 | -4.4481 |

### Lag-1 autocorrelation of d

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 0.5369 | 0.6347 | 0.3196 | 0.0019 | 0.0083 | 0.4015 | 0.5400 |
| naive vs lgbm_load_826_slow | 0.5893 | 0.6348 | 0.2874 | 0.0507 | 0.1254 | 0.3529 | 0.5515 |
| naive vs lgbm_price_826_slow | 0.5192 | 0.5508 | 0.2696 | 0.0350 | 0.0359 | 0.3988 | 0.4913 |
| naive vs chronos2_84 | 0.5263 | 0.6377 | 0.2297 | -0.1218 | -0.0574 | 0.3071 | 0.4762 |
| naive vs timesfm25_84 | 0.5598 | 0.6190 | 0.1650 | -0.0393 | 0.0017 | 0.2976 | 0.4662 |
| naive vs chronos2_fcst_84 | 0.5923 | 0.6688 | 0.1934 | -0.0556 | 0.0589 | 0.3948 | 0.5744 |
| naive vs chronos2_ft_84 | 0.5389 | 0.6417 | 0.2251 | -0.1234 | -0.0577 | 0.3116 | 0.4857 |
| mstl_182 vs lgbm_load_826_slow | 0.0434 | 0.2084 | 0.0958 | 0.1867 | 0.0286 | 0.2457 | 0.1605 |
| mstl_182 vs lgbm_price_826_slow | 0.6843 | 0.4876 | 0.0556 | 0.0594 | 0.2665 | 0.2522 | 0.2802 |
| mstl_182 vs chronos2_84 | -0.0245 | 0.1045 | 0.3067 | -0.0075 | 0.0174 | 0.0799 | 0.1686 |
| mstl_182 vs timesfm25_84 | 0.0412 | 0.2233 | 0.2459 | -0.0381 | 0.0085 | 0.0129 | -0.0686 |
| mstl_182 vs chronos2_fcst_84 | 0.0974 | 0.0342 | 0.3227 | -0.0210 | 0.0691 | 0.0771 | 0.1837 |
| mstl_182 vs chronos2_ft_84 | -0.0063 | 0.0984 | 0.2805 | -0.0278 | 0.0066 | 0.1038 | 0.1623 |
| lgbm_load_826_slow vs lgbm_price_826_slow | 0.4885 | 0.2199 | 0.1651 | 0.0203 | 0.0778 | 0.1802 | -0.0349 |
| lgbm_load_826_slow vs chronos2_84 | 0.1679 | 0.2088 | -0.0112 | 0.1157 | 0.1611 | -0.0277 | 0.0656 |
| lgbm_load_826_slow vs timesfm25_84 | 0.0753 | 0.0946 | 0.0491 | 0.1059 | 0.1153 | 0.0090 | 0.0780 |
| lgbm_load_826_slow vs chronos2_fcst_84 | 0.1347 | 0.1058 | 0.0564 | -0.0236 | 0.1326 | 0.1234 | 0.1279 |
| lgbm_load_826_slow vs chronos2_ft_84 | 0.1610 | 0.1111 | -0.0991 | 0.1130 | 0.1563 | -0.0284 | 0.0815 |
| lgbm_price_826_slow vs chronos2_84 | 0.6189 | 0.4110 | 0.0261 | -0.0888 | -0.0126 | -0.0256 | 0.2283 |
| lgbm_price_826_slow vs timesfm25_84 | 0.6906 | 0.3386 | -0.0010 | -0.0532 | 0.0396 | -0.1038 | 0.2299 |
| lgbm_price_826_slow vs chronos2_fcst_84 | 0.6252 | 0.3467 | 0.1939 | -0.1843 | 0.1193 | 0.1318 | 0.2608 |
| lgbm_price_826_slow vs chronos2_ft_84 | 0.6438 | 0.4102 | 0.0048 | -0.0942 | -0.0044 | -0.0245 | 0.2459 |
| chronos2_84 vs timesfm25_84 | -0.0185 | 0.0069 | 0.2312 | -0.0949 | 0.0201 | 0.0541 | -0.0642 |
| chronos2_84 vs chronos2_fcst_84 | 0.1293 | 0.1568 | 0.1580 | 0.1346 | 0.3093 | 0.0517 | -0.0315 |
| chronos2_84 vs chronos2_ft_84 | -0.1631 | 0.0401 | 0.1376 | -0.0887 | -0.0518 | -0.0167 | -0.2547 |
| timesfm25_84 vs chronos2_fcst_84 | 0.0772 | 0.1228 | 0.1573 | -0.0280 | 0.2793 | 0.1851 | -0.0112 |
| timesfm25_84 vs chronos2_ft_84 | 0.0167 | 0.0565 | 0.2030 | -0.0900 | 0.0761 | 0.0515 | -0.0413 |
| chronos2_fcst_84 vs chronos2_ft_84 | 0.1393 | 0.0869 | 0.0784 | 0.0909 | 0.2842 | 0.0745 | -0.0147 |

A test whose value lies outside plus or minus 0.207 (1.96 divided by the square root of the days) does not fit the assumption that the days are unrelated. 65 of the 196 tests of this experiment lie outside.

### Zones with a p-value below 0.05

| Pair | First better | Second better | Not significant |
|---|---|---|---|
| naive vs mstl_182 | 0 | 7 | 0 |
| naive vs lgbm_load_826_slow | 0 | 7 | 0 |
| naive vs lgbm_price_826_slow | 0 | 7 | 0 |
| naive vs chronos2_84 | 0 | 7 | 0 |
| naive vs timesfm25_84 | 0 | 7 | 0 |
| naive vs chronos2_fcst_84 | 0 | 7 | 0 |
| naive vs chronos2_ft_84 | 0 | 7 | 0 |
| mstl_182 vs lgbm_load_826_slow | 0 | 4 | 3 |
| mstl_182 vs lgbm_price_826_slow | 3 | 1 | 3 |
| mstl_182 vs chronos2_84 | 0 | 0 | 7 |
| mstl_182 vs timesfm25_84 | 0 | 1 | 6 |
| mstl_182 vs chronos2_fcst_84 | 0 | 7 | 0 |
| mstl_182 vs chronos2_ft_84 | 0 | 0 | 7 |
| lgbm_load_826_slow vs lgbm_price_826_slow | 7 | 0 | 0 |
| lgbm_load_826_slow vs chronos2_84 | 4 | 0 | 3 |
| lgbm_load_826_slow vs timesfm25_84 | 5 | 0 | 2 |
| lgbm_load_826_slow vs chronos2_fcst_84 | 0 | 4 | 3 |
| lgbm_load_826_slow vs chronos2_ft_84 | 4 | 0 | 3 |
| lgbm_price_826_slow vs chronos2_84 | 0 | 5 | 2 |
| lgbm_price_826_slow vs timesfm25_84 | 0 | 3 | 4 |
| lgbm_price_826_slow vs chronos2_fcst_84 | 0 | 6 | 1 |
| lgbm_price_826_slow vs chronos2_ft_84 | 0 | 5 | 2 |
| chronos2_84 vs timesfm25_84 | 2 | 0 | 5 |
| chronos2_84 vs chronos2_fcst_84 | 0 | 7 | 0 |
| chronos2_84 vs chronos2_ft_84 | 0 | 2 | 5 |
| timesfm25_84 vs chronos2_fcst_84 | 0 | 7 | 0 |
| timesfm25_84 vs chronos2_ft_84 | 0 | 2 | 5 |
| chronos2_fcst_84 vs chronos2_ft_84 | 7 | 0 | 0 |

## Notes

- No p-value is corrected for the number of tests. This file holds 392 tests.
- The normal distribution gives p-values that are a little smaller than Student t with n-1 degrees of freedom.
- The variance has no autocovariance term. The reference model naive uses the price of 7 days before, so the loss differences of a pair with naive can be related over several days, and its p-values can be too small.
- Zones with nearly the same prices are not independent tests.
- The experiments cover the same days, so their tests are not independent of each other.
