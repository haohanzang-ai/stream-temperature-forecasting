# SP19323 final talk: evidence audit and change log

Date: Dec 16, 2026. Deck: `PRESENTATION/Zang_SP19323_HSS_Talk_FINAL.pptx` / `.pdf`, built by `MAKE_SLIDES_FINAL.ps1` (via `BUILD_FINAL.cmd`).

## Which files count as the source

| Item | Authoritative file | Why |
|---|---|---|
| Paper text | `FINAL_SUBMIT/main.tex` (camera-ready, uploaded Nov 14) | This is the submitted camera-ready version; v1/v2 files and older zips are superseded. |
| Analysis code | `streamtemp_pareto_analysis_v3.py` (SHA-256 a6b95c64cbcd…, matches the manifest and the paper) | The calendar-corrected rerun. v2 is the pre-review script. |
| Results | `artifacts_CALENDAR/*.csv`, `manifest.json` (generated 2026-10-11 by v3) | Raw outputs behind every number in the paper. `artifacts_SUBMIT/` holds the v2 (pre-review) outputs and is used only for the before/after slide. |
| Slide figures | `make_slide_accuracy.py`, `make_slide_pareto.py` | They now read those CSVs directly, with no numbers typed by hand. The Pareto script recomputes dominance and stops if its result disagrees with the CSV flags. |

Preserved: `MAKE_SLIDES.ps1` (previous generator, unchanged), `PRESENTATION/archive_pre_final/` (pre-final PPTX/PDF), `pareto_frontier_v3.png` (paper figure).

## Claim-to-source audit

Legend: ✔ = verified, unchanged. ✎ = verified, but the wording or precision changed. ⚠ = qualified or flagged.

| # | Claim on slides/notes | Verified value and source | Status |
|---|---|---|---|
| 1 | Ridge 0.543 °C, same rivers | micro RMSE 0.543192 for both seeds (ridge is deterministic); `micro_macro_worst_summary.csv` | ✔ |
| 2 | RF 0.624, GB 0.631, naive 0.667, seasonal 2.519 | Mean of the seed-42/43 micro RMSEs: RF 0.62412, GB 0.63093; naive 0.66668; seasonal 2.51912. Aggregation is the mean over 2 seeds of micro RMSE pooled over 12,893 targets. | ✔ |
| 3 | GRU 0.817 on a 4-station subset | (0.83861 + 0.79627)/2 = 0.81744 over 7,020 targets at stations 09380000, 14211720, 05340500, 06805500 (`manifest.json` gru_cv_stations). Not run in the held-out evaluation. | ✔, scope stated on the slide |
| 4 | Held-out: ridge 0.550, RF 0.615, naive 0.628, GB 0.640, seasonal 2.169 | Unweighted mean of the 9 fold RMSEs in `loso_results.csv`: 0.54998, 0.61524, 0.62800, 0.64037, 2.16898. 8 folds train on 7 stations; the Rio Grande fold trains on all 8 (n_train_stations = 8). | ✔, values now computed by the figure script |
| 5 | 18.5% reduction | Unrounded: (0.666677 − 0.543192)/0.666677 = 18.52%. Rounded inputs would give 18.59%, so 18.5% is supported only by the unrounded values. | ✔ |
| 6 | 16/16 ridge vs naive, RF, GB | `bootstrap_signed_summary.csv` rows Ridge–Naive 16/0/0, RF–Ridge 0/16/0, GBM–Ridge 0/16/0 | ✔ |
| 7 | Other bootstrap counts (backup) | RF–naive 10/2/4; GB–naive 9/1/6; RF–GB 4/2/10; seasonal–naive 0/16/0 (added); GRU–naive 3/5/0 of 8 | ✔ |
| 8 | Bootstrap method | Code: blocks of **10 consecutive retained rows** (`BOOTSTRAP_BLOCK_LEN`); these can span excluded days. 1,000 replicates, percentile 95% intervals, paired (same indices for both models), predictions from seed 42, bootstrap RNG seeded by fold index. Per-fold only; no multiple-comparison adjustment. | ✎ Old slide 7 said "10-day blocks" and the old backup said "seed 42". Both now say "10 consecutive scored rows" and "predictions from seed 42". |
| 9 | Pooled table (backup) | `pareto_frontier.csv` / `efficiency_results.csv`. Ridge α = 0.01 was selected by validation RMSE (0.5850911 vs 0.5850917). Peak traced memory (Python tracemalloc during timed predictions) added: naive 16.0, ridge 19.0, RF 387.5, GB 20.3, GRU 17.5 KB. | ✔ Units added to headers; memory column added |
| 10 | RF 73× latency | 54.1840/0.742535 = 72.97× | ✔ Described as time per prediction |
| 11 | RF 12,400× storage | Unrounded 11,578.24/0.930664 = 12,441×. The rounded 0.9 KB gives 12,864×, which is wrong. | ✎ Slide shows the actual sizes (11,578 KB vs 0.9 KB); notes say "about twelve thousand times" |
| 12 | GRU ~6,000× training time | 63.5277/0.0106389 = 5,971×, from one timed run, so the denominator is noisy | ✎ Slide 9 gives actual times (63.5 s vs 0.011 s); only the conclusion slide says "about 6,000×" |
| 13 | GRU 0.594 vs ridge 0.587 on matched rows | 0.593514 vs 0.586505, difference 0.0070 °C on 7,567 rows. No interval. | ✔ Worded as "no observed gain", not as equivalence or inferiority |
| 14 | Frontier = naive + ridge | Recomputed over all 10 configurations with the code's definition (≤ on both objectives, < on one). Non-dominated: naive, ridge α = 0.01, ridge α = 0.1. The two ridge settings differ by 2×10⁻⁷ °C in RMSE and 0.03 ms in latency. Seasonal persistence is dominated by naive by only 0.2 µs mean latency, which is within timing noise. | ✎ Slide 9 plots the selected configuration of each method, the other configurations as gray dots, and the frontier over all 10. The backup states that both ridge settings are non-dominated. |
| 15 | Parameter counts | ridge 9 (8 coefficients + intercept); GRU 273 (3·(8+64+16) + 9); GB 1,490 and RF 164,212 are **tree nodes** (`params_or_nodes`) | ✎ The models slide now labels "parameters" and "tree nodes" separately |
| 16 | 43 screened → 8 + Rio Grande; four below 90% | Paper §II-A. Columbia, Platte and Green were admitted case by case as the only viable candidate for their region. Willamette was "carried over… without its completeness being recomputed, an error found in a post-review audit". | ✔ Now always on slide 4, no longer optional to skip |
| 17 | Completeness % | `gap_audit.csv`: observed days / calendar days between the station's own first and last date (99.1, 83.8, 98.2, 94.9, 69.4, 57.7, 99.0, 57.4; Rio Grande 93.7) | ✔ Definition stated on the slide; record spans shown in the backup (Rio Grande covers only 2023-12 to 2025-12) |
| 18 | 79.9% usable | 42,513 / 53,199 station-days over the 8 main stations' covered spans (`gap_audit.csv` v3_valid_rows / calendar_days_in_span) | ✎ "days" changed to "station-days" |
| 19 | 68% misaligned 365-day lag | 28,145 bad rows / 41,269 v2 rows with ≥365 earlier rows = 68.2% (row-position units; `gap_audit.csv` plus the code's audit definition) | ✔ |
| 20 | (new) 7-day window 3.7%, 1-day lag 0.6% | 1,620/44,133 and 251/44,133 (`gap_audit.csv`) | Added. This shows honestly that the "yesterday" diagram is illustrative and the large effect was on the 365-day lag. |
| 21 | Seasonal baseline | `lag_365` = exactly 365 calendar days earlier, so it is one day off the calendar date after a leap day. It falls back to lag_1 when that value is missing (fallback counts logged). | ✎ Stated in the backup |
| 22 | Naive baseline | `lag_1` = the previous calendar day, which must be observed | ✔ "Same as the previous calendar day" |
| 23 | No imputation; leakage | Code drops targets with any missing input. Selection uses a temporal 85/15 split of training data. GRU scaling uses training data only. Same-river folds are chronological; the held-out evaluation leaves the test station out entirely, but training stations span all dates (transfer, not forward-in-time). | ✔ Backup and Q&A |
| 24 | 16 station-folds, 2 seeds, 9 held-out folds | `manifest.json` (2 folds, seeds 42/43); `sample_accounting.csv`; `loso_results.csv` | ✔ |
| 25 | 7,567 shared rows | Pooled test targets (station-days) scored by every model, out of 8,509 | ✎ "test days" changed to "test station-days" / "rows" |
| 26 | Before/after: seasonal 5.331 → 2.519 | `artifacts_SUBMIT` 5.33071 vs `artifacts_CALENDAR` 2.51912 | ✔ |
| 27 | Before/after: ridge exceptions | `artifacts_SUBMIT/bootstrap_ci_results.csv`: Ridge–naive not significant at 12438000 (Columbia), folds 0 and 1 | ✔ |
| 28 | Before/after: GRU 0.006 advantage | v2 pooled: GRU (hidden 16, val-selected) 0.68029 vs ridge (α 0.1, val-selected) 0.68622 = 0.0059, on different row sets | ✔ |
| 29 | Cause of the changes | v3 changed calendar features, GRU window rules and matched-row scoring **at the same time** (v3 script header). Changes cannot be credited to a single fix. | ✎ Slide 10 and notes now say so |
| 30 | "Reviewers' main criticism" was gaps | Source is the v3 script header ("Both reviewers' main criticism"). No review text was found in the folder. | ⚠ Wording kept general; confirm against the review emails if asked |
| 31 | Data retrieval, versions, hashes | 21 Sep 2026 (cache mtime and paper); dataretrieval 1.3.0, scikit-learn 1.9.0, torch 2.14.0 (`requirements_frozen.txt`); Python 3.11.1, Windows 10 (`manifest.json`) | ✔ |
| 32 | AI disclosure | Paper wording: Claude "was used to write and debug the analysis code, to check the statistical reporting, and to edit wording". The author ran every analysis and checked each reported value. | ✎ The old slide said "helped write"; it now uses the paper's wording, and a one-line disclosure is always on slide 12 |
| 33 | Motivation and literature gap | Paper intro and related work: Corona & Hogue 2025 (call for standardized evaluation metrics); Mohr et al. 2021 (RMSE alone insufficient). "Cost reported less consistently" is the paper's own statement. | ✎ "Papers almost always report accuracy only" was replaced with the paper's qualified wording plus citations |
| 34 | Session and date | Session D3, Thu Dec 17, 2026, 5:00–5:10 PM, Maryvale B (from the organizer emails read earlier in this project) | ✔ |
| 35 | "Junior" in old script | Not supported by any project file | ✎ Now "a student at Cedar Park High School" |

## Other changes

- The slide 9 title no longer says "Bigger models … gained nothing". Slide 12 no longer says "beat … on both accuracy and cost", because the GRU used less traced memory than ridge (17.5 vs 19.0 KB). It now says ridge was non-dominated on accuracy versus time per prediction.
- `Add-Picture` now throws an error if a figure is missing. `Need-Figure` also refuses a figure older than the script that draws it. The fallback to the old paper PNG was removed.
- Notes went from about 1,100 words to the final count printed in `build_check_FINAL.txt`. The optional "cut if long" sentences were removed, and the essential qualifications stay in the spoken text.
- Layout: titles are a single line at 30 pt; body text is 16–21 pt; tables are 15–18 pt with rules only and no grid; red marks the below-90% stations and teal marks ridge and the corrected values.

## Not verified / open items

- The review comments themselves were not in the folder (see #30).
- Session room and time come from earlier email reading, not re-checked today.
- Timing numbers come from one run on one desktop. The paper notes that the reviewed run differed by up to 2.4×.
- No new analyses were run, and none were needed.
