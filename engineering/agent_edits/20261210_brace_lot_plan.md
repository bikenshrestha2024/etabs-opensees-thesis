# 2026-12-10 brace lot plan (CO/BT/CT roles, conventional / FVD / BRB scenarios)

- Model label: UNKNOWN (not observed).
- Added `components/sections/brace_lot_plan.py`, `tests/test_brace_lot_plan_20261210.py` (8 tests, red first), `docs/source/components/sections/brace_lot_plan.py.md`.
- Preflight: 32 supports + 44 wall-mesh points kept distinct; gravity 1.0D+1.0L separate from NBC 105:2025 Table 5-1 seismic weight; source EDB untouched.
- Ruling: devices replace CO diagonals only; BT and CT stay elastic. Cost if wrong: lots 2 and 3 would need the belt truss replaced too.
- Ruling: scenarios are written inactive with weight_reviewed false. Cost if wrong: none; activation is a human step.
- Not verified: actual Storey 3 ETABS object IDs (sandbox holds the Storey 23/25 export), native FVD and BRB inputs, any NLTHA run.

## Follow-up: Storey 23 versus Storey 3
- Finding: V156 export came from the "NEPAL - 23" EDB; the converter is not hard-coded. V138 model data matches the Storey 3 workbook (56 + 56 brace IDs); V156 does not.
- Added `brace_ids_by_level`, `classify_model_brace_roles`, `etabs_workbook_brace_ids`, `verify_brace_source` and Storey 3 lot files in `engineering/lot_scenarios/storey3/`.
- Not verified: a fresh conversion of the Storey 3 EDB (needs ETABS on Windows); V138 lacks connectivity and load-audit files.
