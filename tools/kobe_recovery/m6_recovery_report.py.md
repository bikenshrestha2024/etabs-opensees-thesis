# Local recovery evidence

The optional Recovery worksheet, joint review and final page of the M6 note collect the [slab controls](m6_slab_patch.py.md), [independent acceleration test](m6_jump_trial.py.md) and [time integration comparison](m6_jambs.py.md). Stage this helper alongside m6_joint_report.py. Existing reports with none of the new controls remain readable. When all three are present the reader checks file digests, model identity, clock agreement, material selection and matched time windows before presenting the comparisons.

The regular patch adds two edge points. Use work-equivalent reactions including the projection of those points back to the six original controls. For the perimeter trial at 24706 this gives 24.935 kN at 1 mm imposed lift, compared with 28.543 kN for the three-panel patch. The local rotation differs even though both transfer the load. The data cannot establish that the replaced mesh would resolve convergence.

The direct acceleration correction at 2.59 s and the alternate integrator each failed at least one control. Neither change is applied to the building. Keep the bare and fitted matrix trials in their separate result directories. See [wall 405](m6_wall405_replay.py.md) for the three signed matches from the revised building.
