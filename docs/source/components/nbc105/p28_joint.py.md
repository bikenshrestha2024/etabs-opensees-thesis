# Joint study solver queue and shared apex actions

[Source](../../../../components/nbc105/p28_joint.py) · [Study and limitations](../../../validation/P28_JOINT.md) · [Tests](../../../../tests/test_p28_joint.py)

Runs the two main stiffness brackets on seven models and the crossed brackets on M1 and M6. Each force job uses a separate interpreter. The direct runner authenticates the standalone Python source, reinstalls the trial after each domain rebuild and keeps current mass, node tags, element tags, end releases and geometry. Equal elastic end springs give the equivalent axial factor. End travel is single-end elastic travel. Only paired ESM signs are concurrent at a common apex. A sum of spectral magnitudes is a bound.

Use the shared P28 panel in the main GUI or either Studio. The solver route uses OpenSeesPy only. Results are a research comparison. No time histories run and no source model is changed.
