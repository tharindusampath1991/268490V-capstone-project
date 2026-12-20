# Diebold-Mariano test, validation days, core zones

This file is written by `python -m epf.evaluation.significance --split validation` from `daily_core.csv` and is not edited by hand.

Models: naive, mstl_182, lgbm_load_826_slow, lgbm_price_826_slow, chronos2_84, timesfm25_84, chronos2_fcst_84, chronos2_ft_84.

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
| naive vs lgbm_price_826_slow | <0.0001 | <0.0001 | <0.0001 | 0.0010 | 0.0002 | <0.0001 | <0.0001 |
| naive vs chronos2_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs timesfm25_84 | <0.0001 | <0.0001 | <0.0001 | 0.0002 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | 0.0002 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_ft_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs lgbm_load_826_slow | <0.0001 | 0.0012 | <0.0001 | 0.0424 | 0.0014 | <0.0001 | <0.0001 |
| mstl_182 vs lgbm_price_826_slow | 0.6573 | 0.0851 | 0.1257 | 0.0456 | 0.1004 | 0.5743 | 0.0296 |
| mstl_182 vs chronos2_84 | 0.0005 | <0.0001 | <0.0001 | 0.0048 | 0.0079 | 0.0015 | <0.0001 |
| mstl_182 vs timesfm25_84 | 0.1287 | 0.3270 | 0.1083 | 0.2970 | 0.7808 | 0.0589 | 0.0005 |
| mstl_182 vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | 0.0068 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs chronos2_ft_84 | 0.0003 | <0.0001 | <0.0001 | 0.0028 | 0.0036 | 0.0013 | <0.0001 |
| lgbm_load_826_slow vs lgbm_price_826_slow | <0.0001 | 0.1249 | 0.0003 | 0.3659 | 0.0361 | <0.0001 | <0.0001 |
| lgbm_load_826_slow vs chronos2_84 | 0.0123 | 0.0854 | 0.4746 | 0.9742 | 0.0496 | 0.1144 | 0.4618 |
| lgbm_load_826_slow vs timesfm25_84 | <0.0001 | 0.0040 | 0.0008 | 0.3533 | 0.0094 | 0.0028 | 0.0070 |
| lgbm_load_826_slow vs chronos2_fcst_84 | 0.0919 | 0.0004 | <0.0001 | 0.6621 | 0.1066 | 0.4826 | <0.0001 |
| lgbm_load_826_slow vs chronos2_ft_84 | 0.0156 | 0.0589 | 0.4068 | 0.9607 | 0.0590 | 0.1205 | 0.4912 |
| lgbm_price_826_slow vs chronos2_84 | 0.0002 | 0.0008 | 0.0021 | 0.5207 | 0.5873 | 0.0007 | 0.0002 |
| lgbm_price_826_slow vs timesfm25_84 | 0.0042 | 0.2857 | 0.5756 | 0.6004 | 0.4345 | 0.0980 | 0.1177 |
| lgbm_price_826_slow vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | 0.2656 | 0.0025 | <0.0001 | <0.0001 |
| lgbm_price_826_slow vs chronos2_ft_84 | <0.0001 | 0.0004 | 0.0012 | 0.4906 | 0.5385 | 0.0007 | <0.0001 |
| chronos2_84 vs timesfm25_84 | 0.1416 | <0.0001 | <0.0001 | 0.1351 | 0.1147 | 0.0345 | 0.0143 |
| chronos2_84 vs chronos2_fcst_84 | <0.0001 | 0.0399 | 0.0096 | 0.5814 | 0.0015 | 0.0120 | 0.0004 |
| chronos2_84 vs chronos2_ft_84 | 0.0889 | 0.0678 | 0.1810 | 0.8289 | 0.6697 | 0.9003 | 0.6069 |
| timesfm25_84 vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | 0.1773 | 0.0012 | 0.0008 | <0.0001 |
| timesfm25_84 vs chronos2_ft_84 | 0.1146 | <0.0001 | <0.0001 | 0.1150 | 0.0946 | 0.0350 | 0.0075 |
| chronos2_fcst_84 vs chronos2_ft_84 | <0.0001 | 0.0629 | 0.0135 | 0.5898 | 0.0018 | 0.0109 | 0.0003 |

### Statistic

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 3.6784 | 5.8166 | 3.5769 | 2.5442 | 3.2275 | 3.5770 | 3.6517 |
| naive vs lgbm_load_826_slow | 7.3469 | 7.7509 | 6.0235 | 3.5536 | 5.0927 | 6.1036 | 6.7757 |
| naive vs lgbm_price_826_slow | 3.9452 | 6.2494 | 4.4928 | 3.2948 | 3.7403 | 4.3263 | 5.2739 |
| naive vs chronos2_84 | 5.5959 | 7.6368 | 5.8636 | 3.9262 | 4.3670 | 5.9832 | 6.4543 |
| naive vs timesfm25_84 | 5.5310 | 6.3766 | 4.1930 | 3.6652 | 4.2787 | 5.7121 | 6.0162 |
| naive vs chronos2_fcst_84 | 7.4436 | 8.1869 | 6.9797 | 3.6890 | 5.2530 | 6.5774 | 7.8249 |
| naive vs chronos2_ft_84 | 5.6585 | 7.7381 | 5.9268 | 3.9199 | 4.3659 | 5.9403 | 6.4621 |
| mstl_182 vs lgbm_load_826_slow | 4.1257 | 3.2501 | 3.9603 | 2.0300 | 3.1917 | 3.9261 | 4.5096 |
| mstl_182 vs lgbm_price_826_slow | -0.4436 | 1.7220 | 1.5313 | 1.9992 | 1.6431 | 0.5618 | 2.1749 |
| mstl_182 vs chronos2_84 | 3.4689 | 6.1063 | 5.3798 | 2.8170 | 2.6575 | 3.1816 | 4.5587 |
| mstl_182 vs timesfm25_84 | 1.5192 | 0.9801 | 1.6061 | 1.0430 | 0.2783 | 1.8888 | 3.5014 |
| mstl_182 vs chronos2_fcst_84 | 6.2155 | 7.3870 | 7.4966 | 2.7088 | 4.6681 | 5.0188 | 6.7740 |
| mstl_182 vs chronos2_ft_84 | 3.5916 | 6.4777 | 5.5883 | 2.9874 | 2.9090 | 3.2216 | 4.7346 |
| lgbm_load_826_slow vs lgbm_price_826_slow | -5.4211 | -1.5344 | -3.5790 | -0.9042 | -2.0954 | -5.6846 | -4.7939 |
| lgbm_load_826_slow vs chronos2_84 | -2.5030 | 1.7204 | 0.7151 | 0.0324 | -1.9638 | -1.5787 | -0.7358 |
| lgbm_load_826_slow vs timesfm25_84 | -3.9317 | -2.8780 | -3.3699 | -0.9282 | -2.5981 | -2.9870 | -2.6980 |
| lgbm_load_826_slow vs chronos2_fcst_84 | 1.6856 | 3.5196 | 4.1251 | 0.4370 | 1.6137 | 0.7021 | 4.2911 |
| lgbm_load_826_slow vs chronos2_ft_84 | -2.4185 | 1.8887 | 0.8296 | 0.0493 | -1.8879 | -1.5528 | -0.6884 |
| lgbm_price_826_slow vs chronos2_84 | 3.7602 | 3.3450 | 3.0712 | 0.6423 | 0.5428 | 3.3759 | 3.7673 |
| lgbm_price_826_slow vs timesfm25_84 | 2.8652 | -1.0676 | -0.5599 | -0.5238 | -0.7816 | 1.6548 | 1.5645 |
| lgbm_price_826_slow vs chronos2_fcst_84 | 6.5340 | 4.7784 | 5.2757 | 1.1132 | 3.0249 | 4.4323 | 6.3484 |
| lgbm_price_826_slow vs chronos2_ft_84 | 3.8964 | 3.5386 | 3.2328 | 0.6893 | 0.6151 | 3.3837 | 4.0283 |
| chronos2_84 vs timesfm25_84 | -1.4698 | -5.5028 | -5.4061 | -1.4944 | -1.5775 | -2.1139 | -2.4503 |
| chronos2_84 vs chronos2_fcst_84 | 4.0099 | 2.0548 | 2.5910 | 0.5513 | 3.1729 | 2.5125 | 3.5730 |
| chronos2_84 vs chronos2_ft_84 | 1.7010 | 1.8260 | 1.3376 | 0.2161 | 0.4266 | 0.1253 | 0.5145 |
| timesfm25_84 vs chronos2_fcst_84 | 6.0398 | 6.3282 | 6.8663 | 1.3490 | 3.2330 | 3.3664 | 5.2167 |
| timesfm25_84 vs chronos2_ft_84 | 1.5778 | 5.6903 | 5.5965 | 1.5762 | 1.6715 | 2.1083 | 2.6735 |
| chronos2_fcst_84 vs chronos2_ft_84 | -3.9496 | -1.8602 | -2.4697 | -0.5392 | -3.1195 | -2.5448 | -3.5930 |

### Lag-1 autocorrelation of d

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 0.2040 | 0.4164 | 0.4763 | -0.0184 | -0.1318 | 0.2102 | 0.2029 |
| naive vs lgbm_load_826_slow | 0.3670 | 0.5091 | 0.5886 | -0.0906 | -0.2487 | 0.2580 | 0.3131 |
| naive vs lgbm_price_826_slow | 0.3560 | 0.4318 | 0.4583 | -0.1316 | -0.1919 | 0.2956 | 0.3253 |
| naive vs chronos2_84 | 0.1871 | 0.4359 | 0.5057 | -0.1298 | -0.2071 | 0.2913 | 0.3203 |
| naive vs timesfm25_84 | 0.2773 | 0.4420 | 0.4726 | -0.0038 | -0.1246 | 0.2449 | 0.2605 |
| naive vs chronos2_fcst_84 | 0.4377 | 0.4815 | 0.5022 | -0.1346 | -0.1580 | 0.2587 | 0.3449 |
| naive vs chronos2_ft_84 | 0.2033 | 0.4321 | 0.5028 | -0.1178 | -0.1987 | 0.2909 | 0.3220 |
| mstl_182 vs lgbm_load_826_slow | 0.1233 | -0.1907 | 0.2204 | -0.0155 | 0.0570 | 0.0959 | 0.0278 |
| mstl_182 vs lgbm_price_826_slow | -0.0769 | -0.1616 | 0.1367 | -0.1652 | 0.0960 | -0.0327 | 0.0461 |
| mstl_182 vs chronos2_84 | 0.2500 | -0.0312 | -0.0256 | -0.2019 | -0.1311 | -0.1000 | -0.1126 |
| mstl_182 vs timesfm25_84 | -0.1972 | -0.1086 | 0.0986 | 0.1052 | 0.1689 | 0.0428 | -0.1569 |
| mstl_182 vs chronos2_fcst_84 | -0.0671 | 0.0033 | 0.1008 | -0.0638 | -0.0487 | 0.0366 | 0.0190 |
| mstl_182 vs chronos2_ft_84 | 0.2531 | -0.0459 | -0.0154 | -0.1987 | -0.1167 | -0.1047 | -0.1192 |
| lgbm_load_826_slow vs lgbm_price_826_slow | 0.1282 | 0.1800 | 0.1277 | 0.1897 | 0.0699 | -0.1377 | 0.0548 |
| lgbm_load_826_slow vs chronos2_84 | 0.1415 | 0.1640 | 0.2197 | -0.0682 | -0.0571 | 0.0646 | -0.0113 |
| lgbm_load_826_slow vs timesfm25_84 | 0.2222 | 0.1510 | 0.2089 | 0.0116 | 0.0438 | 0.2139 | 0.0544 |
| lgbm_load_826_slow vs chronos2_fcst_84 | 0.3916 | 0.0290 | 0.2093 | 0.0102 | 0.1529 | -0.1217 | 0.0055 |
| lgbm_load_826_slow vs chronos2_ft_84 | 0.1479 | 0.1474 | 0.2271 | -0.0647 | -0.0611 | 0.0476 | -0.0349 |
| lgbm_price_826_slow vs chronos2_84 | -0.2102 | 0.1224 | 0.1619 | -0.2340 | 0.0439 | 0.2406 | 0.0427 |
| lgbm_price_826_slow vs timesfm25_84 | -0.0598 | 0.1262 | 0.1971 | -0.2059 | 0.0148 | 0.2461 | 0.1554 |
| lgbm_price_826_slow vs chronos2_fcst_84 | 0.1549 | 0.1463 | 0.1412 | -0.0252 | 0.0373 | -0.0575 | 0.1107 |
| lgbm_price_826_slow vs chronos2_ft_84 | -0.2032 | 0.1068 | 0.1648 | -0.2361 | 0.0182 | 0.2289 | 0.0108 |
| chronos2_84 vs timesfm25_84 | -0.3548 | 0.1465 | 0.2289 | 0.2540 | 0.3060 | 0.1034 | 0.0718 |
| chronos2_84 vs chronos2_fcst_84 | 0.1276 | 0.1092 | 0.0323 | 0.2127 | -0.0796 | -0.1199 | -0.0413 |
| chronos2_84 vs chronos2_ft_84 | -0.1696 | 0.0356 | -0.0320 | -0.1169 | -0.1980 | -0.1172 | -0.1090 |
| timesfm25_84 vs chronos2_fcst_84 | 0.0113 | 0.0443 | 0.1421 | 0.2060 | 0.1179 | 0.0065 | 0.1013 |
| timesfm25_84 vs chronos2_ft_84 | -0.3394 | 0.1296 | 0.2377 | 0.2593 | 0.3021 | 0.0919 | 0.0504 |
| chronos2_fcst_84 vs chronos2_ft_84 | 0.1354 | 0.1020 | 0.0361 | 0.1749 | -0.0825 | -0.1076 | -0.0572 |

A test whose value lies outside plus or minus 0.253 (1.96 divided by the square root of the days) does not fit the assumption that the days are unrelated. 37 of the 196 tests of this experiment lie outside.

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
| mstl_182 vs lgbm_load_826_slow | 0 | 7 | 0 |
| mstl_182 vs lgbm_price_826_slow | 0 | 2 | 5 |
| mstl_182 vs chronos2_84 | 0 | 7 | 0 |
| mstl_182 vs timesfm25_84 | 0 | 1 | 6 |
| mstl_182 vs chronos2_fcst_84 | 0 | 7 | 0 |
| mstl_182 vs chronos2_ft_84 | 0 | 7 | 0 |
| lgbm_load_826_slow vs lgbm_price_826_slow | 5 | 0 | 2 |
| lgbm_load_826_slow vs chronos2_84 | 2 | 0 | 5 |
| lgbm_load_826_slow vs timesfm25_84 | 6 | 0 | 1 |
| lgbm_load_826_slow vs chronos2_fcst_84 | 0 | 3 | 4 |
| lgbm_load_826_slow vs chronos2_ft_84 | 1 | 0 | 6 |
| lgbm_price_826_slow vs chronos2_84 | 0 | 5 | 2 |
| lgbm_price_826_slow vs timesfm25_84 | 0 | 1 | 6 |
| lgbm_price_826_slow vs chronos2_fcst_84 | 0 | 6 | 1 |
| lgbm_price_826_slow vs chronos2_ft_84 | 0 | 5 | 2 |
| chronos2_84 vs timesfm25_84 | 4 | 0 | 3 |
| chronos2_84 vs chronos2_fcst_84 | 0 | 6 | 1 |
| chronos2_84 vs chronos2_ft_84 | 0 | 0 | 7 |
| timesfm25_84 vs chronos2_fcst_84 | 0 | 6 | 1 |
| timesfm25_84 vs chronos2_ft_84 | 0 | 4 | 3 |
| chronos2_fcst_84 vs chronos2_ft_84 | 5 | 0 | 2 |

## Experiment Q, 60 days

### p-value

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | <0.0001 | <0.0001 | 0.0002 | 0.0058 | 0.0004 | 0.0002 | 0.0003 |
| naive vs lgbm_load_826_slow | <0.0001 | <0.0001 | <0.0001 | 0.0006 | <0.0001 | <0.0001 | <0.0001 |
| naive vs lgbm_price_826_slow | 0.0015 | <0.0001 | 0.0001 | 0.0008 | 0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_84 | <0.0001 | <0.0001 | <0.0001 | 0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs timesfm25_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | 0.0002 | <0.0001 | <0.0001 | <0.0001 |
| naive vs chronos2_ft_84 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs lgbm_load_826_slow | 0.0014 | 0.0088 | 0.0059 | 0.5520 | 0.2286 | <0.0001 | <0.0001 |
| mstl_182 vs lgbm_price_826_slow | 0.0036 | 0.1369 | 0.5838 | 0.6125 | 0.8424 | 0.8141 | 0.1468 |
| mstl_182 vs chronos2_84 | 0.2106 | <0.0001 | <0.0001 | 0.0768 | 0.5564 | 0.0052 | <0.0001 |
| mstl_182 vs timesfm25_84 | 0.5715 | 0.6133 | 0.6070 | 0.0957 | 0.1648 | 0.3184 | 0.0009 |
| mstl_182 vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | 0.0028 | <0.0001 | <0.0001 | <0.0001 |
| mstl_182 vs chronos2_ft_84 | 0.1036 | <0.0001 | <0.0001 | 0.0735 | 0.4153 | 0.0050 | <0.0001 |
| lgbm_load_826_slow vs lgbm_price_826_slow | <0.0001 | 0.3307 | <0.0001 | 0.7900 | 0.1020 | <0.0001 | <0.0001 |
| lgbm_load_826_slow vs chronos2_84 | 0.0485 | 0.1302 | 0.3373 | 0.4382 | 0.4272 | 0.1067 | 0.9013 |
| lgbm_load_826_slow vs timesfm25_84 | 0.0005 | 0.0353 | 0.0305 | 0.5250 | 0.6599 | 0.0002 | 0.1650 |
| lgbm_load_826_slow vs chronos2_fcst_84 | 0.0033 | 0.0002 | <0.0001 | 0.1289 | 0.1526 | 0.4766 | 0.0040 |
| lgbm_load_826_slow vs chronos2_ft_84 | 0.0606 | 0.1124 | 0.2487 | 0.4270 | 0.5100 | 0.1217 | 0.9002 |
| lgbm_price_826_slow vs chronos2_84 | 0.0007 | 0.0339 | 0.0004 | 0.2133 | 0.5005 | 0.0033 | <0.0001 |
| lgbm_price_826_slow vs timesfm25_84 | 0.0377 | 0.0920 | 0.3712 | 0.2776 | 0.1594 | 0.3254 | 0.0065 |
| lgbm_price_826_slow vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | 0.0432 | 0.0004 | <0.0001 | <0.0001 |
| lgbm_price_826_slow vs chronos2_ft_84 | 0.0002 | 0.0304 | 0.0002 | 0.2035 | 0.3791 | 0.0025 | <0.0001 |
| chronos2_84 vs timesfm25_84 | 0.0771 | 0.0001 | 0.0008 | 0.5999 | 0.3230 | 0.0144 | 0.0296 |
| chronos2_84 vs chronos2_fcst_84 | <0.0001 | 0.0132 | 0.0009 | 0.1575 | <0.0001 | 0.0004 | 0.0022 |
| chronos2_84 vs chronos2_ft_84 | 0.2033 | 0.8503 | 0.0906 | 0.8112 | 0.0272 | 0.6177 | 0.9786 |
| timesfm25_84 vs chronos2_fcst_84 | <0.0001 | <0.0001 | <0.0001 | 0.0554 | 0.0004 | <0.0001 | <0.0001 |
| timesfm25_84 vs chronos2_ft_84 | 0.0232 | 0.0001 | 0.0003 | 0.5227 | 0.5440 | 0.0081 | 0.0231 |
| chronos2_fcst_84 vs chronos2_ft_84 | <0.0001 | 0.0143 | 0.0015 | 0.1942 | <0.0001 | 0.0011 | 0.0017 |

### Statistic

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 5.2489 | 6.2099 | 3.6653 | 2.7582 | 3.5502 | 3.7117 | 3.6529 |
| naive vs lgbm_load_826_slow | 7.1025 | 7.5163 | 5.5331 | 3.4205 | 4.6639 | 6.2177 | 6.7240 |
| naive vs lgbm_price_826_slow | 3.1771 | 5.9734 | 3.8398 | 3.3545 | 3.8244 | 4.1033 | 5.0514 |
| naive vs chronos2_84 | 5.1519 | 7.6215 | 5.3078 | 3.8721 | 4.0338 | 6.0604 | 6.6570 |
| naive vs timesfm25_84 | 4.4071 | 5.0264 | 4.1908 | 3.9433 | 4.5044 | 5.3124 | 6.2458 |
| naive vs chronos2_fcst_84 | 7.6369 | 8.4914 | 6.8875 | 3.7633 | 4.9090 | 6.7794 | 7.5049 |
| naive vs chronos2_ft_84 | 5.4605 | 7.8690 | 5.4042 | 4.0079 | 4.1753 | 6.1725 | 6.7475 |
| mstl_182 vs lgbm_load_826_slow | 3.1936 | 2.6198 | 2.7556 | 0.5948 | 1.2041 | 4.0081 | 4.0753 |
| mstl_182 vs lgbm_price_826_slow | -2.9153 | 1.4876 | -0.5478 | 0.5065 | -0.1988 | 0.2352 | 1.4510 |
| mstl_182 vs chronos2_84 | 1.2518 | 4.7405 | 4.1081 | 1.7698 | 0.5882 | 2.7920 | 5.2763 |
| mstl_182 vs timesfm25_84 | -0.5658 | -0.5054 | 0.5143 | 1.6658 | 1.3892 | 0.9978 | 3.3223 |
| mstl_182 vs chronos2_fcst_84 | 6.3434 | 7.0100 | 6.4164 | 2.9843 | 4.6327 | 5.0673 | 6.7314 |
| mstl_182 vs chronos2_ft_84 | 1.6275 | 4.9725 | 4.3774 | 1.7895 | 0.8146 | 2.8089 | 5.2790 |
| lgbm_load_826_slow vs lgbm_price_826_slow | -5.3120 | -0.9727 | -4.8640 | -0.2663 | -1.6354 | -5.5264 | -4.7277 |
| lgbm_load_826_slow vs chronos2_84 | -1.9726 | 1.5133 | 0.9594 | 0.7753 | -0.7940 | -1.6131 | 0.1240 |
| lgbm_load_826_slow vs timesfm25_84 | -3.4705 | -2.1048 | -2.1637 | 0.6357 | -0.4401 | -3.6997 | -1.3885 |
| lgbm_load_826_slow vs chronos2_fcst_84 | 2.9372 | 3.6722 | 5.4388 | 1.5185 | 1.4305 | 0.7118 | 2.8818 |
| lgbm_load_826_slow vs chronos2_ft_84 | -1.8762 | 1.5877 | 1.1534 | 0.7943 | -0.6588 | -1.5477 | 0.1254 |
| lgbm_price_826_slow vs chronos2_84 | 3.3957 | 2.1211 | 3.5717 | 1.2445 | 0.6737 | 2.9413 | 4.2591 |
| lgbm_price_826_slow vs timesfm25_84 | 2.0778 | -1.6852 | 0.8941 | 1.0858 | 1.4070 | 0.9833 | 2.7189 |
| lgbm_price_826_slow vs chronos2_fcst_84 | 6.8648 | 4.4071 | 7.1752 | 2.0216 | 3.5545 | 5.8444 | 6.6781 |
| lgbm_price_826_slow vs chronos2_ft_84 | 3.6781 | 2.1643 | 3.7518 | 1.2718 | 0.8795 | 3.0184 | 4.4842 |
| chronos2_84 vs timesfm25_84 | -1.7676 | -3.8124 | -3.3469 | -0.5245 | 0.9884 | -2.4477 | -2.1755 |
| chronos2_84 vs chronos2_fcst_84 | 6.1679 | 2.4796 | 3.3294 | 1.4134 | 4.6689 | 3.5317 | 3.0564 |
| chronos2_84 vs chronos2_ft_84 | 1.2721 | 0.1887 | 1.6922 | 0.2389 | 2.2086 | 0.4992 | -0.0268 |
| timesfm25_84 vs chronos2_fcst_84 | 6.2787 | 5.3089 | 5.8602 | 1.9159 | 3.5225 | 4.4355 | 4.1051 |
| timesfm25_84 vs chronos2_ft_84 | 2.2699 | 3.7998 | 3.5775 | 0.6392 | -0.6068 | 2.6498 | 2.2711 |
| chronos2_fcst_84 vs chronos2_ft_84 | -6.2825 | -2.4486 | -3.1673 | -1.2983 | -4.2731 | -3.2635 | -3.1402 |

### Lag-1 autocorrelation of d

| Pair | DE_LU | FR | ES | SE_1 | SE_2 | SE_3 | SE_4 |
|---|---|---|---|---|---|---|---|
| naive vs mstl_182 | 0.2685 | 0.4632 | 0.4804 | -0.0508 | -0.0545 | 0.1984 | 0.1571 |
| naive vs lgbm_load_826_slow | 0.3857 | 0.4971 | 0.5585 | -0.0198 | -0.0539 | 0.2422 | 0.3014 |
| naive vs lgbm_price_826_slow | 0.3829 | 0.4137 | 0.4640 | -0.1073 | -0.0300 | 0.2716 | 0.3374 |
| naive vs chronos2_84 | 0.1277 | 0.3385 | 0.5077 | -0.1411 | -0.1341 | 0.1957 | 0.1847 |
| naive vs timesfm25_84 | 0.1966 | 0.3214 | 0.3943 | -0.1353 | -0.1737 | 0.1474 | 0.1629 |
| naive vs chronos2_fcst_84 | 0.3634 | 0.3979 | 0.5123 | -0.1306 | -0.1811 | 0.2180 | 0.2598 |
| naive vs chronos2_ft_84 | 0.1614 | 0.3556 | 0.5167 | -0.1349 | -0.1229 | 0.2126 | 0.1939 |
| mstl_182 vs lgbm_load_826_slow | -0.1439 | -0.1557 | 0.1135 | 0.0439 | 0.1100 | 0.0339 | 0.0690 |
| mstl_182 vs lgbm_price_826_slow | 0.1596 | -0.1560 | 0.1103 | -0.0546 | 0.0539 | -0.0200 | 0.0129 |
| mstl_182 vs chronos2_84 | 0.0161 | -0.0603 | -0.0113 | -0.4047 | -0.2115 | 0.1198 | 0.1310 |
| mstl_182 vs timesfm25_84 | 0.0273 | 0.0520 | -0.1432 | -0.3315 | -0.0979 | 0.0194 | -0.0990 |
| mstl_182 vs chronos2_fcst_84 | 0.2525 | -0.1683 | 0.1775 | -0.2124 | -0.0743 | 0.1334 | 0.0999 |
| mstl_182 vs chronos2_ft_84 | 0.1024 | -0.0174 | 0.0340 | -0.3847 | -0.1986 | 0.1139 | 0.1081 |
| lgbm_load_826_slow vs lgbm_price_826_slow | 0.2870 | 0.1713 | 0.1639 | 0.0394 | -0.0103 | 0.0121 | 0.2221 |
| lgbm_load_826_slow vs chronos2_84 | -0.3401 | -0.0193 | 0.0714 | 0.0448 | 0.1501 | 0.0184 | 0.0991 |
| lgbm_load_826_slow vs timesfm25_84 | -0.2687 | 0.1190 | -0.0672 | 0.0884 | 0.1594 | 0.1055 | 0.0947 |
| lgbm_load_826_slow vs chronos2_fcst_84 | -0.1007 | -0.0204 | 0.1642 | 0.0973 | 0.0497 | 0.0038 | -0.0433 |
| lgbm_load_826_slow vs chronos2_ft_84 | -0.3023 | 0.0229 | 0.0763 | 0.0533 | 0.1410 | 0.0095 | 0.0781 |
| lgbm_price_826_slow vs chronos2_84 | 0.2528 | 0.1303 | 0.0301 | -0.0281 | 0.0251 | -0.0495 | 0.0764 |
| lgbm_price_826_slow vs timesfm25_84 | 0.1922 | 0.0660 | -0.0789 | 0.0154 | -0.0250 | 0.0257 | 0.0393 |
| lgbm_price_826_slow vs chronos2_fcst_84 | 0.3832 | 0.1939 | 0.2353 | 0.0801 | -0.0849 | 0.0614 | 0.1280 |
| lgbm_price_826_slow vs chronos2_ft_84 | 0.3166 | 0.1612 | 0.0298 | -0.0359 | 0.0185 | -0.0335 | 0.0745 |
| chronos2_84 vs timesfm25_84 | -0.2776 | 0.2438 | 0.0025 | -0.0705 | -0.0495 | -0.1144 | -0.0692 |
| chronos2_84 vs chronos2_fcst_84 | 0.0040 | -0.1300 | -0.0050 | -0.0713 | -0.0916 | -0.2099 | -0.0355 |
| chronos2_84 vs chronos2_ft_84 | -0.1859 | -0.0976 | -0.1239 | -0.0896 | 0.1116 | -0.1204 | -0.0301 |
| timesfm25_84 vs chronos2_fcst_84 | -0.0059 | 0.1575 | -0.0166 | -0.1655 | -0.1249 | -0.1259 | -0.0050 |
| timesfm25_84 vs chronos2_ft_84 | -0.2332 | 0.2284 | -0.0062 | -0.0200 | -0.0934 | -0.1090 | -0.0694 |
| chronos2_fcst_84 vs chronos2_ft_84 | 0.0879 | -0.1253 | 0.0170 | -0.0874 | -0.1425 | -0.1800 | -0.0789 |

A test whose value lies outside plus or minus 0.253 (1.96 divided by the square root of the days) does not fit the assumption that the days are unrelated. 32 of the 196 tests of this experiment lie outside.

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
| mstl_182 vs lgbm_load_826_slow | 0 | 5 | 2 |
| mstl_182 vs lgbm_price_826_slow | 1 | 0 | 6 |
| mstl_182 vs chronos2_84 | 0 | 4 | 3 |
| mstl_182 vs timesfm25_84 | 0 | 1 | 6 |
| mstl_182 vs chronos2_fcst_84 | 0 | 7 | 0 |
| mstl_182 vs chronos2_ft_84 | 0 | 4 | 3 |
| lgbm_load_826_slow vs lgbm_price_826_slow | 4 | 0 | 3 |
| lgbm_load_826_slow vs chronos2_84 | 1 | 0 | 6 |
| lgbm_load_826_slow vs timesfm25_84 | 4 | 0 | 3 |
| lgbm_load_826_slow vs chronos2_fcst_84 | 0 | 4 | 3 |
| lgbm_load_826_slow vs chronos2_ft_84 | 0 | 0 | 7 |
| lgbm_price_826_slow vs chronos2_84 | 0 | 5 | 2 |
| lgbm_price_826_slow vs timesfm25_84 | 0 | 2 | 5 |
| lgbm_price_826_slow vs chronos2_fcst_84 | 0 | 7 | 0 |
| lgbm_price_826_slow vs chronos2_ft_84 | 0 | 5 | 2 |
| chronos2_84 vs timesfm25_84 | 4 | 0 | 3 |
| chronos2_84 vs chronos2_fcst_84 | 0 | 6 | 1 |
| chronos2_84 vs chronos2_ft_84 | 0 | 1 | 6 |
| timesfm25_84 vs chronos2_fcst_84 | 0 | 6 | 1 |
| timesfm25_84 vs chronos2_ft_84 | 0 | 5 | 2 |
| chronos2_fcst_84 vs chronos2_ft_84 | 6 | 0 | 1 |

## Notes

- No p-value is corrected for the number of tests. This file holds 392 tests.
- The normal distribution gives p-values that are a little smaller than Student t with n-1 degrees of freedom.
- The variance has no autocovariance term. The reference model naive uses the price of 7 days before, so the loss differences of a pair with naive can be related over several days, and its p-values can be too small.
- Zones with nearly the same prices are not independent tests.
- The experiments cover the same days, so their tests are not independent of each other.
