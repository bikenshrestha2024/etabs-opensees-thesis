# Window of the 28 mm plate study

[Source](../../../../components/ui/p28_panel.py) · [Tests](../../../../tests/test_p28_panel_joint.py) · [Methods, values and limits](../../../validation/P28_LINEAR.md)

`open_panel` opens the comparison of a saved case in its own process and `show` builds the window. It reads results and can start the linear study. It never starts an earthquake run.

See [the rib-free trial](../../../validation/CHS457.md) for the shared solver, independent verification and GUI access.

[CHS457 detail trials](../../../validation/CHS457_DETAIL.md) share the seven-layout dashboard and optional foundation overlay. Select the trial separately from the active R84 history. The trial leaves the solver and the saved load cases unchanged.

[CHS457 reruns](../../../validation/CHS457_RECHECK.md) distinguish M45 and the net M60 wall trial. The domain card applies only to plated walls. The review geometry and the solver receipts are checked separately.

The M45 storey button shares the validated CHS457 report with both Studio panels. The M60 button selects the independent wall trial.

Added a separate CHS406 window for the confirmed net study and its linked views. See [CHS406](../../../validation/CHS406.md).
