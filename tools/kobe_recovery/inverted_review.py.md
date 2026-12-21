# Inverted V study in the GUI

The sizing and joint reports use the same opening, wall and building tables. They check the recorded schedule, capture, phase files, per-channel counts and the original diagonal stiffness extrema. The [preload energy screen](phase_tangent.py.md) shows dimensionless shifted pivots and relative factor errors when available. Dashes indicate older evidence. See [the direct M6 pilot](phase_pilot.py.md) for the longer time histories and the scope of each measurement.

Follow **4860 and stiffness** for the [boundary motion study](interface_review.py.md),
including the signed difference that remains when the beam can deflect.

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

## Connection discrepancy

The corrected 0.625 ms storey 13 check uses the same M6 C = 5200 and the same 701 output times from 0 through 7 s as the modal screen. At node 4860, the peak absolute vertical force from the pair was 890.70 kN locally versus 335.79 kN modal in XY and 503.96 versus 341.91 kN in YX. The respective XY single-leg peaks on that window were only 1220.9 and 1215.5 kN locally versus 1701.8 and 1728.9 kN modal. Thus the largest individual axial force alone cannot determine the joint action. For two equal inclinations the vertical action on the upper joint is −3.8 / hypot(3, 3.8) times the sum of the instantaneous signed leg forces. The simultaneous sum can increase as the individual peaks decrease. The sign for the resisting force on the element is opposite.

No extrapolation from this imposed floor motion to every beam or to full tower demand is justified. Review the relative vertical motion of the legs, modal truncation, local restraint, damping, slab and surrounding-storey participation with a direct nonlinear history. The [attachment balance](attachment_path.py.md) is a check on the numerical result, separate from validation of the physical boundary. Full connection qualification remains open.
