# E3b metadata-only feasibility report

Run feas_20261227_162734. Dates and site descriptions only; no temperature value was requested. Completeness and seasonal coverage are **not** checked here, so usable numbers will be lower.

## Sites left after each rule

| Rule | Sites left |
|---|---|
| Has a daily mean water temperature series | 5286 |
| Series is primary and daily | 5199 |
| Begins by 2016-10-01 and ends on or after 2025-09-30 | 1186 |
| Site type is stream | 1004 |
| Contiguous United States | 967 |
| Not among the 43 gauges in the Phase I preregistration | 955 |
| Not in the 9 HUC8 units of the nine Phase I gauges | 940 |
| Listed in GAGES-II | 580 |
| Has region, drainage area, storage, runoff and dam count | 580 |

## Record start and extras

- Begin by 2014-10-01 (six possible training years): 536
- Begin after that, by 2016-10-01 (four to six): 44
- Record length in years (first to last day), quartiles: 17.0, 25.4, 35.6
- If the latest allowed start were 2018-10-01, sites passing the date rule would rise to 1320
- Distinct HUC8 units: 294
- Sites with more than one qualifying temperature series: 1
- Sites with daily discharge over the same period: 542

## Candidates by region and class, regulated cutoff 0.10 (proposed)

Counts are distinct HUC8 units, the most gauges a cell could supply.

| Ecoregion | minimal | intermediate | regulated |
|---|---|---|---|
| CntlPlains | 13 | 16 | 11 |
| EastHghlnds | 14 | 17 | 11 |
| MxWdShld | 5 | 4 | 5 |
| NorthEast | 16 | 14 | 13 |
| SECstPlain | 7 | 2 | 1 |
| SEPlains | 17 | 17 | 14 |
| WestMnts | 52 | 32 | 54 |
| WestPlains | 3 | 1 | 11 |
| WestXeric | 5 | 5 | 16 |

Distinct HUC8 units per class: minimal 130; intermediate 104; regulated 133.

Cells with no candidate: 0 of 27. Cells with fewer than three: 3.
Most gauges the rules could select before the data audit: minimal 43; intermediate 37; regulated 41; **total 121** (target 135 or 108, minimum 108).

## Candidates by region and class, regulated cutoff 0.05 (sensitivity)

Counts are distinct HUC8 units, the most gauges a cell could supply.

| Ecoregion | minimal | intermediate | regulated |
|---|---|---|---|
| CntlPlains | 13 | 13 | 16 |
| EastHghlnds | 14 | 13 | 16 |
| MxWdShld | 5 | 4 | 6 |
| NorthEast | 16 | 11 | 18 |
| SECstPlain | 7 | 2 | 1 |
| SEPlains | 17 | 16 | 15 |
| WestMnts | 52 | 25 | 58 |
| WestPlains | 3 | 0 | 12 |
| WestXeric | 5 | 2 | 18 |

Distinct HUC8 units per class: minimal 130; intermediate 84; regulated 156.

## Candidates by region and class, regulated cutoff 0.20 (sensitivity)

Counts are distinct HUC8 units, the most gauges a cell could supply.

| Ecoregion | minimal | intermediate | regulated |
|---|---|---|---|
| CntlPlains | 13 | 20 | 7 |
| EastHghlnds | 14 | 19 | 8 |
| MxWdShld | 5 | 6 | 2 |
| NorthEast | 16 | 15 | 11 |
| SECstPlain | 7 | 3 | 0 |
| SEPlains | 17 | 19 | 13 |
| WestMnts | 52 | 43 | 43 |
| WestPlains | 3 | 5 | 7 |
| WestXeric | 5 | 6 | 15 |

Distinct HUC8 units per class: minimal 130; intermediate 132; regulated 103.

## Regulation details

- Candidates with the GAGES-II reference label: 99; of these, 9 are not minimally regulated by the dam data.
- Candidates with a recorded distance to a major dam: 337.
- DOR quartiles: 0.001, 0.030, 0.215.

## How candidates compare with all GAGES-II gauges

| Group | Gauges | Median drainage km2 | minimal | intermediate | regulated |
|---|---|---|---|---|---|
| All GAGES-II with these fields | 9067 | 460 | 45% | 27% | 27% |
| E3b candidates | 580 | 769 | 39% | 25% | 36% |

## GAGES-II files used

- DRAIN_SQKM: basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/AKHIPR_basinid.txt, basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/AKHIPR_bound_qa.txt, basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/conterm_basinid.txt, basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/conterm_bound_qa.txt
- CLASS: basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/AKHIPR_bas_classif.txt, basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/conterm_bas_classif.txt
- AGGECOREGION: basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/AKHIPR_bas_classif.txt, basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/conterm_bas_classif.txt
- MAJ_NDAMS_2009: basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/AKHIPR_hydromod_dams.txt, basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/conterm_hydromod_dams.txt
- NDAMS_2009: basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/AKHIPR_hydromod_dams.txt, basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/conterm_hydromod_dams.txt
- STOR_NOR_2009: basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/AKHIPR_hydromod_dams.txt, basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/conterm_hydromod_dams.txt
- STOR_NID_2009: basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/AKHIPR_hydromod_dams.txt, basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/conterm_hydromod_dams.txt
- RUNAVE7100: basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/conterm_hydro.txt
- RAW_DIS_NEAREST_DAM: basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/conterm_hydromod_dams.txt
- RAW_DIS_NEAREST_MAJ_DAM: basinchar_and_report_sept_2011.zip/spreadsheets-in-csv-format.zip/conterm_hydromod_dams.txt
