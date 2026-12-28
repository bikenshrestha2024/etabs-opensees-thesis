# Comparing R84 member forces

[Source](../../../../components/nbc105/p28_force_alignment.py) · [Worked examples](../../../validation/P28_MOVE.md)

The P28 comparison calls `build` after reconstructing the material cards. It reads each saved frame and wall recorder once per combination and retains one layout, member family and method at a time. The checks preserve the original precision and case names. A tie is valid when the reported case attains the same extreme. Columns include the end or strip station, state and component. CQC envelopes cannot supply simultaneous actions.

`matched` filters earlier elastic schedules using the exact design and model hashes for the material cards. It requires one eight-pair XY batch at 5% for each layout and checks matching design receipts on R84 history attempts. Inspect the individual record maxima alongside the averaged uses. No transient analysis starts here.

Run `python -m pytest tests/test_p28_force_alignment.py`. Missing source cases, duplicate stations, reordered channels or a changed design must be investigated before comparing.

The common design trace checks all member counts, 25 reported combination groups and the seven RC design digests. Hoop_limits.csv uses the same strength function as the history reader. It also reconstructs the earlier depth error for comparison. Separate_flags.csv stores common Annex B and IS exceptions once.

Whole_face.csv uses the current nonlinear deformation limit on saved R84 peak shortening. A common clear length is essential when selecting a peak across legs. Unequal lengths require independent leg histories. The rib-only and free-face values remain sensitivity results.
