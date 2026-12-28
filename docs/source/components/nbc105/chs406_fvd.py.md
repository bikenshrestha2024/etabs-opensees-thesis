# CHS406 net M45 fluid viscous dampers

[Source](../../../../components/nbc105/chs406_fvd.py) · [Validation](../../../validation/CHS406_FVD.md) · [Tests](../../../../tests/test_chs406_fvd.py)

Run `modal_basis(root, study, name)` in a separate process for each CHS406 layout. The function compiles the pinned runner, applies the same net wall and active CHS changes as the linear analysis, verifies the ULS preload and extracts 96 mass-normalized modes. Its scratch folder is `study/FVD_Work/name`. An independent comparison against the 40 recorded modes and the linear model identity is mandatory before publication.

Call `build(root, study)` afterward. It reads eight motion pairs from the M0 registry, reuses a reduced response only for matching inputs and solver source, checks the critical cases again at a smaller time step, then writes CSVs under `study/FVD`. The returned list contains per-layout rating comparisons for M2, M4 and M6. A positive result is limited to screening the proposed fluid viscous damper. Confirm complete structural response separately.
