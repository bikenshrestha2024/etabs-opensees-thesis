# Saved history inventory and material event checks

[Source](../../../../components/nbc105/p28_run_index.py) · [Study and limitations](../../../validation/P28_DETAIL.md) · [Tests](../../../../tests/test_p28_detail.py)

Read local study manifests and classify by completion gate, duration and recorded start. Keep archived standalone summaries separate. P28 comparisons verify solver, reinforcement and record provenance, including split Apex zones. Check member and fibre identities, disjoint wall core and cover samples, coupling hinges and both final frame ends. Strain and rotation ratios are dimensionless, rotations in radians, time in seconds. A yielded hinge does not demonstrate strength loss.

Use the shared P28 panel in the main GUI or either Studio. The solver route uses OpenSeesPy only. Results are a research comparison. No time histories run and no source model is changed.
