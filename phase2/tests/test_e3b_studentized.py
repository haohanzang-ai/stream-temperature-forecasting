"""Tests for the approved v2.2 changes: studentized bounds, final claims, year effects, both mandatory checks, approval guards
and the confirmatory gate. Made-up numbers only; no formal seed and no reserved verification scenario is run.
Run: python -B tests/test_e3b_studentized.py      (prints a pass/fail count and exits 1 on any failure)"""
import importlib.util
import json
import sys
import tempfile
import traceback
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import e3b_stats as s  # noqa: E402
import e3b_studentized as m  # noqa: E402

_spec = importlib.util.spec_from_file_location("simulate_v22", ROOT / "experiments/E3b_minimum_history/simulation/simulate.py")
sim = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sim)
LEV = (5.0, 4.0, 3.0, 2.5, 1.0)
CAL = {"theta": [0.6, 0.09, 0.02, 0.01, 0.005, 0.002, 0.001, 0.001], "tau": [0.3, 0.07] + [0.02] * 6, "corr_between_k": 0.5,
       "persistence_between_folds": 0.5, "error_autocorrelation": 0.3, "error_corr_with_F": [0.5] + [0.97] * 7,
       "error_corr_between_gauges": 0.1, "rmse_F_median": 0.5, "rmse_F_log_sd": 0.5}       # invented, not Stage 0
BALANCED = np.full((9, 3), 5)


def case(seed=1,K=8,n=81,B=999):
    r=np.random.default_rng(seed); reg,cls=sim.design(n); w=s.equal_cell_weights(reg,cls); st=s.collapse_singletons(reg,cls)
    d=.02+.03*(r.gamma(.5,1,(n,K))-.5); D=d+.004*r.standard_normal((B,1,K))+.01*r.standard_normal((B,n,K)); return d,D,np.ones((B,n),bool),w,cls,st
def run(d,D,ok,w,cls,st,seed=7): return m.studentized_bounds(d,D,ok,w,cls,st,37,np.random.default_rng(seed),LEV)
def finite(b): return all(np.isfinite(x).all() for lu in b for x in lu)
def test_all_constant():
    d,D,ok,w,cls,st=case(); d[:]=.02; D[:]=.02; b,stat,_=run(d,D,ok,w,cls,st)
    assert finite(b) and (stat=="deterministic").all() and all(np.allclose(l,.02) and np.allclose(u,.02) for l,u in b)
    assert not any((u<s.MARGIN-1e-12).any() or (l>s.MARGIN+1e-12).any() for l,u in b)
def test_some_endpoints_constant_leave_others_unchanged():
    d,D,ok,w,cls,st=case(); keep=[0,1,3,4,6,7]; d2,D2=d.copy(),D.copy(); d2[:,[2,5]]=.01; D2[:,:,[2,5]]=.01; b,stat,_=run(d2,D2,ok,w,cls,st)
    assert finite(b) and list(np.flatnonzero(stat=="deterministic"))==[2,5]
    sub,_,_=run(d[:,keep],D[:,:,keep],ok,w,cls,st)
    A=np.array([[run(d2,D2,ok,w,cls,st,q)[0][0][1][keep]-d2.T[keep]@w,run(d[:,keep],D[:,:,keep],ok,w,cls,st,100+q)[0][0][1]-d.T[keep]@w] for q in range(30)]).mean(0); assert np.allclose(A[0],A[1],rtol=.02)
def test_near_zero_variance_does_not_disturb_others():
    d,D,ok,w,cls,st=case(); base=np.array([run(d,D,ok,w,cls,st,q)[0][0][1] for q in range(20)]).mean(0)
    for size in (1e-6,1e-8,1e-9,1e-12,1e-15):
        d2,D2=d.copy(),D.copy(); r=np.random.default_rng(3); d2[:,2]=.01+size*r.standard_normal(81); D2[:,:,2]=d2[:,2]+size*r.standard_normal((999,81)); b=[run(d2,D2,ok,w,cls,st,q) for q in range(20)]
        assert all(finite(x[0]) for x in b); u=np.array([x[0][0][1] for x in b]).mean(0); assert np.allclose(np.delete(u,2),np.delete(base,2),rtol=.03) and abs(u[2]-.01)<20*size+1e-12
def test_one_constant_class():
    d,D,ok,w,cls,st=case(); d[cls==1]=.02; D[:,cls==1]=.02; assert finite(run(d,D,ok,w,cls,st)[0])
def test_no_day_noise():
    d,D,ok,w,cls,st=case(); D=np.repeat(d[None],999,0); b,stat,_=run(d,D,ok,w,cls,st); assert finite(b) and (stat=="ok").all()
def test_missing_value_content_is_ignored():
    d,D,ok,w,cls,st=case(); ok=ok.copy(); ok[np.random.default_rng(5).random(999)<.13,4]=False
    a=D.copy(); a[~ok]=0; b=D.copy(); b[~ok]=99.; c=D.copy(); c[~ok]=np.nan
    x=[run(d,q,ok,w,cls,st)[0] for q in (a,b,c)]; assert all(np.array_equal(x[0][i][e],y[i][e]) for y in x[1:] for i in range(5) for e in (0,1)); S=[m.day_covariance(q,ok,w) for q in (a,b,c)]; assert np.array_equal(S[0],S[1]) and np.array_equal(S[0],S[2]) and np.isfinite(S[0]).all()
def test_masked_covariance_matches_full_formula():
    d,D,ok,w,cls,st=case(); full=m.day_covariance(D,ok,w); ok2=ok.copy(); ok2[0,0]=False; assert np.allclose(m.day_covariance(D,ok2,w),full,rtol=.03,atol=1e-8)
def test_hopeless_gauge_is_refused():
    d,D,ok,w,cls,st=case(); ok=ok.copy(); ok[20:,3]=False
    try: run(d,D,ok,w,cls,st)
    except ValueError as e: assert "not estimable" in str(e); return
    raise AssertionError("accepted")
def test_bad_input_is_refused():
    d,D,ok,w,cls,st=case(); d[0,0]=np.nan
    try: run(d,D,ok,w,cls,st)
    except ValueError: return
    raise AssertionError("accepted")
def test_reviewer_overlap_counterexample():
    D=np.zeros((60,2,1)); ok=np.zeros((60,2),bool); ok[:40]=True; D[:40]=1; ok[40:50,0]=True; D[40:50,0]=10; ok[50:,1]=True; D[50:,1]=10
    for miss in (0.,99.,np.nan):
        E=D.copy(); E[~ok]=miss; assert abs(m.day_covariance(E,ok,np.array([.5,.5])).item())<1e-12
def test_masked_covariance_matches_pandas_pairwise():
    import pandas as pd
    r=np.random.default_rng(8); D=r.standard_normal((200,5,2))+3*r.standard_normal((200,1,2)); ok=r.random((200,5))>.3; w=np.array([.1,.2,.3,.25,.15]); E=D.copy(); E[~ok]=np.nan; C=pd.DataFrame(E.reshape(200,10)).cov().to_numpy()
    want=sum(w[g]*w[j]*C[2*g:2*g+2,2*j:2*j+2] for g in range(5) for j in range(5) if g!=j); v,V=np.linalg.eigh((want+want.T)/2); want=(V*v.clip(0))@V.T; assert np.allclose(m.day_covariance(E,ok,w),want,atol=1e-12)
def full(d,D,ok,w,cls,st,structural=None):
    """The whole decision, as the study code makes it: planned bounds, studentized bounds, final claims."""
    df=len(cls)-len(np.unique(st)); v=s.stratified_weights(np.random.default_rng(2),st,len(D)); pl=s.simultaneous_bounds(w@d,s.mean_replicates(np.where(ok[:,:,None],D,0.),ok,v,w),df)[:2]; b,stat,_=run(d,D,ok,w,cls,st)
    return [m.agreed_claims(pl,x,stat,s.MARGIN,structural) for x in b]
def test_no_claim_from_constant_losses():
    for value in (.019,.021,.02):
        d,D,ok,w,cls,st=case(); d[:]=value; D[:]=value
        for suff,worse,claimable in full(d,D,ok,w,cls,st): assert not suff.any() and not worse.any() and not claimable.any() and s.minimum_claimed(suff,worse)==-1
def test_constant_lag_blocks_only_its_own_claim():
    d,D,ok,w,cls,st=case(); r=np.random.default_rng(4); d=.005+.004*r.standard_normal(d.shape); d[:,0]+=.3; D=d+.0005*r.standard_normal((999,1,8)); d[:,2]=.01; D[:,:,2]=.01
    suff,worse,claimable=full(d,D,ok,w,cls,st)[0]; assert worse[0] and not suff[2] and not claimable[2] and suff[[1,3,4,5,6,7]].all()
def test_structural_constant_may_be_claimed_only_when_marked():
    d,D,ok,w,cls,st=case(); d[:,7]=0; D[:,:,7]=0; mark=np.arange(8)==7; assert not full(d,D,ok,w,cls,st)[0][0][7] and full(d,D,ok,w,cls,st,mark)[0][0][7]
def test_layout_from_cells_matches_balanced_design():
    a, b = sim.layout({"cells": BALANCED.tolist(), "n": 135}), sim.design(135)
    assert all(np.array_equal(x, y) for x, y in zip(a, b))
def test_class_effects_keep_t2_exact_with_unequal_and_empty_cells():
    cells = BALANCED.copy(); cells[0, 0], cells[3, 2], cells[5, 1] = 0, 1, 2
    reg, cls = sim.layout({"cells": cells.tolist(), "n": int(cells.sum())}); w = s.equal_cell_weights(reg, cls); th = np.array([.6] + [.02] * 7); r = np.random.default_rng(1)
    sc = dict(sim.by_class([.04, .01, .01], [.06, .01, .01]), shape="normal"); x = np.mean([w @ sim.gauge_effects(r.standard_normal((len(reg), 8)), th, np.full(8, .03), sc, cls, w) for _ in range(4000)], 0)
    assert np.abs(x[1:]).max() < 5e-4
def test_shapes_have_the_named_mean_and_sd():
    n = 135; reg, cls = sim.design(n); w = s.equal_cell_weights(reg, cls); th = np.array([.6] + [.02] * 7); r = np.random.default_rng(2)
    for kind in ("normal", "gamma", "twogroup", "rare10", "lognormal0.5"):
        x = np.concatenate([sim.gauge_effects(r.standard_normal((n, 8)), th, np.full(8, .03), {"shape": kind}, cls, w)[:, 1:] for _ in range(1500)]); assert abs(x.mean()) < 3e-4 and abs(x.std() - .03) < 1e-3, kind
        assert kind not in ("gamma", "twogroup") or (x + .02).min() > -1e-12
def test_year_truth_reviewer_example():
    pop = (np.full((1, 3), 1 / 3), np.full((1, 8), .52), np.ones(1)); u = np.repeat([[-.01], [0.], [.01]], 8, 1)
    assert abs(float(sim.year_drift(u, 0, pop)[1]) + .02 - .0200640986) < 1e-9
def test_year_blocks_follow_their_first_day():
    y = sim.year_of(np.arange(0, 1096, 30)); assert y[12] == 0 and y[13] == 1 and y[24] == 1 and y[25] == 2 and y[-1] == 2 and len(y) == 37
def test_year_offset_puts_t2_at_the_margin():
    sc = dict(next(x for x in sim.scenarios(CAL, np.full((9, 3), 4))["develop"] if x.get("year"))); u, delta = sim.draw_years(np.random.default_rng(3), sc)
    assert np.abs(u.mean(0)).max() < 1e-12 and np.abs(sim.year_drift(u, delta, sim.population(sc, sim.POOL_SEED, 120))[1:]).max() < 1e-9; sim._POOL.clear()
def test_scenarios_are_complete_and_reserved_ones_are_separate():
    x = sim.scenarios(CAL, BALANCED); assert [len(x[k]) for k in ("develop", "size", "verify")] == [25, 10, 8]
    assert len({q["index"] for k in ("develop", "size", "verify") for q in x[k]}) == 43 and all(q["n"] == 135 for k in x for q in x[k])
    for k in x:
        for q in x[k]:
            assert not (q["shape"] in ("gamma", "twogroup") and np.min(np.asarray(q.get("cm", [q["theta"]]))[:, 1:]) <= 0), q["name"]
            assert "cm" not in q or np.allclose(np.mean(q["cm"], 0), q["theta"]), q["name"]
    done = [json.dumps({a: b for a, b in q.items() if a not in ("name", "kind", "index")}, sort_keys=True) for q in x["develop"] + x["size"]]
    assert all(json.dumps({a: b for a, b in q.items() if a not in ("name", "kind", "index")}, sort_keys=True) not in done for q in x["verify"] if "V1" not in q["name"])
def frame(miss, false, n, variants=None):
    return pd.DataFrame([{"scenario": f"s{j}", "variant": v, "n_sim": n, "worst_miss": a, "false_these": b} for v in (variants or sim.VARIANTS) for j, (a, b) in enumerate(zip(miss[v] if isinstance(miss, dict) else miss, false[v] if isinstance(false, dict) else false))])
def test_both_checks_are_mandatory_at_the_exact_limits():
    one = ["agreement, 5%"]; g = lambda a, b, n: frame([a, 0], [0, b], n, one)
    assert sim.passes(g(120, 120, 2000), 120, 2000) and not sim.passes(g(121, 0, 2000), 120, 2000) and not sim.passes(g(0, 121, 2000), 120, 2000)
    k = s.verification_max_count(8000); assert k == 444 and sim.passes(g(444, 444, 8000), k, 8000) and not sim.passes(g(445, 0, 8000), k, 8000) and not sim.passes(g(0, 445, 8000), k, 8000)
def test_ladder_takes_the_first_level_that_passes():
    order = list(sim.VARIANTS); assert order[:5] == ["agreement, 5%", "agreement, 4%", "agreement, 3%", "agreement, 2.5%", "agreement, 1%"]
    miss = {v: [100, 100] for v in order}; false = {v: [100, 100] for v in order}; false["agreement, 5%"] = [100, 121]; miss["agreement, 4%"] = [121, 100]
    assert sim.choose(sim.screening(frame(miss, false, 2000))) == "agreement, 3%"
    bad = {v: [200, 0] for v in order}; bad["planned bounds alone (diagnostic)"] = [0, 0]; assert sim.choose(sim.screening(frame(bad, false, 2000))) is None
def test_power_rule_needs_both_must_pass_scenarios():
    assert sim.decide_power(.80, .80) == "GO, H1 primary"
    assert sim.decide_power(.80, .799) == "NO-GO" and sim.decide_power(.799, .99) == "NO-GO" and sim.decide_power(.5, .5) == "NO-GO"
def test_one_sided_misses_cover_l0_to_l7():
    sc = dict(next(x for x in sim.scenarios(CAL, np.full((9, 3), 4))["develop"] if x["name"] == "Gamma")); real = m.studentized_bounds
    def shifted(*a, **k):
        b, st, q = real(*a, **k); return [(lo - 9, up - 9) for lo, up in b], st, q
    names, old = list(sim.VARIANTS), s.simultaneous_bounds; sim.st.studentized_bounds = shifted; sim.s.simultaneous_bounds = lambda *a: tuple(x - 9 for x in old(*a)[:2]) + (0,)
    try: res, miss, _ = sim.one_study((990070, 1), sc, names)
    finally: sim.st.studentized_bounds, sim.s.simultaneous_bounds = real, old
    assert miss.shape == (7, 2, 8) and miss[:, 0].all() and not miss[:, 1].any()
APPROVAL = "Haohan Zang, approved 2026-12-29 (test fixture) for run t"
STAGES = ("develop", "lock", "verify", "size")
ds = sim.ds


def roster(cells, start=0):
    """Invented completeness.csv rows: n gauges per region x class, each in its own HUC8, all in the primary population."""
    rows, h = [], start
    for (r, q), n in zip(ds.CELLS, np.asarray(cells).ravel()):
        for i in range(int(n)):
            h += 1
            rows.append({"staid": f"{h:08d}", "huc8": f"{h:08d}", "AGGECOREGION": r, "class_0.10": q, "DRAIN_SQKM": float(10 + h % 7 * 100),
                         "population": "primary (>=80%)"})
    return pd.DataFrame(rows)


def with_files(design=None, comp=None, refit=True, run="feas_t"):
    """A throwaway project: calibration, a feasibility run made by design_size.analyse, a refit result, and design.json."""
    d = Path(tempfile.mkdtemp())
    sim.DESIGN, sim.HERE, sim.CALIBRATION = d / "design.json", d, d / "calibration.json"
    sim.FEASIBILITY, sim.STAGE0 = d / "feasibility_runs", d / "stage0_runs"
    sim.CALIBRATION.write_text(json.dumps(CAL))
    f = sim.FEASIBILITY / run; f.mkdir(parents=True)
    (comp if comp is not None else roster(BALANCED)).to_csv(f / "completeness.csv", index=False)
    _, payload = ds.analyse(pd.read_csv(f / "completeness.csv", dtype={"huc8": str, "staid": str}))
    payload["completeness_sha256"] = sim.sha(f / "completeness.csv")
    (f / "cells_by_rules.json").write_text(json.dumps(payload))
    (sim.STAGE0 / "refit_t").mkdir(parents=True); (sim.STAGE0 / "refit_t" / "refit_result.json").write_text(json.dumps({"rule_met": refit}))
    if design is not None: sim.DESIGN.write_text(json.dumps(design))
    return d


def good(cells=BALANCED, per_cell=5, **kw):
    return dict({"cells": np.asarray(cells).tolist(), "feasibility_run": "feas_t", "population": "primary", "per_cell": per_cell,
                 "refit_check_run": "refit_t", "run_id": "t", "approved_stages": {k: APPROVAL for k in STAGES}}, **kw)


def refused(f, *a, text=""):
    try: f(*a)
    except RuntimeError as e: assert text in str(e), str(e); return True
    return False


def test_formal_stages_need_written_approval():
    with_files(); assert refused(sim.read_design, "develop", "t", text="design.json") and sim.read_design("smoke")[0].sum() == 135
    ok = good(approved_stages={"develop": APPROVAL}); with_files(ok); assert sim.read_design("develop", "t")[0].sum() == 135 and refused(sim.read_design, "verify", "t", text="not approved")
    e = np.full((9, 3), 5); e[2, 1] = 0; with_files(good(e)); assert refused(sim.read_design, "develop", "t", text="empty cells")
    x = json.loads((ROOT / "experiments/E3b_minimum_history/simulation/design.example.json").read_text(encoding="utf-8")); with_files(x)
    assert all(refused(sim.read_design, k, x["run_id"], text="not approved") for k in STAGES)


def test_I01_malformed_designs_and_approvals_are_refused():
    seven = np.full((9, 3), 7); with_files(good(seven)); assert refused(sim.read_design, "develop", "t", text="whole numbers from 0 to 6")
    six = np.full((9, 3), 6); with_files(good(six)); assert refused(sim.read_design, "develop", "t", text="approved range")         # 162 gauges
    frac = np.full((9, 3), 4.9).tolist(); with_files(good(frac)); assert refused(sim.read_design, "develop", "t", text="whole numbers")
    with_files(good(np.full((9, 3), True).tolist())); assert refused(sim.read_design, "develop", "t", text="whole numbers")
    for bad in (False, None, True, "", "yes", "TODO: author approval 2026-12-27", "Approved by the author, date to follow"):
        with_files(good(approved_stages={"develop": bad})); assert refused(sim.read_design, "develop", "t", text="not approved"), bad
    with_files(good(np.full((9, 3), 3))); assert refused(sim.read_design, "develop", "t", text="108")


def test_I01_valid_108_and_135_designs_pass():
    with_files(good()); assert sim.read_design("develop", "t")[0].sum() == 135
    with_files(good(np.full((9, 3), 4), per_cell=4), comp=roster(np.full((9, 3), 4))); assert sim.read_design("develop", "t")[0].sum() == 108


def test_I01_design_is_bound_to_feasibility_and_refit():
    with_files(good(per_cell=4)); assert refused(sim.read_design, "develop", "t", text="differ from the allocation")       # 135 written, 4-per-cell chosen
    x = good(); x.pop("feasibility_run"); with_files(x); assert refused(sim.read_design, "develop", "t", text="feasibility_run")
    with_files(good(), refit=False); assert refused(sim.read_design, "develop", "t", text="NOT MET")
    x = good(); x.pop("refit_check_run"); with_files(x); assert refused(sim.read_design, "develop", "t", text="refit_check_run")
    d = with_files(good()); (sim.FEASIBILITY / "feas_t" / "completeness.csv").write_text("changed")
    assert refused(sim.read_design, "develop", "t", text="completeness.csv")


def test_option_A_fills_a_class_shortfall_up_to_six():
    c = np.full((9, 3), 5); c[ds.REGIONS.index("WestXeric"), 1] = 2; c[ds.REGIONS.index("NorthEast"), 1] = 7   # intermediate short in one cell, spare in another
    rows = [(r["staid"], r["huc8"], r["AGGECOREGION"], r["class_0.10"], r["DRAIN_SQKM"], True) for _, r in roster(c).iterrows()]
    count, _ = ds.rule_based(rows, 5)
    assert count[("NorthEast", "intermediate")] == 6 and count[("WestXeric", "intermediate")] == 2 and sum(v for (r, q), v in count.items() if q == "intermediate") == 43


def test_wide_class_scenarios_target_the_least_precise_class():
    c = np.full((9, 3), 6); c[0, 2] = 1                                     # one single-gauge regulated cell
    assert sim.least_precise_class(c) == 2 and sim.least_precise_class(np.full((9, 3), 5)) == 0
    dev = {q["name"]: q for q in sim.scenarios(CAL, c)["develop"]}
    q = dev["One class SD 0.06, others 0.01"]; assert q["wide_class"] == 2 and q["cs"][2][3] == 0.06 and q["cs"][0][3] == 0.01


def eight_regions():
    c = np.full((9, 3), 5); c[ds.REGIONS.index("WestXeric")] = 0
    return c


def test_I03_missing_ecoregion_keeps_nine_rows_and_names_its_cells():
    L, payload = ds.analyse(roster(eight_regions()))
    x = payload["cells"]["primary_5_per_cell"]
    assert len(x) == 9 and payload["rows"] == ds.REGIONS and x[ds.REGIONS.index("WestXeric")] == [0, 0, 0]
    assert payload["totals"]["primary_5_per_cell"] == 120
    assert payload["empty_cells"]["primary_5_per_cell"] == ["WestXeric/minimal", "WestXeric/intermediate", "WestXeric/regulated"]
    text = "\n".join(L); assert "Empty cells: none" not in text and "WestXeric/regulated" in text and "Total 120" in text


def test_I03_missing_cells_need_named_acceptance():
    c = eight_regions(); comp = roster(c)
    with_files(good(c), comp=comp); assert refused(sim.read_design, "develop", "t", text="empty cells")
    with_files(good(c, empty_cells_accepted_by_author="Haohan Zang, 2026-12-27: accept WestXeric/minimal only"), comp=comp)
    assert refused(sim.read_design, "develop", "t", text="must name each")
    with_files(good(c, empty_cells_accepted_by_author=True), comp=comp); assert refused(sim.read_design, "develop", "t", text="not approved")
    ok = "Haohan Zang, 2026-12-27: accept WestXeric/minimal, WestXeric/intermediate, WestXeric/regulated"
    with_files(good(c, empty_cells_accepted_by_author=ok), comp=comp); assert sim.read_design("develop", "t")[0].sum() == 120


def test_I03_unexpected_region_labels_stop():
    c = roster(BALANCED); c.loc[0, "AGGECOREGION"] = "Atlantis"
    try: ds.analyse(c); assert False
    except ValueError as e: assert "Atlantis" in str(e)


def test_I03_rejected_gauge_leaves_its_huc8_open():
    rows = [("a", "H1", "NorthEast", "minimal", 1.0, False), ("b", "H1", "NorthEast", "minimal", 2.0, True)]
    count, sites = ds.rule_based(rows, 1)
    assert count[("NorthEast", "minimal")] == 1 and sites[("NorthEast", "minimal")] == ["b"] and sum(count.values()) == 1


def table_of(names, v, n, **counts):
    rows = [dict({c: 0 for c in sim.COUNT_COLS}, scenario=x, variant=v, n_sim=n) for x in names]
    for x in rows:
        for k, val in counts.get(x["scenario"], {}).items(): x[k] = val
    return pd.DataFrame(rows)


def test_I02_invalid_evidence_fails_closed():
    one = ["agreement, 5%"]
    assert refused(sim.passes, pd.DataFrame(), 444, 8000, text="empty")
    assert refused(sim.passes, table_of(["s0"], one[0], 1), 444, 8000, text="exactly 8000")
    assert refused(sim.passes, pd.concat([table_of(["s0"], one[0], 8000)] * 2), 444, 8000, text="duplicate")
    assert refused(sim.passes, table_of(["s0", "s1"], one[0], 8000), 444, 8000, one, ["s0", "s1", "s2"], text="expected scenarios")
    assert refused(sim.passes, table_of(["s0"], one[0], 8000, s0={"false_these": 8001}), 444, 8000, text="whole counts")
    assert refused(sim.passes, table_of(["s0"], one[0], 8000, s0={"worst_miss": 1.5}), 444, 8000, text="whole counts")
    x = table_of(["s0"], one[0], 8000); x.loc[0, "false_these"] = np.nan; assert refused(sim.passes, x, 444, 8000, text="whole counts")
    two = pd.concat([table_of(["s0", "s1"], one[0], 8000), table_of(["s0"], "agreement, 4%", 8000)])
    assert refused(sim.passes, two, 444, 8000, text="incomplete")
    assert sim.passes(table_of(["s0", "s1"], one[0], 8000), 444, 8000, one, ["s0", "s1"])


def evidence_run(verify_fail=0, p_design=7200, p_cap=6800):
    """A complete, consistent locked run made with the current code: develop, lock, verify and size evidence written as the stages write it."""
    d = with_files(good()); v = "agreement, 4%"; run = d / "runs" / "t"
    cells, binding = sim.read_design("develop", "t"); code = sim.code_hash(cells, binding)
    names = {k: [q["name"] for q in sim.scenarios(CAL, cells)[k]] for k in ("develop", "verify", "size")}
    def stage(k, variants, r):
        out = run / k; out.mkdir(parents=True, exist_ok=True)
        (out / "config.json").write_text(json.dumps({"stage": k, "code": code, "variants": variants, "n_studies": sim.N_STUDIES[k], "seed": sim.SEEDS[k],
                                                    "scenarios": [{"name": x} for x in names[k]]}))
        r.to_csv(out / "results.csv", index=False); (out / "one_sided_misses.csv").write_text("x\n")
        return out
    dev = stage("develop", list(sim.VARIANTS), pd.concat([table_of(names["develop"], x, 2000) for x in sim.VARIANTS]))
    (run / sim.LOCK_NAME).write_text(json.dumps({"chosen_variant": v, "develop_code": code, "develop_evidence": sim.evidence(dev)}))
    nv = sim.N_STUDIES["verify"]; xmax = s.verification_max_count(nv)
    out = stage("verify", [v], table_of(names["verify"], v, nv, **{names["verify"][0]: {"false_these": xmax + verify_fail}}))
    sim.write_record(out, "verify_result.json", {"passed": verify_fail == 0, "variant": v, "limit": xmax, "n": nv, "code": code})
    ns = sim.N_STUDIES["size"]; sc = {sim.POWER_DESIGN: {"h1_correct": p_design * ns // 8000}, sim.POWER_CAP: {"h1_correct": p_cap * ns // 8000}}
    out = stage("size", [v], table_of(names["size"], v, ns, **sc))
    p = sim.power_probabilities(pd.read_csv(out / "results.csv"))
    sim.write_record(out, "power_result.json", {"p_design": p[sim.POWER_DESIGN], "p_cap": p[sim.POWER_CAP], "K_cap": sim.K_CAP,
                                                "decision": sim.decide_power(p[sim.POWER_DESIGN], p[sim.POWER_CAP]), "variant": v, "code": code})
    return run, v


def edit(f, **kw):
    x = json.loads(f.read_text()); x.update(kw); f.write_text(json.dumps(x))


def test_failed_verification_prohibits_confirmatory_work():
    run, v = evidence_run(); assert sim.confirmatory_gate("t") == "GO, H1 primary"
    run, v = evidence_run(p_cap=6000); assert refused(sim.confirmatory_gate, "t", text="below 80%")          # P2 below 80% alone
    run, v = evidence_run(verify_fail=1); assert refused(sim.confirmatory_gate, "t", text="PROHIBITED") and refused(sim.stage_size, "t", text="PROHIBITED")
    run, v = evidence_run(p_design=6000); assert refused(sim.confirmatory_gate, "t", text="below 80%")
    run, v = evidence_run(); (run / "verify" / "verify_result.json").unlink(); assert refused(sim.confirmatory_gate, "t", text="no result")
    run, v = evidence_run(); (run / sim.LOCK_NAME).unlink(); assert refused(sim.confirmatory_gate, "t", text="No selection lock")


def test_I02_contradictory_or_stale_records_fail_closed():
    run, v = evidence_run(p_design=0); f = run / "size" / "power_result.json"
    rec = json.loads(f.read_text()); rec["decision"] = "GO, H1 primary"; f.write_text(json.dumps(rec))
    assert refused(sim.confirmatory_gate, "t", text="disagrees")                                  # the reviewer's GO-with-zero-power case
    run, v = evidence_run(); edit(run / "size" / "power_result.json", p_design=0.99); assert refused(sim.confirmatory_gate, "t", text="disagrees")
    run, v = evidence_run(verify_fail=1); edit(run / "verify" / "verify_result.json", passed=True)
    assert refused(sim.confirmatory_gate, "t", text="disagrees")                                  # a PASS record over failing evidence
    run, v = evidence_run(); r = pd.read_csv(run / "size" / "results.csv"); r.iloc[:-1].to_csv(run / "size" / "results.csv", index=False)
    assert refused(sim.confirmatory_gate, "t", text="evidence")                                   # results changed after the record
    run, v = evidence_run(); old = sim.PLAN; tmp = Path(tempfile.mkdtemp()) / "PLAN.md"; tmp.write_text(old.read_text(encoding="utf-8") + "\nedit\n")
    sim.PLAN = tmp
    try: assert refused(sim.confirmatory_gate, "t", text="changed after the lock")               # governing plan edited after the lock
    finally: sim.PLAN = old
    run, v = evidence_run(); edit(run / "verify" / "config.json", n_studies=1); assert refused(sim.confirmatory_gate, "t")
    run, v = evidence_run(); old = sim.K_CAP; sim.K_CAP = 2
    try: assert refused(sim.confirmatory_gate, "t", text="changed after the lock")                          # a change of K after the lock
    finally: sim.K_CAP = old


def test_run_binding_of_approvals():
    x = good(); x["run_id"] = "other_run"; with_files(x); assert refused(sim.read_design, "develop", "other_run", text="does not name run other_run")
    x = good(); x.pop("run_id"); with_files(x); assert refused(sim.read_design, "develop", "t", text="run_id")
    with_files(good()); assert refused(sim.read_design, "develop", "elsewhere", text="not elsewhere")
    assert refused(sim.read_design, "develop", text="needs the run id")
    # prefix and substring collisions: an approval naming new_cycle_extra or xnew_cycle does not cover new_cycle
    for other in ("new_cycle_extra", "xnew_cycle", "new_cycle.2", "new_cycle-b"):
        x = good(run_id="new_cycle", approved_stages={k: f"Haohan Zang, 2026-12-29, approved for run {other}" for k in STAGES}); with_files(x)
        assert refused(sim.read_design, "develop", "new_cycle", text="does not name run new_cycle"), other
    x = good(run_id="new_cycle", approved_stages={k: "Haohan Zang, 2026-12-29, approved for run new_cycle." for k in STAGES}); with_files(x)
    assert sim.read_design("develop", "new_cycle")[0].sum() == 135


def test_imported_gate_refuses_evidence_copied_to_another_run():
    import shutil
    run, v = evidence_run(); shutil.copytree(run, run.parent / "different_run")
    assert refused(sim.confirmatory_gate, "different_run", text="cover run t, not different_run")
    assert refused(sim.stage_size, "different_run", text="cover run t, not different_run")
    assert sim.confirmatory_gate("t") == "GO, H1 primary"


def test_h3_shortest_certified_lag():
    assert sim.shortest_onehot(S(3, 5)) == [False] * 3 + [True] + [False] * 5
    assert sim.shortest_onehot(S(0, 2)) == [True] + [False] * 8
    assert sim.shortest_onehot(S()) == [False] * 8 + [True]
    assert "shortest_L3" in sim.RESULT_COLS and "shortest_none" in sim.RESULT_COLS and sim.RESULT_COLS[-1] == "outcome"


T = lambda *v: np.array(v, float)      # noqa: E731  truth L0..L7
def S(*k): x = np.zeros(8, bool); x[list(k)] = True; return x  # noqa: E302,E731


def test_h1_l3_sufficient_while_l1_l2_not():
    assert sim.bounded_outcomes(S(3), T(.6, .09, .03, .01, 0, 0, 0, 0)) == [True, False, False, True, False]


def test_h1_earlier_lag_sufficient_while_l3_not():
    assert sim.bounded_outcomes(S(1), T(.6, .01, .03, .03, 0, 0, 0, 0)) == [True, False, False, False, False]


def test_h1_all_eligible_lags_at_or_above_margin():
    assert sim.bounded_outcomes(S(2), T(.6, .03, .02, .025, 0, 0, 0, 0)) == [False, True, True, False, False]
    assert sim.bounded_outcomes(S(), T(.6, .03, .02, .025, 0, 0, 0, 0)) == [False] * 5


def test_h1_only_lags_beyond_the_cap_certified():
    assert sim.bounded_outcomes(S(4, 5), T(.6, .09, .03, .03, 0, 0, 0, 0)) == [False] * 5


def test_h1_l0_certified_is_excluded():
    assert sim.bounded_outcomes(S(0), T(.01, .09, .03, .03, 0, 0, 0, 0)) == [False] * 5


def test_h1_false_individual_certification_despite_correct_global_rejection():
    assert sim.bounded_outcomes(S(1, 2), T(.6, .01, .03, .03, 0, 0, 0, 0)) == [True, False, True, False, False]


def test_h1_deterministic_or_invalid_endpoints_give_no_certification():
    lo, hi = np.full(8, -0.01), np.full(8, 0.01)
    status = np.array(["ok"] * 8, object); status[3] = "deterministic"
    suff, _, _ = sim.st.agreed_claims((lo, hi), (lo, hi), status)
    assert not suff[3] and sim.bounded_outcomes(suff, T(.6, .09, .03, .01, 0, 0, 0, 0))[0] is False
    hi2 = np.full(8, 0.05); hi2[2] = np.nan; suff, _, _ = sim.st.agreed_claims((lo, hi2), (lo, hi), np.array(["ok"] * 8, object))   # only L2 could qualify, and it is invalid
    assert not suff[2] and sim.bounded_outcomes(suff, T(.6, .09, .01, .03, 0, 0, 0, 0))[:3] == [False, False, False]


def test_v23_scenarios_and_seeds():
    x = sim.scenarios(CAL, BALANCED)
    assert len(x["develop"]) == 25 and len(x["size"]) == 10 and len(x["verify"]) == 8
    assert [q["name"] for q in x["size"]][:2] == list(sim.MUST_PASS)
    assert sim.SEEDS == {"smoke": 52027, "develop": 112027, "size": 312027, "verify": 772028} and sim.K_CAP == 3
    v8 = x["verify"][7]; assert v8["theta"][4:] == [0.005, 0.004, 0.003, 0.002] and v8["gaps"] == 0 and v8["winter"] == 0 and v8["short"] == 0
    assert all(row[2] == 0.04 and row[3] == 0.02 for row in v8["cm"]) and v8["cs"][v8["wide_class"]][2:4] == [0.06, 0.06]


def test_v7_v8_scratch_validation():
    """Input validation and finite output on scratch seeds only; the formal reserved scenarios are not run or screened."""
    x = sim.scenarios(CAL, BALANCED)["verify"]
    for q in (x[6], x[7]):
        for i in range(2):
            sc = dict(q)
            if sc.get("year"):
                u, delta = sim.draw_years(sim.rng_for((990401, i), 5), sc); sc = {**sc, "u": u, "delta": delta}
            out = sim.generate(sim.rng_for((990401, i), 0), sc)
            assert all(np.all(np.isfinite(np.asarray(z, float))) for z in out[3])


if __name__ == "__main__":
    warnings.simplefilter("error", RuntimeWarning)
    tests = [(k, f) for k, f in sorted(globals().items()) if k.startswith("test_")]
    bad = 0
    for name, f in tests:
        try:
            f()
            print("PASS", name, flush=True)
        except Exception:
            bad += 1
            print("FAIL", name)
            traceback.print_exc()
    print(f"{len(tests) - bad} passed, {bad} failed, 0 skipped")
    sys.exit(bad > 0)
