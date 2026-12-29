# Review 34 verification

Run `python -B docs/validation/20261229_REVIEW34/verify34.py` from the project root. This verifies the [published review](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_34/README.md) and the traces without starting any solver. Keep assertions enabled. Readback.csv links the four additional P36 runs to their twelve independently streamed assets. The ZIP and Office files remain in the GitHub release.

Window 38 arrived after the Office snapshot. Readback38.csv verifies the M2 Chi-Chi YX release assets against publisher commit 8cad0fe4. Its member checks belong in the next review.

The archived acquisition scripts describe the private workspace sequence. Study34 extended the Study22/P36 baseline of 33 through window 35. It reused the unchanged assembler, member checks and beam recorder reader from the baseline and the earlier wall tables from Study30. The advance.py postprocessor added window 36 in Study34B and window 37 in Study34C. Do not repeat those operations on the existing folders. review34.py rechecks the private files with a separate destination. The 21-profile input for collect.py is ../outputs/Study34C/REVIEW_34. The published IFC.csv includes the seven Trial F exports and is only for reading in Studio.

Preview50 was audited using check_layouts.py and the repository wall recovery tool. Use the recorded M3 model and configuration hashes. The Office scripts take the published CSV tables in a sibling Release directory. The public tables and evidence omit the private case exports. Preserve the model identity and research limitations in every derived use.
