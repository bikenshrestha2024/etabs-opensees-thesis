# Scripts of the 2026-12-22 component-transfer and solver checks

Run from any folder. `<export>` is a project made by `tools/rebuild_saved_project.py`; `<out>` is an empty folder.

| Script | What it does | Time (V156) |
|---|---|---|
| `esm_case.py <export> <out>` | writes the ESM X+ case script of the converter; run that script to get the ESM tables | 1 s + 2.5 min |
| `mrsm_run.py <export> <out>` | runs the six MRSM cases | 2.4 min |
| `compare_runs.py <old out> <new out>` | largest relative difference of every CSV column of two runs | seconds |
| `mode_count.py <..._Modal_Component_Values.npz>` | CQC of the first n modes against all modes | seconds |
| `base_support_share.py <export> PHYSICAL_32\|SOURCE_76\|LINE [1\|2\|12]` | wall share of the storey shear for three base conditions | 30–100 s |
| `hinge_lintels_against_launcher44.py <export>` | coupling-beam table against launcher 44 with TBI hinges | 1 min |

Results: `docs/validation/20261222_COMPONENT_LOAD_TRANSFER_V156.md` and
`docs/validation/20261222_LINEAR_SOLVER_SPEED_AND_TOLERANCE.md`.
