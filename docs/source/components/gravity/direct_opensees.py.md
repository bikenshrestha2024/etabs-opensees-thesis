# components/gravity/direct_opensees.py

Direct OpenSees gravity run on an already converted model. No ETABS file, EDB, reaction table or API is read, and no ETABS-comparison or GUI module is imported.

## Use
```
python -m components.gravity.direct_opensees --model-script <folder>/OpenSees_Complete_Gravity_Model.py --support-case PHYSICAL_32 --expect-outrigger-storey 13
```
The GUI exposes the same function in section A of the gravity window ("Run direct OpenSees gravity (no ETABS)"). Section B keeps the ETABS comparison tools.

## Inputs
The converted model folder: model script, `OpenSees_Complete_Model_Data_V118.json`, `OpenSees_Complete_Model_Config_V118.json`, optional export report (assembly errors block the run) and source metadata. Support cases `PHYSICAL_32` (the 32 user-confirmed foundation tags, primary), `SOURCE_76`, `WALL_BASE_97` (diagnostic; the 44 extra mapped points are shear-wall mesh points, not foundations). Profile `GRAVITY_1.0D_1.0L` (default, every assigned dead, live and roof live load at 1.0) or `AS_CONFIGURED` (seismic preload, a different purpose). NBC 105:2025 Table 5-1 seismic weight is not built here.

## Process and output
`prepare_direct_gravity` validates the folder and derives the load total from the model's own unfactored ledger (`apply_gravity_profile`). `run_direct_gravity` writes the shared runner (`runner_source.py`) into a new immutable folder `SOLVER_DIRECT_OPENSEES/<case>/<profile>/<time>` under the model workspace, runs it with the chosen Python, and saves `Direct_OpenSees_Gravity_Summary.json` with status `DIRECT_OPENSEES_NUMERICAL_SOLVE_NOT_COMPARED_WITH_ETABS`, the outrigger-storey identity, applied load, total vertical reaction and global residual. `--expect-outrigger-storey N` refuses a model folder with other outrigger storeys.

ETABS environment variables of the comparison workflow are removed from the child process. A balanced total reaction is not per-joint ETABS equivalence and not engineering acceptance. Comparison with ETABS stays in the ETABS-comparison modules.

## 2026-12-21 — absolute case folder

`run_direct_gravity` resolves `output_root` to an absolute path. The runner starts with its case folder as working
directory, so a relative root was applied twice and the runner script was not found.
