# E3b protocol changes
v0.1 (2026-12-22) was reviewed but never committed to Git; the files were updated in place. This table records what it said. No data had been seen when v0.2 was written.

## v0.1 to v0.2 (2026-12-23)
| # | v0.1 | v0.2 | Why |
|---|---|---|---|
| 1 | Minimum shown if L(k) passes and L(k-1) fails | Every shorter model L0..L(k-1) must be materially worse; otherwise sufficiency only, or "at least m days" | Reviewer: accuracy may not be monotonic |
| 2 | Symmetric equivalence was primary | One-sided noninferiority, margin 0.02, is primary; equivalence and superiority reported separately | Reviewer: a shorter model that beats F must still qualify |
| 3 | Equal-gauge mean, some extra summaries | Same primary; adds median, ten worst gauges, relative skill, seasons, and margins of 0.01 and 0.05 | Reviewer |
| 4 | "H2 after H1", k-1 only; if none qualified, use k = 7 | Full fixed sequence with error-control argument; L0 added so k = 1 has a shorter model; no candidate means no sufficiency test | Reviewer. Forcing k = 7 would have tested a model that had already failed |
| 5 | Whole procedure not checked jointly | Simulation covers choosing k **and** testing it | Own finding: validation and test share the same gauges, so errors can lean the same way |
| 6 | Gauges resampled inside 27 cells | Resampled inside three regulation classes | **Own error corrected:** with three gauges per cell, variance would be understated by about one third |
| 7 | Bootstrap described briefly | Full algorithm; missing days, unequal counts, shared events, pass marks and fallback steps | Reviewer |
| 8 | Refitting uncertainty excluded | Second interval including refitting; decision interval labelled conditional | Reviewer |
| 9 | Test needed 95% interval beyond the margin for "not good enough", 90% for equivalence | Every confirmatory test is one-sided 5% | Consistency; required for the sequence argument |
| 10 | Basic counts per period | Adds minimum water years, validation per year, seasons in training and test | Reviewer |
| 11 | 2016 start allowed, not explained | Explained; unequal training between gauges, identical within; common-start sensitivity | Reviewer |
| 12 | Short cells filled from other regions | Full table for short cells, small classes and small totals; replacement order fixed | Reviewer |
| 13 | A reference label made a gauge "minimally regulated" | Dam data take precedence; the label decides only if storage is missing | Reviewer |
| 14 | DOR classes, distance recorded | DOR kept continuous; distance, dam details, discharge and release information where available | Reviewer; USGS SIR 2010-5153 |
| 15 | Regulated rivers expected to need less history | No direction stated for regulation | Two gauges are too few to support a direction |
| 16 | Speed claimed if range excludes 1 in all sessions | Three labels: detectable, reproducible, practically relevant | Reviewer |
| 17 | "External validation" | "Temporal evaluation replicated across external monitored stations" | Reviewer |
| 18 | One note on future correction | Ordered path: moderators, missing data, adaptive history, then correction | Reviewer |
| 19 | Climatology listed apart from the lag models | Climatology is L0 | Same model; simplifies the family |
| 20 | API field names `begin_utc`, `end_utc` | `begin`, `end` | API v1 schema checked |

## v0.2 to draft v0.3 (2026-12-24; draft amendments only, in `PROTOCOL_AMENDMENTS_DRAFT_v0.3.md`)
No simulation, Stage 0 run or new-gauge data existed when these were written. Details and bug consequences: `PREFREEZE_SESSION_REPORT.md`.

| # | Before | After | Why |
|---|---|---|---|
| 21 | Fixed sequence claimed 5% control without splitting alpha | Holds only for included gauges (T1); for population targets the procedure is chosen by simulation from fixed sequence, simultaneous single-step, split gauges | Lasting gauge effects shared by validation and test bias the choice of k |
| 22 | Simultaneous step-down in simulation | Single-step selectable; step-down diagnostic only | Directional familywise control of step-down not established under dependence |
| 23 | Verification ran with development, 3,000 studies | Separate locked stage, 8,000 studies, one-sided CP upper bound at most 6% in every scenario | Independence of verification; 3,000 rejects a nominal procedure too often |
| 24 | Development 1,000 studies | 2,000 | Pass probability for a nominal procedure across ten boundary scenarios 0.52 to about 0.83 |
| 25 | "These regions" undefined | Targets T1-T4 defined; T2 primary | Estimand clarity |
| 26 | Stage 0 checks at 0.01 deg C | Exact OLS and closed-form ridge checks at 1e-6; penalty differences descriptive | Loose tolerance was speculative |
| 27 | Margin justified by ratios | FDA preserved-fraction framing; constancy check on new gauges | Reviewer |
| 28 | Sample size 81 target | Set by feasibility up to 135; power go rule | Cheap data; avoid power-driven tuning (needs approval) |
| 29 | Availability only | Forecastable and scoreable availability separated | Reviewer |
| 30 | Simulation used equal gauge weights | Equal cell weights, matching T2; empty, singleton and merged cell rules written down | Code did not match the stated target at 48 and 60 gauges |
| 31 | "At margin" scenarios drifted off the T2 margin by a random regional mean | T2 exact; T4 moves | Would have diluted false-claim rates |
| 32 | Split gauges could drop whole cells from the confirming half | Cell-wise split | Changed the target silently |
| 33 | "Conservative", "valid for T1", "studentized"-style wording | Assumptions stated; bounds described exactly | Second review |
| 34 | Margin keeps at least about 76% of F's advantage | About 76% only for pooled RMSE with V1 gauges fixed; about 40% with gauges as a sample; constancy wording table | Different estimands |
| 35 | Sample size by feasibility | Feasibility-and-power go / no-go table; nine minimality scenarios | Second review |
| 36 | Power scenarios (4) all favoured or were neutral to simultaneous bounds | Two added: one favouring the fixed sequence, one favouring split gauges | Balance, before any result |
| 37 | Refit effect assumed 0.001-0.002 deg C | Withdrawn; measured by `stage0/refit_check.py` with a preset rule | Unverified |
| 38 | One runner step ran everything up to the lock | Stops after the smoke test; `RUN_DEVELOP.cmd` is separate | Plan must be final first |

## Draft v0.3, second update (2026-12-27; approved by the author before any gauge count, Stage 0 run or formal simulation)
Exploratory simulations on scratch seeds, reviewed independently, are the reason for these changes. They are not evidence for the locked procedure.

| # | Before | After | Why |
|---|---|---|---|
| 39 | Procedure chosen from fixed sequence, simultaneous bounds and split gauges | A claim needs the planned and the within-class studentized bounds to agree at the same lag; the level comes from 5, 4, 3, 2.5, 1% | Planned bounds alone made too many false claims with skewed or unequal gauge losses |
| 40 | Target 81 gauges, minimum 48 | 135 preferred, 108 minimum | 81 gauges could not meet the error and power rules together |
| 41 | Screening on whole-procedure false claims | Two mandatory checks: one-sided misses for L0 to L7, and false claims about T2 | Restores both requirements of protocol section 8.3; L0 is in the family |
| 42 | A failed verification stopped the simulations | It prohibits confirmatory execution, enforced by `simulate.py gate` | Author's condition |
| 43 | Rows in the station rules asked for both power conditions | Sufficiency power decides whether to go on; minimum power only decides primary or secondary | Removes a contradiction between PLAN.md section 9 and the station rules |
| 44 | Empty cells dropped with T2 renamed | Reported by name; the author decides | An empty cell changes the population |
| 45 | Simulated designs of 48, 81 and 135 gauges | The real number of gauges in every cell (`simulation/design.json`) | Error and power depend on the allocation |
| 46 | Formal stages ran on request | Each needs the author's written approval in `design.json` | Author's condition |
| 47 | Normal, two-group and mildly skewed gauge effects | Stronger skew, unequal classes, year effects and mixed truths added; two reserved scenarios added | Weak spots found in exploratory runs |
| 48 | Claims described the test period | Claims limited to the three observed test years | Long-run claims failed in exploratory runs with year effects |
| 49 | Design counts and approvals checked loosely; six per cell, 4.9 and false were accepted | Whole counts 0-5, total 108-135; written approvals only; design bound to the feasibility allocation and to a met refit rule | Cross-review I01 |
| 50 | Empty or contradictory evidence could pass; the gate trusted stored decision text | Results validated before any decision; records carry evidence hashes; verification and power recomputed at the gate | Cross-review I02 |
| 51 | A region with no candidate disappeared from the design report | Fixed list of nine ecoregions; zero cells kept and named; unknown labels stop the script; whole roster ordered before the completeness check | Cross-review I03 |
| 52 | Class shortfall filled up to five per cell; design of 104 gauges, below the minimum | Filled up to six (Option A): 121 gauges, 24 cells; three empty cells accepted; T2 over 24 cells | Author's decision 2026-12-27 after feasibility and cross-review |
| 53 | Wide-class scenarios always used the minimal class | They use the least precisely estimated class, computed from the cell counts (minimal for this design) | Cross-review |
| 54 | Primary: sufficiency at the true shortest lag (power NO-GO, 73.7%) | Primary H1: some lag of 3 days or fewer noninferior; L3 alone secondary; shortest lag descriptive | Author's final redesign 2026-12-29 after cross-review |
| 55 | Power must-pass: design scenario, shortest-lag event | Must-pass P1 (design, unchanged) and P2 (only the cap sufficient), H1 event | Guards against an easier alternative |
| 56 | Six reserved verification scenarios | Same six with a fresh seed, plus V7 (H1 null with year effects) and V8 (cap boundary) | Year effects had no reserved scenario |
| 57 | Seeds 52026/112026/772027/312026 | 52027/112027/772028/312027 | Fresh cycle |
| 58 | Approvals checked for form only | Approvals and stages bound to the run id in design.json | Old approvals cannot cover the new cycle |
| 59 | Run id read from a global set only by the command line; approval matched as a substring | Run id passed explicitly to every formal stage and the gate; exact whole-token match | Cross-review I23-01: imported gate accepted copied evidence; new_cycle_extra covered new_cycle |
| 60 | Shortest certified lag not stored per study | One-hot shortest_L0..shortest_L7 and shortest_none in every study row | H3 descriptive output recorded, as approved |

Sources used this session: FDA 2016 noninferiority guidance (page located; M1/M2 framework from secondary summaries); Owen 2007, doi:10.1214/07-AOAS122 (verified); USGS TM 1-D3 (located; temperature criteria not verified, not cited numerically).

Sources used: USGS SIR 2010-5153 (introduction read); Walker and Nowacki 2011, PMC3019319 (read); USGS API v1 documentation (read); GAGES-II description and a 2009 variable list (read). USGS SIR 2021-5022 was supplied by the reviewer but **not read in full**, and nothing here relies on it.
