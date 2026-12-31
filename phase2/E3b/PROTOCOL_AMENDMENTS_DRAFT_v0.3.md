# E3b protocol: draft amendments for v0.3
**Status: DRAFT, 2026-12-24, updated 2026-12-27. Not frozen.** A10 and the changes to A1, A2, A3 and A8 were approved by the author on 2026-12-27; the rest still needs approval. These amend `PROTOCOL.md` v0.2, which is left unchanged as the record of what was reviewed. Written before any simulation, and before any temperature value from a new gauge was requested or seen.

## A1. Estimands (amends sections 1 and 6)
*(T2 conditionally approved by the independent reviewer, 2026-12-24. Weights, empty-cell, singleton and merging rules: `simulation/PLAN.md` section 2.)*
- **Primary: T2.** Weighted mean of RMSE(L_k) - RMSE(F) with gauge weight 1 / (C x n_c): each of the C occupied region x class cells counts equally, and gauges within a cell share its weight equally. If a cell is empty, the author decides before the freeze whether to go on with "T2 over C of 27 cells", missing cells named (approved 2026-12-27). The cell list is fixed before any new-gauge temperature is requested.
- **Secondary:**
  - T1: the included gauges themselves (temporal uncertainty only).
  - T4: new regions (ecoregion cluster resampling; nine clusters, so rough).
- **Sensitivity: T3**, cells weighted by their number of eligible gauges. Used if cells end up unequal.
- None of these covers climate change across years or refitting uncertainty, unless the refit interval in A9 is used.

## A2. Decision framework (amends section 7)
- **Outcomes:**
  1. minimum established;
  2. sufficiency established, minimum unresolved;
  3. sufficiency not established.
- **Claims:**
  - Sufficiency: upper bound strictly below 0.02.
  - Materially worse: lower bound strictly above 0.02.
  - A value at the margin supports neither claim.
  - The minimum needs every shorter model materially worse; one undecided shorter model blocks it.
- **Correction to v0.2.** v0.2 said the fixed sequence keeps the error at 5% without splitting alpha. That needs the choice of k on validation to be independent of the test estimation error for the chosen target, plus valid single bounds. For T1 this is plausible but not automatic (carry-over between periods would weaken it). For T2 and T4 it fails to the extent that gauge effects persist into the test period; the inflation can be negligible or large (PLAN.md section 4).
- **Choosing the procedure (approved 2026-12-27).** A claim needs the planned simultaneous bounds and the within-class studentized bounds to agree at the same lag, on test data alone. The pre-set simulation rule locks the level (`simulation/PLAN.md`, sections 4 and 5). Fixed sequences and split gauges are no longer candidates.
- **Step-down is excluded.** Directional familywise control is not established for it under dependence.

## A3. Training and validation policy (amends sections 3 and 4)
Common to every procedure:
1. Seasonal terms are fixed functions of the date; nothing is fitted.
2. Climatology and damping for model D are fitted on training years only.
3. Ridge alpha is chosen for each configuration on validation years, from models fitted on training years.
4. Final models are refitted once on training + validation, with alpha fixed.
5. Test years are sealed until `selection.json` is committed.

Validation years serve only to choose alpha; no k is chosen on them (approved 2026-12-27). No scaler is used in the primary analysis (raw features); in the standardized sensitivity analysis, means and SDs come from the fitting years only.

The simulations do not refit models. The earlier 0.001-0.002 deg C estimate is unverified and withdrawn. `stage0/refit_check.py` compares training-only and training + validation fits on V1 gauges, on the contrasts, with the decision rule fixed beforehand (PLAN.md section 8).

## A4. Margin justification (new subsection of section 7)
The 0.02 deg C margin was set by the author before E3a and does not change. The supporting argument borrows the preserved-fraction idea from FDA noninferiority guidance (FDA 2016, *Non-Inferiority Clinical Trials to Establish Effectiveness*). **That is an analogy only:** there is no patient benefit, placebo or regulatory standard here.

F's advantage over damped persistence in E3a (exploratory; eight previously examined gauges), and the share that a 0.02 loss would preserve:

| Reference advantage | Value (deg C) | Preserved |
|---|---|---|
| Pooled RMSE, 95% lower bound | 0.0819 | 75.6% |
| Mean over gauges, point estimate | 0.0897 | 77.7% |
| Mean over gauges, 95% lower bound, **these eight gauges fixed** | 0.0770 | 74.0% |
| Mean over gauges, 95% lower bound, **gauges as a sample** (t, 7 df) | **0.0333** | **40.0%** |
| Hypothetical | 0.0400 | 50.0% |

- **Correction.** An earlier draft said at least about 76% is kept. That treats the V1 gauges as the whole population and uses pooled RMSE, which is a different estimand from T2. For a claim about a population of gauges, V1 supports only about 40%.
- **T2 cannot be computed from V1.** Eight gauges can fill at most 8 of 27 cells, with at most one or two gauges each, and their regulation classes have not been assigned from GAGES-II. The mean over gauges is the closest available value. The advantage varies greatly (0.002 to 0.166 between gauges) and is under 0.008 at two gauges, 09380000 and 12438000.
- **Constancy check (fixed now; changes wording only, never the margin or the test).** Let A be F's advantage over damped persistence on the new gauges, under T2, with a two-sided 95% interval:

| Lower bound of A | Wording allowed for a "sufficient" result |
|---|---|
| at least 0.04 | "within 0.02 deg C of the reference, preserving at least half of its advantage over damped persistence" |
| 0.02 to 0.04 | "within 0.02 deg C of the reference" only; state that the margin may exceed half of the reference's advantage |
| below 0.02 | as above, and state that the reference is not shown to beat damped persistence by more than the margin, so sufficiency says little about the value of longer history |
- **Scale.** USGS daily mean temperatures in the V1 data are reported to 0.1 deg C, which can be checked in the V1 predictions file. 0.02 deg C is a fifth of that reporting resolution. Reporting resolution is not measurement accuracy, so no claim is made that 0.02 is below instrument error. USGS TM 1-D3 (Wagner and others, 2006) gives calibration and reporting criteria for temperature sensors; the exact values were not verified in this session and are not cited.
- **Sensitivity margins** of 0.01 and 0.05 deg C are reported descriptively with the same procedure. **0.02 is the only confirmatory margin.**

## A5. Common-support accuracy versus operational information efficiency (amends section 5)
- **Accuracy:** identical gauge-dates for every model, namely days with an Approved target and seven Approved previous days.
- **Operational efficiency:** for each history length k, reported separately:
  - forecast availability: share of calendar days whose previous k days have values of any status;
  - scoreable availability: forecast availability with the target observed;
  - recovery after gaps.
- Raw completeness and matched coverage are reported separately. Definitions are in `feasibility/completeness_dates.py`.
- **Proposed populations:** primary, at least 80% matched test coverage; secondary, 60-80%; below 60%, reported only.
- Exclusions caused by winter shutdowns are counted by region and class.

## A6. Bootstrap details (amends section 8.1)
- Each replicate draws nb - 1 calendar blocks, a rescaled bootstrap. With 37 test blocks that is 36 draws, not 37 as v0.2 said.
- Gauges are resampled with Rao-Wu rescaling (n_h - 1 draws, weight n_h/(n_h - 1)) within the strata of the locked resampling method. Single-gauge cells are merged within class for variance only.
- Resampling both gauges and time is motivated by Owen (2007, doi:10.1214/07-AOAS122), whose result covers the variance of means under uncorrelated crossed effects. It does not establish validity or conservativeness for these dependent, nonlinear RMSE contrasts. Simulated miss rates are the evidence.
- The planned simultaneous bounds are a fixed-SE standardized-maximum bootstrap with a heuristic t/z factor. The second set of bounds is studentized within regulation class (PLAN.md section 2; A10).

## A7. Model checks (amends section 13)
The 0.01 deg C tolerance is withdrawn. Checks are now exact algebraic comparisons at 1e-6 deg C:
- least squares on lag 1 + one-day change versus lags 1-2;
- least squares on season only versus the damped-persistence climatology;
- scikit-learn ridge versus a closed-form ridge for every configuration.

Ridge-penalty differences between equivalent spans are reported, not tested. **L7 and F are different models**: F has the 7-day SD and constrains lags 4-6; L7 does not. L7's sufficiency is not guaranteed by construction.

## A8. Sample size (amends section 9 and the station rules)
**Approved 2026-12-27.** 135 gauges preferred (5 per cell), 108 the minimum (4 per cell); fewer than 108: stop and consult. This replaces "at least 48 eligible gauges" in PROTOCOL.md section 9. Then the go / no-go table in PLAN.md section 9 applies. Sufficiency power must be at least 80%. The minimum is a primary claim only if the chance of proving the true minimum is also at least 80% at a true L1 loss of 0.06 deg C (between-gauge SD 0.067); otherwise it is declared secondary before the freeze, and the study goes on with sufficiency as its only primary claim.

## A9. Not yet implemented, required before freeze
1. The confirmatory analysis code for new gauges: download, sealing, periods, alpha selection, refit, scoring, `selection.json`.
2. The refit-inclusive interval of v0.2 section 8.2.
3. A dry run of the full confirmatory pipeline on V1 gauges, which are previously examined, with the test-year seal enforced.

## A10. Error control (amends section 8.3; approved 2026-12-27)
| v0.2 requirement | Now |
|---|---|
| (a) each one-sided bound misses the truth at most 6% of the time | kept and mandatory, for every lag L0 to L7 and each side, on the bounds the claims use |
| (b) the whole procedure makes a false claim at most 6% of the time | kept and mandatory, for T2 |
| choosing k first on validation data | removed; all lags are tested together on the test years |
| if it fails: BCa bounds, then 4%, 3%, 2.5%, 1%; if none passes, stop and consult | studentized bounds replace BCa; the levels, read as total two-sided simultaneous levels, and the stop rule are kept |

- Development: at most 120 failures of 2,000 for each check in every scenario. Verification: at most 444 of 8,000.
- **Any verification failure prohibits confirmatory execution.** The confirmatory code must call `simulate.py`'s `confirmatory_gate` before it opens a sealed year.
- The primary claim covers the three observed test years only. Each year is also reported alone.
- No claim is made at a lag whose losses show no variation, unless it is constant by construction.
- Between-gauge SDs up to 0.06 deg C, the top of the range in section 8.3, are also applied to a single regulation class.
- **Design and estimand (approved by the author 2026-12-27).** A class shortfall is filled from the same class up to six gauges per cell (Option A): 121 gauges in 24 occupied cells. T2 is the equal-cell average over those 24 cells; SECstPlain/intermediate, SECstPlain/regulated and WestPlains/intermediate have no eligible gauge and are excluded, aggregate class weights are therefore unequal (minimal 9, intermediate 7, regulated 8 cells), and results do not generalize to the missing cells. T3 stays secondary.
- **A11 (approved by the author 2026-12-29): final redesign.** After the v2.2 power NO-GO, the primary hypothesis is H1: at least one history length of 1, 2 or 3 days is noninferior to F under T2 (margin 0.02 deg C); H2 (L3 alone) is secondary and the shortest demonstrated lag descriptive. The inference procedure, level ladder, mandatory checks, design and eligibility are unchanged. Fresh development, lock, verification (six reserved scenarios with a new seed plus V7 and V8) and power (P1 and P2 must reach 80%). A failure at any gate gives the descriptive fallback. Details: simulation/PLAN.md section 16.
- Implementation safeguards (2026-12-27, after cross-review; the method is unchanged): the design must come from the saved feasibility allocation, approvals must be written text, and every stage record must match its evidence files (PLAN.md section 14).
