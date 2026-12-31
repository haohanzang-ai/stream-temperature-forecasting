# E3b simulation study: plan, version 2.3 (final redesign)
Written 2026-12-24. Version 2.2 approved by the author on 2026-12-27, after independent review (section 13). **No formal simulation has been run and no error rate or power result has been seen.** Exploratory runs on scratch seeds shaped version 2.2 and are not evidence (section 13). Not locked and not frozen: the gauge count, Stage 0, the refit check (section 8) and the author's separate approval of each formal stage come first. Made-up errors only. Settings marked "V1" come from Stage 0 on the eight previously examined Phase I gauges.

## 1. Purpose
Choose one statistical procedure for the confirmatory test using development scenarios. Then check that choice on reserved seeds and scenarios, and estimate power by sample size. The primary claim covers the three observed test years only; each year is also reported alone, and no wording implies future years. Results cannot change the hypotheses, the 0.02 deg C margin, the configurations or the station rules. Any change to code, settings or rules after development results exist starts a new, documented development cycle, with a new run id.

## 2. Estimands and the uncertainty each procedure captures
Let d_gk = RMSE(L_k) - RMSE(F) at gauge g over its matched test days. The estimate is **theta_k = sum over gauges of w_g d_gk**, with **w_g = 1 / (C x n_c)**: C occupied region x class cells count equally, and the n_c gauges in cell c share that cell's weight equally (`equal_cell_weights`).

| Target | Definition | Estimate | Uncertainty counted | Scored in simulation as |
|---|---|---|---|---|
| T1 Included gauges | the gauges actually analysed | same theta_k | time only | theta + weighted mean gauge effect |
| **T2 These cells (primary)** | mean over the listed cells of each cell's average over its eligible gauges | same theta_k | time, gauges within cells | theta, exactly |
| T3 Eligible population | as T2, cells weighted by their number of eligible gauges N_c | weights N_c / (n_c x sum N) | as T2 | not simulated |
| T4 New regions | ecoregions treated as a sample from a wider set | same theta_k | time, gauges, regions (9 clusters; rough) | theta minus the nine regions' mean effect |

T1, T2 and T4 share one estimate and differ only in what counts as random. T3 is a different weighting and so a different estimate.

**Rules for cells (fixed before any new-gauge temperature is seen):**
- **Empty at station selection:** the cell list is fixed from metadata and dates only. Every cell without an eligible gauge is reported by name. An empty cell changes the population T2 describes, so **the author decides before the freeze** whether to go on with "T2 over C of 27 cells". Results are not extended to missing cells, and no weight is moved to neighbouring regions.
- **Fewer than 20 of 27 cells occupied, or any class with fewer than 6 of 9 regions (proposed):** stop and redesign before freezing.
- **Emptied after the freeze** (all its gauges fail the data audit): use the next gauge on the pre-drawn reserve list. If there is none, the frozen target cannot be estimated: report the result over the remaining cells as a named deviation, not as the primary result.
- **One gauge in a cell:** keeps its full cell weight. Its within-cell variance cannot be estimated, so for **variance only** it is joined to the next region's cell in the same class. This does not change the estimate or target. Differences between joined cells are counted as sampling noise, which tends to overstate variance.

Population: T2 is the average over gauges like those eligible in each cell (unlimited population). If a cell's eligible gauges are all used, the finite-list version is also reported.

Years: RMSE is pooled over each gauge's matched days in the three test years, so years with more valid days weigh more. The temporal bootstrap treats test days as draws from a stable process. Other years, climate shift and the choice of test years are **not** covered.

| Source of variation | Class resampling | Cell resampling | Region clusters | Temporal blocks (all) |
|---|---|---|---|---|
| Which test days occurred, including weather shared by all gauges | | | | yes |
| Which gauges were sampled within a cell | yes, but ignores regions | yes | yes, within region | |
| Which regions were sampled | no | no | yes (9 clusters; rough) | |
| Model refitting on different training data | no | no | no | no |

**What the pigeonhole bootstrap result does and does not support** (Owen 2007, Ann. Appl. Stat. 1(2):386-411, doi:10.1214/07-AOAS122; text checked 2026-12-24). Owen shows that resampling rows and columns separately gives a mean-consistent estimate of the **variance of a mean** when row, column and cell effects are uncorrelated. He expects, but does not prove, reliability for smooth functions of means, and reports bias for ratio estimates. E3b differs in four ways:
1. neighbouring days are dependent (we resample 30-day blocks);
2. gauges are stratified with very small strata (we rescale, Rao-Wu);
3. the statistic is a difference of square roots of ratios;
4. we need simultaneous coverage, not one variance.

The result motivates resampling both ways. It does **not** prove that our bounds are valid or conservative; only the simulated miss rates (section 7) address that.

### Simultaneous bounds: exact construction
- Statistic: M* = max over k of |theta*_k - theta_k| / SD_k, centred at the observed estimate.
- SD_k: standard deviation of theta*_k over all 999 replicates, the same for every replicate.
- Critical value: c = 95th percentile of M* x t(0.975, df) / z(0.975). df = n - 3 (class), n - number of variance strata (cell), 8 (region).
- Bounds: theta_k +/- c x SD_k, two-sided, over all eight k at once.

This is a **fixed-SE standardized-maximum bootstrap with a heuristic small-sample factor**. It is not a studentized (bootstrap-t) method, which would recompute the standard error inside each replicate. Comparison bounds are reported in `bounds.csv` but cannot be selected: the same maximum without the t/z factor, and Bonferroni t bounds. These bounds are called the **planned bounds** below.

### Within-class studentized bounds (`src/e3b_studentized.py`)
Added in version 2.2, because the planned bounds made too many false claims with skewed gauge losses in exploratory runs. The standard error has two parts: gauges within cells, and days shared between gauges (each gauge's own day noise is not counted twice). In each of 999 replicates, gauge residuals are resampled within regulation class and scaled to the within-cell SD of that class, and both parts of the standard error are recomputed. Limits use the equal-tailed percentiles of the largest and smallest studentized deviation over L0 to L7.
- Resampling within a class assumes residuals in that class are alike in shape. Real differences between regions make this approximate; the size is corrected, the shape is not.
- A lag whose losses show no variation (standard error below 1e-10 deg C) is reported as "deterministic", leaves the simultaneous maximum and gets **no claim**, unless it is constant by construction.
- A gauge that draws no scored day in a replicate is missing there. Covariances use the replicates each pair of gauges shares. Fewer than 30 shared replicates for any pair stops the analysis.

## 3. Claims and the study-level false claim
- **Sufficient at k:** upper bound for theta_k strictly below 0.02.
- **Materially worse at k:** lower bound strictly above 0.02.
- **Minimum at k:** sufficient at k and materially worse at every j < k.
- Outcomes: (1) minimum established; (2) sufficiency established, minimum unresolved; (3) sufficiency not established.

A **false claim** in a simulated study is any sufficient claim with true theta_k >= 0.02, or any materially-worse claim with true theta_k <= 0.02 (values within 1e-9 of 0.02 count as 0.02). A false minimum claim always contains one of these, so this event covers every confirmatory claim a procedure can make. Rates are reported against T1, T2 and T4; **selection and verification use T2**.

## 4. Procedure
**A claim needs the planned bounds and the within-class studentized bounds to agree at the same lag.** The studentized bounds are used at a total two-sided level taken from the ladder in `PROTOCOL.md` section 8.3: **5%, 4%, 3%, 2.5%, 1%**, first level that passes. They take the place of the BCa step there. The planned bounds stay at 5%.

Selectable: the five levels. Diagnostics, never selectable: the planned bounds alone, and the studentized bounds alone at 5%.

No longer compared (version 2.1 listed them): fixed sequences, which exceeded 14% false claims in every shape tested in exploratory runs because the choice of k reuses the same gauges; split gauges, which held their level but had low power (36% in the design case at 81 gauges); step-down. All lags are tested together on the test years, so no k is chosen on validation data, and validation results are descriptive.

## 5. Order of decisions, screening and choice
The level that passes depends on the sample size, so the sample size comes first.
1. **Design.** Count eligible gauges from metadata and dates. Take 5 gauges per cell (135, preferred) or 4 (108, the minimum). Fewer than 108: stop and consult. Unequal cells are judged by effective size, C^2 / sum(1/n_c), as a planning figure only; the simulations use the real number of gauges in every cell (`simulation/design.json`).
2. **Stage 0** on the V1 gauges.
3. **Development:** 25 scenarios x **2,000** studies, 999 bootstrap replicates, seed 112026. A level passes only if **both mandatory checks** hold in **every** scenario, each with at most 120 failures (6%):
   - **(a) one-sided misses**, for every lag **L0 to L7** and for the upper and lower bound separately. The bounds checked are the ones the claims use: the higher upper bound and the lower lower bound;
   - **(b) false claims about T2** by the whole procedure.
   Take the first level on the ladder that passes. It also has the highest power, because every stricter level claims less.
4. **Lock** the procedure, level and design together. If no level passes, nothing is chosen, verification does not run, and the author is consulted.

L0 is included in (a) because it belongs to the family of eight lags and enters the simultaneous maximum, although a season-only model is not expected to be near the margin.

The choice is made by code (`simulate.py lock`) and written once to `selection_lock.json` with the hashes of the code and design. It is never overwritten. **Every formal stage (develop, lock, verify, size) refuses to run until the author's approval of that stage is written in `design.json`.**

**Why 2,000, not 1,000:** a procedure whose true rate is exactly 5% passes "observed at most 6%" with probability about 0.94 per scenario at 1,000 studies. Across ten boundary scenarios that is only about 0.52. At 2,000 it is about 0.98 per scenario and about 0.83 across ten. The exact values are in `VERIFICATION_RULE.md`, generated at run time.

## 6. Independent verification (fixed now)
- Runs only after the lock, only for the locked procedure, and only if code, design and calibration are unchanged since development (checked by hash).
- Reserved seed 772027; **six** scenarios not used in development, at the locked design; **8,000** studies each.
- **Rule:** checks (a) and (b) of section 5, each with at most **444** failures of 8,000 (one-sided 95% Clopper-Pearson upper bound at most 6%: 5.989% at 444, 6.002% at 445), in **every** scenario.
- **Any failure prohibits confirmatory execution.** It is reported as a failure and no other procedure is substituted. `simulate.py gate` enforces this, and the confirmatory code must call it before opening a sealed year.

**Operating characteristics.** Exact binomial values supplied by the independent reviewer and reproduced by our code to five decimals (`test_reviewer_binomial_references`).

| Studies per scenario | Largest allowed count | P(pass), true rate 4% / 4.5% / 5% / 5.5% / 6% | Four independent scenarios pass at 5% |
|---|---|---|---|
| 3,000 | 158 | 0.99971 / 0.97878 / 0.76371 / 0.30438 / 0.04709 | 0.34018 |
| **8,000 (adopted)** | 444 | 1.00000 / 0.99999 / 0.98784 / 0.59002 / 0.04607 | 0.95224 |

Assessment of the proposed rule:
- **At 3,000 studies it is too restrictive.** A procedure that is exactly nominal (5%) fails at least one of four scenarios about two times in three.
- **It is adequately protective.** At a true rate of 6%, each scenario passes with probability at most 5%.
- **More replicates help materially.** 8,000 studies give joint pass probability 0.952 over four independent scenarios at a true rate of 5%, and 0.929 over the six now used, counting one check per scenario.

**What this does and does not show.** Monte Carlo uncertainty is about whether a finite simulation classifies a procedure correctly. Inferential error control is the procedure's own false-claim probability at nominal level 5%. Passing verification supports, but cannot prove, that the procedure's error rate is near 5% in conditions like those simulated. The 6% is a diagnostic tolerance for Monte Carlo noise and mild approximation error, **not** a new significance level.

## 7. Bound diagnostics
One-sided misses of every procedure, per lag L0 to L7 and per side, are written to `one_sided_misses.csv` for each stage. False claims are also reported against T1 and T4, and false "minimum" claims are counted separately.

## 8. Scenarios
**T2 is exact.** Regional effects are centred over the nine regions, so "at margin" means the primary target is exactly 0.02 in every study. In the first draft the target drifted by a random regional mean (SD 0.005-0.007), which would have diluted false-claim rates.

Development (25), all with the real cell counts:
- **8 normal:** similar or different models; SD 0.03; non-monotonic; L2 at the margin with longer lags fine; strong autocorrelation; regional effects and shocks; winter gaps, outages and short records.
- **5 shapes, all lags at the margin:** two groups of gauges; lognormal 0.5 and 0.9; gamma (never negative); 10% of gauges with a large loss.
- **5 with unequal classes, all lags at the margin:** one class with SD 0.02, 0.04, 0.05 or 0.06 deg C and the others 0.01; class means 0.04/0.01/0.01 with SD 0.06/0.01/0.01. SD 0.06 is the top of the range fixed in `PROTOCOL.md` section 8.3 before any method was tested. Applied to one class it is a stress test, not an empirical upper bound.
- **1 with year effects:** every gauge shifts together by year (SD 0.01), with the pooled three-year T2 exactly at the margin.
- **2 with mixed truths:** L1 clearly worse, L2 at the margin, longer lags fine; equal classes, and one class with SD 0.06 at L2. These give the highest risk of a false "minimum".
- **4 power, descriptive here:** V1 settings; V1 with 1.5x gauge variation; three days needed; small gauge variation with strong shared shocks.

Dropped from version 2.1: scenarios that differed only in how far gauge effects carry over from validation years (the procedure no longer uses them), 48 gauges (below the minimum) and the invented uneven design (the real cell counts are used).

**Year effects.** A 30-day block belongs to the test year in which it starts (days 0-364, 365-729, 730-1095); truth and generated errors use the same rule. The offset that puts T2 at the margin comes from a simulated population. **It is checked before each formal run against an independent population four times as large. An error above 5e-5 deg C stops formal execution, and this tolerance is not changed after any formal result has been seen.**

**Not covered.** Assuming gauges are independent random draws within cells, a group of gauges with large losses is missed with probability above 5% if it is smaller than 2.7% of all gauges at 108, or 2.2% at 135. Confined to one class, the limit is 8.0% or 6.4% of that class. Confined to one cell, no design here can rule it out. The paper reports the size of hidden group that would overturn each claim.

Power at the locked design (9, seed 312026, 1,000 each): the design scenario (true loss 0.01 at L2, between-gauge SD 0.03, regional share 0.25, 20% winter shutdown); L1 loss 0.04, 0.06 or 0.09 with between-gauge SD 0.067 and L2 loss 0.01; V1 settings; near margin (true loss 0.015); strong regional dependence; heavy missingness; loss mostly in one class. In E3a, L1 (the "Ridge_3f" model) lost 0.0905 on average over the eight V1 gauges, SD 0.0680, but under 0.008 at two of them.

Verification (6, reserved): listed in `simulate.py`, kind "verify". The four of version 2.1 now use the locked design. Two were added, because those four have normal gauge effects only: one wide lognormal class, and L3 at the margin with one wide class and uneven days. **None has been run.**

Limitations:
- The design scenario is a judgement, not an estimate.
- V1 settings rest on eight gauges in eight different regions, so the measured between-gauge error correlation is cross-region; within-region sharing is stressed separately.
- Models are not refitted on different training lengths. The earlier figure of 0.001-0.002 deg C was an unverified calculation about RMSE, not about contrasts, and is withdrawn as support. `stage0/refit_check.py` measures it on V1 gauges. **Rule fixed before running:** if the 95% interval for the mean change in the contrast stays inside +/-0.005 deg C for every k = 1..7 in the later fold, refitting may be ignored; otherwise it is added to the generator before this plan is locked.

## 9. Power decision rule (approved 2026-12-27)
Power is read at the locked design, after verification has passed.

| Reported for every size scenario | Column |
|---|---|
| P(any sufficiency claimed) | "Any sufficiency claimed" |
| P(true minimum proven) | "Correct minimum" |
| P(sufficiency, minimum unresolved) | "Sufficiency only" |
| P(no sufficiency) | "No sufficiency" |

| Decision | Condition (power at the point estimate) |
|---|---|
| **GO, both claims primary** | sufficiency at the true shortest k >= 80% in the design scenario **and** correct minimum >= 80% at true L1 loss 0.06, SD 0.067 |
| **GO, sufficiency primary; minimality secondary** | only the first condition holds. Sufficiency is then the only primary claim, and the protocol says before freezing that the minimum may stay unresolved |
| **NO-GO** | sufficiency below 80%. Stop; redesign before any new-gauge data |

Power for the minimum never blocks the study. It only decides whether the minimum is a primary or a secondary claim.

- L1 loss 0.06 is two-thirds of the V1 mean, chosen because V1 effects may shrink on new gauges. Losses of 0.04 and 0.09 are always reported next to it. Approved by the author on 2026-12-27.
- "Any sufficiency" can include false claims, so read it with the false-claim column.
- Rough planning numbers (normal approximation, gauge variation only, **not simulated**): with SD 0.067, the chance of showing L1 materially worse at 48 / 81 / 135 gauges is 0.34 / 0.62 / 0.89 at loss 0.04 and 0.98 / 1.00 / 1.00 at loss 0.06.
- If L2 is truly sufficient but L1 is close to the margin, no feasible sample settles the minimum. That is a finding, not a failure.
- If cells are unequal, also report T3.

## 10. Stages and seeds
| Stage | Command | Seed | Studies per scenario | Evidence? |
|---|---|---|---|---|
| smoke | `simulate.py smoke` | 52026 | 20 | **no**: code check and run-time estimate only |
| develop | `simulate.py develop` | 112026 | 2,000 | yes |
| lock | `simulate.py lock` | none | none | records the choice |
| verify | `simulate.py verify` | 772027 | 8,000 | yes |
| size (power) | `simulate.py size` | 312026 | 1,000 | yes |
| gate | `simulate.py gate` | none | none | says whether confirmatory work is allowed |

- Each study draws data, temporal blocks and each resampling method from separate seed streams. Results do not change when other procedures are added or removed.
- Saved scenario files are reused only if code, statistics modules, design and calibration hashes match.
- Reporting: results by regulation class, and the share of gauges with loss above 0.02 with its denominator and interval. Descriptive.
- Fallback: if no level passes or sufficiency power is below 80%, stop and consult. Estimates and intervals are then labelled model-dependent, every scenario is shown, and no "sufficient" claim is made.

## 11. Changes from version 1 (none based on results; none existed)
1. Verification separated from development and run only for the locked procedure; v1 ran everything at once.
2. Verification: 3,000 to 8,000 studies; rule changed to a one-sided Clopper-Pearson upper bound at most 6% in every scenario.
3. Development: 1,000 to 2,000 studies.
4. Simultaneous procedure changed from step-down to single-step; step-down kept as a non-selectable diagnostic.
5. Power is scored against T2, not against theta alone. The "correct minimum" requires every shorter model to be truly above the margin (v1 could count an impossible claim as correct).
6. T1 added; outcome classes 1-3 recorded.
7. Zero-variance contrasts no longer produce NaN; gauges without scored days raise errors; non-finite calibration stops the run.
8. Resume refused if code or settings changed.
9. Sample-size scenarios: 8 to 22, with a decision rule set by feasibility.

## 12. Changes from version 2 to 2.1 (before any formal result)
1. Estimate and truth now use equal **cell** weights. Version 2 used equal **gauge** weights, which is T2 only for balanced cells (81, 108, 135); at 48 gauges, region weights ran from 0.0625 to 0.125 instead of 0.111.
2. T2 is exactly at the scenario value; T4 moves instead (section 8).
3. Split gauges: cell-wise split. The old one could remove whole cells from the confirming half.
4. Scenarios: development 14 to 17, size 22 to 31. The settings of the four verification scenarios are unchanged, but they use the corrected generator too.
5. Comparison bounds added (diagnostic only).
6. The runner now stops after the smoke test; development simulations are a separate step (`RUN_DEVELOP.cmd`).

**Code checks done 2026-12-24** (browser Python 3.14, not the pinned environment; log in `execution_logs/`): all 48 development and size scenarios ran with finite output; an interrupted run resumed correctly; deleted scenarios regenerated identically; changed code, study count or calibration was refused; the lock could not be overwritten. The four reserved verification scenarios were not run. With uneven cells the bootstrap centre shifts by less than 0.01 SD, which is negligible.

**Run time of version 2.1** (measured at browser speed, one process, 81 gauges): 0.284 s per study with all 12 procedures, 0.209 s with one. Projected total CPU: development 2.6 h, size 1.9 h, verification 1.7 h. Time on the author's Python with three processes is not yet measured; the smoke test reports it.

## 13. Changes from version 2.1 to 2.2 (approved by the author 2026-12-27; no formal result existed)
Exploratory simulations on scratch seeds, reviewed independently, showed that the planned bounds alone make too many false claims when gauge losses are skewed (8.9% with gamma losses at 81 gauges; 29.6% with one class at SD 0.06). They also showed that 81 gauges cannot meet the error and power rules together. These runs guided the changes below. They are not evidence for the locked procedure, which must pass development and verification on the reserved seeds.
1. Procedure: agreement of planned and within-class studentized bounds, on the protocol's level ladder (section 4).
2. Design first: 135 gauges preferred, 108 minimum; simulations use the real cell counts (section 5).
3. Two mandatory checks, one-sided misses for L0 to L7 and whole-procedure false claims, in development (120 of 2,000) and verification (444 of 8,000). This keeps both requirements of `PROTOCOL.md` section 8.3.
4. A failed verification prohibits confirmatory execution, enforced in code (section 6).
5. Scenarios: skewed shapes, unequal classes, year effects and mixed truths added; two reserved scenarios added (section 8).
6. Claims limited to the three test years. Empty cells go back to the author.
7. Sufficiency power decides whether to go on; minimum power only decides primary or secondary (section 9).
8. Formal stages need the author's written approval in `design.json`.

**Code checks done 2026-12-27** (Linux, Python 3.11.18 with the pinned packages; **not** the project's Windows Python): 35 of 35 and 27 of 27 tests passed. In a throwaway copy with scratch seeds, invented settings and 100 to 400 studies, every stage ran in order; an interrupted run resumed with identical results; unapproved stages, fewer than 108 gauges, unaccepted empty cells, a second lock and changed code were refused; a failed verification blocked the power stage and the gate. The reserved scenarios and formal seeds were not used. The Windows run is `RUN_TESTS.cmd`.

## 14. Implementation corrections after cross-review (2026-12-27; no formal result existed; method unchanged)
- **Design input (review I01).** `design.json` must hold 9 x 3 whole counts from 0 to 5, total 108 to 135; floats are refused, never rounded. Each stage approval, and any acceptance of empty cells, must be text of at least 20 characters with a date; true, false, null and placeholders are refused. The cells must equal the written-rule allocation that `feasibility/design_size.py` saved for the named feasibility run, population and cell size, with the hash of its `completeness.csv`. The Stage 0 refit check must have saved `refit_result.json` with the rule met; otherwise development refuses to run.
- **Evidence (review I02).** Results are refused if empty, incomplete, duplicated, of the wrong study count, or holding counts outside 0 to n. Each record (lock, verification, power) stores the SHA-256 of its evidence files. The power stage and the gate recompute the verification result and the power decision from the validated evidence and refuse any record that disagrees. The code hash now also covers `PLAN.md`, `STATION_SELECTION.md`, `design_size.py` and the design binding, so editing the plan after a lock invalidates later stages.
- **Ecoregions (review I03).** The nine GAGES-II ecoregions are a fixed list in `design_size.py`; a region with no candidate stays as three empty cells, and an unknown label stops the script. The written-rule allocation now orders the whole candidate roster first and accepts only gauges meeting the completeness rules, as section 6 of the station rules says. The ecoregion labels were written from memory of the GAGES-II documentation and are checked when the real zip is read.

## 15. Approved design and estimand (author, 2026-12-27)
Metadata-only feasibility (run feas_20261227_162734, completeness.csv SHA-256 234a879b...b664) gave 104 gauges under the written rules, below the 108 minimum. The author approved Option A: a class shortfall is filled from the same class up to six gauges per cell. Result: **121 gauges, 121 distinct HUC8s, 24 occupied cells, class totals 44 / 35 / 42, effective size 97.4.** T2 is defined over the 24 occupied cells, excluding SECstPlain/intermediate, SECstPlain/regulated and WestPlains/intermediate. Every formal scenario uses this allocation (simulation/design.json). The scenarios that give one class a wide spread put it on the class whose share of T2 is least precise, chosen by `least_precise_class()` from the cell counts before any formal run: for this design the minimal class (WestPlains/minimal holds one gauge). Effective size is a planning figure only. Power at this allocation is unknown until the size stage runs.

## 16. Version 2.3: final redesign after the power NO-GO (approved by the author 2026-12-29)
**Record kept.** Run sim_20261227_162734 under v2.2: lock agreement, 5%; verification PASS (worst false T2 claims 315/8,000, upper bound 4.31%); power NO-GO (correct certification at the true shortest lag 73.7%, exact 95% CP 70.9-76.4%, in the design scenario). That plan is kept byte for byte as `PLAN_v2.2_at_NO-GO.md`; the run folder, lock and records are not modified, and the final v2.2 design.json is kept in `archive_v22/`. Full reasoning: `REDESIGN_PROPOSAL_v1.2.md` (with v1 and v1.1).

**Hypotheses.** theta_k = RMSE(L_k) - RMSE(F) under T2 (24 occupied cells, three sealed test years pooled), margin 0.02 deg C, K = 3.
- H1 (primary, B2): min(theta_1, theta_2, theta_3) < 0.02. Certified when at least one k in {1, 2, 3} gets an agreed upper bound below 0.02. L0 never counts toward H1. A deterministic or invalid endpoint carries no certification.
- H2 (secondary, B1): theta_3 < 0.02.
- H3 (descriptive): the shortest certified lag over L0-L7, called the true minimum only under the minimum rule.
- K rationale: the largest whole number of days below half of F's seven-day history (57.1% shorter); metadata-only recovery after gaps 8.1 -> 3.4 days (partly mechanical); availability +1.2 points. No physical-memory or accuracy claim. Disclosure: blind to sealed outcomes, not to earlier synthetic L3 results.

**Procedure and level.** Unchanged procedure family; the level ladder (5, 4, 3, 2.5, 1%) and first-passing rule are rerun in a new development stage and written by a fresh lock.

**Error control.** Both mandatory checks unchanged and gating (sections 5, 6). A false H1 rejection or false certification of a lag <= 3 is contained in the whole-procedure false-claim event. H1 and H2 false counts are reported, not gating.

**Scenarios.** Development: the 25 v2.2 scenarios, unchanged. Power (10): P1 design (theta 0.6, 0.09, 0.01, 0.005, 0, 0, 0, 0) and P2 only the cap sufficient (0.6, 0.09, 0.03, 0.01, 0, 0, 0, 0) are must-pass; P3 cap boundary at 0.015 (0.6, 0.09, 0.03, 0.015, 0, 0, 0, 0); P4-P6 L1 loss 0.04, 0.06, 0.09; P7 V1; P8 strong regional dependence; P9 heavy missingness; P10 loss mostly in one class. Verification (8): the six v2.2 reserved scenarios re-verified with a fresh seed, plus V7 (global H1 null with year effects: L1-L7 at 0.02, year SD 0.015, gamma, regional share 0.25, shock 0.4, winter 0.2) and V8 (cap boundary: 0.6, 0.06, 0.04, 0.02, 0.005, 0.004, 0.003, 0.002; least precise class SD 0.06 at L2 and L3, others 0.01, class means equal; gamma; regional share 0.5, shock 0.5, lag correlation 0.8, autocorrelation 0.5; no gaps, winter shutdown or short records). Unnamed settings are inherited from v2.2; T2 truth equals theta exactly; V7 runs only if the year-truth error is at most 5e-5 deg C.

**Seeds.** Smoke 52027, development 112027, verification 772028, power 312027. The v2.2 seeds are not reused.

**Power rule.** H1 power (correct certification of some k <= 3) of at least 80% in both P1 and P2: GO. Either below: NO-GO.

**Stopping rule.** This is the final redesign. Any failed gate (no level passing in development, verification over 444 in any scenario on either check, or power NO-GO) gives the descriptive fallback of section 9 with both NO-GO results reported. No further change of endpoint, margin, cap, eligibility or scenarios.

**Approvals.** design.json names the run id; each stage approval must name it, and a stage refuses to run under any other run id.
