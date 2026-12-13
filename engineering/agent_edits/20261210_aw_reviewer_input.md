# Edit record 2026-12-10: reviewer input for wall index Aw

Editor: Claude Code (Claude Sonnet 5.5 session label; observed model UNKNOWN).

Added `components/equivalent_static/aw_review.py` (+ `tests/test_aw_review.py`, doc stub, README link). In `calculation_and_gui.py` the hard-coded `wall_aw_code_accepted = False` now comes from `aw_review.evaluate`: True only when `ESM_Aw_Review.json` (export folder, or env `OPENSEES_AW_REVIEW`) is a named, dated, noted sign-off matching the Aw-X, Aw-Y and height in use to 1e-6. Default with no file is unchanged (False).

No review file was created by the assistant; the named reviewer writes it with the CLI. No Aw, period or force value changed. ESM stays comparison-only for H = 95 m (NBC 105 3.2.1). Solver/GUI not run here; 170 equivalent_static tests pass.
