# How stiffness changes at the opening 462 reversal

At 0.35078125 s the two original solutions had a **2,499-fold difference in the local spring tangent**. Their diagonally scaled stiffness matrices had almost identical condition numbers. The force difference is consistent with the spring occupying different branches on two balanced trajectories. The matrix checks alone cannot identify the earlier step that separated those trajectories.

## Reproduce the measurement

Use the [isolated research runtime](wall_runtime.py.md) from One_Metre with the Direct source and worker checkout. Set the three thread counts to one. Keep the completed [SelectiveTail](m6_joint_inertia.py.md) reference. Use a new destination on every run.

```powershell
$study = 'Joint_Review/Consistency'
$direct = 'M6_Edge_Kobe/Load_Path/Step_Trials/Direct'
python @runtime joint_condition --direct $direct --worker-repo $env:KOBE_WORKER_REPO --out "$study/NodePhases/Condition/ColumnMajor"
```

The [driver](joint_condition.py) creates a fresh domain for each measurement. Each case JSON contains the final accepted station, equation and matrix digests, checks and diagnostics. The aggregate Report.json appears only after all requested cases finish. The [tests](../../tests/test_joint_condition.py) optionally read those eight cases with M6_NODAL_ROOT set to the absolute consistency directory.

This experiment uses the [storey 13 cut](m6_joint_equilibrium.py.md), with 210 nodes and 186 elements in kN, m and s. It restores the source translational masses. It keeps the two original Maxwell devices and omits Rayleigh damping. The five preload increments in the archived results used D + 0.09L because the [former live factor was applied twice](m6_joint_trial.py.md). Recompute before relying on these condition estimates for the corrected D + 0.30L model. A 0.300% prescribed sine-cubed X drift follows, sampled every 2.5 ms. The upper and lower cut restraints are artificial boundaries. The results apply to this local reversal only.

| Case | Shear transfer η | Newmark γ, β | Refine from s |
|---|---:|---|---:|
| Original | 0 | 0.5, 0.25 | 0.35 |
| Partition | 0.90 | 0.5, 0.25 | 0.35 |
| Series90 | 0.90 | 0.55, 0.275625 | 0.30 |

Partition isolates the [redistribution of elastic shear compliance](shear_partition.py.md). Series90 combines this change with earlier refinement and numerical damping. The latter two cases have the same gravity model. All use the original convergence tests, accepted clock checks and six-component equilibrium checks through the observation time.

## How the matrices were checked

1. Reassemble the native [UmfPack matrix](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/system_of_eqn/linearSOE/umfGEN/UmfpackGenLinSOE.cpp#L399-L428) at each dynamic endpoint, with explicit row and column indices. Map the 840 free equations to node and degree of freedom. Save time, every nodal displacement, velocity and acceleration, and all element end actions.
2. At this terminal observation only, replace the analysis objects with FullGeneral and [GimmeMCK](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/integrator/gimmeMCK.html). Initialize and use [printA](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/interpreter/OpenSeesCommands.cpp#L2378-L2384) without a time increment. An earlier zero-duration trial produced a nonfinite change at the moving state and was discarded. The dense return uses [column-major storage](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/matrix/Matrix.h#L187-L198).
3. Extract K, K + 10⁶ M, K + 10³ C, then K again. Weighted combinations avoid solving with a singular mass matrix. Check unchanged kinematics, end actions and numbering, and exact repeatability of K. The largest entrywise discrepancy between the extracted M and the nodal assignments was 2.42 × 10⁻¹² or less. C was zero. The [Maxwell implementation](https://github.com/OpenSees/OpenSees/blob/04ed155cffe8fa22735cbef1347c7566e05594c3/SRC/material/uniaxial/ViscousDamper.cpp#L263-L282) returns zero stiffness and damping tangents while still carrying force.
4. For each h form [A = K + γ C/(β h) + M/(β h²)](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/integrator/Newmark.html). At the actual terminal step, the largest absolute entry difference from the native sparse A divided by max(1, |native entry|) was 5.01 × 10⁻¹⁶. The other h values are comparisons at frozen state. No assertion is made about the tangent used by every Krylov iteration.

## Results

Use the ratio of largest to smallest singular value for the [2-norm condition number](https://nhigham.com/2020/03/19/what-is-a-condition-number/). Report raw values and values for DAD with Dᵢᵢ = |Aᵢᵢ|⁻¹ᐟ². This scaling changes only the diagnostic coordinates. The raw system mixes translations and rotations. Compare diagonal stiffnesses within one degree of freedom. See the [numerical literature and limits](nodal_sources.md).

After original preload the absolute UZ diagonal ranged from 24,566 kN/m at node 8022 to 922,692,112 kN/m at 17031, a ratio of 37,559. The RY ratio was 1.07 million. The raw κ₂(K) was 4.00 × 10⁷. Scaled κ₂(K) was 57,294 in both preload cases. The largest component in the weakest scaled right singular vector was UY at 17029. The original centre shear tangent was 140.094 million kN/m versus 6.402 million after partition.

| At 0.35078125 s | h, ms | 462 shear, kN | 462 tangent, kN/m | Scaled κ₂(K) | Scaled κ₂(A) |
|---|---:|---:|---:|---:|---:|
| Original | 0.15625 | −0.311 | 53,491 | 68,662 | 445 |
| Original | 0.078125 | +643.019 | 133,670,401 | 68,665 | 223 |
| Partition | 0.15625 | +713.523 | 0 | 67,841 | 445 |
| Partition | 0.078125 | +713.523 | 0 | 67,841 | 223 |
| Series90 | 0.15625 | +713.523 | 0 | 67,721 | 487 |
| Series90 | 0.078125 | +713.523 | 0 | 67,733 | 224 |

The only connection between the two coincident spring nodes is the zero-length element. Its vertical tangent equals the negative off-diagonal UZ entry. Opening 710 was on its +713.523 kN plateau in all six dynamic probes. This agreement holds at the specified instant. See the [full reversal window](opening_reversal.py.md) for differences elsewhere. On the original coarse state, changing h from 2.5 to 0.15625 to 0.078125 ms gave scaled κ₂(A) of 33,235, 445 and 223. Increasing the inertial contribution can improve scaled conditioning while leaving history sensitivity unresolved.

For a fixed linearized branch let e be the signed spring-end displacement difference vector. Solve Aᵀx = e. A numerical residual r can change that branch's shear by at most |kₛ| ‖x‖₂ ‖r‖₂. At the [dual test](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispAndUnbalance.html) mixed residual limit 10⁻⁵, the corresponding original bounds are 9.18 × 10⁻⁹ and 4.26 × 10⁻⁶ kN. This estimate excludes earlier integration errors, changes of branch and unrepresented constitutive derivatives. It gives no bound on the 643.33 kN difference between histories.

For a local frequency estimate, take the symmetric part of K, eliminate the 472 massless equations by static condensation, and mass-normalize the 368 remaining coordinates. The largest relative eigen residual in the expanded symmetric system was below 3.43 × 10⁻¹⁰. All eigenvalues were positive. For the mode with largest mᵢφᵢ² at 16822 UZ, the preload period was 0.431 ms (78.9% of modal kinetic energy at that coordinate) versus 1.255 ms (24.5%) after partition. At the original reversal the corresponding periods were 2.611 and 0.438 ms. Closely spaced modes may exchange contributions. The fastest local period remained about 0.084 ms. These modes characterize a symmetric frozen approximation of the constrained cut. They do not establish actual excitation amplitude, damping, full-building periods or a required integration step.
