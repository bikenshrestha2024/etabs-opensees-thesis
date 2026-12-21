# M6 diaphragm elimination and vertical flexibility at 4860

[Code](condition_trace.py) · [Tests](../../tests/test_condition_trace.py) · [Launcher 38](../../docs/source/components/validation/stiffness_conditioning.py.md) · [Gravity checks](phase_tangent.py.md) · [Elastic interface](interface_shapes.py)

Run `python -B -m tools.kobe_recovery.condition_trace` from the private One_Metre folder after the selected inverted V preload, phase checks and interface extraction. Use sequential MKL and one thread. The code cross-checks the schedule, matrix and node file hashes against their receipts. It writes `PreloadModes.npz` and `Condition_trace.json` under Joint_Review/Consistency/NodePhases. For an independently captured copy of the same eigenbasis, `publish(home, archive_hash)` requires its known SHA256 and checks its inputs, eigenproblem and mass normalization again. Keep both files private. The underlying EDB hash was unavailable, so source equivalence remains open.

## Why the static condition estimate is high

The tangent belongs to the existing M6 seismic preload, including 0.30 participation of the classified ordinary live load and zero roof live. The 1.0D + 1.0L benchmark is separate. This investigation keeps the 32 foundation supports, generated mesh, diaphragm constraints, material properties, beam offsets and device properties unchanged.

The [launcher 38 implementation](../../components/validation/stiffness_conditioning.py) checks all 74,100 independent equations. No zero or negative diagonal appeared. The largest within-axis contrast, 1.42 × 10⁶, compares RZ at a diaphragm master with a local rotation. The relative Frobenius asymmetry was 2.52 × 10⁻¹⁹. The estimated 1-norm condition falls from 1.08 × 10¹¹ to 2.84 × 10⁹ after diagonal equilibration. Estimates use the [Higham–Tisseur block method](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.linalg.onenormest.html) and are lower bounds in exact arithmetic. The general launcher can select different starting vectors.

The largest component of the estimated weakest scaled direction was roof master 21187 UY with only 3.09% of squared norm. Upper diaphragm translations participate together. The estimated strongest direction involves coupling arm endpoints including 17117 and 25077 in UY. These results point to a contrast between global sway and stiff local compatibility. They do not establish a defective master, an isolated mechanism or sufficient hardware strength.

## Solve the original equations in two blocks

Let D be the inverse square root of the diagonal of K. Partition D K D into rows [E B] and [C H], with all 75 master UX, UY and RZ coordinates last. Use E solves to obtain Y = E⁻¹B. For a scaled right hand side [p, q], solve

1. E x = p.
2. (H − C Y) z = q − C x using a second diagonal scaling.
3. Recover [x − Y z, z], undo the ordering and multiply by D.

This is the [Schur complement factorization in NGSolve tutorial 1.4](https://docu.ngsolve.org/latest/i-tutorials/unit-1.4-staticcond/staticcond.html), applied here to the full interior block. The 74,025-coordinate interior has an estimated κ₁ of 413,783. The scaled 75-coordinate condensed block has κ₁ of 36,063. Those values describe **separate linear solves**. The physical matrix retains its sensitivity. Forming the Schur difference can lose digits, so evaluate the recovered response against the original K and loads.

The 46 probes include two horizontal roof loads, vertical force at 4860, 40 individual unit tensions, the sum and difference of the two legs at 4860, and a balanced vertical load. A 1 kN tension uses the actual unit axis and equal opposite end loads. Transfer in-plane actions to the master using the transpose of the [OpenSees rigid-diaphragm relation](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/mp_constraint/rigidDiaphragm.html), preserving the moment Δx Fy − Δy Fx. Vertical actions remain on their own equations.

Against direct unscaled sparse LU, the maximum relative infinity-norm difference, evaluated for translations and rotations separately, was 8.05 × 10⁻⁷ or less. Vertical displacement at 4860 differed by at most 2.15 × 10⁻¹⁵ m. Peak absolute residuals were below 1.59 × 10⁻⁹ kN and 3.11 × 10⁻⁹ kN m. Both methods solve the same linearization in double precision. This offline check leaves the native nonlinear solver unchanged.

## A local motion missed by the retained modes

Apply +1 kN in UZ at the apex and −0.5 kN at each foot (1204 and 1208). For this force pattern f, observe the apex displacement relative to the average foot displacement. The full compliance is 1000 fᵀK⁻¹f in mm/kN. The retained estimate sums 1000 (fᵀφᵢ/ωᵢ)² for mass-normalized modes in rad/s.

| Basis | Relative vertical compliance (mm/kN) |
|---|---:|
| Full seismic preload tangent | 0.00215743 |
| Same tangent, 8 modes | 0.000000216 |
| Same tangent, 24 modes | 0.000001973 |
| Same tangent, 48 modes | 0.000003539 |
| Same tangent, 96 modes | 0.000007800 |
| Earlier elastic screen, 96 modes | 0.000029722 |

The first 96 preload modes reproduce **0.362%** of the static flexibility for this specific self-balanced load. Only the same-tangent rows isolate modal truncation. The elastic screen also changes the stiffness basis. The result motivates [load-based residual modes](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEANLRefMap/simaanl-c-freqextraction.htm) at device work points. It cannot predict a dynamic force multiplier or by itself explain the entire force gap. Verify coupled histories with actual endpoint velocities, damping and nonlinear feedback.

The [SciPy shift-invert eigensolve](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.linalg.eigsh.html) retains massless coordinates. Only the eigenproblem uses (K + Kᵀ)/2. Project numerical checks require relative asymmetry below 10⁻¹², positive retained eigenvalues, maximum mass orthogonality error below 10⁻⁸, maximum ‖Kφ − Mφλ‖₂/‖Mφλ‖₂ below 10⁻⁵ using the symmetric part, and agreement of the first eigenvalue with the captured one. The last two measured matrix errors were 1.69 × 10⁻¹⁴ and 1.01 × 10⁻⁶ respectively. These tests do not prove positivity of every mode.

## Dependence on time step

For the [Newmark average-acceleration method](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/integrator/Newmark.html), freeze the preload and keep only K + 4M/h². The diagonally scaled κ₁ estimates are 602,000, 259,000 and 33,050 for 10, 2.5 and 0.625 ms respectively. Regional damping, changes of material tangent and device feedback are excluded. A smaller estimate in this calculation cannot certify convergence, time accuracy or speed at high drift.
