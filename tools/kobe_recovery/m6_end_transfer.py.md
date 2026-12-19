# End forces at the 16 monitored M6 joints

[m6_end_transfer.py](m6_end_transfer.py) reads the shared-node result files from a single XY or YX orientation. It uses existing recorder output only. No model is constructed and no solver is launched.

## Run from the repository root

Set `M6_OPENING_ROOT` to the private `M6_Edge_Kobe` directory. The optional `--through` argument selects the last committed time to include. Omit it to take the available committed prefix. If the writer is flushing a step, use the preceding complete time or rerun after the flush.

```powershell
python -B tools/kobe_recovery/m6_end_transfer.py "$env:M6_OPENING_ROOT/Load_Path/SharedPair/XY" --through 0.47
python -B -m pytest -p no:cacheprovider -q tests/test_m6_end_transfer.py
```

Each snapshot goes to a new `Load_Path/End_Transfer/<orientation>_<step count>` folder. Reusing an existing output folder is rejected. The summary records the original CSV prefix byte counts and SHA-256 digests, so subsequent appends can be distinguished from changes to the reviewed steps. It also records source model, element map, assignment, demand, gauge and result digests.

## Evidence and signs

The [joint recorder](m6_joint_checks.py) reads six global **resisting** components from each incident element at a monitored node. The audit rebuilds each incident set from the staged model, the native element map and the two-half header connectivity. It compares all 16 monitored nodes, all incident tags and each source ID at every reviewed time. The applicable analysis uses kN, m, s and metric tonnes. The moment components are about the recorded node in kN m.

The [device recorder](../../components/nonlinear_time_history/device_recording.py) obtains the axial scalar from `basicForce`. The [link constructor](../../components/sections/devices.py) orients local x along the original i-to-j chord. For signed axial force q in kN, let e = (xj − xi) / ‖xj − xi‖ using all three coordinates. The global resisting vectors are −q e at i and +q e at j. Their nodal moments are zero. The force exerted by the element on a free joint has the opposite sign to the recorded resisting vector.

Node 2434 is on floor 24 at (18, 12, 91.2) m. Links 104963 and 104973 both have their i end there. Their chord vectors are (6, 0, 3.8) and (0, 6, 3.8) m respectively. Among the monitored nodes, only 2434 has damper attachments. The element magnitudes derive from the recorded native basic force, independently projected into global coordinates. This confirms the local-to-global mapping of the sampled forces. It leaves the raw recorder's `UNVERIFIED` and `DEMAND_ONLY` metadata untouched.

Additional checks compare the sign of hinge 474 at i against its separately recorded j-end shear, verify that each floor master's absolute acceleration equals relative acceleration plus ground acceleration, and check the trapezoidal relation between displacement and velocity over each committed interval. The ground-motion CSV already uses m/s². The audit integrates mean axial force times relative displacement increment over all 40 devices, in kN m = kJ, and compares cumulative work to `Accepted_Energy.csv`. This includes possible changes in stored device energy.

## Outputs and limitations

| File | Meaning |
| --- | --- |
| `Summary.json` | Time interval, coverage, maximum discrepancies, damper geometry and digests |
| `Projected_FVD.csv` | Independent projection and observed force vector, signed scalar, zero end moments and component error |
| `Joint_Summary.csv` | Source mass, actual nodal gravity, diaphragm membership, incident counts and component maxima |
| `Joint_Sums.csv` | Raw sums of resisting actions at each step, the difference from nodal gravity in Z and the pre-constraint horizontal excitation −m aᵍ |

For this source-distributed model the ground term is in kN because 1 t × 1 m/s² = 1 kN. The ground term is only one part of the dynamic equation. Element sums exclude inertia, Rayleigh damping and constraint forces. The in-plane translations and RZ of a diaphragm slave share the master equations. A floor centre's absolute acceleration alone cannot provide the slave acceleration during torsion. No local dynamic residual, actual anchorage capacity, damper calibration or full-record acceptance can be inferred from these sums.
