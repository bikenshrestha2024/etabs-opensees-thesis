# Joint study dashboard and reproducible run entry point

[Source](../../../../components/nbc105/p28_joint_report.py) · [Study and limitations](../../../validation/P28_JOINT.md) · [Tests](../../../../tests/test_p28_joint.py)

The CLI and Tk panel validate a completed matching P28 baseline and create isolated timestamped folders. The study checks 25 layout and stiffness sets. The two extra crossed combinations isolate the stiffness effects at M1 and M6. Preserve the same cut, component and load pair in each difference of differences. Publishing requires a complete beam schedule comparison and verified IFC manifest. Only local reports sealed against the baseline, all model and configuration hashes and reinforcement can be opened in the GUI.

Use the shared P28 panel in the main GUI or either Studio. The solver route uses OpenSeesPy only. Results are a research comparison. No time histories run and no source model is changed.
