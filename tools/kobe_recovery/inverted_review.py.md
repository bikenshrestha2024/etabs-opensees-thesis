# Inverted V study in the GUI

After [selection](inverted_design.py.md) and [individual demand checks](inverted_demands.py.md), run from One_Metre with the reviewed checkout on PYTHONPATH.

```powershell
python -B -m tools.kobe_recovery.diagonal_view
python -B -m tools.kobe_recovery.inverted_review
python -B -m tools.kobe_recovery.nodal_review
python -B -m tools.kobe_recovery.stress_review Joint_Review/Consistency
```

Choose **FVD sizing and joints** in the [live monitor](stress_tab.py.md). The [report](inverted_review.py) links both Studio entry points through [the stress review](stress_review.py.md). All artifacts remain private. Optional Joint_Kobe.xlsx and Joint_Kobe.docx appear beside the report. Repeat publication after refreshing a local history or adding a report.

Use the selector for each model, assignment and output axis. The plots show 4095 matching samples from 0 to 40.94 s. [M0, M1, M3 and M5](layout_screen.py.md) are reduced elastic references. The new M2, M4 and M6 results have nonlinear Maxwell devices on an elastic modal structure. The curves include inertial and damping effects. Use the member responses to identify yielding and integrate signed work on a conjugate pair of local actions and deformations.

Use [the corrected 7 s checks](refined_inverted.py.md) for 462 and 710 and [joint transfer](attachment_path.py.md) for the connections. Earlier subassembly histories applied a second live-load factor and are excluded. Gravity checks cover the openings, all walls, then the whole tower. [Repeatability and conditioning](phase_tangent.py.md) are separate checks. The full towers in both orientations have only three audited 10 ms steps. Hold the 14 Kobe nonlinear histories pending the high-drift, calibration and capacity checks listed in [joint review](apex_capacity.py.md). The GUI cannot authorize design use.
