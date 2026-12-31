"""Deterministic checks for E3b statistics, decision rules and date counting.
Run: python -B tests/test_e3b.py      (made-up data only; prints a pass/fail count and exits 1 on any failure)
"""
import sys
import traceback
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "experiments/E3b_minimum_history/feasibility")]
import e3b_stats as s  # noqa: E402
import completeness_dates as cd  # noqa: E402
import feasibility_metadata as fm  # noqa: E402

LOW, HIGH, OK, BAD = -0.01, 0.05, 0.01, 0.09


def seq(val, low, up):
    a, b = s.fixed_sequence(np.array(val, float), np.array(low, float), np.array(up, float))
    return list(np.flatnonzero(a)), list(np.flatnonzero(b))


def two_models(mse_k, mse_f, N):
    """E for one candidate and F from per-gauge MSEs and counts (blocks x gauges)."""
    N = np.asarray(N, float)
    E = np.zeros(N.shape + (2,))
    E[..., 0], E[..., 1] = N * np.asarray(mse_k), N * np.asarray(mse_f)
    return E, N


# ------------------------------------------------------------------ estimates
def test_equal_gauge_contrast_known():
    E, N = two_models([0.49, 1.21], [0.25, 1.00], [[10, 20], [30, 5]])
    d = s.point(E, N)[:, 0]
    assert np.allclose(d, [0.2, 0.1]) and abs(d.mean() - 0.15) < 1e-12


def test_pooled_differs_from_equal_gauge():
    E, N = two_models([1.0, 0.25], [0.81, 0.25], [[100, 10]])
    eq = s.point(E, N)[:, 0].mean()
    pooled = np.sqrt(E[..., 0].sum() / N.sum()) - np.sqrt(E[..., 1].sum() / N.sum())
    assert abs(eq - 0.05) < 1e-12
    assert abs(pooled - (np.sqrt(102.5 / 110) - np.sqrt(83.5 / 110))) < 1e-12 and pooled > eq + 0.04


def test_gauge_without_days_is_rejected():
    E, N = two_models([0.3, 0.3], [0.2, 0.2], [[10, 0], [5, 0]])
    try:
        s.point(E, N)
    except ValueError:
        return
    raise AssertionError("a gauge with no scored days was accepted")


def test_missing_blocks_add_nothing():
    E, N = two_models([0.36, 0.36], [0.25, 0.25], [[10, 0], [10, 5], [0, 5]])
    assert np.allclose(s.point(E, N), 0.1)


# ------------------------------------------------------------------ decision rules
def test_fixed_sequence_cases():
    assert seq([OK] * 8, [LOW] * 8, [OK] * 8) == ([0], [])                                     # k = 0
    assert seq([BAD] + [OK] * 7, [HIGH] + [LOW] * 7, [BAD] + [OK] * 7) == ([1], [0])            # k = 1
    v = [BAD, BAD, OK, BAD, OK, OK, OK, OK]                                                     # not monotonic
    assert seq(v, [HIGH, HIGH] + [LOW] * 6, [BAD, BAD] + [OK] * 6) == ([2], [0, 1])
    assert seq(v, [HIGH, LOW] + [LOW] * 6, [BAD, BAD] + [OK] * 6) == ([2], [0])                 # L1 undecided
    assert seq(v, [HIGH] * 8, [BAD] * 8) == ([], [])                                            # sufficiency fails
    assert seq([BAD] * 8, [HIGH, HIGH, HIGH] + [LOW] * 5, [BAD] * 8) == ([], [0, 1, 2])         # no candidate


def test_values_at_margin_support_no_claim():
    m = s.MARGIN
    assert seq([m] * 8, [LOW] * 8, [OK] * 8) == ([], [])                                      # validation bound at margin
    assert seq([OK] * 8, [LOW] * 8, [m] * 8) == ([], [])                                      # test bound at margin
    assert seq([BAD] + [OK] * 7, [m] + [LOW] * 7, [BAD] + [OK] * 7) == ([1], [])               # lower bound at margin
    low, up = np.full(8, m), np.full(8, m)
    assert not (up < m).any() and not (low > m).any()


def test_unresolved_minimum():
    a, b = s.fixed_sequence(np.array([BAD, BAD, OK] + [OK] * 5), np.array([HIGH, LOW] + [LOW] * 6), np.array([BAD, BAD] + [OK] * 6))
    assert s.minimum_claimed(a, b) == -1 and s.outcome(a, b) == 2


def test_l0_minimum_and_no_candidate():
    a, b = s.fixed_sequence(np.full(8, OK), np.full(8, LOW), np.full(8, OK))
    assert s.minimum_claimed(a, b) == 0 and s.outcome(a, b) == 1
    a, b = s.fixed_sequence(np.full(8, BAD), np.array([HIGH] * 3 + [LOW] * 5), np.full(8, BAD))
    assert s.outcome(a, b) == 3 and list(np.flatnonzero(b)) == [0, 1, 2]


def test_claim_scoring_and_familywise_accounting():
    suff, worse = np.zeros(8, bool), np.zeros(8, bool)
    suff[3], worse[:3] = True, True
    truth = np.array([.6, .1, .05, .01, 0, 0, 0, 0])
    assert s.minimum_claimed(suff, worse) == 3 and not s.is_false(suff, worse, truth)
    assert s.is_false(suff, worse, np.where(np.arange(8) == 3, 0.02, truth))                  # sufficiency at margin is false
    assert s.is_false(suff, worse, np.where(np.arange(8) == 1, 0.02, truth))                  # worse at margin is false
    worse[1] = False
    assert s.minimum_claimed(suff, worse) == -1


def test_true_targets():
    assert s.true_targets([.6, .1, .05, .01, 0, 0, 0, 0]) == (3, 3)
    assert s.true_targets([.6, .09, .02, .01, .03, 0, .02, 0]) == (3, -1)                    # shorter model at margin
    assert s.true_targets([.01] * 8) == (0, 0)
    assert s.true_targets([.03] * 8) == (-1, -1)
    assert s.true_targets([.6, .01, .03, 0, 0, 0, 0, 0]) == (1, 1)                            # longer models irrelevant


def test_simultaneous_clear_cases():
    rng = np.random.default_rng(1)
    theta = np.array([.6, .1, .06, .0, .0, .0, .0, .0])
    reps = theta + rng.normal(0, .003, (4000, 8))
    suff, worse = s.simultaneous(theta, reps, 54)
    assert list(np.flatnonzero(suff)) == [3, 4, 5, 6, 7] and list(np.flatnonzero(worse)) == [0, 1, 2]
    ss, ww = s.stepdown(theta, reps, 54)
    assert (ss >= suff).all() and (ww >= worse).all()                                         # step-down never claims less


def test_simultaneous_deterministic_columns():
    rng = np.random.default_rng(2)
    theta = np.array([.6, .1, 0, 0, 0, 0, 0, 0])
    reps = theta + rng.normal(0, .003, (3000, 8))
    reps[:, 5] = 0.0                                                                          # identical candidate and reference
    low, up, c = s.simultaneous_bounds(theta, reps, 50)
    assert np.isfinite(low).all() and np.isfinite(up).all() and low[5] == 0.0 == up[5]
    low, up, c = s.simultaneous_bounds(theta, np.tile(theta, (100, 1)), 50)
    assert c == 0.0 and np.array_equal(low, theta) and np.array_equal(up, theta)


def test_simultaneous_critical_value_matches_theory():
    rng = np.random.default_rng(3)
    z = rng.standard_normal((200000, 8))
    _, _, c = s.simultaneous_bounds(np.zeros(8), z, 10 ** 7)
    assert abs(c - stats.norm.ppf((1 + 0.95 ** (1 / 8)) / 2)) < 0.03                         # independent: about 2.73
    one = rng.standard_normal((200000, 1))
    _, _, c = s.simultaneous_bounds(np.zeros(8), np.tile(one, (1, 8)), 10 ** 7)
    assert abs(c - stats.norm.ppf(0.975)) < 0.03                                              # perfectly correlated: 1.96


def test_shared_gauge_effects_bias_fixed_sequence_only():
    """Lasting gauge effects shared by validation and test: choosing k on validation inflates false claims for
    a population target; simultaneous bounds on the test data alone do not use the choice."""
    rng = np.random.default_rng(11)
    n, runs, q = 60, 400, stats.t.ppf(0.95, 59)
    truth = np.array([0.6] + [0.02] * 7)
    fs = sim = 0
    for _ in range(runs):
        g = truth + rng.normal(0, 0.03, (n, 8))
        val, test = g + rng.normal(0, 1e-4, (n, 8)), g + rng.normal(0, 1e-4, (n, 8))
        uv = val.mean(0) + q * val.std(0, ddof=1) / np.sqrt(n)
        ht, se = test.mean(0), test.std(0, ddof=1) / np.sqrt(n)
        fs += s.is_false(*s.fixed_sequence(uv, ht - q * se, ht + q * se), truth)
        sim += s.is_false(*s.simultaneous(ht, ht + rng.standard_normal((2000, 8)) * se, n - 1), truth)
    assert fs / runs > 0.15 and sim / runs < 0.10, (fs / runs, sim / runs)


# ------------------------------------------------------------------ resampling
def test_rao_wu_corrects_small_strata():
    rng = np.random.default_rng(2)
    strata = np.repeat(np.arange(27), 3)
    x = rng.normal(0, 1, 81)
    unbiased = sum(x[strata == h].var(ddof=1) * 3 for h in range(27)) / 81 ** 2
    good = (s.stratified_weights(rng, strata, 40000) @ x / 81).var()
    naive = (s.stratified_weights(rng, strata, 40000, rescale=False) @ x / 81).var()
    assert abs(good / unbiased - 1) < 0.05 and abs(naive / unbiased - 2 / 3) < 0.05


def test_weights_keep_stratum_totals_and_singletons():
    v = s.stratified_weights(np.random.default_rng(4), np.array([0, 0, 0, 1]), 500)
    assert np.allclose(v[:, 3], 1.0) and np.allclose(v[:, :3].sum(1), 3.0) and np.allclose(v.sum(1), 4.0)


def test_collapse_singletons():
    region, cls = np.array([0, 0, 1, 2, 2, 0, 1]), np.array([0, 0, 0, 0, 0, 1, 1])
    lab = s.collapse_singletons(region, cls)
    assert min(np.unique(lab, return_counts=True)[1]) >= 2 and not set(lab[:5]) & set(lab[5:])
    lab = s.collapse_singletons(np.array([0, 0, 1]), np.array([0, 0, 0]))                    # trailing singleton
    assert len(set(lab)) == 1


def test_cluster_weights():
    reg = np.array([0, 0, 1, 1, 2, 2])
    v = s.cluster_weights(np.random.default_rng(5), reg, 1000)
    assert np.array_equal(v[:, 0], v[:, 1]) and np.array_equal(v[:, 2], v[:, 3])
    assert np.allclose(v[:, 0] + v[:, 2] + v[:, 4], 3.0)


def test_identical_models_give_zero_differences():
    rng = np.random.default_rng(6)
    N = rng.integers(1, 30, (12, 4)).astype(float)
    base = N * rng.uniform(0.1, 1.0, (12, 4))
    E = np.stack([base, base * 1.2, base], axis=2)                                            # model 0 identical to F
    D, ok = s.difference_replicates(rng, E, N, 300)
    assert ok.all() and np.allclose(D[:, :, 0], 0.0) and (D[:, :, 1] > 0).all()


def test_block_draw_shared_by_gauges():
    rng = np.random.default_rng(7)
    N = rng.integers(1, 30, (10, 1)).astype(float)
    E1 = np.concatenate([N[..., None] * rng.uniform(0.1, 1, (10, 1, 1)), N[..., None] * rng.uniform(0.1, 1, (10, 1, 1))], 2)
    D, _ = s.difference_replicates(rng, np.concatenate([E1, E1], 1), np.concatenate([N, N], 1), 300)
    assert np.allclose(D[:, 0], D[:, 1], rtol=0, atol=1e-13) and D[:, 0].std() > 0      # same draw for both gauges


def test_bootstrap_reproducible():
    E, N = two_models([[0.5, 0.4]] * 6, [[0.3, 0.3]] * 6, np.arange(1, 13).reshape(6, 2))
    a = s.difference_replicates(np.random.default_rng(8), E, N, 200)[0]
    b = s.difference_replicates(np.random.default_rng(8), E, N, 200)[0]
    assert np.array_equal(a, b)


def test_mean_replicates_masks_missing():
    D = np.array([[[0.1], [0.3]], [[0.1], [0.0]]])
    ok = np.array([[True, True], [True, False]])
    assert np.allclose(s.mean_replicates(D, ok, np.ones((2, 2))), [[0.2], [0.1]])


# ------------------------------------------------------------------ Monte Carlo summaries
def test_clopper_pearson_exact():
    lo, hi = s.clopper_pearson(3, 20)
    assert abs((1 - stats.binom.cdf(2, 20, lo)) - 0.025) < 1e-8 and abs(stats.binom.cdf(3, 20, hi) - 0.025) < 1e-8
    _, up = s.clopper_pearson(3, 20, 0.95, "upper")
    assert abs(stats.binom.cdf(3, 20, up) - 0.05) < 1e-8
    assert s.clopper_pearson(0, 20)[0] == 0.0 and s.clopper_pearson(20, 20)[1] == 1.0


def test_verification_threshold():
    for n in (3000, 8000):
        x = s.verification_max_count(n)
        assert s.clopper_pearson(x, n, 0.95, "upper")[1] <= 0.06 < s.clopper_pearson(x + 1, n, 0.95, "upper")[1]
        assert stats.binom.cdf(x, n, 0.06) <= 0.05 < stats.binom.cdf(x + 1, n, 0.06)
        assert s.pass_probability(n, x, 0.06) <= 0.05


def test_reviewer_binomial_references():
    """Exact values supplied by the independent reviewer (2026-12-24), not computed by this project."""
    ref = {3000: (158, [0.99971, 0.97878, 0.76371, 0.30438, 0.04709], 0.34018),
           8000: (444, [1.00000, 0.99999, 0.98784, 0.59002, 0.04607], 0.95224)}
    for n, (count, probs, four) in ref.items():
        assert s.verification_max_count(n) == count
        got = [s.pass_probability(n, count, p) for p in (0.04, 0.045, 0.05, 0.055, 0.06)]
        assert np.allclose(got, probs, rtol=0, atol=6e-6) and abs(got[2] ** 4 - four) < 6e-6


def test_development_lower_bound_clause_is_redundant():
    """At 2,000 studies every count allowed by "at most 6%" also has a two-sided lower bound at or below 5%."""
    lows = [s.clopper_pearson(x, 2000)[0] for x in range(0, 121)]
    assert max(lows) <= 0.05 < s.clopper_pearson(121, 2000)[0]


# ------------------------------------------------------------------ T2 weighting
UNEVEN = (np.array([0, 0, 0, 0, 0, 1, 1, 2]), np.zeros(8, int))                              # cells of 5, 2 and 1 gauges


def test_equal_cell_weights():
    w = s.equal_cell_weights(*UNEVEN)
    assert np.allclose(w, [1 / 15] * 5 + [1 / 6] * 2 + [1 / 3]) and abs(w.sum() - 1) < 1e-12
    reg, cls = np.tile(np.repeat(np.arange(9), 3), 3), np.repeat(np.arange(3), 27)
    assert np.allclose(s.equal_cell_weights(reg, cls), 1 / 81)                                  # balanced = plain mean


def test_merging_strata_does_not_change_the_estimate():
    reg, cls = UNEVEN
    w, strata = s.equal_cell_weights(reg, cls), s.collapse_singletons(reg, cls)
    assert len(set(strata)) == 2 and np.allclose(w[strata == strata[-1]].sum(), 2 / 3)
    x = np.array([1., 1, 1, 1, 1, 4, 4, 7])                                                     # cell means 1, 4, 7
    assert abs(w @ x - 4) < 1e-12 and abs(x.mean() - 2.5) < 1e-12                               # T2 = 4, plain mean = 2.5
    v = s.stratified_weights(np.random.default_rng(9), strata, 40000)
    D, ok = np.tile(x[None, :, None], (40000, 1, 1)), np.ones((40000, 8), bool)
    assert abs(s.mean_replicates(D, ok, v, w).mean() - 4) < 0.25                               # near T2, not near 2.5


def test_choose_half_keeps_every_cell():
    for n_cell in ([3] * 9, [2] * 7 + [1] * 2, [1, 1, 2, 2, 3, 3, 5, 5, 5]):
        reg = np.concatenate([np.repeat(np.arange(9), n_cell)] * 3)
        cls = np.repeat(np.arange(3), sum(n_cell))
        f = s.choose_half(reg, cls)
        assert f.any() and set(zip(reg[~f], cls[~f])) == set(zip(reg, cls))


def test_comparison_bounds_ordering():
    rng = np.random.default_rng(10)
    reps = rng.multivariate_normal(np.zeros(8), 0.8 * np.ones((8, 8)) + 0.2 * np.eye(8), 20000)
    plain = s.simultaneous_bounds(np.zeros(8), reps, np.inf)[1]
    adj = s.simultaneous_bounds(np.zeros(8), reps, 54)[1]
    assert (plain < adj).all() and (adj < s.bonferroni_bounds(np.zeros(8), reps, 54)[1]).all()


# ------------------------------------------------------------------ dates
def test_previous_days_and_recovery():
    obs = np.ones(60, bool)
    obs[20:23] = False
    p = cd.previous(obs, 7)
    assert not p[:7].any() and p[7] and p[20] and not p[21:30].any() and p[30]
    for k in (1, 2, 7):
        assert cd.recovery(obs, k, np.ones(60, bool)) == [k]


def test_period_lengths_include_leap_days():
    assert int(cd.MASK["train"].sum()) == 6 * 365 + 2 and int(cd.MASK["validation"].sum()) == 730
    assert int(cd.MASK["test"].sum()) == 1096


def test_forecastable_versus_scoreable():
    obs = np.ones(20, bool)
    obs[10] = False
    forecastable = cd.previous(obs, 1)
    assert forecastable[10] and not (forecastable & obs)[10] and not forecastable[11]


def test_approval_parsing():
    got = fm.approved(pd.Series(["Approved", "Provisional", "['Approved']", None, "Not Approved"]))
    assert list(got) == [True, False, True, False, False]
    assert list(fm.approved(pd.Series([["Approved"], ["Provisional"]], dtype=object))) == [True, False]


def test_summarise_picks_series_and_counts_duplicates():
    a = pd.date_range("2022-10-01", periods=10).strftime("%Y-%m-%d").tolist()
    rows = [("A", t, "Approved") for t in a] + [("A", "2022-10-05", "Approved")] + [("B", t, "Approved") for t in a[:3]]
    d = pd.DataFrame(rows, columns=["time_series_id", "time", "approval_status"])
    r = cd.summarise("USGS-00000000", d)
    assert r["n_series"] == 2 and r["n_duplicate_dates"] == 1 and abs(r["test_raw_any"] - 10 / 1096) < 1e-12
    assert not r["minimum_ok"]


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for name, t in tests:
        try:
            t()
            print("PASS", name)
        except Exception:
            failed += 1
            print("FAIL", name)
            traceback.print_exc(file=sys.stdout)
    print(f"{len(tests) - failed} passed, {failed} failed, 0 skipped")
    sys.exit(1 if failed else 0)
