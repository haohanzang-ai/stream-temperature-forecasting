# E3b completeness from dates and flags only

Run feas_20261227_162734. 576 of 580 candidate gauges returned dates. **No temperature value was requested or stored.**

- Raw completeness: observed days / calendar days.
- Matched coverage: days with an Approved target and seven Approved previous days / calendar days.
- Availability: days whose previous k days were all observed, any approval status / calendar days.

## Test period, 2022-10-01 to 2025-09-30

| Measure | 25% | Median | 75% |
|---|---|---|---|
| Raw completeness, any status | 93% | 99% | 100% |
| Raw completeness, Approved | 85% | 98% | 100% |
| Matched coverage, Approved | 81% | 96% | 99% |
| Matched coverage, any status | 87% | 97% | 99% |
| Matched coverage, Approved, first two test years only | 87% | 97% | 100% |

## Gauges by population

| Population | Gauges | HUC8 units |
|---|---|---|
| primary (>=80%) | 415 | 209 |
| secondary (60-80%) | 38 | 31 |
| below 60% | 26 | 25 |
| fails minimums | 97 | 76 |

- Meeting the minimums and 80% if the test ended 2024-09-30: 426
- Reaching 80% if Provisional days counted: 458
- Fewer than 45 winter (DJF) test targets: 79 of 576; of these, in the primary population: 0

## Primary (>=80%): distinct HUC8 units by region and class

| Ecoregion | minimal | intermediate | regulated |
|---|---|---|---|
| CntlPlains | 9 | 10 | 6 |
| EastHghlnds | 13 | 12 | 9 |
| MxWdShld | 5 | 4 | 4 |
| NorthEast | 14 | 10 | 13 |
| SECstPlain | 7 | 0 | 0 |
| SEPlains | 13 | 12 | 9 |
| WestMnts | 35 | 15 | 41 |
| WestPlains | 1 | 0 | 3 |
| WestXeric | 5 | 2 | 12 |

Selectable under the written rules (at most 45 per class, 5 per cell; see design_size_report.md for the real order): minimal 41; intermediate 31; regulated 37; **total 109**.
Selectable if regulated cutoff were 0.05: 108; if 0.20: 108.

## Primary + secondary (>=60%): distinct HUC8 units by region and class

| Ecoregion | minimal | intermediate | regulated |
|---|---|---|---|
| CntlPlains | 11 | 11 | 7 |
| EastHghlnds | 14 | 13 | 9 |
| MxWdShld | 5 | 4 | 5 |
| NorthEast | 16 | 12 | 13 |
| SECstPlain | 7 | 0 | 0 |
| SEPlains | 13 | 13 | 9 |
| WestMnts | 41 | 17 | 43 |
| WestPlains | 1 | 0 | 4 |
| WestXeric | 5 | 2 | 13 |

Selectable under the written rules (at most 45 per class, 5 per cell; see design_size_report.md for the real order): minimal 41; intermediate 31; regulated 39; **total 111**.
Selectable if regulated cutoff were 0.05: 109; if 0.20: 110.

## All meeting the minimums: distinct HUC8 units by region and class

| Ecoregion | minimal | intermediate | regulated |
|---|---|---|---|
| CntlPlains | 11 | 11 | 7 |
| EastHghlnds | 14 | 15 | 9 |
| MxWdShld | 5 | 4 | 5 |
| NorthEast | 16 | 13 | 13 |
| SECstPlain | 7 | 1 | 1 |
| SEPlains | 13 | 13 | 10 |
| WestMnts | 45 | 22 | 45 |
| WestPlains | 1 | 0 | 6 |
| WestXeric | 5 | 3 | 15 |

Selectable under the written rules (at most 45 per class, 5 per cell; see design_size_report.md for the real order): minimal 41; intermediate 33; regulated 41; **total 115**.
Selectable if regulated cutoff were 0.05: 113; if 0.20: 115.

## Information efficiency, test period

Recovery: days from the first reading after a gap to the first day that can be forecast.

| Days of history | Forecast availability, all candidates | Forecast availability, gauges meeting minimums | Scoreable, gauges meeting minimums | Mean recovery (days) | Worst recovery, median gauge |
|---|---|---|---|---|---|
| 1 | 89.0% | 95.3% | 95.0% | 1.0 | 1 |
| 2 | 88.6% | 95.0% | 94.6% | 2.2 | 2 |
| 3 | 88.3% | 94.6% | 94.3% | 3.4 | 3 |
| 4 | 88.0% | 94.3% | 94.0% | 4.6 | 4 |
| 5 | 87.6% | 94.0% | 93.7% | 5.6 | 5 |
| 6 | 87.3% | 93.7% | 93.4% | 6.9 | 6 |
| 7 | 87.0% | 93.4% | 93.1% | 8.1 | 7 |
| 14 | 84.9% | 91.4% | 91.1% | 16.6 | 14 |
| 30 | 80.8% | 87.4% | 87.1% | 35.4 | 30 |

Recovery equals k by construction unless gaps recur within k days; the informative quantity is the loss of forecast availability as k grows.


Gaps per gauge in three years (gauges meeting minimums): median 2, 90th percentile 9.
