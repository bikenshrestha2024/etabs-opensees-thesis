# Edit record 2026-12-10: comparison window columns and NLTHA completion status

- Model: Claude Sonnet 5.5 (session label)
- Base: `a85c1f1a`, branch `claude/dreamy-cerf-urbr4i`
- Preflight: read CLAUDE.md, the physical-model contract (32 supports plus 44 wall-mesh points; gravity 1.0D+1.0L distinct from Table 5-1 seismic weight). Presentation-only change; no load, support or solver logic touched.

## Diagnosis (screenshot of the ETABS comparison window)
- Symptom: ETABS value columns blank, status `ETABS_DATA_NOT_LOADED`; banner "none of its 42 load cases has saved finished results".
- Feedback loop: `tests/test_comparison_missing_native_status.py` (3 tests, already green) reproduces the display contract; the refusal itself is in `etabs_direct_api.discover_native_base_reactions` (no case with status 4).
- Finding: expected fail-closed behaviour. The source EDB has no saved results. It is not a code defect and cannot be fixed from this container (ETABS is not available here).
- Real defect found: status columns truncated at 150 px (`ETABS_DATA_NOT_LOADE`).

## Changes
- `components/validation/etabs_comparison.py`: `_COLUMN_WIDTHS` and per-column widths in the comparison table.
- `tests/test_comparison_missing_native_status.py`: width regression test.
- `docs/validation/20261210_NLTHA_COMPLETION_WORKFLOW_STATUS.md`: integrated status and run order, linked to the 2026-12-02 register and runbook.

## Not done, by design
- No ETABS or OpenSeesPy runs; no acceptance flags set; no ETABS values synthesized.
