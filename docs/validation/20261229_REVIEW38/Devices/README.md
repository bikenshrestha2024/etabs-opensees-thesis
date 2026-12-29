# FVD participation and load transfer

**Retain Cd 5,200 kN/(m/s)^0.4 as the archived reference. No change to running or held cases.** The most useful M6 force-balancing sensitivity uses 5,370 per device at storey 13 and 5,030 at storey 25. It moves demand toward an already congested receiver level. Resolve the beam and joint load path before testing it in a revised building. A smaller peak across all devices cannot by itself clear a local connection.

## What was verified

The local Tables calculation covers Review 37's 40 windows. Only the cumulative Pair export is distributed. It extends this to 42 verified local windows with the M5 and M6 Chi-Chi YX intervals. It contains 480 device histories and 240 concurrent pairs of forces at beam nodes. These are cumulative datasets. Never sum or stack their rows. An empty archive digest identifies local completion awaiting a separate archive receipt. The original catalogue's peak screen is left blank on additions. The pier comparison is recalculated separately in all cases.

For each available P36 damper window, dev.py checked the input identity and geometry against Build/LegsM2M4M6.csv, the exported OpenSees material and twoNodeLink command, both nodes, the accepted clock, the signed terminal history, individual summary records and integrated system device work at each step. The M6 outrigger field reports 13. Cap assignment is recorded separately. The actual commands and coordinates verify 20 devices at 13 and 20 at 25. The steel host counts on the brace and damper variants follow the REPLACE policy. M1/M2 have 20/0 steel members and 0/20 devices, M3/M4 have 56/36 and 0/20, M5/M6 have 112/72 and 0/40. These are layout comparisons, so both stiffness and dissipation may change.

| Layout | Dampers | Windows in Pair | Estimated dashpot share¹ | Highest force with project margins | Highest terminal travel with margins | Peak single-device energy |
|---|---:|---:|---:|---:|---:|---:|
| M2 | 20 | 6 | 5.25% | 2,407 kN | 48.89 mm | 171.08 kJ |
| M4 | 20 | 6 | 3.81% | 2,310 kN | 43.15 mm | 114.35 kJ |
| M6 | 40 | 6 | 6.39% | 2,423 kN | 41.25 mm | 104.97 kJ |

¹ Ratio of pooled estimated dashpot work to pooled final seismic input energy. The intervals are short and include two orientations per earthquake. The statistic is neither equivalent damping nor a design acceptance test. Each column is an independent maximum or aggregate.

The [OpenSees ViscousDamper model](https://opensees.berkeley.edu/wiki/index.php/ViscousDamper_Material) puts a spring and nonlinear dashpot in series. With K = 362,478.461 kN/m, α = 0.4 and zero gap, the model implies dashpot displacement x − F/K and velocity sign(F) × (|F|/Cd)^(1/α). The work check integrates F dx and F v_dash dt by trapezoids and subtracts Δ(F² / 2K). Relative discrepancy is below 0.015% of estimated dashpot work on every reviewed trace. This supports internal numerical consistency only. The archived sign convention still lacks independent approval. The piston values are estimates under the model assumptions. Device speed, deflection and work are distinct from terminal measurements.

Project comparisons use 1.15 × 1.3^0.4 times peak force and 1.3 times peak terminal displacement plus 10 mm. The 3,000 kN and 125 mm values are assumptions. Verify manufacturer envelope, cyclic rate, temperature, stroke definition, power, cumulative energy, property tolerances and support details. Review [FEMA 2020 NEHRP commentary C18.2–C18.5](https://www.fema.gov/sites/default/files/2020-10/fema_2020-nehrp-provisions_part-1-and-part-2.pdf#page=27) as supplemental guidance and establish the governing local provisions.

## Matched response

Pairs compares identical plans, source record identities and command factors. Each percentage is 100 × (comparison/reference − 1). For drift, base shear and floor relative acceleration the comparison uses the higher of separate X and Y peaks. Relative acceleration excludes ground acceleration. Avoid interpreting it as absolute occupant or contents demand. Maxima for separate metrics need not coincide. Rotation means peak roof torsion. Individual mechanisms remain unisolated.

Across six paired windows, M6 lowers peak base shear in all six, the governing pier screen in five, peak edge drift and peak roof torsion in four each and peak floor relative acceleration in two. In Chi-Chi YX the changes are −1.81%, −2.33%, −0.89%, −8.92% and +2.46%, respectively.

M6 versus M5 Gorkha XY reduces the governing pier screen by 11.21% and the greater directional base shear by 8.99%. Peak edge drift increases by 1.82%. Gorkha YX increases the pier screen by 0.11% and edge drift by 4.59%. The largest pier ratio may change location, so these percentages do not establish how the governing M5 pier shares shear. Comparing whole-building objectives separately follows [Comparing fluid viscous damper placement methods considering total-building seismic performance](https://onlinelibrary.wiley.com/doi/10.1002/eqe.3117).

## Coefficient allocation screen

Hold measured model-implied dashpot velocity fixed. A multiplier on Cd then multiplies force, instantaneous power and integrated work by that same multiplier. It changes the implied spring deformation. No altered response or revised stroke is predicted. Budget retains a constant total coefficient, unchanged exponent and symmetric treatment within a level or axis. Shifting by axis has mixed effects. Across the six M6 windows, 56.45% of inferred work occurs at 13. The baseline maximum at 13 is device 710013, frame 1232. At 25 it is device 710030, frame 1329. Both occur during Loma Prieta XY.

ForceBalance minimizes the larger of two scaled level envelopes for equal numbers of dampers. If the baseline maxima are A and B, transfer Cd × (B − A)/(B + A) from 25 to 13. This proxy gives 170.12. The comparison applies only to the two equal groups.

| Cd at 13 / 25 | Maximum project force | Single-device energy | Change in estimated work across six windows |
|---|---:|---:|---:|
| 5,200 / 5,200 | 2,423.25 kN | 104.97 kJ | Reference |
| 5,370 / 5,030 | 2,344.03 kN | 108.41 kJ | +0.30% to +0.68% |
| 5,460 / 4,940 | 2,383.20 kN | 110.22 kJ | +0.45% to +1.05% |
| 5,720 / 4,680 | 2,496.68 kN | 115.47 kJ | +0.91% to +2.09% |

The first redistribution increases storey 13's maximum with margins from 2,269.71 to 2,343.91 kN while relieving storey 25. These are separate device envelopes. Do not apply them together as a beam force. Require concurrent node force vectors and receiver reactions, including CHS imbalance, combined with gravity and axial demand. The R1168 beam comparison already reaches 0.99465 in its own governing case. Its maximum belongs to M1, so multiplying that ratio by the M6 coefficient factor would mix cases. Test at fixed settings and pair identities only after the hold is lifted. Reject a candidate that worsens required drift, acceleration, wall, beam, column, brace, device or connection checks.

## Receiver loads

Apex.csv uses the two signed concurrent basic forces at each common node. The exported local i→j unit vectors n are reconstructed from the archived coordinates. Under a tension-positive convention the device force exerted on the upper joint is −ΣF n. R is the norm of the simultaneous horizontal and vertical components. Peak absolute H, absolute Z and R have separate timestamps. The signs need independent confirmation. These are conditional, unfactored device contributions only. Include the actual frame, gravity and attachment actions before evaluating member capacities.

At M6 Gorkha XY beam 295, node 4661, the largest absolute vertical pair contribution at level 13 is 571.05 kN at 47.750 s. The simultaneous horizontal component is −2.86 kN. The proposed 5,370/5,030 split would raise this vertical projection to 589.71 kN at unchanged dashpot velocities. At beam 287 node 3938 the pair resultant reaches 2,093.22 kN at 48.000 s, with H = −2,089.42 kN and Z = −126.16 kN. The same sensitivity increases that resultant to 2,161.65 kN. No conclusion about revised building response follows from these projections alone.

## Reproducibility

Run from the solver repository with the original local output tree, Python, NumPy, psutil and a fresh output directory. No command launches a solver. The same dev.py accepts --add-m6 to require completed M6 Chi-Chi YX and --add-yx to require both M5 and M6. The second command independently verifies tables and writes ForceBalance.csv if absent. Blank fields preserve unavailable data.

```
python -B ../outputs/Study38/Devices/dev.py ../outputs/Study38/DeviceReadback --add-yx
python -B ../outputs/Study38/Devices/verify.py ../outputs/Study38/DeviceReadback
python -B ../outputs/Study38/Devices/apex.py ../outputs/Study38/DeviceReadback
```
