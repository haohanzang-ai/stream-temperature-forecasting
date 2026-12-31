"""Models, folds and statistics for experiment E3a (see experiments/E3a_damped_persistence/plan.md).

Features, folds and ridge tuning re-implement streamtemp_pareto_analysis_v3.py; run_e3a.py checks
them against the saved Phase I predictions. This module only reads files.
"""
import hashlib
import json

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

FEATURES = ["lag_1", "lag_2", "lag_3", "lag_7", "roll_mean_7", "roll_std_7", "doy_sin", "doy_cos"]
FEATURES_3 = ["lag_1", "doy_sin", "doy_cos"]
RIDGE_ALPHAS = [0.01, 0.1]
MAIN_HARMONICS = 2
HARMONICS = (1, 2, 3)
MARGIN = 0.02          # deg C, practical equivalence
MATERIAL = 0.05        # relative RMSE reduction
SEED = 20261222


# ---------------------------------------------------------------- data
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_frozen(root):
    """Read the eight main stations after checking each pickle against the Phase I manifest."""
    man = json.loads((root / "phase1_reference/results/artifacts_CALENDAR/manifest.json")
                     .read_text(encoding="utf-8"))
    frames, hashes = [], {}
    for site in man["main_stations"]:
        info = man["data_cache_files"][site]
        path = root / "data/phase1_frozen" / info["file"].replace("\\", "/")
        digest = sha256(path)
        if digest != info["sha256"]:
            raise RuntimeError(f"Data file differs from the Phase I manifest: {path}")
        hashes[site] = digest
        frames.append(pd.read_pickle(path)[["date", "temp_c", "site_no"]])
    return pd.concat(frames, ignore_index=True), hashes


def build_features(raw):
    """Return (feature rows as in Phase I, every calendar day with the same columns)."""
    rows, calendars = [], []
    for site, g in raw.groupby("site_no"):
        g = g.copy()
        g["date"] = pd.to_datetime(g["date"]).dt.normalize()
        g = g.sort_values("date").drop_duplicates("date", keep="first")
        full = g.set_index("date")["temp_c"].asfreq("D")
        f = pd.DataFrame({"temp_c": full})
        for k in range(1, 8):
            f[f"lag_{k}"] = full.shift(k)
        prev = full.shift(1)
        f["roll_mean_7"] = prev.rolling(7, min_periods=7).mean()
        f["roll_std_7"] = prev.rolling(7, min_periods=7).std()
        f.index.name = "date"
        f = f.reset_index()
        f["site_no"] = site
        doy = f["date"].dt.dayofyear
        f["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
        f["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
        calendars.append(f)
        keep = f["temp_c"].notna()
        rows.append(f[keep].dropna(subset=["lag_1", "lag_2", "lag_3", "lag_7",
                                           "roll_mean_7", "roll_std_7"]))
    feats = pd.concat(rows, ignore_index=True).sort_values(["site_no", "date"]).reset_index(drop=True)
    return feats, pd.concat(calendars, ignore_index=True)


def make_folds(g, n_folds=2, test_fraction=0.15):
    """Phase I rolling-origin folds: (train, test, cutoff, test_end)."""
    g = g.sort_values("date")
    start, end = g["date"].min(), g["date"].max()
    total = (end - start).days
    test_days, min_train = int(total * test_fraction), int(total * 0.30)
    stride = (total - min_train) // n_folds
    folds = []
    for k in range(n_folds):
        cutoff = start + pd.Timedelta(days=min_train + k * stride)
        test_end = cutoff + pd.Timedelta(days=test_days)
        train = g[g["date"] < cutoff]
        test = g[(g["date"] >= cutoff) & (g["date"] < test_end)]
        if len(train) >= 200 and len(test) >= 30:
            folds.append((train, test, cutoff, test_end))
    return folds


# ---------------------------------------------------------------- models
def harmonics(doy, k):
    t = 2 * np.pi * np.asarray(doy, float) / 365.25
    cols = [np.ones_like(t)]
    for j in range(1, k + 1):
        cols += [np.sin(j * t), np.cos(j * t)]
    return np.column_stack(cols)


def day_numbers(dates):
    """Day of year for each date and for the day before it."""
    dates = pd.DatetimeIndex(dates)
    return dates.dayofyear.to_numpy(), (dates - pd.Timedelta(days=1)).dayofyear.to_numpy()


def fit_damped(doy, doy_prev, y, lag1, k):
    """Climatology by least squares, then phi by least squares through the origin on anomalies."""
    beta = np.linalg.lstsq(harmonics(doy, k), y, rcond=None)[0]
    a = y - harmonics(doy, k) @ beta
    a1 = lag1 - harmonics(doy_prev, k) @ beta
    return beta, float(np.dot(a1, a) / np.dot(a1, a1))


def predict_climatology(doy, beta):
    return harmonics(doy, (len(beta) - 1) // 2) @ beta


def predict_damped(doy, doy_prev, lag1, beta, phi):
    return predict_climatology(doy, beta) + phi * (lag1 - predict_climatology(doy_prev, beta))


def rmse(y, p):
    e = np.asarray(y, float) - np.asarray(p, float)
    return float(np.sqrt(np.mean(e ** 2)))


def inner_masks(train):
    cut = train["date"].quantile(0.85)
    return train["date"] < cut, train["date"] >= cut


def fit_ridge(train, features):
    """Phase I procedure: choose alpha on the last 15% of training dates, then refit on all."""
    a, b = inner_masks(train)
    best, best_v = None, float("inf")
    for alpha in RIDGE_ALPHAS:
        m = Ridge(alpha=alpha).fit(train.loc[a, features], train.loc[a, "temp_c"])
        v = rmse(train.loc[b, "temp_c"], m.predict(train.loc[b, features]))
        if v < best_v:
            best, best_v = alpha, v
    return Ridge(alpha=best).fit(train[features], train["temp_c"])


def run_folds(feats):
    """Fit every model on every station-fold. Returns (predictions, list of fold dictionaries)."""
    preds, folds = [], []
    for site, g in feats.groupby("site_no"):
        for k, (train, test, cutoff, test_end) in enumerate(make_folds(g)):
            y, lag1 = train["temp_c"].to_numpy(float), train["lag_1"].to_numpy(float)
            doy, prev = day_numbers(train["date"])
            tdoy, tprev = day_numbers(test["date"])
            tlag1 = test["lag_1"].to_numpy(float)
            out = pd.DataFrame({"site_no": site, "fold": k, "date": test["date"].to_numpy(),
                                "y": test["temp_c"].to_numpy(float), "Naive": tlag1})
            damped = {h: fit_damped(doy, prev, y, lag1, h) for h in HARMONICS}
            beta, phi = damped[MAIN_HARMONICS]
            out["Climatology"] = predict_climatology(tdoy, beta)
            out["Damped"] = predict_damped(tdoy, tprev, tlag1, beta, phi)
            for h in HARMONICS:
                if h != MAIN_HARMONICS:
                    out[f"Damped_{h}h"] = predict_damped(tdoy, tprev, tlag1, *damped[h])
            ridge, ridge3 = fit_ridge(train, FEATURES), fit_ridge(train, FEATURES_3)
            out["Ridge"] = ridge.predict(test[FEATURES])
            out["Ridge_3f"] = ridge3.predict(test[FEATURES_3])
            preds.append(out)
            folds.append({"site_no": site, "fold": k, "train": train, "test": test, "cutoff": cutoff,
                          "test_end": test_end, "beta": beta, "phi": phi, "damped": damped,
                          "ridge": ridge, "ridge3": ridge3})
    return pd.concat(preds, ignore_index=True), folds


# ---------------------------------------------------------------- statistics
def block_bootstrap(df, models, block_days, n_boot=10000, resample_stations=False, seed=SEED):
    """Paired calendar-block bootstrap. Same resampled blocks for every model and station.

    Returns (pooled RMSE replicates, mean-of-station RMSE replicates, number of blocks);
    the first two are dictionaries of arrays.
    """
    days = (pd.to_datetime(df["date"]) - pd.Timestamp("1970-01-01")).dt.days.to_numpy()
    _, b = np.unique(days // block_days, return_inverse=True)
    _, s = np.unique(df["site_no"].to_numpy().astype(str), return_inverse=True)
    nb, ns = b.max() + 1, s.max() + 1
    count = np.zeros((nb, ns))
    np.add.at(count, (b, s), 1.0)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(nb, np.full(nb, 1.0 / nb), size=n_boot).astype(float)
    v = (rng.multinomial(ns, np.full(ns, 1.0 / ns), size=n_boot).astype(float)
         if resample_stations else np.ones((n_boot, ns)))
    n = w @ count
    pooled, macro = {}, {}
    y = df["y"].to_numpy(float)
    for m in models:
        sse = np.zeros((nb, ns))
        np.add.at(sse, (b, s), (y - df[m].to_numpy(float)) ** 2)
        e = w @ sse
        with np.errstate(invalid="ignore", divide="ignore"):
            pooled[m] = np.sqrt((e * v).sum(1) / (n * v).sum(1))
            station = np.where(n > 0, np.sqrt(e / n), np.nan)
            ok = ~np.isnan(station)
            macro[m] = np.nansum(station * v, axis=1) / (ok * v).sum(1)
    return pooled, macro, int(nb)


def interval(x, level):
    x = x[np.isfinite(x)]
    tail = (1 - level) / 2 * 100
    lo, hi = np.percentile(x, [tail, 100 - tail])
    return float(lo), float(hi)


def equivalence_verdict(ci90, ci95, margin=MARGIN):
    """Difference = RMSE(simpler) - RMSE(more complex)."""
    if ci90[0] > -margin and ci90[1] < margin:
        inside95 = ci95[0] > -margin and ci95[1] < margin
        return "equivalent" if inside95 else "equivalent (90% interval only)"
    if ci95[0] > margin:
        return "complex better by more than margin"
    if ci95[1] < -margin:
        return "simple better by more than margin"
    if ci95[0] > 0:
        return "complex better, size uncertain"
    if ci95[1] < 0:
        return "simple better, size uncertain"
    return "inconclusive"


def material_verdict(ci95, threshold=MATERIAL):
    """Relative RMSE reduction of the more complex model against the simpler one."""
    if ci95[0] >= threshold:
        return "supported"
    if ci95[1] < threshold:
        return "not supported"
    return "uncertain"


def diebold_mariano(df, a, b, lag=30):
    """DM statistic on squared errors of a minus b. Same-day errors are summed across stations;
    Newey-West weights use calendar-day lags. Positive means b has the smaller squared error."""
    y = df["y"].to_numpy(float)
    d = (y - df[a].to_numpy(float)) ** 2 - (y - df[b].to_numpy(float)) ** 2
    days = (pd.to_datetime(df["date"]) - pd.Timestamp("1970-01-01")).dt.days.to_numpy()
    series = np.zeros(days.max() - days.min() + 1)
    np.add.at(series, days - days.min(), d - d.mean())
    var = np.dot(series, series)
    for j in range(1, min(lag, len(series) - 1) + 1):
        var += 2 * (1 - j / (lag + 1)) * np.dot(series[j:], series[:-j])
    return float(d.mean() / (np.sqrt(var) / len(d))) if var > 0 else float("nan")
