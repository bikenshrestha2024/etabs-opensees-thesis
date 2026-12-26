# Signed transfer through DKGQ floors

[Code](../../../../components/nbc105/slab550_path.py) · [Method and comparison](../../../validation/SLAB550_PATH.md) · [Tests](../../tests/test_slab550_path.py.md)

Use the project Python environment with `python -m components.nbc105.slab550_path ../outputs/Common550_CHS406x20_P36 ../outputs/Slab_Transfer_550/Path`. The sibling `Loads` folder must hold the seven positive-downward nodal CSVs. Each layout runs sequentially in its own interpreter with single-thread math libraries. The temporary model input copy uses that layout's original OpenSees runtime. The source folder receives no analysis outputs.

Use `--tables-only` to summarize already solved response snapshots. Restrict with `--layouts M1` for a single layout. Multi-layout reports include signed reactions, support totals, first receiver and interface shares, and superposition differences.
