# 40_STIFFNESS_SENSITIVITY.py

[`40_STIFFNESS_SENSITIVITY.py`](../../40_STIFFNESS_SENSITIVITY.py) is the numbered launcher for the stiffness
modifier sensitivity study. It builds the main model from an assembled export without preload. It then reads the
as-built modifiers from the model config and runs the NBC 105:2025 Table 3-1 and IS 16700:2023 Table 5 variants,
or the variants in `--variants`, through [`stiffness_sensitivity.run`](components/validation/stiffness_sensitivity.py.md).
Finally it writes the Word, Excel, PNG, CSV and JSON outputs. A run under an export is recorded as
`COMPLETED_SOLVER_ONLY`. Guide: [STIFFNESS_SENSITIVITY.md](../programs/STIFFNESS_SENSITIVITY.md).
