# Link verified CHS457 outputs and distinct R84 records to Studio and the GUI

[Code](../../../../components/nbc105/chs457_report.py) · [Regression tests](../../../../tests/test_chs457.py) · [Procedure and bounds](../../../validation/CHS457.md)

The procedure uses the stamped R84 assembly and a separate CHS457 workspace. Reject an altered source or a missing layout. Preserve the existing sections and history records. The default output is a comparison for review.

[CHS457 detail trials](../../../validation/CHS457_DETAIL.md) share the seven-layout dashboard and optional foundation overlay. Select the trial separately from the active R84 history. The trial leaves the solver and the saved load cases unchanged.

[CHS457 reruns](../../../validation/CHS457_RECHECK.md) distinguish M45 and the net M60 wall trial. The domain card applies only to plated walls. The review geometry and the solver receipts are checked separately.

[Common M45 reinforcement](../../../validation/CHS457_BARS.md) has an independent storey selector and separate CSV links. Partial M45 folders block publication.
