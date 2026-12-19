# Native Taylor FVD research prefix

Run from the repository root with a clean converted building, a completed Taylor sizing workbook and the two registered components in A/B order. Use `--check-only` to inspect the inputs before creating a case. Set the diagnostic duration to a positive, sample-aligned prefix of at most one second. Repeat in a fresh destination for the swapped orientation.

```powershell
python -m components.nonlinear_time_history.taylor_native_research CLEAN_EXPORT SIZED.xlsx MATCHED_A.txt MATCHED_B.txt RESEARCH_XY --orientation XY --duration-s 0.25
```

The runner binds the workbook to the selected layout's unique brace segments and checks all native endpoints before replacing elements. It copies the exact source files into its output directory and rebuilds the elastic 3D assembly with the 32 physical supports and configured seismic preload. The native `ViscousDamper` links act along the original brace chords. It freezes converged gravity, then applies the registered accelerations in both horizontal directions using Newmark integration. This diagnostic isolates the links' dissipation with no proportional structural damping. The signed initial earthquake P-Delta cases, detailed connection geometry and physical device qualification require separate verification. The design-run engineering review gate is unchanged.

`Native_Trial_Summary.json` records the workbook, model and motion fingerprints, accepted steps, status and peak native force. `Native_Device_History.csv` retains native basic force and axis-relative kinematics at each accepted step. `Native_Link_Demands.csv` summarizes those measurements within the recorded prefix. A successful trial requires a finite change in force from the frozen gravity state on every device. Report these data as a native research prefix when comparing them with full-record reduced-order demands.

M2 uses all 20 outrigger diagonals without a belt or cap. It maps the eight X positions one bay inward and keeps the twelve Y positions. M4 uses the original twenty positions at the outrigger storey. M6 also includes the twenty cap positions. The [geometry check](../sections/fvd_placement.py.md) resolves actual source objects, endpoints and solver tags for each assembly. Incomplete assignments stop the trial before replacement. The four conventional layouts use zero devices in the comparison and cannot run the Taylor device trial.

## Comparing the seven saved outrigger layouts

1. Load each layout's frozen conversion and verify its physical support tags, frame and wall definitions, nodal mass, seismic gravity and assigned device inventory. An elastic native spectrum solve can provide layout-specific coupling-beam demands when the underlying frame geometry changes.
2. Use fresh XY and YX attempts on each layout. Keep the registered acceleration pair, convergence tolerance, local mesh settings and diagnostic end time common. A historical accepted-step sequence can be replayed only in the matching assembly with its original preload, mass, damping, input motion and device assignment.
3. Record accepted time and the selected solver and step size. Archive displacement-test history, assembled residuals, wall forces and strains, slab transfer, hinge response, storey drift, device force and stroke, and structural, damping and input work. Compare local refinements and time steps over their common accepted interval.
4. Independently verify support and diaphragm equations, releases and connection geometry. Check cyclic component behavior and Maxwell rollback evidence before changing the corresponding properties. Verify gravity-loaded periods, reaction totals, damping and input orientation before interpreting a solver comparison.
5. Register terminal receipts with the owning model and keep earlier attempts available. A missing recent heartbeat calls for a worker and output check. Report capacity constraints separately from solver rejections. Estimate finish time from accepted increments and display it through the [linked progress receipt](../ui/opensees_studio_runs.py.md).

[OpenSees ASDShellQ4](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ASDShellQ4.html) · [OpenSees Newton line search](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/NewtonLineSearch.html) · [OpenSees UniformExcitation](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html)

[OpenSees Maxwell material](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html) · [Taylor case workflow](taylor_case.py.md) · [Device recorder](device_recording.py.md)
