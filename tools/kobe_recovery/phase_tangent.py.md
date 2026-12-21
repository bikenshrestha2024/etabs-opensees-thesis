# M6 stiffness and repeatability

[Source](phase_tangent.py) · [Tests](../../tests/test_phase_tangent.py) · [Nodal extraction](nodal_refresh.py.md) · [Study viewer](inverted_review.py.md)

Run `python -B -m tools.kobe_recovery.phase_tangent` in the private study after the common gravity and both [tower checks](tower_steps.py.md). The tool checks the saved matrix digest against the capture, the schedule against the load case, the equation IDs against recorded stiffness diagonals and all three node lists against their source receipts. It writes Condition.json. No analysis matrices or private results are distributed.

## What the three phases measure

The opening subset contains 1,408 nodes, including 1,008 on the wall and 400 other nodes. The 4,662 wall nodes overlap with that subset. The full set includes 20,730 structural nodes and 25 diaphragm masters. A blank sample means that channel is unavailable. The comparison tests reactions for all nodes, end actions for structural nodes, attached wall and frame material samples, axial steel stress and slab resultants where defined. Material samples belong to integration points, so the node index tells which elements touch a node. These checks cannot supply continuous nodal stresses, hidden bar strains, damage at every fibre or a time history of changes between steps.

The zero changes are differences between the first and repeated evaluation of the **same** state at gravity or at 0.03 s in each Kobe assignment. During motion the model can develop physical changes. See [response recording](tower_steps.py.md) and the [connection map](attachment_path.py.md).

## Matrix calculation

For each phase, extract its free equations from the actual assembled static gravity tangent. Hold all omitted equations fixed. These are principal blocks, so their absolute stiffness and condition numbers depend on that restraint. Compare like degrees of freedom within each phase before scaling. For D = diag(K)^(−1/2), factor A = D K D once with sparse LU. Apply K⁻¹ b by D A⁻¹ D b, also using transpose solves for norm estimation. This avoids a dense inverse. For one reproducible input bᵢ = cos(i), report ‖Kx−b‖∞ / (‖K‖∞ ‖x‖∞ + ‖b‖∞) and the corresponding scaled quantity.

| Set | Free equations | Largest within-axis diagonal ratio | Lower estimate κ₁(K) | Lower estimate κ₁(A) | Scaled backward error |
|---|---:|---:|---:|---:|---:|
| Openings | 7,500 | RY 2,541 | 1.13e5 | 6.17e4 | 5.25e−17 |
| Walls | 24,975 | RY 2,585 | 3.82e5 | 3.67e4 | 1.33e−16 |
| Building | 74,100 | RZ 1,419,593 | 1.08e11 | 2.84e9 | 9.40e−17 |

The RZ extremes are nodes 18828 and 21175. Raw stiffness mixes translations, rotations and diaphragm lever arms. The large scaled value warrants investigation of the master rotation, proximity of soft modes, imposed ties, joint stiffness, restraints and sensitivity to support and material bounds. The scaled diagnostic leaves the actual analysis untouched. Small backward errors and a positive extracted first eigenvalue do not guarantee small forward errors, correct material assignments or a well-conditioned effective dynamic tangent at high drift. No global pass limit is inferred.

## Is the gravity stiffness positive definite?

An invertible matrix with positive diagonals can still admit a displacement pattern with negative quadratic energy. Each phase now checks the scaled matrix independently, using its own restrained coordinates. The calculation never changes the tower, the native integration settings or the matrices used for the condition estimates.

1. Require ‖A−Aᵀ‖₁ / ‖A‖₁ below 10⁻¹². Use S = (A+Aᵀ)/2, which has the same real quadratic form as A.
2. On a copy, subtract δI with δ = 10⁻¹¹ ‖S‖₁. This makes a numerical near-mechanism harder to accept. Request symmetric ordering without pivot threshold or equilibration in [SuperLU](https://portal.nersc.gov/project/sparse/superlu/faq.html). Check the actual [row and column permutations](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.linalg.SuperLU.html) agree.
3. With P the permutation and B the diagonal of U, require positive pivots. Check every column of E = P(S−δI)Pᵀ − L B Lᵀ in batches of 512. Require ‖E‖₁ below δ/10. The reported relative defect divides this value by ‖S‖₁. In exact arithmetic L B Lᵀ contributes positive energy and the added-back shift exceeds the norm of the symmetric reconstruction error. See N. J. Higham, [What Is a Symmetric Positive Definite Matrix?](https://nhigham.com/2020/07/21/what-is-a-symmetric-positive-definite-matrix/) (2020), equivalent conditions and permutations, and [Eigenvalue Inequalities for Hermitian Matrices](https://nhigham.com/2021/03/09/eigenvalue-inequalities-for-hermitian-matrices/) (2021), Rayleigh quotient and perturbation bounds.
4. For a nonpositive pivot j, test v = Pᵀ L⁻ᵀ eⱼ against the original A. Only a Rayleigh quotient below −δ marks a negative direction. A marginal value, unsupported pivoting, excessive asymmetry or excessive reconstruction error leaves the result inconclusive. A failed factorization or any result other than positive stops the audit before publication.

| Gravity block | Shift δ | Minimum shifted pivot | Relative reconstruction defect |
|---|---:|---:|---:|
| Openings | 3.71e−11 | 1.90e−3 | 2.73e−16 |
| Walls | 3.72e−11 | 3.11e−3 | 5.60e−16 |
| Building | 1.36e−10 | 1.48e−6 | 5.54e−14 |

These dimensionless margins are project numerical choices. The screen uses double precision without interval bounds. Pivots depend on ordering and differ from eigenvalues. All three saved gravity blocks cleared this check. The global condition estimate remains high. Repeat the calculation on separately captured nonlinear tangents to investigate loss of stiffness during shaking.

## Numerical references

* N. J. Higham and F. Tisseur (2000), [A Block Algorithm for Matrix 1-Norm Estimation, with an Application to 1-Norm Pseudospectra](https://doi.org/10.1137/S0895479899356080), SIAM Journal on Matrix Analysis and Applications 21(4), 1185–1201. See [SciPy onenormest, Returns and Notes](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.linalg.onenormest.html) and [SuperLU interface](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.linalg.splu.html). The estimated inverse norm supplies a lower bound in exact arithmetic. A one-vector probe need not detect the worst direction.
* NIST GCR 17-917-46v1 (2017), [Guidelines for Nonlinear Structural Analysis for Design of Buildings, Part I, §5.2.2.2](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf#page=89), convergence checks. Compare force, deformation and energy, and separate failures of numerical equilibrium from physical limit states.
