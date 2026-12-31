# E3a results: accuracy

**Exploratory extension on previously examined Phase I data. Not independent validation.** Rules were fixed in `plan.md` before the run.

Run 20261222_232547. 12,893 identical targets, 8 stations, 2 folds, one day ahead.

## Primary result: damped persistence vs ridge (pooled)

- RMSE: damped persistence 0.6398, ridge 0.5432 °C
- Difference (damped − ridge): +0.0966 °C; 90% interval +0.0844 to +0.1092; 95% interval +0.0819 to +0.1120
- Equivalence rule (±0.02 °C): **complex better by more than margin**
- Ridge RMSE reduction vs damped persistence: 15.1% (95% interval 13.4% to 16.7%); 5% rule: **supported**
- Diebold-Mariano cross-check: 9.62 (positive favours ridge)
- Same conclusion for all block lengths and harmonic choices: **yes**

Differences below are always RMSE(first) − RMSE(second); positive means the second model is better.

## Pooled: every comparison

| Pair | Difference | 90% interval | 95% interval | Equivalence rule | Reduction (95%) | 5% rule | Blocks | DM |
|---|---|---|---|---|---|---|---|---|
| Damped vs Ridge | +0.0966 | +0.0844 to +0.1092 | +0.0819 to +0.1120 | complex better by more than margin | 15.1% (13.4 to 16.7) | supported | 128 | 9.62 |
| Naive vs Damped | +0.0269 | +0.0231 to +0.0304 | +0.0224 to +0.0311 | complex better by more than margin | 4.0% (3.5 to 4.5) | not supported | 128 | 8.58 |
| Climatology vs Damped | +1.2335 | +1.1563 to +1.3096 | +1.1421 to +1.3233 | complex better by more than margin | 65.8% (63.7 to 67.9) | supported | 128 | 15.17 |
| Naive vs Ridge | +0.1235 | +0.1088 to +0.1384 | +0.1062 to +0.1416 | complex better by more than margin | 18.5% (16.7 to 20.2) | supported | 128 | 9.90 |
| Damped vs Ridge_3f | -0.0007 | -0.0017 to +0.0003 | -0.0019 to +0.0005 | equivalent | -0.1% (-0.3 to 0.1) | not supported | 128 | -1.14 |
| Ridge_3f vs Ridge | +0.0973 | +0.0852 to +0.1099 | +0.0827 to +0.1125 | complex better by more than margin | 15.2% (13.5 to 16.8) | supported | 128 | 9.70 |

## Pooled: RMSE (°C)

| Group | Targets | Naive | Climatology | Damped | Ridge | Ridge_3f |
|---|---|---|---|---|---|---|
| all | 12,893 | 0.6667 | 1.8733 | 0.6398 | 0.5432 | 0.6405 |

## Station: RMSE (°C)

| Group | Targets | Naive | Climatology | Damped | Ridge | Ridge_3f |
|---|---|---|---|---|---|---|
| 03431514 | 2,208 | 0.3505 | 1.7082 | 0.3278 | 0.2979 | 0.3277 |
| 03451500 | 1,334 | 0.8626 | 2.1550 | 0.8380 | 0.6996 | 0.8392 |
| 05340500 | 2,076 | 0.6831 | 2.4109 | 0.6527 | 0.4870 | 0.6562 |
| 06805500 | 1,022 | 1.4298 | 2.7846 | 1.3744 | 1.2155 | 1.3729 |
| 09217000 | 952 | 1.0414 | 2.0799 | 0.9993 | 0.8787 | 0.9986 |
| 09380000 | 2,266 | 0.2130 | 1.1936 | 0.2107 | 0.2032 | 0.2108 |
| 12438000 | 825 | 0.1735 | 0.8664 | 0.1425 | 0.1403 | 0.1426 |
| 14211720 | 2,210 | 0.3352 | 1.4503 | 0.3160 | 0.2212 | 0.3193 |

### Station: damped persistence vs ridge

| Group | Difference | 90% interval | 95% interval | Equivalence rule | Reduction (95%) | 5% rule | Blocks |
|---|---|---|---|---|---|---|---|
| 03431514 | +0.0299 | +0.0230 to +0.0366 | +0.0217 to +0.0380 | complex better by more than margin | 9.1% (6.8 to 11.2) | supported | 79 |
| 03451500 | +0.1383 | +0.1142 to +0.1614 | +0.1100 to +0.1659 | complex better by more than margin | 16.5% (14.0 to 18.6) | supported | 46 |
| 05340500 | +0.1657 | +0.1401 to +0.1919 | +0.1349 to +0.1962 | complex better by more than margin | 25.4% (22.0 to 28.7) | supported | 78 |
| 06805500 | +0.1588 | +0.1105 to +0.2070 | +0.1021 to +0.2173 | complex better by more than margin | 11.6% (8.0 to 14.8) | supported | 44 |
| 09217000 | +0.1206 | +0.0904 to +0.1487 | +0.0845 to +0.1543 | complex better by more than margin | 12.1% (8.9 to 15.1) | supported | 37 |
| 09380000 | +0.0075 | +0.0042 to +0.0106 | +0.0035 to +0.0113 | equivalent | 3.5% (1.6 to 5.4) | uncertain | 79 |
| 12438000 | +0.0022 | -0.0003 to +0.0047 | -0.0008 to +0.0051 | equivalent | 1.6% (-0.6 to 3.5) | not supported | 33 |
| 14211720 | +0.0948 | +0.0822 to +0.1075 | +0.0800 to +0.1099 | complex better by more than margin | 30.0% (26.4 to 33.3) | supported | 79 |

## Fold: RMSE (°C)

| Group | Targets | Naive | Climatology | Damped | Ridge | Ridge_3f |
|---|---|---|---|---|---|---|
| 0 | 6,696 | 0.6798 | 1.9322 | 0.6523 | 0.5638 | 0.6531 |
| 1 | 6,197 | 0.6522 | 1.8074 | 0.6259 | 0.5200 | 0.6266 |

### Fold: damped persistence vs ridge

| Group | Difference | 90% interval | 95% interval | Equivalence rule | Reduction (95%) | 5% rule | Blocks |
|---|---|---|---|---|---|---|---|
| 0 | +0.0885 | +0.0733 to +0.1034 | +0.0703 to +0.1060 | complex better by more than margin | 13.6% (11.3 to 15.7) | supported | 76 |
| 1 | +0.1060 | +0.0865 to +0.1254 | +0.0835 to +0.1298 | complex better by more than margin | 16.9% (14.7 to 19.1) | supported | 60 |

## Season: RMSE (°C)

| Group | Targets | Naive | Climatology | Damped | Ridge | Ridge_3f |
|---|---|---|---|---|---|---|
| DJF | 2,448 | 0.4819 | 1.5269 | 0.4732 | 0.3889 | 0.4758 |
| JJA | 3,682 | 0.6372 | 1.8090 | 0.6159 | 0.5560 | 0.6154 |
| MAM | 3,322 | 0.8031 | 2.1063 | 0.7698 | 0.6442 | 0.7707 |
| SON | 3,441 | 0.6655 | 1.9248 | 0.6296 | 0.5162 | 0.6304 |

### Season: damped persistence vs ridge

| Group | Difference | 90% interval | 95% interval | Equivalence rule | Reduction (95%) | 5% rule | Blocks |
|---|---|---|---|---|---|---|---|
| DJF | +0.0843 | +0.0664 to +0.1044 | +0.0631 to +0.1091 | complex better by more than margin | 17.8% (15.3 to 20.2) | supported | 36 |
| JJA | +0.0599 | +0.0455 to +0.0738 | +0.0426 to +0.0766 | complex better by more than margin | 9.7% (7.0 to 12.4) | supported | 47 |
| MAM | +0.1255 | +0.1033 to +0.1456 | +0.0991 to +0.1492 | complex better by more than margin | 16.3% (13.9 to 19.0) | supported | 45 |
| SON | +0.1134 | +0.0865 to +0.1395 | +0.0826 to +0.1448 | complex better by more than margin | 18.0% (14.9 to 20.3) | supported | 41 |

## Station-fold: RMSE (°C)

| Group | Targets | Naive | Climatology | Damped | Ridge | Ridge_3f |
|---|---|---|---|---|---|---|
| 03431514 fold 0 | 1,093 | 0.3742 | 1.9314 | 0.3519 | 0.3141 | 0.3516 |
| 03431514 fold 1 | 1,115 | 0.3255 | 1.4565 | 0.3023 | 0.2811 | 0.3025 |
| 03451500 fold 0 | 672 | 0.8198 | 2.2020 | 0.7982 | 0.6605 | 0.7995 |
| 03451500 fold 1 | 662 | 0.9041 | 2.1062 | 0.8765 | 0.7372 | 0.8777 |
| 05340500 fold 0 | 1,097 | 0.6697 | 2.4982 | 0.6415 | 0.4944 | 0.6448 |
| 05340500 fold 1 | 979 | 0.6979 | 2.3091 | 0.6650 | 0.4785 | 0.6687 |
| 06805500 fold 0 | 553 | 1.4803 | 2.8101 | 1.4223 | 1.2827 | 1.4196 |
| 06805500 fold 1 | 469 | 1.3680 | 2.7542 | 1.3156 | 1.1313 | 1.3158 |
| 09217000 fold 0 | 632 | 0.9698 | 1.8668 | 0.9266 | 0.8343 | 0.9287 |
| 09217000 fold 1 | 320 | 1.1701 | 2.4467 | 1.1292 | 0.9604 | 1.1239 |
| 09380000 fold 0 | 1,125 | 0.1970 | 1.1778 | 0.1952 | 0.1885 | 0.1954 |
| 09380000 fold 1 | 1,141 | 0.2277 | 1.2089 | 0.2248 | 0.2167 | 0.2250 |
| 12438000 fold 0 | 439 | 0.1795 | 0.7214 | 0.1493 | 0.1454 | 0.1499 |
| 12438000 fold 1 | 386 | 0.1665 | 1.0062 | 0.1343 | 0.1342 | 0.1339 |
| 14211720 fold 0 | 1,085 | 0.3509 | 1.5052 | 0.3331 | 0.2364 | 0.3367 |
| 14211720 fold 1 | 1,125 | 0.3193 | 1.3953 | 0.2986 | 0.2055 | 0.3015 |

### Station-fold: damped persistence vs ridge

| Group | Difference | 90% interval | 95% interval | Equivalence rule | Reduction (95%) | 5% rule | Blocks |
|---|---|---|---|---|---|---|---|
| 03431514 fold 0 | +0.0378 | +0.0281 to +0.0471 | +0.0261 to +0.0490 | complex better by more than margin | 10.7% (7.7 to 13.3) | supported | 40 |
| 03431514 fold 1 | +0.0212 | +0.0118 to +0.0303 | +0.0101 to +0.0320 | complex better, size uncertain | 7.0% (3.4 to 10.4) | uncertain | 39 |
| 03451500 fold 0 | +0.1377 | +0.1073 to +0.1668 | +0.1019 to +0.1725 | complex better by more than margin | 17.3% (14.6 to 19.4) | supported | 23 |
| 03451500 fold 1 | +0.1393 | +0.1035 to +0.1752 | +0.0972 to +0.1825 | complex better by more than margin | 15.9% (12.0 to 19.4) | supported | 23 |
| 05340500 fold 0 | +0.1471 | +0.1160 to +0.1777 | +0.1095 to +0.1831 | complex better by more than margin | 22.9% (18.2 to 27.4) | supported | 40 |
| 05340500 fold 1 | +0.1865 | +0.1442 to +0.2256 | +0.1362 to +0.2329 | complex better by more than margin | 28.0% (23.1 to 32.2) | supported | 38 |
| 06805500 fold 0 | +0.1397 | +0.0771 to +0.1978 | +0.0667 to +0.2089 | complex better by more than margin | 9.8% (5.2 to 13.5) | supported | 23 |
| 06805500 fold 1 | +0.1843 | +0.1099 to +0.2663 | +0.0996 to +0.2830 | complex better by more than margin | 14.0% (8.6 to 18.9) | supported | 21 |
| 09217000 fold 0 | +0.0924 | +0.0574 to +0.1275 | +0.0507 to +0.1335 | complex better by more than margin | 10.0% (5.6 to 14.2) | supported | 25 |
| 09217000 fold 1 | +0.1688 | +0.1239 to +0.2089 | +0.1135 to +0.2160 | complex better by more than margin | 15.0% (11.4 to 19.4) | supported | 12 |
| 09380000 fold 0 | +0.0068 | +0.0033 to +0.0104 | +0.0027 to +0.0111 | equivalent | 3.5% (1.4 to 5.5) | uncertain | 40 |
| 09380000 fold 1 | +0.0081 | +0.0028 to +0.0131 | +0.0017 to +0.0140 | equivalent | 3.6% (0.8 to 6.3) | uncertain | 39 |
| 12438000 fold 0 | +0.0040 | +0.0000 to +0.0075 | -0.0008 to +0.0082 | equivalent | 2.7% (-0.6 to 5.4) | uncertain | 17 |
| 12438000 fold 1 | +0.0001 | -0.0026 to +0.0026 | -0.0031 to +0.0031 | equivalent | 0.1% (-2.4 to 2.3) | not supported | 16 |
| 14211720 fold 0 | +0.0967 | +0.0777 to +0.1159 | +0.0738 to +0.1194 | complex better by more than margin | 29.0% (23.6 to 34.1) | supported | 40 |
| 14211720 fold 1 | +0.0931 | +0.0768 to +0.1095 | +0.0737 to +0.1124 | complex better by more than margin | 31.2% (26.7 to 35.1) | supported | 39 |

## Station-season (point estimates only): RMSE (°C)

| Group | Targets | Naive | Climatology | Damped | Ridge | Ridge_3f |
|---|---|---|---|---|---|---|
| 03431514 DJF | 542 | 0.3218 | 1.5648 | 0.3176 | 0.2755 | 0.3166 |
| 03431514 JJA | 521 | 0.3412 | 1.8644 | 0.3321 | 0.3280 | 0.3320 |
| 03431514 MAM | 561 | 0.3720 | 1.9397 | 0.3419 | 0.3108 | 0.3419 |
| 03431514 SON | 584 | 0.3626 | 1.4296 | 0.3192 | 0.2763 | 0.3201 |
| 03451500 DJF | 360 | 1.0731 | 2.7688 | 1.0526 | 0.8656 | 1.0543 |
| 03451500 JJA | 322 | 0.5212 | 1.4747 | 0.5093 | 0.4655 | 0.5097 |
| 03451500 MAM | 300 | 0.9652 | 1.9127 | 0.9273 | 0.7477 | 0.9279 |
| 03451500 SON | 352 | 0.7744 | 2.1569 | 0.7468 | 0.6433 | 0.7490 |
| 05340500 DJF | 470 | 0.0810 | 0.8191 | 0.0947 | 0.1210 | 0.1296 |
| 05340500 JJA | 480 | 0.7560 | 2.3072 | 0.7355 | 0.5503 | 0.7370 |
| 05340500 MAM | 556 | 0.8424 | 3.0761 | 0.8068 | 0.6307 | 0.8094 |
| 05340500 SON | 570 | 0.7215 | 2.6274 | 0.6736 | 0.4567 | 0.6767 |
| 06805500 JJA | 486 | 1.1681 | 2.1791 | 1.1212 | 1.0837 | 1.1196 |
| 06805500 MAM | 293 | 1.7517 | 3.3530 | 1.6869 | 1.4363 | 1.6882 |
| 06805500 SON | 243 | 1.4729 | 3.0917 | 1.4138 | 1.1738 | 1.4086 |
| 09217000 DJF | 8 | 0.9526 | 2.1761 | 0.8928 | 0.7886 | 0.8896 |
| 09217000 JJA | 450 | 0.8399 | 2.0087 | 0.8230 | 0.7307 | 0.8183 |
| 09217000 MAM | 266 | 1.2153 | 2.1639 | 1.1604 | 1.0261 | 1.1615 |
| 09217000 SON | 228 | 1.1753 | 2.1143 | 1.1109 | 0.9591 | 1.1138 |
| 09380000 DJF | 542 | 0.1761 | 0.7950 | 0.1680 | 0.1650 | 0.1688 |
| 09380000 JJA | 559 | 0.1961 | 1.3087 | 0.1967 | 0.1863 | 0.1959 |
| 09380000 MAM | 578 | 0.1925 | 0.4173 | 0.1895 | 0.1822 | 0.1898 |
| 09380000 SON | 587 | 0.2710 | 1.7645 | 0.2703 | 0.2616 | 0.2707 |
| 12438000 JJA | 310 | 0.2085 | 0.9391 | 0.1854 | 0.1825 | 0.1864 |
| 12438000 MAM | 211 | 0.1658 | 1.1314 | 0.1135 | 0.1146 | 0.1127 |
| 12438000 SON | 304 | 0.1354 | 0.4994 | 0.1056 | 0.1016 | 0.1049 |
| 14211720 DJF | 526 | 0.3662 | 1.3259 | 0.3617 | 0.2495 | 0.3652 |
| 14211720 JJA | 554 | 0.3208 | 1.7147 | 0.2943 | 0.2169 | 0.3005 |
| 14211720 MAM | 557 | 0.3596 | 1.5614 | 0.3481 | 0.2293 | 0.3483 |
| 14211720 SON | 573 | 0.2917 | 1.1340 | 0.2520 | 0.1869 | 0.2561 |

## Pooled: other error measures

| Model | RMSE | MAE | Mean error |
|---|---|---|---|
| Naive | 0.6667 | 0.4081 | -0.0061 |
| Climatology | 1.8733 | 1.3880 | +0.0258 |
| Damped | 0.6398 | 0.3948 | -0.0057 |
| Ridge | 0.5432 | 0.3311 | -0.0041 |
| Ridge_3f | 0.6405 | 0.3967 | -0.0047 |
| Damped_1h | 0.6406 | 0.3965 | -0.0040 |
| Damped_3h | 0.6398 | 0.3935 | -0.0054 |

## Sensitivity of the pooled result

| Quantity | Pair | Group | Difference | 90% interval | 95% interval | Equivalence rule | Reduction (95%) | 5% rule | Blocks |
|---|---|---|---|---|---|---|---|---|---|
| pooled | Damped vs Ridge | 30-day blocks | +0.0966 | +0.0844 to +0.1092 | +0.0819 to +0.1120 | complex better by more than margin | 15.1% (13.4 to 16.7) | supported | 128 |
| pooled | Damped_1h vs Ridge | 30-day blocks | +0.0974 | +0.0853 to +0.1100 | +0.0828 to +0.1125 | complex better by more than margin | 15.2% (13.5 to 16.8) | supported | 128 |
| pooled | Damped_3h vs Ridge | 30-day blocks | +0.0966 | +0.0844 to +0.1094 | +0.0819 to +0.1121 | complex better by more than margin | 15.1% (13.4 to 16.7) | supported | 128 |
| mean of station RMSEs | Damped vs Ridge | 30-day blocks | +0.0897 | +0.0793 to +0.1002 | +0.0770 to +0.1023 | complex better by more than margin | 14.8% (13.2 to 16.1) | supported | 128 |
| pooled, stations also resampled | Damped vs Ridge | 30-day blocks | +0.0966 | +0.0624 to +0.1315 | +0.0557 to +0.1389 | complex better by more than margin | 15.1% (10.8 to 21.6) | supported | 128 |
| pooled | Damped vs Ridge | 14-day blocks | +0.0966 | +0.0856 to +0.1079 | +0.0835 to +0.1104 | complex better by more than margin | 15.1% (13.5 to 16.7) | supported | 270 |
| pooled | Damped_1h vs Ridge | 14-day blocks | +0.0974 | +0.0863 to +0.1087 | +0.0843 to +0.1111 | complex better by more than margin | 15.2% (13.6 to 16.8) | supported | 270 |
| pooled | Damped_3h vs Ridge | 14-day blocks | +0.0966 | +0.0855 to +0.1080 | +0.0836 to +0.1104 | complex better by more than margin | 15.1% (13.5 to 16.7) | supported | 270 |
| pooled | Damped vs Ridge | 60-day blocks | +0.0966 | +0.0843 to +0.1085 | +0.0821 to +0.1111 | complex better by more than margin | 15.1% (13.3 to 16.9) | supported | 65 |
| pooled | Damped_1h vs Ridge | 60-day blocks | +0.0974 | +0.0851 to +0.1093 | +0.0830 to +0.1118 | complex better by more than margin | 15.2% (13.4 to 17.1) | supported | 65 |
| pooled | Damped_3h vs Ridge | 60-day blocks | +0.0966 | +0.0842 to +0.1086 | +0.0820 to +0.1112 | complex better by more than margin | 15.1% (13.3 to 16.9) | supported | 65 |
| pooled | Damped vs Ridge | 90-day blocks | +0.0966 | +0.0854 to +0.1077 | +0.0834 to +0.1101 | complex better by more than margin | 15.1% (13.4 to 16.9) | supported | 45 |
| pooled | Damped_1h vs Ridge | 90-day blocks | +0.0974 | +0.0863 to +0.1085 | +0.0843 to +0.1107 | complex better by more than margin | 15.2% (13.4 to 17.1) | supported | 45 |
| pooled | Damped_3h vs Ridge | 90-day blocks | +0.0966 | +0.0854 to +0.1078 | +0.0834 to +0.1101 | complex better by more than margin | 15.1% (13.4 to 16.9) | supported | 45 |

## Fitted damping

| Station | Fold | Training rows | phi | phi, 1 harmonic | phi, 3 harmonics | Outside 0-1 | Ridge alpha |
|---|---|---|---|---|---|---|---|
| 03431514 | 0 | 2,161 | 0.9665 | 0.9676 | 0.9664 | False | 0.01 |
| 03431514 | 1 | 4,756 | 0.9778 | 0.9780 | 0.9777 | False | 0.01 |
| 03451500 | 0 | 1,306 | 0.9169 | 0.9184 | 0.9139 | False | 0.01 |
| 03451500 | 1 | 2,875 | 0.9183 | 0.9226 | 0.9179 | False | 0.01 |
| 05340500 | 0 | 2,103 | 0.9531 | 0.9630 | 0.9481 | False | 0.1 |
| 05340500 | 1 | 4,574 | 0.9566 | 0.9649 | 0.9527 | False | 0.01 |
| 06805500 | 0 | 1,004 | 0.8628 | 0.8756 | 0.8628 | False | 0.01 |
| 06805500 | 1 | 2,269 | 0.8663 | 0.8707 | 0.8661 | False | 0.1 |
| 09217000 | 0 | 1,327 | 0.8613 | 0.8770 | 0.8604 | False | 0.01 |
| 09217000 | 1 | 2,645 | 0.8585 | 0.8719 | 0.8583 | False | 0.01 |
| 09380000 | 0 | 2,216 | 0.9746 | 0.9762 | 0.9741 | False | 0.1 |
| 09380000 | 1 | 4,836 | 0.9745 | 0.9764 | 0.9738 | False | 0.01 |
| 12438000 | 0 | 1,032 | 0.9818 | 0.9883 | 0.9815 | False | 0.1 |
| 12438000 | 1 | 2,028 | 0.9790 | 0.9831 | 0.9789 | False | 0.01 |
| 14211720 | 0 | 1,025 | 0.9731 | 0.9876 | 0.9724 | False | 0.01 |
| 14211720 | 1 | 3,627 | 0.9783 | 0.9860 | 0.9781 | False | 0.1 |

## Days on which a forecast could be issued

Of 13,319 observed target days in the test windows, yesterday's reading existed for 13,252 (99.5%; naive, damped) and all seven previous days for 12,893 (96.8%; ridge). Days with no observed target cannot be counted here. Accuracy above uses only the shared targets.

![Damped vs ridge](damped_vs_ridge.png)
