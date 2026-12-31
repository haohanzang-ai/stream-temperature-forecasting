"""E3b simulation study, run in separate stages. Rules: PLAN.md (v2.3, final redesign). Made-up errors only.

Usage (repository root):
    python -B experiments/E3b_minimum_history/simulation/simulate.py smoke   <run_id>
    python -B experiments/E3b_minimum_history/simulation/simulate.py develop <run_id>
    python -B experiments/E3b_minimum_history/simulation/simulate.py lock    <run_id>
    python -B experiments/E3b_minimum_history/simulation/simulate.py verify  <run_id>
    python -B experiments/E3b_minimum_history/simulation/simulate.py size    <run_id>
    python -B experiments/E3b_minimum_history/simulation/simulate.py gate    <run_id>
Only smoke runs without the author's approval. The other stages need simulation/design.json: the real number of gauges per
cell and the stages the author has approved (see design.example.json).
Finished scenarios are saved; running a stage again with the same id continues where it stopped, but only if
the code, statistics modules, design and calibration are unchanged (checked by SHA-256).
verify and size refuse to run unless lock has recorded a choice made with the same code.
gate says whether confirmatory work is allowed: never after a failed verification.
"""
import hashlib
import json
import multiprocessing as mp
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402
from scipy.signal import lfilter  # noqa: E402
from scipy.special import ndtr  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))
import e3b_stats as s  # noqa: E402
import e3b_studentized as st  # noqa: E402

sys.path.insert(0, str(HERE.parent / "feasibility"))
import design_size as ds  # noqa: E402

K = s.K
VAL, TEST = 730, 1096
BLOCK, N_BOOT, CHUNK = 30, 999, 50
SEEDS = {"smoke": 52027, "develop": 112027, "size": 312027, "verify": 772028}    # v2.3; the v2.2 seeds are never reused
K_CAP = 3                                    # H1 (B2): some k in 1..K_CAP certified; part of the code hash (PLAN.md section 16)
N_STUDIES = {"smoke": 20, "develop": 2000, "size": 1000, "verify": 8000}
TOL, CONF = 0.06, 0.95
CALIBRATION = HERE.parent / "stage0" / "runs" / "calibration.json"
DESIGN = HERE / "design.json"
FEASIBILITY = HERE.parent / "feasibility" / "runs"
STAGE0 = HERE.parent / "stage0" / "runs"
PLAN = HERE / "PLAN.md"
STATION = HERE.parent / "STATION_SELECTION.md"
MAX_PER_CELL, MIN_GAUGES, MAX_GAUGES = 6, 108, 135      # 5 per cell in rounds, a class shortfall filled up to 6 (STATION_SELECTION.md section 6)
PLACEHOLDERS = ("todo", "tbd", "placeholder", "example", "xxx", "fill in", "pending", "n/a")
LOCK_NAME = "selection_lock.json"
POOL_SEED, CHECK_SEED, TRUTH_TOL = 990040, 990060, 5e-5       # year-effect truth: population, independent check, tolerance in deg C
POWER_MIN = 0.80

# name: (which bounds, total two-sided level of the studentized bounds in %, eligible for selection). Selectable ones are in ladder order.
LEVELS = (5.0, 4.0, 3.0, 2.5, 1.0)
VARIANTS = {f"agreement, {x:g}%": ("both", x, True) for x in LEVELS}
VARIANTS.update({"planned bounds alone (diagnostic)": ("planned", None, False),
                 "studentized alone, 5% (diagnostic)": ("studentized", 5.0, False)})
RESULT_COLS = ["false_fin", "false_these", "false_new", "suff_k0", "any_correct_suff", "min_correct", "false_min",
               "h1_correct", "h1_false_global", "h1_false_lag", "h2_correct", "h2_false",
               *[f"shortest_L{k}" for k in range(K)], "shortest_none", "outcome"]      # H3: shortest certified lag, one-hot


# ------------------------------------------------------------------ data generation
def rng_for(keys, *more):
    return np.random.default_rng(np.random.SeedSequence([int(x) for x in keys] + [int(x) for x in more]))


UNEVEN_81 = [1, 1, 2, 2, 3, 3, 5, 5, 5]       # gauges per region in each class; 27 per class, every cell occupied


def design(n, uneven=False):
    """n/3 gauges per regulation class, spread as evenly as possible over nine regions (or UNEVEN_81)."""
    per, reg, cls = n // 3, [], []
    if per < 9 or (uneven and n != 81):
        raise ValueError("every region x class cell needs at least one gauge")
    for c in range(3):
        for r in range(9):
            q = UNEVEN_81[r] if uneven else per // 9 + (r < per % 9)
            reg += [r] * q
            cls += [c] * q
    return np.array(reg), np.array(cls)


def layout(sc):
    """Region and class of every gauge: the real number of gauges per cell when the scenario carries it, else a balanced design."""
    if sc.get("cells") is None:
        return design(sc["n"], sc["uneven"])
    cells = np.asarray(sc["cells"], int)                       # 9 regions x 3 classes
    if cells.shape != (9, 3) or cells.min() < 0 or cells.sum() != sc["n"]:
        raise ValueError("cells must be 9 x 3 counts that add up to n")
    order = [(r, c) for c in range(3) for r in range(9) for _ in range(cells[r, c])]
    return np.array([r for r, _ in order]), np.array([c for _, c in order])


def ar1(rng, shape, phi):
    """Stationary AR(1) with unit variance along axis 0."""
    x = rng.standard_normal(shape)
    f = np.sqrt(1 - phi ** 2)
    x[0] /= f
    return lfilter([f], [1.0, -phi], x, axis=0)


def gauge_effects(Z, theta, sd, sc, cls, w):
    """Lasting gauge effects with mean 0 over T2 and the shape named in the scenario; Z holds correlated standard normals.
    Optional class means `cm` and class SDs `cs` (3 x 8). An SD given by class describes the lasting effect within cells."""
    kind = sc.get("shape", "normal")
    M = np.asarray(sc.get("cm", [list(theta)] * 3), float)[cls]
    S = np.asarray(sc.get("cs", [list(sd)] * 3), float)[cls]
    if "cm" in sc:                                             # empty cells change the class shares; keep T2 exactly at theta
        shift = theta - w @ M
        M = M + np.where(np.abs(shift) > 1e-12, shift, 0.0)
    out = Z * S
    if kind.startswith("lognormal"):
        q = float(kind[9:])
        out = (np.exp(q * Z) - np.exp(q * q / 2)) / np.sqrt((np.exp(q * q) - 1) * np.exp(q * q)) * S
    elif kind != "normal":                                     # L0 keeps normal effects
        U, m, d = np.clip(ndtr(Z[:, 1:]), 1e-12, 1 - 1e-12), M[:, 1:], S[:, 1:]
        if kind == "gamma":                                    # loss is gamma with mean m and SD d: never negative
            if m.min() <= 0:
                raise ValueError("gamma losses need a positive mean")
            a = (m / d) ** 2
            out[:, 1:] = stats.gamma.ppf(U, a, scale=m / a) - m
        elif kind == "twogroup":                               # loss is 0 or one larger value
            p = 1 / (1 + (d / m) ** 2)
            out[:, 1:] = np.where(U > 1 - p, m / p, 0) - m
        elif kind.startswith("rare"):                          # a share p of gauges has a large loss
            p = float(kind[4:]) / 100
            h = d * np.sqrt((1 - p) / p)
            out[:, 1:] = np.where(U > 1 - p, h, -h * p / (1 - p))
        else:
            raise ValueError(kind)
    return out + M - theta


# Year effects. A 30-day block belongs to the test year in which it starts; the truth uses the same rule (PLAN.md section 8).
def year_of(starts):
    return np.minimum(starts // 365, 2)


def yearly_size(size, starts, g, sc):
    """Expected squared error per block, gauge and model when every gauge's RMSE for L1..L7 shifts by u[year] + delta."""
    move = (sc["u"] + sc["delta"])[year_of(starts)]
    new = (np.sqrt(size[:, :K])[None] + move[:, None, :]).clip(0.05) ** 2
    return np.concatenate([new, np.broadcast_to(size[None, :, K:], (len(starts),) + size[:, K:].shape)], 2)


def year_shares(starts, g):
    b, y = np.add.reduceat(g, starts, axis=0), year_of(starts)
    return np.stack([b[y == k].sum(0) for k in range(3)], 1) / b.sum(0)[:, None]


_POOL = {}


def population(sc, seed, reps):
    """A large simulated population of gauges: true RMSE of L0..L7, shares of scored error weight per test year, and T2 weights."""
    key = (seed, reps, json.dumps({k: sc[k] for k in sc if k not in ("u", "delta", "name", "kind", "index")}, sort_keys=True))
    if key not in _POOL:
        reg, cls = layout(sc)
        w, shares, R = s.equal_cell_weights(reg, cls), [], []
        th, tau, rng = np.asarray(sc["theta"], float), np.asarray(sc["tau"], float), np.random.default_rng(seed)
        for i in range(reps):
            shares.append(generate(rng_for((seed, i), 0), {**sc, "u": np.zeros((3, K)), "delta": np.zeros(K)}, shares_only=True))
            Z = rng.standard_normal((sc["n"], 1)) * np.sqrt(sc["corr_k"]) + rng.standard_normal((sc["n"], K)) * np.sqrt(1 - sc["corr_k"])
            F = np.exp(rng.normal(np.log(sc["rmse_med"]), sc["rmse_logsd"], sc["n"])).clip(0.25, 2.0)
            R.append((F[:, None] + th + gauge_effects(Z, th, tau, sc, cls, w)).clip(0.05))
        _POOL[key] = np.concatenate(shares), np.concatenate(R), np.tile(w, reps) / reps
    return _POOL[key]


def year_drift(u, delta, pop):
    """Population T2 of the pooled three-year loss, minus its value without year effects."""
    shares, R, w = pop
    return w @ (np.sqrt(np.einsum("ny,ynk->nk", shares, (R[None] + (u + delta)[:, None, :]).clip(0.05) ** 2)) - R)


def draw_years(rng, sc):
    """Common shift of every gauge in each test year, centred over the three years, and the offset that puts T2 exactly at theta."""
    u = np.zeros((3, K))
    u[:, 1:] = (np.sqrt(0.5) * rng.standard_normal((3, 1)) + np.sqrt(0.5) * rng.standard_normal((3, K - 1))) * sc["year"]
    u -= u.mean(0)
    pop, delta = population(sc, POOL_SEED, max(120, 9720 // sc["n"])), np.zeros(K)
    for _ in range(3):
        delta -= year_drift(u, delta, pop)
        delta[0] = 0
    return u, delta


def check_year_truth(sc):
    """Largest error of the T2 truth, judged by an independent population four times as large. Formal runs stop above TRUTH_TOL."""
    pop, rng, worst = population(sc, CHECK_SEED, 4 * max(120, 9720 // sc["n"])), np.random.default_rng(CHECK_SEED + 1), 0.0
    for _ in range(60):
        u, delta = draw_years(rng, sc)
        worst = max(worst, float(np.abs(year_drift(u, delta, pop)[1:]).max()))
    return worst


def generate(rng, sc, shares_only=False):
    reg, cls = layout(sc)
    n, w = len(reg), s.equal_cell_weights(reg, cls)
    theta, tau = np.asarray(sc["theta"], float), np.asarray(sc["tau"], float)
    fr, rk, p = sc["region_share"], sc["corr_k"], sc["persist"]

    def effects(m):
        return rng.standard_normal((m, 1)) * np.sqrt(rk) + rng.standard_normal((m, K)) * np.sqrt(1 - rk)

    region = effects(9) * tau * np.sqrt(fr)
    shift = region.mean(0) if sc.get("cells") is None else w @ region[reg]     # these nine regions' average departure from the wider set of regions (T4)
    region = (region - shift)[reg]             # so the primary target T2 equals the scenario's theta exactly
    lasting = gauge_effects(effects(n), theta, tau * np.sqrt(1 - fr), sc, cls, w)
    val_eff = p * lasting + np.sqrt(1 - p ** 2) * effects(n) * tau * np.sqrt(1 - fr)
    test_eff = lasting
    sF = np.exp(rng.normal(np.log(sc["rmse_med"]), sc["rmse_logsd"], n)).clip(0.25, 2.0)
    truths = {"fin": theta + w @ (region + test_eff), "these": theta.copy(), "new": theta - shift}

    T, phi, rs = VAL + TEST, sc["phi"], sc["shock"]
    shared = np.sqrt(rs) * ar1(rng, (T, 9), phi)[:, reg] + np.sqrt(1 - rs) * ar1(rng, (T, n), phi)
    own = np.sqrt(rs) * ar1(rng, (T, 9, K), phi)[:, reg] + np.sqrt(1 - rs) * ar1(rng, (T, n, K), phi)
    r = np.asarray(sc["r"], float)
    z2 = np.empty((T, n, K + 1), np.float32)
    z2[..., :K] = (r * shared[..., None] + np.sqrt(1 - r ** 2) * own) ** 2
    z2[..., K] = shared ** 2

    keep = np.ones((T, n), bool)
    day = np.arange(T)
    for i in range(n):
        for _ in range(rng.poisson(sc["gaps"] * T / 365)):
            a = rng.integers(T)
            keep[a:a + rng.geometric(1 / 8) + 7, i] = False       # outage, plus the 7 days that cannot be forecast after it
    winter = (day % 365 >= 61) & (day % 365 < 158)                 # day 0 = 1 October: December to February plus 7 days
    keep[np.ix_(winter, rng.random(n) < sc["winter"])] = False
    keep[:365, rng.random(n) < sc["short"]] = False
    restored = 0
    for a, b in ((0, VAL), (VAL, T)):
        thin = keep[a:b].sum(0) < 60
        keep[a:b, thin] = True                                     # never leave a gauge without scored days
        restored += int(thin.sum())
    season = (1 + 0.3 * np.sin(2 * np.pi * day / 365)) ** 2
    out = []
    for a, b, eff in ((0, VAL, val_eff), (VAL, T, test_eff)):
        k = keep[a:b].astype(float)
        g = season[a:b, None] * k
        g = g * (k.sum(0) / g.sum(0))                              # season changes error size, not the gauge's true RMSE
        size = np.concatenate([(sF[:, None] + theta + region + eff).clip(0.05), sF[:, None]], 1) ** 2
        starts = np.arange(0, b - a, BLOCK)
        if a == VAL and "u" in sc:
            if shares_only:
                return year_shares(starts, g)
            size = yearly_size(size, starts, g, sc)
        E = np.add.reduceat(z2[a:b] * g[..., None].astype(np.float32), starts, axis=0) * size
        out.append((E, np.add.reduceat(k, starts, axis=0)))
    return reg, cls, out[0], out[1], truths, restored


# ------------------------------------------------------------------ one simulated study
def bounded_outcomes(suff, truth, cap=None):
    """H1 (B2) and H2 (B1) outcomes of one study (PLAN.md section 16). Only lags 1..cap count; L0 never does.
    A lag is truly sufficient if its T2 truth is below the margin by more than EPS. A deterministic or invalid endpoint
    carries no certification (agreed_claims). Returns [h1_correct, h1_false_global, h1_false_lag, h2_correct, h2_false]."""
    cap = K_CAP if cap is None else cap
    suff, t = np.asarray(suff, bool), np.asarray(truth, float)
    good = t < s.MARGIN - s.EPS
    cert, ok = suff[1:cap + 1], good[1:cap + 1]
    return [bool((cert & ok).any()), bool(cert.any() and not ok.any()), bool((cert & ~ok).any()),
            bool(suff[cap] and good[cap]), bool(suff[cap] and not good[cap])]


def shortest_onehot(suff):
    """H3 (descriptive): the shortest certified lag over L0..L7 as K + 1 indicators (the last means none certified)."""
    x = np.flatnonzero(np.asarray(suff, bool))
    out = [False] * (K + 1)
    out[int(x[0]) if len(x) else K] = True
    return out


def one_study(keys, sc, variants):
    if sc.get("year"):
        u, delta = draw_years(rng_for(keys, 5), sc)
        sc = {**sc, "u": u, "delta": delta}
    reg, cls, _, (E, N), truth, restored = generate(rng_for(keys, 0), sc)
    n, w, cell = len(reg), s.equal_cell_weights(reg, cls), s.collapse_singletons(reg, cls)
    D, ok = s.difference_replicates(rng_for(keys, 2), E, N, N_BOOT)
    d = s.point(E, N)
    planned = s.simultaneous_bounds(w @ d, s.mean_replicates(D, ok, s.stratified_weights(rng_for(keys, 4), cell, N_BOOT), w),
                                    n - len(np.unique(cell)))[:2]
    ladder, status, _ = st.studentized_bounds(d, D, ok, w, cls, cell, len(E), rng_for(keys, 8), LEVELS)
    live = status == "ok"

    t, (k_suff, k_min) = truth["these"], s.true_targets(truth["these"])
    res = np.zeros((len(variants), len(RESULT_COLS)), np.int8)
    miss = np.zeros((len(variants), 2, K), np.int8)
    for i, v in enumerate(variants):
        kind, level, _ = VARIANTS[v]
        a = planned if kind != "studentized" else ladder[LEVELS.index(level)]
        b = ladder[LEVELS.index(level)] if kind != "planned" else planned
        suff, worse, _ = st.agreed_claims(a, b, status, s.MARGIN)
        got = s.minimum_claimed(suff, worse)
        res[i] = [s.is_false(suff, worse, truth["fin"]), s.is_false(suff, worse, t), s.is_false(suff, worse, truth["new"]),
                  k_suff >= 0 and suff[k_suff], bool((suff & (t < s.MARGIN - s.EPS)).any()),
                  k_min >= 0 and got == k_min, got >= 0 and got != k_min, *bounded_outcomes(suff, t), *shortest_onehot(suff),
                  s.outcome(suff, worse)]
        # one-sided misses of the bounds the claims use, for every lag L0..L7 (PROTOCOL.md section 8.3 a)
        miss[i, 0] = live & (np.maximum(a[1], b[1]) < t - s.EPS)
        miss[i, 1] = live & (np.minimum(a[0], b[0]) > t + s.EPS)
    return res, miss, restored


def chunk(job):
    sc, stage, variants, c, size = job
    out = [one_study((SEEDS[stage], sc["index"], c, i), sc, variants) for i in range(size)]
    return np.stack([a for a, _, _ in out]), np.stack([b for _, b, _ in out]), sum(x for _, _, x in out)


# ------------------------------------------------------------------ design, approval and scenarios

def _counts(x):
    """Cell counts exactly as written: 9 rows of 3 whole numbers from 0 to 5. Floats, booleans and text are refused, never rounded."""
    shape_ok = isinstance(x, list) and len(x) == 9 and all(isinstance(row, list) and len(row) == 3 for row in x)
    if not shape_ok or not all(type(v) is int and 0 <= v <= MAX_PER_CELL for row in x for v in row):
        raise RuntimeError("design.json: cells must be 9 rows (ecoregions in the order of design_size.REGIONS) of 3 whole numbers "
                           f"from 0 to {MAX_PER_CELL} (minimal, intermediate, regulated)")
    return np.array(x, int)


def approval_text(value, what):
    """A written approval: text of at least 20 characters with a date (YYYY-MM-DD). Booleans, null, empty text and placeholders are refused."""
    if not isinstance(value, str) or len(value.strip()) < 20 or not re.search(r"\b\d{4}-\d{2}-\d{2}\b", value) \
            or any(p in value.lower() for p in PLACEHOLDERS):
        raise RuntimeError(f"design.json: {what} is not approved in writing (text of at least 20 characters with the author's name and a date, "
                           "YYYY-MM-DD; true, false, null and placeholders are refused)")
    return value.strip()


def design_binding(d, cells):
    """Review I01: the design must be the written-rule allocation that design_size.py saved for a named feasibility run, population and
    cell size, and the Stage 0 refit check must have a recorded result that allows simulations without refitting."""
    run, pop, m = d.get("feasibility_run"), d.get("population"), d.get("per_cell")
    if not isinstance(run, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", run) or pop not in ds.POPULATIONS or type(m) is not int or m not in (4, 5):
        raise RuntimeError("design.json must name feasibility_run, population (primary or primary_plus_secondary) and per_cell (4 or 5)")
    f = FEASIBILITY / run / "cells_by_rules.json"
    if not f.exists():
        raise RuntimeError(f"{f} not found: run the metadata check and design_size.py, then copy its counts into design.json")
    rec = json.loads(f.read_text(encoding="utf-8"))
    comp = FEASIBILITY / run / "completeness.csv"
    if rec.get("rows") != ds.REGIONS or rec.get("columns") != ds.CLASSES or not comp.exists() or rec.get("completeness_sha256") != sha(comp):
        raise RuntimeError(f"{f} does not match the fixed region list or its completeness.csv; run design_size.py again")
    key = f"{pop}_{m}_per_cell"
    if rec.get("cells", {}).get(key) != cells.tolist():
        raise RuntimeError(f"design.json cells differ from the allocation '{key}' that design_size.py wrote for run {run}")
    empty = [f"{r}/{q}" for (r, q), v in zip(ds.CELLS, cells.ravel()) if v == 0]
    accepted = ""
    if empty:
        accepted = approval_text(d.get("empty_cells_accepted_by_author"), "acceptance of the empty cells, which change the T2 population,")
        missing = [x for x in empty if x not in accepted]
        if missing:
            raise RuntimeError(f"The author's acceptance of the empty cells, which change the T2 population, must name each of them; missing: {missing}")
    refit = d.get("refit_check_run")
    rf = STAGE0 / str(refit) / "refit_result.json" if isinstance(refit, str) and re.fullmatch(r"[A-Za-z0-9_.-]+", refit) else None
    if rf is None or not rf.exists():
        raise RuntimeError("design.json must name refit_check_run, a Stage 0 refit check with a saved refit_result.json")
    if json.loads(rf.read_text(encoding="utf-8")).get("rule_met") is not True:
        raise RuntimeError("Refit rule NOT MET: refitting must be added to the generator before development (PLAN.md section 8)")
    return {"feasibility_run": run, "population": pop, "per_cell": m, "cells_by_rules.json": sha(f), "completeness.csv": sha(comp),
            "refit_check_run": refit, "refit_result.json": sha(rf), "empty_cells": empty, "empty_cells_accepted": accepted}


def read_design(stage, run_id=None):
    """Real gauges per cell. Formal stages also need the run id they run under, which must equal design.json's run_id exactly,
    the binding to the feasibility output, and the author's written approval of that stage naming that run id as a whole token.
    Returns the counts and either a note (smoke) or the binding record, which is part of the code hash."""
    if not DESIGN.exists():
        if stage == "smoke":
            return np.full((9, 3), 5), "no design.json yet: balanced 135-gauge placeholder"
        raise RuntimeError(f"{stage} needs simulation/design.json with the real gauges per cell and the author's approval")
    d = json.loads(DESIGN.read_text(encoding="utf-8"))
    cells = _counts(d.get("cells"))
    if stage == "smoke":
        return cells, str(d.get("source", ""))
    if not MIN_GAUGES <= cells.sum() <= MAX_GAUGES:
        raise RuntimeError(f"The design has {cells.sum()} gauges; the approved range is {MIN_GAUGES} (minimum) to {MAX_GAUGES}. Stop and consult.")
    if (cells == 0).any() and not d.get("empty_cells_accepted_by_author"):
        raise RuntimeError("The design has empty cells, which change the T2 population. That decision is the author's.")
    run = d.get("run_id")
    if not isinstance(run, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", run):
        raise RuntimeError("design.json must name the run_id that its approvals cover")
    if run_id is None:
        raise RuntimeError(f"The stage '{stage}' needs the run id it runs under")
    if run_id != run:
        raise RuntimeError(f"design.json approvals cover run {run}, not {run_id}")
    stages = d.get("approved_stages")
    text = approval_text(stages.get(stage) if isinstance(stages, dict) else None, f"the stage '{stage}'")
    if not re.search(r"(?<![A-Za-z0-9_.-])" + re.escape(run) + r"(?![A-Za-z0-9_-]|\.[A-Za-z0-9_-])", text):
        raise RuntimeError(f"design.json: the approval of the stage '{stage}' does not name run {run}")
    return cells, dict(design_binding(d, cells), run_id=run)
def check_calibration(cal):
    """Stage 0 settings must be finite; a NaN would silently poison every simulated study."""
    bad = [k for k, v in cal.items() if k != "note" and not np.all(np.isfinite(np.asarray(v, float)))]
    if bad:
        raise RuntimeError(f"Stage 0 calibration has non-finite values for {bad}; fix Stage 0 before simulating")
    if len(cal["theta"]) != K or len(cal["tau"]) != K or len(cal["error_corr_with_F"]) != K:
        raise RuntimeError("Stage 0 calibration does not have one value per L0..L7")


def by_class(means, sds, lags=range(1, 8), theta=None, tau=None):
    """Class means and SDs for the given lags; other lags keep theta and tau in every class."""
    theta, tau = theta or [0.6] + [0.02] * 7, tau or [0.3] + [0.03] * 7
    return {"theta": theta, "tau": tau,
            "cm": [[m if k in lags else theta[k] for k in range(K)] for m in means],
            "cs": [[q if k in lags else tau[k] for k in range(K)] for q in sds]}


def least_precise_class(cells):
    """The class whose share of T2 is estimated least precisely: largest sum of 1/n_c over its occupied cells (equal cell weights).
    Ties go to the lower index (minimal, intermediate, regulated). Fixed by the design before any formal run (PLAN.md section 8)."""
    cells = np.asarray(cells, float)
    v = [float(np.sum(1 / cells[cells[:, j] > 0, j])) for j in range(3)]
    return int(np.argmax(v))


def focus(values, j):
    """values lists the wide or shifted class first; move it to class j and keep the others in order."""
    rest = list(values[1:])
    return rest[:j] + [values[0]] + rest[j:]


def scenarios(cal, cells):
    lp = least_precise_class(cells)
    th8, tau8 = [0.6, 0.06, 0.04, 0.02, 0.005, 0.004, 0.003, 0.002], [0.3] + [0.03] * 7   # PLAN.md section 16, V8 (corrected)
    v8 = {"theta": th8, "tau": tau8, "cm": [list(th8) for _ in range(3)],
          "cs": [[(0.06 if c == lp else 0.01) if k in (2, 3) else tau8[k] for k in range(K)] for c in range(3)],
          "shape": "gamma", "region_share": 0.5, "shock": 0.5, "corr_k": 0.8, "phi": 0.5, "gaps": 0, "winter": 0.0, "short": 0.0, "wide_class": lp}
    check_calibration(cal)
    base = {"n": int(np.sum(cells)), "cells": np.asarray(cells).tolist(), "uneven": False, "tau": [0.3] + [0.03] * 7, "corr_k": 0.5,
            "persist": 1.0, "region_share": 0.0, "shock": 0.2, "phi": 0.3, "r": [0.5] + [0.97] * 7, "gaps": 4, "winter": 0.0,
            "short": 0.0, "rmse_med": 0.5, "rmse_logsd": 0.5, "shape": "normal"}
    edge = [0.6] + [0.02] * 7
    two = [0.6, 0.09, 0.01, 0.005, 0.0, 0.0, 0.0, 0.0]
    design_settings = dict(theta=two, region_share=0.25, winter=0.2)
    # mixed truths: L1 clearly worse, L2 at the margin, longer lags fine; skewed losses with SD 1.5 x mean beyond L2
    mixed = dict(theta=[0.6, 0.09, 0.02, 0.005, 0.004, 0.003, 0.002, 0.001],
                 tau=[0.3, 0.067, 0.03, 0.0075, 0.006, 0.0045, 0.003, 0.0015])
    v1 = {"theta": cal["theta"], "tau": [max(t, 0.002) for t in cal["tau"]], "corr_k": float(np.clip(cal["corr_between_k"], 0, 0.95)),
          "phi": float(np.clip(cal["error_autocorrelation"], 0, 0.9)),
          "shock": float(np.clip(cal["error_corr_between_gauges"], 0, 0.8)), "r": [float(np.clip(x, 0, 0.9999)) for x in cal["error_corr_with_F"]],
          "rmse_med": cal["rmse_F_median"], "rmse_logsd": cal["rmse_F_log_sd"], "region_share": 0.25, "winter": 0.2, "short": 0.2}
    develop = [
        ("Normal, similar models", "error", dict(theta=edge, corr_k=0.9)),
        ("Normal, different models", "error", dict(theta=edge, corr_k=0.2)),
        ("Normal, SD 0.03", "error", dict(theta=edge)),
        ("Not monotonic", "error", dict(theta=[0.6, 0.09, 0.02, 0.01, 0.03, 0.0, 0.02, 0.0])),
        ("L2 at margin, longer fine", "error", dict(theta=[0.6, 0.09, 0.02, 0.005, 0.003, 0.002, 0.001, 0.0], corr_k=0.8)),
        ("Strong autocorrelation", "error", dict(theta=edge, phi=0.7)),
        ("Regional effects and shocks", "error", dict(theta=edge, region_share=0.5, shock=0.6)),
        ("Winter gaps, outages, short records", "error", dict(theta=edge, gaps=8, winter=0.33, short=0.33)),
        ("Two groups of gauges", "error", dict(theta=edge, shape="twogroup")),
        ("Lognormal 0.5", "error", dict(theta=edge, shape="lognormal0.5")),
        ("Lognormal 0.9", "error", dict(theta=edge, shape="lognormal0.9")),
        ("Gamma", "error", dict(theta=edge, shape="gamma")),
        ("10% of gauges with a large loss", "error", dict(theta=edge, shape="rare10")),
        *[(f"One class SD {q:.2f}, others 0.01", "error", dict(by_class([0.02] * 3, focus([q, 0.01, 0.01], lp)), shape="gamma", wide_class=lp))
          for q in (0.02, 0.04, 0.05, 0.06)],
        ("Class means 0.04/0.01/0.01, SD 0.06/0.01/0.01", "error",
         dict(by_class(focus([0.04, 0.01, 0.01], lp), focus([0.06, 0.01, 0.01], lp)), shape="gamma", wide_class=lp)),
        ("Year effects SD 0.01, three-year T2 at margin", "error", dict(theta=edge, shape="gamma", year=0.01)),
        ("Mixed truths, equal classes", "error", dict(mixed, shape="gamma")),
        ("Mixed truths, one class SD 0.06 at L2", "error",
         dict(by_class([0.02] * 3, focus([0.06, 0.01, 0.01], lp), lags=(2,), theta=mixed["theta"], tau=mixed["tau"]), shape="gamma", wide_class=lp)),
        ("V1 settings", "power", dict(v1)),
        ("V1 settings, gauge variation x1.5", "power", dict(v1, tau=[1.5 * t for t in v1["tau"]])),
        ("Three days needed, L2 loss 0.04, SD 0.03", "power", dict(theta=[0.6, 0.09, 0.04, 0.005, 0.0, 0.0, 0.0, 0.0], region_share=0.25, winter=0.2)),
        ("Small gauge variation, strong shared shocks", "power", dict(design_settings, tau=[0.3] + [0.008] * 7, shock=0.6)),
    ]
    l1 = lambda loss: dict(design_settings, theta=[0.6, loss, 0.01, 0.005, 0.0, 0.0, 0.0, 0.0], tau=[0.3, 0.067] + [0.03] * 6)  # noqa: E731
    size = [
        (POWER_DESIGN, "size", dict(design_settings)),
        (POWER_CAP, "size", dict(design_settings, theta=[0.6, 0.09, 0.03, 0.01, 0.0, 0.0, 0.0, 0.0])),
        ("P3 Cap boundary, near margin: L3 loss 0.015", "size", dict(design_settings, theta=[0.6, 0.09, 0.03, 0.015, 0.0, 0.0, 0.0, 0.0])),
        ("P4 L1 loss 0.04, SD 0.067", "size", l1(0.04)),
        ("P5 L1 loss 0.06, SD 0.067", "size", l1(0.06)),
        ("P6 L1 loss 0.09, SD 0.067", "size", l1(0.09)),
        ("P7 V1 settings", "size", dict(v1)),
        ("P8 Design + strong regional dependence", "size", dict(design_settings, region_share=0.5, shock=0.6)),
        ("P9 Design + heavy missingness", "size", dict(design_settings, gaps=8, winter=0.33, short=0.33)),
        ("P10 Loss mostly in one class", "size",
         dict(by_class([0.02, 0.005, 0.005], [0.03, 0.005, 0.005], lags=(2,), theta=[0.6, 0.09, 0.01] + mixed["theta"][3:],
                       tau=[0.3, 0.067, 0.015] + mixed["tau"][3:]), shape="gamma")),
    ]
    verify = [
        ("Reserved: all at margin, mixed settings", "verify", dict(theta=edge, corr_k=0.6, phi=0.5, region_share=0.3, shock=0.4, gaps=6, winter=0.25, short=0.25)),
        ("Reserved: not monotonic", "verify", dict(theta=[0.5, 0.12, 0.02, 0.04, 0.02, 0.005, 0.02, 0.0], corr_k=0.3, phi=0.5, region_share=0.3)),
        ("Reserved: different models, larger variation", "verify", dict(theta=edge, tau=[0.3] + [0.05] * 7, corr_k=0.1, winter=0.2, shock=0.4)),
        ("Reserved seeds: V1 settings", "verify", dict(v1)),
        ("Reserved: one class lognormal, wide", "verify", dict(by_class([0.02] * 3, [0.015, 0.055, 0.015]), shape="lognormal0.7", region_share=0.3)),
        ("Reserved: L3 at margin, one class wide, uneven days", "verify",
         dict(by_class([0.02] * 3, [0.01, 0.01, 0.06], lags=(3,), theta=[0.6, 0.07, 0.035, 0.02, 0.005, 0.004, 0.003, 0.002],
                       tau=[0.3, 0.067, 0.045, 0.03, 0.0075, 0.006, 0.0045, 0.003]), shape="gamma", gaps=8, winter=0.33, short=0.33)),
        ("Reserved V7: global H1 null with year effects", "verify",
         dict(theta=[0.6] + [0.02] * 7, shape="gamma", year=0.015, region_share=0.25, shock=0.4, winter=0.2)),
        ("Reserved V8: cap boundary, least precise class, strong dependence", "verify", v8),
    ]
    out = {"develop": [], "size": [], "verify": []}
    i = 0
    for group, items in (("develop", develop), ("size", size), ("verify", verify)):
        for name, kind, change in items:
            out[group].append({**base, **change, "name": name, "kind": kind, "index": i})
            i += 1
    out["smoke"] = out["develop"]
    return out


POWER_DESIGN = "P1 Design: L2 loss 0.01, L3 0.005, SD 0.03"
POWER_CAP = "P2 Only the cap is sufficient: L3 loss 0.01"
MUST_PASS = (POWER_DESIGN, POWER_CAP)   # both need H1 power >= 80% (PLAN.md section 16)


# ------------------------------------------------------------------ helpers
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()



def code_hash(cells, binding=None):
    """Everything a result depends on: code, statistics modules, calibration, governing plan and station rules, cells and their binding."""
    return {"simulate.py": sha(__file__), "e3b_stats.py": sha(ROOT / "src" / "e3b_stats.py"),
            "e3b_studentized.py": sha(ROOT / "src" / "e3b_studentized.py"), "design_size.py": sha(Path(ds.__file__)),
            "calibration.json": sha(CALIBRATION), "PLAN.md": sha(PLAN), "STATION_SELECTION.md": sha(STATION),
            "cells": hashlib.sha256(json.dumps(np.asarray(cells).tolist()).encode()).hexdigest(), "K_cap": K_CAP,
            "binding": hashlib.sha256(json.dumps(binding if isinstance(binding, dict) else None, sort_keys=True).encode()).hexdigest()}


def current_code(stage, run_id):
    return code_hash(*read_design(stage, run_id))


def evidence(out):
    """SHA-256 of the files a stage's record rests on."""
    return {name: sha(out / name) for name in ("config.json", "results.csv", "one_sided_misses.csv")}


COUNT_COLS = RESULT_COLS[:-1] + ["worst_miss", "outcome_min", "outcome_suff_only", "outcome_none"]


def check_results(r, n, variants=None, names=None):
    """Review I02: fails closed on empty, incomplete, duplicated or impossible results. n is the exact number of studies per scenario."""
    if not isinstance(r, pd.DataFrame) or r.empty:
        raise RuntimeError("No simulation results: an empty table cannot pass")
    if not {"scenario", "variant", "n_sim", "worst_miss", "false_these"} <= set(r.columns):
        raise RuntimeError("Simulation results lack required columns")
    if r.duplicated(["scenario", "variant"]).any():
        raise RuntimeError("Simulation results have duplicate scenario and procedure rows")
    if len(r) != r["scenario"].nunique() * r["variant"].nunique():
        raise RuntimeError("Simulation results are incomplete: not every scenario has every procedure")
    if variants is not None and sorted(set(r["variant"])) != sorted(set(variants)):
        raise RuntimeError(f"Simulation results have procedures {sorted(set(r['variant']))}, expected {sorted(set(variants))}")
    if names is not None and sorted(set(r["scenario"])) != sorted(set(names)):
        raise RuntimeError("Simulation results do not have exactly the expected scenarios")
    if not (np.asarray(r["n_sim"]) == n).all():
        raise RuntimeError(f"Simulation results must have exactly {n} studies in every scenario")
    for c in [c for c in COUNT_COLS if c in r]:
        x = np.asarray(r[c], float)
        if not (np.isfinite(x).all() and (x == np.round(x)).all() and (x >= 0).all() and (x <= n).all()):
            raise RuntimeError(f"Simulation results: '{c}' must be whole counts from 0 to {n}")
    if {"outcome_min", "outcome_suff_only", "outcome_none"} <= set(r.columns) and \
            (r[["outcome_min", "outcome_suff_only", "outcome_none"]].sum(axis=1) > n).any():
        raise RuntimeError("Simulation results: outcome counts exceed the number of studies")
def pct(x, n, sided="two"):
    lo, hi = s.clopper_pearson(int(x), int(n), CONF, sided)
    return f"{100 * x / n:.1f}% ({100 * lo:.1f} to {100 * hi:.1f})" if sided == "two" else f"{100 * x / n:.2f}% (upper {100 * hi:.2f})"


def run_stage(stage, run_id, variants):
    cells, source = read_design(stage, run_id)
    code = code_hash(cells, source)
    out = HERE / "runs" / run_id / stage
    out.mkdir(parents=True, exist_ok=True)
    cal = json.loads(CALIBRATION.read_text(encoding="utf-8"))
    scs = scenarios(cal, cells)[stage]
    config = {"stage": stage, "code": code, "variants": variants, "n_studies": N_STUDIES[stage], "seed": SEEDS[stage],
              "n_boot": N_BOOT, "block": BLOCK, "design_source": source, "scenarios": scs}
    cfg_path = out / "config.json"
    if cfg_path.exists():
        old = json.loads(cfg_path.read_text(encoding="utf-8"))
        if old["code"] != config["code"] or old["variants"] != variants or old["n_studies"] != config["n_studies"] or old["seed"] != config["seed"]:
            raise RuntimeError(f"{stage}: saved results were made with different code, design, settings or variants. "
                               "Use a new run id; do not mix results.")
    else:
        cfg_path.write_text(json.dumps(config, indent=1), encoding="utf-8")
    if stage != "smoke":                                       # PLAN.md section 8: formal work stops if the truth is off
        truth_file = out / "year_truth.json"
        if not truth_file.exists():
            errors = {sc["name"]: check_year_truth(sc) for sc in scs if sc.get("year")}
            if any(v > TRUTH_TOL for v in errors.values()):
                raise RuntimeError(f"Year-effect truth is off by more than {TRUTH_TOL} deg C: {errors}. Formal execution stops.")
            truth_file.write_text(json.dumps({"tolerance": TRUTH_TOL, "largest_error": errors}, indent=1), encoding="utf-8")
        _POOL.clear()
    n_sim = N_STUDIES[stage]
    size = min(CHUNK, n_sim)
    workers = max(1, min(3, (os.cpu_count() or 2) - 1))
    timing_path = out / "timings.json"
    timings = json.loads(timing_path.read_text(encoding="utf-8")) if timing_path.exists() else {}
    t0 = time.time()
    with mp.get_context("spawn").Pool(workers) as pool:        # the same start method on Windows and elsewhere
        for j, sc in enumerate(scs, 1):
            path = out / f"scenario_{sc['index']:02d}.npz"
            if not path.exists():
                ts = time.time()
                got = list(pool.imap(chunk, [(sc, stage, variants, c, size) for c in range(n_sim // size)]))
                np.savez_compressed(path, res=np.concatenate([a for a, _, _ in got]), miss=np.concatenate([b for _, b, _ in got]),
                                    restored=sum(x for _, _, x in got))
                timings[sc["name"]] = {"seconds": time.time() - ts, "workers": workers, "studies": n_sim, "gauges": sc["n"]}
                timing_path.write_text(json.dumps(timings, indent=1), encoding="utf-8")
            with open(out / "progress.log", "a", encoding="utf-8") as fh:
                fh.write(f"{datetime.now().isoformat(timespec='seconds')} {stage} {j}/{len(scs)} {sc['name']}\n")
            print(f"{stage}: scenario {j} of {len(scs)} done ({(time.time() - t0) / 60:.1f} min this session): {sc['name']}", flush=True)
    rows, miss_rows = [], []
    for sc in scs:
        z = np.load(out / f"scenario_{sc['index']:02d}.npz")
        if z["res"].shape[:2] != (n_sim, len(variants)) or z["miss"].shape[:2] != (n_sim, len(variants)):
            raise RuntimeError(f"{stage}: saved scenario {sc['name']} has the wrong number of studies or procedures; use a new run id")
        for i, v in enumerate(variants):
            r, m = z["res"][:, i], z["miss"][:, i].sum(0)      # m: upper and lower misses for L0..L7
            rows.append({"scenario": sc["name"], "kind": sc["kind"], "gauges": sc["n"], "variant": v, "n_sim": len(r),
                         **{c: int(r[:, j].sum()) for j, c in enumerate(RESULT_COLS[:-1])}, "worst_miss": int(m.max()),
                         "outcome_min": int((r[:, -1] == 1).sum()), "outcome_suff_only": int((r[:, -1] == 2).sum()),
                         "outcome_none": int((r[:, -1] == 3).sum()), "restored_gauge_periods": int(z["restored"])})
            miss_rows += [{"scenario": sc["name"], "variant": v, "n_sim": len(r), "bound": b, **{f"L{k}": int(m[q, k]) for k in range(K)}}
                          for q, b in enumerate(("upper", "lower"))]
    r, mr = pd.DataFrame(rows), pd.DataFrame(miss_rows)
    check_results(r, n_sim, variants, [sc["name"] for sc in scs])
    r.to_csv(out / "results.csv", index=False)
    mr.to_csv(out / "one_sided_misses.csv", index=False)
    return scs, r, timings, workers


def table(df, cols):
    lines = ["| " + " | ".join(h for _, h in cols) + " |", "|" + "---|" * len(cols)]
    for _, x in df.iterrows():
        lines.append("| " + " | ".join(f(x) for f, _ in cols) + " |")
    return lines + [""]


def rate(col):
    return lambda x: pct(x[col], x["n_sim"])


STANDARD = [(lambda x: x["scenario"], "Scenario"), (lambda x: str(x["gauges"]), "Gauges"), (lambda x: x["variant"], "Procedure"),
            (rate("false_these"), "False claims, T2"), (rate("worst_miss"), "One-sided misses, worst lag and side"),
            (rate("false_min"), "False minimum"), (rate("false_new"), "False claims, new regions"),
            (rate("false_fin"), "False claims, included gauges"), (rate("suff_k0"), "Sufficient at true shortest k"),
            (lambda x: pct(x["n_sim"] - x["outcome_none"], x["n_sim"]), "Any sufficiency claimed"),
            (rate("min_correct"), "Correct minimum"), (rate("outcome_suff_only"), "Sufficiency only (minimum unresolved)"),
            (rate("outcome_none"), "No sufficiency")]


# ------------------------------------------------------------------ rules

def passes(r, limit, n, variants=None, names=None):
    """Both mandatory checks in every scenario: (a) one-sided misses at every lag and side, (b) false claims about T2.
    The results are checked first (check_results); invalid evidence raises instead of passing."""
    check_results(r, n, variants, names)
    return bool((r["worst_miss"] <= limit).all() and (r["false_these"] <= limit).all())

def screening(r, n=None, names=None):
    """One row per procedure, in ladder order (PLAN.md section 5)."""
    n = N_STUDIES["develop"] if n is None else n
    check_results(r, n, list(VARIANTS), names)
    out = []
    for v, (_, _, selectable) in VARIANTS.items():
        g = r[r["variant"] == v]
        out.append({"variant": v, "selectable": selectable, "passes_screen": passes(g, int(np.floor(TOL * n + 1e-9)), n, [v], names),
                    "worst_one_sided": (g["worst_miss"] / n).max(), "worst_these": (g["false_these"] / n).max(),
                    "worst_scenario": g.loc[g[["worst_miss", "false_these"]].max(axis=1).idxmax(), "scenario"]})
    return pd.DataFrame(out)
def choose(e):
    """First level on the ladder that passes; None if no level does."""
    ok = e[e["selectable"].astype(bool) & e["passes_screen"].astype(bool)]
    return str(ok.iloc[0]["variant"]) if len(ok) else None


def decide_power(p_design, p_cap):
    """PLAN.md section 16: H1 power must reach 80% in both P1 (design) and P2 (only the cap sufficient); otherwise NO-GO and fallback."""
    return "GO, H1 primary" if p_design >= POWER_MIN and p_cap >= POWER_MIN else "NO-GO"


# ------------------------------------------------------------------ stages
def stage_smoke(run_id):
    scs, r, timings, workers = run_stage("smoke", run_id, list(VARIANTS))
    per = np.mean([t["seconds"] * t["workers"] / t["studies"] for t in timings.values()])
    cells, source = read_design("smoke")
    allsc = scenarios(json.loads(CALIBRATION.read_text(encoding="utf-8")), cells)
    load = {k: N_STUDIES[k] * len(allsc[k]) for k in ("develop", "size", "verify")}
    L = ["# SMOKE TEST - NOT EVIDENCE", "",
         f"Run {run_id}. {N_STUDIES['smoke']} studies per development scenario, {int(np.sum(cells))} gauges ({source}). These numbers only "
         "show that the code runs; they must not be used for any decision.", "",
         f"Average CPU time per study: {per:.2f} s, start-up included. With {workers} worker processes, projected wall time: "
         + "; ".join(f"{k} {v * per / workers / 3600:.1f} h" for k, v in load.items()) + ".", "",
         f"Any study where the code failed would have stopped the run. Gauge-periods restored to 60 days: {int(r['restored_gauge_periods'].sum())}.", ""]
    (HERE / "runs" / run_id / "smoke" / "SMOKE_NOT_EVIDENCE.md").write_text("\n".join(L), encoding="utf-8")
    print("SMOKE TEST COMPLETE (not evidence)")


def stage_develop(run_id):
    scs, r, timings, workers = run_stage("develop", run_id, list(VARIANTS))
    e = screening(r, N_STUDIES["develop"], [sc["name"] for sc in scs])
    e.to_csv(HERE / "runs" / run_id / "develop" / "screening.csv", index=False)
    limit = int(np.floor(TOL * N_STUDIES["develop"] + 1e-9))
    L = ["# E3b simulation: development stage", "",
         f"Run {run_id}. {len(scs)} scenarios x {N_STUDIES['develop']} studies, {N_BOOT} bootstrap replicates. Made-up errors only. "
         "Brackets: two-sided 95% Clopper-Pearson Monte Carlo intervals.", "",
         f"## Screening: both checks at most {limit} of {N_STUDIES['develop']} in every scenario (rule fixed in PLAN.md before running)", ""]
    L += table(e, [(lambda x: x["variant"], "Procedure"), (lambda x: "yes" if x["selectable"] else "no (diagnostic)", "Selectable"),
                   (lambda x: "yes" if x["passes_screen"] else "no", "Passes"),
                   (lambda x: f"{100 * x['worst_one_sided']:.2f}%", "(a) Worst one-sided miss, L0-L7"),
                   (lambda x: f"{100 * x['worst_these']:.2f}%", "(b) Worst false-claim rate"), (lambda x: x["worst_scenario"], "Worst scenario")])
    L += [f"First level that passes: **{choose(e) or 'none: stop and consult'}**.", "", "## Every scenario and procedure", ""] + table(r, STANDARD)
    L += ["## Run time", ""] + [f"- {k}: {v['seconds'] / 60:.1f} min ({v['studies']} studies, {v['workers']} processes)" for k, v in timings.items()]
    (HERE / "runs" / run_id / "develop" / "develop_report.md").write_text("\n".join(L), encoding="utf-8")
    print("DEVELOPMENT STAGE COMPLETE")


def load_stage(run_id, stage, variants):
    """A stage's saved results, accepted only if they were made with the current code, design and binding, the stage's seed and study
    count, these procedures and exactly the stage's scenarios, and pass check_results."""
    out = HERE / "runs" / run_id / stage
    if not (out / "config.json").exists() or not (out / "results.csv").exists():
        raise RuntimeError(f"Confirmatory execution is not allowed: the {stage} stage has no result")
    cfg = json.loads((out / "config.json").read_text(encoding="utf-8"))
    cells, binding = read_design(stage, run_id)
    if cfg.get("code") != code_hash(cells, binding):
        raise RuntimeError(f"The {stage} results were made with other code, design, plan, station rules or calibration")
    if cfg.get("variants") != variants or cfg.get("n_studies") != N_STUDIES[stage] or cfg.get("seed") != SEEDS[stage]:
        raise RuntimeError(f"The {stage} results were made with other procedures, study counts or seeds")
    names = [sc["name"] for sc in scenarios(json.loads(CALIBRATION.read_text(encoding="utf-8")), cells)[stage]]
    if [sc.get("name") for sc in cfg.get("scenarios", [])] != names:
        raise RuntimeError(f"The {stage} results do not cover exactly the {stage} scenarios")
    r = pd.read_csv(out / "results.csv")
    check_results(r, N_STUDIES[stage], variants, names)
    return r, cfg, names, out


def write_record(out, name, record):
    record = dict(record, evidence=evidence(out))
    (out / name).write_text(json.dumps(record, indent=1, default=float), encoding="utf-8")


def read_record(out, name, what):
    f = out / name
    if not f.exists():
        raise RuntimeError(f"Confirmatory execution is not allowed: the {what} stage has no result")
    rec = json.loads(f.read_text(encoding="utf-8"))
    if rec.get("evidence") != evidence(out):
        raise RuntimeError(f"The {what} record does not match its evidence files (changed, missing or replaced after it was written)")
    return rec


def stage_lock(run_id):
    base = HERE / "runs" / run_id
    lock = base / LOCK_NAME
    if lock.exists():
        raise RuntimeError(f"{lock} already exists; a lock is never overwritten")
    cells, binding = read_design("lock", run_id)
    r, cfg, names, out = load_stage(run_id, "develop", list(VARIANTS))
    e = screening(r, N_STUDIES["develop"], names)
    chosen = choose(e)
    record = {"chosen_variant": chosen, "rule": "PLAN.md section 5", "locked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "develop_code": cfg["code"], "develop_evidence": evidence(out), "cells": cells.tolist(), "gauges": int(cells.sum()),
              "binding": binding, "screening": e.to_dict(orient="records")}
    lock.write_text(json.dumps(record, indent=1, default=float), encoding="utf-8")
    print(f"LOCKED: {chosen}" if chosen else "LOCKED: no level passed; verification will not run. Stop and consult.")


def locked_variant(run_id, stage):
    lock = HERE / "runs" / run_id / LOCK_NAME
    if not lock.exists():
        raise RuntimeError("No selection lock; run develop and lock first")
    rec = json.loads(lock.read_text(encoding="utf-8"))
    if rec.get("develop_code") != current_code(stage, run_id):
        raise RuntimeError("Code, design or calibration changed after the lock; this stage is not allowed with different code")
    if rec.get("develop_evidence") != evidence(HERE / "runs" / run_id / "develop"):
        raise RuntimeError("The development results changed after the lock")
    if rec.get("chosen_variant") not in VARIANTS or not VARIANTS[rec["chosen_variant"]][2]:
        raise RuntimeError("The lock records that no level passed")
    return rec["chosen_variant"]


def stage_verify(run_id):
    v = locked_variant(run_id, "verify")
    scs, r, timings, workers = run_stage("verify", run_id, [v])
    n, xmax = N_STUDIES["verify"], s.verification_max_count(N_STUDIES["verify"], TOL, CONF)
    ok = passes(r, xmax, n, [v], [sc["name"] for sc in scs])
    r["passes"] = (r["worst_miss"] <= xmax) & (r["false_these"] <= xmax)
    L = ["# E3b simulation: independent verification", "", f"Run {run_id}. Locked procedure: **{v}**. Reserved seeds and scenarios, "
         f"{n} studies each.", "",
         f"Rule: at most {xmax} failures of {n} (one-sided 95% Clopper-Pearson upper bound at most 6%) for each check, in every "
         "scenario: (a) one-sided misses at every lag L0-L7 and side; (b) false claims about T2.", ""]
    L += table(r, [(lambda x: x["scenario"], "Scenario"), (lambda x: pct(x["worst_miss"], x["n_sim"], "upper"), "(a) Worst one-sided miss"),
                   (lambda x: pct(x["false_these"], x["n_sim"], "upper"), "(b) False claims"), (rate("false_min"), "False minimum"),
                   (lambda x: "pass" if x["passes"] else "FAIL", "Result")])
    L += [f"**VERIFICATION {'PASS' if ok else 'FAIL'}.** " + ("" if ok else "Any failure prohibits confirmatory execution. ")
          + "No other procedure is substituted.", ""]
    out = HERE / "runs" / run_id / "verify"
    (out / "verify_report.md").write_text("\n".join(L), encoding="utf-8")
    write_record(out, "verify_result.json", {"passed": ok, "variant": v, "limit": xmax, "n": n, "code": current_code("verify", run_id)})
    print(f"VERIFICATION {'PASS' if ok else 'FAIL: confirmatory execution is prohibited'}")


def verification_status(run_id, stage="verify"):
    """Recomputes the verification result from its validated evidence. Raises unless it passed; returns the locked procedure."""
    v = locked_variant(run_id, stage)
    out = HERE / "runs" / run_id / "verify"
    rec = read_record(out, "verify_result.json", "verify")
    r, cfg, names, _ = load_stage(run_id, "verify", [v])
    xmax = s.verification_max_count(N_STUDIES["verify"], TOL, CONF)
    ok = passes(r, xmax, N_STUDIES["verify"], [v], names)
    if rec.get("passed") is not ok or rec.get("variant") != v or rec.get("limit") != xmax or rec.get("code") != cfg["code"]:
        raise RuntimeError("The verification record disagrees with its evidence")
    if not ok:
        raise RuntimeError("Confirmatory execution is PROHIBITED: verification failed")
    return v


def power_probabilities(r):
    p = {}
    for name in MUST_PASS:
        g = r[r["scenario"] == name]
        if len(g) != 1:
            raise RuntimeError(f"Power results lack the scenario '{name}'")
        p[name] = float(g["h1_correct"].iloc[0]) / float(g["n_sim"].iloc[0])
        if not (np.isfinite(p[name]) and 0 <= p[name] <= 1):
            raise RuntimeError(f"Power for '{name}' is not a probability")
    return p


def stage_size(run_id):
    v = verification_status(run_id, "size")
    scs, r, timings, workers = run_stage("size", run_id, [v])
    p = power_probabilities(r)
    verdict = decide_power(p[POWER_DESIGN], p[POWER_CAP])
    L = ["# E3b simulation: power at the locked design (PLAN.md section 16)", "", f"Run {run_id}. Locked procedure: **{v}**. {N_STUDIES['size']} studies per scenario.", "",
         f"H1 power (correct certification of some k <= {K_CAP}): P1 {100 * p[POWER_DESIGN]:.1f}%, P2 {100 * p[POWER_CAP]:.1f}% (each needs {100 * POWER_MIN:.0f}%): **{verdict}**.", ""]
    L += table(r, STANDARD + [(rate("h1_correct"), "H1 correct"), (rate("h2_correct"), "H2 (L3) correct"), (rate("h1_false_lag"), "False lag <= cap")])
    out = HERE / "runs" / run_id / "size"
    (out / "size_report.md").write_text("\n".join(L), encoding="utf-8")
    write_record(out, "power_result.json", {"p_design": p[POWER_DESIGN], "p_cap": p[POWER_CAP], "decision": verdict, "variant": v,
                                            "K_cap": K_CAP, "code": current_code("size", run_id)})
    print(f"POWER STAGE COMPLETE: {verdict}")


def confirmatory_gate(run_id):
    """Raises unless verification passed and H1 power is at least 80% in both must-pass scenarios, all recomputed from validated
    evidence made with the locked code, design, plan, station rules and cap. Passing it is not the author's approval."""
    v = verification_status(run_id, "size")
    out = HERE / "runs" / run_id / "size"
    rec = read_record(out, "power_result.json", "size")
    r, cfg, names, _ = load_stage(run_id, "size", [v])
    p = power_probabilities(r)
    decision = decide_power(p[POWER_DESIGN], p[POWER_CAP])
    if rec.get("decision") != decision or rec.get("variant") != v or rec.get("code") != cfg["code"] or rec.get("K_cap") != K_CAP \
            or not all(isinstance(rec.get(k), (int, float)) and np.isclose(rec[k], p[name]) for k, name in (("p_design", POWER_DESIGN), ("p_cap", POWER_CAP))):
        raise RuntimeError("Confirmatory execution is not allowed: the power record disagrees with its evidence")
    if decision.startswith("NO-GO"):
        raise RuntimeError("Confirmatory execution is not allowed: H1 power is below 80% in a must-pass scenario")
    return decision


def stage_gate(run_id):
    print("SIMULATION GATE PASSED: " + confirmatory_gate(run_id) + ". Freeze and confirmatory work still need the author's separate approval.")


if __name__ == "__main__":
    stages = {"smoke": stage_smoke, "develop": stage_develop, "lock": stage_lock, "verify": stage_verify, "size": stage_size, "gate": stage_gate}
    if len(sys.argv) != 3 or sys.argv[1] not in stages:
        sys.exit(__doc__)
    stages[sys.argv[1]](sys.argv[2])
