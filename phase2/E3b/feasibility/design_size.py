"""How many gauges can each design use? Reads completeness.csv from the metadata-only check: site descriptions and day counts, no temperatures.
Usage (repository root): python -B experiments/E3b_minimum_history/feasibility/design_size.py <run_id>
Writes design_size_report.md and cells_by_rules.json beside completeness.csv. It approves nothing.
Rules: `cap` gauges per region x class cell in rounds, then a class shortfall filled from the same class up to TOP_FILL per cell;
one gauge per HUC8 across the whole design (STATION_SELECTION.md section 6).
Effective size = C^2 / sum(1/n_c): the equal-cell design with the same gauge-sampling variance of T2, for equal spread in every cell.

All nine GAGES-II CONUS aggregated ecoregions are always listed, in this fixed order, so a region with no candidate appears
as three empty cells instead of disappearing. Any other region label stops the script.
NOTE: the labels below were written from the GAGES-II documentation as remembered, not checked against the downloaded zip.
If the real file uses other spellings, the script stops and names them; the list is then corrected by hand, with a log entry."""
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

REGIONS = ["CntlPlains", "EastHghlnds", "MxWdShld", "NorthEast", "SECstPlain", "SEPlains", "WestMnts", "WestPlains", "WestXeric"]
CLASSES = ["minimal", "intermediate", "regulated"]
CELLS = [(r, c) for r in REGIONS for c in CLASSES]          # the fixed cell order of STATION_SELECTION.md section 6, step 5
SEED = 20261223
TOP_FILL = 6          # a class shortfall is filled from the same class's other cells, up to this many per cell (Option A)
POPULATIONS = {"primary": ("Primary population, at least 80% coverage", ["primary (>=80%)"]),
               "primary_plus_secondary": ("Primary + secondary, at least 60%", ["primary (>=80%)", "secondary (60-80%)"])}
NEEDED = ["staid", "huc8", "AGGECOREGION", "class_0.10", "DRAIN_SQKM", "population"]


def assign(pairs, cap):
    """Largest one-gauge-per-HUC8 assignment with at most `cap` per cell. pairs: iterable of (huc8, cell).
    Cells are filled one place at a time, scarcest first, and earlier places are kept, so small cells are not starved."""
    hucs = defaultdict(set)
    for h, c in pairs:
        hucs[c].add(h)
    owner = {}

    def place(cell, seen):
        for h in sorted(hucs[cell]):
            if h not in seen:
                seen.add(h)
                if h not in owner or place(owner[h], seen):
                    owner[h] = cell
                    return True
        return False
    count = dict.fromkeys(CELLS, 0)
    for _ in range(cap):
        for c in sorted(hucs, key=lambda c: (len(hucs[c]), str(c))):
            if place(c, set()):
                count[c] += 1
    return count


def rule_based(roster, per_cell, top=TOP_FILL, seed=SEED):
    """STATION_SELECTION.md section 6 applied to the whole candidate roster. roster rows: (site, huc8, region, class, drainage area, eligible).
    Every candidate is ordered first (sort by site, one seeded shuffle per cell in the fixed cell order, small and large basins alternated
    around the median of all candidates). Cells are then taken in rounds; a candidate is accepted only if it meets the completeness rules
    (eligible) and its HUC8 is unused, so a rejected gauge leaves its HUC8 open for the next gauge in the order. A class shortfall is filled
    from the same class's other cells, up to `top` per cell. Returns gauges per cell and the accepted sites in order."""
    import numpy as np
    rng = np.random.default_rng(seed)
    mid = float(np.median([r[4] for r in roster])) if roster else 0.0
    lists = {}
    for c in CELLS:
        x = sorted((r for r in roster if (r[2], r[3]) == c), key=lambda r: r[0])
        if x:
            x = [x[i] for i in rng.permutation(len(x))]
        a, b = [r for r in x if r[4] <= mid], [r for r in x if r[4] > mid]
        lists[c] = [r for i in range(max(len(a), len(b))) for g in (a, b) for r in g[i:i + 1]]
    used, count, sites = set(), dict.fromkeys(CELLS, 0), {c: [] for c in CELLS}

    def take(c):
        while lists[c]:
            r = lists[c].pop(0)
            if r[5] and r[1] not in used:
                used.add(r[1])
                count[c] += 1
                sites[c].append(r[0])
                return True
        return False
    for _ in range(per_cell):
        for c in CELLS:
            take(c)
    for k in CLASSES:
        mine, moved = [c for c in CELLS if c[1] == k], True
        while moved and sum(count[c] for c in mine) < 9 * per_cell:
            moved = False
            for c in mine:
                if sum(count[x] for x in mine) < 9 * per_cell and count[c] < top:
                    moved = take(c) or moved
    return count, sites


def effective(count):
    n = [v for v in count.values() if v]
    return len(n) ** 2 / sum(1 / v for v in n) if n else 0.0


def matrix(count):
    return [[int(count[(r, q)]) for q in CLASSES] for r in REGIONS]


def analyse(c):
    """c: the rows of completeness.csv. Returns (report lines, payload for cells_by_rules.json)."""
    missing = [k for k in NEEDED if k not in c]
    if missing:
        raise ValueError(f"completeness.csv lacks {missing}: the GAGES-II zip was missing when the check ran, or the file is not the check's output")
    classed = c[c["class_0.10"].isin(CLASSES)]
    unknown = sorted(set(classed["AGGECOREGION"].dropna().astype(str)) - set(REGIONS))
    if unknown:
        raise ValueError(f"Unexpected ecoregion labels {unknown}; expected only {REGIONS}. Correct REGIONS by hand, with a log entry, and run again.")
    no_region = int(classed["AGGECOREGION"].isna().sum())
    classed = classed[classed["AGGECOREGION"].notna()]
    L = ["# E3b design size", "",
         "Site descriptions and day counts only; no temperature value was used. Regulated cutoff 0.10. "
         f"All nine ecoregions are listed, with or without candidates. Candidates with a class but no ecoregion, left out: {no_region}.", "",
         "**Written-rule allocation.** STATION_SELECTION.md section 6 is applied to the whole candidate roster in the seeded order, and only gauges "
         "that meet the completeness rules from dates are accepted. It is the selection only if downloading the values changes no day count; "
         "any change needs a new run of this script and a new design.json.", "",
         "Effective size is a planning figure for equal, independent gauge variance. It does not replace simulation with the real cell counts.", ""]
    payload = {"rows": REGIONS, "columns": CLASSES, "seed": SEED, "top_fill": TOP_FILL, "cells": {}, "sites": {}, "empty_cells": {}, "totals": {}}
    for short, (name, pops) in POPULATIONS.items():
        ok = classed["population"].isin(pops)
        roster = list(zip(classed["staid"].astype(str), classed["huc8"].astype(str), classed["AGGECOREGION"].astype(str),
                          classed["class_0.10"], classed["DRAIN_SQKM"].astype(float), ok))
        L += [f"## {name}: {int(ok.sum())} gauges meet the completeness rules", "",
              "| Gauges per cell (m) | Allocation | Gauges | Target 27m | Cells with at least m | Empty cells | Effective size |", "|---|---|---|---|---|---|---|"]
        rules = {}
        for cap in (4, 5):
            best = assign(((r[1], (r[2], r[3])) for r in roster if r[5]), cap)       # no class fill: at most m per cell
            rules[cap] = rule_based(roster, cap)
            for label, k in (("largest possible", best), ("by the written rules", rules[cap][0])):
                L.append(f"| {cap} | {label} | {sum(k.values())} | {27 * cap} | {sum(v >= cap for v in k.values())} | "
                         f"{sum(v == 0 for v in k.values())} | {effective(k):.0f} |")
        L.append("")
        for cap in (4, 5):
            count, sites = rules[cap]
            key = f"{short}_{cap}_per_cell"
            x = matrix(count)
            empty = [f"{r}/{q}" for r, q in CELLS if count[(r, q)] == 0]
            total = sum(map(sum, x))
            payload["cells"][key], payload["empty_cells"][key], payload["totals"][key] = x, empty, total
            payload["sites"][key] = {f"{r}/{q}": sites[(r, q)] for r, q in CELLS}
            payload["class_totals"] = payload.get("class_totals", {}); payload["class_totals"][key] = [sum(v[j] for v in x) for j in range(3)]
            payload["effective_size"] = payload.get("effective_size", {}); payload["effective_size"][key] = round(effective(count), 1)
            L += [f"Gauges by the written rules, {cap} per cell, class shortfall filled up to {TOP_FILL} (design.json: population \"{short}\", per_cell {cap}):", "",
                  "| Ecoregion | " + " | ".join(CLASSES) + " |", "|---|---|---|---|"]
            L += [f"| {r} | " + " | ".join(map(str, v)) + " |" for r, v in zip(REGIONS, x)]
            L += ["", "**Empty cells: " + ("; ".join(empty) + ". An empty cell changes the T2 population. Development refuses to run until "
                                           "the author's written acceptance in design.json names each of these cells.**" if empty else "none.**"),
                  f"Total {total}: " + ("meets the 108-gauge minimum." if total >= 108 else "**below the 108-gauge minimum. Stop and consult.**"), ""]
    return L, payload


def main(run_id):
    import pandas as pd
    out = Path(__file__).resolve().parent / "runs" / run_id
    f = out / "completeness.csv"
    c = pd.read_csv(f, dtype={"huc8": str, "staid": str})
    try:
        L, payload = analyse(c)
    except ValueError as e:
        sys.exit(str(e))
    payload["run"] = run_id
    payload["completeness_sha256"] = hashlib.sha256(f.read_bytes()).hexdigest()
    L.insert(2, f"Run {run_id}. completeness.csv SHA-256 {payload['completeness_sha256']}.")
    L.insert(3, "")
    (out / "design_size_report.md").write_text("\n".join(L), encoding="utf-8")
    (out / "cells_by_rules.json").write_text(json.dumps(payload, indent=1), encoding="utf-8")
    print("\n".join(L))
    print("DESIGN SIZE COMPLETE")


if __name__ == "__main__":
    main(sys.argv[1])
