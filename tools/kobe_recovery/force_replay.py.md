# Replaying the M6 damper forces from measured end velocities

At 3.42375 s in the 0.625 ms TowerRegions XY run, the prescribed resultant drift was 0.36288%. Link 105009 was shortening at 0.022417 m/s while carrying **+642.59 kN**. Applying a pure dashpot formula directly to the link velocity would give −1,197.55 kN. The inferred piston velocity was still +0.004728 m/s. The elastic part of the assembly was unloading.

## Reproduce the check

Use the private One_Metre directory with the checkout on PYTHONPATH. The [reader](force_replay.py) requires completed [storey 13 Kobe cut](damped_cut.py) histories with accepted step lengths, signed end velocities projected on the original link axis, axial extensions and signed forces. It verifies the history digest, time grid, balance, active tags, and agreement of motion, solver and damping receipts between grids. It writes a new file and makes no OpenSees calls.

```powershell
$study = 'Joint_Review/Consistency'
python -B -m tools.kobe_recovery.force_replay "$study/KobeReversal" --regions16 --selected 2 4 8 16 --out "$study/NodePhases/ForceReplayAll.json"
```

The [tests](../../tests/test_force_replay.py) include the exact solution for a signed linear ramp on unequal intervals. For the private checks set M6_NODAL_ROOT to the absolute consistency directory. The Python entry point `analyze(folder)` returns one result per integer device tag. The original crossed pair uses 105009 and 105010. A selected single uses either tag. A parallel companion adds 800000 to its partner's tag.

## Constitutive and kinematic checks

Use [Chalarca, Filiatrault and Perrone (2022), Eq. 2](https://doi.org/10.1016/j.istruc.2022.06.051) as [implemented in the project](../../components/sections/fvd_maxwell_chalarca2022.py). For piston velocity g(F) = sign(F)(|F|/Cd)^(1/α), the force rate is K[v − g(F)]. Here v is total axial velocity across the two end nodes. The three parameters come from each Damping.json. This series used K = 362,478.461 kN/m, Cd = 5,471 kN/(m/s)^α and α = 0.4.

* Start from zero force at gravity. Retain each accepted interval, including subdivisions. Interpolate v linearly and integrate by classical fourth-order Runge–Kutta with 8 and 16 substeps. Compare with the [native adaptive material](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html) at every accepted time. An [exact zero trial velocity](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/uniaxial/ViscousDamper.cpp#L145-L205) following a nonzero velocity would change the native rate ramp. None occurred.
* Integrate v from the gravity extension using the trapezoidal rule. The largest mismatch with recorded extension is `gap_mm`. This measures kinematic consistency. The zero-gap Maxwell material has no mechanical clearance. Imposed displacement and velocity are supplied separately.
* Accumulate mean force times extension change as `work_kJ`. Independently integrate Fv and Fg(F) by trapezoids in time. Compare total input work from Fv with piston dissipation plus stored energy F²/(2K) at the end. For example, TowerRegions XY at 0.625 ms gave 9.10445 kJ from Fv on link 105009, of which 7.91146 kJ was dissipated and 1.19297 kJ remained stored.
* Compare signed forces at simultaneous accepted times. Also integrate the difference between the two velocity ramps on the union of all knots to obtain Q. Include extrema where the rate difference crosses zero between knots. Equal initial states and monotone g give [the continuous bound](nodal_sources.md) |ΔF| ≤ K(max Q − min Q). This bound applies to exact solutions driven by the specified ramps. Numerical integration errors must be assessed separately.

## Results through 3.60 s

All 20 runs used the regional damping prescription on the local cut. TowerRegions retained the crossed pair. TowerSeries used the crossed pair with 90% shear redistribution and Newmark γ = 0.55, β = 0.275625. TowerSelected used two parallel units on the retained slope. TowerRegions and TowerSelected used γ = 0.5, β = 0.25. Each table entry gives the maximum absolute simultaneous force difference per unit over both links for the indicated orientation. The high-drift columns include only shared times with prescribed resultant drift ≥ 0.30%. This threshold selects a diagnostic window.

| Group | Nominal steps, ms | XY, kN | YX, kN | High XY, kN | High YX, kN |
|---|---:|---:|---:|---:|---:|
| TowerRegions | 5 / 2.5 | 0.40769 | 0.54217 | 0.40769 | 0.19226 |
| TowerRegions | 2.5 / 1.25 | 0.08298 | 0.13093 | 0.07628 | 0.06039 |
| TowerRegions | 1.25 / 0.625 | 0.01958 | 0.02557 | 0.01798 | 0.01297 |
| TowerSeries | 2.5 / 1.25 | 0.08688 | 0.13095 | 0.07649 | 0.06126 |
| TowerSelected | 5 / 2.5 | 0.36928 | 0.53798 | 0.36262 | 0.32136 |
| TowerSelected | 2.5 / 1.25 | 0.10624 | 0.10946 | 0.07379 | 0.04740 |
| TowerSelected | 1.25 / 0.625 | 0.02091 | 0.02471 | 0.01663 | 0.01393 |

Across the 40 device histories, the largest native force discrepancy from the independent replay was 3.14 × 10⁻⁵ kN. Refining the replay from 8 to 16 substeps changed force by at most 7.50 × 10⁻⁸ kN. The maximum extension mismatch was 0.002009 mm and the largest power balance residual was 0.001262 kJ. For the finest grid pair the continuous bounds in XY and YX were 0.04078 and 0.04442 kN for TowerRegions and 0.03934 and 0.04303 kN per twin for TowerSelected.

Within one TowerRegions trajectory, maximum consecutive force increments across both assignments fell from 66.31 to 33.29 to 16.67 to 8.34 kN as nominal step decreased from 5 to 0.625 ms. Maximum velocity increments fell from 0.003424 to 0.000445 m/s. These increments include physical force evolution during each step. Use the simultaneous differences above to judge sensitivity to time discretization.

In all eight TowerSelected histories 105009 and 905009 carried equal signed forces at every station. The largest absolute simultaneous sum was 2,642.77 kN in XY and 2,273.52 kN in YX, both on the finest grid. Apply each pair to its common end joints along its own chord. A shared model node gives no bracket capacity or physical clearance. The checks use measured local velocities and prescribed motion. They do not validate the tower input, the underlying wall response or the [earlier runs](reversal_review.py.md) that omitted link velocity.
