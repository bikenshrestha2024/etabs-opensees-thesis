# Wall and coupling checks under eight motion pairs

[The probe](sequence_probe.py) asks whether a second evaluation of a committed state changes wall stresses, coupling forces or deformations. Every motion starts with a fresh M6 storey 13 cut. The cuts omit the surrounding tower, so a successful check only establishes consistency at the states visited by that cut. See the [imposed drift check](m6_joint_inertia.py.md) for larger reversals and the [building worker](layout_native.py.md) for the full mesh.

| Mode | Assembly | Time coverage |
|---|---|---|
| `patch` | Four ShellMITC4 panels sharing node 3967, nine nodes, three clamped at the cut base. There are 112 layer vectors per step. | Every common source interval for each pair. |
| `joint` | [Connected cut](m6_joint_trial.py.md) with 100 wall panels, 132 wall nodes, 50 slab panels, frame and device members, and openings 462 and 710. The openings have 18 elements and 20 coupling nodes combined. There are 2,800 wall layer vectors per step. | The earliest maximum horizontal acceleration magnitude, plus up to 0.10 s on either side. The cut starts from rest after preload. Earlier motion, accumulated damage and residual deformation are omitted. |

The local base represents the bottom of a storey cut. It does not change the 32 physical supports in the building. The connected cut removes the prescribed top restraints before gravity. Both cuts apply local nodal gravity with the source Live pattern at 0.30 and the other patterns at 1.0, then hold this preload. This is a diagnostic assumption distinct from the full 1D + 1L benchmark and from verification of NBC 105 Table 5-1 seismic weight. The model uses the [cube-grade basis](m6_cube_wall.py.md), fitted walls and the original free-node translational masses. The two duplicate hinge nodes have zero mass.

## Reproduce

Start from the private one-metre working folder with the [isolated research runtime](wall_runtime.py.md). Use the trusted artifact hashes, the direct-trial source directory and a new result directory. The [motion loader](sequence_inputs.py.md) checks all 16 original files before running selected indices. Even indices apply A to X and B to Y. Odd indices exchange the components. The event order is Gorkha, Landers, Northridge, Kobe, Kocaeli, Chi-Chi, Hector Mine and Loma Prieta.

```powershell
$indices = 0..15
python @runtime sequence_probe --direct $direct --worker-repo $env:KOBE_WORKER_REPO --out "$out/Patch" patch @indices
python @runtime sequence_probe --direct $direct --worker-repo $env:KOBE_WORKER_REPO --out "$out/Window" joint @indices
```

The Path inputs retain their signs, sample spacing and both window endpoints. One factor of 9.81 converts g to m/s². No additional spectral scaling or interpolation onto a different time grid is applied. The first source index sets time zero. The first transient step ends at the next index. At each accepted step the worker checks the native clock and both applied accelerations against the source. The shared end time for Loma Prieta is 39.975 s, so the last 5 ms of B are outside the test. Its end policy and Gorkha processing provenance remain open for a full suite.

## Read the evidence

Each case has a new directory such as `06_XY`. `Report.json` records the input identity, source indices, solver identity, verified step count and maxima. New runs also save the model and driver hashes. `Wall_Scan.csv` uses local elapsed time in seconds. Add `first_knot × dt_s` to recover the original motion time. `peak_displacement_m` is the maximum absolute translational component at 3967 including gravity. Use the building recorders for roof displacement and interstorey drift.

Newton and average-acceleration Newmark use one step per input interval. Each accepted increment must pass both [solver norms](m6_joint_equilibrium.py.md) before the [cached layer check](wall_scan.py.md). The [coupling check](coupling_scan.py.md) tests both ends and the six spring channels on each side of dynamic reaction assembly. The largest absolute free-node component must stay within 0.0001 kN for force and 0.001 kN·m for moment. These are local numerical checks. A rejected step, changed layer outside tolerance, coupling discrepancy or excessive free residual stops the case before the verified count advances. An exception leaves an incomplete report and propagates to the caller.

The first isolated Windows suite covered 233,646 patch increments and 500 connected-window increments across both orientations. All 32 cases reached their local ends with zero observed stress or strain change. The largest free force components were 4.51 × 10⁻¹⁰ and 7.85 × 10⁻⁶ kN respectively. The peak displacement components at 3967 were only 0.00805 and 0.01167 mm. These small motions leave high-drift behaviour unresolved. Initial reports predate the extra model and driver fields. A fresh Northridge patch YX and joint XY check reproduced every wall row apart from timing.

Run [the tests](../../tests/test_sequence_probe.py) with `M6_SEQUENCE_RESULTS` set to the folder containing `Patch` and `Window`. The optional evidence tests verify each original motion identity and every logged step. `M6_SOIL_C_RECORDS` can point to a separate registered record directory. Keep accelerograms, models, logs and native artifacts private.
