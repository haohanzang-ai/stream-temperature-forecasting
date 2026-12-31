"""Checks for E3a. Run: python tests/test_e3a.py   (uses simulated data only)"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import e3a_models as m  # noqa: E402

PHI = 0.8


def simulate(n=3000, phi=PHI, seed=1, site="TEST"):
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2010-01-01", periods=n, freq="D")
    clim = 12 + 9 * np.sin(2 * np.pi * (dates.dayofyear.to_numpy() - 110) / 365.25)
    a = np.zeros(n)
    for i in range(1, n):
        a[i] = phi * a[i - 1] + rng.normal(0, 0.6)
    return pd.DataFrame({"date": dates, "temp_c": clim + a, "site_no": site})


def params(raw):
    _, folds = m.run_folds(m.build_features(raw)[0])
    return folds


def test_phi_recovered():
    for f in params(simulate()):
        assert abs(f["phi"] - PHI) < 0.08, f["phi"]   # about 900 training days: standard error near 0.02


def test_fit_ignores_data_from_cutoff_on():
    raw = simulate()
    before = params(raw)
    for i, f in enumerate(before):
        changed = raw.copy()
        late = changed["date"] >= f["cutoff"]
        changed.loc[late, "temp_c"] += np.random.default_rng(2).normal(5, 3, int(late.sum()))
        g = params(changed)[i]
        assert g["cutoff"] == f["cutoff"]
        assert np.array_equal(g["beta"], f["beta"]) and g["phi"] == f["phi"]
        for name in ("ridge", "ridge3"):
            assert np.array_equal(g[name].coef_, f[name].coef_)
            assert g[name].intercept_ == f[name].intercept_ and g[name].alpha == f[name].alpha


def test_forecast_ignores_its_own_day():
    raw = simulate()
    p0, _ = m.run_folds(m.build_features(raw)[0])
    target = p0.loc[100, "date"]
    changed = raw.copy()
    changed.loc[changed["date"] == target, "temp_c"] += 10
    p1, _ = m.run_folds(m.build_features(changed)[0])
    cols = ["Naive", "Climatology", "Damped", "Damped_1h", "Damped_3h", "Ridge", "Ridge_3f"]
    r0 = p0[(p0["date"] == target) & (p0["fold"] == 0)][cols].to_numpy()
    r1 = p1[(p1["date"] == target) & (p1["fold"] == 0)][cols].to_numpy()
    assert r0.shape == (1, len(cols)) and np.array_equal(r0, r1)


def test_gap_removes_next_seven_days():
    raw = simulate(400)
    missing = raw.loc[200, "date"]
    feats, _ = m.build_features(raw[raw["date"] != missing])
    gone = pd.date_range(missing, periods=8, freq="D")
    assert not feats["date"].isin(gone).any()
    assert (feats["date"] == missing + pd.Timedelta(days=8)).any()


def test_decision_rules():
    e = m.equivalence_verdict
    assert e((-0.01, 0.01), (-0.012, 0.012)) == "equivalent"
    assert e((-0.01, 0.019), (-0.012, 0.022)) == "equivalent (90% interval only)"
    assert e((-0.05, 0.06), (-0.06, 0.07)) == "inconclusive"      # point near 0 is not enough
    assert e((0.03, 0.05), (0.025, 0.055)) == "complex better by more than margin"
    assert e((-0.05, -0.03), (-0.055, -0.025)) == "simple better by more than margin"
    assert e((0.012, 0.03), (0.01, 0.032)) == "complex better, size uncertain"
    assert m.material_verdict((0.06, 0.10)) == "supported"
    assert m.material_verdict((0.01, 0.04)) == "not supported"
    assert m.material_verdict((0.04, 0.10)) == "uncertain"


def test_bootstrap():
    rng = np.random.default_rng(3)
    dates = pd.date_range("2015-01-01", periods=900, freq="D")
    parts = []
    for site in ("A", "B"):
        y = rng.normal(10, 3, 900)
        good = y + rng.normal(0, 0.5, 900)
        parts.append(pd.DataFrame({"site_no": site, "date": dates, "y": y, "good": good,
                                   "same": good, "bad": y + rng.normal(0, 1.0, 900)}))
    df = pd.concat(parts, ignore_index=True)
    boot, macro, nb = m.block_bootstrap(df, ["good", "same", "bad"], 30, n_boot=2000)
    assert nb in (30, 31)
    assert np.array_equal(boot["good"], boot["same"])
    lo, hi = m.interval(boot["bad"] - boot["good"], 0.95)
    assert lo < m.rmse(df["y"], df["bad"]) - m.rmse(df["y"], df["good"]) < hi and lo > 0.3
    assert abs(np.median(boot["good"]) - m.rmse(df["y"], df["good"])) < 0.02
    assert np.isfinite(macro["good"]).all()
    assert m.diebold_mariano(df, "bad", "good") > 5


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"ALL {len(tests)} CHECKS PASSED")
