# E3a: interpretation of run 20261222_232547
Written after seeing the results. The generated reports in `runs/20261222_232547/` are unedited; this file is commentary. **Exploratory: previously examined Phase I data, not independent validation.** No deviation from `plan.md` was made.

## Planned findings
1. **The primary hypothesis is rejected.** Damped persistence is not practically equivalent to ridge. Pooled RMSE 0.6398 vs 0.5432 deg C; difference +0.0966 (95% interval +0.0819 to +0.1120), entirely beyond the 0.02 margin. Ridge reduces RMSE by 15.1% (13.4% to 16.7%), so the 5% rule is met.
2. **Robust as defined in the plan:** same conclusion for 14, 30, 60 and 90-day blocks and for 1, 2 and 3 harmonics. It also holds for the mean of station RMSEs, in both folds and in all four seasons. With stations also resampled: +0.0557 to +0.1389.
3. **It is not true everywhere.** At two of eight stations the models are equivalent: 09380000 (+0.0035 to +0.0113) and 12438000 (-0.0008 to +0.0051).
4. **The diagnostic isolates the source.** Ridge given only yesterday's reading and the date is equivalent to damped persistence (-0.0019 to +0.0005). Ridge's advantage therefore comes from the additional recent readings, not from ridge regression as a method.
5. **Damped persistence beats naive persistence** by 0.0269 deg C (0.0224 to 0.0311): beyond the absolute margin, but 4.0% (3.5% to 4.5%), below the provisional 5% rule. The two thresholds disagree here; both are reported.
6. **Cost does not separate these models in practice.** See below.

## Correction to the protocol
Section 1.1 of `docs/PHASE2_PROTOCOL.md` suggested that most of ridge's gain over naive persistence might come from reversion to the seasonal mean. The data do not support that. Of the 0.1235 deg C total gain, damped persistence captures 0.0269 (about 22%).

## Observations made after seeing the data (hypotheses only)
- In all 16 station-folds ridge has a positive lag-1 coefficient (0.83 to 1.88) and a negative lag-2 coefficient (-0.22 to -1.13). That pattern extrapolates part of yesterday's change. Ridge inputs are correlated, so single coefficients are only suggestive.
- The two equivalent stations are the only two marked "regulated" in the Phase I station table. Four other stations have unconfirmed regulation status, so two cases cannot establish a link.
- At 05340500 in winter, ridge (0.121) is worse than naive (0.081) and damped persistence (0.095). Point estimates only.

## Cost
- One forecast in plain Python: damped median 3.0 microseconds, ridge 4.8; within-process ratio 1.62 (5th-95th percentile 1.03 to 2.73).
- Fitting in NumPy goes the other way: ridge takes about one fifth of the damped-persistence time.
- scikit-learn on one row takes about 43 times as long as the same ridge equation in plain Python. Single-row library latency mostly measures the library.
- Phase I timed predictions while Python memory tracing (`tracemalloc`) was running (`profile_model_efficiency` in the v3 script). Tracing adds overhead, so Phase I latencies are not clean speed measurements. The size of the effect has not been measured.
- **Timing quality is limited.** Coefficients of variation were 26% to 50%, and background CPU load before a process reached 100%. The order of magnitude is usable; small ratios are not. The naive ratio is dominated by loop overhead and should not be interpreted.

## Limits
- Eight gauges, one day ahead, inputs limited to past water temperature and date.
- The last ~20% of each record is not tested here.
- Intervals reflect sampling of test days, not refitting of models.
- Damped persistence could have issued a forecast on 99.5% of observed target days and ridge on 96.8%. Accuracy was compared only on shared days.

## What this does and does not support
Supported wording: "At these eight gauges, one day ahead, a nine-parameter ridge model using the previous week had 15% lower RMSE than damped persistence using only yesterday's reading; at two gauges the difference was negligible."

Not supported: that ridge is the minimum sufficient model. Nothing between one recent reading and the full set of ridge features was tested.

## Suggested next step (not approved)
Find where accuracy stops improving as recent readings are added one at a time (1, 2, 3, ... 7). The two-reading model is the natural first candidate, but it was suggested by these results. It should be written down now and judged on gauges not used so far.
