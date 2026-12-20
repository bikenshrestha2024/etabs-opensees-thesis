# Repeating the strain at the wall junction in one native quad

The original OpenSees 3.8.0 plane-stress material reproduced the **1.791801 MPa change** from the [storey 13 junction test](m6_joint_reform.py.md) in a single element. The change occurred on the first additional step at unchanged strain. Calling `eleForce` on this quad alone left the stress unchanged. A second held step made no further change.

## Test and interpretation

The [driver](wall_replay.py) reads the five gravity samples and 432 motion samples from shell 106048, point 4, layer 1 near node 3967. It uses the [offline predictor](wall_point.py.md) to verify the source history and web concrete arguments. The original motion clock ends at 0.83250 s. Each step in this rate-independent material test advances by one sample index. The two added samples repeat the final strain.

A [four-node plane-stress quad](https://openseespydoc.readthedocs.io/en/latest/src/quad.html) covers a unit square with 1 m thickness. Eight [Path series](https://openseespydoc.readthedocs.io/en/latest/src/pathTs.html) with initial zero values prescribe [corner displacements](https://openseespydoc.readthedocs.io/en/latest/src/sp.html). With engineering shear γ12 the imposed field is u = x ε11 + y γ12 / 2 and v = y ε22 + x γ12 / 2. An unloaded spring attached to the fixed origin leaves one independent free equation. Its displacement must remain zero. This arrangement isolates the material from the building and cannot establish the tangent, coupling-beam equilibrium, convergence rate or response of the tower.

For all 439 steps the driver compares each of the four integration points with both stress predictors. It checks the imposed displacements within 1e−13 m. The corner force in kN must agree within 1e−7 kN with (x − ½)(σ11, τ12) + (y − ½)(τ12, σ22) for uniform stresses in kPa. The stress tolerance of 1e−7 kPa tests arithmetic agreement. The original branch should reproduce the first jump, and the [restored branch](wall_source.py) should give zero change on both holds.

| Measurement with the original runtime | Result |
|---|---:|
| Maximum displacement error | 0 m |
| Maximum corner force error | 7.28e−12 kN |
| Maximum stress change from the force query | 0 kPa |
| Maximum error against original prediction | 1.82e−11 kPa |
| Maximum error against restored prediction | 1,791.800752 kPa |
| σ11 at the final saved strain | −28,198.727419 kPa |
| σ11 after each of the two holds | −26,406.926666 kPa |

**Strain recording caveat.** The original quad reported zero through `eleResponse(1, "strains")` at the final sample, a maximum component error of 0.0029617552. Check the [trial strain storage](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L170-L174) and [strain getter](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L1048-L1074) in the reference source. The driver reports this discrepancy separately and checks the actual nodal motions against the prescribed field for every step. Verify strain output independently for each recorder and wrapper.

## Reproduce

Use a separate process because the driver wipes the OpenSees domain before and after the experiment. Set `M6_QUAD_ROOT` to the private `One_Metre` directory described in the [offline check](wall_point.py.md#reproduce). In the installed original environment run

```powershell
python -B -m tools.kobe_recovery.wall_replay $env:M6_QUAD_ROOT --expect original
python -B -m pytest -q -p no:cacheprovider tests/test_wall_replay.py
```

In a separately verified rebuilt environment use `--expect restored`. The flag selects the expected result and leaves the loaded solver unchanged. The CLI prints JSON and accepts `--out` with a new file path. The reported native module digest identifies the module providing `eleForce`. Verify any linked libraries and build sources separately. A passing original replay confirms reproduction of the defect. A passing restored replay establishes consistency only on this imposed strain path.
