# 41_STOREY_STIFFNESS.py

[`41_STOREY_STIFFNESS.py`](../../41_STOREY_STIFFNESS.py) is the numbered launcher for the storey stiffness profile and
the NBC 105:2025 §5.4.1.2 soft-storey screen. With `--export` it runs the existing
`irregularity_review.run_model_review` and screens its SLS and ULS profiles. With `--table` it reads a storey table,
for example launcher 40's `Storey_Response.csv`. Both routes use
[`storey_stiffness_profile.screen`](components/validation/storey_stiffness_profile.py.md) and
[`storey_stiffness_report.publish`](components/validation/storey_stiffness_report.py.md). A run under an export is
recorded as `COMPLETED_SOLVER_ONLY`. Guide: [STOREY_STIFFNESS.md](../programs/STOREY_STIFFNESS.md).

With `--export` it also writes `Stiffness_Basis.xlsx` and `Stiffness_Basis.docx` through
[`stiffness_basis_report`](components/validation/stiffness_basis_report.py.md). They show how the stiffness is calculated,
with formulas, clauses and sources.
