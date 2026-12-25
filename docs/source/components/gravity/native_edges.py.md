# Verified native wall-edge gravity

Module 17 owns the static solve, force recording, result index and ETABS comparison. Its verified wall-edge route uses the same gravity runner, with thin floor shells and explicit equations for the checked wall and slab edges. The case uses the 32 physical foundations and preserves transfer through all 44 wall-base mesh points. It is a 1.0D + 1.0L elastic comparison.

## Inputs and identity

Supply one hash-bound static input archive per refined mesh. Each archive contains the verified native frame and wall model with the refined floor interiors, the model and stiffness configuration, the original source audits, the six-DOF edge operators and the manifest that binds the inputs to the ETABS source EDB. These files are data only. Module 17 verifies the archive members and file digests and recomputes the two interpolation operators for each edge from the staged node coordinates. Intersections may carry distinct verified native equations. A verified archive is required for each new source model or change in the derived assembly.

Use the saved native `1. DL + LL` result extracted from the verified ETABS working copy of the same original EDB. The runner checks the current EDB digest against the saved original digest, the case factors against Dead = 1.0 and Live = 1.0, and the ETABS rows against the saved source IDs, support coordinates, axis basis and vertical total. All three mesh runs use one reference file digest.

The Gravity window resolves `MESH_04_Verified_Edge_Input.zip`, `MESH_08_Verified_Edge_Input.zip`, `MESH_16_Verified_Edge_Input.zip` and `ETABS_NATIVE_FULL_GRAVITY.json` under the selected export’s `02_MODEL/SLAB_LOAD_PATH/VERIFIED_NATIVE_WALL_EDGE/01_INPUTS` directory. An incomplete set opens the file pickers. A source or topology mismatch stops the run. The saved comparison uses the reference and result hashes recorded by that mesh run.

## Solver and outputs

The plan requests `ShellDKGQ` for the gravity floor model and applies each edge relation using `equationConstraint`. The shared gravity stack uses the verified penalty parameters, checks vertical equilibrium, then the native route checks edge displacement compatibility and freezes gravity. The runner verifies all six restraints at each physical support. With zero prescribed support displacement, the signed six-component support action is the negative single-point penalty times the solved support displacement or rotation. [OpenSees equation constraints](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/mp_constraint/equationConstraint.html) · [Penalty handler](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/constraint/PenaltyMethod.html) · [ShellDKGQ](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ShellDKGQ.html)

Each mesh has its own immutable case directory, solver log, input snapshot, standard gravity result, recovered frame and shell end actions and indexed reactions. `ETABS_OpenSees_32_Support_Reactions.csv` gives all six reaction components and signed OpenSees-minus-ETABS differences for each support. The batch summary records the peak and RMS vertical difference, the worst joint, global equilibrium and the maximum per-joint vertical reaction change from the preceding mesh. Gravity equilibrium and refinement results leave ETABS equivalence, seismic mass and nonlinear qualification open.

## 2026-12-06 comparison identity guard

The comparison rejects duplicate physical-support mappings and solved-coordinate rows, absent mapped source joints, nonfinite coordinates or angles, incomplete three-angle axis evidence and nonfinite native vertical totals before publishing comparison rows. Valid source IDs, six-component signs, tolerances and output schema are preserved; no solver, load, restraint, mesh or material changes are made. Isolated local Python replay of the transcribed comparison on a synthetic 32-support fixture rejected 1/8 invalid cases before correction and 8/8 after, with exact valid-output equality. Full production regression and native project verification are separate. See `tests/test_gravity_native_edges.py`.

## 2026-12-09 missing-input recovery

`missing_project_inputs` lists canonical paths. `recover_project_inputs` reuses original reviewed ZIPs or staged directories with their original manifests; it checks every member SHA by streaming, enforces all three mesh sizes and uses the existing project/ETABS reference checks. Existing differing files are refused, and new files are published from a temporary sibling directory by exclusive hard links (same filesystem; NTFS or another hard-link-capable filesystem required). Newly published files are removed on failure; no original bytes are rewritten. The CLI supports recovery-only and the GUI can recover a complete manually selected set before solving. This is a packaging and discovery change, not an edge-equation generator or engineering acceptance. See [Module 17](../../../programs/10_GRAVITY.md) and `tests/test_gravity_native_edges.py`.

## Saved mesh

Derive excluded source nodes from the saved restraint IDs outside the physical supports. Check the identities against the model or transfer plan. The historical point count is descriptive. A change to the mesh still requires its own verified model and results.
