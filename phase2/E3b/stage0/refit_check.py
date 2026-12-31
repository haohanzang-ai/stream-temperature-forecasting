"""E3b Stage 0, refit comparison on the eight Phase I gauges. EXPLORATORY: previously examined data and folds.

Question: E3b chooses alpha (and possibly k) with models fitted on training years, but tests models refitted on
training + validation years. Does the refit change the CONTRASTS RMSE(L_k) - RMSE(F), not just each RMSE?
Both fits use the same alpha, features and test dates. Validation = last 730 days before the test period.
Rule fixed before running: if, in the later fold, the 95% interval for the mean change in the contrast lies inside
+/-0.005 deg C (a quarter of the margin) for every k = 1..7, the simulations may ignore refitting. Otherwise refitting
must be added to the simulations before the plan is locked. The earlier fold has much less training data and is
reported as a stress case only.
Usage (repository root): python -B experiments/E3b_minimum_history/stage0/refit_check.py <run_id>
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import Ridge

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
import e3a_models as m  # noqa: E402

S = ["doy_sin", "doy_cos"]
FAMILY = [f"L{k}" for k in range(8)]
CONFIGS = {f"L{k}": [f"lag_{j}" for j in range(1, k + 1)] + S for k in range(8)}
CONFIGS["F"] = m.FEATURES
VAL_DAYS, LIMIT = 730, 0.005


def score(fit, frame, cols):
    return m.rmse(frame["temp_c"], fit.predict(frame[cols]))


def compare(f):
    """One row per gauge, fold and model: RMSE on validation, and on test for both fits."""
    rows = []
    for site, g in f.groupby("site_no"):
        for k, (tr, te, cutoff, _) in enumerate(m.make_folds(g)):
            cut = cutoff - pd.Timedelta(days=VAL_DAYS)
            early, val = tr[tr["date"] < cut], tr[tr["date"] >= cut]
            if len(early) < 180 or len(val) < 180:
                print(f"skipped {site} fold {k}: {len(early)} training and {len(val)} validation days")
                continue
            for name, cols in CONFIGS.items():
                fits = [Ridge(alpha=a).fit(early[cols], early["temp_c"]) for a in m.RIDGE_ALPHAS]
                best = min(fits, key=lambda q: score(q, val, cols))
                refit = Ridge(alpha=best.alpha).fit(tr[cols], tr["temp_c"])
                rows.append({"site_no": site, "fold": k, "model": name, "n_early": len(early), "n_all": len(tr), "n_test": len(te),
                             "alpha": best.alpha, "val": score(best, val, cols), "train_only": score(best, te, cols),
                             "refit": score(refit, te, cols)})
    return pd.DataFrame(rows)


def summarise(r):
    """Contrast changes by fold and k, plus how the refit alters the between-k correlation of contrasts."""
    out, notes = [], []
    for fold, g in r.groupby("fold"):
        c = {}
        for col in ("val", "train_only", "refit"):
            w = g.pivot(index="site_no", columns="model", values=col)
            c[col] = w[FAMILY].sub(w["F"], axis=0)
        rm = g.pivot(index="site_no", columns="model", values="refit") - g.pivot(index="site_no", columns="model", values="train_only")
        change, n = c["refit"] - c["train_only"], len(c["refit"])
        half = stats.t.ppf(0.975, n - 1) * change.std(ddof=1) / np.sqrt(n)
        for k in FAMILY:
            out.append({"fold": fold, "model": k, "gauges": n, "theta_train_only": c["train_only"][k].mean(), "theta_refit": c["refit"][k].mean(),
                        "change": change[k].mean(), "lo95": change[k].mean() - half[k], "hi95": change[k].mean() + half[k],
                        "sd_change": change[k].std(ddof=1), "largest_gauge_change": change[k].abs().max(), "rmse_change": rm[k].mean(),
                        "corr_val_train_only": c["val"][k].corr(c["train_only"][k]), "corr_val_refit": c["val"][k].corr(c["refit"][k]),
                        "sides_changed": int(((c["refit"][k] < m.MARGIN) != (c["train_only"][k] < m.MARGIN)).sum())})
        up = np.triu_indices(6, 1)
        cor = {col: np.corrcoef(c[col][FAMILY[1:7]].to_numpy().T)[up] for col in ("train_only", "refit")}
        ratio = c["refit"][FAMILY[1:]].std(ddof=1) / c["train_only"][FAMILY[1:]].std(ddof=1)
        notes.append(f"Fold {fold}: mean correlation between contrasts L1-L6 is {cor['train_only'].mean():.3f} (training only) and "
                     f"{cor['refit'].mean():.3f} (refitted); largest single change {np.abs(cor['refit'] - cor['train_only']).max():.3f}; "
                     f"between-gauge SD ratio refitted/training only {ratio.min():.2f} to {ratio.max():.2f}.")
    return pd.DataFrame(out), notes


def main(run_id):
    out = Path(__file__).resolve().parent / "runs" / run_id
    out.mkdir(parents=True, exist_ok=True)
    raw, _ = m.load_frozen(ROOT)
    r = compare(m.build_features(raw)[0])
    r.to_csv(out / "refit_gauge_rmse.csv", index=False)
    t, notes = summarise(r)
    t.to_csv(out / "refit_contrasts.csv", index=False)
    late = t[(t["fold"] == t["fold"].max()) & (t["model"] != "L0")]
    ok = bool(((late["lo95"] > -LIMIT) & (late["hi95"] < LIMIT)).all())
    L = ["# E3b Stage 0: does refitting on training + validation change the contrasts?", "",
         "**Exploratory, eight previously examined gauges.** Same test dates, features and alpha for both fits. deg C.", "",
         "| Fold | Model | Contrast, training only | Contrast, refitted | Change (95% t interval over gauges) | SD of change | Largest gauge change | "
         "Change in own RMSE | Correlation with validation contrast: training only / refitted | Gauges changing side of 0.02 |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for _, x in t.iterrows():
        L.append(f"| {x['fold']} | {x['model']} | {x['theta_train_only']:+.4f} | {x['theta_refit']:+.4f} | {x['change']:+.4f} "
                 f"({x['lo95']:+.4f} to {x['hi95']:+.4f}) | {x['sd_change']:.4f} | {x['largest_gauge_change']:.4f} | {x['rmse_change']:+.4f} | "
                 f"{x['corr_val_train_only']:.2f} / {x['corr_val_refit']:.2f} | {x['sides_changed']} of {x['gauges']} |")
    L += [""] + [f"- {n}" for n in notes]
    L += ["", f"**Rule (fixed before running): {'MET' if ok else 'NOT MET'}.** Later fold, every k = 1..7 inside +/-{LIMIT} deg C. "
          + ("The simulations may ignore refitting." if ok else "Refitting must be added to the simulations before the plan is locked."), ""]
    (out / "refit_report.md").write_text("\n".join(L), encoding="utf-8")
    (out / "refit_result.json").write_text(json.dumps({"run": run_id, "rule_met": ok, "limit_deg_c": LIMIT,
                                                         "rule": "later fold, 95% interval of the change inside +/-limit for k = 1..7"}, indent=1),
                                             encoding="utf-8")       # read by simulate.py before any formal stage
    print(f"REFIT CHECK COMPLETE: rule {'MET' if ok else 'NOT MET'}")


if __name__ == "__main__":
    main(sys.argv[1])
