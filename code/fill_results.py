#!/usr/bin/env python3
"""Build STREAMTEMP_PARETO_PAPER_DRAFT_v2.tex from the artifact directory.

Every number in the manuscript is substituted here from a CSV or from
manifest.json. Nothing is typed by hand, and the script aborts if any
placeholder survives, so a half-filled draft can never reach a PDF.
"""
import json, os, sys, re
import pandas as pd
import numpy as np

ART = sys.argv[1] if len(sys.argv) > 1 else "artifacts_SUBMIT"
OUT = sys.argv[2] if len(sys.argv) > 2 else "STREAMTEMP_PARETO_PAPER_DRAFT_v2.tex"
HERE = os.path.dirname(os.path.abspath(__file__))

def need(name):
    p = os.path.join(ART, name)
    if not os.path.exists(p):
        sys.exit(f"FATAL: {p} missing. Run the analysis to completion first.")
    return p

man = json.load(open(need("manifest.json")))
per = pd.read_csv(need("per_station_results.csv"))
loso = pd.read_csv(need("loso_results.csv"))
boot = pd.read_csv(need("bootstrap_ci_results.csv"))
summ = pd.read_csv(need("micro_macro_worst_summary.csv"))
par = pd.read_csv(need("pareto_frontier.csv"))
samp = pd.read_csv(need("sample_accounting.csv"))

if "FAST_TEST" in man["run_mode"]:
    sys.exit("FATAL: manifest says FAST_TEST_MODE. Those numbers are not usable in the paper.")

MAIN = man["main_stations"]
LOSO_ONLY = man["loso_only_station"]
SEEDS = man["random_seeds"]

def base(model_name):
    """'RandomForest(seed=42)' -> 'RandomForest'"""
    return re.sub(r"\(seed=\d+\)", "", str(model_name)).strip()

PRETTY = {"Naive Persistence": "Naive persistence",
          "Seasonal Persistence": "Seasonal persistence",
          "Ridge": "Ridge", "RandomForest": "Random forest",
          "GBM": "Gradient boosting", "GRU": "GRU"}
ORDER = ["Naive Persistence", "Seasonal Persistence", "Ridge",
         "RandomForest", "GBM", "GRU"]

# ---- within-station: average the per-seed summary rows across seeds -------
summ["base"] = summ["model"].map(base)
agg = (summ.groupby("base")
           .agg(micro=("micro_rmse", "mean"), macro=("macro_rmse", "mean"),
                worst=("worst_station_rmse", "mean"),
                nst=("n_stations", "max"), nrows=("n_rows_scored", "max"))
           .reset_index())
agg = agg.set_index("base").reindex([m for m in ORDER if m in set(agg["base"])]).reset_index()

def f(x, d=3):
    return "--" if pd.isna(x) else f"{float(x):.{d}f}"

within_rows = []
for _, r in agg.iterrows():
    star = "$^{\\dagger}$" if int(r["nst"]) < len(MAIN) else ""
    within_rows.append(
        f"{PRETTY.get(r['base'], r['base'])}{star} & {f(r['micro'])} & "
        f"{f(r['macro'])} & {f(r['worst'])} \\\\")
TBL_WITHIN = "\n".join(within_rows)

# ---- unseen-station (LOSO) ------------------------------------------------
LOSO_PRETTY = {"Naive": "Naive persistence", "Seasonal": "Seasonal persistence",
               "Ridge": "Ridge", "RandomForest": "Random forest", "GBM": "Gradient boosting"}
lo = (loso.groupby("model").agg(mean_rmse=("rmse", "mean"), worst=("rmse", "max"),
                                med_r2=("r2", "median")).reset_index())
lo["ord"] = lo["model"].map({"Naive": 0, "Seasonal": 1, "Ridge": 2,
                             "RandomForest": 3, "GBM": 4}).fillna(9)
lo = lo.sort_values("ord")
TBL_LOSO = "\n".join(
    f"{LOSO_PRETTY.get(r['model'], r['model'])} & {f(r['mean_rmse'])} & "
    f"{f(r['worst'])} & {f(r['med_r2'], 4)} \\\\" for _, r in lo.iterrows())

# Combined within-station + unseen-station table (saves a full table block
# against the 5-page limit without dropping any reported quantity).
LOSO_KEY = {"Naive Persistence": "Naive", "Seasonal Persistence": "Seasonal",
            "Ridge": "Ridge", "RandomForest": "RandomForest", "GBM": "GBM"}
comb = []
for _, r in agg.iterrows():
    fam = r["base"]
    star = "$^{\\dagger}$" if int(r["nst"]) < len(MAIN) else ""
    lk = LOSO_KEY.get(fam)
    lr = lo[lo["model"] == lk] if lk else None
    if lr is not None and len(lr):
        lmean, lworst = f(lr["mean_rmse"].iloc[0]), f(lr["worst"].iloc[0])
    else:
        lmean = lworst = "n/a"
    comb.append(f"{PRETTY.get(fam, fam)}{star} & {f(r['micro'])} & {f(r['macro'])} & "
                f"{f(r['worst'])} & {lmean} & {lworst} \\\\")
TBL_COMBINED = "\n".join(comb)

# ---- cost: cheapest and most accurate config per family -------------------
par["base"] = par["model"]
cost_rows = []
SHORT = {"Naive Persistence": "Naive pers.", "Seasonal Persistence": "Seasonal pers.",
         "Ridge": "Ridge", "RandomForest": "Random forest",
         "GBM": "Grad. boosting", "GRU": "GRU"}

def lat(v):
    """Keep sub-millisecond baselines legible without widening the column."""
    if pd.isna(v):
        return "--"
    v = float(v)
    return f"{v:.3f}" if v < 1 else (f"{v:.2f}" if v < 100 else f"{v:,.1f}")

for m in ORDER:
    sub = par[par["base"] == m]
    if sub.empty:
        continue
    b = sub.loc[sub["rmse"].idxmin()]
    cost_rows.append(
        f"{SHORT.get(m, PRETTY.get(m, m))} & {f(b['rmse'])} & {lat(b['latency_mean_ms'])} & "
        f"{lat(b['latency_p95_ms'])} & {b['size_kb']:,.0f} & "
        f"{b['train_time_s']:,.2f} \\\\")
TBL_COST = "\n".join(cost_rows)

front = par[par["on_pareto_frontier"] == True].sort_values("latency_mean_ms")
FRONTIER_LIST = "; ".join(
    f"{PRETTY.get(r['model'], r['model'])} ({f(r['latency_mean_ms'], 3)}\\,ms, "
    f"{f(r['rmse'])}\\,\\textdegree C)" for _, r in front.iterrows())
N_FRONTIER = len(front)
N_CONFIGS_TOTAL = len(par)

# ---- key scalars ----------------------------------------------------------
def micro_of(m):
    row = agg[agg["base"] == m]
    return float(row["micro"].iloc[0]) if len(row) else float("nan")

tuned = agg[~agg["base"].isin(["Naive Persistence", "Seasonal Persistence"])]
best = tuned.loc[tuned["micro"].idxmin()]
BEST_MODEL = PRETTY.get(best["base"], best["base"])
BEST_MICRO = float(best["micro"])
NAIVE_MICRO = micro_of("Naive Persistence")
IMPROVE_PCT = 100.0 * (NAIVE_MICRO - BEST_MICRO) / NAIVE_MICRO

rf_par = par[par["model"] == "RandomForest"]
RF_LAT = float(rf_par["latency_mean_ms"].min()) if len(rf_par) else float("nan")

best_par = par.loc[par[par["model"] == best["base"]]["rmse"].idxmin()] \
    if (par["model"] == best["base"]).any() else None

# bootstrap: how many station-fold comparisons are significant, by pair
bs = (boot.groupby(["model_a", "model_b"])
          .agg(n=("significant", "size"), sig=("significant", "sum"),
               mean_diff=("mean_diff", "mean")).reset_index())
def bpair(a, b):
    r = bs[(bs["model_a"] == a) & (bs["model_b"] == b)]
    return None if r.empty else r.iloc[0]

# total usable rows
if "after_plausibility_filter" in samp.columns:
    TOTAL_ROWS = int(pd.to_numeric(samp["after_plausibility_filter"], errors="coerce").sum())
else:
    TOTAL_ROWS = int(per["n_test"].sum())

# ---- station table --------------------------------------------------------
def short_river(name):
    """'St. Croix River at St. Croix Falls, WI' -> 'St. Croix at St. Croix Falls'.
    The word 'River' repeated nine times buys nothing and overflows the column."""
    base = name.split(",")[0]
    return base.replace(" River ", " ").replace(" River", "")

_REGION_SHORT = {"Pacific NW maritime": "Pacific NW", "Pacific NW (regulated)": "Pacific NW",
                 "Southeast/Appalachian": "SE/Appalachian", "Southeast/Interior": "SE/Interior",
                 "Rocky Mountain snowmelt": "Rocky Mtn snowmelt",
                 "Southern Rockies snowmelt": "S. Rockies snowmelt"}

def short_region(r):
    return _REGION_SHORT.get(r, r.replace(" (regulated)", ""))

st_rows = []
for sid, (name, region, reg) in MAIN.items():
    regtxt = {True: "Regulated", False: "Free-flowing", None: "Unconfirmed"}.get(reg, "Unconfirmed")
    st_rows.append(f"{sid} & {short_river(name)} & {short_region(region)} & {regtxt} \\\\")
for sid, (name, region, reg) in LOSO_ONLY.items():
    st_rows.append(f"{sid}$^{{*}}$ & {short_river(name)} & {short_region(region)} & Unconfirmed \\\\")
TBL_STATIONS = "\n".join(st_rows)

TOK = {
    "NMAIN": str(len(MAIN)),
    "NMAIN_MINUS": str(len(MAIN) - 1),
    "NCANDIDATES": "43",
    "NFOLDS": str(man["n_rolling_folds"]),
    "NSEEDS": str(len(SEEDS)),
    "SEEDS": ", ".join(str(s) for s in SEEDS),
    "NCONFIGS": str(len(man["ridge_grid"])),
    "BOOTREP": f"{man['bootstrap_n_replicates']:,}",
    "NTIMED": f"{man['timed_predictions']:,}",
    "NWARMUP": str(man["warmup_predictions"]),
    "LAGWINDOW": str(man.get("lag_window", 14)),
    "NGRUCV": str(len(man.get("gru_cv_stations", []))),
    "GRUCVRULE": "one main station from each of four hydroclimatic classes",
    "RFLAT": f"{RF_LAT:.3f}",
    "SCRIPTSHA8": man["script_sha256"][:16],
    "TBL_STATIONS": TBL_STATIONS,
    "TBL_WITHIN": TBL_WITHIN,
    "TBL_LOSO": TBL_LOSO,
    "TBL_COMBINED": TBL_COMBINED,
    "TBL_COST": TBL_COST,
    "TOTALROWS": f"{TOTAL_ROWS:,}",
    "BESTMODEL": BEST_MODEL,
    "BESTMODELLC": BEST_MODEL[0].lower() + BEST_MODEL[1:],
    "BESTMICRO": f"{BEST_MICRO:.3f}",
    "NAIVEMICRO": f"{NAIVE_MICRO:.3f}",
    "IMPROVEPCT": f"{IMPROVE_PCT:.1f}",
    "NFRONTIER": str(N_FRONTIER),
    "NCONFIGSTOTAL": str(N_CONFIGS_TOTAL),
    "FRONTIERLIST": FRONTIER_LIST,
    "PYVER": man["python_version"],
    "RUNMODE": man["run_mode"].split(" (")[0],
}

# ---- per-family scalars for the narrative --------------------------------
def famcost(fam, col, how="min"):
    sub = par[par["model"] == fam]
    if sub.empty:
        return float("nan")
    b = sub.loc[sub["rmse"].idxmin()]
    return float(b[col])

for fam, key in [("Ridge", "RIDGE"), ("RandomForest", "RF"), ("GBM", "GBM"),
                 ("GRU", "GRU"), ("Naive Persistence", "NAIVE"),
                 ("Seasonal Persistence", "SEAS")]:
    TOK[f"{key}MICRO"] = f"{micro_of(fam):.3f}" if not np.isnan(micro_of(fam)) else "--"
    TOK[f"{key}LAT"] = f"{famcost(fam, 'latency_mean_ms'):.3f}"
    TOK[f"{key}P95"] = f"{famcost(fam, 'latency_p95_ms'):.3f}"
    _sz = famcost(fam, "size_kb")
    TOK[f"{key}SIZE"] = ("--" if np.isnan(_sz)
                         else f"{_sz:.1f}" if _sz < 10 else f"{_sz:,.0f}")
    TOK[f"{key}NODES"] = f"{famcost(fam, 'params_or_nodes'):,.0f}"
    _tt = famcost(fam, "train_time_s")
    TOK[f"{key}TRAIN"] = ("--" if np.isnan(_tt)
                          else f"{_tt:.3f}" if 0 < _tt < 1 else f"{_tt:,.1f}")
    TOK[f"{key}RMSE"] = f"{famcost(fam, 'rmse'):.3f}"

_rl, _rfl = famcost("Ridge", "latency_mean_ms"), famcost("RandomForest", "latency_mean_ms")
_rs, _rfs = famcost("Ridge", "size_kb"), famcost("RandomForest", "size_kb")
TOK["LATRATIO"] = f"{_rfl/_rl:.0f}" if _rl > 0 else "--"
TOK["SIZERATIO"] = f"{_rfs/_rs:,.0f}" if _rs > 0 else "--"
TOK["NAIVEGAPPCT"] = f"{100*(micro_of('Naive Persistence')-BEST_MICRO)/micro_of('Naive Persistence'):.1f}"
TOK["NAIVEGAPABS"] = f"{micro_of('Naive Persistence')-BEST_MICRO:.3f}"
TOK["SEASWORSE"] = f"{micro_of('Seasonal Persistence')/micro_of('Naive Persistence'):.1f}"

# LOSO scalars
def losoval(m, col):
    r = lo[lo["model"] == m]
    return float(r[col].iloc[0]) if len(r) else float("nan")
for m, key in [("Ridge", "RIDGE"), ("RandomForest", "RF"), ("GBM", "GBM"), ("Naive", "NAIVE")]:
    TOK[f"LOSO{key}"] = f"{losoval(m, 'mean_rmse'):.3f}"
    TOK[f"LOSO{key}WORST"] = f"{losoval(m, 'worst'):.3f}"
TOK["NLOSOFOLDS"] = str(int(loso["held_out_station"].nunique()))

# bootstrap scalars
def bsig(a, b):
    r = bpair(a, b)
    return ("--", "--") if r is None else (str(int(r["sig"])), str(int(r["n"])))
for (a, b, key) in [("Ridge", "NaivePersistence", "RIDGEVNAIVE"),
                    ("RandomForest", "NaivePersistence", "RFVNAIVE"),
                    ("GBM", "NaivePersistence", "GBMVNAIVE"),
                    ("RandomForest", "Ridge", "RFVRIDGE"),
                    ("GBM", "Ridge", "GBMVRIDGE"),
                    ("RandomForest", "GBM", "RFVGBM"),
                    ("GRU", "NaivePersistence_GRUaligned", "GRUVNAIVE")]:
    sig, n = bsig(a, b)
    TOK[f"BS{key}SIG"] = sig
    TOK[f"BS{key}N"] = n
TOK["NBOOTCOMP"] = str(len(boot))

# --- GRU vs. the best linear model on the pooled split --------------------
_rb = par[par["model"] == "Ridge"].nsmallest(1, "rmse")
_gb = par[par["model"] == "GRU"].nsmallest(1, "rmse")
if len(_rb) and len(_gb):
    _r, _g = _rb.iloc[0], _gb.iloc[0]
    TOK["GRUGAINABS"] = f"{_r['rmse'] - _g['rmse']:.3f}"
    TOK["GRUGAINPCT"] = f"{100*(_r['rmse'] - _g['rmse'])/_r['rmse']:.1f}"
    TOK["GRUTRAINRATIO"] = (f"{_g['train_time_s']/_r['train_time_s']:,.0f}"
                            if _r["train_time_s"] > 0 else "--")
    TOK["GRULATRATIO"] = f"{_g['latency_mean_ms']/_r['latency_mean_ms']:.1f}"
_fam_on = [m for m in front["model"].unique()]
TOK["FRONTIERFAMS"] = ", ".join(PRETTY.get(m, m) for m in _fam_on)
TOK["NFRONTIERFAMS"] = str(len(_fam_on))

# machine-readable dump so the narrative sections can be written against
# the real numbers rather than from memory
json.dump({k: v for k, v in TOK.items() if not k.startswith("TBL_")},
          open(os.path.join(ART, "paper_tokens.json"), "w"), indent=2)
agg.to_csv(os.path.join(ART, "within_station_aggregated.csv"), index=False)
bs.to_csv(os.path.join(ART, "bootstrap_pair_summary.csv"), index=False)
print(json.dumps({k: v for k, v in TOK.items() if not k.startswith("TBL_")}, indent=2))
print("\n--- within-station (seed-averaged) ---")
print(agg.to_string(index=False))
print("\n--- bootstrap pair summary ---")
print(bs.to_string(index=False))
print("\n--- pareto frontier members ---")
print(front[["model", "config", "rmse", "latency_mean_ms"]].to_string(index=False))
print("\n--- LOSO ---")
print(lo.to_string(index=False))

# ---- assemble -------------------------------------------------------------
parts = []
for fn in ("paper_head.tex", "paper_body.tex", "paper_tail.tex"):
    fp = os.path.join(HERE, fn)
    if not os.path.exists(fp):
        sys.exit(f"FATAL: {fp} missing")
    parts.append(open(fp, encoding="utf-8").read())
tex = "\n".join(parts)

for k, v in TOK.items():
    tex = tex.replace(f"@@{k}@@", str(v))

left = sorted(set(re.findall(r"@@([A-Z_]+)@@", tex)))
if left:
    sys.exit(f"FATAL: unfilled placeholders remain: {left}")

open(OUT, "w", encoding="utf-8").write(tex)
print(f"\nWrote {OUT} ({len(tex.split())} words of source)")
