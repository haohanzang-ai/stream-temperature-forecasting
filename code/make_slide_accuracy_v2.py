#!/usr/bin/env python3
"""V2 slide-8 figure: RMSE by model in the two main evaluations, read directly from the
final v3 outputs (no hand-typed numbers). Arial, 8.6 x 4.9 in (drawn at on-slide size).
  Same rivers, later years : artifacts_CALENDAR/micro_macro_worst_summary.csv
                             micro RMSE, mean over seeds 42 and 43 (paper Table II)
  Unseen rivers            : artifacts_CALENDAR/loso_results.csv, mean of the 9 held-out folds
The GRU is not plotted (4-station subset, no held-out run); the slide says so.
"""
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, "artifacts_CALENDAR")

mm = pd.read_csv(os.path.join(ART, "micro_macro_worst_summary.csv"))
mm["family"] = mm["model"].str.replace(r"\(seed=\d+\)", "", regex=True).str.strip()
within = mm.groupby("family")["micro_rmse"].mean()
lo = pd.read_csv(os.path.join(ART, "loso_results.csv"))
assert lo["held_out_station"].nunique() == 9, "expected 9 held-out folds"
held = lo.groupby("model")["rmse"].mean()

rows = [("Ridge regression", "Ridge", "Ridge"),
        ("Random forest", "RandomForest", "RandomForest"),
        ("Gradient boosting", "GBM", "GBM"),
        ("Naive persistence", "Naive Persistence", "Naive"),
        ("Seasonal persistence", "Seasonal Persistence", "Seasonal")]
W = [float(within[k]) for _, k, _ in rows]
H = [float(held[k]) for _, _, k in rows]

TEAL, GRAY, LIGHT, INK, NAVY, SLATE = "#007A87", "#8B95A3", "#C9CFD8", "#252B33", "#1F3A5F", "#64748B"
plt.rcParams.update({"font.family": "sans-serif",
                     "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"]})

XMAX, BREAK = 0.95, 0.70
fig, axes = plt.subplots(1, 2, figsize=(8.6, 4.9), dpi=220, sharey=True)
panels = [(axes[0], W, "Same rivers", "later years, 16 folds"),
          (axes[1], H, "Unseen rivers", "never trained on, 9 folds")]
n = len(rows)
for ax, vals, title, sub in panels:
    for i, ((label, _, _), v) in enumerate(zip(rows, vals)):
        y = n - 1 - i
        ridge = i == 0
        seasonal = label.startswith("Seasonal")
        color = TEAL if ridge else (LIGHT if seasonal else GRAY)
        shown = BREAK if seasonal else v
        ax.barh(y, shown, height=0.62, color=color, zorder=3)
        if seasonal:
            for dx in (-0.012, 0.004):
                ax.plot([BREAK - 0.05 + dx, BREAK - 0.035 + dx], [y - 0.38, y + 0.38],
                        color="white", lw=3.2, zorder=4)
        ax.text(shown + 0.015, y, f"{v:.3f}", va="center", fontsize=16,
                fontweight="bold" if ridge else "normal",
                color=TEAL if ridge else INK, zorder=5)
    ax.set_xlim(0, XMAX)
    ax.set_xticks([0, 0.2, 0.4, 0.6])
    ax.set_xticklabels(["0", "0.2", "0.4", "0.6"])
    ax.tick_params(axis="x", labelsize=15, colors=SLATE)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color="#E8EBEF", zorder=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.set_title(title, fontsize=17, fontweight="bold", color=NAVY, loc="left", pad=26)
    ax.text(0, 1.02, sub, transform=ax.transAxes, fontsize=15, color=SLATE, va="bottom")

axes[0].set_yticks(range(n))
axes[0].set_yticklabels([r[0] for r in rows][::-1], fontsize=16, color=INK)
lab = axes[0].get_yticklabels()[-1]
lab.set_fontweight("bold"); lab.set_color(TEAL)
fig.supxlabel("RMSE (°C), lower is better. Seasonal bars are broken (axis cut at 0.7).",
              fontsize=15, color=SLATE, y=0.012)
fig.tight_layout(rect=(0, 0.05, 1, 1), w_pad=1.0)
out = os.path.join(HERE, "accuracy_slide_v2.png")
fig.savefig(out, facecolor="white")
print("wrote", out)
for (label, _, _), w, h in zip(rows, W, H):
    print(f"  {label:22s} within={w:.4f}  held-out={h:.4f}")
red = (within["Naive Persistence"] - within["Ridge"]) / within["Naive Persistence"]
print(f"  ridge vs naive within-station reduction = {100*red:.2f}%  (inputs {within['Naive Persistence']:.4f}, {within['Ridge']:.4f})")
