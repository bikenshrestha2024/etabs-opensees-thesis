# Native Taylor FVD research prefix

Run from the repository root with a clean converted building, a completed Taylor sizing workbook and the two registered components in A/B order. Use `--check-only` to inspect the inputs before creating a case. Set the diagnostic duration to a positive, sample-aligned prefix of at most one second. Repeat in a fresh destination for the swapped orientation.

```powershell
python -m components.nonlinear_time_history.taylor_native_research CLEAN_EXPORT SIZED.xlsx MATCHED_A.txt MATCHED_B.txt RESEARCH_XY --orientation XY --duration-s 0.25
```

The runner binds the workbook to 40 unique brace segments and checks all native endpoints before replacing elements. It copies the exact source files into its output directory and rebuilds the elastic 3D assembly with the 32 physical supports and configured seismic preload. The native `ViscousDamper` links act along the original brace chords. It freezes converged gravity, then applies the registered accelerations in both horizontal directions using Newmark integration. This diagnostic isolates the links' dissipation with no proportional structural damping. The signed initial earthquake P-Delta cases, detailed connection geometry and physical device qualification require separate verification. The design-run engineering review gate is unchanged.

`Native_Trial_Summary.json` records the workbook, model and motion fingerprints, accepted steps, status and peak native force. `Native_Device_History.csv` retains native basic force and axis-relative kinematics at each accepted step. `Native_Link_Demands.csv` summarizes those measurements within the recorded prefix. A successful trial requires a finite change in force from the frozen gravity state on every device. Report these data as a native research prefix when comparing them with full-record reduced-order demands.

[OpenSees Maxwell material](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html) · [Taylor case workflow](taylor_case.py.md) · [Device recorder](device_recording.py.md)
