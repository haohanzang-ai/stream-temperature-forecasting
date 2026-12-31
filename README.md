# Accuracy–Efficiency Trade-offs in Day-Ahead Stream Temperature Forecasting

Code, results, and paper source for Haohan Zang's IEEE BigData 2026 High School Symposium paper (SP19323).

## Question

For day-ahead stream-temperature forecasting, how much accuracy do complex models actually buy over simple ones, and at what computational cost?

## Approach

- USGS stream-temperature data across multiple gaging stations
- Pre-registered station selection and a leakage-safe evaluation protocol
- Models compared: naive persistence, seasonal persistence, ridge regression, random forest, gradient boosting, and a GRU
- Two evaluations: same rivers in later years (16 station-folds) and unseen held-out rivers (9 folds)
- Accuracy measured as RMSE in °C; efficiency measured as mean single-prediction latency

## Headline result

Ridge regression was the most accurate model in both evaluations:

| Evaluation | Ridge RMSE | Naive persistence RMSE |
|---|---:|---:|
| Same rivers, later years | **0.543 °C** | 0.667 °C |
| Unseen rivers | **0.550 °C** | 0.628 °C |

Ridge also sat on the accuracy–efficiency Pareto frontier: on 7,567 shared test station-days it reached 0.587 °C RMSE at 0.74 ms per prediction, faster and more accurate than the GRU (0.594 °C, 0.89 ms) and far faster than random forest (0.629 °C, 54 ms). Naive persistence — predicting tomorrow equals today — remained the cheapest baseline and the reference every learned model had to beat.

## Repository layout

- `code/streamtemp_pareto_analysis_v2.py` — pre-review analysis (superseded; see below)
- `code/streamtemp_pareto_analysis_v3.py` — final calendar-corrected analysis behind the camera-ready paper: lags are built on a complete daily calendar so "lag 1" always means yesterday, with a gap audit and matched pooled comparison
- `code/fill_results.py` — injects result values into the paper source so no number is typed by hand
- `code/make_pareto.py`, `code/make_slide_accuracy_v2.py`, `code/make_slide_pareto_v2.py` — figure generation
- `code/signed_bootstrap_summary.py` — signed bootstrap win/loss summary
- `results/artifacts_CALENDAR/` — final v3 outputs behind every headline number above (generated 2026-10-11; ridge micro RMSE 0.543192, LOSO mean 0.54998, matched Pareto 0.586505 on 7,567 station-days)
- `results/` (top level) — earlier v2 pre-review outputs (`artifacts_SUBMIT`, 2026-09-20), kept for the before/after comparison; their ridge values (0.588 / 0.640 / 0.686) are not the paper numbers
- `docs/` — station-selection preregistration, addendum, camera-ready and evidence audits
- `checksums/` — SHA-256 of the frozen Phase I data cache (data itself not published)
- `phase2/` — Phase II follow-up, **in progress**: E3a complete (Dec 22, 2026), E3b feasibility active with draft protocol amendments; see `phase2/README.md`
- `paper/` — LaTeX source of the paper

## Reproducing

```bash
pip install -r requirements.txt
SUBMIT_MODE=1 python code/streamtemp_pareto_analysis_v2.py
```

`SUBMIT_MODE=1` is the reduced, disclosed scope behind the paper (2 seeds, 2 rolling folds, 2 configurations per family; outputs in `artifacts_SUBMIT/`). Running without it executes the full design (5 seeds, 4 folds, 6 configurations), which takes hours. `FAST_TEST_MODE=1` is a quick smoke test with throwaway numbers.

Note: `dataretrieval` is capped at 1.4.0 in `requirements.txt` because 1.5.0 removed the `dataretrieval.nwis` module the scripts import. USGS data are fetched live, so a rerun can differ from `results/` if USGS revises or retires a station series.

The v3 script expects the per-station data cache (`data_cache/`) written by the v2 run; see the header of `code/streamtemp_pareto_analysis_v3.py` for scope, seeds, and output folders.

## Data

U.S. Geological Survey (USGS) National Water Information System stream-temperature records, retrieved with the USGS `dataretrieval` Python package. Raw data are not redistributed here; the scripts fetch and cache them.

## Citation

Zang, H. (2026). Accuracy–Efficiency Trade-offs in Day-Ahead Stream Temperature Forecasting. IEEE BigData 2026 High School Symposium (SP19323).
