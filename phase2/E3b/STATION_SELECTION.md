# E3b station selection rules
**Status: v0.3, 2026-12-27. Gauge targets approved by the author; not frozen.** The sampling design in section 5 is final only after the metadata-only feasibility check (section 9). No temperature value has been downloaded or viewed. v0.2 is in Git and in `CHANGELOG.md`.

Principle: a script applies written rules and a fixed seed. Nobody picks a gauge by name, and no temperature or forecast error is seen before the list is final.

## 1. Sources
| Need | Source |
|---|---|
| Gauges, series dates, daily temperature | USGS Water Data API v1: `monitoring-locations`, `time-series-metadata`, `daily` |
| Region, basin, dams, storage, runoff, reference label | USGS GAGES-II, doi 10.5066/P96CPHOT |
| Current dams | US Army Corps National Inventory of Dams (NID); USGS NLDI for upstream position. Access not yet tested |

In API v1 the series dates are named `begin` and `end` (UTC). Full metadata can include `thresholds`, which may hold historic extremes; that field is never requested.

## 2. Population (checked from metadata)
1. USGS site of type stream (`ST`), contiguous United States, listed in GAGES-II.
2. Primary daily **mean** water temperature series (parameter 00010, statistic 00003).
3. Series begins on or before **2016-10-01** and ends on or after **2025-09-30**.
4. Has ecoregion, drainage area, storage, runoff and major-dam count.
5. Not among the 43 gauges listed in the Phase I preregistration.
6. Not in the same HUC8 as any of the nine Phase I gauges.

Tidal, canal and ditch types are excluded by rule 1. If a site has several qualifying series, use the one with the most observed days from 2014-10-01 to 2025-09-30; ties go to the first series ID alphabetically.

## 3. Completeness and seasons (checked by counts after download)
A **matched target** is an Approved daily value with all seven previous days observed.

| Period | Minimum |
|---|---|
| Training (from the later of 2014-10-01 and first day, to 2020-09-30) | 730 matched targets, and at least three water years with 120 or more |
| Validation (2020-10-01 to 2022-09-30) | 240 matched targets, and at least 90 in each water year |
| Test (2022-10-01 to 2025-09-30) | 360 matched targets, and at least two water years with 120 or more |
| Seasons (DJF, MAM, JJA, SON) | at least three seasons, each with 45 or more test targets **and** 90 or more training targets |

- **Why a 2016 start is allowed:** training runs to September 2020, so such a gauge still offers four water years. All models at a gauge use the same days. Requiring a 2014 start would remove newer gauges for no gain in fairness. Training length is reported, and a sensitivity analysis restarts every gauge at 2016-10-01.
- Gauges that stop in winter can qualify. Seasons without enough data are left out of that gauge's seasonal results, never filled.
- Completeness above the minimum is reported, not rewarded.

## 4. Regulation
**Continuous measure (always kept):** degree of regulation, DOR = upstream storage (megaliters per square km) / mean annual runoff (mm per year). One mm over one square km is one megaliter, so DOR is in years of flow. Normal storage is used; maximum storage is recorded.

**Working classes for sampling. These are operational definitions, not accepted thermal categories.**
| Class | Rule |
|---|---|
| Minimally regulated | DOR below 0.02 **and** no major dam upstream |
| Regulated | DOR of 0.10 or more **and** at least one major dam upstream |
| Intermediate | everything else |

GAGES-II defines a major dam as more than 50 feet high or storing more than 5,000 acre-feet. Results are also shown with regulated cutoffs of 0.05 and 0.20.

**Precedence when sources disagree**
1. Current NID dams confirmed upstream of the gauge, including dams built, enlarged or removed since GAGES-II. Storage and DOR are recalculated.
2. GAGES-II dam and storage values.
3. The GAGES-II "reference" label. It is recorded but **never overrides** dam data. It decides the class only if storage is missing, and the gauge is then marked "label only".

Every conflict is logged with both values. If upstream position cannot be confirmed, level 2 is used and the gauge is marked "NID unverified".

**Extra information, where available**
| Item | Source | Note |
|---|---|---|
| Distance to nearest major dam in the basin | GAGES-II | straight line, not along the river |
| River distance to nearest upstream dam | NLDI + NID | if access works |
| Dam height, storage, purpose, year | NID | |
| Discharge series at the gauge | USGS metadata | yes or no, with dates |
| Release depth, selective withdrawal | operator or USGS reports | no national source found; coded "unknown" unless documented |

Why distance matters: USGS work in the Willamette Basin found temperature changes of up to 6-8 deg C below tall dams, both warmer and cooler by season, shrinking with distance downstream. DOR alone cannot capture this. No causal claim about dams will be made.

The nine Phase I gauges are reclassified by the same rules.

## 5. Sampling design (provisional)
**Target 27 cells (9 GAGES-II ecoregions x 3 regulation classes) x m gauges: m = 5 (135, preferred) or m = 4 (108), with a class shortfall filled up to six per cell. Minimum 108.**

**Approved design, 2026-12-27 (feasibility run feas_20261227_162734):** primary population, m = 5, shortfall fill up to six: **121 gauges in 121 HUC8s, 24 occupied cells**, class totals 44 / 35 / 42, effective size 97.4. The author accepted the three empty cells SECstPlain/intermediate, SECstPlain/regulated and WestPlains/intermediate: T2 is defined over the 24 occupied cells, nothing is claimed for the missing ones, and T3 stays a secondary sensitivity analysis. Rejected: relaxing the HUC8 rule, lowering coverage standards, changing the regulation cutoff, lowering the 108 minimum. A cap of seven needs a separate decision. Both allocations are reported from the metadata counts, and the author confirms the one used in `simulation/design.json` before any simulation of error or power. Power and the go rule are in `simulation/PLAN.md`, sections 5 and 9.

## 6. Deterministic selection and replacement
1. Apply section 2. Record every site and its first failed rule.
2. Assign each candidate to one of 27 cells.
3. Sort each cell by site number, then shuffle with NumPy `default_rng(20261223)`, one generator for all cells, used in the cell order of step 5.
4. Reorder so smaller and larger basins alternate, split at the median drainage area of all candidates, starting with smaller. If one group runs out, continue with the other.
5. Join the cells in a fixed order (ecoregion alphabetically; then minimal, intermediate, regulated) and take gauges in rounds: first gauge of each cell, then second, and so on. Skip a gauge if its HUC8 already has a gauge taken earlier. The result is one ordered list per cell, with at most one gauge per HUC8.
6. **Author reviews.** Only errors in applying the rules may be corrected, with a log entry.
7. Work down each cell's list: download, count (section 3), accept or reject. Stop at m accepted.

**Replacement:** a rejected gauge is replaced by the next in the same cell. If a HUC8 gauge is rejected, the next gauge in that HUC8 becomes available at its original place in the order.

**Empty or short cells**
| Situation | Action |
|---|---|
| A cell has no eligible gauge | report it by name. This changes the population T2 describes: **the author decides before the freeze** |
| A cell has fewer than m eligible gauges | keep all of them; record the shortfall |
| Shortfall within a regulation class | add one gauge at a time from other ecoregions of the **same class**, in alphabetical order, repeating, up to **six** per cell (amended 2026-12-27, approved by the author: Option A) |
| Class still short of 9m (45 or 36) | accept the smaller number; never move gauges between classes |
| Class has fewer than 12 gauges | keep in the main analysis; make no comparison between classes |
| Fewer than 108 in total | **stop and consult** |
| 108 or more | proceed only if the simulations with the real cell counts pass both mandatory checks and sufficiency power is at least 80%. If only the minimum misses 80%, sufficiency is the only primary claim and the minimum is secondary (`simulation/PLAN.md`, section 9) |

**After the freeze** no gauge is removed because of its results. If USGS withdraws or revises a series, report it and show results with and without that gauge.

## 7. Diversity and bias
| Requirement | How it is covered |
|---|---|
| Climate regions | nine ecoregions, equal targets |
| Stream size | alternating small and large basins |
| Regulation | three classes, plus continuous DOR and distance |
| Data completeness | modest minimums, reported |
| Temperature variability, seasonal pattern | **not** used to select, since that would mean looking at temperatures first; described afterwards |

Remaining bias: long temperature records are more common on managed or well-funded rivers, and GAGES-II omits newer gauges. The feasibility check compares candidates with all GAGES-II gauges by region, size and regulation, so this can be described.

## 8. Data handling
- New data go only to `data/raw/E3b/<retrieval time>/`, with test years in `sealed_test/`. Phase I folders are never written to.
- Keep every returned field, including approval status, qualifier, series ID and last-modified time. Log each request with time, status and SHA-256.
- Processed files give a reason for every unused day: missing, provisional, outside -2 to 40 deg C, or duplicate.
- Flag, do not remove: a daily change above 10 deg C; the same value for 10 or more days above 1 deg C. Sensitivity results exclude flagged days.
- No gap filling.
- The optional USGS API key stays in the Windows variable `API_USGS_PAT`, never in chat, code, logs or Git.

## 9. Metadata-only feasibility check
Script: `feasibility/feasibility_metadata.py`. It can contact only two API collections, `time-series-metadata` and `monitoring-locations`. It refuses any other address and saves only a fixed list of fields, none of which holds temperatures.

It reports: how many sites pass each rule; counts in all 27 cells at three regulation cutoffs; how many begin before October 2014 and how many in 2014-2016; distinct HUC8s; reference-label conflicts; discharge availability; and a comparison with all GAGES-II gauges.

That script alone cannot show completeness or seasonal coverage.

**Amendment, 2026-12-23 (before any run).** A second script, `feasibility/completeness_dates.py`, counts complete days. It uses the `daily` collection but asks only for dates, approval status and qualifiers. The temperature field is never requested, and the download stops if USGS returns it. It reports:
- **raw completeness:** observed days / calendar days;
- **matched coverage:** days with an Approved target and seven Approved previous days / calendar days;
- **availability for k days of history:** days whose previous k days were all observed / calendar days;
- **recovery time:** days from the first reading after a gap until a forecast is possible again;
- two proposed populations: **primary**, at least 80% matched test coverage, and **secondary**, 60% to 80%. Both must also meet the minimums in section 3.

An 80% rule may exclude rivers whose sensors are removed each winter, so the number lost for that reason is reported.

**Amendment, 2026-12-27 (before any run).** A third script, `feasibility/design_size.py`, reads those counts and reports the largest possible allocation, the allocation the rules in section 6 give, every empty cell, and the effective size. The design uses the second allocation. It lists all nine ecoregions in a fixed order, keeps regions without candidates as empty cells, and stops on an unknown region label. It applies section 6 to the whole candidate roster and accepts only gauges meeting the completeness rules (corrected 2026-12-27 after cross-review). `simulation/design.json` must copy that allocation, name the feasibility run, and name every empty cell in the author's written acceptance. Effective size is a planning figure for equal, independent gauge variance and does not replace simulation with the real cell counts.

**Pre-set use of the results**
| Finding | Response before freezing |
|---|---|
| Every class has at least 18m candidates in distinct HUC8s (90 or 72, twice its target) | keep the design |
| A class has 9m to 18m - 1 (45 to 89, or 36 to 71) | keep, but warn that audit losses may leave it short |
| A class has fewer than 9m (45 or 36) | propose merging ecoregions or lowering that class's target, for review |
| Fewer than 216 candidates in total (twice the minimum) | propose a broader population, for review |
