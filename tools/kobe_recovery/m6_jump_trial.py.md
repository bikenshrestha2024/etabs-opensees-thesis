# A single acceleration correction in the XY roof cut

**The correction balances six translations at 2.59 s, but leaves a 40.66 kN residual elsewhere.** Over the next seven accepted steps, acceleration at 4080 Y alternates between large positive and negative values. The peak force imbalance in the cut barely changes. These results rule out using this local correction alone to resume the building run.

## Method

The [original cut](m6_corner_trial.py.md) contains the two upper east wall assemblies and twelve slab panels around 2434. Floor 23 is fixed. The test prescribes the recorded XY_02 motion in X, Y and RZ relative to that cut, with estimated gravity shares, lumped translational mass, mass and initial-stiffness Rayleigh damping, and the original materials. It applies no device force or ground acceleration. Both processes use five gravity increments and then the [tight control](m6_peak_control.py) with NormDispIncr at 10⁻¹⁰, 48 iterations and the same adaptive retries.

The [separate layer replay](m6_layer_replay.py.md) measured the stress change when [FSAM committed a second crack](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/FSAM.cpp#L1036-L1105) in panel 106138. It integrated the change over the central layer at four Gauss points. The resulting `at_259.all_delta_forces_YZ_kN` from `Load_Path/Law/Cyclic/Replay.json` supplies the signed force predictions. The test excludes prescribed components 4074 Y and 2434 Y. It checks panel geometry, free equations and the mass assigned to each channel.

Using the [dynamic reaction sign](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/domain/node/Node.cpp#L2167-L2185), the residual is R = F + Cv + Ma − P. At fixed time, displacement, velocity and applied loads, a force change ΔF permits a change Δa = −ΔF/m on an independent coordinate with [diagonal inertia](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/domain/node/Node.cpp#L1064-L1115). No measured residual enters that prediction. This is a diagnostic at the accepted clock. The exact instant at which the second crack first becomes possible within the preceding step is unknown.

OpenSees 3.8.0 [setNodeAccel](https://openseespydoc.readthedocs.io/en/latest/src/setNodeAccel.html) with [the commit option](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/interpreter/OpenSeesMiscCommands.cpp#L734-L745) updates each node. The control writes back the same acceleration. Both call [domainChange](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/interpreter/OpenSeesMiscCommands.cpp#L1169-L1175) so the [next transient step](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/analysis/analysis/DirectIntegrationAnalysis.cpp#L203-L214) reloads the [committed Newmark state](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/analysis/integrator/Newmark.cpp#L395-L425). The two runs then proceed without further corrections.

## Paired results

All 274 recorded rows up to and including the pre-adjustment event matched exactly. The same 17 rejected step attempts preceded the event. Both runs reached 2.65 s in 281 accepted dynamic steps. The event strains and stresses for layers 1, 4 and 7 at all four points matched the source record exactly in this pair. The guard allows 2 × 10⁻⁹ in strain and 0.02 kPa in stress to accommodate small variation between processes. The independent residual limit is 0.001 kN on the six corrected equations.

| Channel | Predicted ΔF, kN | Measured R before, kN | Measured R after, kN |
|---|---:|---:|---:|
| 4074 Z | −88.894213 | −88.894213 | +9.87 × 10⁻¹¹ |
| 2434 Z | −3.894300 | −3.894303 | −3.20 × 10⁻⁶ |
| 4080 Y | +81.799820 | +81.799820 | −2.88 × 10⁻¹² |
| 4080 Z | +78.254788 | +78.254788 | −1.88 × 10⁻¹² |
| 4075 Y | +15.192120 | +15.192120 | −2.73 × 10⁻¹² |
| 4075 Z | +14.533726 | +14.533726 | −1.52 × 10⁻¹² |

The correction preserved time, every nodal displacement and velocity, every untargeted acceleration and the monitored layer readings. At 18814 Z the residual was +40.658939 kN in both variants. The largest free moment after adjustment was 3.28 × 10⁻¹² kN·m. On the first step, Δu = Δt (v₀ + v₁)/2 and Δv = Δt (a₀ + a₁)/2 held on the six coordinates to within 8 × 10⁻¹⁹ m and 7 × 10⁻¹⁷ m/s respectively, using the newly committed values.

| Quantity | Correction | No-op control |
|---|---:|---:|
| Acceleration at 4080 Y immediately after the write, m/s² | −69.175 | +0.624 |
| Acceleration at 2.60 s, m/s² | +69.719 | +0.025 |
| Acceleration at 2.605 s, m/s² | −68.545 | +0.449 |
| Acceleration at 2.65 s, m/s² | +65.964 | −0.600 |
| Largest absolute free force after the event, at 2.62 s, kN | 128.3995 | 128.4018 |

The changed acceleration alters the next strain path, so the layer replay cannot prescribe later corrections. A building-wide procedure would also need event localization and a consistent treatment of simultaneous changes, coupled mass, constrained and massless coordinates. This check does not validate a physical acceleration demand, modify FSAM or establish the reason for the later whole-building stop.

## Reproduction

Run one command at a time from the private `One_Metre` directory using the prepared Python 3.12 environment. Set `KOBE_WORKER_REPO` to the absolute repository root and `KOBE_REVIEW_WORKER` to `1`. Choose an unused attempt number for the pair. The archived pair uses 1.

```powershell
$scriptPath = Join-Path $env:KOBE_WORKER_REPO 'tools/kobe_recovery/m6_jump_trial.py'
python -B $scriptPath jump --attempt 2
python -B $scriptPath noop --attempt 2
python -B $scriptPath compare --attempt 2
```

Each trial protects existing outputs under `M6_Edge_Kobe/Load_Path/Law/Jump`. Its CSV records each accepted step before any acceleration adjustment. Read `event.channels` in `jump_1.json` and `noop_1.json` for the before and after values. The comparison reads only those trials, checks the CSV hashes, common history and clocks, and writes `compare_1.json` for attempt 1. If the histories differ, the comparison fails. From the repository root run `python -B -m unittest discover -s tests -p test_m6_jump_trial.py -v`.
