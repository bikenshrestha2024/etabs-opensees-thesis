# M6 Kobe committed histories

From the checkout root, use a case folder containing `Progress.json` and the native histories. These PowerShell commands write JSON to stdout.

```powershell
$root = '../outputs/Export5_Full_Core_5s/SoilC_20261219_5s/One_Metre/M6_Edge_Kobe'
python -B tools/kobe_recovery/m6_committed_summary.py "$root/XY_02"
python -B tools/kobe_recovery/m6_committed_summary.py "$root/YX"
python -B tools/kobe_recovery/m6_committed_summary.py "$root/Load_Path/SharedPair/XY" --end 2.80
python -B tools/kobe_recovery/m6_committed_summary.py "$root/Load_Path/Step_Trials/Direct/XY"
python -B tools/kobe_recovery/m6_committed_summary.py "$root/Load_Path/Step_Trials/Direct/YX"
```

Use `--out new.json` for a new file. Existing files are protected. The script uses the Python standard library and the adjacent `m6_step_compare.py`. It never starts or updates a solver.

The reader takes one progress snapshot and checks the assembly, demand digest, device assignment and trial settings. It streams committed iterations, ground, building, devices, wall and equilibrium gauges, and accepted energy. It checks every substep and reports peaks through the latest complete 10 ms boundary at or before the receipt. With an unfinished tail it rescans only through the last complete boundary, marking `incomplete_tail`. An explicit `--end` requires that exact positive grid boundary. A missing first boundary, clock mismatch, duplicate tag or nonfinite response fails the scan.

* `receipt` gives cumulative dynamic elapsed time at the snapshot, even when selecting an earlier interval. Wall seconds per increment exclude the initial state from the count. Wall seconds per 10 ms equal `elapsed_dynamic_s / (100 × accepted_s)`. Compare matched intervals under similar machine load before inferring speed changes.
* `scope` preserves the recorded attachment, wall law override, recovery policy and hashes. Earlier original assemblies have no attachment field. Distinct assemblies, orientations and overrides can have different responses. `step_trial` identifies a trial. The baseline uses a tolerance of 1e-8 and a limit of 48 iterations.
* `wall_405` reports the signed largest absolute strain across two jambs and five rows and the signed largest absolute bottom cut Fz. `devices` gives each of 40 native tags and `fvd` gives the governing tag and time independently for each signed peak. Piston travel in mm equals `1000 × (relative_displacement_m − signed_force_kN / K)`, where K is the assigned group stiffness in kN/m. Native sign conventions remain unverified.
* `residual` gives assembled peak component magnitudes. Signed components, owning nodes and degrees of freedom appear only where recorded. `energy.gap_kJ` uses input plus gravity work minus the recorded sum. `energy.gap_to_peak_input` divides the largest absolute gap by the largest absolute input over the prefix. A zero denominator yields null. `peak_error_pct_of_peak_input` expresses this ratio as a percentage. `energy.relative_error` is the peak of the recorder's own relative error, which may be large early when input energy is small.

All results are diagnostic. Convergence, residuals and energy closure alone do not establish engineering acceptance, device qualification or completion of the 40.94 s record.

Run `python -B -m pytest -q -p no:cacheprovider tests/test_m6_committed_summary.py tests/test_m6_step_compare.py` for synthetic checks.

## Check device work

The reader integrates each link's signed basic force against its relative displacement by the trapezoidal rule, including cutbacks. `energy.integrated_device_kJ` is the accumulated sum, `energy.device_kJ` is the native value at the same endpoint and `energy.device_work_difference_kJ` locates the peak signed difference. Gross link work includes recoverable spring energy. Agreement checks consistency of the recorded signals and does not independently verify the constitutive law.
