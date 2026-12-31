# Camera-ready audit — 2026-10-11

**Manuscript audited:** `CAMERA_READY_v4_overleaf.pdf`, from `STREAMTEMP_CAMERA_READY_v4.tex`. The file named in the request, "CAMERA_READY_v4_overleaf (1).pdf", was not among the uploads, so any hand edits made in Overleaf after that PDF are not covered.

**Evidence inspected:**
- `streamtemp_pareto_analysis_v3.py`
- `artifacts_CALENDAR/`: manifest.json, gap_audit.csv, micro_macro_worst_summary.csv, bootstrap_ci_results.csv, bootstrap_signed_summary.csv, loso_results.csv, pareto_frontier.csv, matched_pooled_comparison.csv, requirements_frozen.txt, run_log.txt
- `artifacts_SUBMIT/`: efficiency_results.csv, run_log.txt, requirements_frozen.txt
- `STATION_SELECTION_PREREGISTRATION.md`

**Method limit:** the code sandbox was unavailable. Every check below is a hand recomputation from the CSVs and a reading of the code. No code was executed, and no LaTeX was compiled.

## 1. Verified defects in v4 (fixed in v5)

| # | Issue | Class | Evidence |
|---|---|---|---|
| D1 | Table 3 reported the **test-best** GRU (hidden 16). Section 3.4 says the reported configuration is selected on validation data. | CRITICAL ERROR (small numeric effect, but it is test-set selection in a paper that claims leakage-safety) | pareto_frontier.csv: val_rmse is 0.5591 for h8 and 0.5605 for h16, so validation picks h8. Ridge, RF and GBM rows were already the validation picks (0.58509 vs 0.58509; 0.621 vs 0.729; 0.667 vs 0.691). |
| D2 | The paper said **three** stations fall below the 90% completeness bar. There are **four**. | CRITICAL ERROR (understated preregistration deviation) | gap_audit.csv: Willamette is 83.78% complete. SUBMIT run_log: 6,444 raw rows over 7,670 days. Largest gap is 1,210 days. See PREREGISTRATION_ADDENDUM_2026-10-11.md. |
| D3 | "GRU less accurate than ridge" and "no GRU on the frontier" were stated as firm results. | MEANINGFUL IMPROVEMENT (overstatement) | The matched difference is 0.007 °C (h8 0.5935 vs ridge 0.5865): one seed, no interval, the same size as the v2 "GRU advantage" the paper already discounts. The latency margin is 0.14 ms (0.886 vs 0.743), well inside the 2.4× between-run variation. |
| D4 | "Latencies differed by up to about a factor of two" was inaccurate. | MEANINGFUL IMPROVEMENT | The maximum ratio between runs is 2.35×: ridge α=0.01, 1.748 ms (SUBMIT) vs 0.743 ms (CALENDAR). |
| D5 | The 3.7% exclusion figure understated how many days cannot be forecast and scored. | MEANINGFUL IMPROVEMENT | gap_audit.csv: 42,513 evaluable of 53,199 calendar days = 79.9%; by station, 52% (Platte) to 98% (French Broad). |
| D6 | The retrieval date and software version were missing. This was a reviewed-draft author-check item. | MEANINGFUL IMPROVEMENT | SUBMIT run_log shows a fresh USGS pull at 2026-09-21 01:13 UTC. Cache mtimes in manifest.json are 01:13:13–01:13:20 UTC. dataretrieval==1.3.0 appears in both requirements files. |

## 2. Checked and adequate

- **Leakage.** Rolling windows are shifted by one day. Scalers and GRU target scaling are fit on training data only. Tuning uses inner temporal validation in the within-station, held-out-station and pooled designs. GRU test windows require their full history after the cutoff. Held-out-station training uses the full date range of the training stations, which the paper discloses.
- **Calendar alignment.** It is applied consistently to lags, the 7-day statistics, the 365-day lag, naive and seasonal persistence, and GRU windows (exact 14-day span check). Rows lost equal rows with misaligned windows at every station. Bootstrap blocks are in rows, not days, which is disclosed.
- **Matched samples.** Tabular models and baselines share identical test rows within each fold. The GRU-vs-naive comparison is paired by date. The pooled benchmark reports matched RMSE.
- **Bootstrap direction.** The `favors` column agrees with the CI endpoints in every row. All counts in the text match bootstrap_signed_summary.csv: 16/0/0, 10/2/4, 9/1/6, 0/16/0 ×2, 4/2/10, and GRU 3/5/0.
- **Station–fold framing.** The text says "per-fold intervals, not a single study-wide test". A multiplicity correction would not change any 16/16 result, so it is rejected.
- **Generalization.** The held-out-station design is described as cross-station transfer, not as forward-in-time forecasting.

## 3. Insufficient evidence (stated as limitations, not resolved)

- Whether the GRU is truly worse or better than ridge on the pooled benchmark. There is one seed and no interval.
- Whether the rankings survive larger grids or more seeds.
- Operational availability, meaning the share of days with all inputs present regardless of whether the target is observed. gap_audit.csv does not record this, so it would need a short new computation.

## 4. Decision matrix

| Improvement | Evidence of need | Benefit | Risk | Effort | Verdict |
|---|---|---|---|---|---|
| D1 GRU validation selection | Verified contradiction | Leakage-safety claim becomes true | None | Text and table | **DO NOW (done)** |
| D2 Willamette disclosure | Verified | Honest preregistration | None | Text and addendum | **DO NOW (done)** |
| D3 Scope GRU/frontier claims | Verified overstatement | Claims match evidence | None | Text | **DO NOW (done)** |
| D4/D5/D6 Precision fixes | Verified | Accuracy and provenance | None | Text | **DO NOW (done)** |
| Affiliation "high school student" | Symposium site instruction | Format compliance | None | One line | **DO NOW (author, by hand)** |
| Note to program chairs about changed numbers | Several reported numbers changed after review | Avoids surprises | Low | Short email | **DO IF TIME (author's decision)** |
| Pooled GRU-vs-ridge paired bootstrap | D3 | Turns "no gain" into a quantified statement | Low; needs a step-5 rerun that saves pooled predictions (~10 min) | Small | **DO IF TIME (needs approval)** |
| Repeated timing benchmark | Up to 2.4× between-run variation | Error bars on latency | Low | Small script plus ~10 min | **DO IF TIME (needs approval).** Not needed for current claims, which rely only on orderings that held in both runs. |
| Public archive (GitHub + Zenodo DOI) | "On request" is weaker than a DOI | Reproducibility | Medium (public release) | Medium | **DO IF TIME (needs approval)** |
| Operational availability metric | Section 3 | Small | Low | Small script | **DEFER** |
| More seeds or configs | Reduced scope | Moderate | Changes numbers | Rerun | **DEFER** |
| GRU on all 8 stations plus held-out-station | Reviewer 2 | Moderate | Large rerun; changes the design | Hours | **DEFER** |
| Feature ablation / interpretability | None | Low at this horizon | — | — | **DEFER** |
| Multi-horizon, environmental covariates | Reviewer 1 | High (new paper) | — | Large | **DEFER** |
| Prediction intervals / calibration | None | Moderate | — | Medium | **DEFER** |
| Robustness to missing data (robustness_testing.py) | Limitation | Moderate | — | Medium | **DEFER** |
| Real-device (Raspberry Pi) benchmarking | Limitation | High for the efficiency claim | Needs hardware | Large | **DEFER** |
| Multiplicity correction | — | None (16/16 unchanged) | — | — | **REJECT** |

## 5. Evidence ledger (claims changed in v5)

| Claim in v5 | Value | Source |
|---|---|---|
| Validation-selected GRU | h8, matched RMSE 0.5935 → 0.594 | pareto_frontier.csv rows 10–11 (val_rmse 0.5591 vs 0.5605) |
| GRU latency mean/med/p95 | 0.886 / 0.841 / 1.17 ms | pareto_frontier.csv row 10 |
| GRU size / params / mem / train | 4.4 KB / 273 / 17 KB / 63.53 s | pareto_frontier.csv row 10 |
| GRU vs ridge (matched) | 0.007 °C (0.59351 − 0.58651) | matched_pooled_comparison.csv |
| GRU vs ridge latency | 0.14 ms (0.886 − 0.743) | pareto_frontier.csv |
| Training ratio | ≈6,000× (63.53 / 0.01064 = 5,971) | pareto_frontier.csv |
| Trees at least 2.4× slower than ridge | GBM d3 1.831 / 0.743 = 2.46; all others larger | pareto_frontier.csv |
| Between-run latency variation | up to 2.4× (1.748 / 0.743 = 2.35) | artifacts_SUBMIT/efficiency_results.csv vs artifacts_CALENDAR/pareto_frontier.csv |
| Same family order in both runs | ridge < GRU < GBM < RF (fastest per family: 1.12/1.85/2.51/79.1 and 0.709/0.886/1.83/49.4 ms) | same two files |
| Four stations below 90% | 69.4, 57.7, 57.4, 83.8% | gap_audit.csv |
| Willamette 84%, 1,210-day gap | 6,426 / 7,670; max_gap_days 1210 | gap_audit.csv; SUBMIT run_log line 17 |
| Calendar days / observed / evaluable | 53,199 / 44,189 (83.1%) / 42,513 (79.9%) | gap_audit.csv (sums over the 8 main stations) |
| Evaluable range by station | 52.2% Platte (3,522/6,749) to 98.1% French Broad (4,406/4,492) | gap_audit.csv |
| Retrieval date and version | 2026-09-21 UTC; dataretrieval 1.3.0 | SUBMIT run_log; manifest cache mtimes; requirements_frozen.txt |

All other numbers are unchanged from v4. They were re-verified against the same CSVs.

## 6. Reproducibility package (if approved for release)

**Minimal contents:**
- `streamtemp_pareto_analysis_v3.py` and `make_pareto.py`
- `artifacts_CALENDAR/`, in full
- The 9 `data_cache` files, exported to CSV (pickle is unsafe for others to load). Keep the SHA-256 hashes of the originals.
- `requirements_frozen.txt`, the preregistration, this addendum, and a README with the two run commands

**Sensitive-information check:** `artifacts_CALENDAR` contains no username or local paths (searched for "lingw" and "Users\": 0 hits). `artifacts_SUBMIT/run_log.txt` was not checked for paths and should be checked before any release.

## 7. Recommendation

**READY WITH MINOR CHANGES.** Compile v5, confirm it is 5 pages, re-apply any hand edits made in Overleaf, and add the high-school-student affiliation note. Stop adding experiments for this camera-ready.
