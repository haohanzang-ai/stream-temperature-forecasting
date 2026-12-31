"""Statistics for E3b. theta_k = weighted mean over gauges of RMSE(L_k) - RMSE(F), k = 0..7.
Primary weights (target T2): every occupied region x class cell counts equally, gauges share their cell's weight
equally (equal_cell_weights). With the same number of gauges in every cell this is the plain mean over gauges.

Conventions used everywhere in this module
- A positive difference means the shorter-history model is worse than F.
- "Sufficient" claim for k: an upper confidence bound for theta_k is strictly below the margin.
- "Materially worse" claim for k: a lower confidence bound for theta_k is strictly above the margin.
- A value exactly at the margin supports neither claim. A true value exactly at the margin makes either claim false.
- A "minimum" claim for k is the conjunction: sufficient at k, and materially worse at every shorter j < k.
  It is false exactly when one of its component claims is false, so familywise control of the component
  claims also controls minimum claims.
"""
import numpy as np
from scipy import stats

MARGIN = 0.02
K = 8
EPS = 1e-9        # truth values within EPS of the margin are treated as exactly at the margin


# ---------------------------------------------------------------- gauge weights
def equal_cell_weights(region, cls):
    """Analysis weight of each gauge: 1 / (occupied cells x gauges in its cell). Sums to 1. These weights define
    the estimate; they do not change when cells are merged for variance estimation (collapse_singletons)."""
    cell = np.array([f"{c}|{r}" for r, c in zip(region, cls)])
    _, code, count = np.unique(cell, return_inverse=True, return_counts=True)
    return 1.0 / (len(count) * count[code])


def choose_half(region, cls):
    """Split-gauges procedure: one third of each cell (at least one, if the cell has two or more) chooses k.
    A single gauge always goes to the confirming half, so the confirming half keeps every occupied cell."""
    region, cls = np.asarray(region), np.asarray(cls)
    first = np.zeros(len(region), bool)
    for r, c in sorted(set(zip(region.tolist(), cls.tolist()))):
        i = np.flatnonzero((region == r) & (cls == c))
        if len(i) >= 2:
            first[i[:max(1, len(i) // 3)]] = True
    return first


def collapse_singletons(region, cls):
    """Strata for VARIANCE estimation only: region x class cells, where a cell with one gauge is joined to the next
    cell of the same class, in region order; a trailing singleton joins the previous group. Strata never cross
    regulation classes. The estimate keeps its original cell weights, so merging does not change the estimand;
    differences between merged cells are counted as sampling variation, which tends to overstate the variance."""
    region, cls = np.asarray(region), np.asarray(cls)
    label = np.empty(len(region), dtype=object)
    for c in np.unique(cls):
        groups, cur = [], []
        for r in np.unique(region[cls == c]):
            cur.append(r)
            if ((cls == c) & np.isin(region, cur)).sum() >= 2:
                groups.append(cur)
                cur = []
        if cur:
            if groups:
                groups[-1] = groups[-1] + cur
            else:
                groups.append(cur)
        for g in groups:
            label[(cls == c) & np.isin(region, g)] = f"{c}|{'+'.join(map(str, g))}"
    return label.astype(str)


def stratified_weights(rng, strata, n_boot, rescale=True):
    """Bootstrap weights within strata, one row per replicate.

    rescale=True (Rao-Wu with m = n - 1): draw n - 1 gauges with replacement and weight each draw n/(n - 1).
    The bootstrap variance of a stratum mean is then s^2/n, the usual unbiased estimate. Without rescaling it is
    s^2 (n - 1)/n^2, which is one third too small for n = 3. A stratum with a single gauge always gets weight 1:
    it shows no variation and adds no variance, which is why singletons are merged before this is called.
    The total weight of every stratum is always n, so the weighted mean equals the equal-gauge mean in expectation.
    """
    strata = np.asarray(strata)
    v = np.zeros((n_boot, len(strata)))
    for s in np.unique(strata):
        i = np.flatnonzero(strata == s)
        n = len(i)
        if n == 1:
            v[:, i] = 1.0
            continue
        draws = n - 1 if rescale else n
        v[:, i] = rng.multinomial(draws, np.full(n, 1.0 / n), size=n_boot) * (n / draws)
    return v


def cluster_weights(rng, cluster, n_boot):
    """Resample whole clusters (regions), rescaled the same way (g - 1 draws, weight g/(g - 1))."""
    names, code = np.unique(np.asarray(cluster), return_inverse=True)
    g = len(names)
    if g < 2:
        raise ValueError("cluster resampling needs at least two clusters")
    w = rng.multinomial(g - 1, np.full(g, 1.0 / g), size=n_boot) * (g / (g - 1))
    return w[:, code].astype(float)


# ---------------------------------------------------------------- temporal bootstrap and estimates
def point(E, N):
    """E: blocks x gauges x models (last model = F) of summed squared errors; N: blocks x gauges of counts.
    Returns gauges x (models - 1) differences RMSE(model) - RMSE(F)."""
    tot = N.sum(0)
    if (tot <= 0).any():
        raise ValueError("a gauge has no scored days; it must be removed before analysis")
    r = np.sqrt(E.sum(0) / tot[:, None])
    return r[:, :-1] - r[:, -1:]


def difference_replicates(rng, E, N, n_boot):
    """Resample calendar blocks. One draw per replicate is shared by every gauge and model, which keeps
    same-day errors of all gauges together (common weather) and keeps the model comparison paired.
    nb - 1 blocks are drawn (rescaled bootstrap); RMSE is a ratio, so no reweighting is needed.
    Returns differences (replicates x gauges x models-1) and ok (replicates x gauges): False where a gauge
    drew no scored day. Those entries are set to 0 and must be given zero weight by mean_replicates."""
    nb = E.shape[0]
    if nb < 2:
        raise ValueError("need at least two blocks")
    w = rng.multinomial(nb - 1, np.full(nb, 1.0 / nb), size=n_boot).astype(float)
    e = (w @ E.reshape(nb, -1).astype(float)).reshape((n_boot,) + E.shape[1:])
    n = w @ N.astype(float)
    ok = n > 0
    r = np.sqrt(e / np.where(ok, n, 1.0)[:, :, None])
    D = r[:, :, :-1] - r[:, :, -1:]
    D[~ok] = 0.0
    return D, ok


def mean_replicates(D, ok, v, w=None):
    """Weighted mean per replicate: bootstrap weight v times analysis weight w (default: equal gauges).
    Gauges that drew no scored day get zero weight."""
    v = v * ok if w is None else v * ok * w
    tot = v.sum(1)
    if (tot <= 0).any():
        raise ValueError("a bootstrap replicate has no usable gauge")
    return np.einsum("bn,bnk->bk", v, D) / tot[:, None]


# ---------------------------------------------------------------- confidence bounds
def bounds(theta, reps, df, kind):
    """Pointwise one-sided 95% lower and upper bounds for each k.
    pct: 5th and 95th percentiles of the replicates. t: estimate -/+ t(0.95, df) x bootstrap SD."""
    if kind == "pct":
        return np.percentile(reps, 5, axis=0), np.percentile(reps, 95, axis=0)
    if kind == "t":
        h = stats.t.ppf(0.95, df) * reps.std(0, ddof=1)
        return theta - h, theta + h
    raise ValueError(kind)


def _scaled_abs_t(theta, reps):
    se = reps.std(0, ddof=1)
    live = se > 0
    t = np.zeros_like(reps, dtype=float)
    t[:, live] = np.abs(reps[:, live] - theta[live]) / se[live]
    return t, se, live


def simultaneous_bounds(theta, reps, df):
    """Fixed-SE standardized-maximum bootstrap bounds for all k, nominal simultaneous level 95%.

    Statistic: M* = max_k |rep_k - estimate_k| / SD_k, centred at the observed estimate. SD_k is the SD over all
    replicates and is the SAME for every replicate. This is therefore NOT a studentized (bootstrap-t) method, which
    would need a new standard error inside each replicate.
    Bounds: estimate_k +/- c x SD_k, c = 95th percentile of M* x t(0.975, df)/z(0.975). The t/z factor is a heuristic
    small-sample allowance; set df = inf for the unadjusted version. Zero SD: bounds equal the estimate.
    Coverage is approximate and has to be checked by simulation. What holds exactly is only this: in any study
    where all bounds cover, no claim derived from them is false."""
    t, se, live = _scaled_abs_t(theta, reps)
    c = 0.0
    if live.any():
        c = np.percentile(t[:, live].max(1), 95)
        if np.isfinite(df):
            c *= stats.t.ppf(0.975, df) / stats.norm.ppf(0.975)
    return theta - c * se, theta + c * se, c


def bonferroni_bounds(theta, reps, df):
    """Comparison only: two-sided t bounds at level 0.05/K for each k. Valid for any dependence between k, but only
    if each single t bound is itself valid."""
    h = stats.t.ppf(1 - 0.025 / K, df) * reps.std(0, ddof=1)
    return theta - h, theta + h


# ---------------------------------------------------------------- decision procedures
# Each returns (sufficient, worse): boolean arrays over k = 0..7 of the claims made.
def fixed_sequence(upper_val, lower_test, upper_test, margin=MARGIN):
    """Step A: candidate = smallest k with validation upper bound < margin.
    Step B: claim sufficiency at that k only if its test upper bound < margin; otherwise no claim at all.
    Step C: only after B succeeds, claim "worse" for L0, L1, ... in order, stopping at the first failure.
    With no candidate, Step C runs alone over L0..L7 (a lower bound on the history needed).
    The sequence argument needs (i) the choice of k to be independent of the test-period estimation error for the
    chosen target and (ii) valid single 95% bounds. For T1, (i) requires that validation and test errors share
    nothing beyond the fixed gauge effects (e.g. no carry-over between periods). For T2 and T4, gauge effects shared
    by both periods are part of the estimation error, so (i) fails to the extent that they persist; the resulting
    inflation can be large or negligible (see simulation PLAN.md)."""
    upper_val, lower_test, upper_test = map(np.asarray, (upper_val, lower_test, upper_test))
    suff, worse = np.zeros(K, bool), np.zeros(K, bool)
    cand = np.flatnonzero(upper_val < margin)
    last = K
    if len(cand):
        k = cand[0]
        if not upper_test[k] < margin:
            return suff, worse
        suff[k] = True
        last = k
    for j in range(last):
        if not lower_test[j] > margin:
            break
        worse[j] = True
    return suff, worse


def simultaneous(theta, reps, df, margin=MARGIN):
    """Claims from single-step simultaneous bounds on the test data alone. Uses nothing from validation."""
    low, up, _ = simultaneous_bounds(theta, reps, df)
    return up < margin, low > margin


def stepdown(theta, reps, df, margin=MARGIN):
    """Step-down max-|T| with directional decisions. DIAGNOSTIC ONLY: familywise control of directional errors
    by step-down procedures is not established under general dependence, so this variant cannot be selected.
    After a claim at k, both directions of k leave the set (the opposite claim is impossible at that k)."""
    t, se, live = _scaled_abs_t(theta, reps)
    scale = stats.t.ppf(0.975, df) / stats.norm.ppf(0.975)
    suff, worse, left = np.zeros(K, bool), np.zeros(K, bool), np.ones(K, bool)
    while left.any():
        idx = left & live
        c = scale * np.percentile(t[:, idx].max(1), 95) if idx.any() else 0.0
        s = left & (theta + c * se < margin)
        w = left & (theta - c * se > margin)
        if not (s | w).any():
            break
        suff |= s
        worse |= w
        left &= ~(s | w)
    return suff, worse


# ---------------------------------------------------------------- scoring
def is_false(suff, worse, truth, margin=MARGIN):
    """Study-level false claim: any sufficient claim with truth >= margin, or any worse claim with
    truth <= margin. Covers every confirmatory claim, including minimum claims (see module docstring)."""
    truth = np.asarray(truth)
    return bool((suff & (truth >= margin - EPS)).any() or (worse & (truth <= margin + EPS)).any())


def minimum_claimed(suff, worse):
    """k claimed as the minimum within the family (sufficient at k, worse at every shorter j), or -1."""
    s = np.flatnonzero(suff)
    return int(s[0]) if len(s) and worse[:s[0]].all() else -1


def true_targets(truth, margin=MARGIN):
    """(shortest truly sufficient k, true minimum k). The true minimum exists only if every shorter model is
    truly above the margin; a shorter model exactly at the margin makes a correct minimum claim impossible."""
    truth = np.asarray(truth)
    ok = np.flatnonzero(truth < margin - EPS)
    if not len(ok):
        return -1, -1
    k = int(ok[0])
    return k, (k if (truth[:k] > margin + EPS).all() else -1)


def outcome(suff, worse):
    """1 = minimum established; 2 = sufficiency established, minimum unresolved; 3 = sufficiency not established."""
    if minimum_claimed(suff, worse) >= 0:
        return 1
    return 2 if suff.any() else 3


# ---------------------------------------------------------------- Monte Carlo summaries
def clopper_pearson(x, n, conf=0.95, sided="two"):
    """Exact binomial interval. sided="two": central interval; sided="upper": one-sided upper bound (lower = 0)."""
    a = 1.0 - conf
    if sided == "two":
        lo = stats.beta.ppf(a / 2, x, n - x + 1) if x > 0 else 0.0
        hi = stats.beta.ppf(1 - a / 2, x + 1, n - x) if x < n else 1.0
    elif sided == "upper":
        lo = 0.0
        hi = stats.beta.ppf(1 - a, x + 1, n - x) if x < n else 1.0
    else:
        raise ValueError(sided)
    return float(lo), float(hi)


def verification_max_count(n, tol=0.06, conf=0.95):
    """Largest false-claim count whose one-sided upper Clopper-Pearson bound is <= tol.
    Uses the identity: upper bound(x) <= tol  <=>  P(Binomial(n, tol) <= x) <= 1 - conf."""
    x = int(stats.binom.ppf(1 - conf, n, tol))
    while x >= 0 and stats.binom.cdf(x, n, tol) > 1 - conf:
        x -= 1
    while stats.binom.cdf(x + 1, n, tol) <= 1 - conf:
        x += 1
    return x


def pass_probability(n, max_count, p):
    """Probability that a scenario with true false-claim rate p passes the verification rule."""
    return float(stats.binom.cdf(max_count, n, p))
