# Non-overlapping P28 recorder audit

[Source](../../../../components/nbc105/p28_channels.py) · [Study and limitations](../../../validation/P28_DETAIL.md) · [Tests](../../../../tests/test_p28_detail.py)

Read direct arrays with NumPy object loading disabled. Sort by element identity when needed and carry whole end vectors with the tags. Reject duplicate elements, missing cases, incompatible widths and nonfinite responses. Export hashes and signed static displacement, rotation, force and moment maxima. MRSM element forces use CQC magnitudes. Use the original simultaneous vectors in member design.

Use the shared P28 panel in the main GUI or either Studio. The solver route uses OpenSeesPy only. Results are a research comparison. No time histories run and no source model is changed.
