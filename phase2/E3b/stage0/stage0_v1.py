"""E3b Stage 0 on the eight Phase I gauges. EXPLORATORY: previously examined data and folds.

Purpose: test the model code and give realistic settings for the simulations. It cannot change the hypotheses,
margin or configurations. Usage (repository root): python experiments/E3b_minimum_history/stage0/stage0_v1.py <run_id>
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
import e3a_models as m  # noqa: E402

S = ["doy_sin", "doy_cos"]
LAGS = [f"lag_{k}" for k in range(1, 8)]
CONFIGS = {f"L{k}": LAGS[:k] + S for k in range(8)}
CONFIGS.update({
    "T3": ["lag_1", "slope_3"] + S, "T7": ["lag_1", "slope_7"] + S, "M7": ["lag_1", "roll_mean_7"] + S,
    "S7": ["lag_1", "roll_std_7"] + S, "MS7": ["lag_1", "roll_mean_7", "roll_std_7"] + S,
    "L2+MS7": ["lag_1", "lag_2", "roll_mean_7", "roll_std_7"] + S, "L7+S7": LAGS + ["roll_std_7"] + S,
    "CHECK_change": ["lag_1", "change_1"] + S, "F": m.FEATURES})
FAMILY = [f"L{k}" for k in range(8)]


def ols(Xtr, y, Xte):
    """Least squares with intercept (independent of scikit-learn)."""
    b = np.linalg.lstsq(np.column_stack([np.ones(len(Xtr)), Xtr]), y, rcond=None)[0]
    return np.column_stack([np.ones(len(Xte)), Xte]) @ b


def ridge_closed(Xtr, y, alpha, Xte):
    """Ridge with an unpenalized intercept, as scikit-learn defines it: center, solve, add the mean back."""
    mx, my = Xtr.mean(0), y.mean()
    Z = Xtr - mx
    w = np.linalg.solve(Z.T @ Z + alpha * np.eye(Z.shape[1]), Z.T @ (y - my))
    return (Xte - mx) @ w + my


def main(run_id):
    out = Path(__file__).resolve().parent / "runs" / run_id
    out.mkdir(parents=True, exist_ok=True)
    raw, _ = m.load_frozen(ROOT)
    f, _ = m.build_features(raw)
    f["change_1"] = f["lag_1"] - f["lag_2"]
    f["slope_3"] = (f["lag_1"] - f["lag_3"]) / 2
    t = np.arange(3, -4, -1)                                  # lag 1 is the newest reading
    f["slope_7"] = f[LAGS].to_numpy() @ t / (t ** 2).sum()
    parts = []
    exact = {"OLS: lag 1 + one-day change vs lags 1-2": 0.0, "OLS: season only vs damped-persistence climatology": 0.0,
             "scikit-learn ridge vs closed-form ridge, all configurations": 0.0}
    for site, g in f.groupby("site_no"):
        for k, (tr, te, _, _) in enumerate(m.make_folds(g)):
            p = pd.DataFrame({"site_no": site, "fold": k, "date": te["date"].to_numpy(), "y": te["temp_c"].to_numpy(float),
                              "N": te["lag_1"].to_numpy(float)})
            doy, prev = m.day_numbers(tr["date"])
            tdoy, tprev = m.day_numbers(te["date"])
            beta, phi = m.fit_damped(doy, prev, tr["temp_c"].to_numpy(float), tr["lag_1"].to_numpy(float), 1)
            p["D"] = m.predict_damped(tdoy, tprev, te["lag_1"].to_numpy(float), beta, phi)
            p["CHECK_clim"] = m.predict_climatology(tdoy, beta)
            ytr = tr["temp_c"].to_numpy(float)

            def X(frame, cols):
                return frame[cols].to_numpy(float)

            a1 = ols(X(tr, ["lag_1", "change_1"]), ytr, X(te, ["lag_1", "change_1"]))
            a2 = ols(X(tr, ["lag_1", "lag_2"]), ytr, X(te, ["lag_1", "lag_2"]))
            exact["OLS: lag 1 + one-day change vs lags 1-2"] = max(exact["OLS: lag 1 + one-day change vs lags 1-2"], float(np.abs(a1 - a2).max()))
            c1 = ols(X(tr, S), ytr, X(te, S))
            exact["OLS: season only vs damped-persistence climatology"] = max(
                exact["OLS: season only vs damped-persistence climatology"], float(np.abs(c1 - p["CHECK_clim"].to_numpy()).max()))
            for name, cols in CONFIGS.items():
                mdl = m.fit_ridge(tr, cols)
                p[name] = mdl.predict(te[cols])
                closed = ridge_closed(X(tr, cols), ytr, mdl.alpha, X(te, cols))
                exact["scikit-learn ridge vs closed-form ridge, all configurations"] = max(
                    exact["scikit-learn ridge vs closed-form ridge, all configurations"], float(np.abs(p[name].to_numpy() - closed).max()))
            parts.append(p)
    p = pd.concat(parts, ignore_index=True)

    ref = pd.read_csv(ROOT / "phase1_reference/results/artifacts_CALENDAR/within_station_predictions.csv",
                      dtype={"site_no": str}, float_precision="round_trip")
    key = p.assign(date=p["date"].dt.strftime("%Y-%m-%d"))
    checks = {}
    for ours, theirs in (("N", "Naive Persistence"), ("F", "Ridge(seed=42)")):
        j = key.merge(ref[ref["model"] == theirs], on=["site_no", "fold", "date"], how="outer", indicator=True)
        if not (j["_merge"] == "both").all():
            raise RuntimeError("Target dates differ from Phase I")
        checks[f"{ours} vs Phase I"] = float((j[ours] - j["pred"]).abs().max())
    limits = {k: 1e-9 for k in checks}
    checks.update(exact)
    limits.update({k: 1e-6 for k in exact})                  # floating-point agreement; E3a observed 7.4e-9 for F
    failed = [k for k, v in checks.items() if not v <= limits[k]]
    if failed:
        raise RuntimeError(f"Checks failed: {failed} {checks}")
    # Not pass/fail: the ridge penalty acts on different parameterizations, so these are real (small) model differences.
    descriptive = {"ridge: lag 1 + one-day change vs L2": float((p["CHECK_change"] - p["L2"]).abs().max()),
                   "ridge: L0 vs damped-persistence climatology": float((p["CHECK_clim"] - p["L0"]).abs().max())}

    models = ["N", "D"] + [c for c in CONFIGS if c != "CHECK_change"]
    rm = p.groupby("site_no")[models + ["y"]].apply(lambda g: pd.Series({c: m.rmse(g["y"], g[c]) for c in models}))
    pooled, macro, _ = m.block_bootstrap(p, models, 30)
    rows = []
    for c in models:
        d = rm[c] - rm["F"]
        lo, hi = m.interval(macro[c] - macro["F"], 0.95)
        rows.append({"model": c, "mean_gauge_rmse": rm[c].mean(), "diff": d.mean(), "lo95": lo, "hi95": hi, "median": d.median(),
                     "worst": d.max(), "worst_gauge": d.idxmax(), "sd": d.std(ddof=1),
                     "pooled_diff": m.rmse(p["y"], p[c]) - m.rmse(p["y"], p["F"])})
    r = pd.DataFrame(rows)
    r.to_csv(out / "stage0_results.csv", index=False)
    rm.to_csv(out / "stage0_gauge_rmse.csv")

    # settings for the simulations
    D = rm[FAMILY].sub(rm["F"], axis=0)
    fold = p.groupby(["site_no", "fold"])[models + ["y"]].apply(lambda g: pd.Series({c: m.rmse(g["y"], g[c]) for c in models}))
    fd = fold[FAMILY].sub(fold["F"], axis=0)
    a, b = fd.xs(0, level="fold")[FAMILY[1:7]], fd.xs(1, level="fold")[FAMILY[1:7]]
    persist = np.corrcoef((a - a.mean()).to_numpy().ravel(), (b - b.mean()).to_numpy().ravel())[0, 1]
    cor = np.corrcoef(D[FAMILY[1:7]].to_numpy().T)
    e = p[FAMILY + ["F"]].sub(p["y"], axis=0).assign(site_no=p["site_no"], fold=p["fold"], date=p["date"])
    ac = []
    for _, g in e.groupby(["site_no", "fold"]):
        s = g.set_index("date")["F"].asfreq("D")
        ac.append(s.corr(s.shift(1)))
    wide = e.pivot(index="date", columns="site_no", values="F").corr(min_periods=200).to_numpy()
    cal = {"theta": D.mean().tolist(), "tau": D.std(ddof=1).tolist(), "corr_between_k": float(cor[np.triu_indices(6, 1)].mean()),
           "persistence_between_folds": float(persist), "error_autocorrelation": float(np.mean(ac)),
           "error_corr_with_F": [float(np.mean([g[c].corr(g["F"]) for _, g in e.groupby("site_no")])) for c in FAMILY],
           "error_corr_between_gauges": float(np.nanmean(wide[np.triu_indices(len(wide), 1)])),
           "rmse_F_median": float(rm["F"].median()), "rmse_F_log_sd": float(np.log(rm["F"]).std(ddof=1)),
           "note": "eight previously examined gauges; rough settings only"}
    (out.parent / "calibration.json").write_text(json.dumps(cal, indent=2), encoding="utf-8")
    (out / "calibration.json").write_text(json.dumps(cal, indent=2), encoding="utf-8")

    L = ["# E3b Stage 0: eight Phase I gauges", "",
         "**Exploratory, on previously examined data.** Used to test code and set simulations. It cannot select k or change the protocol.", "",
         f"Run {run_id}. {len(p):,} shared targets. Difference = RMSE(model) - RMSE(F), averaged over gauges with equal weight. "
         "Intervals treat the eight gauges as fixed.", "",
         "| Model | Mean gauge RMSE | Difference | 95% interval | Median gauge | Worst gauge | SD between gauges | Pooled difference |",
         "|---|---|---|---|---|---|---|---|"]
    for _, x in r.iterrows():
        L.append(f"| {x['model']} | {x['mean_gauge_rmse']:.4f} | {x['diff']:+.4f} | {x['lo95']:+.4f} to {x['hi95']:+.4f} | "
                 f"{x['median']:+.4f} | {x['worst']:+.4f} ({x['worst_gauge']}) | {x['sd']:.4f} | {x['pooled_diff']:+.4f} |")
    L += ["", "## Checks (all passed; the run stops otherwise)", ""]
    L += [f"- {k}: largest difference {v:.3g} deg C (limit {limits[k]:g})" for k, v in checks.items()]
    L += ["", "## Ridge-penalty differences (descriptive, not pass/fail)", ""]
    L += [f"- {k}: largest difference {v:.3g} deg C" for k, v in descriptive.items()]
    L += ["", "L7 and F are structurally different models: F adds the 7-day standard deviation (non-linear) and constrains "
          "lags 4-6 to enter only through the 7-day mean; L7 has lags 4-6 separately. Neither contains the other, so "
          "sufficiency of L7 is not guaranteed by construction. L7+S7 contains F's linear part plus its SD term.", ""]
    L += ["", "## Settings passed to the simulations", "", "```json", json.dumps(cal, indent=2), "```", ""]
    (out / "stage0_report.md").write_text("\n".join(L), encoding="utf-8")
    print("STAGE 0 COMPLETE")


if __name__ == "__main__":
    main(sys.argv[1])
