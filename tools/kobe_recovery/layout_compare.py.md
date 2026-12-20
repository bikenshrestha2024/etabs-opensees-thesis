# Matched M6 Kobe pilot diagnostics

Run the [comparison](layout_compare.py) on two directories that each contain `Cube/XY`, `Cube/YX` and the corresponding `Cube/XY_attempts.csv` and `Cube/YX_attempts.csv`. The [native driver](layout_native.py.md) writes separate roots for the adaptive and half-step pilots. A stopped archive can serve as the reference. The command reads saved data only and prints JSON. Keep the report local with its inputs.

```powershell
python -B -m tools.kobe_recovery.layout_compare $referenceRoot $pilotRoot --through 2.52
```

Choose a positive multiple of 0.01 s reached by all four workers. Both input roots must share the model, element map, coupling demand, FVD sizing and assignment, support transfer, wall card, web parameters and Kobe motion metadata. The tool hashes the staged files and checks each trial's own receipt. Software digests can differ between the reference and pilot. A missing research binary digest means the trial did not identify one. Motion hashes come from the registered source metadata. The tool checks the recorded acceleration components at the common source times and checks their reversal between XY and YX to 1e−10 m/s². It does not independently reprocess the original accelerograms.

## Reading the report

The status is always `BOUNDED_DIAGNOSTIC_ONLY`. A worker status describes its saved receipt. Check the [spring and member audit](layout_transfer.py.md), [recorder checks](layout_native_record.py.md), independent wall equilibrium, material evidence and numerical convergence separately. Setting both roots to the same path returns `self_check=true`. This checks the reader and cannot measure an improvement.

**Response.** The reader aligns every accepted subdivision against the attempt ledger and the recorder times, using an absolute clock tolerance of 1e−10 s. It compares positive source knots only, starting at 0.01 s. Gravity establishes the initial rows. No interpolation, repeated samples or extrapolation enter the peaks. A short peak between knots can be missed.

| Response | Reported quantity |
|---|---|
| Roof, base and drift | X and Y roof displacement in mm, signed sums of physical support reactions in kN and instantaneous maximum absolute storey-centre drift in percent |
| 40 FVDs | Signed force in kN, relative displacement in mm and velocity in m/s by link tag. Verify piston travel and design limits separately. |
| 100 coupling springs | Signed shear in kN and slip in mm by opening object. Each solver tag must match the area map. |
| Wall 405 | Six signed bottom cut actions in kN or kN·m. Vertical strain in microstrain covers the lower and upper jamb and five row gauges. |

`signed` gives the value of greatest magnitude, its time and the governing channel. `peak_change_pct` is 100 times the change in peak magnitude divided by the reference peak magnitude. `max_abs_difference` compares the same channel at the same source time. This can expose a phase shift even if the peak magnitudes agree. A zero reference magnitude gives a null percentage. The maximum centre drift may be governed by different storeys. Peak forces and drift do not certify capacity.

**Cost.** `solve_s` sums native analysis calls through the matched endpoint including `rejected_s`. `solve_s_per_step` divides this cost by accepted increments including subdivisions. `solve_s_per_10ms` divides by the number of source intervals and is the more useful measure of progress when splitting differs. A negative `solve_time_change_pct` indicates less measured solver time for the pilot. The timers exclude recorder and other work outside the native analysis calls. `elapsed_dynamic_s` is reported only when the saved receipt ends at the requested time. Concurrent load, interruptions and different solver settings can affect comparisons.

## Reproduction on the stopped archive

[Tests](../../tests/test_layout_compare.py) include different subdivisions, missing or duplicate rows, altered hashes, rejected work, stale stop notices and orientation mismatch. Set `M6_KOBE_TRANSFER` to the original stopped `Fitted_Kobe/Cube` folder to include the private self-check. At the shared 2.52 s horizon the stopped XY worker recorded 282 accepted increments, 30 retries and 3,306.22 s in native calls. YX recorded 291 increments, 39 retries and 3,767.32 s. These correspond to 13.12 and 14.95 solver seconds per 10 ms of motion. The stopped workers predate the independent dynamic wall guard. Neither timing predicts the cost of the full 40.94 s record.
