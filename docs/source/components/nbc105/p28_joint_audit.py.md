# Independent static capture and signed steel and RC wall cuts

[Source](../../../../components/nbc105/p28_joint_audit.py) · [Study and limitations](../../../validation/P28_JOINT.md) · [Tests](../../../../tests/test_p28_joint.py)

Checks model and input hashes, field widths, direct replay outputs, signed initial factors and response spectrum scaling. At the bottom edge of each pier the global force vector is summed in the wall axis with unique tag and component indices. Steel and concrete must both cover the same contiguous interval. Take concrete from the steel-governing ESM capture. Preserve signs. The transfer projection uses the linear panel response for the matching grid. Individual stud forces were estimated in separate local models.

Use the shared P28 panel in the main GUI or either Studio. The solver route uses OpenSeesPy only. Results are a research comparison. No time histories run and no source model is changed.
