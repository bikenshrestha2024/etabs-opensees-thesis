# Record 2026-12-10: Aw acceptance statement (user)

Editor: Claude Code (Claude Sonnet 5.5 session label; observed model UNKNOWN).

The thesis author states in chat that the wall areas Aw-X = 2.07317452 m2 and Aw-Y = 2.20308033 m2 (reviewed 2x12 m X walls, H = 95 m) are code accepted for NBC 105. This is recorded here as the author's statement only.

Code NOT changed: `components/equivalent_static/calculation_and_gui.py` still writes `wall_aw_code_accepted = False` unconditionally (line ~2252), and no reviewer/evidence input exists to set it. Flipping it would need a named-reviewer input with source evidence, as done for `weight_reviewed`. Until then ESM outputs keep the "not code-accepted" label. ESM remains comparison only for H = 95 m (NBC 105 3.2.1).
