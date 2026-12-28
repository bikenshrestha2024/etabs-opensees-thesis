# Member forces of the stiffness trials

[Source](../../../../components/nbc105/p28_forces.py) · [Methods, values and limits](../../../validation/P28_LINEAR.md)

Compares M1 and M6 in the brace and plate stiffness trials with the P28 baseline, always for the same member, section cut, end and load pair. `locate` finds the saved ULS and SLS forces of one trial, `compare` builds the rows and `build` writes the table. Values can come from different load pairs in different rows, so they are never added to a free body.
