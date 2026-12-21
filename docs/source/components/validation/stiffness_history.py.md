# stiffness_history.py — stiffness change during a completed time history

[`stiffness_history.py`](../../../../components/validation/stiffness_history.py) measures how the structure's
stiffness changes during a nonlinear time history, cycle by cycle. It runs no analysis and adds no recorder. It reads
files the time-history runs already write.

| Route | Base shear and roof | Devices | Run status |
|---|---|---|---|
| NLTHA runner (`runner_and_gui.py`) | `NBC105_NLTHA_<case>_Base_Shear_Roof.csv` | `NBC105_NLTHA_<case>_Device_Force_Stroke.csv` | `NBC105_NLTHA_<case>_history.csv.metadata.json` |
| Direct existing model (`building_exploratory.py`) | `BaseShear_RoofDisplacement_<orientation>.csv` | `Device_Accepted_Step_History.csv` | not in these files: `UNKNOWN` |

Base shear is the support reaction resultant with the gravity baseline removed
(`response_recorders.append_base_shear`). It holds element resisting forces only: no inertia and no Rayleigh term.

## Method

No literature value is used. The measure is defined here.

1. **Turning points.** A peak or valley of the displacement counts only once the response has moved back by at
   least `h`. `h` is a fraction (default 0.10) of the displacement range of that channel. Small ripples are ignored,
   and cycles are still found when the response drifts away from zero. The first and last samples are never turning
   points, because the record starts and ends there; it does not reverse there.
2. **Half cycle.** Two consecutive turning points `a` and `b`. Its peak-to-peak secant stiffness is
   `K = (F_b − F_a) / (u_b − u_a)`. At a turning point the velocity is close to zero, so a linear viscous force (FVD
   dashpot, stiffness-proportional damping) adds almost nothing. The tests show this: a 1000 → 500 kN/m change with a
   dashpot is recovered exactly.
3. **Reference.** A value you give (`--reference-x`, `--reference-y`, for example the elastic base-shear to roof
   stiffness), or else the first half cycle. The first half cycle may already be nonlinear; the summary says which
   basis was used.
4. **Indicators.** For each channel: the stiffness at the largest amplitude, the minimum and the last value, with
   their ratios to the reference. For base shear against roof only, `sqrt(K_ref / K_min)` is reported as a
   period-elongation indicator. It is not a modal period.
5. **Work.** Signed `∫F du` per half cycle (trapezoidal). For a device it is the loop work, not approved dissipated
   energy.

## Flags

* `NO CYCLES ABOVE THRESHOLD`: the channel never reversed by `h`.
* `REFERENCE STIFFNESS NEAR ZERO`: ratios are not reported. This is normal for a pure viscous FVD, whose storage
  stiffness is close to zero.
* `NON-POSITIVE SECANT`: check the force sign convention (device rows carry `sign_convention`) or look for an
  instability.

## Limits

* Storey shears are not recorded by the NLTHA runner, so this is a global check (base shear against roof) plus each
  device. A storey-level check would need storey shear recorders in the runner.
* Roof displacement is the roof master's translation; torsion is not separated.
* Diagnostic, not acceptance. A run that did not complete gives a partial history: check `run_status`.
