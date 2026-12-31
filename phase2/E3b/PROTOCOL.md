# E3b - How much recent history does a one-day stream temperature forecast need?
**Status: PROPOSED v0.2, 2026-12-23. For review. Not frozen.** No model has been run and no new temperature value has been downloaded or viewed. Station rules: `STATION_SELECTION.md`. Every change from v0.1: `CHANGELOG.md`.

## 1. Question, scope and wording
**Question:** within the tested family of lagged ridge models, what is the smallest number of recent days of water temperature that is sufficient for one-day-ahead accuracy no worse than the original V1 ridge model F by a stated margin?

**Design in one sentence:** temporal evaluation replicated across external monitored stations. Each gauge has its own model, trained on its own past and tested on its own later years.

This is **not** prediction at unmonitored locations. "External" means gauges and years not used in Phase I.

**Family for all minimality claims:** ridge models L0 to L7, with the same seasonal terms and consecutive daily lags 1..k. L0 has season only and is the climatology. No claim extends to other model types, inputs, horizons or non-consecutive lags.

| Claim | Requires |
|---|---|
| "k days are sufficient" | L(k) noninferior to F |
| "at least m days are needed" | **every** L(0)..L(m-1) materially worse than F |
| "k days is the minimum in this family" | both, with m = k |

Testing only L(k-1) is not enough, because accuracy need not improve steadily with k.

| Part | Status |
|---|---|
| Stage 0, V1 gauges | Exploratory; previously examined |
| Stage 1, new gauges, training and validation years | Development |
| Stage 2, section 7 tests, test years | **Confirmatory** |
| All other test-year results | Pre-specified, descriptive |

## 2. Configurations
All ridge models have an intercept plus sin and cos of day of year (one harmonic). Damped persistence uses the same single harmonic.

| Group | Name | Inputs beyond season | Coefficients | Consecutive days needed |
|---|---|---|---|---|
| Baseline | N | yesterday unchanged | 0 | 1 |
| | D | damped anomaly | 4 | 1 |
| **Lag family** | **L0 ... L7** | lags 1..k | k + 3 | k |
| Trend | T3 | lag 1 + slope over last 3 days | 5 | 3 |
| | T7 | lag 1 + least-squares slope over last 7 days | 5 | 7 |
| Rolling | M7 | lag 1 + 7-day mean | 5 | 7 |
| | S7 | lag 1 + 7-day SD | 5 | 7 |
| | MS7 | lag 1 + 7-day mean and SD | 6 | 7 |
| Added to lags | L2+MS7 | lags 1-2 + 7-day mean and SD | 7 | 7 |
| | L7+S7 | lags 1-7 + 7-day SD | 11 | 7 |
| **Reference** | **F** | V1: lags 1, 2, 3, 7, 7-day mean and SD | 9 | 7 |
| Sensitivity | L14, L30 | lags 1..14, 1..30 | 17, 33 | 14, 30 |

**What cannot be separated.** "Lag 1 + one-day change" is the same linear model as L2. The 7-day mean and any linear trend are weighted sums of lags 1-7. F adds only the 7-day SD to what L7 already contains. So the ablation answers how many days are needed, whether one summary can replace several lags (T3 vs L3; T7, M7 vs L7), and whether the SD adds anything (L7+S7 vs L7). It cannot say whether "lags" or "trend" is the cause.

## 3. Fitting
- V1 procedure for every ridge model: raw features, alpha from {0.01, 0.1}. The feature set is then the only difference.
- Sensitivity: features standardized with training means and SDs; 13 alphas, 0.001 to 1000, log-spaced.
- All climatologies, damping values, scalers and coefficients use only data before the period being forecast. Nothing passes between gauges.

## 4. Periods
| Period | Dates | Use |
|---|---|---|
| Training | from the later of 2014-10-01 and the gauge's first day, to 2020-09-30 | fit |
| Validation | 2020-10-01 to 2022-09-30 | choose alpha and k |
| Test | 2022-10-01 to 2025-09-30 | one confirmatory run |

**Gauges that begin after October 2014.** Records must begin by 2016-10-01, so every gauge can have at least four training years. Training length differs **between** gauges, but every model at a gauge uses identical training days, so comparisons stay paired. Training length is reported. Sensitivity: all gauges restarted at a common 2016-10-01.

For the test, models are refitted once on training + validation with alpha and k fixed. The coefficients then stay fixed for three years.

**Sealing.** Test-year values are stored separately. Before the freeze only the audit script may open them, and it outputs counts of days and flags only. The freeze is a Git commit of `selection.json` (k, alphas, gauges, data hashes, code hashes, adjusted alpha level if any). The test script refuses to run without it. One test run; any repeat is reported with its reason.

## 5. Targets and availability
- **Matched set (all accuracy comparisons):** target and all seven previous days observed. Every model forecasts exactly these days.
- **30-day matched set:** only for L14 and L30, with F rescored.
- **Availability (separate):** for each model, the share of calendar days, and of observed target days, on which its required days exist. Assumes yesterday's daily mean is available in time; real delays are not tested.
- Main: Approved values. Sensitivity: Approved + Provisional.

## 6. Quantities
RMSE is computed per gauge over its matched test days.

**Primary quantity:** theta(k) = mean over gauges of [RMSE of L(k) - RMSE of F], each gauge weighted equally. Positive means the shorter model is worse.

**Also reported for every k:**
- pooled RMSE difference; median gauge difference; 10th and 90th percentiles;
- the ten gauges with the largest loss, named, with their values; the maximum loss;
- each gauge's relative skill, 1 - RMSE(k)/RMSE(F), and skill against naive;
- number of gauges noninferior, materially worse, and undecided on their own intervals;
- the same differences by season, for gauges with at least 45 targets in that season;
- MAE and mean error.

If the equal-gauge and pooled results disagree, both are stated. An average within the margin does not mean every gauge is.

## 7. Confirmatory procedure
Margin 0.02 deg C. Each test is one-sided at 5%, equal to one end of a two-sided 90% interval. 95% intervals are shown too.

| Term | Condition |
|---|---|
| **Noninferior (sufficient)** | upper one-sided 95% bound of theta(k) is below +0.02 |
| **Materially worse** | lower one-sided 95% bound of theta(k) is above +0.02 |
| Neither | undecided; no claim |

**Step A - choose a candidate (validation years only).** Choose the smallest k in {0,...,7} that is noninferior to F.

**Step B - sufficiency (test years).** Test noninferiority of that one L(k). If it fails, sufficiency is not shown. No other k may be promoted using test results.

**Step C - necessity (test years; only if B passes).** Test "materially worse" for L0, then L1, and so on up to L(k-1), in that order. Stop at the first failure. If m tests pass in a row, "at least m days are needed". If m = k, "k is the minimum in this family".

**Error control.** B then C is one fixed sequence, and each test runs only if all earlier ones passed. The chance of any false statement in the sequence is therefore at most 5% without splitting alpha. The minimality claim needs every shorter model to pass, so a single failure blocks it.

**Boundary and failure cases**
| Case | Action |
|---|---|
| Candidate k = 0 | B tests L0. No shorter model exists; if B passes, "no recent history needed beyond season" |
| Candidate k = 1 | C tests only L0 |
| No k in 0..7 is noninferior on validation | No sufficiency test. Report "no sufficient history up to 7 days identified". Step C is run alone from L0 to L7 for a lower bound. F remains the reference |
| B fails | All shorter-model results are descriptive |
| Shorter model beats F | Still sufficient; superiority reported separately |
| Accuracy is not monotonic in k | Reported; claims follow the table in section 1 |

**A dependence the sequence does not cover.** Validation and test use the same gauges. If the sampled gauges happen to favour short histories, both stages lean the same way. Section 8 therefore simulates the **whole** procedure, choice of k included.

**Reported separately, not confirmatory**
- Symmetric equivalence: 90% interval of theta(k) inside +/-0.02.
- Meaningful superiority: upper bound below -0.02. Any superiority: upper bound below 0.
- Relative rule: at least 5% lower RMSE. "Supported" if the 95% interval for the reduction is all at or above 5%, "not supported" if all below, otherwise uncertain. Reported for the candidate against L0, L1, N, D and F.
- Margins of 0.01 and 0.05 deg C, applied to both steps. These show sensitivity and cannot replace the 0.02 result.

**Why 0.02.** It was set by the author before E3a. For scale, naive persistence was 0.1235 deg C worse than F in E3a, so 0.02 gives up at most about one sixth of that gain. It is a research threshold, not an ecological one.

## 8. Uncertainty
### 8.1 Two-way bootstrap (main intervals)
Inputs: for gauge s, 30-day calendar block b and model m, the sum of squared errors E[s,b,m] and number of targets n[s,b]. Blocks start 2022-10-01 for all gauges: 36 full blocks and one of 16 days.

For each of 10,000 replicates (fixed seed):
1. Within each **regulation class**, draw as many gauges as it contains, with replacement.
2. Draw 37 blocks with replacement. **One draw is shared by all gauges and models.**
3. For each drawn gauge, sum E and n over the drawn blocks and compute RMSE for every model.
4. Take RMSE(k) - RMSE(F) per gauge, then the equal-weight mean. Compute medians, pooled and seasonal values from the same draw.

Bounds are percentiles of the replicates.

| Issue | Treatment |
|---|---|
| Missing dates | add nothing to E or n; never filled; blocks keep calendar positions |
| Unequal counts | affect each gauge's own precision only; gauges stay equally weighted |
| Heat waves, storms | shared block draw keeps same-day errors of all gauges together |
| Pairing | all models use the same gauges, blocks and targets |
| Gauge with no targets in a replicate | redraw that replicate; count redraws; stop and review if above 1% |
| Stratification | by regulation class, not by the 27 cells. With three gauges per cell, resampling inside cells would understate between-gauge variance by about one third |

Station-level intervals use steps 2-3 only. Sensitivity: 14, 60 and 90-day blocks; resampling HUC2 regions; leaving out one region at a time.

### 8.2 Two kinds of uncertainty
- **Conditional interval (used for decisions):** fitted coefficients held fixed. Covers which gauges and which days were sampled.
- **Interval including refitting:** 500 replicates also resample 30-day blocks of training rows and refit every model, with alpha fixed. Lags are computed before resampling, so calendar alignment is kept.

If a conclusion changes when refitting is included, it is reported as not robust to refitting.

### 8.3 Simulation before use
Using simulated errors only, built from V1 patterns of autocorrelation, shared daily shocks and gaps:
- true theta of 0, 0.01, 0.02, 0.03 and 0.04; between-gauge SD of 0.01 to 0.06; correlation between gauges of 0 to 0.6; planned and minimum numbers of gauges; monotonic and non-monotonic curves;
- at least 2,000 simulated experiments per scenario.

**Must pass before validation data are examined:** (a) each one-sided bound misses the truth no more than 6% of the time; (b) the whole procedure, from choosing k to the final claim, makes a false claim no more than 6% of the time. (6% allows for simulation error around 5%.)

**If it fails**, in this order: bias-corrected (BCa) bounds; then a smaller test level from 4%, 3%, 2.5%, 1%, taking the first that passes. The choice is frozen before validation. If none passes, stop and consult.

## 9. Sample size and power
Power for one noninferiority test (normal approximation, one-sided 5%, margin 0.02). The same figures apply to "materially worse" when the true loss is 0.04 or 0.03.

| Gauges | Between-gauge SD | True loss 0 (or 0.04) | True loss 0.01 (or 0.03) |
|---|---|---|---|
| 48 | 0.02 / 0.03 / 0.04 / 0.06 | >99% / >99% / 97% / 75% | 97% / 75% / 53% / 31% |
| 60 | same | >99% / >99% / 99% / 83% | 99% / 83% / 61% / 36% |
| 81 | same | >99% / >99% / >99% / 91% | >99% / 91% / 73% / 44% |

These ignore within-gauge error and are optimistic. Showing a **minimum** requires all tests in the sequence to pass, so its power is lower and is taken from the simulation.

**Go rule:** at least 48 eligible gauges, and simulated power of at least 80% for Step B at true loss 0, using the between-gauge SD estimated for L2 to L6 in Stage 0 (largest of the five). If that fails, stop and consult. If power for the minimality claim is below 80%, proceed but say so in advance.

## 10. Does the needed history vary? (exploratory)
Outcomes per gauge: RMSE(L1) - RMSE(F), and the loss at the candidate k.

| Moderator, from training years or station attributes | Expected direction |
|---|---|
| Momentum: lag-1 correlation of daily changes | stronger momentum, more value from history |
| Persistence: lag-1 correlation of seasonal anomalies | none stated |
| Size of yesterday's change, by day | larger change, more value |
| SD of daily changes | more value in deg C, not necessarily in percent |
| Region, drainage area, season | none stated |
| DOR (continuous), distance to nearest upstream major dam, class | none stated for DOR; effects may weaken with distance |

Grouped means, rank correlations and one regression with all moderators, using the gauge bootstrap. **No causal claims.** Dams, river size, climate and location are entangled.

## 11. Computational cost
Speed and memory are measured in **separate** processes.

| Component | Measured |
|---|---|
| Feature construction | last readings and date to model inputs |
| Direct equation | plain Python and NumPy |
| Native library | scikit-learn `Ridge.predict` |
| End to end | readings and date to forecast, both routes |
| Fitting | per gauge, with and without choosing alpha |
| Memory | peak process memory; saved model size |

Models: N, D, L1, candidate, L7, F, L30. Batches of 1 and 1,000. Three sessions on different occasions, 30 fresh processes each, random order, one pinned core, single-threaded libraries, one warm-up, median of seven repeats. Wait up to two minutes for background CPU below 10%; otherwise keep and flag. Record hardware, power plan, load, versions and all raw values.

| Label | Requirement |
|---|---|
| Statistically detectable | 95% interval of the median ratio excludes 1 within a session |
| **Reproducible** | the 5th-95th percentile range of the ratio excludes 1, same direction, in all three sessions |
| **Practically relevant** | reproducible, **and** changes daily processing for 10,000 gauges by more than 60 seconds or memory by more than 100 MB |

Only "reproducible" supports the words "is faster". Totals are given for 10, 1,000 and 10,000 gauges, for daily forecasting and yearly refitting. Data needs (days of history, availability) are reported next to compute, since they may matter more.

## 12. Order of work
1. Metadata-only feasibility check (authorized). Results may change the sampling design **before** freezing.
2. Author approval; freeze and commit protocol v1.0 and station rules.
3. **Stage 0:** code, tests, V1 gauges, simulation. Cannot change hypotheses, margin or configurations.
4. Final station order. **Pause for author review.**
5. Download, seal test years, count-only audit, fill sample.
6. **Stage 1:** choose k; commit `selection.json`. **Pause for author review.**
7. **Stage 2:** one confirmatory run.
8. Cost sessions, moderators, report.

Stop and consult if the go rule fails, a frozen file changes, a leakage test fails, or a step needs a rule not written here.

## 13. Required automated checks
- Changing any value on or after a boundary leaves earlier parameters unchanged; changing a target day leaves its own forecast unchanged.
- "Lag 1 + one-day change" matches L2, and L0 matches least-squares climatology, within 0.01 deg C per forecast (the ridge penalty makes them differ slightly).
- On V1 gauges and folds, N, L1 and F match the saved E3a forecasts within 1e-9.
- Identical gauge-date keys within every comparison, and identical training days for all models at a gauge.
- Constructed cases exercise every row of the boundary table in section 7.
- Phase I checksums before and after every stage.

## 14. Limits
- Results describe eligible long-record gauges in GAGES-II, sampled evenly by region and regulation class. They are not national averages.
- One horizon, daily means, water temperature and date only, one three-year test period.
- Regulation classes are working definitions of flow storage, not thermal classes.

## 15. What follows, in order
1. Confirm which environmental moderators matter (new hypotheses, new test).
2. Missing-data resilience: what to do when recent days are missing.
3. Adaptive history: choose the number of days by gauge or conditions, compared with one fixed number.
4. Only then, light correction of existing regional forecasts (USGS Delaware River Basin, TempEst-NEXT). A history length that works for temperature may not work for forecast errors, so this needs its own test.

None of these is implemented here.

## 16. Decisions still open
1. Final sampling design, after the feasibility check.
2. Regulation cutoffs.
3. The "practically relevant" cost limits (60 seconds, 100 MB).
4. Public timestamp on OSF at the freeze.
