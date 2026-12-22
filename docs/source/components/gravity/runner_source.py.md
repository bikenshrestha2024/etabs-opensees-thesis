# components/gravity/runner_source.py

`runner_source(model_script, result_path, support_nodes, applied_kN, nsteps, profile, native_edges=False)` returns the text of the generated gravity runner. Moved out of `gui_and_reports.py` (still importable there as `_runner_source`) so the direct OpenSees path and the verified-edge CLI use it without importing tkinter or the ETABS-comparison GUI. The script reads only the model folder (model script, its input files and SHA-256 fingerprints); it contains no ETABS access. Behaviour is unchanged from the previous in-GUI function.

## 2026-12-21 — member forces and wall/slab shell forces from every gravity run

The generated gravity runner now also writes, next to `Gravity_Result_V110.json`:

- `Gravity_<profile>_Member_Actions.csv`, `..._Member_Action_Peaks.csv`, `..._Member_Actions_Index.json`: frame axial,
  shear, torsion and moment at five stations (SFD/BMD), from `components/shared/member_actions.py`;
- `Gravity_<profile>_Shell_Actions.csv`, `..._Shell_Actions_Index.json`: wall and slab resultants Nxx, Nyy, Nxy, Mxx,
  Myy, Mxy, Vxz, Vyz per shell, from `components/shared/shell_actions.py`.

The result JSON lists them in `response_files` (and any failure in `response_output_errors`; a failure there does not
fail the gravity solve). The GUI's Studio link (`gravity_result_files`) registers them, so both OpenSees Studio editions
list them with the run. Frame span loads are applied as equivalent nodal forces at element ends, so stations inside an
element interpolate the end forces. No earthquake load is applied in the `GRAVITY_1.0D_1.0L` profile.
V156 run: `docs/validation/20261221_WALL_STIFFNESS_MESH_TORSION_SENSITIVITY.md`.


## 2026-12-22 — component transfer and load path by source

The last block of the runner calls `record_gravity` of [component_transfer.py](../shared/component_transfer.py.md) and adds
its files to `response_files`. An elastic model is solved with `ELASTIC_SOLVER` when its runtime copy has it; older exports
keep UmfPack and Newton.
