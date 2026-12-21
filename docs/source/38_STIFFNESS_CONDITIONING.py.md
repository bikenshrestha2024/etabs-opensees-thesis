# 38_STIFFNESS_CONDITIONING.py

[`38_STIFFNESS_CONDITIONING.py`](../../38_STIFFNESS_CONDITIONING.py) is the numbered launcher for the
ill-conditioning check. It builds the main model from an assembled export (`--export`) or reads a saved matrix
(`--matrix` with `--out`), runs
[`stiffness_conditioning.analyse`](components/validation/stiffness_conditioning.py.md) and writes the Word, Excel,
PNG, CSV and JSON outputs. A run under an export is recorded as `COMPLETED_SOLVER_ONLY`; that status says the
diagnostic finished, not that the model is accepted. Guide: [STIFFNESS_CONDITIONING.md](../programs/STIFFNESS_CONDITIONING.md).
