"""E3a cost benchmark. Usage (from the repository root):
    python experiments/E3a_damped_persistence/benchmark_e3a.py <run_id>
Starts 30 fresh worker processes and reports distributions. Protocol: plan.md section 9.
"""
import gc
import json
import math
import os
import pickle
import platform
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

THREADS = {k: "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")}
os.environ.update(THREADS)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import psutil  # noqa: E402
from sklearn.linear_model import Ridge  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import e3a_models as m  # noqa: E402

N_PROCESSES, N_REPEATS, N_ROWS = 30, 5, 2000
TWO_PI = 2 * math.pi


# ---- plain-Python forecasts: h = last seven readings, newest first ----
def _clim(doy, b):
    t = TWO_PI * doy / 365.25
    return b[0] + b[1] * math.sin(t) + b[2] * math.cos(t) + b[3] * math.sin(2 * t) + b[4] * math.cos(2 * t)


def py_naive(h, doy, prev, p):
    return h[0]


def py_climatology(h, doy, prev, p):
    return _clim(doy, p["beta"])


def py_damped(h, doy, prev, p):
    return _clim(doy, p["beta"]) + p["phi"] * (h[0] - _clim(prev, p["beta"]))


def py_ridge(h, doy, prev, p):
    c = p["coef"]
    mean = sum(h) / 7
    sd = math.sqrt(sum((x - mean) ** 2 for x in h) / 6)
    t = TWO_PI * doy / 365.25
    return (p["intercept"] + c[0] * h[0] + c[1] * h[1] + c[2] * h[2] + c[3] * h[6]
            + c[4] * mean + c[5] * sd + c[6] * math.sin(t) + c[7] * math.cos(t))


PREDICTORS = {"Naive": py_naive, "Climatology": py_climatology, "Damped": py_damped, "Ridge": py_ridge}


# ---- fitting ----
def np_ridge(X, y, alpha):
    mx, my = X.mean(0), y.mean()
    Z = X - mx
    w = np.linalg.solve(Z.T @ Z + alpha * np.eye(X.shape[1]), Z.T @ (y - my))
    return w, my - mx @ w


def fit_climatology(f):
    return np.linalg.lstsq(m.harmonics(f["doy"], 2), f["y"], rcond=None)[0]


def fit_damped(f):
    return m.fit_damped(f["doy"], f["prev"], f["y"], f["lag1"], 2)


def fit_ridge_numpy(f):
    return np_ridge(f["X"], f["y"], f["alpha"])


def fit_ridge_sklearn(f):
    return Ridge(alpha=f["alpha"]).fit(f["X"], f["y"])


def fit_ridge_sklearn_tuned(f):
    best, best_v = None, float("inf")
    for a in m.RIDGE_ALPHAS:
        v = m.rmse(f["yv"], Ridge(alpha=a).fit(f["Xi"], f["yi"]).predict(f["Xv"]))
        if v < best_v:
            best, best_v = a, v
    return Ridge(alpha=best).fit(f["X"], f["y"])


FITTERS = {"Climatology (NumPy)": fit_climatology, "Damped (NumPy)": fit_damped, "Ridge (NumPy)": fit_ridge_numpy,
           "Ridge (scikit-learn)": fit_ridge_sklearn, "Ridge with tuning (scikit-learn)": fit_ridge_sklearn_tuned}


def worker(path, rep):
    """One fresh process: returns one number per method (median of five repeats)."""
    proc = psutil.Process()
    cores = proc.cpu_affinity() if hasattr(proc, "cpu_affinity") else []
    if cores:
        proc.cpu_affinity([cores[len(cores) // 2]])
    if hasattr(psutil, "HIGH_PRIORITY_CLASS"):
        proc.nice(psutil.HIGH_PRIORITY_CLASS)
    with open(path, "rb") as fh:
        data = pickle.load(fh)
    rows, fits = data["rows"], data["fits"]
    sk = [Ridge(alpha=f["alpha"]).fit(f["X"], f["y"]) for f in fits]

    def time_plain(fn):
        t0 = time.perf_counter_ns()
        for h, doy, prev, p, _, _ in rows:
            fn(h, doy, prev, p)
        return (time.perf_counter_ns() - t0) / len(rows) / 1000          # microseconds per forecast

    def time_library():
        t0 = time.perf_counter_ns()
        for _, _, _, _, x, k in rows:
            sk[k].predict(x)
        return (time.perf_counter_ns() - t0) / len(rows) / 1000

    def time_fit(fn):
        t0 = time.perf_counter_ns()
        for f in fits:
            fn(f)
        return (time.perf_counter_ns() - t0) / len(fits) / 1e6            # milliseconds per station-fold

    jobs = [("predict_plain_us", k, lambda fn=fn: time_plain(fn)) for k, fn in PREDICTORS.items()]
    jobs.append(("predict_library_us", "Ridge (scikit-learn)", time_library))
    jobs += [("fit_ms", k, lambda fn=fn: time_fit(fn)) for k, fn in FITTERS.items()]
    random.Random(m.SEED + rep).shuffle(jobs)
    out = []
    gc.collect()
    gc.disable()
    for measure, method, job in jobs:
        job()                                                             # warm-up, discarded
        out.append({"process": rep, "measure": measure, "method": method,
                    "value": float(np.median([job() for _ in range(N_REPEATS)]))})
    print(json.dumps(out))


def build_payload():
    raw, _ = m.load_frozen(ROOT)
    pred, folds = m.run_folds(m.build_features(raw)[0])
    fits, rows, expected = [], [], {k: [] for k in PREDICTORS}
    for k, f in enumerate(folds):
        tr, te = f["train"], f["test"]
        doy, prev = m.day_numbers(tr["date"])
        a, b = m.inner_masks(tr)
        fits.append({"doy": doy, "prev": prev, "y": tr["temp_c"].to_numpy(float), "lag1": tr["lag_1"].to_numpy(float),
                     "X": tr[m.FEATURES].to_numpy(float), "alpha": f["ridge"].alpha,
                     "Xi": tr.loc[a, m.FEATURES].to_numpy(float), "yi": tr.loc[a, "temp_c"].to_numpy(float),
                     "Xv": tr.loc[b, m.FEATURES].to_numpy(float), "yv": tr.loc[b, "temp_c"].to_numpy(float)})
        p = {"beta": [float(x) for x in f["beta"]], "phi": f["phi"],
             "coef": [float(x) for x in f["ridge"].coef_], "intercept": float(f["ridge"].intercept_)}
        tdoy, tprev = m.day_numbers(te["date"])
        hist = te[[f"lag_{j}" for j in range(1, 8)]].to_numpy(float).tolist()
        X = np.ascontiguousarray(te[m.FEATURES].to_numpy(float))
        for i in range(len(te)):
            rows.append((hist[i], int(tdoy[i]), int(tprev[i]), p, X[i:i + 1].copy(), k))
        # the NumPy ridge must be the same model as the scikit-learn one
        w, c = np_ridge(fits[-1]["X"], fits[-1]["y"], fits[-1]["alpha"])
        gap = np.abs(X @ w + c - f["ridge"].predict(te[m.FEATURES])).max()
        if gap > 1e-6:
            raise RuntimeError(f"NumPy ridge differs from scikit-learn by {gap}")
    worst = {}
    for name, fn in PREDICTORS.items():
        got = np.array([fn(h, d, q, p) for h, d, q, p, _, _ in rows])
        worst[name] = float(np.abs(got - pred[name].to_numpy(float)).max())
    if max(worst.values()) > 1e-6:
        raise RuntimeError(f"Plain-Python forecasts differ from the main results: {worst}")
    step = np.linspace(0, len(rows) - 1, N_ROWS).astype(int)
    return {"rows": [rows[i] for i in step], "fits": fits}, worst


def main(run_id):
    out = ROOT / "results/E3a_damped_persistence" / run_id
    payload, worst = build_payload()
    print("Plain-Python forecasts match the main results:", worst)
    raw, load = [], []
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "payload.pkl")
        with open(path, "wb") as fh:
            pickle.dump(payload, fh)
        for rep in range(N_PROCESSES):
            load.append(psutil.cpu_percent(interval=0.5))
            r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker", path, str(rep)],
                               capture_output=True, text=True, env={**os.environ, **THREADS})
            if r.returncode != 0:
                raise RuntimeError(r.stderr[-2000:])
            raw += json.loads(r.stdout.strip().splitlines()[-1])
            print(f"  process {rep + 1} of {N_PROCESSES} done (other CPU load {load[-1]:.0f}%)", flush=True)
    raw = pd.DataFrame(raw)
    raw.to_csv(out / "benchmark_raw.csv", index=False)
    rows = []
    for (measure, method), g in raw.groupby(["measure", "method"]):
        v = g["value"].to_numpy()
        q = np.percentile(v, [5, 25, 50, 75, 95])
        rows.append({"measure": measure, "method": method, "processes": len(v), "median": q[2], "q25": q[1], "q75": q[3],
                     "p5": q[0], "p95": q[4], "min": v.min(), "max": v.max(), "cv": v.std(ddof=1) / v.mean()})
    summary = pd.DataFrame(rows)
    summary.to_csv(out / "benchmark_summary.csv", index=False)
    wide = raw.assign(key=raw["measure"] + "|" + raw["method"]).pivot(index="process", columns="key", values="value")
    ratios = []
    for label, a, b in (("One forecast, plain Python: ridge / damped", "predict_plain_us|Ridge", "predict_plain_us|Damped"),
                        ("One forecast, plain Python: damped / naive", "predict_plain_us|Damped", "predict_plain_us|Naive"),
                        ("One forecast: scikit-learn ridge / plain-Python ridge", "predict_library_us|Ridge (scikit-learn)", "predict_plain_us|Ridge"),
                        ("Fitting, NumPy: ridge / damped", "fit_ms|Ridge (NumPy)", "fit_ms|Damped (NumPy)"),
                        ("Fitting: ridge with Phase I tuning / damped", "fit_ms|Ridge with tuning (scikit-learn)", "fit_ms|Damped (NumPy)")):
        q = np.percentile(wide[a] / wide[b], [5, 25, 50, 75, 95])
        ratios.append({"ratio": label, "median": q[2], "q25": q[1], "q75": q[3], "p5": q[0], "p95": q[4]})
    ratios = pd.DataFrame(ratios)
    ratios.to_csv(out / "benchmark_ratios.csv", index=False)
    info = {"processor": platform.processor(), "logical_cores": psutil.cpu_count(), "physical_cores": psutil.cpu_count(logical=False),
            "memory_gb": round(psutil.virtual_memory().total / 2 ** 30, 1), "platform": platform.platform(),
            "python": platform.python_version(), "numpy": np.__version__, "processes": N_PROCESSES, "repeats": N_REPEATS,
            "rows_per_repeat": N_ROWS, "background_cpu_percent_before_each_process": load, "threads": THREADS,
            "plain_python_max_abs_diff": worst, "script_sha256": m.sha256(Path(__file__).resolve())}
    (out / "benchmark_system.json").write_text(json.dumps(info, indent=2), encoding="utf-8")

    units = {"predict_plain_us": "One forecast, plain Python (microseconds)",
             "predict_library_us": "One forecast, scikit-learn on a prepared row, Phase I style (microseconds)",
             "fit_ms": "Fitting one station-fold (milliseconds)"}
    L = ["# E3a results: computational cost", "",
         f"Run {run_id}. {N_PROCESSES} fresh processes, one core, single-threaded; each value is a process median of {N_REPEATS} repeats. "
         f"Other CPU load before each process: median {np.median(load):.0f}%, maximum {max(load):.0f}%. One desktop computer.", ""]
    for key, title in units.items():
        L += [f"## {title}", "", "| Method | Median | 25th-75th | 5th-95th | Min | Max | CV |", "|---|---|---|---|---|---|---|"]
        for _, r in summary[summary["measure"] == key].sort_values("median").iterrows():
            L.append(f"| {r['method']} | {r['median']:.3g} | {r['q25']:.3g} to {r['q75']:.3g} | {r['p5']:.3g} to {r['p95']:.3g} | "
                     f"{r['min']:.3g} | {r['max']:.3g} | {100*r['cv']:.1f}% |")
        L.append("")
    L += ["## Within-process ratios", "", "| Ratio | Median | 25th-75th | 5th-95th |", "|---|---|---|---|"]
    L += [f"| {r['ratio']} | {r['median']:.2f} | {r['q25']:.2f} to {r['q75']:.2f} | {r['p5']:.2f} to {r['p95']:.2f} |"
          for _, r in ratios.iterrows()]
    L += ["", "## Size and data needs", "", "| Model | Fitted numbers | Recent readings needed |", "|---|---|---|",
          "| Naive | 0 | 1 |", "| Climatology | 5 | 0 |", "| Damped | 6 | 1 |", "| Ridge | 9 (+ alpha) | 7 |", "",
          "Plain-Python times include each model's own feature calculations. Fitting times exclude preparing the training table.", ""]
    (out / "report_cost.md").write_text("\n".join(L), encoding="utf-8")
    print("BENCHMARK COMPLETE")


if __name__ == "__main__":
    if sys.argv[1] == "--worker":
        worker(sys.argv[2], int(sys.argv[3]))
    else:
        main(sys.argv[1])
