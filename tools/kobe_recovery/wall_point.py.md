# A fixed-strain check of the wall stress change

At 0.83250 s of the [storey 13 test](m6_joint_reform.py.md), the original concrete law discarded a proposed plastic correction but kept the reduced stresses for calculating damage. [The offline check](wall_point.py) predicts the resulting 1.791801 MPa jump from the recorded strain history. Returning both damage calculations to the unscaled trial stress eliminates that jump at this point. The calculation holds the original strains fixed. A repaired structure can follow a different displacement history.

## Evidence and units

The inputs come from shell 106048, point 4, layer 1 next to node 3967. The [reference probe](m6_joint_reform.py) saved five gravity samples followed by 432 steps of imposed motion with [source masses](m6_joint_inertia.py.md). Gravity uses a load factor. The motion clock restarts at zero and runs in seconds. These times belong to the prescribed reversal.

The [M45 cube trial](m6_cube_wall.py.md) supplies the fitted web and outer layer arguments from the two matching uniaxial coupons. The calculation keeps β, both damage laws, tensile strength, elastic constants and reinforcement assumptions unchanged. Each sample contains two normal strains and engineering shear strain in the layer axes. The three recorded stresses, in kPa, are comparison data only.

## How the branch was checked

The reference is the OpenSees [plane-stress concrete source, revision 04ed155c](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L170-L304). The calculator uses the mean normal stress and the radius of Mohr’s circle to find principal values. It computes the tension and compression measures from those principal values. The constant 1.16 is the implementation’s biaxial ratio, and 1e−14 is its branch tolerance. Neither is a new project calibration.

For a trial effective stress tensor S and total strain increment Δε, the proposed plastic strain increment equals the current elastic strain times β E (S : Δε)/(S : S). The stress norm counts the off-diagonal term twice. The work pairs shear stress with engineering shear strain once. The [plastic correction test](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L342-L414) considers that proposal only for increasing compression beyond its threshold and positive incremental work.

The proposal failed the test once. The candidate stress multiplier was 0.4195967582. Both candidate damage measures fell below their prior thresholds.

| Equivalent measure (kPa) | Prior threshold | Unscaled trial | Proposed after scaling |
|---|---:|---:|---:|
| Compression | 24,777.003 | 26,948.561 | 11,307.529 |
| Tension | 163,054.654 | 58,136.785 | 24,394.006 |

Only the **unscaled compression** exceeds its previous threshold. The original [damage and stress calculation](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/nD/PlasticDamageConcretePlaneStress.cpp#L431-L524) used the scaled measures for damage even though it retained the unscaled effective stress. When that same strain was reapplied after commit, incremental work was zero. The compression measure then advanced without scaling, changing damage and the resulting stresses.

For each saved strain, the offline calculator makes an extra evaluation at unchanged strain without committing that extra evaluation. The maximum absolute difference between its original-law prediction and the three recorded stress components over all 437 samples was 8.62e−12 kPa. Restoring both trial measures in the discarded branch gave zero held-strain change over the same path.

| At 0.83250 s (kPa) | σ11 | σ22 | τ12 |
|---|---:|---:|---:|
| Original prediction before the repeat | −28,198.727 | −9,358.814 | +16,245.203 |
| Original prediction on repeat | −26,406.927 | −8,764.137 | +15,212.952 |
| Restored prediction on both evaluations | −26,406.927 | −8,764.137 | +15,212.952 |

The changed stress vector also accounts for the [measured force and moment imbalance](m6_joint_reform.py.md#independent-calculation-at-node-3967). This calculation tests the stress branch of the [source repair](wall_source.py). It omits the tangent and global equilibrium iterations. A native replay must independently check the tangent, junction forces, later reversals and response sensitivity before accepting a tower result.

## Reproduce

Set `M6_POINT_ROOT` to the private `One_Metre` directory. It must contain `Joint_Review/Consistency/ReferencePoint/Report.json`, the original `Joint_Review/MassRecovery` report and `stress2p5.csv`, and `Fitted_Kobe/Cube/XY/Trial.json`. From the repository root, run the following commands.

```powershell
python -B -m tools.kobe_recovery.wall_point $env:M6_POINT_ROOT
python -B -m pytest -q -p no:cacheprovider tests/test_wall_point.py
```

The tool reads the saved files and prints JSON with the two input digests, matching errors, final stress vectors and discarded corrections. It verifies the archived schedule digest, model identity across reports, sample clocks and event. The 1e−7 kPa absolute tolerance checks arithmetic agreement only. The synthetic regression cases run without private files. The tool does not load OpenSees or change any files.
