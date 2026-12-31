#!/usr/bin/env python3
"""V2 slide-9 figure: accuracy vs time per prediction on the pooled benchmark, read from
artifacts_CALENDAR/pareto_frontier.csv (final v3 run). Arial, 8.4 x 5.0 in (on-slide size).
- y: RMSE on the 7,567 matched test station-days scored by every model
- x: mean single-row prediction latency (ms), log scale, one desktop CPU, one run
- large markers: validation-selected configuration of each family; gray dots: the other one
- frontier recomputed over all 10 configurations with the dominance definition
  (E_A <= E_B and L_A <= L_B, at least one strict) and checked against the CSV flag.
"""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FixedFormatter

HERE = os.path.dirname(os.path.abspath(__file__))
d = pd.read_csv(os.path.join(HERE, "artifacts_CALENDAR", "pareto_frontier.csv"))
r = d["rmse_matched"].to_numpy(float)
l = d["latency_mean_ms"].to_numpy(float)
nd = np.ones(len(d), bool)
for i in range(len(d)):
    for j in range(len(d)):
        if i != j and r[j] <= r[i] and l[j] <= l[i] and (r[j] < r[i] or l[j] < l[i]):
            nd[i] = False
            break
csv_flag = d["on_pareto_frontier_matched"].astype(str).str.lower().eq("true").to_numpy()
if not np.array_equal(nd, csv_flag):
    raise SystemExit("Frontier recomputation disagrees with pareto_frontier.csv - stop and check.")
d["nondominated"] = nd
sel_idx = d.groupby("model")["val_rmse"].idxmin()
d["selected"] = d.index.isin(sel_idx)
sel = d.loc[sel_idx].set_index("model")

TEAL, NAVY, INK, SLATE = "#007A87", "#1F3A5F", "#252B33", "#64748B"
plt.rcParams.update({"font.family": "sans-serif",
                     "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
                     "axes.linewidth": 1.0})

fig, ax = plt.subplots(figsize=(8.4, 5.0), dpi=220)
ax.set_xscale("log")
ax.set_xlim(0.001, 300)
ax.set_ylim(0.555, 0.75)
# favourable region: lower error and faster than ridge
ax.axvspan(0.001, 0.743, ymin=0, ymax=(0.587 - 0.555) / (0.75 - 0.555), color="#E6F2F3", zorder=0)
ax.grid(True, which="major", lw=0.8, color="#E8EBEF", zorder=1)
ax.minorticks_off()
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ticks = [0.001, 0.01, 0.1, 1, 10, 100]
ax.xaxis.set_major_locator(FixedLocator(ticks))
ax.xaxis.set_major_formatter(FixedFormatter(["0.001", "0.01", "0.1", "1", "10", "100"]))
ax.tick_params(labelsize=15, colors=SLATE)

fr = d[d["nondominated"]].sort_values("latency_mean_ms")
ax.plot(fr["latency_mean_ms"], fr["rmse_matched"], color=TEAL, lw=2.5, ls=(0, (6, 3)), zorder=2)
other = d[~d["selected"] & (d["rmse_matched"] < 0.75)]
ax.scatter(other["latency_mean_ms"], other["rmse_matched"], s=40, color="#B8C0CB", zorder=3)

def P(m):
    return float(sel.loc[m, "latency_mean_ms"]), float(sel.loc[m, "rmse_matched"])

naive, ridge, gru, gbm, rf = P("Naive Persistence"), P("Ridge"), P("GRU"), P("GBM"), P("RandomForest")
for (x, y) in (gru, gbm, rf):
    ax.scatter([x], [y], s=150, marker="o", facecolors="white", edgecolors=INK, linewidths=2, zorder=4)
ax.scatter([naive[0]], [naive[1]], s=170, marker="o", color=NAVY, zorder=5)
ax.scatter([ridge[0]], [ridge[1]], s=230, marker="o", color=TEAL, zorder=6)

def lab(txt, xy, off, color=INK, bold=False, ha="left", line=True):
    ax.annotate(txt, xy, xytext=off, textcoords="offset points", fontsize=15, color=color,
                fontweight="bold" if bold else "normal", ha=ha, va="center", zorder=7,
                linespacing=1.15,
                arrowprops=dict(arrowstyle="-", color=color, lw=1.0) if line else None)

lab(f"Ridge\n{ridge[1]:.3f} °C, {ridge[0]:.2f} ms", ridge, (-16, -26), TEAL, True, "right", line=False)
lab(f"GRU\n{gru[1]:.3f} °C, {gru[0]:.2f} ms", gru, (70, -14), INK)
lab(f"Naive persistence\n{naive[1]:.3f} °C, {naive[0]:.3f} ms", naive, (14, 28), NAVY, True, line=False)
lab(f"Gradient boosting\n{gbm[1]:.3f} °C, {gbm[0]:.2f} ms", gbm, (14, 26), INK, line=False)
lab(f"Random forest\n{rf[1]:.3f} °C, {rf[0]:.0f} ms", rf, (-10, 32), INK, ha="right", line=False)

ax.annotate("", xy=(0.0016, 0.5615), xytext=(0.0075, 0.5865),
            arrowprops=dict(arrowstyle="-|>", color="#8A94A3", lw=1.6))
ax.text(0.0085, 0.5905, "better: lower error,\nfaster", fontsize=15, color=SLATE, ha="left", va="bottom")
seas = float(sel.loc["Seasonal Persistence", "rmse_matched"])
ax.text(0.995, 0.985, f"Dashed: Pareto frontier\nNot shown: seasonal persistence, {seas:.3f} °C",
        transform=ax.transAxes, ha="right", va="top", fontsize=15, color=SLATE)

ax.set_xlabel("Mean time per prediction (ms, log scale)", fontsize=16, color=INK)
ax.set_ylabel("RMSE on 7,567 shared test days (°C)", fontsize=16, color=INK)
fig.tight_layout()
out = os.path.join(HERE, "pareto_slide_v2.png")
fig.savefig(out, facecolor="white")
print("wrote", out)
print(d[["model", "config", "rmse_matched", "latency_mean_ms", "selected", "nondominated"]].to_string())
print(f"RF/ridge latency = {rf[0]/ridge[0]:.2f}x; "
      f"RF/ridge size = {sel.loc['RandomForest','size_kb']/sel.loc['Ridge','size_kb']:.0f}x; "
      f"GRU/ridge train = {sel.loc['GRU','train_time_s']/sel.loc['Ridge','train_time_s']:.0f}x; "
      f"GRU-ridge RMSE = {gru[1]-ridge[1]:.4f}")
