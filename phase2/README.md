# Phase II — in progress

Phase II tests whether the Phase I conclusions hold under stronger baselines,
equal information, forward-looking validation, and prospective operation.

**Status: in progress, not finished.** E3a (damped persistence vs. ridge)
completed December 22, 2026. E3b (minimum-history / feasibility) was still
active December 27–29, 2026, with protocol amendments in draft
(`E3b/PROTOCOL_AMENDMENTS_DRAFT_v0.3.md`). Interim results here are working
material, not final claims.

## Layout

- `src/` — E3a/E3b model and statistics code
- `tests/` — unit tests for the above
- `docs/` — Phase II protocol and decisions/failures log
- `E3a/` — plan, interpretation, runner/benchmark code, summary results
- `E3b/` — protocol (plus draft amendments), station selection, feasibility
  code and reports, simulation plan/code and power result, stage-0 checks

Raw USGS pulls, simulation arrays (.npz), and per-row prediction files are
not included; they are reproducible from the station IDs and protocol.
