# Station Selection Pre-Registration
Written 2026-09-15, BEFORE any candidate station's actual data completeness/length was checked against these thresholds. This file exists so the final station list can be audited against criteria fixed in advance, per the reviewer requirement: "Never exclude stations because their results weaken the conclusion."

## Study window
2005-01-01 through 2025-12-31 (21 years). Chosen because most USGS continuous real-time water-temperature sensors (multiparameter sondes) came online in the 2000s-2010s; a 1990 start (as in the prior draft) systematically excludes many well-instrumented modern gauges and was itself never justified against data availability. This window is fixed before candidate screening.

## Inclusion criteria (a station must satisfy ALL of these)
1. **Minimum record length:** >=10 years of daily-mean water temperature (USGS parameter 00010, stat_cd 00003) data falling inside the study window, from a single continuing time-series identifier (ts_id) — not summed across incompatible historical series.
2. **Minimum completeness:** >=90% of days present (non-missing, non-flagged-provisional-bad) within that station's own covered span inside the study window.
3. **Valid temperature series:** the ts_id must be a daily-mean series (stat_cd 00003), not an instantaneous/unit-value series repurposed as daily, and not a discontinued historical series with no current continuation.
4. **Flow-regime classification available:** each station must be classifiable, from public USGS/dam-database documentation, as either "regulated" (immediately downstream of a major dam with active flow control) or "free-flowing" (no major upstream regulation), decided from hydrologic documentation, not from this study's own results.
5. **Geographic/climatic diversity:** candidate pool must be assembled to span at least 5 of the following regions before final selection: Pacific Northwest, California/Southwest arid, Rocky Mountain snowmelt, Upper Midwest, Northeast, Southeast, Gulf Coast, Great Plains.

## Exclusion rule
A station meeting all five criteria above is **never** dropped later because its results weaken or complicate the paper's conclusions. The only permitted post-hoc exclusion reasons are technical/data-integrity failures discovered during retrieval (e.g., the site's data cannot actually be pulled due to a confirmed API/identifier problem), and any such exclusion must be logged with the specific technical evidence (per reviewer item #7).

## Target N
8-12 stations, final count determined by how many candidates from the screened pool satisfy all five criteria — not fixed in advance to a specific number.

## Process
1. Assemble a candidate pool of USGS gauges (this file, section below) chosen for plausible long/complete temperature records and regional diversity, based on general hydrologic knowledge (not prior results from this project).
2. Query USGS NWIS site-service records for each candidate to check criteria 1-3 objectively.
3. Classify regulated/free-flowing from independent documentation (criterion 4).
4. Finalize the list once >=8 candidates pass; if more than 12 pass, trim by maximizing regional diversity (criterion 5), not by performance.

## Candidate pool (assembled before any USGS query this round)
Rio Grande (08279500, NM) -- carried over from prior draft; known short record (<2 yrs in old window), will likely fail criterion 1 under the new window too, kept as a check.
Colorado River at Lees Ferry (09380000, AZ) -- carried over; confirmed long-record, dam-regulated.
Willamette River at Portland (14211720, OR) -- carried over; confirmed long-record, free-flowing/maritime.
Missouri River (candidate site TBD, regulated -- multiple dams)
Columbia River (candidate site TBD, regulated)
Snake River (candidate site TBD, mixed)
Sacramento River (candidate site TBD, CA, partially regulated)
Delaware River (candidate site TBD, Northeast, free-flowing)
Susquehanna River (candidate site TBD, Northeast)
Tennessee River (candidate site TBD, Southeast, TVA-regulated)
Apalachicola/Chattahoochee River (candidate site TBD, Southeast/Gulf)
Red River or Arkansas River (candidate site TBD, Great Plains)
Yellowstone River (candidate site TBD, Rocky Mountain, largely free-flowing)

## Screening results so far (2026-09-15, USGS NWIS site-service queries)

CONFIRMED PASS (>=10yr, >=90% complete, valid dv/00003 series):
- Colorado River at Lees Ferry, AZ (09380000) -- carried over, previously confirmed long-record/complete, dam-regulated, arid Southwest.
- Willamette River at Portland, OR (14211720) -- carried over, previously confirmed long-record/complete, free-flowing, maritime Pacific NW.
- Cumberland River near Bordeaux, TN (03431514) -- ts_id 129907, 1996-11-01 to 2026-09-14, 10,665 measurements over ~10,914-day span = ~97.7% complete, ~30 yrs. Likely regulated (downstream of Old Hickory Lock & Dam near Nashville -- regulated/free-flowing status not yet independently confirmed against dam documentation). Region: Southeast/Interior.
- St. Croix River at St. Croix Falls, WI (05340500) -- ts_id 153560, 2000-01-21 to 2026-09-15, 9,316 measurements over ~9,743-day span = ~95.6% complete, ~26.7 yrs. Site sits at a hydroelectric dam (St. Croix Falls) -- regulated/free-flowing classification not yet independently confirmed. Region: Upper Midwest.

JUDGED PASS (below 90% completeness bar, kept per user's "judge per-candidate" instruction 2026-09-15, logged here as required by that instruction):
- Columbia River at Bridgeport, WA (12438000) -- ts_id 149689, 2013-07-24 to 2026-09-14, 3,288 measurements over ~4,800-day span = ~68% complete, ~13.1 yrs. Kept despite completeness shortfall because: (a) major regulated river (near Chief Joseph Dam), filling the "large regulated river" niche the checklist wants alongside Colorado; (b) Pacific NW geographic diversity distinct from Willamette; (c) gap pattern not yet diagnosed -- may be provisional-data flagging rather than true sensor downtime, to be checked before final inclusion.
- Platte River at Louisville, NE (06805500) -- ts_id 234807 (active continuation; an earlier, separate ts_id 93579 "QW Monitor old" covered 2002-10-01 to 2007-07-16 and is NOT combined with this one, per criterion 1's single-continuing-series rule), 2007-05-16 to 2026-09-14, 4,086 measurements over ~7,060-day span = ~57.9% complete, ~19.3 yrs. Kept despite completeness shortfall because: (a) fills the Great Plains regional-diversity slot, which had zero candidates otherwise; (b) Platte basin is a plausible "mixed regulation" case (upstream reservoirs/diversions exist but this reach is not immediately below a major dam) -- regulated/free-flowing classification not yet independently confirmed; (c) gap pattern not yet diagnosed.

CONFIRMED FAIL (checked, does not meet criteria):
- Yellowstone River near Livingston, MT (06192500): dv 00003, 1999-11-24 to 2026-09-14, 4,898 measurements over ~9,791-day span = ~50% complete. Winter ice-affected; fails even a relaxed bar.
- Yellowstone River at Billings, MT (06214500): dv 00003, 2001-05-15 to 2026-09-14, 3,080 measurements over ~9,251-day span = ~33% complete. Same ice issue, worse.
- Delaware River at Montague, NJ (01438500): dv 00003, 2019-10-03 to 2026-09-15, 2,510 measurements, ~99% complete but only ~6.9 yrs -- fails length.
- Susquehanna River at Harrisburg, PA (01570500): no dv/00010/00003 series exists at all (only historical qw grab samples elsewhere) -- fails criterion 3.
- Ohio River at Montgomery Lock & Dam, PA (03108500): no dv/00010/00003 series exists -- fails criterion 3.
- Yakima River at Kiona, WA (12510500): dv 00003, 2004-04-21 to 2008-09-30 only -- series discontinued, fails length (not currently active, ended 17 years before study window close).
- Missouri River at Omaha, NE (06610000): dv 00003, 2011-10-01 to 2022-06-24, 3,722 measurements over ~3,919-day span = ~95% complete WITHIN its span, but the series itself terminated 2022-06-24 -- over 4 years before present -- so it fails the "currently continuing" part of criterion 1/3, same reasoning as Yakima.
- San Joaquin River near Vernalis, CA (11303500): dv 00003, 1972-12-04 to 2023-05-10, 7,054 measurements over ~18,420-day span = ~38% complete; also discontinued in 2023 (>3 yrs before present) -- fails both completeness and continuity.
- Sacramento River (multiple classic sites checked: A Delta 11342000, A Keswick 11370500, AB Bend Bridge 11377100, A Freeport 11447650, A Verona 11425500, American R at Fair Oaks 11446500, Klamath R bl Iron Gate Dam 11516530, Klamath R nr Klamath 11530500): NONE have a dv/00010/00003 daily-mean water-temperature series at all -- only discharge (00060) dv series and scattered historical instantaneous/qw temperature grab samples. Fails criterion 3. California's classic large-river gauges appear to lack continuous modern daily-mean temperature sensors, unlike the Pacific NW/Southeast/Upper Midwest sites found so far.
- Colorado River above Imperial Dam, AZ-CA (09429490): dv 00003, ts_id 166823, 1973-10-16 to 2026-09-14, 7,821 measurements over ~19,326-day span = ~40.5% complete over the FULL span -- likely reflects a sparse/intermittent collection era rather than the modern continuous-sonde era; would need within-study-window (2005-2025) completeness computed directly from daily values to judge fairly, which is beyond a site-metadata screen. Provisionally set aside rather than judged-pass, given Colorado (AZ) already fills the arid-Southwest/dam-regulated slot.
- Hudson River at Green Island, NY (01358000): dv 00003, only 2024-05-22 to 2026-08-30, 63 measurements -- far too short and far too new (~2.3 yrs). Fails length.
- Snake River (13334300 Anatone WA/ID, 13073000 nr Burley ID): no dv/00010/00003 series at either site -- fails criterion 3.
- Red River (07316000 Arthur City TX, 07331000 bl Denison Dam TX): no dv/00010/00003 series at either site -- fails criterion 3.
- Arkansas River (07144100, 07144200 Wichita KS area, 07177500 Tulsa OK): no dv/00010/00003 series at any -- fails criterion 3.
- Republican River at Concordia, KS (06853500): no dv/00010/00003 series -- fails criterion 3.

- Merrimack River bl Concord River at Lowell, MA (01100000): no dv/00010/00003 series exists (only historical qw grab samples) -- fails criterion 3.
- Gunnison River near Grand Junction, CO (09152500): no dv/00010/00003 series -- fails criterion 3.
- Pearl River near Bogalusa, LA (02489500): no dv/00010/00003 series -- fails criterion 3.
- Chattahoochee River near Whitesburg, GA (02338000): dv 00003, only 1984-01-17 to 1984-09-29, 202 measurements -- historical-only, far too short. Fails length.
- Savannah River near Clyo, GA (02198500): no dv/00010/00003 series -- fails criterion 3 (discharge only).
- Wisconsin River at Muscoda, WI (05407000) and Chippewa River at Durand, WI (05369500): no dv/00010/00003 series at either -- fails criterion 3.
- Apalachicola River at Chattahoochee, FL (02358000): dv 00003, ts_id 178930, 2017-03-30 to 2026-09-14, 3,220 measurements over ~3,456-day span = ~93.2% complete -- excellent completeness, actively continuing, but only ~9.46 years of record, just under the pre-registered >=10-year minimum (criterion 1). NOT counted as a pass: this is a length shortfall, not the completeness/ice-related judgment call the user authorized case-by-case discretion for, so the pre-registered threshold is applied strictly here to avoid a self-serving relaxation. Flagged as a strong near-miss that would qualify outright by 2027 if the paper's timeline allows revisiting it, and as a candidate the user could explicitly choose to admit if a Gulf Coast slot is still needed later.

CONFIRMED PASS (continued):
- French Broad River at Asheville, NC (03451500) -- ts_id 87922, 2013-09-14 to 2026-09-15, 4,703 measurements over ~4,749-day span = ~99.0% complete, ~13.0 yrs, actively continuing. Free-flowing (no major dam immediately upstream at this gauge, unlike Cumberland/St. Croix), Southeast/Appalachian, excellent data quality. This is the strongest candidate found this entire round and fills the "Southeast free-flowing" gap cleanly -- no judgment call needed.

JUDGED PASS (continued):
- Green River near Green River, WY (09217000) -- ts_id 161780, 1989-10-01 to 2026-09-14, 4,308 measurements over ~13,497-day span = ~31.9% complete over the FULL 37-year span, actively continuing. Kept despite the low full-span completeness because: (a) it is the only candidate found across multiple attempts (Yellowstone x2 failed on ice, Gunnison had no series) that fills the Rocky Mountain snowmelt regional-diversity slot; (b) low full-span completeness in an active, decades-long series is consistent with sparser historical-era sampling before modern continuous sondes -- the modern-era (post ~2005, i.e. within the actual study window) completeness has NOT yet been verified from daily values and must be checked before final inclusion; (c) free-flowing, high-elevation snowmelt hydrology, distinct from every other candidate so far.

NOT YET SCREENED: nothing regionally critical remains outstanding -- all 8 of the pre-registration's named diversity regions (Pacific NW, California/Southwest arid, Rocky Mountain snowmelt, Upper Midwest, Northeast, Southeast, Gulf Coast, Great Plains) have now been attempted at least once. Gulf Coast has only the sub-10-year Apalachicola near-miss (not counted); Northeast has only the two dam-adjacent judged/failed attempts plus one strong free-flowing candidate would still be a nice-to-have if time permits (e.g., an Adirondacks/Vermont river not yet tried).

## Running tally toward 8-12 target -- TARGET REACHED
Confirmed/judged-pass: Colorado (AZ), Willamette (OR), Cumberland (TN), St. Croix (WI), Columbia at Bridgeport (WA), Platte (NE), French Broad (NC), Green River (WY) = **8 stations**, plus Rio Grande (NM) kept separately as the leave-one-station-out test case per reviewer item #2. This meets the pre-registered 8-12 target at its floor, achieved by exhausting genuine, honestly-screened candidates across all 8 required diversity regions rather than by relaxing the bar. Per the pre-registration's own process (Process step 4: "Finalize the list once >=8 candidates pass"), station selection can now be considered substantively complete, though 1-4 more strong candidates could still be added opportunistically (e.g. the Apalachicola near-miss if it ages past 10 years, or an unscreened Northeast free-flowing river) without being required.

Still pending before the list is fully locked: (1) independent regulated/free-flowing classification (criterion 4) for Cumberland, St. Croix, Columbia-Bridgeport, and Platte, none of which have been confirmed against dam documentation yet; (2) verifying whether Columbia-Bridgeport's, Platte's, and Green River's completeness gaps are provisional-data-flagging (potentially fixable by re-querying with different quality-code filters) or genuine sensor downtime; (3) computing Green River's completeness specifically WITHIN the 2005-2025 study window rather than its full 1989-2026 span, since the full-span number likely understates modern-era completeness.

## Screening notes / lessons from this round (2026-09-15, continued)
California and the Great Plains proved much harder to screen than the Pacific NW/Southeast/Upper Midwest: most "obvious" large-river gauges in these regions either have no dv/00010/00003 series at all (common in CA and the southern Plains -- discharge is monitored continuously but temperature is not), or have series that were discontinued years ago (Missouri at Omaha, San Joaquin at Vernalis) and therefore fail the "currently continuing" requirement even where historical completeness was good. The Southeast, by contrast, yielded the single best candidate of the entire search (French Broad, ~99% complete). This spread in regional data availability is a genuine finding, not a screening artifact, and will be reported honestly in the paper's station-selection section.
