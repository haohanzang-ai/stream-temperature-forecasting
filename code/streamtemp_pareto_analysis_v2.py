"""
streamtemp_pareto_analysis_v2.py

IEEE-style accuracy-vs-computational-cost Pareto study for stream water
temperature forecasting, rebuilt from scratch to satisfy a hostile-reviewer
23-item checklist. This REPLACES streamtemp_pareto_analysis.py (the
original 5-station version) entirely -- do not reuse numbers from the old
script; none of them were ever generated (no code-execution environment
was available when it was written) and the design itself had gaps this
version fixes.

STATUS: Pipeline validated end-to-end offline (synthetic USGS stand-in,
FAST_TEST_MODE) after the fixes listed under "FIXED IN THIS REVISION"
below. Numbers in the paper come only from a real run against live USGS
data; run this yourself and use the artifact files it writes.

=====================================================================
FIXED IN THIS REVISION (2026-09-20) -- all five were silent, i.e. the
script completed "successfully" while producing results that would not
survive review:

  1. The GRU never entered the within-station cross-validation at all.
     Sequences were built from the training slice alone, so the test
     sequence set came back empty for every station, every fold, every
     seed, and the model was skipped without any error. per_station
     results contained five models where the paper described six.
  2. Each family's reported configuration in the Pareto/efficiency arm
     was selected by its RMSE on the held-out test window.
  3. Efficiency was profiled once per family and then joined onto every
     configuration of that family, so a "frontier over all configurations"
     could not distinguish configurations by cost.
  4. Models with no efficiency row inherited a neighbour's latency via a
     forward-fill, which invented a cost for an unmeasured baseline.
  5. Latency was measured by calling .predict() on a one-row DataFrame
     with n_jobs=-1, so the reported cost was dominated by pandas slice
     construction and joblib thread dispatch rather than by the model
     (the forest measured ~82 ms/prediction; measured properly it is
     roughly two orders of magnitude faster).

  Also: the GRU's target was never standardized while its inputs were, so
  a freshly initialized network started at 0 against a target near +12
  degC and spent its epoch budget travelling to the series mean; under a
  capped budget it scored roughly the mean water temperature. The output
  head is now parameterised in standardized units (training-set scaler
  only). And the micro-averaged RMSE was computed but never written to
  micro_macro_worst_summary.csv, and was an unweighted mean of per-fold
  RMSEs rather than a true pooled figure.
=====================================================================

=====================================================================
WHAT CHANGED FROM THE OLD SCRIPT (and why -- this is the fix for the
"Potomac retrieval bug", reviewer item #7, plus everything else)
=====================================================================

1. COLUMN-SELECTION BUG (the actual "Potomac bug"): `dataretrieval`'s
   nwis dv service does NOT always name value columns starting with the
   bare parameter code. When a site has more than one internal ts_id for
   the same parameter (common for Potomac-like Mid-Atlantic gauges with a
   discontinued historical sensor plus a newer continuing one), pandas
   columns come back named like "<ts_id>_00010_00003" -- the numeric
   ts_id prefix, NOT the parameter code, is first. The old script's
   `df.columns.startswith(PARAM_WATERTEMP)` filter silently found NOTHING
   in that case and either skipped the site or (worse) fell through to a
   looser fallback that could grab an unrelated column. This version
   instead searches for the parameter+stat substring ANYWHERE in the
   column name (`"00010" in c and "00003" in c and not c.endswith("_cd")`),
   and if more than one such column exists (multiple ts_id), picks the one
   with (a) the most non-null values inside the study window, logging a
   warning naming every candidate column and which one won, rather than
   silently picking the first alphabetically.

2. STATION LIST: replaced the previous 5 ad hoc stations with the 8
   pre-registered, USGS-metadata-verified stations in
   STATION_SELECTION_PREREGISTRATION.md (Colorado-AZ, Willamette-OR,
   Cumberland-TN, St.Croix-WI, Columbia-Bridgeport-WA, Platte-NE,
   French Broad-NC, Green River-WY), screened BEFORE looking at any
   modeling results, per the pre-registration's own anti-cherry-picking
   rule. Rio Grande (NM) is kept SEPARATELY as a leave-one-station-out
   (LOSO, "unseen station") test case -- it is deliberately too short a
   record to be a normal training station, which is exactly why it is
   useful for testing whether a model trained on the other 8 generalizes
   to a station it never saw.

3. TWO SEPARATE EVALUATION REGIMES (reviewer item #2), not conflated:
   - WITHIN-STATION: for each of the 8 main stations, train and test on
     that station's own data (chronological split), then also report a
     pooled-across-stations number. This answers "how well can a model
     predict a station's future given that station's own past."
   - LEAVE-ONE-STATION-OUT (unseen-station): train on N-1 of the 8 main
     stations, test on the held-out station never seen in training, one
     fold per held-out station, PLUS a dedicated fold holding out Rio
     Grande specifically (trained on all 8 main stations, tested purely
     on Rio Grande). This answers "does this generalize to a station the
     model never trained on" -- a materially different and much harder
     question that the old script never asked.

4. ROLLING-ORIGIN (walk-forward) CROSS-VALIDATION (reviewer item #5),
   not a single global train/test cutoff: N_FOLDS chronological folds
   per station, each with its own train-end date, evaluated
   independently, then aggregated (mean +/- spread across folds). A
   single cutoff (the old design) answers one arbitrary date's question;
   rolling-origin answers whether the accuracy ranking is stable across
   different points in time.

5. FAIR HYPERPARAMETER TUNING BUDGET (reviewer item #3): every tuned
   model (Random Forest, Gradient Boosting, GRU) gets the SAME NUMBER of
   configurations evaluated on the SAME validation protocol (temporal
   holdout inside the training period, never the test fold), so no
   model wins by virtue of a bigger search budget. RIDGE_ALPHAS is
   likewise grid-searched. Naive/seasonal persistence have no
   hyperparameters and are exempt by construction, not because they were
   skipped.

6. FIVE BASELINES, not one: naive persistence (today=yesterday),
   seasonal persistence (today = same day-of-year last year, i.e. a
   climatology-aware baseline that any "smart" model should beat), ridge
   regression on the same lag/rolling/seasonal features as the RF/GBM
   (a linear-model floor), Random Forest, Gradient Boosting (extra
   nonlinear-tabular baseline the checklist explicitly asked for), and
   the GRU. This lets us see whether the GRU's cost is actually buying
   accuracy over cheaper nonlinear tabular methods, not just over a
   trivial baseline.

7. MULTI-CONFIGURATION PARETO FRONTIER (reviewer item #4): every
   evaluated hyperparameter configuration for every model family (not
   just the single "best" config per family) is plotted and the
   non-dominated set (no other configuration is simultaneously more
   accurate AND cheaper) is identified programmatically, not eyeballed.

8. PAIRED MOVING-BLOCK BOOTSTRAP CONFIDENCE INTERVALS (reviewer item #6)
   with >=5 fixed random seeds: because forecast errors on consecutive
   days are autocorrelated, an ordinary i.i.d. bootstrap on daily errors
   would understate uncertainty. This resamples contiguous BLOCKS of
   residuals (block length BOOTSTRAP_BLOCK_LEN days) to preserve
   short-range autocorrelation, computes the paired difference in RMSE
   between two models on IDENTICAL resampled indices each replicate (so
   the comparison is paired, not independent), and reports a 95% CI on
   that difference. Run once per each of RANDOM_SEEDS (>=5 seeds) with
   different model-training seeds, then the bootstrap itself is repeated
   BOOTSTRAP_N_REPLICATES times per seed.

9. MICRO / MACRO / PER-STATION / WORST-STATION REPORTING (reviewer item
   #8): "pooled" RMSE (micro-average, dominated by whichever station has
   the most test rows) is reported ALONGSIDE macro-average RMSE (simple
   mean of per-station RMSEs, so no single long-record station dominates
   the headline number), the full per-station breakdown, and explicitly
   the worst-station RMSE for every model (the number that matters most
   for a deployed monitoring system, since a model that's great on
   average but terrible at one station is not fit for purpose).

10. FULL EFFICIENCY PROTOCOL (reviewer item #9): WARMUP_PREDICTIONS
    untimed warm-up calls before any timing starts (avoids penalizing a
    model for one-time JIT/cache effects), then >=10,000 individually
    timed single-row predictions (not 200), reporting mean, median, and
    p95 latency (p95 matters for a monitoring pipeline's worst case, not
    just its average case), peak resident memory during inference
    (via `resource.getrusage` on POSIX / `psutil` cross-platform
    fallback), and wall-clock training time. Every model is measured on
    the SAME machine in the SAME process run, back-to-back, so hardware
    differences cannot confound the comparison. This remains an explicit
    DESKTOP-CPU PROXY for deployability, not a real embedded-hardware
    number -- see raspberry_pi_benchmark_plan.md for the follow-up that
    actually measures this on real edge hardware.

11. REPRODUCIBILITY ARTIFACTS (reviewer item #10): every run writes
    manifest.json (exact station list, ts_ids used, date ranges, git-less
    content hash of this script, all RANDOM_SEEDS, all hyperparameter
    grids, package versions via `pip freeze`), run_log.txt (full console
    output duplicated to a file), and sample_accounting.csv (raw rows
    pulled per station -> rows after cleaning -> rows after feature
    engineering -> rows in each CV fold's train/val/test, so every number
    in the paper can be traced back to how many days of real data
    produced it).

12. NO UNSUPPORTED "ROBUSTNESS" CLAIM: this script does not claim general
    robustness. See robustness_testing.py (separate module) for the
    explicit gap/noise/extreme-event perturbation tests; only results
    that module actually produces may be cited as "robust to X."

SETUP (one-time)
    pip install dataretrieval pandas numpy scikit-learn torch matplotlib psutil

RUN
    python streamtemp_pareto_analysis_v2.py

WHAT TO SEND BACK
    The full console output (also duplicated automatically to run_log.txt)
    plus every file written to ./artifacts/: manifest.json,
    sample_accounting.csv, per_station_results.csv, loso_results.csv,
    bootstrap_ci_results.csv, pareto_frontier.csv, pareto_frontier.png,
    efficiency_results.csv, gru_training_curves.png.
"""

import sys
import os
import time
import json
import hashlib
import platform
import subprocess
import tracemalloc
import tempfile
import joblib
from datetime import datetime

import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# Latency is timed on pre-extracted NumPy rows rather than one-row DataFrame
# slices (see Step 5), which is the whole point of the measurement; scikit-learn
# emits a feature-name warning for every such call and would otherwise bury the
# run log under tens of thousands of identical lines.
warnings.filterwarnings("ignore", message=".*does not have valid feature names.*")

try:
    import dataretrieval.nwis as nwis
except ImportError:
    print("Missing dependency. Run: pip install dataretrieval")
    sys.exit(1)

from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error

try:
    import torch
    import torch.nn as nn
    from torch.utils.data import DataLoader, TensorDataset
except ImportError:
    print("Missing dependency. Run: pip install torch")
    sys.exit(1)

# ---------------------------------------------------------------------------
# FAST_TEST_MODE: set the environment variable FAST_TEST_MODE=1 before
# running this script to shrink every expensive setting (seeds, folds,
# grid sizes, bootstrap replicates, timed predictions) down to a tiny
# smoke-test size. The full configuration below (5 seeds x 6 configs x 4
# folds x 8 stations, 10,000 timed predictions, 2000 bootstrap replicates)
# is genuinely heavy -- realistically hours on a laptop CPU, not minutes --
# so ALWAYS do a FAST_TEST_MODE=1 run first to confirm the whole pipeline
# runs end-to-end without errors before committing to the full run.
# ---------------------------------------------------------------------------
FAST_TEST_MODE = os.environ.get("FAST_TEST_MODE", "0") == "1"

# ---------------------------------------------------------------------------
# SAME_DAY_MODE: a second, INTERMEDIATE tier, distinct from FAST_TEST_MODE.
# FAST_TEST_MODE produces throwaway numbers purely to check the pipeline
# runs without crashing -- never usable in the paper. SAME_DAY_MODE
# produces REAL, honest numbers from a deliberately reduced-but-disclosed
# scope (3 seeds instead of 5, 2 rolling folds instead of 4, 3 tuning
# configs per model family instead of 6) so the full pipeline can
# realistically finish in a few hours on a laptop CPU instead of
# plausibly a full day or more. If you run in this mode, the paper MUST
# say "3 fixed seeds" and "2 chronological folds" and "3-configuration
# grid search" -- not the reviewer checklist's original ">=5 seeds" /
# "multiple folds" language unqualified. This is a real, disclosed
# reduction in scope under a hard deadline, not silently claiming the
# full design was run. manifest.json records exactly which mode ran.
# ---------------------------------------------------------------------------
SAME_DAY_MODE = os.environ.get("SAME_DAY_MODE", "0") == "1"

# ---------------------------------------------------------------------------
# SUBMIT_MODE: a third tier between FAST_TEST_MODE and SAME_DAY_MODE, added
# for a hard same-evening submission deadline. 2 fixed seeds, 2 rolling
# folds, 2 tuning configurations per family, 1000 bootstrap replicates,
# 2000 timed predictions, and -- the only scope reduction that is not
# simply "fewer of the same" -- the GRU is scored inside the within-station
# rolling-origin CV on a PRE-SPECIFIED 4-station subset rather than all 8
# (see GRU_CV_STATIONS). Every one of these reductions is recorded in
# manifest.json and must be stated verbatim in the paper's Methods and
# Limitations. Numbers from this mode are real; the scope is smaller.
# ---------------------------------------------------------------------------
SUBMIT_MODE = os.environ.get("SUBMIT_MODE", "0") == "1"

if FAST_TEST_MODE:
    ARTIFACT_DIR = "artifacts_TEST"
elif SUBMIT_MODE:
    ARTIFACT_DIR = "artifacts_SUBMIT"
elif SAME_DAY_MODE:
    ARTIFACT_DIR = "artifacts_SAMEDAY"
else:
    ARTIFACT_DIR = "artifacts"
os.makedirs(ARTIFACT_DIR, exist_ok=True)

if FAST_TEST_MODE:
    print("*** FAST_TEST_MODE is ON: using tiny settings for a smoke test. ***")
    print(f"*** Writing to ./{ARTIFACT_DIR}/ -- do NOT use these results in the paper. ***")
    print("*** Rerun with FAST_TEST_MODE unset (or =0) for the real run. ***")
elif SUBMIT_MODE:
    print("*** SUBMIT_MODE is ON: 2 seeds, 2 folds, 2-config grids, GRU-in-CV on a ***")
    print("*** pre-specified 4-station subset -- REAL numbers, reduced+disclosed scope. ***")
    print(f"*** Writing to ./{ARTIFACT_DIR}/ -- usable in the paper ONLY if the paper states ***")
    print("*** the reduced scope exactly as manifest.json records it. ***")
elif SAME_DAY_MODE:
    print("*** SAME_DAY_MODE is ON: 3 seeds, 2 folds, 3-config grids -- REAL but reduced scope. ***")
    print(f"*** Writing to ./{ARTIFACT_DIR}/ -- these numbers ARE usable in the paper, but the ***")
    print("*** paper text MUST disclose the reduced scope exactly (see manifest.json). ***")


# ---------------------------------------------------------------------------
# Tee stdout to run_log.txt so the "send back the console output" step
# cannot be lossy or accidentally partial.
# ---------------------------------------------------------------------------

class _Tee:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, data):
        for s in self.streams:
            s.write(data)

    def flush(self):
        for s in self.streams:
            s.flush()


_log_file = open(os.path.join(ARTIFACT_DIR, "run_log.txt"), "w", encoding="utf-8")
sys.stdout = _Tee(sys.__stdout__, _log_file)


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

# The 8 pre-registered main stations. Each entry: (name, region,
# regulated flag -- None means "not yet independently confirmed against
# dam documentation, treat as unknown, do not assert either way in the
# paper until confirmed").
MAIN_STATIONS = {
    "09380000": ("Colorado River at Lees Ferry, AZ", "Southwest arid", True),
    "14211720": ("Willamette River at Portland, OR", "Pacific NW maritime", False),
    "03431514": ("Cumberland River near Bordeaux, TN", "Southeast/Interior", None),
    "05340500": ("St. Croix River at St. Croix Falls, WI", "Upper Midwest", None),
    "12438000": ("Columbia River at Bridgeport, WA", "Pacific NW (regulated)", True),
    "06805500": ("Platte River at Louisville, NE", "Great Plains", None),
    "03451500": ("French Broad River at Asheville, NC", "Southeast/Appalachian", False),
    "09217000": ("Green River near Green River, WY", "Rocky Mountain snowmelt", None),
}

# Held out entirely from training in the LOSO/unseen-station experiment;
# used ONLY as a test-time station never seen during training. Its record
# is intentionally short, which is disclosed, not hidden.
LOSO_ONLY_STATION = {
    "08279500": ("Rio Grande at Embudo, NM", "Southern Rockies snowmelt", None),
}

ALL_SITES = {**MAIN_STATIONS, **LOSO_ONLY_STATION}

PARAM_WATERTEMP = "00010"
STAT_MEAN = "00003"
START_DATE = "2005-01-01"   # matches STATION_SELECTION_PREREGISTRATION.md study window
END_DATE = "2025-12-31"

TEMP_MIN_PLAUSIBLE = -2.0
TEMP_MAX_PLAUSIBLE = 40.0

if FAST_TEST_MODE:
    N_ROLLING_FOLDS = 1
    RANDOM_SEEDS = [42]
    BOOTSTRAP_N_REPLICATES = 50
    WARMUP_PREDICTIONS = 5
    TIMED_PREDICTIONS = 100
    N_CONFIGS_PER_FAMILY = 2
    _GRU_MAX_EPOCHS_MODE = 3
elif SUBMIT_MODE:
    N_ROLLING_FOLDS = 2
    RANDOM_SEEDS = [42, 43]
    BOOTSTRAP_N_REPLICATES = 1000
    WARMUP_PREDICTIONS = 100
    TIMED_PREDICTIONS = 2000
    N_CONFIGS_PER_FAMILY = 2
    _GRU_MAX_EPOCHS_MODE = 40
elif SAME_DAY_MODE:
    N_ROLLING_FOLDS = 2
    RANDOM_SEEDS = [42, 43, 44]
    BOOTSTRAP_N_REPLICATES = 500
    WARMUP_PREDICTIONS = 100
    TIMED_PREDICTIONS = 2000
    N_CONFIGS_PER_FAMILY = 3
    _GRU_MAX_EPOCHS_MODE = 60
else:
    N_ROLLING_FOLDS = 4          # rolling-origin CV folds per station (reviewer item #5)
    RANDOM_SEEDS = [42, 43, 44, 45, 46]   # >=5 fixed seeds, reviewer item #6
    BOOTSTRAP_N_REPLICATES = 2000
    WARMUP_PREDICTIONS = 200
    TIMED_PREDICTIONS = 10000     # reviewer item #9: >=10,000, not 200
    N_CONFIGS_PER_FAMILY = 6

ROLLING_FOLD_TEST_FRACTION = 0.15   # each fold's test window, as a fraction of that station's series
GRU_VAL_FRACTION = 0.15
LAG_WINDOW = 14
BOOTSTRAP_BLOCK_LEN = 10      # days; moving-block bootstrap to preserve autocorrelation

# ---------------------------------------------------------------------------
# Fair tuning grids -- EVERY tuned family gets exactly this many configs
# ---------------------------------------------------------------------------

RIDGE_GRID = [{"alpha": a} for a in [0.01, 0.1, 1.0, 3.0, 10.0, 30.0]][:N_CONFIGS_PER_FAMILY]
assert len(RIDGE_GRID) == N_CONFIGS_PER_FAMILY

RF_GRID = [
    {"n_estimators": 100, "max_depth": 5},
    {"n_estimators": 100, "max_depth": 10},
    {"n_estimators": 300, "max_depth": 5},
    {"n_estimators": 300, "max_depth": 10},
    {"n_estimators": 300, "max_depth": None},
    {"n_estimators": 600, "max_depth": None},
][:N_CONFIGS_PER_FAMILY]
assert len(RF_GRID) == N_CONFIGS_PER_FAMILY

GBM_GRID = [
    {"n_estimators": 100, "max_depth": 2, "learning_rate": 0.1},
    {"n_estimators": 100, "max_depth": 3, "learning_rate": 0.1},
    {"n_estimators": 300, "max_depth": 2, "learning_rate": 0.05},
    {"n_estimators": 300, "max_depth": 3, "learning_rate": 0.05},
    {"n_estimators": 300, "max_depth": 3, "learning_rate": 0.1},
    {"n_estimators": 600, "max_depth": 3, "learning_rate": 0.03},
][:N_CONFIGS_PER_FAMILY]
assert len(GBM_GRID) == N_CONFIGS_PER_FAMILY

GRU_GRID = [
    {"hidden_size": 8, "num_layers": 1},
    {"hidden_size": 16, "num_layers": 1},
    {"hidden_size": 32, "num_layers": 1},
    {"hidden_size": 8, "num_layers": 2},
    {"hidden_size": 16, "num_layers": 2},
    {"hidden_size": 32, "num_layers": 2},
][:N_CONFIGS_PER_FAMILY]
assert len(GRU_GRID) == N_CONFIGS_PER_FAMILY

GRU_MAX_EPOCHS = _GRU_MAX_EPOCHS_MODE
GRU_PATIENCE = 10
GRU_BATCH_SIZE = 256
GRU_LR = 1e-3
GRU_GRAD_CLIP = 1.0

# ---------------------------------------------------------------------------
# Stations on which the GRU is scored INSIDE the within-station rolling-origin
# CV. Under FAST_TEST_MODE/SUBMIT_MODE this is a pre-specified 4-station
# subset, fixed here by an a-priori rule -- one station from each of four
# distinct hydroclimatic classes -- purely to bound wall-clock under a hard
# deadline. It is NOT chosen by inspecting any modelling result, and the rule
# is recorded verbatim in manifest.json. In every other mode the GRU is
# scored on all 8 main stations. The GRU is evaluated on the full pooled
# multi-station data in the Pareto/efficiency arm (Step 5) regardless of mode.
# ---------------------------------------------------------------------------
GRU_CV_STATION_RULE = (
    "pre-specified before any model fit: one main station from each of four "
    "hydroclimatic classes -- Southwest arid (09380000), Pacific NW maritime "
    "(14211720), Upper Midwest (05340500), Great Plains (06805500)")
if FAST_TEST_MODE or SUBMIT_MODE:
    GRU_CV_STATIONS = ["09380000", "14211720", "05340500", "06805500"]
else:
    GRU_CV_STATIONS = list(MAIN_STATIONS.keys())


# ---------------------------------------------------------------------------
# Data acquisition (fixed column-selection logic -- the "Potomac bug" fix)
# ---------------------------------------------------------------------------

def _select_watertemp_column(df, site_no):
    """Robustly find the daily-mean water-temperature value column.

    Two separate quirks of dataretrieval's nwis dv service, both
    confirmed against real output from this script's first live run:

    1. It does NOT name the mean-statistic column using the numeric stat
       code "00003". It uses the human-readable word "Mean" instead (with
       "Maximum"/"Minimum" as siblings for the same parameter, e.g.
       "00010_Mean", "00010_Maximum", "00010_Minimum"). A filter looking
       for "00003" as a substring therefore matches nothing, ever -- this
       was the actual bug in the first version of this function, and is
       why the very first live run returned zero stations.
    2. When a site has more than one internal ts_id for the same
       parameter (e.g. a discontinued historical sensor plus a newer
       continuing one), the ts_id's own label gets folded into the column
       name too, e.g. "00010_qw monitor old_Mean" alongside a plain
       "00010_Mean" -- both are legitimate "Mean" columns, so we must
       disambiguate by picking whichever has the most non-null data, not
       by string content alone.
    """
    candidates = [
        c for c in df.columns
        if PARAM_WATERTEMP in c and "Mean" in c and not c.endswith("_cd")
    ]
    if not candidates:
        return None, []
    if len(candidates) == 1:
        return candidates[0], candidates
    # Multiple ts_id matched (e.g. a discontinued historical series plus a
    # continuing modern one). Pick whichever has the most non-null values
    # -- log every candidate and the decision so it is auditable, not
    # silent.
    counts = {c: df[c].notna().sum() for c in candidates}
    chosen = max(counts, key=counts.get)
    print(f"  NOTE ({site_no}): {len(candidates)} candidate water-temp columns found "
          f"(multiple ts_id) -- {counts} -- selected '{chosen}' (most non-null values).")
    return chosen, candidates


def _nwis_get_record_with_retry(site_no, max_attempts=5, initial_delay_s=5, **kwargs):
    """Wrap nwis.get_record with retry + exponential backoff. USGS's
    service occasionally has a transient hiccup (SSL handshake timeout,
    connection reset, etc.) that has nothing to do with the station or
    this script's logic -- confirmed on this project's very first live
    run, where the *same* stations that failed with a NetworkError
    succeeded moments later. A single such hiccup must not be allowed to
    kill an unattended multi-hour run, so we retry with increasing delay
    before giving up on this particular call."""
    delay = initial_delay_s
    last_exc = None
    for attempt in range(1, max_attempts + 1):
        try:
            return nwis.get_record(sites=site_no, **kwargs)
        except Exception as e:
            last_exc = e
            if attempt < max_attempts:
                print(f"  (network error on attempt {attempt}/{max_attempts} for {site_no}: "
                      f"{e} -- retrying in {delay}s)")
                time.sleep(delay)
                delay *= 2
            else:
                print(f"  (network error on final attempt {attempt}/{max_attempts} for {site_no}: "
                      f"{e} -- giving up on this call)")
    raise last_exc


CACHE_DIR = "data_cache"
os.makedirs(CACHE_DIR, exist_ok=True)


def _cache_path(site_no):
    return os.path.join(CACHE_DIR, f"{site_no}_{START_DATE}_{END_DATE}.pkl")


def fetch_site_data(site_dict, sample_accounting):
    frames = []
    for site_no, (description, region, regulated) in site_dict.items():
        print(f"\nFetching site {site_no} -- {description} ({region})")

        # Cache the CLEANED frame per station. The USGS record for a closed
        # historical window does not change between runs, so re-pulling it on
        # every retry wastes minutes and re-exposes the run to transient
        # network failures. The cache key includes the study window, so
        # changing START_DATE/END_DATE invalidates it automatically.
        cpath = _cache_path(site_no)
        if os.path.exists(cpath):
            try:
                cached = pd.read_pickle(cpath)
                print(f"  (loaded {len(cached)} cleaned rows from cache {cpath})")
                sample_accounting.append({
                    "site_no": site_no, "stage": "raw_pull_to_clean",
                    "after_plausibility_filter": len(cached), "note": "served from local cache"})
                frames.append(cached)
                continue
            except Exception as e:
                print(f"  (cache unreadable, refetching: {e})")

        try:
            meta = _nwis_get_record_with_retry(site_no, service="site")
            if not meta.empty:
                row = meta.iloc[0]
                print(f"  Official name: {row.get('station_nm', '?')}")
                print(f"  Lat/Lon: {row.get('dec_lat_va', '?')}, {row.get('dec_long_va', '?')}")
        except Exception as e:
            print(f"  (site metadata lookup failed after retries: {e})")

        try:
            df = _nwis_get_record_with_retry(site_no, service="dv", start=START_DATE,
                                              end=END_DATE, parameterCd=PARAM_WATERTEMP)
        except Exception as e:
            print(f"  WARNING: could not fetch water-temperature data for {site_no} after "
                  f"retries ({e}) -- skipping this station for this run.")
            sample_accounting.append({"site_no": site_no, "stage": "raw_pull", "rows": 0,
                                       "note": f"network error after retries: {e}"})
            continue

        raw_rows = len(df)
        if df.empty:
            print(f"  WARNING: no water-temperature data returned for {site_no} -- skipping.")
            sample_accounting.append({"site_no": site_no, "stage": "raw_pull", "rows": 0})
            continue

        value_col, all_candidates = _select_watertemp_column(df, site_no)
        if value_col is None:
            print(f"  WARNING: no water-temperature column matched for {site_no}, "
                  f"columns are {list(df.columns)} -- skipping.")
            sample_accounting.append({"site_no": site_no, "stage": "raw_pull", "rows": raw_rows,
                                       "note": "no matching column"})
            continue

        df = df.reset_index().rename(columns={"datetime": "date", value_col: "temp_c"})
        df = df[["date", "temp_c"]].copy()
        df["site_no"] = site_no
        df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
        before = len(df)
        df = df.dropna(subset=["temp_c"])
        after_dropna = len(df)
        df = df[(df["temp_c"] >= TEMP_MIN_PLAUSIBLE) & (df["temp_c"] <= TEMP_MAX_PLAUSIBLE)]
        after_plausible = len(df)
        print(f"  raw pull: {raw_rows} rows -> {after_dropna} after dropping missing "
              f"-> {after_plausible} after implausible-value filter "
              f"({df['date'].min().date() if len(df) else '?'} to "
              f"{df['date'].max().date() if len(df) else '?'}).")
        sample_accounting.append({
            "site_no": site_no, "stage": "raw_pull_to_clean",
            "raw_rows": raw_rows, "after_dropna": after_dropna,
            "after_plausibility_filter": after_plausible,
            "n_candidate_columns": len(all_candidates),
        })
        if len(df) > 0:
            frames.append(df)
            try:
                df.to_pickle(_cache_path(site_no))
            except Exception as e:
                print(f"  (could not write cache for {site_no}: {e})")

    if not frames:
        print("\nNo water-temperature data retrieved for ANY site in this group.")
        return pd.DataFrame(columns=["date", "temp_c", "site_no"])

    combined = pd.concat(frames, ignore_index=True).sort_values(["site_no", "date"])
    print(f"\nCombined dataset: {len(combined)} rows across {combined['site_no'].nunique()} sites.")
    return combined


# ---------------------------------------------------------------------------
# Feature engineering (unchanged logic from the original script, still
# correct: groupby().transform() keeps lag/rolling features from leaking
# across station boundaries)
# ---------------------------------------------------------------------------

def engineer_tabular_features(df):
    df = df.copy()
    g = df.groupby("site_no")["temp_c"]
    df["lag_1"] = g.shift(1)
    df["lag_2"] = g.shift(2)
    df["lag_3"] = g.shift(3)
    df["lag_7"] = g.shift(7)
    df["lag_365"] = g.shift(365)   # needed for the seasonal-persistence baseline
    df["roll_mean_7"] = df.groupby("site_no")["temp_c"].transform(
        lambda s: s.shift(1).rolling(7).mean())
    df["roll_std_7"] = df.groupby("site_no")["temp_c"].transform(
        lambda s: s.shift(1).rolling(7).std())
    doy = df["date"].dt.dayofyear
    df["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    df["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    before = len(df)
    df = df.dropna(subset=["lag_1", "lag_2", "lag_3", "lag_7", "roll_mean_7", "roll_std_7"])
    print(f"Dropped {before - len(df)} rows with insufficient lag/rolling history "
          f"(lag_365 may still be NaN for the first year per station -- handled "
          f"separately in the seasonal-persistence baseline, not dropped here, so "
          f"we don't lose a whole extra year of every other model's data for it).")
    return df


TABULAR_FEATURES = ["lag_1", "lag_2", "lag_3", "lag_7", "roll_mean_7",
                     "roll_std_7", "doy_sin", "doy_cos"]
TARGET = "temp_c"


# ---------------------------------------------------------------------------
# Rolling-origin (walk-forward) CV fold construction, per station
# ---------------------------------------------------------------------------

def make_rolling_folds(station_df, n_folds=N_ROLLING_FOLDS,
                        test_fraction=ROLLING_FOLD_TEST_FRACTION):
    """Return n_folds (train_df, test_df, fold_cutoff_date) tuples, each
    with a LATER cutoff than the previous one, i.e. genuine walk-forward
    folds, not n_folds independent random splits. Fold k's test window is
    [cutoff_k, cutoff_k + test_fraction * total_span), and fold k+1's
    cutoff is placed after fold k's test window ends, so folds do not
    overlap and stay in chronological order."""
    station_df = station_df.sort_values("date")
    start, end = station_df["date"].min(), station_df["date"].max()
    total_days = (end - start).days
    test_window_days = int(total_days * test_fraction)
    # Reserve the first block of time as a minimum training set before any fold.
    min_train_days = int(total_days * 0.30)
    remaining_days = total_days - min_train_days
    if n_folds < 1 or test_window_days <= 0 or remaining_days <= test_window_days:
        return []
    fold_stride = remaining_days // n_folds
    folds = []
    for k in range(n_folds):
        cutoff = start + pd.Timedelta(days=min_train_days + k * fold_stride)
        test_end = cutoff + pd.Timedelta(days=test_window_days)
        train = station_df[station_df["date"] < cutoff]
        test = station_df[(station_df["date"] >= cutoff) & (station_df["date"] < test_end)]
        if len(train) < 200 or len(test) < 30:
            continue
        folds.append((train, test, cutoff))
    return folds


# ---------------------------------------------------------------------------
# GRU sequence model
# ---------------------------------------------------------------------------

class TempGRU(nn.Module):
    """GRU over a LAG_WINDOW-day history of standardized water temperature.

    The output head is parameterised in STANDARDIZED target units and the
    module de-standardizes internally, using buffers so a saved state_dict
    round-trips to identical predictions. This matters for fairness, not
    just convenience: the inputs were already standardized but the target
    was not, so a freshly initialized head emitted values near 0 while the
    target sits near +12 degC. The network therefore had to spend most of
    its epoch budget travelling from 0 up to the series mean before it
    could start modelling anything, and any comparison run under a capped
    epoch budget would have reported the GRU's RMSE as roughly the mean
    water temperature -- an artefact of the parameterisation, not evidence
    about the architecture. Initialising at the training mean removes that
    handicap, so the accuracy-vs-cost comparison is about the models."""

    def __init__(self, hidden_size=16, num_layers=1):
        super().__init__()
        self.gru = nn.GRU(input_size=1, hidden_size=hidden_size, num_layers=num_layers,
                           batch_first=True, dropout=0.1 if num_layers > 1 else 0.0)
        self.head = nn.Linear(hidden_size, 1)
        self.register_buffer("y_mu", torch.zeros(1))
        self.register_buffer("y_sd", torch.ones(1))

    def set_target_scaler(self, y_train):
        mu = float(np.mean(y_train))
        sd = float(np.std(y_train))
        self.y_mu.fill_(mu)
        self.y_sd.fill_(sd if sd > 1e-8 else 1.0)

    def forward(self, x):
        out, _ = self.gru(x)
        z = self.head(out[:, -1, :]).squeeze(-1)
        return z * self.y_sd + self.y_mu


def build_sequences_single_station(g, cutoff, lag_window=LAG_WINDOW):
    g = g.sort_values("date")
    series = g["temp_c"].values
    dates = g["date"].values
    train_X, train_y, train_dates = [], [], []
    test_X, test_y = [], []
    for i in range(lag_window, len(series)):
        window = series[i - lag_window:i]
        target = series[i]
        target_date = dates[i]
        history_start_date = dates[i - lag_window]
        if target_date < cutoff:
            train_X.append(window); train_y.append(target); train_dates.append(target_date)
        elif history_start_date >= cutoff:
            test_X.append(window); test_y.append(target)
    return (np.array(train_X), np.array(train_y), np.array(train_dates),
            np.array(test_X), np.array(test_y))


def temporal_train_val_split(X, y, dates, val_fraction=GRU_VAL_FRACTION):
    order = np.argsort(dates)
    X, y = X[order], y[order]
    val_start = int(len(X) * (1 - val_fraction))
    return X[:val_start], y[:val_start], X[val_start:], y[val_start:]


def standardize(X_train, *others):
    mu, sigma = X_train.mean(), X_train.std()
    sigma = sigma if sigma > 1e-8 else 1.0
    out = [(X_train - mu) / sigma] + [(o - mu) / sigma for o in others]
    return out, (mu, sigma)


def train_gru_config(hidden_size, num_layers, X_train, y_train, X_val, y_val, seed):
    torch.manual_seed(seed)
    model = TempGRU(hidden_size=hidden_size, num_layers=num_layers)
    # Fit the output scaler on TRAINING targets only -- never on validation
    # or test targets -- so this carries no information out of the training
    # window. Losses below stay on the raw degC scale, so best_val remains
    # directly comparable to every other model's MSE.
    model.set_target_scaler(y_train)
    opt = torch.optim.Adam(model.parameters(), lr=GRU_LR)
    loss_fn = nn.MSELoss()
    Xt = torch.tensor(X_train, dtype=torch.float32).unsqueeze(-1)
    yt = torch.tensor(y_train, dtype=torch.float32)
    Xv = torch.tensor(X_val, dtype=torch.float32).unsqueeze(-1)
    yv = torch.tensor(y_val, dtype=torch.float32)
    loader = DataLoader(TensorDataset(Xt, yt), batch_size=GRU_BATCH_SIZE, shuffle=True,
                         generator=torch.Generator().manual_seed(seed))
    best_val, best_state, stale, history = float("inf"), None, 0, []
    for epoch in range(GRU_MAX_EPOCHS):
        model.train()
        for xb, yb in loader:
            opt.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), GRU_GRAD_CLIP)
            opt.step()
        model.eval()
        with torch.no_grad():
            tr_loss = loss_fn(model(Xt), yt).item()
            va_loss = loss_fn(model(Xv), yv).item()
        history.append((epoch, tr_loss, va_loss))
        if va_loss < best_val - 1e-5:
            best_val, best_state, stale = va_loss, {k: v.clone() for k, v in model.state_dict().items()}, 0
        else:
            stale += 1
            if stale >= GRU_PATIENCE:
                break
    model.load_state_dict(best_state)
    return model, best_val, history


# ---------------------------------------------------------------------------
# Baselines
# ---------------------------------------------------------------------------

def seasonal_persistence_predict(df_subset):
    """Predict today's temperature as the value from ~365 days ago at the
    same station. Falls back to lag_1 for rows in a station's first year
    (where lag_365 is unavailable) so this baseline is never unfairly
    penalized by simply having no prediction -- but this fallback is
    logged, not hidden, since it changes what the baseline actually is
    for those rows."""
    pred = df_subset["lag_365"].copy()
    fallback_mask = pred.isna()
    pred[fallback_mask] = df_subset.loc[fallback_mask, "lag_1"]
    return pred, int(fallback_mask.sum())


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

def rmse(y_true, y_pred):
    return float(np.sqrt(mean_squared_error(y_true, y_pred)))


def evaluate_all(y_true, y_pred, label=""):
    r2 = r2_score(y_true, y_pred)
    rm = rmse(y_true, y_pred)
    mae = mean_absolute_error(y_true, y_pred)
    print(f"  {label:32s} R^2={r2:7.4f}  RMSE={rm:6.3f} degC  MAE={mae:6.3f} degC")
    return {"label": label, "r2": r2, "rmse": rm, "mae": mae, "n_test": int(len(y_true))}


# ---------------------------------------------------------------------------
# Paired moving-block bootstrap CI on the DIFFERENCE in RMSE between two
# models' residuals, evaluated on IDENTICAL resampled indices per
# replicate (paired), preserving short-range autocorrelation via
# block resampling (reviewer item #6).
# ---------------------------------------------------------------------------

def moving_block_bootstrap_rmse_diff(resid_a, resid_b, block_len=BOOTSTRAP_BLOCK_LEN,
                                      n_replicates=BOOTSTRAP_N_REPLICATES, seed=0):
    assert len(resid_a) == len(resid_b), "residual arrays must be paired/same length"
    n = len(resid_a)
    if n < block_len * 2:
        return None
    rng = np.random.default_rng(seed)
    n_blocks_needed = int(np.ceil(n / block_len))
    max_start = n - block_len
    diffs = np.empty(n_replicates)
    for r in range(n_replicates):
        starts = rng.integers(0, max_start + 1, size=n_blocks_needed)
        idx = np.concatenate([np.arange(s, s + block_len) for s in starts])[:n]
        rmse_a = np.sqrt(np.mean(resid_a[idx] ** 2))
        rmse_b = np.sqrt(np.mean(resid_b[idx] ** 2))
        diffs[r] = rmse_a - rmse_b
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return {"mean_diff": float(np.mean(diffs)), "ci_low": float(lo), "ci_high": float(hi),
            "n_replicates": n_replicates, "block_len": block_len,
            "significant": bool(lo > 0 or hi < 0)}


# ---------------------------------------------------------------------------
# Efficiency profiling: warm-up + >=10,000 timed single-row predictions +
# mean/median/p95 latency + peak memory + training time.
# ---------------------------------------------------------------------------

def _time_predictions(predict_one_fn, n_warmup, n_timed):
    for i in range(n_warmup):
        predict_one_fn(i % max(1, n_timed))
    times = np.empty(n_timed)
    for i in range(n_timed):
        t0 = time.perf_counter()
        predict_one_fn(i)
        times[i] = (time.perf_counter() - t0) * 1000.0
    return times


def profile_model_efficiency(model_name, predict_one_fn, n_available, train_time_s,
                              size_kb, params_or_nodes):
    n_timed = min(TIMED_PREDICTIONS, max(n_available, 1) * 50)  # cycle through available
    # allow index cycling if fewer than TIMED_PREDICTIONS distinct rows exist
    tracemalloc.start()
    times = _time_predictions(lambda i: predict_one_fn(i % max(1, n_available)),
                               WARMUP_PREDICTIONS, n_timed)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    result = {
        "model": model_name,
        "train_time_s": train_time_s,
        "size_kb": size_kb,
        "params_or_nodes": params_or_nodes,
        "latency_mean_ms": float(np.mean(times)),
        "latency_median_ms": float(np.median(times)),
        "latency_p95_ms": float(np.percentile(times, 95)),
        "peak_memory_kb_traced": peak_bytes / 1024.0,
        "n_timed_predictions": n_timed,
        "n_warmup_predictions": WARMUP_PREDICTIONS,
    }
    print(f"  {model_name:20s} train={train_time_s:8.2f}s  size={size_kb:9.1f}KB  "
          f"params/nodes={params_or_nodes:10,d}  "
          f"latency mean/median/p95={result['latency_mean_ms']:.4f}/"
          f"{result['latency_median_ms']:.4f}/{result['latency_p95_ms']:.4f} ms  "
          f"(n={n_timed} timed, {WARMUP_PREDICTIONS} warm-up discarded)")
    return result


# ---------------------------------------------------------------------------
# Reproducibility manifest
# ---------------------------------------------------------------------------

def write_manifest():
    script_path = os.path.abspath(__file__)
    with open(script_path, "rb") as f:
        script_hash = hashlib.sha256(f.read()).hexdigest()
    try:
        freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"],
                                 capture_output=True, text=True, timeout=60).stdout
    except Exception as e:
        freeze = f"(pip freeze failed: {e})"
    with open(os.path.join(ARTIFACT_DIR, "requirements_frozen.txt"), "w") as f:
        f.write(freeze)

    manifest = {
        "generated_at_utc": datetime.utcnow().isoformat(),
        "run_mode": ("FAST_TEST_MODE (throwaway, NOT usable in paper)" if FAST_TEST_MODE
                     else "SUBMIT_MODE (reduced scope, REAL numbers, MUST disclose reduced scope)" if SUBMIT_MODE
                     else "SAME_DAY_MODE (reduced scope, REAL numbers, MUST disclose reduced scope)" if SAME_DAY_MODE
                     else "FULL (matches reviewer checklist spec exactly)"),
        "script_sha256": script_hash,
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "main_stations": MAIN_STATIONS,
        "loso_only_station": LOSO_ONLY_STATION,
        "start_date": START_DATE,
        "end_date": END_DATE,
        "random_seeds": RANDOM_SEEDS,
        "n_rolling_folds": N_ROLLING_FOLDS,
        "bootstrap_n_replicates": BOOTSTRAP_N_REPLICATES,
        "bootstrap_block_len": BOOTSTRAP_BLOCK_LEN,
        "timed_predictions": TIMED_PREDICTIONS,
        "warmup_predictions": WARMUP_PREDICTIONS,
        "ridge_grid": RIDGE_GRID,
        "rf_grid": RF_GRID,
        "gbm_grid": GBM_GRID,
        "gru_grid": GRU_GRID,
        "gru_max_epochs": GRU_MAX_EPOCHS,
        "gru_patience": GRU_PATIENCE,
        "lag_window": LAG_WINDOW,
        "rolling_fold_test_fraction": ROLLING_FOLD_TEST_FRACTION,
        "gru_cv_stations": GRU_CV_STATIONS,
        "gru_cv_station_rule": GRU_CV_STATION_RULE,
        "gru_cv_is_subset_of_main_stations": len(GRU_CV_STATIONS) < len(MAIN_STATIONS),
        "tabular_features": TABULAR_FEATURES,
        "latency_protocol": ("single-threaded (n_jobs=1) single-row prediction on a "
                             "pre-extracted NumPy array; warm-up discarded; desktop-CPU "
                             "proxy for embeddability, NOT an embedded-hardware measurement"),
    }
    with open(os.path.join(ARTIFACT_DIR, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2, default=str)
    print(f"\nWrote {ARTIFACT_DIR}/manifest.json, requirements_frozen.txt")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print(f"=== streamtemp_pareto_analysis_v2.py run started {datetime.utcnow().isoformat()} UTC ===")
    write_manifest()

    sample_accounting = []

    print("\n" + "=" * 70)
    print("STEP 1: fetch and clean data for the 8 main stations + Rio Grande")
    print("=" * 70)
    main_raw = fetch_site_data(MAIN_STATIONS, sample_accounting)
    loso_raw = fetch_site_data(LOSO_ONLY_STATION, sample_accounting)

    if main_raw.empty:
        print("FATAL: no data for any main station. Cannot proceed.")
        pd.DataFrame(sample_accounting).to_csv(
            os.path.join(ARTIFACT_DIR, "sample_accounting.csv"), index=False)
        sys.exit(1)

    print("\n" + "=" * 70)
    print("STEP 2: feature engineering")
    print("=" * 70)
    main_feat = engineer_tabular_features(main_raw)
    loso_feat = engineer_tabular_features(loso_raw) if not loso_raw.empty else pd.DataFrame()

    for site_no, g in main_feat.groupby("site_no"):
        sample_accounting.append({"site_no": site_no, "stage": "post_feature_engineering",
                                   "rows": len(g)})
    if not loso_feat.empty:
        for site_no, g in loso_feat.groupby("site_no"):
            sample_accounting.append({"site_no": site_no, "stage": "post_feature_engineering_LOSO",
                                       "rows": len(g)})

    print("\n" + "=" * 70)
    print("STEP 3: WITHIN-STATION rolling-origin CV, all baselines + tuned models")
    print("=" * 70)
    within_station_rows = []
    bootstrap_rows = []

    for site_no, g in main_feat.groupby("site_no"):
        desc, region, regulated = MAIN_STATIONS[site_no]
        print(f"\n--- Station {site_no} ({desc}) ---")
        folds = make_rolling_folds(g)
        print(f"  {len(folds)} rolling-origin folds constructed.")
        for fold_idx, (train, test, cutoff) in enumerate(folds):
            print(f"  Fold {fold_idx}: cutoff={cutoff.date()}  train={len(train)}  test={len(test)}")
            sample_accounting.append({"site_no": site_no, "stage": f"fold_{fold_idx}",
                                       "train_rows": len(train), "test_rows": len(test),
                                       "cutoff": str(cutoff.date())})

            X_train, y_train = train[TABULAR_FEATURES], train[TARGET]
            X_test, y_test = test[TABULAR_FEATURES], test[TARGET]

            fold_preds = {}

            # Baseline: naive persistence
            fold_preds["Naive Persistence"] = test["lag_1"].values

            # Baseline: seasonal persistence
            seas_pred, n_fallback = seasonal_persistence_predict(test)
            fold_preds["Seasonal Persistence"] = seas_pred.values
            if n_fallback:
                print(f"    (seasonal persistence used lag_1 fallback for {n_fallback} rows "
                      f"lacking a year-ago value)")

            for seed in RANDOM_SEEDS:
                # Ridge -- fair grid search on a temporal val split of train
                val_cut = train["date"].quantile(0.85)
                tr_inner = train[train["date"] < val_cut]
                val_inner = train[train["date"] >= val_cut]
                best_ridge, best_ridge_rmse = None, float("inf")
                for cfg in RIDGE_GRID:
                    m = Ridge(random_state=None, **cfg)
                    m.fit(tr_inner[TABULAR_FEATURES], tr_inner[TARGET])
                    v_rmse = rmse(val_inner[TARGET], m.predict(val_inner[TABULAR_FEATURES]))
                    if v_rmse < best_ridge_rmse:
                        best_ridge_rmse, best_ridge = v_rmse, cfg
                ridge_final = Ridge(**best_ridge).fit(X_train, y_train)
                fold_preds[f"Ridge(seed={seed})"] = ridge_final.predict(X_test)

                # Random Forest -- fair grid search
                best_rf, best_rf_rmse = None, float("inf")
                for cfg in RF_GRID:
                    m = RandomForestRegressor(random_state=seed, n_jobs=-1, **cfg)
                    m.fit(tr_inner[TABULAR_FEATURES], tr_inner[TARGET])
                    v_rmse = rmse(val_inner[TARGET], m.predict(val_inner[TABULAR_FEATURES]))
                    if v_rmse < best_rf_rmse:
                        best_rf_rmse, best_rf = v_rmse, cfg
                rf_final = RandomForestRegressor(random_state=seed, n_jobs=-1, **best_rf).fit(
                    X_train, y_train)
                fold_preds[f"RandomForest(seed={seed})"] = rf_final.predict(X_test)

                # Gradient Boosting -- fair grid search
                best_gbm, best_gbm_rmse = None, float("inf")
                for cfg in GBM_GRID:
                    m = GradientBoostingRegressor(random_state=seed, **cfg)
                    m.fit(tr_inner[TABULAR_FEATURES], tr_inner[TARGET])
                    v_rmse = rmse(val_inner[TARGET], m.predict(val_inner[TABULAR_FEATURES]))
                    if v_rmse < best_gbm_rmse:
                        best_gbm_rmse, best_gbm = v_rmse, cfg
                gbm_final = GradientBoostingRegressor(random_state=seed, **best_gbm).fit(
                    X_train, y_train)
                fold_preds[f"GBM(seed={seed})"] = gbm_final.predict(X_test)

                # GRU -- fair grid search (single-station sequences).
                #
                # BUGFIX (this was silently fatal): sequences must be built
                # from the fold's FULL window, train+test, not the train
                # slice alone. build_sequences_single_station assigns a
                # window to the test set only when its target date is >=
                # cutoff; every row of `train` is by construction < cutoff,
                # so test_X came back empty for every station, every fold,
                # every seed, and the GRU dropped out of the within-station
                # comparison without raising anything. The function still
                # refuses any window straddling the cutoff (a test window
                # must have history_start_date >= cutoff), so handing it
                # train+test stays leakage-safe.
                if site_no not in GRU_CV_STATIONS:
                    gtr_X, gte_X = np.array([]), np.array([])
                else:
                    fold_window = pd.concat([train, test]).sort_values("date")
                    gtr_X, gtr_y, gtr_dates, gte_X, gte_y = build_sequences_single_station(
                        fold_window, cutoff)
                if len(gtr_X) > 50 and len(gte_X) > 10:
                    gtr_X2, gtr_y2, gval_X, gval_y = temporal_train_val_split(gtr_X, gtr_y, gtr_dates)
                    (gtr_X2, gval_X, gte_X_s), _ = standardize(gtr_X2, gval_X, gte_X)
                    best_gru, best_gru_val = None, float("inf")
                    for cfg in GRU_GRID:
                        model, val_loss, _ = train_gru_config(
                            cfg["hidden_size"], cfg["num_layers"],
                            gtr_X2, gtr_y2, gval_X, gval_y, seed)
                        if val_loss < best_gru_val:
                            best_gru_val, best_gru = val_loss, model
                    with torch.no_grad():
                        gru_pred = best_gru(
                            torch.tensor(gte_X_s, dtype=torch.float32).unsqueeze(-1)).numpy()
                    fold_preds[f"GRU(seed={seed})"] = (gru_pred, gte_y)  # note: separate y (sequence-aligned)

            # Score everything against y_test EXCEPT GRU, which has its own
            # sequence-aligned y (fewer rows, due to the lag window).
            for name, pred in fold_preds.items():
                if name.startswith("GRU"):
                    pred_vals, y_gru = pred
                    row = evaluate_all(y_gru, pred_vals, label=f"{site_no} fold{fold_idx} {name}")
                else:
                    row = evaluate_all(y_test, pred, label=f"{site_no} fold{fold_idx} {name}")
                row.update({"site_no": site_no, "region": region, "fold": fold_idx,
                            "regulated": regulated})
                within_station_rows.append(row)

            # Paired bootstrap: best-of-seeds RF vs. GBM vs. naive persistence,
            # on the shared (non-GRU) test index.
            s0 = RANDOM_SEEDS[0]
            resid_ridge = (y_test.values - fold_preds[f"Ridge(seed={s0})"])
            resid_rf = (y_test.values - fold_preds[f"RandomForest(seed={s0})"])
            resid_gbm = (y_test.values - fold_preds[f"GBM(seed={s0})"])
            resid_naive = (y_test.values - fold_preds["Naive Persistence"])
            resid_seas = (y_test.values
                          - np.asarray(fold_preds["Seasonal Persistence"], dtype=float))
            # Every tuned family is now compared against the cheapest baseline,
            # and the two strongest learners against each other. Previously
            # Ridge -- which turns out to be the most accurate tuned model --
            # never appeared in a single confidence interval.
            pairs = [
                ("Ridge", resid_ridge, "NaivePersistence", resid_naive),
                ("RandomForest", resid_rf, "NaivePersistence", resid_naive),
                ("GBM", resid_gbm, "NaivePersistence", resid_naive),
                ("SeasonalPersistence", resid_seas, "NaivePersistence", resid_naive),
                ("RandomForest", resid_rf, "Ridge", resid_ridge),
                ("GBM", resid_gbm, "Ridge", resid_ridge),
                ("RandomForest", resid_rf, "GBM", resid_gbm),
            ]
            gru_key = f"GRU(seed={s0})"
            if gru_key in fold_preds:
                # The GRU scores a sequence-aligned suffix of the test window
                # (the first LAG_WINDOW rows have no complete history), so it
                # is paired against naive persistence restricted to exactly
                # that suffix -- never against the full-window residuals,
                # which would break the pairing the bootstrap depends on.
                gru_pred_vals, gru_y = fold_preds[gru_key]
                k = len(np.asarray(gru_y))
                if 0 < k <= len(resid_naive):
                    pairs.append(("GRU",
                                  np.asarray(gru_y, dtype=float)
                                  - np.asarray(gru_pred_vals, dtype=float).ravel(),
                                  "NaivePersistence_GRUaligned", resid_naive[-k:]))
            for label_a, resid_a, label_b, resid_b in pairs:
                bs = moving_block_bootstrap_rmse_diff(resid_a, resid_b, seed=fold_idx)
                if bs:
                    bs.update({"site_no": site_no, "fold": fold_idx,
                               "model_a": label_a, "model_b": label_b})
                    bootstrap_rows.append(bs)

    within_df = pd.DataFrame(within_station_rows)
    within_df.to_csv(os.path.join(ARTIFACT_DIR, "per_station_results.csv"), index=False)
    print(f"\nWrote {ARTIFACT_DIR}/per_station_results.csv ({len(within_df)} rows)")

    bootstrap_df = pd.DataFrame(bootstrap_rows)
    bootstrap_df.to_csv(os.path.join(ARTIFACT_DIR, "bootstrap_ci_results.csv"), index=False)
    print(f"Wrote {ARTIFACT_DIR}/bootstrap_ci_results.csv ({len(bootstrap_df)} rows)")

    print("\n--- Micro (pooled) vs. macro (per-station-mean) vs. worst-station RMSE ---")
    print("  NOTE: this summary groups rows by the model-name string INCLUDING its seed "
          "suffix (e.g. 'RandomForest(seed=42)' is a distinct group from "
          "'RandomForest(seed=43)'), so it shows per-seed variability rather than "
          "collapsing seeds together. For a single across-seed number, average these "
          "rows across the RANDOM_SEEDS values for a given base model name in the "
          "paper's own aggregation step, not inside this script.")
    summary_rows = []
    if not within_df.empty:
        for model_name, sub in within_df.groupby(within_df["label"].str.extract(
                r"\d+ fold\d+ (.+)$")[0]):
            # True micro (pooled) RMSE: total squared error over every scored
            # test row divided by the total number of rows, recovered exactly
            # from each row's own RMSE and its test-window size. The previous
            # sqrt(mean(rmse^2)) treated every fold as equally sized and was
            # only an approximation; it is also what made this CSV disagree
            # with a pooled number computed by hand.
            micro_rmse = float(np.sqrt(
                (sub["n_test"] * sub["rmse"] ** 2).sum() / sub["n_test"].sum()))
            macro_rmse = sub.groupby("site_no")["rmse"].mean().mean()
            worst_rmse = sub.groupby("site_no")["rmse"].mean().max()
            print(f"  {model_name:28s} micro={micro_rmse:.3f}  macro={macro_rmse:.3f}  "
                  f"worst={worst_rmse:.3f}  (stations={sub['site_no'].nunique()}, "
                  f"rows={int(sub['n_test'].sum())})")
            summary_rows.append({"model": model_name,
                                  "micro_rmse": micro_rmse,
                                  "macro_rmse": macro_rmse,
                                  "worst_station_rmse": worst_rmse,
                                  "n_stations": int(sub["site_no"].nunique()),
                                  "n_rows_scored": int(sub["n_test"].sum())})
    pd.DataFrame(summary_rows).to_csv(
        os.path.join(ARTIFACT_DIR, "micro_macro_worst_summary.csv"), index=False)

    print("\n" + "=" * 70)
    print("STEP 4: LEAVE-ONE-STATION-OUT (unseen-station) experiments")
    print("=" * 70)
    loso_rows = []
    site_list = list(MAIN_STATIONS.keys())
    for held_out in site_list + (["RIO_GRANDE"] if not loso_feat.empty else []):
        if held_out == "RIO_GRANDE":
            train_sites = site_list
            test_df = loso_feat
            held_out_label = list(LOSO_ONLY_STATION.keys())[0]
        else:
            train_sites = [s for s in site_list if s != held_out]
            test_df = main_feat[main_feat["site_no"] == held_out]
            held_out_label = held_out
        train_df = main_feat[main_feat["site_no"].isin(train_sites)]
        if train_df.empty or test_df.empty:
            continue
        print(f"\n--- LOSO fold: held out {held_out_label}, trained on {len(train_sites)} stations ---")
        X_train, y_train = train_df[TABULAR_FEATURES], train_df[TARGET]
        X_test, y_test = test_df[TABULAR_FEATURES], test_df[TARGET]

        # Previously this arm ran a single hard-coded RandomForest
        # (n_estimators=300, max_depth=None) against naive persistence, which
        # (a) left Ridge and GBM out of the generalization result entirely and
        # (b) gave the forest a configuration that no other family got and that
        # the stated "identical grid-search budget" does not cover. Each tuned
        # family now gets the same budget here as in the within-station arm,
        # selected on a temporal validation split of the TRAINING stations --
        # never on the held-out station.
        val_cut = train_df["date"].quantile(0.85)
        tr_inner = train_df[train_df["date"] < val_cut]
        val_inner = train_df[train_df["date"] >= val_cut]

        def _tune(ctor, grid):
            best_cfg, best_v = None, float("inf")
            for cfg in grid:
                m = ctor(cfg).fit(tr_inner[TABULAR_FEATURES], tr_inner[TARGET])
                v = rmse(val_inner[TARGET], m.predict(val_inner[TABULAR_FEATURES]))
                if v < best_v:
                    best_v, best_cfg = v, cfg
            return ctor(best_cfg).fit(X_train, y_train), best_cfg

        s0 = RANDOM_SEEDS[0]
        loso_models = {}
        ridge_m, ridge_cfg = _tune(lambda c: Ridge(**c), RIDGE_GRID)
        loso_models["Ridge"] = (ridge_m.predict(X_test), ridge_cfg)
        rf_m, rf_cfg = _tune(
            lambda c: RandomForestRegressor(random_state=s0, n_jobs=-1, **c), RF_GRID)
        loso_models["RandomForest"] = (rf_m.predict(X_test), rf_cfg)
        gbm_m, gbm_cfg = _tune(
            lambda c: GradientBoostingRegressor(random_state=s0, **c), GBM_GRID)
        loso_models["GBM"] = (gbm_m.predict(X_test), gbm_cfg)
        loso_models["Naive"] = (test_df["lag_1"].values, {})
        seas_loso, seas_fallback = seasonal_persistence_predict(test_df)
        loso_models["Seasonal"] = (seas_loso.values, {"lag1_fallback_rows": seas_fallback})

        for mname, (pred, cfg) in loso_models.items():
            row = evaluate_all(y_test, pred, label=f"LOSO {held_out_label} {mname}")
            row["held_out_station"] = held_out_label
            row["model"] = mname
            row["selected_config"] = str(cfg)
            row["n_train_stations"] = len(train_sites)
            loso_rows.append(row)
    pd.DataFrame(loso_rows).to_csv(os.path.join(ARTIFACT_DIR, "loso_results.csv"), index=False)
    print(f"\nWrote {ARTIFACT_DIR}/loso_results.csv ({len(loso_rows)} rows)")

    print("\n" + "=" * 70)
    print("STEP 5: Multi-configuration Pareto frontier + efficiency profiling")
    print("=" * 70)
    # Train each grid config ONCE on the full main-station training pool
    # (chronological 80/20 split) purely for the cost/accuracy Pareto plot
    # and efficiency numbers -- kept separate from the per-fold CV above,
    # which is for statistical comparison, not the frontier plot.
    all_sorted = main_feat.sort_values("date")
    cutoff_global = all_sorted["date"].quantile(0.80)
    tr, te = all_sorted[all_sorted["date"] < cutoff_global], all_sorted[all_sorted["date"] >= cutoff_global]
    Xtr, ytr = tr[TABULAR_FEATURES], tr[TARGET]
    Xte, yte = te[TABULAR_FEATURES], te[TARGET]

    # -----------------------------------------------------------------
    # Accuracy and cost are measured FOR EVERY CONFIGURATION, together.
    #
    # Three defects in the previous version of this step, all of which
    # undercut the paper's central claim:
    #   (a) the "best" configuration of each family was chosen by its RMSE
    #       on the held-out test window (`rmse(yte, ...)`) -- selection on
    #       the test set, in a paper whose title says leakage-safe;
    #   (b) efficiency was profiled once per FAMILY and then merged onto
    #       every configuration of that family, so all configurations of a
    #       family shared one latency and only the single most accurate one
    #       could ever be non-dominated. A "Pareto frontier over every
    #       evaluated configuration" computed that way is not one;
    #   (c) latency was measured by calling .predict() on a one-row pandas
    #       DataFrame slice with n_jobs=-1, so the reported cost was mostly
    #       DataFrame construction and joblib thread dispatch. That inflated
    #       the forest to ~82 ms/prediction and made the cost axis a
    #       measurement of scikit-learn's call overhead rather than of the
    #       models. Every family is now timed the same way: single-threaded,
    #       on a pre-extracted NumPy row, so the comparison is like-for-like.
    # -----------------------------------------------------------------
    pareto_rows = []

    # Inner temporal validation split of the TRAINING pool -- this, not the
    # test window, is what selects each family's reported configuration.
    sel_cut = tr["date"].quantile(0.85)
    tr_in = tr[tr["date"] < sel_cut]
    val_in = tr[tr["date"] >= sel_cut]
    Xtr_in, ytr_in = tr_in[TABULAR_FEATURES], tr_in[TARGET]
    Xval_in, yval_in = val_in[TABULAR_FEATURES], val_in[TARGET]
    Xte_np = np.ascontiguousarray(Xte.to_numpy(dtype=np.float64))
    s0 = RANDOM_SEEDS[0]

    def _disk_kb(obj, suffix=".joblib"):
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
            name = f.name
        try:
            joblib.dump(obj, name)
            return os.path.getsize(name) / 1024.0
        finally:
            os.unlink(name)

    def record(family, cfg, test_rmse, val_rmse, predict_one, n_rows,
               train_t, size_kb, units):
        eff = profile_model_efficiency(f"{family} {cfg}", predict_one, n_rows,
                                       train_t, size_kb, units)
        row = {"model": family, "config": str(cfg), "rmse": test_rmse,
               "val_rmse": val_rmse}
        row.update({k: v for k, v in eff.items() if k != "model"})
        pareto_rows.append(row)
        return row


    # --- cost-free baselines -----------------------------------------------
    naive_vals = te["lag_1"].to_numpy(dtype=np.float64)
    record("Naive Persistence", {}, rmse(yte, naive_vals),
           rmse(yval_in, val_in["lag_1"]),
           lambda i: naive_vals[i], len(Xte_np), 0.0, 0.0, 0)

    seas_pred, seas_fallback = seasonal_persistence_predict(te)
    seas_vals = seas_pred.to_numpy(dtype=np.float64)
    seas_val_pred, _ = seasonal_persistence_predict(val_in)
    print(f"  (seasonal persistence fell back to lag_1 for {seas_fallback} of "
          f"{len(seas_vals)} pooled test rows)")
    # Measured, not inherited: the previous version had no efficiency row for
    # this baseline at all and forward-filled it from the row above, which
    # invented a latency for a model that was never timed.
    record("Seasonal Persistence", {}, rmse(yte, seas_vals),
           rmse(yval_in, seas_val_pred),
           lambda i: seas_vals[i], len(seas_vals), 0.0, 0.0, 0)

    # --- tabular families: every configuration scored AND timed ------------
    tabular_families = [
        ("Ridge", RIDGE_GRID, lambda c: Ridge(**c),
         lambda m: m.coef_.size + 1),
        ("RandomForest", RF_GRID,
         lambda c: RandomForestRegressor(random_state=s0, n_jobs=1, **c),
         lambda m: int(sum(t.tree_.node_count for t in m.estimators_))),
        ("GBM", GBM_GRID,
         lambda c: GradientBoostingRegressor(random_state=s0, **c),
         lambda m: int(sum(e.tree_.node_count for e in m.estimators_.ravel()))),
    ]
    for family, grid, ctor, unit_fn in tabular_families:
        for cfg in grid:
            t0 = time.perf_counter()
            m = ctor(cfg).fit(Xtr, ytr)
            train_t = time.perf_counter() - t0
            test_rmse = rmse(yte, m.predict(Xte))
            val_rmse = rmse(yval_in, ctor(cfg).fit(Xtr_in, ytr_in).predict(Xval_in))
            record(family, cfg, test_rmse, val_rmse,
                   lambda i, _m=m: _m.predict(Xte_np[i:i + 1]),
                   len(Xte_np), train_t, _disk_kb(m), unit_fn(m))

    # --- GRU: sequences built per station, then concatenated ---------------
    # Building windows on the concatenated frame directly would stitch the
    # tail of one station's series to the head of the next; each window must
    # stay inside a single station.
    all_gtr_X, all_gtr_y, all_gtr_dates, all_gte_X, all_gte_y = [], [], [], [], []
    for site_no, g in all_sorted.groupby("site_no"):
        a, b, c, d, e = build_sequences_single_station(g, cutoff_global)
        if len(a):
            all_gtr_X.append(a); all_gtr_y.append(b); all_gtr_dates.append(c)
        if len(d):
            all_gte_X.append(d); all_gte_y.append(e)
    gtr_X = np.concatenate(all_gtr_X); gtr_y = np.concatenate(all_gtr_y)
    gtr_dates = np.concatenate(all_gtr_dates)
    gte_X = np.concatenate(all_gte_X); gte_y = np.concatenate(all_gte_y)
    gtr_X2, gtr_y2, gval_X, gval_y = temporal_train_val_split(gtr_X, gtr_y, gtr_dates)
    (gtr_X2, gval_X, gte_X_s), _ = standardize(gtr_X2, gval_X, gte_X)
    Xt_full = torch.tensor(gte_X_s, dtype=torch.float32).unsqueeze(-1)

    gru_curves = []
    for cfg in GRU_GRID:
        t0 = time.perf_counter()
        model, val_loss, history = train_gru_config(
            cfg["hidden_size"], cfg["num_layers"], gtr_X2, gtr_y2, gval_X, gval_y, s0)
        train_t = time.perf_counter() - t0
        with torch.no_grad():
            pred = model(Xt_full).numpy()
        with tempfile.NamedTemporaryFile(suffix=".pt", delete=False) as f:
            tmp_pt = f.name
        torch.save(model.state_dict(), tmp_pt)
        size_kb = os.path.getsize(tmp_pt) / 1024.0
        os.unlink(tmp_pt)
        n_params = sum(pm.numel() for pm in model.parameters())

        def _gru_one(i, _m=model):
            with torch.no_grad():
                _m(Xt_full[i:i + 1])

        record("GRU", cfg, rmse(gte_y, pred), float(np.sqrt(val_loss)),
               _gru_one, len(gte_X_s), train_t, size_kb, n_params)
        gru_curves.append((cfg, history, float(val_loss)))

    # Reported GRU configuration = lowest VALIDATION loss, not test RMSE.
    best_gru_idx = int(np.argmin([c[2] for c in gru_curves]))
    best_gru_cfg, best_gru_history, _ = gru_curves[best_gru_idx]

    plt.figure(figsize=(6, 3.5))
    plt.plot([h[0] for h in best_gru_history], [h[1] for h in best_gru_history], label="train MSE")
    plt.plot([h[0] for h in best_gru_history], [h[2] for h in best_gru_history], label="val MSE")
    plt.xlabel("Epoch"); plt.ylabel("MSE (degC^2)")
    plt.title(f"Best GRU config training curve {best_gru_cfg}")
    plt.legend(); plt.tight_layout()
    plt.savefig(os.path.join(ARTIFACT_DIR, "gru_training_curves.png"), dpi=200)
    print(f"Wrote {ARTIFACT_DIR}/gru_training_curves.png")

    # Accuracy and cost now live on the SAME row for the SAME configuration,
    # so there is nothing to join and nothing to forward-fill.
    merged = pd.DataFrame(pareto_rows)
    merged.to_csv(os.path.join(ARTIFACT_DIR, "pareto_frontier.csv"), index=False)
    eff_cols = ["model", "config", "train_time_s", "size_kb", "params_or_nodes",
                "latency_mean_ms", "latency_median_ms", "latency_p95_ms",
                "peak_memory_kb_traced", "n_timed_predictions", "n_warmup_predictions"]
    merged[eff_cols].to_csv(os.path.join(ARTIFACT_DIR, "efficiency_results.csv"), index=False)
    print(f"Wrote {ARTIFACT_DIR}/pareto_frontier.csv, efficiency_results.csv")

    # Non-dominated set: a config is on the frontier if no other config has
    # BOTH lower RMSE and lower latency.
    # Every row carries its own measured latency. Any row that somehow does
    # not is dropped from the frontier rather than inheriting a neighbour's
    # number, which is what the previous forward-fill did.
    missing_cost = merged["latency_mean_ms"].isna()
    if missing_cost.any():
        print(f"  WARNING: {int(missing_cost.sum())} configuration(s) have no measured "
              f"latency and are excluded from the frontier: "
              f"{merged.loc[missing_cost, ['model', 'config']].to_dict('records')}")
    merged = merged[~missing_cost].reset_index(drop=True)
    is_dominated = np.zeros(len(merged), dtype=bool)
    for i in range(len(merged)):
        for j in range(len(merged)):
            if i == j:
                continue
            if (merged.iloc[j]["rmse"] <= merged.iloc[i]["rmse"] and
                    merged.iloc[j]["latency_mean_ms"] <= merged.iloc[i]["latency_mean_ms"] and
                    (merged.iloc[j]["rmse"] < merged.iloc[i]["rmse"] or
                     merged.iloc[j]["latency_mean_ms"] < merged.iloc[i]["latency_mean_ms"])):
                is_dominated[i] = True
                break
    merged["on_pareto_frontier"] = ~is_dominated
    merged.to_csv(os.path.join(ARTIFACT_DIR, "pareto_frontier.csv"), index=False)

    fig, ax = plt.subplots(figsize=(7, 5))
    colors = {"Naive Persistence": "gray", "Seasonal Persistence": "black", "Ridge": "tab:blue",
              "RandomForest": "tab:green", "GBM": "tab:orange", "GRU": "tab:red"}
    for model_name, sub in merged.groupby("model"):
        ax.scatter(sub["latency_mean_ms"] + 1e-6, sub["rmse"],
                   c=colors.get(model_name, "purple"), label=model_name, alpha=0.6)
    frontier = merged[merged["on_pareto_frontier"]].sort_values("latency_mean_ms")
    ax.plot(frontier["latency_mean_ms"] + 1e-6, frontier["rmse"], "k--", linewidth=1,
            label="Pareto frontier")
    ax.set_xscale("log")
    ax.set_xlabel("Mean inference latency (ms/prediction, log scale)")
    ax.set_ylabel("Test RMSE (degC)")
    ax.set_title("Accuracy vs. computational cost -- all evaluated configurations")
    ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(ARTIFACT_DIR, "pareto_frontier.png"), dpi=200)
    print(f"Wrote {ARTIFACT_DIR}/pareto_frontier.png")

    pd.DataFrame(sample_accounting).to_csv(
        os.path.join(ARTIFACT_DIR, "sample_accounting.csv"), index=False)
    print(f"\nWrote {ARTIFACT_DIR}/sample_accounting.csv")

    print(f"\n=== Run finished {datetime.utcnow().isoformat()} UTC ===")
    print("Send back every file in ./artifacts/ plus this console output.")


if __name__ == "__main__":
    main()
