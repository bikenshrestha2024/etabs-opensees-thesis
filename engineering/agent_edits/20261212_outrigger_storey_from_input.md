# 2026-12-12 Outrigger storey read from the supplied ETABS file

- Model/tool: Claude Sonnet 5.5 (session label), Claude Code cloud session
- Task: owner chose the storey-13 (mid-height) outrigger for the 25-storey building; the code must follow the first input file, not a fixed storey.
- Audit: no module hard-codes the outrigger storey (roles come from topology). Only labels did: `fvd_lot2_setup.GROUP["use"]` said "storey 3", `fvd_screening_from_model` docstrings and its emitted note said "Storey 3".
- Changed: `components/sections/brace_lot_plan.py` (new `outrigger_level_summary`), `components/sections/fvd_lot2_setup.py`, `components/sections/fvd_screening_from_model.py` (wording only), `tests/test_brace_lot_plan_20261210.py` (storey 3/13/23 synthetic parametrised tests), `docs/source/components/sections/brace_lot_plan.py.md`.
- Evidence: the uploaded area inventory (local only, not committed) gives CO 20 + BT 36 at storey 13 (eta 0.50), CT 56 at storey 25. Nodes equal Saved_Project_V156; 56 brace connectivities differ.
- Finding: eta 0.50 is outside the Malik 2023 ranges; reported, not hidden.
- Not done: Saved_Project_V156 and `engineering/lot_scenarios/storey3`, `engineering/proposals/*storey3*` are historical evidence and stay; no storey-13 native conversion or run exists yet. Solver results are not engineering acceptance.
- Checks: `pytest tests/test_brace_lot_plan_20261210.py tests/test_fvd_screening_from_model_20261210.py` 28 passed.
