"""
streamtemp_pareto_analysis_v3.py  --  CALENDAR-CORRECTED rerun

Derived from streamtemp_pareto_analysis_v2.py (SHA-256 2fcc9fb5e49d...,
the script behind the accepted paper). v2 is NOT modified and its
artifacts_SUBMIT/ folder is never written to by this script.

WHAT CHANGED FROM v2 (and nothing else):
  1. CALENDAR FEATURES. v2 dropped missing days and then built lags by ROW
     position, so "lag_1" was not always yesterday. v3 reindexes every
     station to a complete daily calendar first. lag_k is the value exactly
     k calendar days earlier; the 7-day rolling mean/std require all 7
     previous calendar days; lag_365 is 365 calendar days earlier. Any
     target whose required inputs touch a missing day is EXCLUDED (no
     imputation). Both reviewers' main criticism.
  2. GRU WINDOWS. A 14-step GRU history is accepted only if it covers 14
     consecutive calendar days ending the day before the target.
  3. GAP AUDIT. gap_audit.csv counts, per station, how many of the rows
     v2 scored had row-position features that were NOT the intended
     calendar lag. This is the "how much did the gaps matter" number.
  4. MATCHED POOLED COMPARISON. v2 compared the GRU (scored on
     sequence-eligible rows only) with tabular models scored on all rows.
     v3 also scores every configuration on the GRU-eligible rows, writes
     matched_pooled_comparison.csv, and computes the Pareto frontier on
     both the full-row and the matched-row RMSE.
  5. SIGNED BOOTSTRAP. bootstrap_ci_results.csv gains a `favors` column
     (A / B / NS) and bootstrap_signed_summary.csv counts wins by direction.
     Within-station GRU-vs-naive pairing is now matched by DATE, not by
     assuming the GRU rows are a suffix of the test window.
  6. KEYED PREDICTIONS. within_station_predictions.csv stores every
     (station, fold, date, model) prediction so any number can be rechecked.

Scope is identical to the accepted SUBMIT_MODE run so results are directly
comparable: 2 seeds (42, 43), 2 rolling folds, 2 configs per family, GRU in
within-station CV on the same pre-specified 4 stations, 1,000 bootstrap
replicates, 2,000 timed predictions. Bootstrap blocks are still 10
consecutive retained rows (disclosed in the paper).

DATA: uses the per-station cache in data_cache/ written by the v2 run, i.e.
the same cleaned data snapshot. SHA-256 of every cache file goes into
manifest.json.

RUN (PowerShell, inside the High School Symposium folder)
    quick test (~2-5 min, throwaway):   $env:V3_TEST="1"; python streamtemp_pareto_analysis_v3.py
    real run   (~30 min):               $env:V3_TEST="0"; python streamtemp_pareto_analysis_v3.py
Outputs go to artifacts_CALENDAR_TEST/ (test) or artifacts_CALENDAR/ (real).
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
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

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
# Mode: V3_TEST=1 -> tiny throwaway smoke test. Anything else -> the real
# calendar-corrected run at the accepted paper's SUBMIT_MODE scope.
# This script deliberately ignores FAST_TEST_MODE / SUBMIT_MODE / SAME_DAY_MODE
# so a variable left over in your PowerShell window cannot change its scope.
# ---------------------------------------------------------------------------
V3_TEST = os.environ.get("V3_TEST", "0") == "1"
ARTIFACT_DIR = "artifacts_CALENDAR_TEST" if V3_TEST else "artifacts_CALENDAR"
assert ARTIFACT_DIR not in ("artifacts_SUBMIT", "artifacts"), "v3 must never overwrite v2 outputs"
os.makedirs(ARTIFACT_DIR, exist_ok=True)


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

if V3_TEST:
    print("*** V3_TEST is ON: tiny smoke test. Writing to ./artifacts_CALENDAR_TEST/ ***")
    print("*** These numbers are NOT usable in the paper. ***")
else:
    print("*** v3 CALENDAR-CORRECTED run at the accepted paper's SUBMIT scope. ***")
    print("*** Writing to ./artifacts_CALENDAR/ ***")

# ---------------------------------------------------------------------------
# Config (stations and study window identical to v2)
# ---------------------------------------------------------------------------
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
LOSO_ONLY_STATION = {
    "08279500": ("Rio Grande at Embudo, NM", "Southern Rockies snowmelt", None),
}

PARAM_WATERTEMP = "00010"
START_DATE = "2005-01-01"
END_DATE = "2025-12-31"
TEMP_MIN_PLAUSIBLE = -2.0
TEMP_MAX_PLAUSIBLE = 40.0

if V3_TEST:
    N_ROLLING_FOLDS = 1
    RANDOM_SEEDS = [42]
    BOOTSTRAP_N_REPLICATES = 50
    WARMUP_PREDICTIONS = 5
    TIMED_PREDICTIONS = 100
    N_CONFIGS_PER_FAMILY = 2
    GRU_MAX_EPOCHS = 3
else:  # identical to v2 SUBMIT_MODE
    N_ROLLING_FOLDS = 2
    RANDOM_SEEDS = [42, 43]
    BOOTSTRAP_N_REPLICATES = 1000
    WARMUP_PREDICTIONS = 100
    TIMED_PREDICTIONS = 2000
    N_CONFIGS_PER_FAMILY = 2
    GRU_MAX_EPOCHS = 40

ROLLING_FOLD_TEST_FRACTION = 0.15
GRU_VAL_FRACTION = 0.15
LAG_WINDOW = 14
BOOTSTRAP_BLOCK_LEN = 10   # consecutive retained ROWS (not guaranteed calendar days)

RIDGE_GRID = [{"alpha": a} for a in [0.01, 0.1, 1.0, 3.0, 10.0, 30.0]][:N_CONFIGS_PER_FAMILY]
RF_GRID = [
    {"n_estimators": 100, "max_depth": 5},
    {"n_estimators": 100, "max_depth": 10},
    {"n_estimators": 300, "max_depth": 5},
    {"n_estimators": 300, "max_depth": 10},
    {"n_estimators": 300, "max_depth": None},
    {"n_estimators": 600, "max_depth": None},
][:N_CONFIGS_PER_FAMILY]
GBM_GRID = [
    {"n_estimators": 100, "max_depth": 2, "learning_rate": 0.1},
    {"n_estimators": 100, "max_depth": 3, "learning_rate": 0.1},
    {"n_estimators": 300, "max_depth": 2, "learning_rate": 0.05},
    {"n_estimators": 300, "max_depth": 3, "learning_rate": 0.05},
    {"n_estimators": 300, "max_depth": 3, "learning_rate": 0.1},
    {"n_estimators": 600, "max_depth": 3, "learning_rate": 0.03},
][:N_CONFIGS_PER_FAMILY]
GRU_GRID = [
    {"hidden_size": 8, "num_layers": 1},
    {"hidden_size": 16, "num_layers": 1},
    {"hidden_size": 32, "num_layers": 1},
    {"hidden_size": 8, "num_layers": 2},
    {"hidden_size": 16, "num_layers": 2},
    {"hidden_size": 32, "num_layers": 2},
][:N_CONFIGS_PER_FAMILY]
for _g in (RIDGE_GRID, RF_GRID, GBM_GRID, GRU_GRID):
    assert len(_g) == N_CONFIGS_PER_FAMILY

GRU_PATIENCE = 10
GRU_BATCH_SIZE = 256
GRU_LR = 1e-3
GRU_GRAD_CLIP = 1.0

GRU_CV_STATION_RULE = (
    "pre-specified before any model fit: one main station from each of four "
    "hydroclimatic classes -- Southwest arid (09380000), Pacific NW maritime "
    "(14211720), Upper Midwest (05340500), Great Plains (06805500)")
GRU_CV_STATIONS = ["09380000", "14211720", "05340500", "06805500"]

TABULAR_FEATURES = ["lag_1", "lag_2", "lag_3", "lag_7", "roll_mean_7",
                    "roll_std_7", "doy_sin", "doy_cos"]
TARGET = "temp_c"
ONE_DAY = np.timedelta64(1, "D")


# ---------------------------------------------------------------------------
# Data acquisition (cache first; identical cleaning to v2 if a refetch is needed)
# ---------------------------------------------------------------------------
CACHE_DIR = "data_cache"
os.makedirs(CACHE_DIR, exist_ok=True)


def _cache_path(site_no):
    return os.path.join(CACHE_DIR, f"{site_no}_{START_DATE}_{END_DATE}.pkl")


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _select_watertemp_column(df, site_no):
    candidates = [c for c in df.columns
                  if PARAM_WATERTEMP in c and "Mean" in c and not c.endswith("_cd")]
    if not candidates:
        return None, []
    if len(candidates) == 1:
        return candidates[0], candidates
    counts = {c: df[c].notna().sum() for c in candidates}
    chosen = max(counts, key=counts.get)
    print(f"  NOTE ({site_no}): candidates {counts} -- selected '{chosen}'.")
    return chosen, candidates


def _nwis_get_record_with_retry(site_no, max_attempts=5, initial_delay_s=5, **kwargs):
    delay, last_exc = initial_delay_s, None
    for attempt in range(1, max_attempts + 1):
        try:
            return nwis.get_record(sites=site_no, **kwargs)
        except Exception as e:
            last_exc = e
            if attempt < max_attempts:
                print(f"  (network error {attempt}/{max_attempts} for {site_no}: {e} -- retry in {delay}s)")
                time.sleep(delay)
                delay *= 2
    raise last_exc


def fetch_site_data(site_dict, sample_accounting):
    frames = []
    for site_no, (description, region, regulated) in site_dict.items():
        print(f"\nLoading site {site_no} -- {description} ({region})")
        cpath = _cache_path(site_no)
        if os.path.exists(cpath):
            cached = pd.read_pickle(cpath)
            print(f"  (loaded {len(cached)} cleaned rows from cache {cpath})")
            sample_accounting.append({"site_no": site_no, "stage": "loaded_from_cache",
                                      "rows": len(cached)})
            frames.append(cached)
            continue
        print("  WARNING: no cache file -- fetching from USGS. This station's data "
              "may differ from the v2 snapshot; note this in the paper.")
        try:
            df = _nwis_get_record_with_retry(site_no, service="dv", start=START_DATE,
                                             end=END_DATE, parameterCd=PARAM_WATERTEMP)
        except Exception as e:
            print(f"  WARNING: fetch failed for {site_no} ({e}) -- skipping.")
            sample_accounting.append({"site_no": site_no, "stage": "fetch_failed", "rows": 0})
            continue
        value_col, _ = _select_watertemp_column(df, site_no)
        if df.empty or value_col is None:
            print(f"  WARNING: no usable water-temperature data for {site_no} -- skipping.")
            continue
        df = df.reset_index().rename(columns={"datetime": "date", value_col: "temp_c"})
        df = df[["date", "temp_c"]].copy()
        df["site_no"] = site_no
        df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
        df = df.dropna(subset=["temp_c"])
        df = df[(df["temp_c"] >= TEMP_MIN_PLAUSIBLE) & (df["temp_c"] <= TEMP_MAX_PLAUSIBLE)]
        sample_accounting.append({"site_no": site_no, "stage": "fetched_fresh", "rows": len(df)})
        frames.append(df)
    if not frames:
        return pd.DataFrame(columns=["date", "temp_c", "site_no"])
    return pd.concat(frames, ignore_index=True).sort_values(["site_no", "date"])


# ---------------------------------------------------------------------------
# NEW: calendar-aware features + gap audit of the v2 row-position features
# ---------------------------------------------------------------------------

def engineer_calendar_features(df, audit_rows, role):
    out = []
    for site_no, g in df.groupby("site_no"):
        g = g.copy()
        g["date"] = pd.to_datetime(g["date"]).dt.normalize()
        g = g.sort_values("date")
        n_dup = int(g["date"].duplicated().sum())
        g = g.drop_duplicates("date", keep="first")
        d = g["date"].values
        n = len(d)

        # --- audit: what v2's row-position construction actually did -------
        # v2 scored rows i >= 7 (lag_7 and the shifted 7-row window need 7
        # earlier rows). For each such row, check whether the row offsets
        # equal the intended calendar offsets.
        idx = np.arange(7, n)
        n_v2 = len(idx)
        lag1_bad = int(((d[idx] - d[idx - 1]) != ONE_DAY).sum()) if n_v2 else 0
        win7_bad = int(((d[idx] - d[idx - 7]) != 7 * ONE_DAY).sum()) if n_v2 else 0
        idx365 = np.arange(365, n)
        lag365_bad = int(((d[idx365] - d[idx365 - 365]) != 365 * ONE_DAY).sum()) if len(idx365) else 0
        idx14 = np.arange(LAG_WINDOW, n)
        gru_bad = int(((d[idx14] - d[idx14 - LAG_WINDOW]) != LAG_WINDOW * ONE_DAY).sum()) if len(idx14) else 0

        # --- calendar construction ----------------------------------------
        s = g.set_index("date")["temp_c"]
        full = s.asfreq("D")                      # complete daily calendar, NaN on missing days
        f = pd.DataFrame({"temp_c": full})
        for k in (1, 2, 3, 7):
            f[f"lag_{k}"] = full.shift(k)         # exactly k calendar days earlier
        f["lag_365"] = full.shift(365)            # exactly 365 calendar days earlier
        prev = full.shift(1)
        f["roll_mean_7"] = prev.rolling(7, min_periods=7).mean()   # needs all 7 prior days
        f["roll_std_7"] = prev.rolling(7, min_periods=7).std()
        f.index.name = "date"
        f = f.reset_index()
        f["site_no"] = site_no
        n_cal_days = len(f)
        f = f[f["temp_c"].notna()]                # never score a missing target
        f = f.dropna(subset=["lag_1", "lag_2", "lag_3", "lag_7", "roll_mean_7", "roll_std_7"]).copy()
        doy = f["date"].dt.dayofyear
        f["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
        f["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
        out.append(f)

        gaps = np.diff(d) / ONE_DAY if n > 1 else np.array([1.0])
        audit_rows.append({
            "site_no": site_no, "role": role,
            "first_date": str(pd.Timestamp(d[0]).date()) if n else "",
            "last_date": str(pd.Timestamp(d[-1]).date()) if n else "",
            "observed_days": n, "calendar_days_in_span": n_cal_days,
            "missing_days": n_cal_days - n,
            "completeness_pct": round(100.0 * n / n_cal_days, 2) if n_cal_days else 0.0,
            "n_gaps": int((gaps > 1).sum()), "max_gap_days": int(gaps.max() - 1) if len(gaps) else 0,
            "duplicate_dates_dropped": n_dup,
            "v2_scored_rows": n_v2,
            "v2_rows_lag1_not_previous_day": lag1_bad,
            "v2_rows_7day_window_not_7_days": win7_bad,
            "v2_pct_rows_with_wrong_features": round(100.0 * win7_bad / n_v2, 2) if n_v2 else 0.0,
            "v2_rows_lag365_not_365_days": lag365_bad,
            "v2_gru_windows_not_14_days": gru_bad,
            "v3_valid_rows": len(f),
            "v3_rows_lost_vs_v2": n_v2 - len(f),
        })
    if not out:
        return pd.DataFrame()
    res = pd.concat(out, ignore_index=True).sort_values(["site_no", "date"]).reset_index(drop=True)
    return res


# ---------------------------------------------------------------------------
# Folds (unchanged from v2)
# ---------------------------------------------------------------------------

def make_rolling_folds(station_df, n_folds=N_ROLLING_FOLDS, test_fraction=ROLLING_FOLD_TEST_FRACTION):
    station_df = station_df.sort_values("date")
    start, end = station_df["date"].min(), station_df["date"].max()
    total_days = (end - start).days
    test_window_days = int(total_days * test_fraction)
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
            print(f"    fold {k} skipped: train={len(train)} test={len(test)} below minimum")
            continue
        folds.append((train, test, cutoff))
    return folds


# ---------------------------------------------------------------------------
# GRU (model unchanged from v2; window rule now calendar-checked)
# ---------------------------------------------------------------------------

class TempGRU(nn.Module):
    def __init__(self, hidden_size=16, num_layers=1):
        super().__init__()
        self.gru = nn.GRU(input_size=1, hidden_size=hidden_size, num_layers=num_layers,
                          batch_first=True, dropout=0.1 if num_layers > 1 else 0.0)
        self.head = nn.Linear(hidden_size, 1)
        self.register_buffer("y_mu", torch.zeros(1))
        self.register_buffer("y_sd", torch.ones(1))

    def set_target_scaler(self, y_train):
        mu, sd = float(np.mean(y_train)), float(np.std(y_train))
        self.y_mu.fill_(mu)
        self.y_sd.fill_(sd if sd > 1e-8 else 1.0)

    def forward(self, x):
        out, _ = self.gru(x)
        z = self.head(out[:, -1, :]).squeeze(-1)
        return z * self.y_sd + self.y_mu


def build_sequences_single_station(g, cutoff, lag_window=LAG_WINDOW):
    """Windows of `lag_window` rows -> next row. v3 accepts a window only if
    rows i-lag_window .. i are lag_window+1 CONSECUTIVE calendar days (dates
    are unique and sorted, so an exact span check is sufficient). Returns
    train X/y/dates and test X/y/dates."""
    g = g.sort_values("date")
    series = g["temp_c"].values
    dates = g["date"].values
    trX, trY, trD, teX, teY, teD = [], [], [], [], [], []
    for i in range(lag_window, len(series)):
        if dates[i] - dates[i - lag_window] != lag_window * ONE_DAY:
            continue
        window, target, td = series[i - lag_window:i], series[i], dates[i]
        if td < cutoff:
            trX.append(window); trY.append(target); trD.append(td)
        elif dates[i - lag_window] >= cutoff:
            teX.append(window); teY.append(target); teD.append(td)
    return (np.array(trX), np.array(trY), np.array(trD),
            np.array(teX), np.array(teY), np.array(teD))


def temporal_train_val_split(X, y, dates, val_fraction=GRU_VAL_FRACTION):
    order = np.argsort(dates)
    X, y = X[order], y[order]
    val_start = int(len(X) * (1 - val_fraction))
    return X[:val_start], y[:val_start], X[val_start:], y[val_start:]


def standardize(X_train, *others):
    mu, sigma = X_train.mean(), X_train.std()
    sigma = sigma if sigma > 1e-8 else 1.0
    return [(X_train - mu) / sigma] + [(o - mu) / sigma for o in others], (mu, sigma)


def train_gru_config(hidden_size, num_layers, X_train, y_train, X_val, y_val, seed):
    torch.manual_seed(seed)
    model = TempGRU(hidden_size=hidden_size, num_layers=num_layers)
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
            best_val, stale = va_loss, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            stale += 1
            if stale >= GRU_PATIENCE:
                break
    model.load_state_dict(best_state)
    return model, best_val, history


# ---------------------------------------------------------------------------
# Baselines, metrics, bootstrap
# ---------------------------------------------------------------------------

def seasonal_persistence_predict(df_subset):
    pred = df_subset["lag_365"].copy()
    fallback_mask = pred.isna()
    pred[fallback_mask] = df_subset.loc[fallback_mask, "lag_1"]
    return pred, int(fallback_mask.sum())


def rmse(y_true, y_pred):
    return float(np.sqrt(mean_squared_error(y_true, y_pred)))


def evaluate_all(y_true, y_pred, label=""):
    r2, rm, mae = r2_score(y_true, y_pred), rmse(y_true, y_pred), mean_absolute_error(y_true, y_pred)
    print(f"  {label:34s} R^2={r2:7.4f}  RMSE={rm:6.3f} degC  MAE={mae:6.3f} degC  n={len(y_true)}")
    return {"label": label, "r2": r2, "rmse": rm, "mae": mae, "n_test": int(len(y_true))}


def favors(ci_low, ci_high):
    if ci_high < 0:
        return "A"
    if ci_low > 0:
        return "B"
    return "NS"


def moving_block_bootstrap_rmse_diff(resid_a, resid_b, block_len=BOOTSTRAP_BLOCK_LEN,
                                     n_replicates=BOOTSTRAP_N_REPLICATES, seed=0):
    resid_a, resid_b = np.asarray(resid_a, float), np.asarray(resid_b, float)
    assert len(resid_a) == len(resid_b), "residual arrays must be paired"
    n = len(resid_a)
    if n < block_len * 2:
        return None
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / block_len))
    max_start = n - block_len
    diffs = np.empty(n_replicates)
    for r in range(n_replicates):
        starts = rng.integers(0, max_start + 1, size=n_blocks)
        idx = np.concatenate([np.arange(s, s + block_len) for s in starts])[:n]
        diffs[r] = np.sqrt(np.mean(resid_a[idx] ** 2)) - np.sqrt(np.mean(resid_b[idx] ** 2))
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return {"mean_diff": float(np.mean(diffs)), "ci_low": float(lo), "ci_high": float(hi),
            "n_replicates": n_replicates, "block_len": block_len, "n_rows": n,
            "significant": bool(lo > 0 or hi < 0), "favors": favors(lo, hi)}


# ---------------------------------------------------------------------------
# Efficiency profiling (unchanged from v2)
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


def profile_model_efficiency(model_name, predict_one_fn, n_available, train_time_s, size_kb, units):
    n_timed = min(TIMED_PREDICTIONS, max(n_available, 1) * 50)
    tracemalloc.start()
    times = _time_predictions(lambda i: predict_one_fn(i % max(1, n_available)), WARMUP_PREDICTIONS, n_timed)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    res = {"model": model_name, "train_time_s": train_time_s, "size_kb": size_kb,
           "params_or_nodes": units,
           "latency_mean_ms": float(np.mean(times)), "latency_median_ms": float(np.median(times)),
           "latency_p95_ms": float(np.percentile(times, 95)),
           "peak_memory_kb_traced": peak / 1024.0,
           "n_timed_predictions": n_timed, "n_warmup_predictions": WARMUP_PREDICTIONS}
    print(f"  {model_name:40s} train={train_time_s:8.2f}s size={size_kb:9.1f}KB "
          f"lat mean/med/p95={res['latency_mean_ms']:.4f}/{res['latency_median_ms']:.4f}/"
          f"{res['latency_p95_ms']:.4f} ms")
    return res


def pareto_flags(df, rmse_col, lat_col="latency_mean_ms"):
    r, l = df[rmse_col].to_numpy(float), df[lat_col].to_numpy(float)
    dom = np.zeros(len(df), dtype=bool)
    for i in range(len(df)):
        for j in range(len(df)):
            if i != j and r[j] <= r[i] and l[j] <= l[i] and (r[j] < r[i] or l[j] < l[i]):
                dom[i] = True
                break
    return ~dom


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------

def write_manifest():
    with open(os.path.abspath(__file__), "rb") as f:
        script_hash = hashlib.sha256(f.read()).hexdigest()
    v2_path = "streamtemp_pareto_analysis_v2.py"
    v2_hash = _sha256(v2_path) if os.path.exists(v2_path) else "not found"
    try:
        freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"],
                                capture_output=True, text=True, timeout=60).stdout
    except Exception as e:
        freeze = f"(pip freeze failed: {e})"
    with open(os.path.join(ARTIFACT_DIR, "requirements_frozen.txt"), "w") as f:
        f.write(freeze)
    cache = {}
    for sid in list(MAIN_STATIONS) + list(LOSO_ONLY_STATION):
        p = _cache_path(sid)
        cache[sid] = {"file": p, "sha256": _sha256(p) if os.path.exists(p) else "MISSING",
                      "modified_utc": (datetime.utcfromtimestamp(os.path.getmtime(p)).isoformat()
                                       if os.path.exists(p) else None)}
    manifest = {
        "generated_at_utc": datetime.utcnow().isoformat(),
        "run_mode": "V3_TEST (throwaway)" if V3_TEST else "V3_CALENDAR at SUBMIT scope (real numbers)",
        "script": "streamtemp_pareto_analysis_v3.py", "script_sha256": script_hash,
        "derived_from_v2_sha256": v2_hash,
        "python_version": platform.python_version(), "platform": platform.platform(),
        "main_stations": MAIN_STATIONS, "loso_only_station": LOSO_ONLY_STATION,
        "start_date": START_DATE, "end_date": END_DATE,
        "data_cache_files": cache,
        "feature_construction": ("calendar: each station reindexed to a complete daily calendar; "
                                 "lag_k = value k calendar days earlier; 7-day rolling mean/std "
                                 "require all 7 previous days; lag_365 = 365 days earlier; targets "
                                 "with any missing required input are excluded; no imputation"),
        "gru_window_rule": f"{LAG_WINDOW} consecutive calendar days ending the day before the target",
        "bootstrap_block_meaning": f"{BOOTSTRAP_BLOCK_LEN} consecutive retained rows",
        "bootstrap_uses_seed": RANDOM_SEEDS[0],
        "random_seeds": RANDOM_SEEDS, "n_rolling_folds": N_ROLLING_FOLDS,
        "bootstrap_n_replicates": BOOTSTRAP_N_REPLICATES,
        "timed_predictions": TIMED_PREDICTIONS, "warmup_predictions": WARMUP_PREDICTIONS,
        "ridge_grid": RIDGE_GRID, "rf_grid": RF_GRID, "gbm_grid": GBM_GRID, "gru_grid": GRU_GRID,
        "gru_max_epochs": GRU_MAX_EPOCHS, "gru_patience": GRU_PATIENCE, "lag_window": LAG_WINDOW,
        "rolling_fold_test_fraction": ROLLING_FOLD_TEST_FRACTION,
        "gru_cv_stations": GRU_CV_STATIONS, "gru_cv_station_rule": GRU_CV_STATION_RULE,
        "tabular_features": TABULAR_FEATURES,
        "latency_protocol": ("single-threaded single-row prediction on a pre-extracted NumPy "
                             "array; warm-up discarded; desktop-CPU proxy, not embedded hardware"),
    }
    with open(os.path.join(ARTIFACT_DIR, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2, default=str)
    print(f"Wrote {ARTIFACT_DIR}/manifest.json, requirements_frozen.txt")
    missing = [k for k, v in cache.items() if v["sha256"] == "MISSING"]
    if missing:
        print(f"  WARNING: no cache for {missing}; those stations will be re-fetched from USGS.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print(f"=== streamtemp_pareto_analysis_v3.py run started {datetime.utcnow().isoformat()} UTC ===")
    write_manifest()
    sample_accounting, audit_rows = [], []

    print("\n" + "=" * 70 + "\nSTEP 1: load cleaned data (same snapshot as v2)\n" + "=" * 70)
    main_raw = fetch_site_data(MAIN_STATIONS, sample_accounting)
    loso_raw = fetch_site_data(LOSO_ONLY_STATION, sample_accounting)
    if main_raw.empty:
        print("FATAL: no data for any main station.")
        sys.exit(1)

    print("\n" + "=" * 70 + "\nSTEP 2: CALENDAR features + gap audit\n" + "=" * 70)
    main_feat = engineer_calendar_features(main_raw, audit_rows, "main")
    loso_feat = engineer_calendar_features(loso_raw, audit_rows, "LOSO-only") if not loso_raw.empty else pd.DataFrame()
    audit = pd.DataFrame(audit_rows)
    audit.to_csv(os.path.join(ARTIFACT_DIR, "gap_audit.csv"), index=False)
    print(audit[["site_no", "role", "completeness_pct", "v2_scored_rows",
                 "v2_rows_7day_window_not_7_days", "v2_pct_rows_with_wrong_features",
                 "v3_valid_rows"]].to_string(index=False))
    m = audit[audit["role"] == "main"]
    if len(m):
        tot_v2, tot_bad = int(m["v2_scored_rows"].sum()), int(m["v2_rows_7day_window_not_7_days"].sum())
        print(f"\nACROSS 8 MAIN STATIONS: {tot_bad} of {tot_v2} v2-scored rows "
              f"({100.0 * tot_bad / max(tot_v2, 1):.2f}%) had a 7-day lag window that was not 7 calendar days.")
        print(f"v3 keeps {int(m['v3_valid_rows'].sum())} calendar-valid rows.")
    print(f"Wrote {ARTIFACT_DIR}/gap_audit.csv")

    print("\n" + "=" * 70 + "\nSTEP 3: WITHIN-STATION rolling-origin CV\n" + "=" * 70)
    within_rows, bootstrap_rows, pred_records = [], [], []

    for site_no, g in main_feat.groupby("site_no"):
        desc, region, regulated = MAIN_STATIONS[site_no]
        print(f"\n--- Station {site_no} ({desc}) ---")
        folds = make_rolling_folds(g)
        print(f"  {len(folds)} rolling-origin folds constructed.")
        for fold_idx, (train, test, cutoff) in enumerate(folds):
            print(f"  Fold {fold_idx}: cutoff={cutoff.date()} train={len(train)} test={len(test)}")
            sample_accounting.append({"site_no": site_no, "stage": f"fold_{fold_idx}",
                                      "train_rows": len(train), "test_rows": len(test),
                                      "cutoff": str(cutoff.date())})
            X_train, y_train = train[TABULAR_FEATURES], train[TARGET]
            X_test, y_test = test[TABULAR_FEATURES], test[TARGET]
            test_dates = test["date"].values
            fold_preds = {"Naive Persistence": test["lag_1"].values}
            seas_pred, n_fb = seasonal_persistence_predict(test)
            fold_preds["Seasonal Persistence"] = seas_pred.values
            if n_fb:
                print(f"    (seasonal persistence used lag_1 fallback for {n_fb} rows)")

            val_cut = train["date"].quantile(0.85)
            tr_inner, val_inner = train[train["date"] < val_cut], train[train["date"] >= val_cut]

            def _tuned(ctor, grid):
                best_cfg, best_v = None, float("inf")
                for cfg in grid:
                    mm = ctor(cfg).fit(tr_inner[TABULAR_FEATURES], tr_inner[TARGET])
                    v = rmse(val_inner[TARGET], mm.predict(val_inner[TABULAR_FEATURES]))
                    if v < best_v:
                        best_v, best_cfg = v, cfg
                return ctor(best_cfg).fit(X_train, y_train)

            gru_data = None
            if site_no in GRU_CV_STATIONS:
                fold_window = pd.concat([train, test]).sort_values("date")
                gtr_X, gtr_y, gtr_d, gte_X, gte_y, gte_d = build_sequences_single_station(fold_window, cutoff)
                if len(gtr_X) > 50 and len(gte_X) > 10:
                    gtr_X2, gtr_y2, gval_X, gval_y = temporal_train_val_split(gtr_X, gtr_y, gtr_d)
                    (gtr_X2, gval_X, gte_X_s), _ = standardize(gtr_X2, gval_X, gte_X)
                    gru_data = (gtr_X2, gtr_y2, gval_X, gval_y, gte_X_s, gte_y, gte_d)
                else:
                    print(f"    GRU skipped: only {len(gtr_X)} train / {len(gte_X)} test calendar-valid windows")

            for seed in RANDOM_SEEDS:
                fold_preds[f"Ridge(seed={seed})"] = _tuned(lambda c: Ridge(**c), RIDGE_GRID).predict(X_test)
                fold_preds[f"RandomForest(seed={seed})"] = _tuned(
                    lambda c: RandomForestRegressor(random_state=seed, n_jobs=-1, **c), RF_GRID).predict(X_test)
                fold_preds[f"GBM(seed={seed})"] = _tuned(
                    lambda c: GradientBoostingRegressor(random_state=seed, **c), GBM_GRID).predict(X_test)
                if gru_data is not None:
                    gtr_X2, gtr_y2, gval_X, gval_y, gte_X_s, gte_y, gte_d = gru_data
                    best_gru, best_v = None, float("inf")
                    for cfg in GRU_GRID:
                        mdl, vl, _ = train_gru_config(cfg["hidden_size"], cfg["num_layers"],
                                                      gtr_X2, gtr_y2, gval_X, gval_y, seed)
                        if vl < best_v:
                            best_v, best_gru = vl, mdl
                    with torch.no_grad():
                        gp = best_gru(torch.tensor(gte_X_s, dtype=torch.float32).unsqueeze(-1)).numpy()
                    fold_preds[f"GRU(seed={seed})"] = (gp, gte_y, gte_d)

            for name, pred in fold_preds.items():
                if name.startswith("GRU"):
                    pv, yv, dv = pred
                    row = evaluate_all(yv, pv, label=f"{site_no} fold{fold_idx} {name}")
                    pred_records.append(pd.DataFrame({"site_no": site_no, "fold": fold_idx, "model": name,
                                                      "date": dv, "y": yv, "pred": np.ravel(pv)}))
                else:
                    row = evaluate_all(y_test, pred, label=f"{site_no} fold{fold_idx} {name}")
                    pred_records.append(pd.DataFrame({"site_no": site_no, "fold": fold_idx, "model": name,
                                                      "date": test_dates, "y": y_test.values,
                                                      "pred": np.asarray(pred, float)}))
                row.update({"site_no": site_no, "region": region, "fold": fold_idx, "regulated": regulated})
                within_rows.append(row)

            s0 = RANDOM_SEEDS[0]
            yv_ = y_test.values
            resid = {
                "Ridge": yv_ - fold_preds[f"Ridge(seed={s0})"],
                "RandomForest": yv_ - fold_preds[f"RandomForest(seed={s0})"],
                "GBM": yv_ - fold_preds[f"GBM(seed={s0})"],
                "NaivePersistence": yv_ - fold_preds["Naive Persistence"],
                "SeasonalPersistence": yv_ - np.asarray(fold_preds["Seasonal Persistence"], float),
            }
            pairs = [("Ridge", resid["Ridge"], "NaivePersistence", resid["NaivePersistence"]),
                     ("RandomForest", resid["RandomForest"], "NaivePersistence", resid["NaivePersistence"]),
                     ("GBM", resid["GBM"], "NaivePersistence", resid["NaivePersistence"]),
                     ("SeasonalPersistence", resid["SeasonalPersistence"], "NaivePersistence", resid["NaivePersistence"]),
                     ("RandomForest", resid["RandomForest"], "Ridge", resid["Ridge"]),
                     ("GBM", resid["GBM"], "Ridge", resid["Ridge"]),
                     ("RandomForest", resid["RandomForest"], "GBM", resid["GBM"])]
            gk = f"GRU(seed={s0})"
            if gk in fold_preds:
                gp, gy, gd = fold_preds[gk]
                naive_by_date = pd.Series(resid["NaivePersistence"], index=pd.to_datetime(test_dates))
                naive_aligned = naive_by_date.reindex(pd.to_datetime(gd)).to_numpy(float)
                if np.isnan(naive_aligned).any():
                    print("    WARNING: GRU dates not all in tabular test rows; GRU bootstrap skipped")
                else:
                    pairs.append(("GRU", np.asarray(gy, float) - np.ravel(gp),
                                  "NaivePersistence_GRUaligned", naive_aligned))
            for la, ra, lb, rb in pairs:
                bs = moving_block_bootstrap_rmse_diff(ra, rb, seed=fold_idx)
                if bs:
                    bs.update({"site_no": site_no, "fold": fold_idx, "model_a": la, "model_b": lb})
                    bootstrap_rows.append(bs)

    within_df = pd.DataFrame(within_rows)
    within_df.to_csv(os.path.join(ARTIFACT_DIR, "per_station_results.csv"), index=False)
    if pred_records:
        pd.concat(pred_records, ignore_index=True).to_csv(
            os.path.join(ARTIFACT_DIR, "within_station_predictions.csv"), index=False)
    boot_df = pd.DataFrame(bootstrap_rows)
    boot_df.to_csv(os.path.join(ARTIFACT_DIR, "bootstrap_ci_results.csv"), index=False)
    if len(boot_df):
        sig_sum = (boot_df.groupby(["model_a", "model_b"], sort=False)["favors"]
                   .value_counts().unstack(fill_value=0)
                   .reindex(columns=["A", "B", "NS"], fill_value=0)
                   .rename(columns={"A": "wins_a", "B": "wins_b", "NS": "not_significant"})
                   .reset_index())
        sig_sum.to_csv(os.path.join(ARTIFACT_DIR, "bootstrap_signed_summary.csv"), index=False)
        print("\nSigned bootstrap summary (A = model_a better):")
        print(sig_sum.to_string(index=False))

    summary_rows = []
    if not within_df.empty:
        for model_name, sub in within_df.groupby(within_df["label"].str.extract(r"\d+ fold\d+ (.+)$")[0]):
            micro = float(np.sqrt((sub["n_test"] * sub["rmse"] ** 2).sum() / sub["n_test"].sum()))
            per_st = sub.groupby("site_no")["rmse"].mean()
            summary_rows.append({"model": model_name, "micro_rmse": micro, "macro_rmse": per_st.mean(),
                                 "worst_station_rmse": per_st.max(),
                                 "n_stations": int(sub["site_no"].nunique()),
                                 "n_rows_scored": int(sub["n_test"].sum())})
            print(f"  {model_name:26s} micro={micro:.3f} macro={per_st.mean():.3f} worst={per_st.max():.3f}")
    pd.DataFrame(summary_rows).to_csv(os.path.join(ARTIFACT_DIR, "micro_macro_worst_summary.csv"), index=False)

    print("\n" + "=" * 70 + "\nSTEP 4: LEAVE-ONE-STATION-OUT\n" + "=" * 70)
    loso_rows = []
    site_list = [s for s in MAIN_STATIONS if s in set(main_feat["site_no"])]
    for held_out in site_list + (["RIO_GRANDE"] if not loso_feat.empty else []):
        if held_out == "RIO_GRANDE":
            train_sites, test_df, label = site_list, loso_feat, list(LOSO_ONLY_STATION)[0]
        else:
            train_sites = [s for s in site_list if s != held_out]
            test_df, label = main_feat[main_feat["site_no"] == held_out], held_out
        train_df = main_feat[main_feat["site_no"].isin(train_sites)]
        if train_df.empty or test_df.empty:
            continue
        print(f"\n--- LOSO: held out {label}, trained on {len(train_sites)} stations, test rows={len(test_df)} ---")
        X_train, y_train = train_df[TABULAR_FEATURES], train_df[TARGET]
        X_test, y_test = test_df[TABULAR_FEATURES], test_df[TARGET]
        val_cut = train_df["date"].quantile(0.85)
        tr_inner, val_inner = train_df[train_df["date"] < val_cut], train_df[train_df["date"] >= val_cut]

        def _tune(ctor, grid):
            best_cfg, best_v = None, float("inf")
            for cfg in grid:
                mm = ctor(cfg).fit(tr_inner[TABULAR_FEATURES], tr_inner[TARGET])
                v = rmse(val_inner[TARGET], mm.predict(val_inner[TABULAR_FEATURES]))
                if v < best_v:
                    best_v, best_cfg = v, cfg
            return ctor(best_cfg).fit(X_train, y_train), best_cfg

        s0 = RANDOM_SEEDS[0]
        lm = {}
        mdl, cfg = _tune(lambda c: Ridge(**c), RIDGE_GRID); lm["Ridge"] = (mdl.predict(X_test), cfg)
        mdl, cfg = _tune(lambda c: RandomForestRegressor(random_state=s0, n_jobs=-1, **c), RF_GRID)
        lm["RandomForest"] = (mdl.predict(X_test), cfg)
        mdl, cfg = _tune(lambda c: GradientBoostingRegressor(random_state=s0, **c), GBM_GRID)
        lm["GBM"] = (mdl.predict(X_test), cfg)
        lm["Naive"] = (test_df["lag_1"].values, {})
        sp, sfb = seasonal_persistence_predict(test_df)
        lm["Seasonal"] = (sp.values, {"lag1_fallback_rows": sfb})
        for mname, (pred, cfg) in lm.items():
            row = evaluate_all(y_test, pred, label=f"LOSO {label} {mname}")
            row.update({"held_out_station": label, "model": mname, "selected_config": str(cfg),
                        "n_train_stations": len(train_sites)})
            loso_rows.append(row)
    pd.DataFrame(loso_rows).to_csv(os.path.join(ARTIFACT_DIR, "loso_results.csv"), index=False)

    print("\n" + "=" * 70 + "\nSTEP 5: pooled benchmark, cost, Pareto (full-row AND matched-row)\n" + "=" * 70)
    all_sorted = main_feat.sort_values("date")
    cutoff_global = all_sorted["date"].quantile(0.80)
    tr = all_sorted[all_sorted["date"] < cutoff_global]
    te = all_sorted[all_sorted["date"] >= cutoff_global].reset_index(drop=True)
    Xtr, ytr = tr[TABULAR_FEATURES], tr[TARGET]
    Xte, yte = te[TABULAR_FEATURES], te[TARGET]
    yte_np = yte.to_numpy(float)
    sel_cut = tr["date"].quantile(0.85)
    tr_in, val_in = tr[tr["date"] < sel_cut], tr[tr["date"] >= sel_cut]
    Xtr_in, ytr_in = tr_in[TABULAR_FEATURES], tr_in[TARGET]
    Xval_in, yval_in = val_in[TABULAR_FEATURES], val_in[TARGET]
    Xte_np = np.ascontiguousarray(Xte.to_numpy(dtype=np.float64))
    s0 = RANDOM_SEEDS[0]

    pareto_rows, full_preds = [], {}

    def _disk_kb(obj):
        with tempfile.NamedTemporaryFile(suffix=".joblib", delete=False) as f:
            name = f.name
        try:
            joblib.dump(obj, name)
            return os.path.getsize(name) / 1024.0
        finally:
            os.unlink(name)

    def record(family, cfg, test_rmse, val_rmse, predict_one, n_rows, train_t, size_kb, units):
        eff = profile_model_efficiency(f"{family} {cfg}", predict_one, n_rows, train_t, size_kb, units)
        row = {"model": family, "config": str(cfg), "rmse": test_rmse, "val_rmse": val_rmse}
        row.update({k: v for k, v in eff.items() if k != "model"})
        pareto_rows.append(row)

    naive_vals = te["lag_1"].to_numpy(float)
    full_preds[("Naive Persistence", "{}")] = naive_vals
    record("Naive Persistence", {}, rmse(yte, naive_vals), rmse(yval_in, val_in["lag_1"]),
           lambda i: naive_vals[i], len(Xte_np), 0.0, 0.0, 0)
    sp, sfb = seasonal_persistence_predict(te)
    seas_vals = sp.to_numpy(float)
    spv, _ = seasonal_persistence_predict(val_in)
    full_preds[("Seasonal Persistence", "{}")] = seas_vals
    print(f"  (seasonal persistence fell back to lag_1 for {sfb} of {len(seas_vals)} pooled test rows)")
    record("Seasonal Persistence", {}, rmse(yte, seas_vals), rmse(yval_in, spv),
           lambda i: seas_vals[i], len(seas_vals), 0.0, 0.0, 0)

    tabular_families = [
        ("Ridge", RIDGE_GRID, lambda c: Ridge(**c), lambda m: m.coef_.size + 1),
        ("RandomForest", RF_GRID, lambda c: RandomForestRegressor(random_state=s0, n_jobs=1, **c),
         lambda m: int(sum(t.tree_.node_count for t in m.estimators_))),
        ("GBM", GBM_GRID, lambda c: GradientBoostingRegressor(random_state=s0, **c),
         lambda m: int(sum(e.tree_.node_count for e in m.estimators_.ravel()))),
    ]
    for family, grid, ctor, unit_fn in tabular_families:
        for cfg in grid:
            t0 = time.perf_counter()
            mdl = ctor(cfg).fit(Xtr, ytr)
            train_t = time.perf_counter() - t0
            p = mdl.predict(Xte)
            full_preds[(family, str(cfg))] = np.asarray(p, float)
            val_r = rmse(yval_in, ctor(cfg).fit(Xtr_in, ytr_in).predict(Xval_in))
            record(family, cfg, rmse(yte, p), val_r, lambda i, _m=mdl: _m.predict(Xte_np[i:i + 1]),
                   len(Xte_np), train_t, _disk_kb(mdl), unit_fn(mdl))

    trX, trY, trD, teX, teY, keys = [], [], [], [], [], []
    for site_no, g in all_sorted.groupby("site_no"):
        a, b, c, d, e, dd = build_sequences_single_station(g, cutoff_global)
        if len(a):
            trX.append(a); trY.append(b); trD.append(c)
        if len(d):
            teX.append(d); teY.append(e)
            keys.append(pd.DataFrame({"site_no": site_no, "date": pd.to_datetime(dd)}))
    gtr_X, gtr_y, gtr_dates = np.concatenate(trX), np.concatenate(trY), np.concatenate(trD)
    gte_X, gte_y = np.concatenate(teX), np.concatenate(teY)
    gru_keys = pd.concat(keys, ignore_index=True)
    gtr_X2, gtr_y2, gval_X, gval_y = temporal_train_val_split(gtr_X, gtr_y, gtr_dates)
    (gtr_X2, gval_X, gte_X_s), _ = standardize(gtr_X2, gval_X, gte_X)
    Xt_full = torch.tensor(gte_X_s, dtype=torch.float32).unsqueeze(-1)

    # Map every GRU target to its row in the tabular test set.
    te_keys = te[["site_no", "date"]].copy()
    te_keys["date"] = pd.to_datetime(te_keys["date"])
    te_keys["row"] = np.arange(len(te_keys))
    gmap = gru_keys.merge(te_keys, on=["site_no", "date"], how="left")
    if gmap["row"].isna().any():
        print(f"  WARNING: {int(gmap['row'].isna().sum())} GRU targets not in the tabular test set; "
              f"matched comparison uses the intersection only.")
    ok = gmap["row"].notna().to_numpy()
    match_rows = gmap.loc[ok, "row"].astype(int).to_numpy()
    print(f"  Pooled test rows: tabular={len(te)}, GRU-eligible={len(gru_keys)}, matched={len(match_rows)}")

    gru_curves = []
    for cfg in GRU_GRID:
        t0 = time.perf_counter()
        mdl, val_loss, history = train_gru_config(cfg["hidden_size"], cfg["num_layers"],
                                                  gtr_X2, gtr_y2, gval_X, gval_y, s0)
        train_t = time.perf_counter() - t0
        with torch.no_grad():
            pred = mdl(Xt_full).numpy()
        full_preds[("GRU", str(cfg))] = ("gru", pred)
        with tempfile.NamedTemporaryFile(suffix=".pt", delete=False) as f:
            tmp_pt = f.name
        torch.save(mdl.state_dict(), tmp_pt)
        size_kb = os.path.getsize(tmp_pt) / 1024.0
        os.unlink(tmp_pt)
        n_params = sum(pm.numel() for pm in mdl.parameters())

        def _gru_one(i, _m=mdl):
            with torch.no_grad():
                _m(Xt_full[i:i + 1])

        record("GRU", cfg, rmse(gte_y, pred), float(np.sqrt(val_loss)), _gru_one, len(gte_X_s),
               train_t, size_kb, n_params)
        gru_curves.append((cfg, history, float(val_loss)))

    best_cfg, best_hist, _ = gru_curves[int(np.argmin([c[2] for c in gru_curves]))]
    plt.figure(figsize=(6, 3.5))
    plt.plot([h[0] for h in best_hist], [h[1] for h in best_hist], label="train MSE")
    plt.plot([h[0] for h in best_hist], [h[2] for h in best_hist], label="val MSE")
    plt.xlabel("Epoch"); plt.ylabel("MSE (degC^2)"); plt.title(f"Best GRU config {best_cfg}")
    plt.legend(); plt.tight_layout()
    plt.savefig(os.path.join(ARTIFACT_DIR, "gru_training_curves.png"), dpi=200)
    plt.close()

    # Matched-row RMSE: every configuration scored on the SAME GRU-eligible targets.
    merged = pd.DataFrame(pareto_rows)
    matched_rmse = []
    for _, r in merged.iterrows():
        p = full_preds[(r["model"], r["config"])]
        if isinstance(p, tuple):
            matched_rmse.append(rmse(gte_y[ok], np.ravel(p[1])[ok]))
        else:
            matched_rmse.append(rmse(yte_np[match_rows], p[match_rows]))
    merged["rmse_matched"] = matched_rmse
    merged["n_rows_full"] = [len(gte_y) if m_ == "GRU" else len(te) for m_ in merged["model"]]
    merged["n_rows_matched"] = int(ok.sum())
    merged["on_pareto_frontier"] = pareto_flags(merged, "rmse")
    merged["on_pareto_frontier_matched"] = pareto_flags(merged, "rmse_matched")
    merged.to_csv(os.path.join(ARTIFACT_DIR, "pareto_frontier.csv"), index=False)
    eff_cols = ["model", "config", "train_time_s", "size_kb", "params_or_nodes", "latency_mean_ms",
                "latency_median_ms", "latency_p95_ms", "peak_memory_kb_traced",
                "n_timed_predictions", "n_warmup_predictions"]
    merged[eff_cols].to_csv(os.path.join(ARTIFACT_DIR, "efficiency_results.csv"), index=False)
    merged[["model", "config", "rmse", "n_rows_full", "rmse_matched", "n_rows_matched",
            "on_pareto_frontier", "on_pareto_frontier_matched"]].to_csv(
        os.path.join(ARTIFACT_DIR, "matched_pooled_comparison.csv"), index=False)
    print("\nPooled benchmark -- full rows vs matched (GRU-eligible) rows:")
    print(merged[["model", "config", "rmse", "rmse_matched", "latency_mean_ms",
                  "on_pareto_frontier", "on_pareto_frontier_matched"]].to_string(index=False))

    fig, ax = plt.subplots(figsize=(7, 5))
    colors = {"Naive Persistence": "gray", "Seasonal Persistence": "black", "Ridge": "tab:blue",
              "RandomForest": "tab:green", "GBM": "tab:orange", "GRU": "tab:red"}
    for mn, sub in merged.groupby("model"):
        ax.scatter(sub["latency_mean_ms"] + 1e-6, sub["rmse_matched"], c=colors.get(mn, "purple"),
                   label=mn, alpha=0.7)
    fr = merged[merged["on_pareto_frontier_matched"]].sort_values("latency_mean_ms")
    ax.plot(fr["latency_mean_ms"] + 1e-6, fr["rmse_matched"], "k--", lw=1, label="Pareto frontier (matched rows)")
    ax.set_xscale("log"); ax.set_xlabel("Mean inference latency (ms, log scale)")
    ax.set_ylabel("Test RMSE on matched rows (degC)"); ax.legend(fontsize=8)
    plt.tight_layout(); plt.savefig(os.path.join(ARTIFACT_DIR, "pareto_frontier.png"), dpi=200); plt.close()

    pd.DataFrame(sample_accounting).to_csv(os.path.join(ARTIFACT_DIR, "sample_accounting.csv"), index=False)
    print(f"\n=== Run finished {datetime.utcnow().isoformat()} UTC ===")
    print(f"All outputs are in ./{ARTIFACT_DIR}/")


if __name__ == "__main__":
    main()
