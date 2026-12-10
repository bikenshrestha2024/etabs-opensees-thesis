# 2026-12-10 brace lot plan (CO/BT/CT roles, conventional / FVD / BRB scenarios)

- Model label: UNKNOWN (not observed).
- Added `components/sections/brace_lot_plan.py`, `tests/test_brace_lot_plan_20261210.py` (8 tests, red first), `docs/source/components/sections/brace_lot_plan.py.md`.
- Preflight: 32 supports + 44 wall-mesh points kept distinct; gravity 1.0D+1.0L separate from NBC 105:2025 Table 5-1 seismic weight; source EDB untouched.
- Ruling: devices replace CO diagonals only; BT and CT stay elastic. Cost if wrong: lots 2 and 3 would need the belt truss replaced too.
- Ruling: scenarios are written inactive with weight_reviewed false. Cost if wrong: none; activation is a human step.
- Not verified: actual Storey 3 ETABS object IDs (sandbox holds the Storey 23/25 export), native FVD and BRB inputs, any NLTHA run.
