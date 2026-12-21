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

## Numerical references

* N. J. Higham and F. Tisseur (2000), [A Block Algorithm for Matrix 1-Norm Estimation, with an Application to 1-Norm Pseudospectra](https://doi.org/10.1137/S0895479899356080), SIAM Journal on Matrix Analysis and Applications 21(4), 1185–1201. See [SciPy onenormest, Returns and Notes](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.linalg.onenormest.html) and [SuperLU interface](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.linalg.splu.html). The estimated inverse norm supplies a lower bound in exact arithmetic. A one-vector probe need not detect the worst direction.
* NIST GCR 17-917-46v1 (2017), [Guidelines for Nonlinear Structural Analysis for Design of Buildings, Part I, §5.2.2.2](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf#page=89), convergence checks. Compare force, deformation and energy, and separate failures of numerical equilibrium from physical limit states.
