# Storey 13 coupling beam and cut equilibrium

**Use `--dual --cube` for the confirmed M45 cube grade.** The local cut completed a 0.100% X drift reversal at 10 and 5 ms. Two extra replays closed the 0.060% reversal at both finer resolutions. The 0.100% trial at 2.5 ms and both 0.300% trials stopped early. This experiment cannot establish convergence of the tower. The default command reproduces the older 45 MPa fitted-peak sensitivity for comparison.

## Test conditions

[The cut builder](m6_joint_trial.py.md) takes the shared-node M6 archive from both orientations through [input checks](m6_wall_audit.py.md). It uses the XY model for a prescribed local cycle. This cut has 210 nodes and 186 elements, including 100 wall panels, 50 slab cells, both outrigger devices in bay 3-BC, RC frames, two steel braces and openings 462 and 710. The 24 fixed and 92 driven cut nodes are artificial boundaries. The current builder applies D + 0.30L in five increments. Archive results below used D + 0.09L due to the [duplicate live factor](m6_joint_trial.py.md) and remain excluded from current comparisons. The rest of the structure, tower inertia, Rayleigh forces, recorded earthquake and tower support reactions are absent. The displacement history has amplitude equal to drift times 3.8 m, with the analytical velocity and acceleration of a 1.60 s sine-cubed cycle.

The [fitted candidate](m6_wall_trial.py.md) changes the concrete and reinforcement assignment together. It reproduces specified monotonic peaks. The comparison cannot attribute the difference to the web peak alone. Both models keep the same joint nodes, slabs, Timoshenko halves, arms, original midpoint shear laws and device properties. Signed left and right beam end components are in global X, Z and RY. Axial extension is right minus left UX. Chord slope is right minus left UZ divided by clear span, positive for a rise toward +X. A positive RY follows the global right-hand convention. Midpoint Z slip is a separate channel.

Recording beam axial force and extension follows the restraint sensitivity identified in [Ren-Jie Tsai et al., *Dataset of diagonally reinforced coupling beams: Axial restraint and strength design*, Engineering Structures, article 121759 (2026), abstract](https://doi.org/10.1016/j.engstruct.2025.121759). No numerical factor transfers from that dataset. The actual opening reinforcement, anchorage, slip, shear capacity and slab restraint require independent evidence. [The joint literature review](M6_CORE_JOINT_EVIDENCE.md) covers related coupled wall tests.

## What is checked

1. After each accepted step and at gravity, [assemble dynamic reactions](https://openseespydoc.readthedocs.io/en/latest/src/reactions.html). Separately sum [element end actions](https://openseespydoc.readthedocs.io/en/latest/src/eleForce.html) at every node and subtract its applied nodal load. Check agreement with the solver's reactions on all axes, including restrained components. Keep all six signed residuals at each jamb and the maxima over all free equations. The applied motion leaves upper Z, RX and RY free.
2. Sum applied loads and only the prescribed or restrained components of the reactions. About the pole (9, 9, 45.6) m, add each nodal moment and the cross product of its initial lever arm with its force. Preserve this initial-geometry moment in the reference columns. Record the geometric contribution independently. For a [PDelta frame](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/geomTransf/PDelta.html), it is the relative translation of the ends crossed with the projection of the j-end force onto the original member axis. For a corotational truss use its full j-end force. The cut residual is the sum of the reference and geometric terms. These equations apply to this massless cut without end offsets or member loads. They cannot check the complete dynamic tower unchanged.
3. Apply the [existing comparison thresholds](m6_joint_speed.py.md) below 0.0001 kN and 0.001 kN m to each force and moment balance separately. They are research thresholds. The response flag `balanced` covers only the committed history. Require `complete` too. A global resultant can conceal cancelling joint errors.

All runs retain the original spring and device stiffness, Transformation, RCM, UmfPack and average-acceleration Newmark. The [increment test](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html) uses 10⁻¹¹ and 64 iterations. The [Krylov–Newton algorithm](https://openseespydoc.readthedocs.io/en/latest/src/krylovNewton.html) starts at restart dimension 3. On a rejection the next attempt rebuilds from gravity and changes only the failed station to dimension 4. One last replay can assign dimension 2 to the next rejected station. Every committed row before a rejection must reproduce exactly on replay. This costly diagnostic avoids carrying failed state forward. It supplies no prediction of tower runtime.

## Current M45 cube-grade trial

The [grade conversion](m6_cube_wall.py.md) applies a 0.80 research factor to the confirmed 45 MPa cube strength. This gives a 36 MPa compressive peak at strain magnitude 0.002 for unconfined web and cover. The fitted web and confined matrices use 3.270817 MPa tensile strength and the exported initial modulus of 33,541.02 MPa. Confined peaks and depths still come from the panel inventory. The original Direct comparison keeps its archived peer card. The fitted trials change several material inputs together.

OpenSeesPy 3.8.0 with the dual test and two fresh replays gave the following results. Durations and maxima cover committed rows. Peak shear is a reaction of the prescribed local cut. The last two columns identify the largest retained correction on each final rejection.

| Target drift | Grid ms | Accepted s of 1.60 | Peak cut shear kN | Translation | Rotation |
|---|---:|---:|---:|---|---|
| 0.060% | 10 | 1.600 | 10,351.83 | Complete | Complete |
| 0.060% | 5 | 1.100 | 10,364.25 | 17029 UZ | 23526 RY |
| 0.060% | 2.5 | 1.100 | 10,364.30 | 17029 UZ | 23526 RY |
| 0.100% | 10 | 1.600 | 13,952.24 | Complete | Complete |
| 0.100% | 5 | 1.600 | 13,953.24 | Complete | Complete |
| 0.100% | 2.5 | 0.235 | 10,405.59 | 3957 UZ | 23526 RY |
| 0.300% | 10 | 0.230 | 18,762.42 | 16823 UZ | 23526 RY |
| 0.300% | 2.5 | 0.230 | 18,763.04 | 3952 UZ | 23541 RY |

The eight fitted prefixes had peak free-equation force below 9.62e-6 kN and peak jamb residual below 8e-8 kN. In the two complete 0.100% histories, the largest absolute differences at matching times divided by the 10 ms peaks were 0.0155% for shear, 0.00458% for opening 462 slip and 0.00468% for opening 710 slip. No such full-cycle comparison is justified where a grid stopped.

At 0.060%, node 17029 is the bottom midpoint of opening 710. Node 23526 lies in the slab at (9.5, 6.5, 49.4) m. At 0.300%, node 16823 is the midpoint at mid-depth of opening 462. These correction locations vary with the step and constitutive assignment. Keep the signed equilibrium and time-resolution checks and examine cyclic unloading, interface restraints, and panel response before changing the spring. The high-drift wall corner finding below applies only to the older fit.

### Additional replays at 0.060%

`--extended` preserves the initial stops in `attempts`. For the two finer grids only, it permits two more fresh replays using dimensions 4 then 2. A station that has already failed at dimension 2 receives no further attempt. In the native follow-up, both dimensions of the earlier 5 ms trial at station 65 had already been tried, and dimension 2 succeeded there. Repeating from gravity with dimension 2 at stations 65 and 221 completed the cycle. At 2.5 ms the successful schedule used 4 at station 131 and 2 at stations 440 and 441. Each used dimension 3 elsewhere. All 221 and 441 original rows respectively, including gravity, matched exactly. No change to step length, convergence tolerances or physics was required for these replays.

| Finer grid | Peak shear kN | Peak free force kN | Shear difference | Slip 462 difference | Slip 710 difference |
|---|---:|---:|---:|---:|---:|
| 5 ms | 10,364.25 | 9.06e-6 | 0.1623% | 0.0871% | 0.0871% |
| 2.5 ms | 10,364.30 | 8.89e-6 | 1.0783% | 0.4782% | 0.4842% |

Each difference uses the largest absolute difference of signed responses on the 161 common 10 ms stations, divided by the 10 ms peak magnitude for the same channel. Finer spacing increased that difference despite nearly identical peak shears. This result leaves time-step sensitivity open. Rebuilding from gravity is a diagnostic for this short cut only.

## Earlier 45 MPa fitted-peak sensitivity

OpenSeesPy 3.8.0, pinned M6 1 m geometry, local 0.5 m slab refinement. Entries are maxima of absolute force or moment components, measured across every committed time, including gravity. All four rows completed the 1.60 s cycle.

| 0.060% cycle | Peak free force kN | Peak free moment kN m | Cut force kN | Cut moment kN m | Max jamb force residual kN |
|---|---:|---:|---:|---:|---:|
| Direct 10 ms | 42.88 | 1.41e-7 | 105.2 | 209.5 | 1.34e-8 |
| Fitted 10 ms | 1.78e-7 | 1.68e-7 | 2.39e-7 | 1.43e-6 | 3.75e-9 |
| Fitted 5 ms | 1.32e-6 | 9.49e-7 | 3.71e-7 | 2.42e-6 | 3.43e-9 |
| Fitted 2.5 ms with one replay | 7.32e-7 | 4.92e-7 | 4.46e-7 | 2.18e-6 | 3.60e-9 |

At 10 ms the fitted reference Y moment reached 3.221 kN m before accounting for transport by the frame and truss forces. Ignoring those terms would create an apparent imbalance. The 2.5 ms trial needed a fresh replay at station 104. Relative to each 10 ms peak, maximum signed differences at common stations were 0.514% for cut shear, 0.766% for opening 462 slip and 2.491% for its right end vertical action. A small global change can coexist with appreciable local changes.

The 0.100% target stopped at 0.340 s and 0.345 s on the 10 ms and 5 ms grids respectively. The 0.300% target stopped at 0.190 s at 10 ms. The first 0.100% rejection at 10 ms included a [local compatibility failure](https://openseesdigital.com/2021/10/10/failed-to-get-compatible/) in beam 379 segment 101023. The alternate advanced further. Neither observation proves the spring yielded or the beam physically failed. Verify frame sections, offsets, restraint, post-peak material response and full tower force balance before adopting this wall candidate.

### Independent check of solver acceptance

The optional [NormDispAndUnbalance test, §3.2.4.8](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispAndUnbalance.html) requires a correction norm at most 10⁻⁸ and a mixed right-hand-side norm at most 10⁻⁵ in the model's kN and m convention. The two norms mix different degrees of freedom. Neither is a force limit. The iteration budget stays at 64 and the print flag stays at zero. Both limits are numerical choices for this cut. The driver checks each accepted pair against the same limits using the [Kobe worker](m6_fitted_kobe.py).

For the three completed fitted grids, the largest free-equation force was 9.98e-6 kN, the largest free moment was 5.97e-6 kN m and the largest cut moment was 1.25e-4 kN m or less. At 10 ms the hardest accepted station took 54 iterations. The finer-grid replay and the larger drift stops persisted. In the original Direct trial the solver accepted 1.380 s with a correction norm of 8.26e-11 and mixed norm of 4.08e-6. Reassembling the committed actions still gave 42.88 kN at node 18544 UZ. Preserve the separate post-commit checks even when both solver norms pass.

### Where the earlier larger cycles stopped

After each rejection, map the retained `printX("-ret")` vector to the cut’s [nodeDOFs](https://openseespydoc.readthedocs.io/en/latest/src/nodeDOFs.html). Each free equation must have one owner. The report stores the largest translation and rotation separately, with sign, coordinates, equation and attached wall cells. These are solver corrections captured after return from a failed step. They can depend on the algorithm and on what remains in the solver after rollback. Use the previous committed row for displacement, slip and force.

The following final rejected attempts used the dual test. The displacement column comes from the last accepted step. The correction columns come from the retained vector of the following attempt.

| Target drift | Grid ms | Last accepted s | Target s | Imposed X mm | Peak translation m | Peak rotation rad |
|---|---:|---:|---:|---:|---|---|
| 0.100% | 10 | 0.3400 | 0.3500 | 3.494 | 3971 UZ −5.48e-6 | 3971 RX −3.88e-6 |
| 0.100% | 5 | 0.3450 | 0.3500 | 3.541 | 3971 UZ +1.99e-6 | 3971 RX +1.44e-6 |
| 0.100% | 2.5 | 0.3475 | 0.3500 | 3.564 | 3971 UZ −1.27e-5 | 3971 RX −9.37e-6 |
| 0.300% | 10 | 0.1900 | 0.2000 | 3.566 | 3971 UZ −1.20e-3 | 3971 RX −5.18e-4 |
| 0.300% | 2.5 | 0.1900 | 0.1925 | 3.566 | 3957 UZ +1.10e-4 | 3952 RY +2.04e-4 |

Four final attempts point to node 3971 at (6, 12, 46.367) m, below the slab where walls 13 and 496 meet. Panels 106048 and 106049 belong to wall 13. Panels 119118 and 119119 belong to wall 496. The fifth points to two other nodes along wall 13. Check the boundary-zone coverage at the corner, especially the transition from a fully covered panel to 40% coverage, and repeat with refined corner cells and verified cyclic laws. The corner differs from the slab centre. This diagnosis cannot establish material failure or isolate the influence of the artificial restraints.

On the 2.5 ms grid, the last accepted X displacements at 0.100% and 0.300% target drift were 3.564 and 3.566 mm. Slips across openings 462 and 710 ranged from 4.033 to 4.043 mm. Both springs carried 713.52 kN on the candidate plateau. Their model softening begins near 90 mm. The observations support checking the wall corner before changing spring properties. They do not establish physical capacity.

## Reproduce

Use a fresh interpreter in the analysis checkout. Set the existing private `M6_OPENING_ROOT` and `KOBE_WORKER_REPO` variables. Choose an unused folder. The solver wipes its own domain.

```powershell
$direct = Join-Path $env:M6_OPENING_ROOT 'Load_Path/Step_Trials/Direct'
$env:M6_EQUILIBRIUM = Join-Path (Split-Path $env:M6_OPENING_ROOT) 'Joint_Review/CutCube'
python -B -m tools.kobe_recovery.m6_joint_equilibrium $direct --worker-repo $env:KOBE_WORKER_REPO --out $env:M6_EQUILIBRIUM --dual --cube
python -B -m pytest tests/test_m6_joint_equilibrium.py -q -p no:cacheprovider
$env:M6_EQUILIBRIUM = Join-Path (Split-Path $env:M6_OPENING_ROOT) 'Joint_Review/CutCubeExtended'
python -B -m tools.kobe_recovery.m6_joint_equilibrium $direct --worker-repo $env:KOBE_WORKER_REPO --out $env:M6_EQUILIBRIUM --dual --cube --extended
python -B -m pytest tests/test_m6_joint_equilibrium.py -q -p no:cacheprovider

# Reproduce the older sensitivity controls independently.
$env:M6_EQUILIBRIUM = Join-Path (Split-Path $env:M6_OPENING_ROOT) 'Joint_Review/CornerIncr'
python -B -m tools.kobe_recovery.m6_joint_equilibrium $direct --worker-repo $env:KOBE_WORKER_REPO --out $env:M6_EQUILIBRIUM
python -B -m pytest tests/test_m6_joint_equilibrium.py -q -p no:cacheprovider
$env:M6_EQUILIBRIUM = Join-Path (Split-Path $env:M6_OPENING_ROOT) 'Joint_Review/CornerDual'
python -B -m tools.kobe_recovery.m6_joint_equilibrium $direct --worker-repo $env:KOBE_WORKER_REPO --out $env:M6_EQUILIBRIUM --dual
python -B -m pytest tests/test_m6_joint_equilibrium.py -q -p no:cacheprovider
```

`Report.json` records input and history hashes, all attempts, the accepted extent, numerical checks and differences. `History.csv` holds committed samples from the last replay of each case. Only the local source and numerical checks above were exercised. ETABS equivalence, experimental validation, seismic-code acceptance and complete nonlinear time histories remain open.
