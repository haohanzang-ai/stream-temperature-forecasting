# E3a - Is damped persistence enough? Plan
Written 2026-12-22, before any damped-persistence or climatology result was computed. Committed to Git before the first run. Thresholds approved by the author on 2026-12-22.

## 1. Status of this experiment
**Exploratory extension on previously examined data.** The stations, test periods, and the naive and ridge results were already known from Phase I (naive 0.667, ridge 0.543 deg C pooled). This is not independent or external validation, and no result here may be described that way.

The aim is **not** to show that ridge is superior. The question is: what is the minimum model complexity needed for reliable one-day-ahead forecasts at these gauges?

## 2. Hypotheses
- **Primary (H1):** damped persistence and ridge are practically equivalent in pooled RMSE at one day ahead (difference within +/-0.02 deg C).
- **Alternatives, equally reportable:** ridge is better by more than 0.02; damped persistence is better by more than 0.02; or the data are inconclusive.
- One primary comparison only. Everything else is secondary and descriptive, with intervals and no significance claims.

## 3. Data, targets and information (identical for every model)
- Eight Phase I main stations, frozen pickles, hashes checked before use. No download.
- The same two rolling-origin folds per station as Phase I (16 station-folds). Horizon: one day.
- Every model is scored on exactly the same station-dates: the Phase I targets, for which all seven previous calendar days exist.
- Every model is fitted on exactly the same training rows of the fold.
- **Information available to every model:** observed temperatures up to the day before the target, the calendar date, and that fold's training data. Models differ in how much of this they use; that difference is the complexity being studied.
- Known limit: Phase I folds never test the last ~20% of each record. This experiment keeps them so results are comparable; it does not fix that.

## 4. Models
| Model | Definition | Fitted numbers | Recent readings needed |
|---|---|---|---|
| Naive persistence | yesterday's temperature | 0 | 1 |
| Seasonal climatology | c(d): intercept + 2 annual harmonics, least squares on training rows | 5 | 0 |
| Damped persistence | c(d) + phi x (T(d-1) - c(d-1)) | 6 | 1 |
| Ridge (Phase I) | 8 features, alpha from {0.01, 0.1} by the Phase I inner validation | 9 (+alpha) | 7 |
| Diagnostic: Ridge, 3 features | lag 1, sin, cos; same tuning | 4 (+alpha) | 1 |

- Climatology and phi are estimated **only from the training rows of each fold**. phi is least squares through the origin on training anomalies; it is not clipped, and values outside 0-1 are flagged.
- "Seasonal climatology" is new here. It is not Phase I's "seasonal persistence" (the value 365 days earlier).
- Two harmonics are fixed in advance. One and three harmonics are run as sensitivity checks only and cannot replace the main result.
- The diagnostic shows whether any ridge advantage comes from the extra lags and rolling statistics. It is not a fifth competitor.

## 5. Checks that must pass before results are written
1. Naive and ridge predictions and target dates equal the saved Phase I predictions within 1e-9 deg C.
2. Leakage tests (`tests/test_e3a.py`): changing any temperature on or after the fold cutoff leaves the fitted parameters unchanged; changing a target day leaves its own forecast unchanged.
3. Simulated data with known phi is recovered; the decision rules give the right answer on constructed cases.

## 6. Metrics
RMSE (main), MAE and mean error. Pooled RMSE pools squared errors over all targets, as in Phase I.

Reported levels: pooled; station; fold; station-fold; season (DJF, MAM, JJA, SON); station-season (point estimates only). Also the unweighted mean of station RMSEs, because pooled RMSE is dominated by stations with large errors and long records.

## 7. Uncertainty
- **Paired calendar-block bootstrap.** All targets are assigned to fixed 30-day calendar blocks. Whole blocks are resampled, keeping all stations and all models in a block together. This respects autocorrelation in time, shared weather across stations, and pairing between models. 10,000 replicates, seed 20261222, percentile intervals.
- Block-length sensitivity: 14, 60 and 90 days.
- The main interval treats the eight stations as fixed: it describes **these gauges**. A second interval that also resamples stations is reported for the pooled result. With only eight stations it is rough.
- Cross-check: Diebold-Mariano statistic on squared errors with a Newey-West variance (30 calendar-day lag), summing same-day errors across stations.

## 8. Decision rules
Difference = RMSE(simpler) - RMSE(more complex). Positive means the more complex model is better.

**Practical equivalence (margin 0.02 deg C)**
| Finding | Condition |
|---|---|
| Equivalent | the whole 90% interval lies inside +/-0.02 (two one-sided tests at 5%) |
| Better by more than the margin | the whole 95% interval lies beyond 0.02 on one side |
| Better, size uncertain | the 95% interval excludes 0 but neither rule above is met |
| Inconclusive | anything else |

A point estimate inside +/-0.02 is never enough for "equivalent". If the 90% interval is inside but the 95% interval is not, the report says so.

**Material improvement (provisional, 5%)**: relative reduction = 1 - RMSE(more complex) / RMSE(simpler). "Supported" if the 95% interval is entirely at or above 5%; "not supported" if entirely below 5%; otherwise "uncertain". Always reported with the interval and measured cost.

**Known tension between the two thresholds:** at stations with small errors (Phase I ridge RMSE is about 0.14 at 12438000), 5% is about 0.007 deg C. A model can then be both materially better in relative terms and practically equivalent in absolute terms. Both findings are reported; neither is hidden.

**Robustness statement:** the primary conclusion is called robust only if it is the same at all four block lengths and for 1, 2 and 3 harmonics.

## 9. Computational cost
- 30 fresh processes. In each: one CPU core, single-threaded libraries, high priority, garbage collection off during timing, random order of methods, one warm-up, then the median of five repeats. The process is the unit of repetition.
- **Prediction, like for like:** every model written in plain Python, going from the last seven readings and the date to one forecast, including the model's own feature calculations. Outputs must match the main predictions within 1e-6.
- **Prediction, Phase I style:** scikit-learn `Ridge.predict` on one prepared row, to show library overhead.
- **Fitting:** all 16 station-folds. NumPy versions of each model, plus scikit-learn ridge with the Phase I tuning.
- Reported as median, interquartile range, 5th-95th percentile, minimum, maximum and coefficient of variation, plus the distribution of within-process ratios. No single timing is quoted.
- Also reported: fitted numbers, recent readings needed, and the share of observed days on which each model could have issued a forecast.
- Limits: one desktop computer; background load is recorded, not controlled.

## 10. Reporting
All results are reported whichever way they fall, including unfavourable stations and seasons. Any change after this commit is listed in the report as a deviation.

## 11. Not part of this experiment
Longer horizons, weather inputs, neural models, uncertainty calibration, and correction of USGS Delaware or TempEst-NEXT forecasts.
