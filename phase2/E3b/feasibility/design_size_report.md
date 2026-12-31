# E3b design size

Run feas_20261227_162734. completeness.csv SHA-256 234a879bf0c9bfe7934790afab14fa70cfd9fba573b65123f7d1f5d70710b664.

Site descriptions and day counts only; no temperature value was used. Regulated cutoff 0.10. All nine ecoregions are listed, with or without candidates. Candidates with a class but no ecoregion, left out: 0.

**Written-rule allocation.** STATION_SELECTION.md section 6 is applied to the whole candidate roster in the seeded order, and only gauges that meet the completeness rules from dates are accepted. It is the selection only if downloading the values changes no day count; any change needs a new run of this script and a new design.json.

Effective size is a planning figure for equal, independent gauge variance. It does not replace simulation with the real cell counts.

## Primary population, at least 80% coverage: 415 gauges meet the completeness rules

| Gauges per cell (m) | Allocation | Gauges | Target 27m | Cells with at least m | Empty cells | Effective size |
|---|---|---|---|---|---|---|
| 4 | largest possible | 88 | 108 | 19 | 3 | 79 |
| 4 | by the written rules | 107 | 108 | 18 | 3 | 90 |
| 5 | largest possible | 106 | 135 | 18 | 3 | 91 |
| 5 | by the written rules | 121 | 135 | 17 | 3 | 97 |

Gauges by the written rules, 4 per cell, class shortfall filled up to 6 (design.json: population "primary", per_cell 4):

| Ecoregion | minimal | intermediate | regulated |
|---|---|---|---|
| CntlPlains | 5 | 6 | 5 |
| EastHghlnds | 5 | 6 | 5 |
| MxWdShld | 3 | 3 | 3 |
| NorthEast | 5 | 6 | 5 |
| SECstPlain | 5 | 0 | 0 |
| SEPlains | 4 | 6 | 5 |
| WestMnts | 4 | 6 | 5 |
| WestPlains | 1 | 0 | 3 |
| WestXeric | 4 | 2 | 5 |

**Empty cells: SECstPlain/intermediate; SECstPlain/regulated; WestPlains/intermediate. An empty cell changes the T2 population. Development refuses to run until the author's written acceptance in design.json names each of these cells.**
Total 107: **below the 108-gauge minimum. Stop and consult.**

Gauges by the written rules, 5 per cell, class shortfall filled up to 6 (design.json: population "primary", per_cell 5):

| Ecoregion | minimal | intermediate | regulated |
|---|---|---|---|
| CntlPlains | 6 | 6 | 6 |
| EastHghlnds | 6 | 6 | 6 |
| MxWdShld | 3 | 3 | 3 |
| NorthEast | 6 | 6 | 6 |
| SECstPlain | 6 | 0 | 0 |
| SEPlains | 6 | 6 | 6 |
| WestMnts | 6 | 6 | 6 |
| WestPlains | 1 | 0 | 3 |
| WestXeric | 4 | 2 | 6 |

**Empty cells: SECstPlain/intermediate; SECstPlain/regulated; WestPlains/intermediate. An empty cell changes the T2 population. Development refuses to run until the author's written acceptance in design.json names each of these cells.**
Total 121: meets the 108-gauge minimum.

## Primary + secondary, at least 60%: 453 gauges meet the completeness rules

| Gauges per cell (m) | Allocation | Gauges | Target 27m | Cells with at least m | Empty cells | Effective size |
|---|---|---|---|---|---|---|
| 4 | largest possible | 90 | 108 | 21 | 3 | 81 |
| 4 | by the written rules | 107 | 108 | 20 | 3 | 91 |
| 5 | largest possible | 108 | 135 | 18 | 3 | 93 |
| 5 | by the written rules | 123 | 135 | 17 | 3 | 100 |

Gauges by the written rules, 4 per cell, class shortfall filled up to 6 (design.json: population "primary_plus_secondary", per_cell 4):

| Ecoregion | minimal | intermediate | regulated |
|---|---|---|---|
| CntlPlains | 5 | 6 | 5 |
| EastHghlnds | 5 | 6 | 5 |
| MxWdShld | 3 | 3 | 4 |
| NorthEast | 5 | 6 | 5 |
| SECstPlain | 5 | 0 | 0 |
| SEPlains | 4 | 6 | 5 |
| WestMnts | 4 | 6 | 4 |
| WestPlains | 1 | 0 | 4 |
| WestXeric | 4 | 2 | 4 |

**Empty cells: SECstPlain/intermediate; SECstPlain/regulated; WestPlains/intermediate. An empty cell changes the T2 population. Development refuses to run until the author's written acceptance in design.json names each of these cells.**
Total 107: **below the 108-gauge minimum. Stop and consult.**

Gauges by the written rules, 5 per cell, class shortfall filled up to 6 (design.json: population "primary_plus_secondary", per_cell 5):

| Ecoregion | minimal | intermediate | regulated |
|---|---|---|---|
| CntlPlains | 6 | 6 | 6 |
| EastHghlnds | 6 | 6 | 6 |
| MxWdShld | 3 | 3 | 4 |
| NorthEast | 6 | 6 | 6 |
| SECstPlain | 6 | 0 | 0 |
| SEPlains | 6 | 6 | 6 |
| WestMnts | 6 | 6 | 6 |
| WestPlains | 1 | 0 | 4 |
| WestXeric | 4 | 2 | 6 |

**Empty cells: SECstPlain/intermediate; SECstPlain/regulated; WestPlains/intermediate. An empty cell changes the T2 population. Development refuses to run until the author's written acceptance in design.json names each of these cells.**
Total 123: meets the 108-gauge minimum.
