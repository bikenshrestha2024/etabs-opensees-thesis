# Wall-corner stiffness at the 0.300% stop

The [massless opening test](m6_joint_recovery.py.md) stops near 0.231 s at the intersection of walls 13 and 496. The repeatable evidence points to a local change in the tangent as the concrete enters tension softening. The cut has prescribed displacements and truncated boundaries. This observation cannot establish physical failure or explain a particular Kobe tower rejection on its own.

## What the test measured

A clean replay reached 0.23103515625 s with maximum free translational residual 1.19e-6 kN. Node 3971 is shared by wall shells 106048, 106049, 119118 and 119119. Its vertical degree of freedom is free. The disposable probes below shifted that degree of freedom in the negative Z direction without a commit. They left all other trial displacements unchanged. The first concrete layer at material point 3 of shell 106049 lies close to the fitted tensile threshold of 3.270817 MPa.

| Vertical shift (nm) | Estimated equivalent tension (MPa) | Native D22 (GPa) | Condensed vertical tangent (kN/m) | Scaled minimum symmetric eigenvalue | Scaled minimum / maximum singular value |
|---:|---:|---:|---:|---:|---:|
| 0 | 3.270748 | 34.939 | 5,489,691 | 5.386e-5 | 1.555e-5 |
| −1 | 3.270773 | 34.939 | 1,532,545 | 5.324e-5 | 1.538e-5 |
| −5 | 3.270871 | 3.091 | −95,321 | −6.004e-4 | 1.556e-5 |

The tensile estimate assumes elastic plane stress up to that surface and zero prior plastic strain. It combines the positive parts of the trial principal stresses using the expression in [OpenSees 3.8.0, PlasticDamageConcretePlaneStress.cpp, lines 245–304](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L245-L304). It is an independent estimate. The tangent component comes directly from the layer response. The [source damage update](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L431-L467) and the [M45 assumption](m6_cube_wall.py.md) document the roles of the tensile threshold and concrete assignment. The observed change could include other integration points changing state.

The [FullGeneral printA output](https://openseespydoc.readthedocs.io/en/latest/src/printA.html) is the effective transient matrix A, with 840 equations. Solving A u = e for unit vertical force at node 3971 gives a condensed tangent of 1 / u at that equation. The largest solve residual was 1.06e-11. Scaling rows and columns by the reciprocal square root of the absolute diagonal gives a matrix B. The minimum eigenvalue of (B + Bᵀ) / 2 becomes negative, showing a direction of negative incremental work. The singular-value ratios show no corresponding loss of rank at the three sampled points. These diagnostics do not exclude a singularity between probes.

Restoring the zero probe reproduced the local force, tensile estimate and layer tangent exactly. A separate unperturbed domain then reached the same state. A [Newton step](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/Newton.html) of 2.44140625 microseconds failed after 64 iterations. The final mixed residual norms repeatedly cycled through 0.03425, 0.05152 and 1.91280. Across the last nine values of each norm the largest relative difference at a lag of three iterations was 1.07e-10. No failed state entered the response history.

## Reproduce

Use the private reference paths and worker environment in the [recovery guide](m6_joint_recovery.py.md). Run the two stages as separate processes to keep the numerical linear algebra libraries out of the native solver session. Use a new output directory. The first stage writes Probe.json and three double-precision matrices. The second verifies their SHA-256 digests and writes Report.json. The [nodal mass sensitivity](m6_joint_inertia.py.md) is separate.

```powershell
$env:M6_TANGENT = Join-Path $study 'CornerTangent'
python -B -m tools.kobe_recovery.m6_joint_tangent --direct $direct --worker-repo $env:KOBE_WORKER_REPO --out $env:M6_TANGENT
python -B -m tools.kobe_recovery.m6_joint_tangent --out $env:M6_TANGENT --reduce
python -B -m pytest -q -p no:cacheprovider tests/test_m6_joint_diagnostics.py
```
