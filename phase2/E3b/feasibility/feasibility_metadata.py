"""E3b metadata-only feasibility check. Rules: ../STATION_SELECTION.md

Usage (from the repository root): python -B experiments/E3b_minimum_history/feasibility/feasibility_metadata.py <run_id>
Contacts only the USGS API v1 collections listed in ALLOWED and keeps only the fields listed there. This script
uses the two metadata collections; completeness_dates.py uses "daily" for dates and quality flags only.
No temperature value is requested, printed or saved. GAGES-II is read from a zip the author downloads by hand.
"""
import hashlib
import io
import json
import os
import re
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[3]
BASE = "https://api.waterdata.usgs.gov/ogcapi/v1/collections/"
ALLOWED = {
    "time-series-metadata": ["id", "monitoring_location_id", "parameter_code", "statistic_id", "begin", "end",
                             "computation_period_identifier", "primary"],
    "monitoring-locations": ["monitoring_location_number", "monitoring_location_name", "agency_code", "state_code",
                             "state_name", "site_type_code", "hydrologic_unit_code", "drainage_area"],
    # Dates and quality flags only. The temperature field ("value") is never requested, and fetch() stops if it appears.
    "daily": ["monitoring_location_id", "time_series_id", "time", "approval_status", "qualifier"],
}
PHASE1 = ["09380000", "14211720", "03431514", "05340500", "12438000", "06805500", "03451500", "09217000", "08279500"]
NOT_CONUS = {"02", "15", "60", "66", "69", "72", "78"}
START_LIMIT, END_LIMIT = "2016-10-01", "2025-09-30"
GAGES = ["DRAIN_SQKM", "CLASS", "AGGECOREGION", "RUNAVE7100", "MAJ_NDAMS_2009", "NDAMS_2009", "STOR_NOR_2009",
         "STOR_NID_2009", "RAW_DIS_NEAREST_DAM", "RAW_DIS_NEAREST_MAJ_DAM"]
NEEDED = ["DRAIN_SQKM", "AGGECOREGION", "RUNAVE7100", "MAJ_NDAMS_2009", "STOR_NOR_2009"]
CLASSES = ["minimal", "intermediate", "regulated"]
LOG = []


# ------------------------------------------------------------------ USGS API
session = requests.Session()
session.headers["User-Agent"] = "student-research-metadata-feasibility"
if os.environ.get("API_USGS_PAT"):
    session.headers["X-Api-Key"] = os.environ["API_USGS_PAT"]


def fetch(collection, params, cql=None):
    """All pages of a metadata query, reduced to the allowed fields."""
    if collection not in ALLOWED:
        raise RuntimeError(f"Blocked: {collection} is not an allowed metadata collection")
    keep = ALLOWED[collection]
    url = BASE + collection + "/items"
    query = {"f": "json", "limit": 45000 if collection == "daily" else 10000, "skipGeometry": "true",
             "properties": ",".join(k for k in keep if k != "id"), **params}
    out = []
    while url:
        if not url.startswith(BASE + collection + "/items"):
            raise RuntimeError(f"Blocked: unexpected address {url[:120]}")
        attempt, waited = 0, 0
        while True:
            if cql is None:
                r = session.get(url, params=query, timeout=180)
            else:
                r = session.post(url, params=query, data=json.dumps(cql), timeout=180,
                                 headers={"Content-Type": "application/query-cql-json"})
            if r.status_code == 200:
                break
            if r.status_code == 429:
                if waited >= 75:
                    raise RuntimeError("USGS request limit still active after 75 minutes. Run again later.")
                print("  USGS hourly request limit reached; waiting five minutes...", flush=True)
                time.sleep(300)
                waited += 5
                continue
            if r.status_code < 500:
                raise RuntimeError(f"USGS refused the request ({r.status_code}): {r.text[:300]}")
            attempt += 1
            if attempt == 5:
                raise RuntimeError(f"USGS server error {r.status_code} after five attempts")
            time.sleep(5 * attempt)
        page = r.json()
        rows = []
        for f in page.get("features", []):
            p = f.get("properties") or {}
            if "value" in p:
                raise RuntimeError("STOPPED: USGS returned temperature values that were not requested. Nothing was saved.")
            row = {k: p.get(k) for k in keep}
            row["id"] = f.get("id")
            rows.append(row)
        out += rows
        LOG.append({"time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "collection": collection,
                    "filter": params, "batch_query": cql is not None, "status": r.status_code, "rows": len(rows),
                    "sha256_of_kept_fields": hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()})
        print(f"  {collection}: {len(out):,} records", flush=True)
        url = next((x["href"] for x in page.get("links", []) if x.get("rel") == "next"), None) if rows else None
        query = {}                                   # the next link already holds the query
    return pd.DataFrame(out, columns=sorted(set(keep) | {"id"}))


def is_in(prop, values):
    return {"op": "in", "args": [{"property": prop}, list(values)]}


def batches(items, size=200):
    items = list(items)
    return [items[i:i + size] for i in range(0, len(items), size)]


def site_info(ids):
    """Site descriptions for USGS-prefixed ids. The CQL property for the site id is not documented for this
    collection, so try "id" first, then "monitoring_location_number" (bare numbers) and map back."""
    parts = []
    for b in batches(dict.fromkeys(ids)):
        try:
            d = fetch("monitoring-locations", {}, is_in("id", b))
        except RuntimeError as e:
            if "refused" not in str(e):
                raise
            d = pd.DataFrame()
        if len(d) == 0:
            nums = [x.replace("USGS-", "", 1) for x in b]
            d = fetch("monitoring-locations", {}, {"op": "and", "args": [is_in("monitoring_location_number", nums),
                                                                         is_in("agency_code", ["USGS"])]})
            d["id"] = "USGS-" + d["monitoring_location_number"].astype(str) if len(d) else d.get("id")
        parts.append(d)
    out = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=ALLOWED["monitoring-locations"] + ["id"])
    if len(out) == 0 and len(ids):
        raise RuntimeError("USGS returned no site descriptions; the site query format may have changed")
    return out


def approved(status):
    """True where approval status is Approved. Accepts a string, a list such as ['Approved'], or the text of a list."""
    def one(v):
        if isinstance(v, (list, tuple)):
            return any(str(x).strip().lower() == "approved" for x in v)
        return "approved" in str(v).lower() and "not approved" not in str(v).lower()
    return pd.Series([one(v) for v in status], index=getattr(status, "index", None), dtype=bool)


# ------------------------------------------------------------------ GAGES-II
def tables(data, name):
    """Yield (name, bytes) for text tables inside a zip, including zips inside it. Nothing is extracted to disk."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            low = info.filename.lower()
            if low.endswith(".zip") and info.file_size < 500_000_000:
                yield from tables(z.read(info), f"{name}/{info.filename}")
            elif low.endswith((".txt", ".csv")) and info.file_size < 200_000_000:
                yield f"{name}/{info.filename}", z.read(info)


def load_gages(folder):
    found, seen, sources, hashes = None, set(), {}, {}
    for path in sorted(folder.glob("*.zip")):
        raw = path.read_bytes()
        hashes[path.name] = hashlib.sha256(raw).hexdigest()
        for name, data in tables(raw, path.name):
            text = data.decode("latin-1")
            first = text.split("\n", 1)[0]
            sep = max([",", "\t", ";", "|"], key=first.count)      # GAGES-II delimiter is not assumed
            header = [h.strip().strip('"').upper() for h in first.split(sep)]
            if "STAID" not in header:
                continue
            seen |= {h for h in header if re.search("STOR|NDAMS|RUNAVE|DIS_NEAREST|ECOREG|DRAIN|CLASS", h)}
            cols = [c for c in GAGES if c in header]
            if not cols:
                continue
            t = pd.read_csv(io.StringIO(text), dtype=str, sep=sep)
            t.columns = [c.strip().upper() for c in t.columns]
            t = t[["STAID"] + cols].copy()
            t["STAID"] = t["STAID"].str.strip().str.zfill(8)
            t = t.drop_duplicates("STAID").set_index("STAID")
            for c in cols:
                sources.setdefault(c, []).append(name)
            found = t if found is None else found.combine_first(t)
    if found is not None:
        for c in GAGES:
            if c in found and c not in ("CLASS", "AGGECOREGION"):
                found[c] = pd.to_numeric(found[c], errors="coerce")
                found.loc[found[c] < 0, c] = float("nan")       # negative codes mean not available
        found = found.reindex(columns=GAGES)
    return found, sources, sorted(seen), hashes


def classify(row, high):
    s, r, m = row["STOR_NOR_2009"], row["RUNAVE7100"], row["MAJ_NDAMS_2009"]
    if pd.isna(s) or pd.isna(r) or pd.isna(m) or r <= 0:
        return "unknown"
    dor = s / r
    if dor < 0.02 and m == 0:
        return "minimal"
    if dor >= high and m >= 1:
        return "regulated"
    return "intermediate"


# ------------------------------------------------------------------ report
def md(df):
    out = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
    return out + ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)] + [""]


def main(run_id):
    out = Path(__file__).resolve().parent / "runs" / run_id
    out.mkdir(parents=True, exist_ok=True)
    funnel = []

    def step(rule, ids):
        funnel.append({"Rule": rule, "Sites left": len(ids)})
        print(f"{rule}: {len(ids):,} sites left", flush=True)

    print("Asking USGS for daily mean water temperature series (dates only)...")
    s = fetch("time-series-metadata", {"parameter_code": "00010", "statistic_id": "00003"})
    s = s[(s["parameter_code"] == "00010") & (s["statistic_id"] == "00003")]
    s = s[s["monitoring_location_id"].str.match(r"^USGS-\d{8,15}$", na=False)].copy()
    step("Has a daily mean water temperature series", s["monitoring_location_id"].unique())
    s = s[(s["primary"] == "Primary") & (s["computation_period_identifier"] == "Daily")].copy()
    step("Series is primary and daily", s["monitoring_location_id"].unique())
    s["begin_day"], s["end_day"] = s["begin"].str[:10], s["end"].str[:10]
    later = s[(s["begin_day"] <= "2018-10-01") & (s["end_day"] >= END_LIMIT)]["monitoring_location_id"].nunique()
    s = s[(s["begin_day"] <= START_LIMIT) & (s["end_day"] >= END_LIMIT)]
    step(f"Begins by {START_LIMIT} and ends on or after {END_LIMIT}", s["monitoring_location_id"].unique())
    c = s.sort_values(["monitoring_location_id", "begin_day", "id"]).groupby("monitoring_location_id").agg(
        begin_day=("begin_day", "first"), end_day=("end_day", "max"), n_series=("id", "size"))

    print("Asking USGS for site descriptions...")
    want = list(c.index) + [f"USGS-{x}" for x in PHASE1]
    sites = site_info(want)
    sites = sites.drop_duplicates("id").set_index("id")
    sites["huc8"] = sites["hydrologic_unit_code"].astype("string").str[:8]
    c = c.join(sites[["monitoring_location_name", "state_code", "state_name", "site_type_code", "huc8"]])
    c["staid"] = c.index.str.replace("USGS-", "", regex=False)
    c = c[c["site_type_code"] == "ST"]
    step("Site type is stream", c.index)
    c = c[c["state_code"].notna() & ~c["state_code"].isin(NOT_CONUS)]
    step("Contiguous United States", c.index)
    listed = set(re.findall(r"\b\d{8}\b", (ROOT / "phase1_reference/documentation/STATION_SELECTION_PREREGISTRATION.md")
                            .read_text(encoding="utf-8")))
    c = c[~c["staid"].isin(listed)]
    step(f"Not among the {len(listed)} gauges in the Phase I preregistration", c.index)
    used_huc = set(sites.reindex([f"USGS-{x}" for x in PHASE1])["huc8"].dropna())
    c = c[c["huc8"].notna() & ~c["huc8"].isin(used_huc)]
    step(f"Not in the {len(used_huc)} HUC8 units of the nine Phase I gauges", c.index)

    print("Asking USGS which of these sites have daily discharge...")
    q = [fetch("time-series-metadata", {}, {"op": "and", "args": [
        is_in("parameter_code", ["00060"]), is_in("statistic_id", ["00003"]), is_in("monitoring_location_id", b)]})
        for b in batches(c.index)]
    q = pd.concat(q) if q else pd.DataFrame(columns=["monitoring_location_id", "primary", "begin", "end"])
    q = q[(q["primary"] == "Primary") & (q["begin"].str[:10] <= START_LIMIT) & (q["end"].str[:10] >= END_LIMIT)]
    c["discharge_full_period"] = c.index.isin(q["monitoring_location_id"])

    L = ["# E3b metadata-only feasibility report", "",
         f"Run {run_id}. Dates and site descriptions only; no temperature value was requested. "
         "Completeness and seasonal coverage are **not** checked here, so usable numbers will be lower.", ""]
    folder = ROOT / "data/raw/E3b_feasibility/gagesii"
    folder.mkdir(parents=True, exist_ok=True)
    g, sources, seen, hashes = load_gages(folder)
    missing = [x for x in NEEDED if g is None or g[x].isna().all()]
    tail = []
    if missing:
        tail += ["## GAGES-II not usable yet", "",
                 f"Zip files found: {len(hashes)}. Fields not found: {', '.join(missing)}.",
                 f"Related field names seen: {', '.join(seen) if seen else 'none'}.",
                 "Region, size and regulation counts could not be made.", ""]
    else:
        c = c.join(g, on="staid")
        c = c[c["staid"].isin(g.index)]
        step("Listed in GAGES-II", c.index)
        c = c.dropna(subset=NEEDED)
        step("Has region, drainage area, storage, runoff and dam count", c.index)
        c["DOR"] = c["STOR_NOR_2009"] / c["RUNAVE7100"]
        for high in (0.05, 0.10, 0.20):
            c[f"class_{high:.2f}"] = [classify(r, high) for _, r in c.iterrows()]
        c = c[c["class_0.10"] != "unknown"]
        for high in (0.10, 0.05, 0.20):
            k = f"class_{high:.2f}"
            n = c.groupby(["AGGECOREGION", k])["huc8"].nunique().unstack(fill_value=0).reindex(columns=CLASSES, fill_value=0)
            t = n.reset_index()
            t.columns = ["Ecoregion"] + CLASSES
            total = c.groupby(k)["huc8"].nunique().reindex(CLASSES, fill_value=0)
            note = " (proposed)" if high == 0.10 else " (sensitivity)"
            tail += [f"## Candidates by region and class, regulated cutoff {high:.2f}{note}", "",
                     "Counts are distinct HUC8 units, the most gauges a cell could supply.", ""] + md(t)
            tail += ["Distinct HUC8 units per class: " + "; ".join(f"{x} {total[x]}" for x in CLASSES) + ".", ""]
            if high == 0.10:
                fill = {x: min(45, int(n[x].clip(upper=5).sum()), int(total[x])) for x in CLASSES}
                empty = int((n == 0).sum().sum())
                short = int((n < 3).sum().sum())
                tail += [f"Cells with no candidate: {empty} of {n.size}. Cells with fewer than three: {short}.",
                         "Most gauges the rules could select before the data audit: "
                         + "; ".join(f"{x} {fill[x]}" for x in CLASSES) + f"; **total {sum(fill.values())}** (target 135 or 108, minimum 108).", ""]
        ref = c["CLASS"].astype("string").str.strip().str.lower().eq("ref")
        tail += ["## Regulation details", "",
                 f"- Candidates with the GAGES-II reference label: {int(ref.sum())}; of these, "
                 f"{int((ref & (c['class_0.10'] != 'minimal')).sum())} are not minimally regulated by the dam data.",
                 f"- Candidates with a recorded distance to a major dam: {int(c['RAW_DIS_NEAREST_MAJ_DAM'].notna().sum())}.",
                 f"- DOR quartiles: {', '.join(f'{x:.3f}' for x in c['DOR'].quantile([.25, .5, .75]))}.", ""]
        allg = g.dropna(subset=NEEDED).copy()
        allg["cls"] = [classify(r, 0.10) for _, r in allg.iterrows()]
        rows = [{"Group": "All GAGES-II with these fields", "Gauges": len(allg), "Median drainage km2": round(allg["DRAIN_SQKM"].median()),
                 **{x: f"{100 * (allg['cls'] == x).mean():.0f}%" for x in CLASSES}},
                {"Group": "E3b candidates", "Gauges": len(c), "Median drainage km2": round(c["DRAIN_SQKM"].median()) if len(c) else "",
                 **{x: f"{100 * (c['class_0.10'] == x).mean():.0f}%" if len(c) else "" for x in CLASSES}}]
        tail += ["## How candidates compare with all GAGES-II gauges", ""] + md(pd.DataFrame(rows))
        tail += ["## GAGES-II files used", ""] + [f"- {k}: {', '.join(sorted(set(v)))}" for k, v in sources.items()] + [""]
    L += ["## Sites left after each rule", ""] + md(pd.DataFrame(funnel))
    early = int((c["begin_day"] <= "2014-10-01").sum())
    L += ["## Record start and extras", "",
          f"- Begin by 2014-10-01 (six possible training years): {early}",
          f"- Begin after that, by 2016-10-01 (four to six): {len(c) - early}",
          f"- Record length in years (first to last day), quartiles: "
          + ", ".join(f"{x:.1f}" for x in ((pd.to_datetime(c["end_day"]) - pd.to_datetime(c["begin_day"])).dt.days / 365.25)
                      .quantile([.25, .5, .75])),
          f"- If the latest allowed start were 2018-10-01, sites passing the date rule would rise to {later}",
          f"- Distinct HUC8 units: {c['huc8'].nunique()}",
          f"- Sites with more than one qualifying temperature series: {int((c['n_series'] > 1).sum())}",
          f"- Sites with daily discharge over the same period: {int(c['discharge_full_period'].sum())}", ""] + tail
    (out / "feasibility_report.md").write_text("\n".join(L), encoding="utf-8")
    c.sort_index().to_csv(out / "candidates.csv")
    pd.DataFrame(funnel).to_csv(out / "funnel.csv", index=False)
    (out / "requests.json").write_text(json.dumps({
        "run_id": run_id, "api": "USGS Water Data OGC API v1", "collections_allowed": sorted(ALLOWED),
        "api_key_used": "X-Api-Key" in session.headers, "gagesii_zip_sha256": hashes, "requests": LOG,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, indent=2), encoding="utf-8")
    print("FEASIBILITY CHECK COMPLETE" + (" (GAGES-II part missing)" if missing else ""))


if __name__ == "__main__":
    main(sys.argv[1])
