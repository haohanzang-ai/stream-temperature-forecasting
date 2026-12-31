#!/usr/bin/env python3
"""Redraw the accuracy-vs-cost figure for single-column IEEE print.

The script's own plot put seasonal persistence (4.59 degC) on the same linear
axis as everything else (0.68-0.78 degC), so the six methods the paper is
actually about collapsed into one indistinguishable blob at the bottom. This
version breaks the y-axis so both regions are legible, encodes family by
marker SHAPE as well as hue (the figure has to survive greyscale printing and
CVD), and labels families directly instead of spending a legend box on them.
"""
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ART = sys.argv[1]
OUT = sys.argv[2]

d = pd.read_csv(f"{ART}/pareto_frontier.csv")

STYLE = {  # hue validated: CVD dE 11.0, contrast all >= 3:1
    "Ridge":                ("#0072B2", "o", "Ridge"),
    "RandomForest":         ("#009E73", "s", "Random forest"),
    "GBM":                  ("#D55E00", "^", "Grad. boosting"),
    "GRU":                  ("#7B3294", "D", "GRU"),
    "Naive Persistence":    ("#555555", "P", "Naive pers."),
    "Seasonal Persistence": ("#555555", "X", "Seasonal pers."),
}

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.size": 7, "axes.linewidth": 0.5,
    "xtick.major.width": 0.5, "ytick.major.width": 0.5,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5,
})

fig, (hi, lo) = plt.subplots(
    2, 1, sharex=True, figsize=(3.45, 2.25), dpi=400,
    gridspec_kw={"height_ratios": [1, 5], "hspace": 0.07})

cluster = d[d["model"] != "Seasonal Persistence"]
lo_min, lo_max = cluster["rmse"].min(), cluster["rmse"].max()
pad = (lo_max - lo_min) * 0.28
lo.set_ylim(lo_min - pad, lo_max + pad)
seas = d[d["model"] == "Seasonal Persistence"]["rmse"].iloc[0]
hi.set_ylim(seas - 0.09, seas + 0.09)

for ax in (hi, lo):
    ax.set_xscale("log")
    ax.grid(True, which="major", lw=0.3, color="#d9d9d9", zorder=0)
    ax.minorticks_off()          # log minor ticks leaked into the axis break
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)

# frontier drawn first so markers sit on top of it
fr = d[d["on_pareto_frontier"]].sort_values("latency_mean_ms")
for ax in (hi, lo):
    ax.plot(fr["latency_mean_ms"], fr["rmse"], ls=(0, (4, 2)), lw=0.7,
            color="#444444", zorder=2)

for fam, (c, mk, _) in STYLE.items():
    sub = d[d["model"] == fam]
    if sub.empty:
        continue
    ax = hi if fam == "Seasonal Persistence" else lo
    on = sub[sub["on_pareto_frontier"]]
    off = sub[~sub["on_pareto_frontier"]]
    ax.scatter(off["latency_mean_ms"], off["rmse"], s=22, marker=mk,
               facecolors="white", edgecolors=c, linewidths=0.9, zorder=3)
    ax.scatter(on["latency_mean_ms"], on["rmse"], s=22, marker=mk,
               color=c, edgecolors="white", linewidths=0.5, zorder=4)

# broken-axis slashes
kw = dict(marker=[(-1, -0.6), (1, 0.6)], markersize=4, linestyle="none",
          color="#444444", mec="#444444", mew=0.7, clip_on=False)
hi.plot([0, 1], [0, 0], transform=hi.transAxes, **kw)
lo.plot([0, 1], [1, 1], transform=lo.transAxes, **kw)
hi.spines["bottom"].set_visible(False)
lo.spines["top"].set_visible(False)
hi.tick_params(axis="x", which="both", bottom=False, labelbottom=False)
hi.set_yticks([round(seas, 1)])

# direct labels: identity is never colour-alone
LAB = {
    "Ridge":             (-24, 4),
    "RandomForest":      (-52, -12),
    "GBM":               (-46, 6),
    "GRU":               (-2, -14),
    "Naive Persistence": (6, 2),
}
for fam, (dx, dy) in LAB.items():
    sub = d[d["model"] == fam]
    if sub.empty:
        continue
    b = sub.loc[sub["rmse"].idxmin()]
    lo.annotate(STYLE[fam][2], (b["latency_mean_ms"], b["rmse"]),
                textcoords="offset points", xytext=(dx, dy),
                fontsize=6, color=STYLE[fam][0], zorder=5)
hi.annotate(STYLE["Seasonal Persistence"][2], (seas_x := d[d["model"] == "Seasonal Persistence"]["latency_mean_ms"].iloc[0], seas),
            textcoords="offset points", xytext=(6, -2), fontsize=6, color="#555555")

lo.set_xlabel("Mean single-prediction latency (ms, log scale)", fontsize=7)
fig.supylabel("Test RMSE (°C)", fontsize=7, x=0.015)
hi.annotate("filled = on Pareto frontier", xy=(0.99, 1.30), xycoords="axes fraction",
            ha="right", va="bottom", fontsize=6, color="#555555")
lo.set_xlim(right=lo.get_xlim()[1] * 2.2)
fig.subplots_adjust(left=0.155, right=0.985, top=0.86, bottom=0.195)
fig.savefig(OUT)
print(f"wrote {OUT}")
print(fr[["model", "config", "rmse", "latency_mean_ms"]].to_string(index=False))
