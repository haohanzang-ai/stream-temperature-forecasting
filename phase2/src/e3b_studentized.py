"""Within-class studentized simultaneous bounds for E3b. Approved by the author on 2026-12-27 (PLAN.md v2.2).

Rules that came out of the review:
  O8  endpoints without variance are reported as "deterministic" and left out of the simultaneous maximum; no NaN can be returned.
      No claim is made on such an endpoint: no observed variation does not show that the population has none.
  O9  a gauge that drew no scored day in a bootstrap replicate is treated as missing there, not as a zero difference;
      covariances use the replicates each pair of gauges shares, centred on the means over those replicates."""
import numpy as np

MIN_SHARED = 30       # replicates that any two gauges must share
SD_FLOOR = 1e-10      # deg C. An endpoint whose standard error is below this has no usable variance


def day_covariance(D, ok, w):
    """Covariance of the T2 estimate caused by days shared BETWEEN gauges (each gauge's own day noise is left out,
    because the spread between gauges already contains it). D: replicates x gauges x endpoints; ok: replicates x gauges."""
    B, n, K = D.shape
    if ok.all():
        dc = D - D.mean(0)
        S = np.cov(np.einsum("n,bnk->bk", w, D), rowvar=False) - np.einsum("n,bnk,bnl->kl", w ** 2, dc, dc, optimize=True) / (B - 1)
    else:                                                     # every pair of gauges: only replicates in which both were scored
        m = ok.astype(float)
        both = m.T @ m
        if both.min() < MIN_SHARED:
            raise ValueError(f"two gauges share fewer than {MIN_SHARED} usable bootstrap replicates; the day covariance is not estimable")
        x = np.where(ok[:, :, None], D, 0.0)                  # missing entries are removed before any arithmetic, NaN included
        x = np.where(ok[:, :, None], x - x.sum(0) / m.sum(0)[:, None], 0.0)      # for numerical accuracy only
        S = np.empty((K, K))
        pair = np.outer(w, w) / (both - 1)
        np.fill_diagonal(pair, 0.0)
        part = [x[:, :, k].T @ m for k in range(K)]           # [g, j]: sum of gauge g over the replicates it shares with gauge j
        for k in range(K):
            for q in range(K):                                # covariance about the means over the SHARED replicates
                S[k, q] = (pair * (x[:, :, k].T @ x[:, :, q] - part[k] * part[q].T / both)).sum()
    S = (S + S.T) / 2
    v, V = np.linalg.eigh(S)
    return (V * np.clip(v, 0, None)) @ V.T


def _quantile(x, p):
    return np.percentile(x, p) if np.isfinite(x).all() else np.percentile(x, p, method="higher")


def studentized_bounds(d, D, ok, w, cls, strata, n_blocks, rng, levels=(5.0,)):
    """d: gauges x endpoints; w: T2 weights (sum 1); strata: variance strata nested in class; levels: total two-sided level in %.
    Returns [(lower, upper) per level], status per endpoint ("ok" or "deterministic"), and the share of usable gauge-replicates."""
    d, D = np.asarray(d, float), np.asarray(D, float)
    n, K = d.shape
    if not (np.isfinite(d).all() and np.isfinite(D[ok]).all()):
        raise ValueError("non-finite input")
    h = np.unique(strata, return_inverse=True)[1]
    nh = np.bincount(h)
    if nh.min() < 2:
        raise ValueError("a variance stratum has one gauge; join it to another stratum of its class first")
    if any(len(np.unique(cls[h == j])) > 1 for j in range(len(nh))):
        raise ValueError("a variance stratum crosses classes")
    B = len(D)
    th = w @ d
    r = d - np.stack([np.bincount(h, d[:, k]) / nh for k in range(K)], 1)[h]
    f = w ** 2 * nh[h] / (nh[h] - 1)
    SS = day_covariance(D, ok, w)
    vs = np.diag(SS).copy()
    se = np.sqrt((r ** 2 * f[:, None]).sum(0) + vs)
    live = se > SD_FLOOR
    q = np.empty_like(d)
    idx = np.empty((B, n), int)
    for c in np.unique(cls):
        g = np.flatnonzero(cls == c)
        x = d[g] - (w[g] @ d[g]) / w[g].sum()
        x -= x.mean(0)
        sd = x.std(0)
        want = np.sqrt((r[g] ** 2).sum(0) / (len(g) - len(np.unique(h[g]))))
        q[g] = x * np.divide(want, sd, out=np.zeros(K), where=sd > 0)
        idx[:, g] = g[rng.integers(0, len(g), (B, len(g)))]
    X = q[idx]
    o = np.argsort(h, kind="stable")
    st = np.r_[0, np.cumsum(nh)[:-1]]
    mu = np.add.reduceat(X[:, o], st, axis=1) / nh[None, :, None]
    mb = np.einsum("n,bnk->bk", w, X)
    vb = np.einsum("n,bnk->bk", f, (X - mu[:, h]) ** 2)
    a = np.sqrt(vs)                                           # scale-free factor of the day covariance
    on = a > SD_FLOOR
    C = np.eye(K)
    C[np.ix_(on, on)] = SS[np.ix_(on, on)] / np.outer(a[on], a[on])
    L = np.linalg.cholesky(C + 1e-10 * np.eye(K))
    G = (rng.standard_normal((B, K)) @ L.T) * np.where(on, a, 0.0)
    x2 = rng.chisquare(n_blocks - 1, B) / (n_blocks - 1)
    num, den = mb + G, np.sqrt(vb + vs * x2[:, None])
    t = np.divide(num, den, out=np.where(num == 0, 0.0, np.copysign(np.inf, num)), where=den > 0)[:, live]
    out = []
    for lv in levels:
        lo, up = (_quantile(t.max(1), 100 - lv / 2), _quantile((-t).max(1), 100 - lv / 2)) if live.any() else (0.0, 0.0)
        low, high = th.copy(), th.copy()
        low[live] -= lo * se[live]
        high[live] += up * se[live]
        out.append((low, high))
    return out, np.where(live, "ok", "deterministic"), float(ok.mean())


def agreed_claims(planned, studentized, status, margin=0.02, structural=None):
    """Final claims: a lag is "sufficient" (or "materially worse") only if BOTH pairs of bounds say so at that lag.
    An endpoint with status "deterministic" gets no claim, unless `structural` marks it as constant by construction
    (for example two identical models). Returns sufficient, materially worse, claimable."""
    (pl, pu), (sl, su) = planned, studentized
    ok = np.asarray(status) == "ok"
    if structural is not None:
        ok = ok | np.asarray(structural, bool)
    ok = ok & np.isfinite(pl) & np.isfinite(pu)
    return ok & (pu < margin) & (su < margin), ok & (pl > margin) & (sl > margin), ok
