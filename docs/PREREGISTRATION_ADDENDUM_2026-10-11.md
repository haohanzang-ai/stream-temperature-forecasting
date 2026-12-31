# Preregistration addendum — 2026-10-11 (post-review audit)

This addendum does not modify `STATION_SELECTION_PREREGISTRATION.md`. It records an error found during the camera-ready audit.

## Finding

Willamette River at Portland (14211720) is listed in the preregistration under "CONFIRMED PASS (>=10yr, >=90% complete, ...)" with the note "carried over, previously confirmed long-record/complete". Its completeness was never computed in that file.

The data used in every analysis do not meet the >=90% criterion:

| Source | Value |
|---|---|
| `artifacts_SUBMIT/run_log.txt` (raw USGS pull, 2026-09-21) | 6,444 raw rows, 6,426 after dropping missing values, 2005-01-01 to 2025-12-31 |
| `artifacts_CALENDAR/gap_audit.csv` | 6,426 observed of 7,670 calendar days = 83.78%; largest gap 1,210 days |
| Upper bound from the gap alone | (7,670 − 1,210) / 7,670 = 84.2% |

So four main stations, not three, fall below the 90% bar: Columbia (69.4%), Platte (57.7%), Green River (57.4%), and Willamette (83.8%).

## Disposition

Under the preregistration's own rule, a station is not removed after results are seen. Willamette therefore stays in the station set, and the deviation is disclosed in Section 3.1 of `STREAMTEMP_CAMERA_READY_v5.tex`. Unlike the other three, it was not a deliberate judgment call. It was a screening error.
