"""E3a accuracy analysis. Usage (from the repository root): python experiments/E3a_damped_persistence/run_e3a.py <run_id>
Writes only to results/E3a_damped_persistence/<run_id>/. Rules are fixed in plan.md.
"""
import json
import platform
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import e3a_models as m  # noqa: E402

MODELS = ["Naive", "Climatology", "Damped", "Ridge", "Ridge_3f"]
SENSITIVITY = ["Damped_1h", "Damped_3h"]
# (simpler, more complex)
PRIMARY = ("Damped", "Ridge")
PAIRS = [PRIMARY, ("Naive", "Damped"), ("Climatology", "Damped"), ("Naive", "Ridge"),
         ("Damped", "Ridge_3f"), ("Ridge_3f", "Ridge")]
MAIN_BLOCK, OTHER_BLOCKS = 30, (14, 60, 90)
SEASONS = {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM",
           6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}


def check_against_phase1(pred):
    """Same targets, and the same naive and ridge forecasts, as the saved Phase I run."""
    ref = pd.read_csv(ROOT / "phase1_reference/results/artifacts_CALENDAR/within_station_predictions.csv",
                      dtype={"site_no": str}, float_precision="round_trip")
    new = pred.assign(date=pred["date"].dt.strftime("%Y-%m-%d"))
    worst = {}
    for ours, theirs in (("Naive", "Naive Persistence"), ("Ridge", "Ridge(seed=42)")):
        r = ref[ref["model"] == theirs][["site_no", "fold", "date", "y", "pred"]]
        j = new.merge(r, on=["site_no", "fold", "date"], how="outer", suffixes=("", "_ref"), indicator=True)
        if not (j["_merge"] == "both").all():
            raise RuntimeError(f"{ours}: target dates differ from Phase I")
        worst[ours] = float((j[ours] - j["pred"]).abs().max())
        worst["y"] = float((j["y"] - j["y_ref"]).abs().max())
    if max(worst.values()) > 1e-9:
        raise RuntimeError(f"Forecasts differ from Phase I: {worst}")
    return worst


def groups(pred):
    yield "pooled", "all", pred
    for col, level in (("site_no", "station"), ("fold", "fold"), ("season", "season")):
        for key, g in pred.groupby(col):
            yield level, str(key), g
    for (s, f), g in pred.groupby(["site_no", "fold"]):
        yield "station_fold", f"{s} fold {f}", g


def compare(level, group, boot, point, simple, complex_, extra):
    diff = boot[simple] - boot[complex_]
    red = 1 - boot[complex_] / boot[simple]
    c90, c95, r95 = m.interval(diff, 0.90), m.interval(diff, 0.95), m.interval(red, 0.95)
    return {"level": level, "group": group, "simpler": simple, "more_complex": complex_,
            "rmse_simpler": point[simple], "rmse_complex": point[complex_],
            "diff": point[simple] - point[complex_],
            "diff_lo90": c90[0], "diff_hi90": c90[1], "diff_lo95": c95[0], "diff_hi95": c95[1],
            "reduction": 1 - point[complex_] / point[simple], "red_lo95": r95[0], "red_hi95": r95[1],
            "equivalence": m.equivalence_verdict(c90, c95), "material_5pct": m.material_verdict(r95), **extra}


def table(df, cols):
    """Markdown table. cols: list of (column, heading, format or None)."""
    out = ["| " + " | ".join(h for _, h, _ in cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(str(r[c]) if f is None else format(r[c], f) for c, _, f in cols) + " |")
    return out + [""]


def with_ci(df):
    d = df.copy()
    d["pair"] = d["simpler"] + " vs " + d["more_complex"]
    d["ci90"] = [f"{a:+.4f} to {b:+.4f}" for a, b in zip(d["diff_lo90"], d["diff_hi90"])]
    d["ci95"] = [f"{a:+.4f} to {b:+.4f}" for a, b in zip(d["diff_lo95"], d["diff_hi95"])]
    d["red"] = [f"{100*a:.1f}% ({100*b:.1f} to {100*c:.1f})"
                for a, b, c in zip(d["reduction"], d["red_lo95"], d["red_hi95"])]
    return d


def main(run_id):
    out = ROOT / "results/E3a_damped_persistence" / run_id
    out.mkdir(parents=True, exist_ok=False)
    raw, hashes = m.load_frozen(ROOT)
    feats, calendar = m.build_features(raw)
    pred, folds = m.run_folds(feats)
    worst = check_against_phase1(pred)
    print(f"Phase I check passed: {len(pred)} targets, largest differences {worst}")
    if pred[MODELS + SENSITIVITY].isna().any().any():
        raise RuntimeError("Missing forecasts found")

    pred["season"] = pred["date"].dt.month.map(SEASONS)
    pred.assign(date=pred["date"].dt.strftime("%Y-%m-%d")).to_csv(out / "predictions.csv", index=False)

    # fitted parameters
    rows = []
    for f in folds:
        r = {"site_no": f["site_no"], "fold": f["fold"], "n_train": len(f["train"]), "n_test": len(f["test"]),
             "train_start": f["train"]["date"].min().date(), "train_end": f["train"]["date"].max().date(),
             "cutoff": f["cutoff"].date(), "phi": f["phi"], "phi_1h": f["damped"][1][1],
             "phi_3h": f["damped"][3][1], "phi_outside_0_1": not 0 <= f["phi"] <= 1,
             "ridge_alpha": f["ridge"].alpha, "ridge_intercept": f["ridge"].intercept_}
        r.update({f"clim_b{i}": b for i, b in enumerate(f["beta"])})
        r.update({f"ridge_{n}": c for n, c in zip(m.FEATURES, f["ridge"].coef_)})
        rows.append(r)
    params = pd.DataFrame(rows)
    params.to_csv(out / "parameters.csv", index=False)

    # point metrics at every level
    met = []
    every = list(groups(pred)) + [("station_season", f"{s} {q}", g)
                                  for (s, q), g in pred.groupby(["site_no", "season"])]
    for level, name, g in every:
        for mod in MODELS + (SENSITIVITY if level == "pooled" else []):
            e = g[mod] - g["y"]
            met.append({"level": level, "group": name, "model": mod, "n": len(g),
                        "rmse": m.rmse(g["y"], g[mod]), "mae": float(e.abs().mean()), "mean_error": float(e.mean())})
    met = pd.DataFrame(met)
    met.to_csv(out / "metrics.csv", index=False)

    # paired comparisons with the main 30-day blocks
    comp = []
    for level, name, g in groups(pred):
        boot, _, nb = m.block_bootstrap(g, MODELS, MAIN_BLOCK)
        point = {x: m.rmse(g["y"], g[x]) for x in MODELS}
        for a, b in PAIRS:
            comp.append(compare(level, name, boot, point, a, b,
                                {"n": len(g), "n_blocks": nb, "dm": m.diebold_mariano(g, a, b)}))
    comp = pd.DataFrame(comp)
    comp.to_csv(out / "comparisons.csv", index=False)

    # sensitivity of the pooled result
    sens, allm = [], MODELS + SENSITIVITY
    point = {x: m.rmse(pred["y"], pred[x]) for x in allm}
    st = {x: float(np.mean([m.rmse(g["y"], g[x]) for _, g in pred.groupby("site_no")])) for x in allm}
    for L in (MAIN_BLOCK,) + OTHER_BLOCKS:
        boot, macro, nb = m.block_bootstrap(pred, allm, L)
        for d in ("Damped",) + tuple(SENSITIVITY):
            sens.append(compare("pooled", f"{L}-day blocks", boot, point, d, "Ridge", {"n_blocks": nb}))
        if L == MAIN_BLOCK:
            sens.append(compare("mean of station RMSEs", f"{L}-day blocks", macro, st, *PRIMARY, {"n_blocks": nb}))
            boot2, _, _ = m.block_bootstrap(pred, allm, L, resample_stations=True)
            sens.append(compare("pooled, stations also resampled", f"{L}-day blocks", boot2, point, *PRIMARY,
                                {"n_blocks": nb}))
    sens = pd.DataFrame(sens)
    sens.to_csv(out / "sensitivity.csv", index=False)

    # on how many observed days could each kind of model have issued a forecast?
    av = []
    for f in folds:
        c = calendar[(calendar["site_no"] == f["site_no"]) & (calendar["date"] >= f["cutoff"])
                     & (calendar["date"] < f["test_end"])]
        obs = c[c["temp_c"].notna()]
        av.append({"site_no": f["site_no"], "fold": f["fold"], "calendar_days": len(c), "observed_targets": len(obs),
                   "yesterday_available": int(obs["lag_1"].notna().sum()),
                   "all_7_days_available": int(obs["roll_std_7"].notna().sum())})
    av = pd.DataFrame(av)
    av.to_csv(out / "availability.csv", index=False)

    # figure
    s = comp[(comp["simpler"] == PRIMARY[0]) & (comp["more_complex"] == PRIMARY[1])
             & comp["level"].isin(["pooled", "station", "fold", "season"])].iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 5.5))
    pos = np.arange(len(s))
    ax.axvspan(-m.MARGIN, m.MARGIN, color="0.88", label="practical equivalence (within 0.02 °C)")
    ax.axvline(0, color="0.4", lw=0.8)
    ax.hlines(pos, s["diff_lo95"], s["diff_hi95"], color="tab:blue", lw=1.2, label="95% interval")
    ax.hlines(pos, s["diff_lo90"], s["diff_hi90"], color="tab:blue", lw=3.5, label="90% interval")
    ax.plot(s["diff"], pos, "o", color="black", ms=4)
    ax.set_yticks(pos, [f"{a}: {b}" for a, b in zip(s["level"], s["group"])], fontsize=8)
    ax.set_xlabel("RMSE(damped persistence) − RMSE(ridge), °C   (right: ridge better)")
    ax.legend(fontsize=7, loc="best")
    fig.tight_layout()
    fig.savefig(out / "damped_vs_ridge.png", dpi=200)
    plt.close(fig)

    # report
    p = comp[(comp["level"] == "pooled") & (comp["simpler"] == PRIMARY[0]) & (comp["more_complex"] == PRIMARY[1])].iloc[0]
    robust = sens[(sens["level"] == "pooled")]["equivalence"].nunique() == 1
    L = ["# E3a results: accuracy", "",
         "**Exploratory extension on previously examined Phase I data. Not independent validation.** "
         "Rules were fixed in `plan.md` before the run.", "",
         f"Run {run_id}. {len(pred):,} identical targets, 8 stations, 2 folds, one day ahead.", "",
         "## Primary result: damped persistence vs ridge (pooled)", "",
         f"- RMSE: damped persistence {p['rmse_simpler']:.4f}, ridge {p['rmse_complex']:.4f} °C",
         f"- Difference (damped − ridge): {p['diff']:+.4f} °C; 90% interval {p['diff_lo90']:+.4f} to {p['diff_hi90']:+.4f}; "
         f"95% interval {p['diff_lo95']:+.4f} to {p['diff_hi95']:+.4f}",
         f"- Equivalence rule (±0.02 °C): **{p['equivalence']}**",
         f"- Ridge RMSE reduction vs damped persistence: {100*p['reduction']:.1f}% "
         f"(95% interval {100*p['red_lo95']:.1f}% to {100*p['red_hi95']:.1f}%); 5% rule: **{p['material_5pct']}**",
         f"- Diebold-Mariano cross-check: {p['dm']:.2f} (positive favours ridge)",
         f"- Same conclusion for all block lengths and harmonic choices: **{'yes' if robust else 'NO - not robust'}**", "",
         "Differences below are always RMSE(first) − RMSE(second); positive means the second model is better.", ""]
    mcols = [("group", "Group", None), ("n", "Targets", ",")] + [(x, x, ".4f") for x in MODELS]
    ccols = [("group", "Group", None), ("diff", "Difference", "+.4f"), ("ci90", "90% interval", None),
             ("ci95", "95% interval", None), ("equivalence", "Equivalence rule", None),
             ("red", "Reduction (95%)", None), ("material_5pct", "5% rule", None), ("n_blocks", "Blocks", None)]
    c = with_ci(comp)
    L += ["## Pooled: every comparison", ""]
    L += table(c[c["level"] == "pooled"], [("pair", "Pair", None)] + ccols[1:] + [("dm", "DM", ".2f")])
    for level, title in (("pooled", "Pooled"), ("station", "Station"), ("fold", "Fold"), ("season", "Season"),
                         ("station_fold", "Station-fold"), ("station_season", "Station-season (point estimates only)")):
        w = met[(met["level"] == level) & met["model"].isin(MODELS)].pivot(
            index=["group", "n"], columns="model", values="rmse").reset_index()
        L += [f"## {title}: RMSE (°C)", ""] + table(w, mcols)
        if level in ("station", "fold", "season", "station_fold"):
            q = c[(c["level"] == level) & (c["pair"] == "Damped vs Ridge")]
            L += [f"### {title}: damped persistence vs ridge", ""] + table(q, ccols)
    pm = met[met["level"] == "pooled"]
    L += ["## Pooled: other error measures", ""] + table(
        pm, [("model", "Model", None), ("rmse", "RMSE", ".4f"), ("mae", "MAE", ".4f"), ("mean_error", "Mean error", "+.4f")])
    L += ["## Sensitivity of the pooled result", ""] + table(
        with_ci(sens), [("level", "Quantity", None), ("pair", "Pair", None)] + ccols)
    L += ["## Fitted damping", ""] + table(
        params, [("site_no", "Station", None), ("fold", "Fold", None), ("n_train", "Training rows", ","),
                 ("phi", "phi", ".4f"), ("phi_1h", "phi, 1 harmonic", ".4f"), ("phi_3h", "phi, 3 harmonics", ".4f"),
                 ("phi_outside_0_1", "Outside 0-1", None), ("ridge_alpha", "Ridge alpha", None)])
    t = av[["observed_targets", "yesterday_available", "all_7_days_available"]].sum()
    L += ["## Days on which a forecast could be issued", "",
          f"Of {t['observed_targets']:,} observed target days in the test windows, yesterday's reading existed for "
          f"{t['yesterday_available']:,} ({100*t['yesterday_available']/t['observed_targets']:.1f}%; naive, damped) and all seven "
          f"previous days for {t['all_7_days_available']:,} ({100*t['all_7_days_available']/t['observed_targets']:.1f}%; ridge). "
          "Days with no observed target cannot be counted here. Accuracy above uses only the shared targets.", "",
          "![Damped vs ridge](damped_vs_ridge.png)", ""]
    (out / "report_accuracy.md").write_text("\n".join(L), encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps({
        "experiment": "E3a", "run_id": run_id, "status": "exploratory; previously examined data",
        "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
        "scikit_learn": sklearn.__version__, "platform": platform.platform(), "seed": m.SEED, "bootstrap_replicates": 10000,
        "main_block_days": MAIN_BLOCK, "margin_deg_c": m.MARGIN, "material_reduction": m.MATERIAL,
        "main_harmonics": m.MAIN_HARMONICS, "data_sha256": hashes, "phase1_check_max_abs_diff": worst,
        "code_sha256": {x: m.sha256(ROOT / x) for x in ("src/e3a_models.py", "tests/test_e3a.py",
                        "experiments/E3a_damped_persistence/run_e3a.py", "experiments/E3a_damped_persistence/plan.md")},
    }, indent=2), encoding="utf-8")
    print(f"PRIMARY: difference {p['diff']:+.4f} C, 90% {p['diff_lo90']:+.4f} to {p['diff_hi90']:+.4f} -> {p['equivalence']}")


if __name__ == "__main__":
    main(sys.argv[1])
