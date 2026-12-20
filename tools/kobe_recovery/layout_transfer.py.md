# M6 joint and member transfer checks

[The offline reader](layout_transfer.py) needs an M6 directory with both XY and YX fitted histories. Supply the parent of the two orientation folders. It reads saved files only, prints JSON, and raises on a missing or inconsistent channel. No OpenSees domain is created. Keep the results private.

```powershell
$env:M6_KOBE_TRANSFER = Join-Path $oneMetre 'Fitted_Kobe/Cube'
python -B -m tools.kobe_recovery.layout_transfer $env:M6_KOBE_TRANSFER
python -B -m pytest -q -p no:cacheprovider tests/test_layout_transfer.py tests/test_m6_connectivity.py tests/test_m6_joint_audit.py tests/test_m6_end_transfer.py
```

## What is covered

The [joint audit](m6_joint_audit.py.md) checks both assembly receipts, the [source mesh](m6_connectivity.py.md) and the post-replacement element graph. It captures the header builder's commands and checks each pair of beam halves, six transfer arms, two jambs, slab seats and coincident shear spring nodes. The floor and wall interfaces must share actual edge tags. Vertical paths are reconstructed without diaphragm ties, dampers or steel diagonals. Each diagonal endpoint is associated with a beam, slab and vertical line.

For the stopped pilots the source mesh has 5,100 beam/slab edges and 850 common wall/slab edges. The reconstructed graph has 20,730 structural nodes and no unexplained hanging nodes. Each of the 100 lower midspan nodes connects to one transfer arm by design. Node 3967 is a free joint of shell elements 106043, 106044, 106048 and 106049. The 16 monitored joints exclude it. The 32 supports and 23 base transfer stations belong to this analysis mesh.

The reader checks each accepted station including subdivisions. It uses the [member index](m6_member_history.py.md), [incident element sets and global force signs](m6_end_transfer.py.md), and [opening recorder](m6_opening_history.py.md). The progress time bounds the history. A subsequent writer tail contributes no observations. Each orientation retains input fingerprints and the byte length and SHA-256 of each of six consumed CSV prefixes. The following checks use kN, m and s.

| Interface | Independent consistency check |
|---|---|
| 36 column segments on storeys 13 and 25 | Compare the signed vertical projection of the basic axial force with global j-end Z. |
| 72 steel braces | Check the force magnitude and reconstruct the current chord using the two floor motions and the recorded axial extension. |
| 40 dampers | Compare the device and member axial forces and gravity-referenced extensions. Project the signed basic force onto the original i-to-j chord. Check every j-end vector and any individually monitored ends. |
| 100 shear springs | Verify the object, bay, level, ordered spring tags and endpoints. Reintegrate signed shear against slip. Check the sign of the vertical force wherever an end is monitored independently. |
| 16 watched joints | Check the complete incident set, source IDs and all six finite action components at each positive accepted time. |

The [rigid diaphragm constraint matrix](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/mp_constraint/rigidDiaphragm.html) gives slave shifts Δx = UX − RZ(y − ym) and Δy = UY + RZ(x − xm). Floor histories reference the gravity state. For each [corotational truss](https://openseespydoc.readthedocs.io/en/latest/src/corotTruss.html), the gravity chord is reconstructed once as (original length + gravity extension) × gravity j-end force vector / gravity axial force. A zero initial axial force prevents this check. Subsequent chords use the difference of the endpoint shifts in XY. Z follows from the current length, assuming the vertical leg keeps its sign. Multiplication of the resulting unit chord by the recorded axial force predicts the global j-end vector. The [two-node links](https://openseespydoc.readthedocs.io/en/latest/src/twoNodeLink.html) in this assignment use the fixed initial axis. Their gravity extensions must be removed for comparison with the device displacement history.

The consistency screens use the [recorder tolerances](layout_native_record.py) of 1e−8 kN and 1e−12 m, plus 1e−8 kN·m for zero link moments and 1e−10 kJ for the repeated signed-work sum. These are arithmetic checks on channels from a shared simulation. They do not determine an acceptable structural residual, response accuracy or device dissipation.

## Stopped pilot results

| Orientation | Through (s) | States including gravity | Largest brace vector difference (kN) | Largest damper j-end vector difference (kN) | Largest damper extension difference (m) |
|---|---:|---:|---:|---:|---:|
| XY | 2.580 | 298 | 1.23e−12 or less | 1.61e−13 or less | 2.28e−17 or less |
| YX | 2.520 | 292 | 7.20e−13 or less | 1.61e−13 or less | 2.22e−17 or less |

The column projections, integrated spring work and watched spring i-end shears at openings 463 and 474 matched the corresponding channels exactly. Both partial records lack independently measured end actions at the other 98 springs. These checks cannot reconstruct the [post-commit equilibrium at node 3967](m6_joint_reform.py.md). A full free-node balance also needs applied forces, inertia, damping and constraints at the same committed state. Keep that verdict separate using the [new worker screen](layout_native.py.md).

The source metadata indicates nonzero rigid end offsets at 750 beam and 450 column objects. The fitted nonlinear frames omit those offsets. That stiffness assumption still requires a matched comparison. Original EDB identity, ETABS equivalence, experimental validation and code acceptance remain unverified.
