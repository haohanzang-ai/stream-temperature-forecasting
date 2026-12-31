# Phase II Research Protocol — Stream Temperature Forecasting
**Status:** DRAFT v0.1 for review. No Phase II experiment has been run. No Phase I file was modified.
**Written:** 2026-12-22. **Inputs read in full:** `RESEARCH_HANDOFF.md`, `FINAL_SUBMIT/main.tex`, `streamtemp_pareto_analysis_v3.py`, `artifacts_CALENDAR/*`, `STATION_SELECTION_PREREGISTRATION.md`, `PREREGISTRATION_ADDENDUM_2026-10-11.md`, `CAMERA_READY_AUDIT_2026-10-11.md`.
**Limit:** no code was executed in preparing this protocol (shell unavailable). Compute estimates are order-of-magnitude judgments, marked `[est]`. External facts (data products, API behaviour, sensor accuracy, literature) are marked `[verify]` and must be checked before they are relied on.

---

## 1. Independent assessment of Phase I

### 1.1 What Phase I establishes (and what it does not)
**Supported:** under one-day horizon, inputs limited to lagged water temperature plus day-of-year, 2 seeds / 2 folds / 2 configurations per family, a 9-parameter ridge had lower RMSE than naive persistence, random forest and gradient boosting at all 8 stations within-station and in 8/9 held-out folds, and was cheaper than the tree ensembles on every measured cost axis.

**Not established:**
1. *That model complexity is not worth its cost in general.* The experiment tests a regime in which almost all predictive information is in `T(d-1)` and the seasonal cycle. In that regime any reasonable model ≈ "damped persistence toward a seasonal mean," and ridge expresses that exactly. The result is about the **information set and horizon** more than about model families. Phase II's central scientific question should therefore be reframed from *"is complexity worth its cost?"* to *"how does the value of model complexity depend on information available at issue time and on lead time?"*
2. *That ridge beats a well-built simple baseline.* Phase I compared ridge to naive and seasonal persistence only. Seasonal persistence here (value 365 days earlier) is a weak, noisy baseline (RMSE 2.5 °C). The relevant baselines are **climatology + anomaly persistence (AR(1) on seasonal anomalies)** and ARX variants. Ridge on lags + harmonics is very close to these, so some or all of ridge's 18.5% gain over naive persistence may be attributable to the *mean-reversion-to-climatology* mechanism, which a 2–3 parameter model captures. This must be tested before any claim that ridge is "the" efficient model (E3).
3. *A fair GRU comparison.* GRU lacked day-of-year inputs, was tiny, was trained per station on 4 stations (poor data) or pooled once with one seed, and was scored on a different target set within stations. GRU conclusions are weakly informative.
4. *Cost conclusions beyond one desktop.* Measured latency is dominated by scikit-learn call overhead (ridge 0.74 ms for a dot product of 8 numbers), has 2.35× run-to-run variation, and is one run on one machine. Ratios such as "73× slower" are properties of this software stack.
5. *Practical significance.* The headline gain is 0.12 °C RMSE. Typical field-sensor accuracy and USGS reporting resolution for water temperature are of order a few tenths of a degree `[verify]`. Differences among the top models (0.54 vs 0.62 °C) may be within measurement and representativeness error and are likely irrelevant to a manager unless they change threshold-exceedance decisions. Phase II must report **decision-relevant** metrics (threshold exceedance, extremes), not only RMSE.
6. *Operational forecasting.* Everything used daily means of the *previous complete day*, approved archival data, and excluded any target with a missing input (20% of station-days).

### 1.2 Evaluation-design concerns that affect interpretation (verified in code; detailed in handoff §8.2)
- Within-station test windows cover 30–45% and 65–80% of each record; the last 20% is never tested, and training is expanding-window with two origins only.
- LOSO trains on the other stations' *same calendar period*: regional weather shocks are shared, so "unseen station" is optimistic as a measure of transfer, and it is not forward-looking.
- GRU within-station targets differ from tabular targets (window rule) and cover 4 of 8 stations; pooled GRU: one seed, one fit.
- Ridge is unscaled; selection grid was `{0.01, 0.1}` (effectively unregularized) so the tuning claim for ridge is vacuous.
- Bootstrap: blocks of 10 *rows* (can bridge gaps), same seed pattern per fold, per-fold tests aggregated by counting (not a pooled inferential statement).
- Seasonal persistence mixes in lag-1 fallback rows.

### 1.3 Where I disagree with, or want to qualify, the handoff's recommendations
| Handoff position | Critique | Consequence for Phase II |
|---|---|---|
| §9.1 "Capacity–cost curves" first | Sweeping capacity on an information-handicapped GRU or on weak baselines produces a precise answer to a badly posed question. Also an unconstrained sweep invites a garden of forking paths. | Equal-information re-evaluation (E1), strong baselines (E3) and corrected validation (E2) **precede** any sweep (E5). Sweep grids and selection rules are pre-specified and nested. |
| Raspberry Pi / energy measurement as high-impact | At one day ahead and ~10–1,000 stations, inference cost of even the random forest (54 ms) is negligible if run centrally. "Edge cost" only matters under a specific deployment scenario that has not been defined. Phase I's low-power framing is motivation, not a measured need. | Hardware work (E13) is **conditional** on a written deployment scenario with quantitative budgets. Otherwise, recast "cost" as (a) hardware-neutral complexity (parameters, MACs, memory), (b) training/retraining cost at national scale (thousands of USGS temperature sites), and (c) cost of uncertainty (ensembles/quantiles). |
| Add covariates (air temperature, discharge, etc.) | Scientifically the most promising, but it changes the problem; air temperature *observations* leak the future if used at issue time; archived *forecasts* exist only for limited periods `[verify]`. | Treated as a **separate, pre-registered hypothesis** (E9): does complexity pay when informative covariates exist? Two tiers: perfect-prognosis (observed covariates; upper bound, labelled as such) and forecast-driven (archived forecasts, short period). |
| Probabilistic forecasting with NGBoost / quantile regression etc. | Adding model families increases complexity without answering a question. | E11 uses **model-agnostic** calibration (split-conformal and residual-quantile methods) around existing point models; no new model class. |
| Add many stations from IV-derived daily means | Good for power and diversity, but daily means derived from sub-daily data are a new data product with its own QC; availability of IV history for temperature at the relevant sites is unverified. | E14 is a **feasibility/data-engineering study** with an audit before any modelling. |
| Prospective live validation | The correct final test, but time-limited and underpowered unless planned: ≥12 months to cover seasons; few events. | **Start the clock first** (E12a: archive-only shadow pipeline) because it costs little and its calendar time cannot be recovered later. Primary hypotheses fixed before data accumulate. |
| Implicit assumption that ridge's "win" is a finding about models | It may be a finding about the data's low-dimensional structure. | The null model hierarchy in E3 will settle this; I would not describe the result as "ridge is best" until E3 is complete. |

---

## 2. Principles that govern all Phase II work
1. **Pre-specification.** Each experiment has a written analysis plan (this protocol → experiment-specific `plan.md`) committed to Git *and* time-stamped externally (OSF or equivalent) before the first confirmatory run.
2. **Confirmatory vs exploratory labelling.** At most three **primary** hypotheses (H1–H3 below); everything else is exploratory and labelled so. Holm correction across primary hypotheses only.
3. **Information parity.** Any cross-model comparison uses identical inputs (or documented information supersets), identical target sets, identical train/validation/test partitions, and identical preprocessing, enforced by a single data-loader.
4. **Issue-time discipline.** Every feature has a documented availability timestamp ≤ forecast issue time; a unit test rejects features whose source date ≥ issue date.
5. **Nested selection.** All tuning inside training folds; no test-set peeking; selection rules written before running; held-out final period untouched until freeze.
6. **Frozen Phase I.** Phase I code, data and outputs are read-only references (§9). Phase II code lives in new files; Phase I behaviour is re-implemented, not edited, and compared to Phase I outputs.
7. **Cost has a definition.** Hardware-neutral cost (parameters, multiply-accumulates, peak memory) **and** measured cost with repeats and uncertainty; inference cost separated from library overhead.
8. **Report negatives.** Failed approaches go to `docs/DECISIONS_AND_FAILURES.md` with reasons.

### Primary hypotheses (confirmatory)
- **H1 (baseline survival).** Ridge's RMSE advantage over a climatology + anomaly-persistence AR(1) baseline at 1-day horizon is not distinguishable from zero (i.e., Phase I's "ridge wins" largely reflects mean reversion). *Direction:* two-sided; equivalence margin δ₁ = 0.02 °C (to be justified before run).
- **H2 (complexity–information interaction).** Adding informative exogenous predictors (air temperature, discharge) reduces out-of-sample RMSE for a nonlinear model by more than it does for ridge at horizons ≥ 3 days, on forward-looking spatial-temporal validation. Benefit threshold pre-set (≥ 5% relative RMSE gain over covariate-augmented ridge, lower CI bound > 0).
- **H3 (prospective skill).** In prospective shadow operation over ≥ 12 months, the selected model's MSE skill score against climatology+persistence is positive at 1-, 3- and 7-day leads with block-bootstrap CI excluding 0.

---

## 3. Experiment specifications

Common to all: stations = the 8 Phase I main stations + Rio Grande unless stated; seeds ≥ 5 for stochastic models; calendar-aligned features; no imputation unless the experiment is about imputation; all outputs written to `results/<experiment_id>/<run_id>/` with manifest (code commit hash, data hashes, config, environment) and per-target predictions CSV.

### E0 — Independent reproduction of Phase I *(correction; gate for everything)*
- **Hypothesis:** the Phase I pipeline run in a fresh environment on the frozen data reproduces Phase I results: deterministic outputs (naive, seasonal, ridge; RF/GBM given fixed `random_state`) identical to within 1e-9; GRU within tolerance; timing orderings preserved.
- **Method:** verify data hashes against `manifest.json`; create fresh venv from `requirements_frozen.txt` (Python 3.11.1); run `streamtemp_pareto_analysis_v3.py` unmodified with outputs redirected to a new directory (the script writes to `artifacts_CALENDAR/` — copy the script into a new working tree first so the original artifacts cannot be overwritten; the script's own assert only guards v2 names); diff every CSV.
- **Controls:** the same machine as Phase I, then a second machine (different OS/CPU if possible).
- **Metrics:** max abs diff per RMSE column; rank-order agreement; bootstrap `favors` agreement; latency ratio agreement.
- **Compute:** ~30 min per run `[est]`, CPU.
- **Confounders:** torch/scikit-learn thread nondeterminism; pandas 3.x behaviour; refetch (forbidden).
- **Support:** deterministic columns match exactly, stochastic within pre-set tolerance (RF/GBM 1e-6; GRU ±0.01 °C RMSE), orderings preserved. **Reject/flag:** any exact-column mismatch → investigate before Phase II; document in `DECISIONS_AND_FAILURES.md`. Only then may the baseline be called "independently reproduced".

### E1 — Equal-information, matched-sample re-evaluation of the model families *(correction)*
- **Hypothesis:** with identical inputs and identical targets, the ranking ridge < GBM/RF < GRU in within-station and pooled RMSE persists (null: the GRU's deficit is due to missing seasonal input and mismatched samples).
- **Method:** one **evaluation universe** U = targets for which *every* model's required inputs exist (14 calendar days of history, 7-day stats, day-of-year). All models scored on U. GRU receives the same 8 tabular features + 14-day sequence (concatenated static features), variants: temperature-only vs full features. Train regimes: per-station and pooled (all 8 stations, station embedding or none). Report both U-restricted and each model's full-availability sample.
- **Controls:** feature-parity ablations; same inner-validation scheme; same number of tuning trials per family (random search, equal budget, pre-specified bounds); 5 seeds.
- **Metrics:** RMSE/MAE, per-station and pooled; paired differences with blocked CIs; model-vs-baseline MSE skill scores.
- **Compute:** GRU training dominates: ~1–60 s per fit `[est]` × (5 seeds × folds × stations); hours on CPU.
- **Confounders:** training-set size differences (per-station vs pooled), early stopping on validation, optimizer settings.
- **Support:** GRU(full features) ≈ ridge within δ → Phase I GRU deficit was an information artifact. **Reject:** GRU(full features) remains > ridge by CI-excluding-zero margin → neural deficit is real at this data size.

### E2 — Forward-looking temporal validation and spatio-temporal generalization *(correction)*
- **Hypothesis:** model rankings in Phase I are robust to (a) including the final 20% of each record, (b) walk-forward origin refits with ≥ 4 origins, (c) spatial-temporal blocking (train on *other* stations only up to date T₀, test on the held-out station after T₀). (Null: LOSO leakage and test-window selection inflated cross-station transfer.)
- **Method:** three designs on identical models: **W** walk-forward (test windows of 1 year, expanding training, origins stepping annually through 2025); **S** spatial-only (Phase I LOSO, reproduced for comparison); **ST** spatio-temporal (train on k−1 stations strictly before T₀ of the test fold, test on target station after T₀; multiple T₀). Station-block bootstrap for cross-station inference.
- **Metrics:** RMSE, skill vs baseline E3, degradation S→ST (the *leakage gap*), rank stability (Kendall τ).
- **Compute:** ~ 10× Phase I fits `[est]` hours; CPU adequate.
- **Confounders:** shrinking training sets in ST; stations with short records (Columbia, French Broad, Green, Platte start 2007–2013) limit T₀ choices; climate non-stationarity.
- **Support:** ranking stable and leakage gap small → Phase I transfer claims stand. **Reject:** ST RMSE materially (> pre-set 10%) worse than S, or ranks change → report Phase I transfer results as optimistic.

### E3 — Stronger statistical and physical baselines *(correction / necessity; tests H1)*
- **Hypothesis (H1):** Phase I ridge advantage over naive is largely reproduced by climatology + anomaly persistence.
- **Models (deliberately few):** (i) climatological mean by day-of-year (training only, smoothed with harmonics); (ii) **AR(1) on seasonal anomaly:** `T̂(d) = c(d) + φ·(T(d−1) − c(d−1))`, φ per station and season; (iii) AR(p) on anomalies; (iv) ridge on anomalies (equivalent information); (v) one physically based model: **air2stream** (a hybrid, parsimonious air-temperature + discharge → water-temperature model) `[verify details and implementation availability]`, or a simple equilibrium-temperature model, run only where air-temperature inputs exist (feeds E9).
- **Controls:** same universe and splits as E1/E2; baselines tuned only on training years.
- **Metrics:** RMSE, MSE skill score (SS = 1 − MSE_model/MSE_ref) against naive and against (ii); equivalence testing with margin δ₁.
- **Compute:** negligible (seconds).
- **Confounders:** φ non-stationarity; anomalies depend on climatology estimated from limited training years.
- **Support H1:** |RMSE_ridge − RMSE_AR1| < δ₁ with equivalence CI → ridge is "mean-reverting persistence" and complexity adds nothing at this horizon. **Reject:** ridge beats AR(1) by more than δ₁ → lag structure (2, 3, 7-day lags, rolling std) contributes real information.

### E4 — Cost-measurement methodology *(correction)*
- **Hypothesis:** measured latency ratios between ridge and tree ensembles are dominated by framework overhead and are unstable across runs/threads.
- **Method:** for each model, measure (a) hardware-neutral cost: parameters, multiply-accumulates per prediction, peak memory (analytic), serialized size; (b) wall-clock via framework API, via minimal NumPy/compiled implementation (ridge dot product; exported trees; ONNX/torch script for NN `[verify tooling]`), batch vs single-row; (c) ≥ 30 independent repeats across fresh processes, pinned threads, CPU governor/background load logged; (d) training time under fixed thread count.
- **Metrics:** median and IQR of latency per model; coefficient of variation; ratios with bootstrap CIs; rank stability.
- **Compute:** minutes–hours.
- **Support:** if ranking ridge < GBM < RF is stable but ratios shrink for minimal implementations, report cost in both forms; if ridge's cost advantage becomes negligible in absolute terms (e.g., all < 1 ms), state that inference cost does not discriminate and shift the cost argument to training/retraining and memory. **Reject:** ratios reproduce within CV < 10% → Phase I numbers acceptable as stated for this stack.

### E5 — Pre-specified capacity sweeps and cost–accuracy frontiers *(partly correction, partly extension)*
- **Hypothesis:** within each family accuracy saturates at low capacity; the family-level frontier is dominated by the lowest-capacity member that reaches within ε of that family's best accuracy.
- **Method:** capacity axis per family (pre-specified): ridge — lag count {1,2,3,5,7,14,30}, harmonics {1,2,3}, rolling windows; RF — trees {10,25,50,100,200}, depth {3,5,8,12,None}; GBM — trees × depth × learning rate; neural (GRU only; no LSTM/transformer unless E1 shows GRU is competitive) — hidden {4,8,16,32,64}, layers {1,2}, window {7,14,30}. Random sampling of ≤ 25 configs per family under identical budget; nested selection on inner validation; 5 seeds.
- **Metrics:** accuracy vs {parameters, MACs, size, latency, training time} frontiers; frontier uncertainty (bootstrap over seeds and test blocks); "knee" location (smallest capacity within ε = 2% RMSE of best).
- **Compute:** hours to a day on CPU; GRU dominates `[est]`.
- **Confounders:** grid design bias, tuning budget unevenness, validation overfit (use a final untouched year), ridge feature-count vs regularization confounding.
- **Support:** knees at low capacity for all families; frontier members are low-capacity ridge/AR/GBM → complexity not rewarded. **Reject:** a larger NN or ensemble sits on the frontier with CI-separated gain → complexity pays at this information level.

### E6 — Sensitivity of conclusions to data and sample decisions *(correction)*
- **Hypothesis:** ranking is insensitive to (a) excluding the four stations below 90% completeness, (b) station-level sample weighting (micro vs macro), (c) provisional vs approved data flags (if codes can be retrieved, E8), (d) imputing gaps vs excluding.
- **Method:** repeat E1–E3 evaluations on subsets/variants; leave-one-station-out *sensitivity of aggregate* (jackknife over stations).
- **Metrics:** rank changes, effect-size shifts, station-jackknife intervals.
- **Support/reject:** any change in the headline ranking or effect > pre-set tolerance is reported as a fragility of Phase I. (Note: the earlier talk-prep claim "ranking holds without the four stations" was never tested and must not be asserted until this is run.)

### E7 — Seasonal, extreme-event and station-specific performance *(analysis, mostly of E1–E3 outputs)*
- **Hypothesis:** complexity gains, if any, concentrate in specific regimes (snowmelt onset, heat waves, regulated releases) that aggregate RMSE hides; ridge's aggregate advantage is driven by summer/winter low-variance periods.
- **Method:** stratify errors by season/month, by anomaly decile and by exceedance of fixed thresholds (e.g., 20 °C and 24 °C `[verify ecological thresholds from primary sources]`), by regulated vs free-flowing (confirmed stations only; classify remaining stations from independent documentation first), by station.
- **Metrics:** stratified RMSE/bias, extreme-day RMSE (top 5% anomalies), event metrics (POD, FAR, CSI), reliability of onset timing; mixed-effects model with station random effects for effect heterogeneity.
- **Confounders:** few extreme events per station; threshold choice; overlap among strata.
- **Support:** identifiable regimes where any model beats ridge/AR(1) by decision-relevant margins. **Reject:** no regime shows CI-separated gains.

### E8 — Operational data availability at issue time *(novel; enabling for E12)*
- **Hypothesis:** (a) the fraction of days on which a model has all required inputs at issue time is materially lower than the Phase I "79.9% scorable" figure; (b) models trained on approved daily means lose skill when served provisional, issue-time-derived features (training/serving skew).
- **Method:** (1) define issue time (e.g., 06:00 local); (2) build features from instantaneous-value (IV) data available at issue time (last 24 h mean, last observation, 24 h trend) and verify against approved daily means in a backtest; (3) compute availability under realistic data latency and dropout using IV archives; (4) measure skew by training on approved daily and evaluating on archived real-time (provisional) values (collected prospectively through E12a, or from IV history if provisional state can be reconstructed `[verify feasibility]`).
- **Metrics:** availability fraction by station/season; RMSE change under serving conditions; feature-construction mismatch error.
- **Compute:** light; mainly data engineering.
- **Confounders:** provisional-to-approved revisions cannot be reconstructed retrospectively; API changes `[verify current USGS Water Data API status]`.
- **Support/reject:** availability and skew quantified; if skew > pre-set tolerance, serve models trained on provisional-style data.

### E9 — Value of complexity under informative covariates, multi-horizon *(novel; tests H2)*
- **Hypothesis (H2):** at ≥ 3-day leads with air-temperature (and discharge) predictors, a nonlinear model (GBM) improves over ridge by ≥ 5% relative RMSE; at 1 day it does not.
- **Method:** horizons 1, 3, 7 d (direct multi-output, not recursive). Tier A "perfect prognosis": observed daily air temperature (gridded product, e.g., gridMET/Daymet/ERA5-Land `[verify]`) as covariate — a *labelled upper bound*. Tier B "operational": archived air-temperature forecasts at matching lead `[verify availability and period]`; shorter record. Models: ARX/ridge, GBM, GRU (only if E1 shows competitive); same covariates; same universe. Include interaction terms in ridge so the comparison is not "linear vs nonlinear in unequal features".
- **Metrics:** RMSE and MSE skill vs E3 baselines per lead; relative gain of nonlinear over linear with CI; permutation/ablation importance (lag vs covariate).
- **Compute:** moderate (hours).
- **Confounders:** Tier A overstates skill (perfect weather); Tier B short period; collinearity between air and water temperature; regulation breaks relation at tailwaters.
- **Support H2:** nonlinear gain at long lead only with covariates → complexity is conditionally justified. **Reject:** no gain → even with covariates, linear/ARX models suffice at these stations/horizons.

### E10 — Missing-data robustness *(novel in this setting; moderate)*
- **Hypothesis:** a fallback chain (full model → reduced-input model → AR(1) → climatology) degrades gracefully and outperforms imputation + full model when input gaps ≥ 2 days.
- **Method:** inject realistic gap patterns *resampled from the stations' actual gap-length distribution* (not uniform noise) on complete stretches; compare (a) exclude/fallback chain, (b) linear/seasonal imputation, (c) missingness-indicator features in GBM; stuck-sensor and drift injections as separate stress tests (explicitly labelled synthetic).
- **Metrics:** RMSE vs gap length and position; coverage of "forecast always issued"; error amplification from imputation.
- **Confounders:** synthetic gap realism; interaction with covariate availability.
- **Support/reject:** pre-set tolerance on degradation (e.g., ≤ 20% RMSE increase for gaps ≤ 3 days).

### E11 — Forecast uncertainty *(novel to cost-aware setting; minimal model additions)*
- **Hypothesis:** model-agnostic calibrated intervals (split-conformal and seasonal residual quantiles) around ridge, GBM and AR(1) achieve nominal coverage out of sample, and the *cost of uncertainty* differs little across families, so interval sharpness rather than point RMSE should drive model choice if sharpness differs.
- **Method:** calibration set = final year of training window; evaluate on forward test; heteroscedastic variants (residual scale by season/day-of-year); optional quantile loss versions only for GBM (no new family). Evaluate coverage conditional on season, lead, and extremes.
- **Metrics:** empirical coverage at 50/80/95%, interval width, CRPS from quantile grid, Winkler/interval score, event probability reliability.
- **Confounders:** non-exchangeability (time series), distribution shift, short calibration sets.
- **Support/reject:** coverage within ±3 percentage points of nominal overall and ±8 in seasonal strata.

### E12 — Prospective validation with live gauges *(novel; highest real-world value; tests H3)*
- **E12a (start immediately, archive-only):** a scheduled job (local or cloud cron) ingests USGS IV data at issue time, stores the **raw as-served values with retrieval timestamps and qualification codes**, and archives weather/discharge forecasts if used. Issues baseline forecasts (naive, AR(1), ridge) daily and stores them untouched. Pre-registered in OSF *before* data accumulate: stations, issue time, model versions, metrics, decision rules for model updates.
- **E12b (at ≥ 12 months):** evaluate H3 with MSE skill vs climatology+persistence at 1/3/7 d (once multi-day models exist), CIs via block bootstrap over days with station-clustered resampling; failure modes (data outage rate, latency); monitoring of drift.
- **Model changes:** frozen at start of each pre-declared evaluation period; any update creates a new, separately scored version.
- **Compute:** trivial per day; engineering and reliability are the costs. Archive must be backed up off-machine.
- **Confounders:** station outages; sensor swaps; provisional revisions; seasonal coverage (needs ≥ 1 full year); few extreme events.
- **Support H3:** CI excludes 0 for positive skill at each lead. **Reject:** skill indistinguishable from baseline → the retrospective gain does not transfer operationally.

### E13 — Hardware cost on a defined deployment scenario *(conditional; low priority until scenario exists)*
- **Precondition:** a one-page deployment scenario (where inference runs, power/memory budget, retraining frequency, number of sites) justified by a real stakeholder or documented gauge platform. Without it, do not run.
- **Hypothesis:** on the target device, ranking by inference energy/time follows E4's hardware-neutral cost, and the Pareto frontier is unchanged.
- **Method:** Raspberry Pi-class or MCU-class device, USB power meter or shunt measurement, ≥ 30 repeats, idle baseline subtracted, identical inference artifacts across models (ONNX/ compiled), thermal state logged.
- **Metrics:** joules/prediction, latency, peak RAM, cold-start, retraining cost (J).
- **Support/reject:** frontier membership unchanged or changed; either outcome is reported.

### E14 — Station expansion feasibility *(data-engineering study, enabling)*
- **Hypothesis:** additional USGS stations lacking a daily-value temperature series have usable instantaneous temperature series (history long and complete enough to derive daily means under a documented rule).
- **Method:** query site/series metadata for the candidate list from the preregistration's "fail criterion 3" set (e.g., Sacramento, Snake, Arkansas gauges) `[verify via current USGS services]`; derive daily means from IV with a completeness rule (e.g., ≥ 90% of expected readings per day); audit against existing dv series at overlapping stations to validate the derivation; define inclusion rules *before* inspecting any model results (record in an OSF-timestamped addendum).
- **Metrics:** number of qualifying stations; validation error of derived vs published daily means; completeness.
- **Output:** a station list for a Phase II-B confirmatory evaluation (not for reanalysis of Phase I).

---

## 4. Statistical analysis plan (applies to all confirmatory experiments)
- **Unit of inference:** station × time-block; aggregate across stations with a mixed-effects model (random station intercepts/slopes) or station-clustered bootstrap; report both station-level and pooled estimates.
- **Paired comparisons:** blocked bootstrap with **calendar-time blocks** (e.g., 14-day) rather than row blocks; Diebold–Mariano with HAC variance on squared-error loss differentials as a cross-check.
- **Equivalence:** two one-sided tests / CI inside ±δ for "no difference" claims; never infer equivalence from non-significance.
- **Multiplicity:** Holm across H1–H3 only; exploratory results reported with intervals, no p-value claims.
- **Seeds:** ≥ 5 for stochastic models; report across-seed SD separately from across-block uncertainty.
- **Skill scores:** MSE skill vs naive and vs AR(1) climatology baseline.
- **Power:** before E9/E12, simulate expected detectability given station count, autocorrelation, and the Phase I variance; if underpowered, enlarge the station set (E14) or extend duration rather than loosening thresholds.
- **Effect size reporting:** always alongside absolute °C and relative %, with a stated practical-significance threshold (to be set with reference to sensor accuracy `[verify]`).

## 5. Leakage controls (checklist, enforced by tests in `tests/`)
1. No feature at issue date d uses data dated ≥ d (unit test over all feature builders).
2. Climatology, scalers, imputation parameters fit on training years only.
3. Validation precedes test in time; final year held out untouched until freeze.
4. Spatial-temporal designs: training stations' data after T₀ excluded.
5. Covariates: forecasts issued ≤ issue time; no reanalysis in operational tier.
6. Early stopping uses validation, selection uses a *different* validation block when possible.
7. All random splits forbidden for time series.

## 6. Ranking of experiments
Scale 1 (low) – 5 (high). **Novelty:** scientific novelty relative to the literature. **Necessity:** methodological necessity for defensible conclusions about the original question. **Relevance:** relevance to the original Phase I question. **Feasibility:** solo, student, CPU-only, weeks. **Impact:** real-world potential.

| Exp | Type | Novelty | Necessity | Relevance | Feasibility | Impact | Priority |
|---|---|---|---|---|---|---|---|
| E0 Reproduction | Correction | 1 | 5 | 5 | 5 | 2 | **Tier 0 (gate)** |
| E12a Prospective archive (start) | Novel enabler | 3 | 4 | 3 | 5 | 5 | **Tier 0 (start now; time-critical)** |
| E3 Strong baselines | Correction | 2 | 5 | 5 | 5 | 3 | **Tier 1** |
| E1 Equal information / matched samples | Correction | 2 | 5 | 5 | 4 | 3 | **Tier 1** |
| E2 Forward & spatio-temporal validation | Correction | 3 | 5 | 5 | 4 | 4 | **Tier 1** |
| E4 Cost methodology | Correction | 2 | 4 | 5 | 4 | 3 | **Tier 1** |
| E6 Sensitivity | Correction | 1 | 4 | 4 | 5 | 2 | Tier 1 |
| E5 Capacity sweeps | Correction + extension | 3 | 4 | 5 | 3 | 3 | Tier 2 (after E1–E3) |
| E7 Seasonal/extreme/station | Analysis | 3 | 4 | 4 | 4 | 4 | Tier 2 |
| E8 Operational availability | Novel | 4 | 4 | 3 | 3 | 5 | Tier 2 |
| E9 Complexity × covariates × horizon | **Novel (core)** | 5 | 3 | 4 | 3 | 5 | Tier 2 (the main new science) |
| E11 Uncertainty | Novel (applied) | 3 | 3 | 3 | 4 | 4 | Tier 3 |
| E10 Missing-data robustness | Novel (moderate) | 3 | 3 | 3 | 3 | 4 | Tier 3 |
| E14 Station expansion | Enabling | 2 | 3 | 2 | 3 | 4 | Tier 3 |
| E12b Prospective evaluation | **Novel (core)** | 4 | 5 (for operational claim) | 4 | 2 (needs ≥ 12 months) | 5 | Tier 3 (calendar-gated) |
| E13 Hardware energy | Novel (conditional) | 3 | 2 | 4 | 2 | 3 | **Hold** until scenario defined |

**Genuinely novel contributions (if executed well):** E9 (complexity value as a function of information and lead time under forward-looking validation), E8 (operational availability and training/serving skew for stream temperature), E12 (prospective multi-station verification), and the cost-methodology result of E4 if library overhead is shown to dominate published "efficiency" comparisons. **Methodological corrections (necessary, not novel):** E0, E1, E2, E3, E4 (partly), E5 (partly), E6.

**What I deliberately did not propose:** new model families (LSTM, transformers, NGBoost, foundation models) or a dashboard. They add complexity without a hypothesis; revisit only if E1/E9 show a competitive neural model and a stakeholder need exists.

## 7. Sequencing and gates
```
Month 0     E0 reproduction ── gate A: Phase I baseline reproduced? (else debug; nothing else starts)
Month 0     E12a archive pipeline + OSF pre-registration (time-critical, low cost)
Months 1–2  E3 baselines → E1 equal-information → E2 validation designs → E4 cost methods → E6 sensitivity
            gate B: do Phase I conclusions survive? (writes "Phase I robustness note"; decide whether the core thesis stands or needs reframing)
Months 3–4  E5 capacity sweeps (only on corrected designs) + E7 stratified analysis
Months 4–7  E8 availability + E9 covariates/horizons (primary hypothesis H2; pre-register analysis plan before running)
Months 6–8  E11 uncertainty, E10 robustness, E14 feasibility
Month 12+   E12b prospective evaluation (H3); E13 if a deployment scenario exists
```
Timeline is a proposal to be adjusted to school schedule; only E0, E12a and E3 are urgent.

## 8. Compute and resources (all `[est]`)
- Hardware: the existing Windows 10 desktop CPU suffices for E0–E11 (hours per experiment; GRU sweeps up to a day). No GPU assumed.
- Storage: predictions CSV per experiment (tens of MB); raw IV archive (E12a) grows ~ MBs/day for ~10 sites.
- Software: Python 3.11, pinned environment, Git, OSF account, optional scheduled-task runner (Windows Task Scheduler or a free cloud scheduler) — do not store credentials in the repository.
- Data: USGS NWIS/Water Data APIs; weather/discharge sources `[verify availability, licenses, archive depth]`.

## 9. Preservation of Phase I
Phase I files are never edited. Phase II repo holds read-only copies under `phase1_reference/` and `data/phase1_frozen/` with SHA-256 checksums and a tagged Git commit; new code reimplements pipelines in `src/` and is validated against Phase I outputs (E0). The original `High School Symposium` folder is not modified except by an *approved* reorganization (see `MIGRATION_PLAN_PROPOSED.md`), which is not required for Phase II work.

## 10. Decisions required from the author before execution
1. Approve primary hypotheses H1–H3 and equivalence margins (δ₁ = 0.02 °C proposed; practical-significance threshold relative to sensor accuracy).
2. Confirm the issue time and the set of forecast leads (1, 3, 7 days proposed).
3. Choose where the prospective pipeline will run reliably (always-on machine vs cloud scheduler).
4. Decide whether to externally pre-register (recommended: OSF) and whether any public code/data release is wanted (Phase I audit suggested GitHub + Zenodo; **not done; requires approval and a pickle→CSV export**).
5. Decide whether a deployment scenario for E13 exists.
6. Approve or modify the migration plan.

---

## 11. Addendum v0.2 (2026-12-22): direction, prior systems, and the architecture test
Sections 1-10 are unchanged. The author approved calibrated forecasts and the NEON challenge as the main Phase II goal. Section 11.3 is a **proposal**; it has not been approved.

### 11.1 What was checked
| System | Checked fact | Consequence |
|---|---|---|
| USGS Delaware (Zwart et al., JAWRA 59:317-337) | 7-day daily **maximum** forecasts; RMSE 1.1-1.4 C at 1 day, 1.4-1.9 C at 7 days; 65-82% of observations inside the 90% intervals. Data release (doi 10.5066/P96R34A7, CC0): real-time 2021 predictions at **five** sites, paired with observations | Good pilot for recalibration; too small and too short for general claims. Different target from Phase I (daily mean) |
| TempEst-NEXT (J. Hydrology 2026) | Ungaged model with no local calibration. Median RMSE 2.3 C at two-day lead at unseen gages; its site-fitted version (NEWT) 1.4 C | A gauge-corrected version beating 2.3 C proves little; it must beat local-only models |
| TempEst-NEXT live archive (HydroShare b8852529...) | 1-7 day forecasts since April 2026; about 3,600 sites since 2026-06-24. Sites are sampled **watershed outlets, not gauges**. Authors state that forecasts before 2026-06-18 used a buggy model that gave strange mountain predictions | Archive needs matching to gauges before use. The April 2026 Rocky Mountain miss must not be cited as a snowpack weakness unless it persists after the fix |
| TempEst-NEXT validation package (HydroShare abdb4e52...) | Described as including 320 test gages' data with forecast weather inputs | Candidate dataset for 11.3; **not yet downloaded or inspected** |
| USGS coarse-to-fine study (Barclay et al., WRR 2026, 10.1029/2025WR041874; abstract only read) | Combines a national model with local observations; pretraining then fine-tuning was most accurate; largest value where local data are limited | "Use local data to improve a national model" is **not new**. Full paper must be read before any novelty claim |
| NEON Forecasting Challenge | Accepts daily forecasts with uncertainty; stream sites included; scored automatically (CRPS) against climatology and persistence; target data arrive 1-7 days late | Main prospective test. Serves H3 sooner than a self-run pipeline |

### 11.2 Assessment: standalone vs correction of a regional forecast
- At one day ahead with a long gauge record, yesterday's reading already carries most of the information. Correction is not expected to beat a good local model there. [expectation, untested]
- Correction should matter most when the local record is short, or at longer leads where weather dominates. [expectation, untested]
- So neither architecture is chosen now. The comparison itself is the experiment.
- Dropped for now: cost-weighted conditional model selection. All candidates run in milliseconds, so there is no cost to trade off without a deployment scenario (see E13).

### 11.3 Proposed core experiment E15: how much local data does a useful forecast need?
- **Question:** as a new gauge collects data, when does a corrected regional forecast beat the raw regional forecast, and when does a local-only model catch up?
- **Record lengths:** 0, 14, 30, 90, 180, 365 and 1,095 days, always ending before the forecast is issued.
- **Arms:** (R0) raw regional; (R1) regional + mean bias; (R2) regional + exponentially weighted recent error; (R3) regional + ridge residual; (L1) climatology + anomaly persistence; (L2) local ridge with the **same weather forecast** as the regional model; (L3) site-fitted NEWT. No nonlinear arm unless R3 beats R2.
- **Uncertainty:** the same calibration method wrapped around every arm. Report coverage at 50/80/90%, interval width and CRPS.
- **Controls:** identical gauges, issue times and targets; gauges unseen by the regional model; forecast weather only.
- **Proposed decision rule:** pursue correction as the main contribution only if the best correction arm beats the best local-only arm by at least 5% CRPS, with a station-clustered interval excluding zero, at one or more record lengths. Otherwise build the standalone calibrated model and report the result.
- **Limits:** the validation package appears to support a two-day lead only; 3-7 days needs archived longer-range weather forecasts or the live archive matched to gauges.
- **Gate before E15:** read Barclay et al. in full, search for prior work on forecast record length and on calibrated stream temperature intervals, inspect the data package, confirm licences.

### 11.4 Revised order
1. E0 stage 1, then stage 2.
2. E3 (strong baselines) on the Phase I gauges.
3. Gate checks for E15.
4. NEON entry with a simple calibrated baseline, then E15.

### 11.5 Author preference (2026-12-22): accuracy and computational cost stay central
The author prefers accuracy vs computational cost as the main theme. E15 as written in 11.3 is therefore **not** the main experiment; its record-length axis is kept as one part of the design below. Details are proposed, not yet approved.

- **Main question:** how much forecast accuracy does each extra unit of cost buy, and when is the extra cost worth paying?
- **Cost is measured at network scale**, not per prediction: total time to train, retrain and issue calibrated forecasts for N gauges x leads, for N = 10, 100, 1,000 and 3,600. Report hardware-neutral cost (parameters, multiply-accumulates, memory) alongside wall-clock time, batched and unbatched, with repeats (E4).
- **Capacity sweep (E5)** replaces the fixed two settings per family used in Phase I. The GRU gets the same inputs as the other models (E1) before it is swept.
- **When cost pays:** repeat at 1, 3 and 7 days ahead, with and without weather forecasts (E9), and at several record lengths (from 11.3).
- **Accuracy** includes calibrated uncertainty (CRPS, coverage), not only RMSE.
- **Must include** climatology + anomaly persistence as the cheapest serious competitor (E3).
- **Decision rule to fix before running:** the smallest accuracy gain that counts as worthwhile, and the compute budgets considered. Budgets are set in advance so they cannot be chosen to favour one model.
- **Order:** E0, E3, E1, E4, E5, then E9 with record length. NEON entry runs alongside once a calibrated baseline exists.
