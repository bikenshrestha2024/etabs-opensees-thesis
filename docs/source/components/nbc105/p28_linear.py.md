# Member checks with the 28 mm plate

[Source](../../../../components/nbc105/p28_linear.py) · [Methods, values and limits](../../../validation/P28_LINEAR.md)

Checks every beam, column, wall, coupling beam and brace zone of a saved P28 layout for gravity, ESM and MRSM. `schedule` loads a reviewed case and its design, `inspect` runs the checks and `process` writes the tables. The source study is only read.
