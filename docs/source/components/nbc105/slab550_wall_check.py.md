# Verify the wall weight and stiffness independently

[Code](../../../../components/nbc105/slab550_wall_check.py) · [Results and assumptions](../../../validation/SLAB550_WALL_CHECK.md) · [Tests](../../tests/test_slab550_wall_check.py.md)

Run `python -m components.nbc105.slab550_wall_check ../outputs/Common550_CHS406x20_P36 ../outputs/Slab_Transfer_550/WallCheck` from the project environment. Use a fresh output directory when checking a new runtime to retain the earlier comparison. Pass `--layouts M1` to limit the builds. The worker stages disposable copies of the exported inputs, then uses the source runtime to build both elastic states with bytecode writes disabled. It observes live shell definitions and node masses. It makes no load or stiffness correction.

Read all four status columns in the CSV. A successful audit run only means the measurements were recorded. Detected double deductions also return a nonzero exit code. New element formulations, changes in physical thickness or a different plate topology require a corresponding review of the measurement method.
