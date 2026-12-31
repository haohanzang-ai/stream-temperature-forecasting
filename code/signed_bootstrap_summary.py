#!/usr/bin/env python3
"""
signed_bootstrap_summary.py

Recount the paired moving-block bootstrap results WITH DIRECTION.

Why this exists: the original summary (fill_results.py, lines ~148-154)
counted the boolean `significant` column. "Significant" only means the 95%
interval excludes zero -- it does NOT say which model won. The accepted
paper therefore reported several counts as wins that were not wins
(e.g. "GRU underperformed naive persistence in 8 of 8" when the real split
is 5 naive / 3 GRU).

Convention (matches streamtemp_pareto_analysis_v2.py):
    mean_diff = RMSE(model_a) - RMSE(model_b)
    ci_high < 0  -> model_a significantly better  (wins_a)
    ci_low  > 0  -> model_b significantly better  (wins_b)
    otherwise    -> not significant               (not_sig)

Read-only with respect to artifacts_SUBMIT/: nothing in that folder is
modified. Output goes to signed_bootstrap_summary.csv next to this script.

RUN (PowerShell, inside the High School Symposium folder):
    python signed_bootstrap_summary.py
"""
import os
import sys
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "artifacts_SUBMIT", "bootstrap_ci_results.csv")
OUT = os.path.join(HERE, "signed_bootstrap_summary.csv")


def direction(ci_low, ci_high):
    if ci_high < 0:
        return "A"
    if ci_low > 0:
        return "B"
    return "NS"


def self_test():
    """Hand-built intervals with known answers. Fails loudly if wrong."""
    cases = [((-0.3, -0.1), "A"),    # entirely negative: A wins
             ((0.1, 0.3), "B"),      # entirely positive: B wins
             ((-0.1, 0.1), "NS"),    # crosses zero
             ((-0.1, 0.0), "NS"),    # touches zero: not significant
             ((0.0, 0.1), "NS")]
    for (lo, hi), want in cases:
        got = direction(lo, hi)
        assert got == want, f"self-test failed: ({lo},{hi}) -> {got}, expected {want}"
    print("self-test: 5/5 hand-built intervals classified correctly")


def main():
    self_test()
    if not os.path.exists(SRC):
        sys.exit(f"FATAL: {SRC} not found")
    df = pd.read_csv(SRC)
    df["direction"] = [direction(lo, hi) for lo, hi in zip(df["ci_low"], df["ci_high"])]

    # Consistency check against the original boolean column.
    sig_bool = df["significant"].astype(str).str.lower() == "true"
    mismatch = df[sig_bool != (df["direction"] != "NS")]
    if len(mismatch):
        print(f"WARNING: {len(mismatch)} rows where 'significant' disagrees with the CI endpoints:")
        print(mismatch.to_string(index=False))

    rows = []
    for (a, b), g in df.groupby(["model_a", "model_b"], sort=False):
        rows.append({
            "model_a": a, "model_b": b, "n_station_folds": len(g),
            "wins_a": int((g["direction"] == "A").sum()),
            "wins_b": int((g["direction"] == "B").sum()),
            "not_significant": int((g["direction"] == "NS").sum()),
            "old_boolean_count_significant": int(sig_bool[g.index].sum()),
            "a_wins_at": "; ".join(f"{s}/f{f}" for s, f in
                                   zip(g.loc[g["direction"] == "A", "site_no"].astype(str).str.zfill(8),
                                       g.loc[g["direction"] == "A", "fold"])),
            "b_wins_at": "; ".join(f"{s}/f{f}" for s, f in
                                   zip(g.loc[g["direction"] == "B", "site_no"].astype(str).str.zfill(8),
                                       g.loc[g["direction"] == "B", "fold"])),
        })
    out = pd.DataFrame(rows)
    out.to_csv(OUT, index=False)

    pd.set_option("display.width", 200)
    print("\nSigned bootstrap summary (A = model_a better, B = model_b better):\n")
    print(out[["model_a", "model_b", "n_station_folds", "wins_a", "wins_b",
               "not_significant", "old_boolean_count_significant"]].to_string(index=False))
    print("\nMinority-direction locations:")
    for _, r in out.iterrows():
        minority = r["a_wins_at"] if r["wins_a"] < r["wins_b"] else r["b_wins_at"]
        if minority:
            print(f"  {r['model_a']} vs {r['model_b']}: {minority}")
    print(f"\nWrote {OUT}")
    print("NOTE: intervals use the first seed's predictions only, and blocks are 10")
    print("consecutive retained rows, not necessarily 10 calendar days.")


if __name__ == "__main__":
    main()
