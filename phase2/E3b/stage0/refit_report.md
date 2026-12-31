# E3b Stage 0: does refitting on training + validation change the contrasts?

**Exploratory, eight previously examined gauges.** Same test dates, features and alpha for both fits. deg C.

| Fold | Model | Contrast, training only | Contrast, refitted | Change (95% t interval over gauges) | SD of change | Largest gauge change | Change in own RMSE | Correlation with validation contrast: training only / refitted | Gauges changing side of 0.02 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | L0 | +1.4922 | +1.4372 | -0.0550 (-0.2103 to +0.1003) | 0.1858 | 0.4973 | -0.0567 | 0.73 / 0.68 | 0 of 8 |
| 0 | L1 | +0.0828 | +0.0838 | +0.0010 (-0.0013 to +0.0033) | 0.0027 | 0.0047 | -0.0008 | 0.98 / 0.97 | 0 of 8 |
| 0 | L2 | +0.0122 | +0.0116 | -0.0006 (-0.0028 to +0.0016) | 0.0027 | 0.0046 | -0.0023 | 0.28 / 0.25 | 0 of 8 |
| 0 | L3 | +0.0013 | +0.0003 | -0.0009 (-0.0027 to +0.0009) | 0.0022 | 0.0051 | -0.0027 | 0.78 / 0.24 | 0 of 8 |
| 0 | L4 | +0.0009 | -0.0002 | -0.0010 (-0.0026 to +0.0005) | 0.0019 | 0.0047 | -0.0028 | 0.09 / 0.20 | 0 of 8 |
| 0 | L5 | +0.0007 | -0.0011 | -0.0018 (-0.0044 to +0.0008) | 0.0031 | 0.0079 | -0.0036 | 0.15 / 0.36 | 0 of 8 |
| 0 | L6 | +0.0011 | -0.0010 | -0.0021 (-0.0047 to +0.0005) | 0.0031 | 0.0085 | -0.0039 | 0.37 / 0.82 | 0 of 8 |
| 0 | L7 | +0.0012 | -0.0012 | -0.0024 (-0.0054 to +0.0006) | 0.0036 | 0.0094 | -0.0041 | 0.17 / 0.87 | 0 of 8 |
| 1 | L0 | +1.4310 | +1.4090 | -0.0220 (-0.0540 to +0.0100) | 0.0383 | 0.1134 | -0.0221 | 0.82 / 0.82 | 0 of 8 |
| 1 | L1 | +0.1006 | +0.1005 | -0.0001 (-0.0006 to +0.0004) | 0.0006 | 0.0016 | -0.0002 | 0.85 / 0.86 | 0 of 8 |
| 1 | L2 | +0.0153 | +0.0152 | -0.0002 (-0.0007 to +0.0003) | 0.0006 | 0.0012 | -0.0003 | 0.83 / 0.84 | 0 of 8 |
| 1 | L3 | +0.0022 | +0.0021 | -0.0001 (-0.0005 to +0.0003) | 0.0004 | 0.0010 | -0.0002 | 0.04 / 0.03 | 0 of 8 |
| 1 | L4 | +0.0016 | +0.0015 | -0.0001 (-0.0003 to +0.0002) | 0.0003 | 0.0004 | -0.0002 | -0.05 / -0.08 | 0 of 8 |
| 1 | L5 | +0.0011 | +0.0011 | -0.0000 (-0.0003 to +0.0002) | 0.0003 | 0.0005 | -0.0001 | 0.28 / 0.24 | 0 of 8 |
| 1 | L6 | +0.0001 | +0.0000 | -0.0001 (-0.0004 to +0.0001) | 0.0003 | 0.0006 | -0.0002 | 0.37 / 0.29 | 0 of 8 |
| 1 | L7 | +0.0003 | +0.0001 | -0.0002 (-0.0004 to +0.0001) | 0.0003 | 0.0007 | -0.0003 | 0.10 / 0.19 | 0 of 8 |

- Fold 0: mean correlation between contrasts L1-L6 is 0.266 (training only) and 0.308 (refitted); largest single change 0.777; between-gauge SD ratio refitted/training only 0.90 to 3.47.
- Fold 1: mean correlation between contrasts L1-L6 is 0.590 (training only) and 0.568 (refitted); largest single change 0.096; between-gauge SD ratio refitted/training only 0.92 to 1.01.

**Rule (fixed before running): MET.** Later fold, every k = 1..7 inside +/-0.005 deg C. The simulations may ignore refitting.
