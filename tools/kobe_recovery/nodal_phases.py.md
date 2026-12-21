# M6 opening, wall and complete tower node checks

The new --inverted default is InvertedCommon. The [three-stage condition check](phase_tangent.py.md) reads these exact saved matrices after the common XY and YX tower tests.

[Implementation](nodal_phases.py) · [Tests](../../tests/test_nodal_phases.py) · [Device layouts](nodal_devices.py.md) · [Same-state stresses](nodal_refresh.py.md)

## Reproduce in a fresh worker

Start in the private `One_Metre` folder. Follow the [isolated solver instructions](wall_runtime.py.md) to verify the binaries and prepare the PowerShell argument array `$runtime`, pinned worker, checkout and Python environment. The two steps are separate so the large native domain can be discarded before inspecting the frozen files. Use a fresh study name for each capture. Keep all generated data private.

```powershell
python @runtime nodal_phases capture --name Refresh
python -B -m tools.kobe_recovery.nodal_phases audit --name Refresh
python @runtime nodal_phases capture --name Selected --selected
python -B -m tools.kobe_recovery.nodal_phases audit --name Selected
python @runtime nodal_phases capture --inverted
python -B -m tools.kobe_recovery.nodal_phases audit --inverted
```

Run the pair for the desired study. The first pair preserves the reference assignment. The second requires a [diagonal schedule](diagonal_select.py) in `Layouts_Study/Diagonal/Selected/M6.json`. The third uses the [inverted-V schedule](inverted_design.py) in `Layouts_Study/Common/Selected/M6.json` and writes to `Inverted`. Use `--inverted` on both commands. A separate repeat can use `--name Inverted2` on both. The [bounded tower pilot](tower_steps.py.md) reads the original `Inverted` output. The earlier private `Audit` run recorded the node balance and stiffness before the stress observer was added. Its results stay separate.

Each study writes to `Joint_Review/Consistency/NodePhases/<name>`. The [native builder](layout_native.py.md) assembles a fitted trial tower with shared coupling nodes. [Material checks](m6_fitted_sections.py.md) include 16 compression coupons and the M45 cube to 36 MPa unconfined cylinder assumption. The worker reads the registered XY motion only to verify the pinned input. It applies no earthquake, invokes no transient integrator and carries no dynamic history forward. It solves the configured seismic preload with five nominal steps and the existing adaptive Newton controls. `Capture.json` records the actual solver, model, source hashes, load factors, contacts, material and gravity results. The reference assignment uses dead loads at 1.0, applicable live at 0.3 and roof live at zero. The separate full 1D+1L ETABS gravity benchmark remains open.

## Read the evidence

The audit checks the capture digests, then compares active tags, ordered endpoints, coordinates and incidence against the [reconstructed Direct pair](m6_joint_audit.py.md). It checks the [actual transfer and source files](m6_connectivity.py.md) before interpreting responses. The active schedule overrides only the declared FVD host entries. In the inverted-V study, the `FVD` column identifies two device tags at each of the 20 existing upper midpoints. The audit checks the complete upper beam spans and the distinct lower joints identified in [the adapter receipt](nodal_devices.py.md). Set `M6_INVERTED_ROOT` to the absolute private `Joint_Review/Consistency` directory and run `python -B -m pytest -q tests/test_nodal_phases.py` from the checkout to check the saved preload without launching a solver.

1. `1_Openings.csv` covers each opening's ten header stations, including separate coincident spring nodes, plus the lower jambs and existing sill. It checks continuous shell edges along each lower jamb and elevated floor edge. It inserts no synthetic edge across the ground-level void. It checks the actual beam halves, six transfer arms, signed spring shear against both ends, slip against relative UZ and positive spring tangent at gravity.
2. `2_Walls.csv` covers every corner of every retained wall panel, including shared floors, supports and all generated base stations. Each node appears once in a phase even if multiple panels share it.
3. `3_Building.csv` includes every native node and all diaphragm masters. The three phase populations overlap. Their counts must never be added together.

Each file stores coordinates in metres, native fixed and constrained DOF numbers, retained node, incident elements, vertical foot where applicable, signed displacement or rotation in m or rad and signed force or moment in kN or kN m. The corresponding JSON gives peak components, locations, counts, failures and CSV digest. `Report.json` requires all three stages and complete coverage of the independent equations. A nonzero count of screening flags returns a nonzero exit code. Missing source identities, broken inventories or an invalid native capture can abort the audit before a report. Preserve the traceback and use a new destination.

## Interpret forces and stiffness

For each joint, sum global element end actions and subtract the six factored source load components. Compare the result with the native reaction and the source loads with native applied loads. Free equations are checked separately. The numerical screens inherit the [local cut comparison](m6_joint_equilibrium.py.md) limits of 0.0001 kN and 0.001 kN m. Signed reactions on tied and restrained components may be nonzero.

The [constraint transformation](nodal_sources.md) places local slave equations first. The worker checks actual masks and parent equation numbers. It checks local UZ, RX and RY on a floor slave. UX, UY and RZ contributions accumulate on the diaphragm master by virtual work, including the plan lever arm in the RZ equation. The kinematic comparison uses 1e−10 in m or rad. At the base the current study has 32 fixed supports and 23 generated stations. The 44 archived points belong to another mesh. Each generated station follows its fixed first anchor. Recovery maps its six-component action onto both anchors with the transpose of the recorded interpolation operators. `base_cut` compares before and after recovery at the global origin in Fx, Fy, Fz, Mx, My, Mz order.

The [PythonSparse solver](../../docs/source/components/shared/eigen_solver.py.md) exports the gravity tangent and mass matrices while solving a single eigenpair. Equation numbers and displacements must stay identical. Each owned equation receives the corresponding transformed diagonal `K_*`, in kN/m or kN m/rad. Ranges compare like DOFs and store each extreme as a value and node pair. Constrained components are blank. A diagonal is the response with other independent coordinates held fixed. Its variation does not measure global matrix conditioning, condensed point flexibility or post-yield stability.

The [refresh channels](nodal_refresh.py.md) preserve missing data as blanks and keep observed zero changes distinct. Reassembly at rest cannot establish strong-motion robustness. Source rigid end offsets, hardware and connection properties, EDB identity, pointwise ETABS reactions, experimental validation and code acceptance remain unverified.
