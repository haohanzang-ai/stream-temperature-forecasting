# E3b Stage 0: eight Phase I gauges

**Exploratory, on previously examined data.** Used to test code and set simulations. It cannot select k or change the protocol.

Run s0_20261227_162734. 12,893 shared targets. Difference = RMSE(model) - RMSE(F), averaged over gauges with equal weight. Intervals treat the eight gauges as fixed.

| Model | Mean gauge RMSE | Difference | 95% interval | Median gauge | Worst gauge | SD between gauges | Pooled difference |
|---|---|---|---|---|---|---|---|
| N | 0.6361 | +0.1182 | +0.1032 to +0.1332 | +0.1384 | +0.2143 (06805500) | 0.0780 | +0.1235 |
| D | 0.6085 | +0.0906 | +0.0780 to +0.1031 | +0.1087 | +0.1692 (05340500) | 0.0680 | +0.0974 |
| L0 | 1.9375 | +1.4195 | +1.3346 to +1.4986 | +1.4759 | +2.3297 (05340500) | 0.4773 | +1.4796 |
| L1 | 0.6084 | +0.0905 | +0.0779 to +0.1031 | +0.1090 | +0.1692 (05340500) | 0.0680 | +0.0973 |
| L2 | 0.5308 | +0.0129 | +0.0095 to +0.0162 | +0.0115 | +0.0283 (05340500) | 0.0104 | +0.0135 |
| L3 | 0.5190 | +0.0011 | -0.0005 to +0.0027 | +0.0002 | +0.0070 (09217000) | 0.0027 | +0.0008 |
| L4 | 0.5185 | +0.0006 | -0.0010 to +0.0021 | +0.0000 | +0.0075 (09217000) | 0.0031 | +0.0003 |
| L5 | 0.5178 | -0.0002 | -0.0016 to +0.0013 | +0.0000 | +0.0059 (09217000) | 0.0034 | -0.0006 |
| L6 | 0.5174 | -0.0005 | -0.0017 to +0.0006 | +0.0000 | +0.0027 (09217000) | 0.0021 | -0.0009 |
| L7 | 0.5173 | -0.0006 | -0.0014 to +0.0002 | +0.0002 | +0.0031 (09217000) | 0.0025 | -0.0010 |
| T3 | 0.5751 | +0.0572 | +0.0489 to +0.0650 | +0.0628 | +0.1082 (06805500) | 0.0462 | +0.0625 |
| T7 | 0.6049 | +0.0870 | +0.0762 to +0.0978 | +0.0979 | +0.1693 (05340500) | 0.0680 | +0.0945 |
| M7 | 0.5950 | +0.0771 | +0.0657 to +0.0884 | +0.0912 | +0.1460 (05340500) | 0.0611 | +0.0839 |
| S7 | 0.6082 | +0.0903 | +0.0778 to +0.1026 | +0.1059 | +0.1695 (05340500) | 0.0683 | +0.0972 |
| MS7 | 0.5945 | +0.0766 | +0.0653 to +0.0878 | +0.0876 | +0.1460 (05340500) | 0.0611 | +0.0837 |
| L2+MS7 | 0.5239 | +0.0060 | +0.0038 to +0.0082 | +0.0015 | +0.0169 (03451500) | 0.0071 | +0.0070 |
| L7+S7 | 0.5174 | -0.0006 | -0.0012 to +0.0001 | -0.0000 | +0.0005 (12438000) | 0.0016 | -0.0009 |
| F | 0.5179 | +0.0000 | +0.0000 to +0.0000 | +0.0000 | +0.0000 (03431514) | 0.0000 | +0.0000 |

## Checks (all passed; the run stops otherwise)

- N vs Phase I: largest difference 0 deg C (limit 1e-09)
- F vs Phase I: largest difference 0 deg C (limit 1e-09)
- OLS: lag 1 + one-day change vs lags 1-2: largest difference 4.26e-14 deg C (limit 1e-06)
- OLS: season only vs damped-persistence climatology: largest difference 3.55e-15 deg C (limit 1e-06)
- scikit-learn ridge vs closed-form ridge, all configurations: largest difference 7.13e-13 deg C (limit 1e-06)

## Ridge-penalty differences (descriptive, not pass/fail)

- ridge: lag 1 + one-day change vs L2: largest difference 0.00538 deg C
- ridge: L0 vs damped-persistence climatology: largest difference 0.00176 deg C

L7 and F are structurally different models: F adds the 7-day standard deviation (non-linear) and constrains lags 4-6 to enter only through the 7-day mean; L7 has lags 4-6 separately. Neither contains the other, so sufficiency of L7 is not guaranteed by construction. L7+S7 contains F's linear part plus its SD term.


## Settings passed to the simulations

```json
{
  "theta": [
    1.419531907278256,
    0.09051660219358049,
    0.012921767053279503,
    0.0010747341609836855,
    0.0005555127634610108,
    -0.00015863552149936525,
    -0.0005408444659488788,
    -0.0005810959006303171
  ],
  "tau": [
    0.47725021014697944,
    0.06795013269470439,
    0.01041467922891491,
    0.002657576938454921,
    0.0031056890866903637,
    0.0033619256722587417,
    0.0021107000249788624,
    0.002528225610466964
  ],
  "corr_between_k": 0.38056250337244774,
  "persistence_between_folds": 0.9333249799214852,
  "error_autocorrelation": 0.02135661232661934,
  "error_corr_with_F": [
    0.267696677478132,
    0.8518080372791113,
    0.9669318963527409,
    0.9929184080036683,
    0.9945151918378101,
    0.9956367239401922,
    0.9966147932099186,
    0.9970452039154438
  ],
  "error_corr_between_gauges": 0.03640094154603382,
  "rmse_F_median": 0.3924406687682367,
  "rmse_F_log_sd": 0.7746501632972583,
  "note": "eight previously examined gauges; rough settings only"
}
```
