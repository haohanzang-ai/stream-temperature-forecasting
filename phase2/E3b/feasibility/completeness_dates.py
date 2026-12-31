"""E3b completeness, forecast availability and recovery time from DATES AND FLAGS ONLY.

Usage (repository root): python -B experiments/E3b_minimum_history/feasibility/completeness_dates.py <run_id>

Definitions (all over calendar days of a period, leap days included, one record per date after choosing one series):
- raw completeness: an observation exists for the date (any approval status, or Approved only);
- matched coverage: the date has an Approved value and so do each of the 7 previous calendar days (common-support set);
- forecast availability for k days: each of the k previous calendar days has a value (any status); the target day
  itself need not be observed, because a forecast can be issued without it;
- scoreable availability for k days: forecast availability AND the target day observed (needed to score a forecast);
- recovery: days from the first reading after a gap until a forecast is possible again (equals k unless gaps recur).
Needs candidates.csv from feasibility_metadata.py in the same run folder. No temperature value is requested:
the API field "value" is left out of every query, and the download stops if it ever appears.
Downloaded dates are kept in data/raw/E3b_feasibility/dates so an interrupted run can continue.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import feasibility_metadata as fm  # noqa: E402

FIRST, LAST = "2014-08-15", "2025-09-30"
DAYS = pd.date_range(FIRST, LAST, freq="D")
PERIODS = {"train": ("2014-10-01", "2020-09-30"), "validation": ("2020-10-01", "2022-09-30"),
           "test": ("2022-10-01", "2025-09-30")}
HISTORY = [1, 2, 3, 4, 5, 6, 7, 14, 30]
SEASON = np.array(["DJF", "MAM", "JJA", "SON"])[(DAYS.month.to_numpy() % 12) // 3]
WATER_YEAR = DAYS.year.to_numpy() + (DAYS.month.to_numpy() >= 10)
MASK = {k: (DAYS >= a) & (DAYS <= b) for k, (a, b) in PERIODS.items()}


def get_dates(sites, store):
    key = hashlib.sha256(",".join(sites).encode()).hexdigest()[:16]
    path = store / f"{key}.csv"
    if path.exists():
        return pd.read_csv(path, dtype=str)
    params = {"parameter_code": "00010", "statistic_id": "00003", "datetime": f"{FIRST}/{LAST}"}
    try:
        d = fm.fetch("daily", params, fm.is_in("monitoring_location_id", sites))
    except RuntimeError as e:
        if "refused" not in str(e) or len(sites) == 1:
            raise                                   # a refused single-site query is an error, never an empty result
        d = pd.concat([get_dates([s], store) for s in sites], ignore_index=True)
    if len(d) and not set(d["monitoring_location_id"].dropna()) <= set(sites):
        raise RuntimeError("USGS returned sites that were not requested")
    d = d[fm.ALLOWED["daily"]].copy()
    d["qualifier"] = d["qualifier"].map(lambda q: ";".join(q) if isinstance(q, list) else q)
    d.to_csv(path, index=False)
    return pd.read_csv(path, dtype=str)


def previous(obs, k):
    """True on days whose k previous days were all observed."""
    c = np.concatenate([[0], np.cumsum(obs)])
    out = np.zeros(len(obs), bool)
    i = np.arange(k, len(obs))
    out[i] = c[i] - c[i - k] == k
    return out


def recovery(obs, k, window):
    """Days from the first reading after a gap until the first day that can be forecast, for gaps ending in window."""
    ready = np.flatnonzero(previous(obs, k))
    starts = np.flatnonzero(obs & ~np.concatenate([[True], obs[:-1]]) & window)
    pos = np.searchsorted(ready, starts, side="right")
    return [int(ready[p] - s) for p, s in zip(pos, starts) if p < len(ready)]


def summarise(site, d):
    d = d.assign(time_series_id=d["time_series_id"].fillna("(missing id)"))
    best = d.groupby("time_series_id")["time"].nunique().reset_index().sort_values(["time", "time_series_id"], ascending=[False, True])
    d = d[d["time_series_id"] == best.iloc[0]["time_series_id"]]
    day = pd.to_datetime(d["time"].astype(str).str[:10], errors="coerce")
    anyobs = np.asarray(DAYS.isin(day.dropna()))
    appr = np.asarray(DAYS.isin(day[fm.approved(d["approval_status"]).to_numpy()].dropna()))
    matched = appr & previous(appr, 7)
    m_any = anyobs & previous(anyobs, 7)
    r = {"id": site, "n_series": len(best)}
    for p, w in MASK.items():
        r[f"{p}_raw_approved"] = appr[w].mean()
        r[f"{p}_raw_any"] = anyobs[w].mean()
        r[f"{p}_matched"] = int(matched[w].sum())
        r[f"{p}_matched_cov"] = matched[w].mean()
        r[f"{p}_matched_cov_any_status"] = m_any[w].mean()
    two = MASK["test"] & (DAYS <= "2024-09-30")
    r["test_first_two_years_cov"] = matched[two].mean()
    wy = {y: int((matched & (WATER_YEAR == y)).sum()) for y in range(2015, 2026)}
    seas = {s: (int((matched & MASK["test"] & (SEASON == s)).sum()), int((matched & MASK["train"] & (SEASON == s)).sum()))
            for s in ("DJF", "MAM", "JJA", "SON")}
    r["seasons_ok"] = sum(t >= 45 and tr >= 90 for t, tr in seas.values())
    for s, (t, _) in seas.items():
        r[f"test_{s}"] = t
    r["minimum_ok"] = bool(
        r["train_matched"] >= 730 and sum(wy[y] >= 120 for y in range(2015, 2021)) >= 3
        and r["validation_matched"] >= 240 and min(wy[2021], wy[2022]) >= 90
        and r["test_matched"] >= 360 and sum(wy[y] >= 120 for y in (2023, 2024, 2025)) >= 2 and r["seasons_ok"] >= 3)
    w = MASK["test"]
    r["n_dates_returned"] = int(len(d))
    r["n_duplicate_dates"] = int(day.duplicated().sum())
    for k in HISTORY:
        r[f"avail_{k}"] = previous(anyobs, k)[w].mean()
        r[f"scoreable_{k}"] = (previous(anyobs, k) & anyobs)[w].mean()
        x = recovery(anyobs, k, w)
        r[f"recover_mean_{k}"] = np.mean(x) if x else np.nan
        r[f"recover_max_{k}"] = max(x) if x else np.nan
    r["test_gaps"] = len(recovery(anyobs, 1, w))
    return r


def allocate(c, col):
    """Most gauges the written rules could select: up to five per cell, 45 per class, one per HUC8.
    An upper limit: design_size.py applies the full selection order."""
    total = {}
    for cls in fm.CLASSES:
        n = c[c[col] == cls].groupby("AGGECOREGION")["huc8"].nunique()
        total[cls] = min(45, int(n.clip(upper=5).sum()))
    return total


def main(run_id):
    out = HERE / "runs" / run_id
    c = pd.read_csv(out / "candidates.csv", dtype={"staid": str, "huc8": str, "state_code": str}).set_index("monitoring_location_id")
    store = fm.ROOT / "data/raw/E3b_feasibility/dates"
    store.mkdir(parents=True, exist_ok=True)
    rows, groups = [], fm.batches(sorted(c.index), 10)
    for i, b in enumerate(groups, 1):
        print(f"Dates for batch {i} of {len(groups)}", flush=True)
        d = get_dates(b, store)
        for site, g in d.groupby("monitoring_location_id"):
            rows.append(summarise(site, g))
    r = pd.DataFrame(rows).set_index("id")
    r["population"] = np.where(~r["minimum_ok"], "fails minimums", np.where(
        r["test_matched_cov"] >= 0.80, "primary (>=80%)", np.where(r["test_matched_cov"] >= 0.60, "secondary (60-80%)", "below 60%")))
    c = c.join(r.drop(columns="n_series"))
    c.to_csv(out / "completeness.csv")
    have = c[c["population"].notna()]
    L = ["# E3b completeness from dates and flags only", "",
         f"Run {run_id}. {len(have)} of {len(c)} candidate gauges returned dates. **No temperature value was requested or stored.**", "",
         "- Raw completeness: observed days / calendar days.",
         "- Matched coverage: days with an Approved target and seven Approved previous days / calendar days.",
         "- Availability: days whose previous k days were all observed, any approval status / calendar days.", "",
         "## Test period, 2022-10-01 to 2025-09-30", "", "| Measure | 25% | Median | 75% |", "|---|---|---|---|"]
    for k, t in (("test_raw_any", "Raw completeness, any status"), ("test_raw_approved", "Raw completeness, Approved"),
                 ("test_matched_cov", "Matched coverage, Approved"), ("test_matched_cov_any_status", "Matched coverage, any status"),
                 ("test_first_two_years_cov", "Matched coverage, Approved, first two test years only")):
        q = have[k].quantile([.25, .5, .75])
        L.append(f"| {t} | " + " | ".join(f"{100 * x:.0f}%" for x in q) + " |")
    L += ["", "## Gauges by population", "", "| Population | Gauges | HUC8 units |", "|---|---|---|"]
    for p in ("primary (>=80%)", "secondary (60-80%)", "below 60%", "fails minimums"):
        g = have[have["population"] == p]
        L.append(f"| {p} | {len(g)} | {g['huc8'].nunique()} |")
    ok2 = have[have["minimum_ok"] & (have["test_first_two_years_cov"] >= 0.8)]
    oka = have[have["test_matched_cov_any_status"] >= 0.8]
    L += ["", f"- Meeting the minimums and 80% if the test ended 2024-09-30: {len(ok2)}",
          f"- Reaching 80% if Provisional days counted: {len(oka)}",
          f"- Fewer than 45 winter (DJF) test targets: {int((have['test_DJF'] < 45).sum())} of {len(have)}; "
          f"of these, in the primary population: {int(((have['test_DJF'] < 45) & (have['population'] == 'primary (>=80%)')).sum())}", ""]
    if "class_0.10" in c:
        for p, g in (("Primary (>=80%)", have[have["population"] == "primary (>=80%)"]),
                     ("Primary + secondary (>=60%)", have[have["population"].isin(["primary (>=80%)", "secondary (60-80%)"])]),
                     ("All meeting the minimums", have[have["minimum_ok"]])):
            n = g.groupby(["AGGECOREGION", "class_0.10"])["huc8"].nunique().unstack(fill_value=0).reindex(columns=fm.CLASSES, fill_value=0)
            t = n.reset_index()
            t.columns = ["Ecoregion"] + fm.CLASSES
            a = allocate(g, "class_0.10")
            L += [f"## {p}: distinct HUC8 units by region and class", ""] + fm.md(t)
            L += ["Selectable under the written rules (at most 45 per class, 5 per cell; see design_size_report.md for the real order): "
                  + "; ".join(f"{k} {v}" for k, v in a.items()) + f"; **total {sum(a.values())}**.",
                  "Selectable if regulated cutoff were 0.05: " + str(sum(allocate(g, 'class_0.05').values()))
                  + "; if 0.20: " + str(sum(allocate(g, 'class_0.20').values())) + ".", ""]
    else:
        L += ["Region and regulation counts need the GAGES-II zip.", ""]
    good = have[have["minimum_ok"]]
    L += ["## Information efficiency, test period", "",
          "Recovery: days from the first reading after a gap to the first day that can be forecast.", "",
          "| Days of history | Forecast availability, all candidates | Forecast availability, gauges meeting minimums | "
          "Scoreable, gauges meeting minimums | Mean recovery (days) | Worst recovery, median gauge |",
          "|---|---|---|---|---|---|"]
    for k in HISTORY:
        L.append(f"| {k} | {100 * have[f'avail_{k}'].mean():.1f}% | {100 * good[f'avail_{k}'].mean():.1f}% | "
                 f"{100 * good[f'scoreable_{k}'].mean():.1f}% | {good[f'recover_mean_{k}'].mean():.1f} | {good[f'recover_max_{k}'].median():.0f} |")
    L += ["", "Recovery equals k by construction unless gaps recur within k days; the informative quantity is the loss of "
          "forecast availability as k grows.", ""]
    L += ["", f"Gaps per gauge in three years (gauges meeting minimums): median {good['test_gaps'].median():.0f}, "
          f"90th percentile {good['test_gaps'].quantile(.9):.0f}.", ""]
    (out / "completeness_report.md").write_text("\n".join(L), encoding="utf-8")
    (out / "requests_dates.json").write_text(json.dumps({"requests": fm.LOG, "fields": fm.ALLOWED["daily"], "script_sha256":
        hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, indent=2), encoding="utf-8")
    print("COMPLETENESS CHECK COMPLETE")


if __name__ == "__main__":
    main(sys.argv[1])
