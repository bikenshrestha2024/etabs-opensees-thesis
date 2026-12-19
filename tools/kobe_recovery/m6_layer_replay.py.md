# Panel 106138 under the recorded biaxial strain path

**At 2.59 s a second FSAM crack forms at integration point 4 when the material state is committed.** Reapplying the same strain gives a stress change that accounts for the measured post-commit force imbalance in this local roof cut. The [fitted law](m6_wall_law_calibration.py.md) eliminates the jump on the prescribed path but changes the cyclic response.

## Reproduction

Use the original XY cut, its five reconstructed gravity increments and the calibrated section map. Run from the repository root.

```text
python -B -m tools.kobe_recovery.m6_layer_replay "<M6_Edge_Kobe>"
python -B -m unittest discover -s tests -p test_m6_layer_replay.py -v
```

The script checks the model and [source cut](m6_peak_control.py) receipts. It reads `Load_Path/Law/Cuts/original_XY_1_1.layers.csv` and the matching `.gravity.csv`. Only the central concrete layer 4 is used. Each of four Gauss points supplies five gravity and 298 dynamic states through 2.785 s. Negative clock labels denote preload increments. There is no extrapolation into the rejected interval.

Two fresh Python processes run OpenSees 3.8.0. Each imposes the same recorded εx, εy and engineering γxy on both the original [ConcreteCM](m6_concretecm_trial.py.md) within FSAM and the fitted plane-stress material. Each history uses a unit cell with u = εx·x + γxy·y and v = εy·y. Only the strain sequence matters for these rate-independent checks. A disconnected elastic spring supplies an unrelated solver equation.

The ShellMITC4 cell uses three identical wrapped layers. Zero curvature gives the same imposed in-plane strain throughout. No cell force is transferred to the actual wall. The [node-only update](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/interpreter/OpenSeesMiscCommands.cpp#L491-L549) sets the current displacements before the material commit. At each step the script records the stress before commitment, immediately after it and again after [refreshing the resisting force](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/element/shell/ShellMITC4.cpp#L1599-L1619). It checks the prescribed strain before and after. A separate [plane-stress quad](https://openseespydoc.readthedocs.io/en/latest/src/quad.html) receives the same path without the node-only probe. All four of its stresses agree with the cell's committed response within 10⁻⁶ kPa.

Both processes returned identical arrays. After force refresh the original law reproduced all 1,212 recorded stress triples with a maximum component error of 3.19 × 10⁻¹² kPa. The script protects existing `Load_Path/Law/Cyclic/Replay.json` and `Stress.csv`. Read `at_259` for the signed comparison, `events` for all changes above 10⁻⁶ kPa and `summary.original` and `summary.fitted` for the path metrics.

## Force reconstruction

FSAM's [second crack angle](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/FSAM.cpp#L249-L261) starts at the sentinel 10. [On commitment](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/FSAM.cpp#L1036-L1105) FSAM can set crack B and evaluate stage 3. The [native angle response](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/FSAM.cpp#L2593-L2605) showed the first angle steady at 0.763253 rad and the second changing from 10 to −0.807543 rad at point 4. Its strain was unchanged at (−19.0740, 80.1165, 57.5074) µε. The other three points had zero stress change that step.

| Point 4 at 2.59 s | σx kPa | σy kPa | τxy kPa |
|---|---:|---:|---:|
| Original before commit | 141.405 | 154.506 | −147.810 |
| Original after commit | 1,276.484 | 1,193.334 | 938.077 |
| Original change | +1,135.080 | +1,038.828 | +1,085.888 |
| Fitted before and after | −294.942 | 61.345 | 103.282 |

The model and element map establish ordered nodes 4074, 2434, 4080, 4075. The [local axes](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/element/shell/ShellMITC4.cpp#L1777-L1825) are global +Y and +Z. The panel is 1 × 0.766667 m. The saved central layer is 0.357281667 m thick. Use its [membrane weight](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/section/LayeredShellFiberSection.cpp#L474-L495), the [Gauss order](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/element/shell/ShellMITC4.cpp#L303-L311) and the [membrane matrix](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/element/shell/ShellMITC4.cpp#L2122-L2145). For each node sum the following over the four points, with derivatives in local coordinates and V equal to layer volume.

```text
ΔFY = Σ (N,x Δσx + N,y Δτxy) V/4
ΔFZ = Σ (N,y Δσy + N,x Δτxy) V/4
```

This gives +81.799820 kN at 4080 Y and −88.894213 kN at 4074 Z. The original control reports +81.799820 kN and a maximum absolute free force of 88.894213 kN. The second value has no signed node ID in that receipt. A [separate slab repeat](m6_corner_trial.py.md) identified 4074 Z at −88.896662 kN. At 2.60, 2.61 and 2.65 s the 4080 Y predictions also agree within 0.000011 kN. At 2.65 s the point 3 stress changed on force refresh without another angle change.

## Same-path comparison

| Quantity | Original | Fitted |
|---|---:|---:|
| Minimum principal stress, kPa | −9,293.42 | −8,704.19 |
| Maximum principal stress, kPa | 2,643.27 | 2,253.80 |
| Peak absolute shear stress, kPa | 5,138.97 | 4,728.17 |
| Mean open-path work, kJ/m³ | 0.72928 | 0.61787 |
| Mean summed shear-loop work, kJ/m³ | 0.91420 | 0.72580 |

Fitted minus original shear at 2.59 s was +108.824, +271.500, +276.865 and −834.796 kPa at points 1–4. Total work integrates σx dεx + σy dεy + τxy dγxy from the end of gravity using trapezoids. The shear metric sums two complete τ–γ loops per point between interpolated downward crossings of γ = 0. Closing each loop vertically at zero strain adds zero work. Both means give the four points equal weight. The shear metric decreased 20.61%. These signed integrals have different endpoints and components. Neither establishes total dissipation.

The test isolates a local post-commit force change under a prescribed strain history. It cannot establish cyclic equivalence, explain every outlier or identify the cause of a later whole-building stop. No structural feedback, axial re-equilibration or change to the building analysis is included.
