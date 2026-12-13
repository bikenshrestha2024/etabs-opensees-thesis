# Edit record: SteelMPF cR1 fix and Newton-stall cause search

- Date: 2026-12-12
- Model: Claude Sonnet 5.5 (session label)
- Files: components/sections/definitions.py (cR1 = a1/R0 in define_wall_reference_materials), tests/test_steelmpf_cr1_conversion_20261212.py, docs/validation/NLTHA_NEWTON_STALL_CAUSE_SEARCH_20261212.md
- Evidence: native strain cycle -989 MPa before, bounded after; new test fails without the fix, passes with it. Coupon matrix of 216 runs summarised in the note.
- Not changed: building material path, FSAM nu, solver defaults, approved_for_nltha. Solver PASS is not engineering acceptance.

Follow-up 5: storey-13 proxy replay stopped at 2.99 s (2 h limit); 4 failed attempts at 2.93-2.97 s; culprit ranking recorded in docs/validation/NLTHA_NEWTON_STALL_CAUSE_SEARCH_20261212.md.

Follow-up 6: windowed-record storey-13 proxy replay; 16 failed attempts from record 2.49 s; culprit panels recorded in the stall note.
