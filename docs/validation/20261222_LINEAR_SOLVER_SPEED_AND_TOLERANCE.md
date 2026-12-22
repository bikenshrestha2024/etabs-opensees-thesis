# Elastic solver: speed, tolerance, load steps and number of modes (V156)

Date: 2026-12-22. Model label: UNKNOWN (not observed).
Models: `Saved_Project_V156` geometry with cracked walls (source wall mesh: 11,072 nodes, 14,262 elements, 38,040
equations) and its 1 m wall mesh rebuild (19,703 nodes, 23,012 elements). 32 physical supports, OpenSeesPy 3.8.0.0, Linux,
4 cores. Times depend on the computer; the ratios are the useful part.

These checks show that the solver gives the same answer faster. They say nothing about whether the model is right.

## 1. What changed and why the answer does not

Gravity, ESM, MRSM and the four signed initial P-Delta cases use elastic frames and shells. The only nonlinearity is the
P-Delta term of the frames, which is small against the elastic stiffness. A full Newton solution factorises the
38,040-equation matrix at every iteration of 20 load steps, although that matrix hardly changes.

| Setting | Before | Now (`ELASTIC_SOLVER`, `ELASTIC_STEPS` in [solver_stack.py](../../components/gravity/solver_stack.py)) |
|---|---|---|
| Algorithm | Newton, new tangent each iteration | ModifiedNewton `-factoronce`: first tangent kept |
| Equation solver | UmfPack | SparseGeneral (SuperLU) with partial pivoting |
| Load steps | 20 | 5 |
| Convergence test | NormDispIncr 1e-8 m | NormDispIncr 1e-8 m (unchanged) |
| If a step does not converge | stop | the step is repeated with full Newton |

The converged state is defined by the residual, not by the tangent used to reach it, so both routes end at the same
equilibrium. Section 2 checks this. The preset is for elastic models only; fibre, hinge and damper models keep their own
settings.

The eigen solver factorises the symmetric stiffness matrix with a symmetric ordering first and falls back to the general
factorisation if the residual exceeds 1e-5. MRSM recovers each mode once per direction and scales it for the three
eccentricity cases, because the modal response is proportional to the participation factor.

## 2. Same results

| Comparison (source mesh, cracked walls) | Largest relative difference, new against old |
|---|---|
| Gravity, full Newton 20 steps against the preset: displacement / reaction / element force | 2.0e-15 / 3.0e-14 / 1.4e-14 |
| ESM X+ displacements / reactions | 1.6e-13 / 2.7e-13 |
| ESM X+ frame axial force / shell resultants | 3.2e-12 / 7e-12 |
| MRSM base shear / §7.5 scale | 5.9e-12 / 1e-11 |
| MRSM member, shell and storey tables | 2e-9 |
| Eigenvalues, 30 modes | 1.6e-11 (largest residual 1.7e-10) |

## 3. Speed

| Run | Source mesh, before | Source mesh, now | 1 m mesh, now (three runs at once) |
|---|---|---|---|
| Gravity 1.0D+1.0L with all recorders and load path by source | 102 s | 17 s | 41 s |
| One ESM case, with the four signed P-Delta checks | 2,033 s | 146 s | 352 s |
| Six MRSM cases, 30 modes | 663 s | 142 s | 283 s |

The new times include the component recorders of [component_transfer.py](../source/components/shared/component_transfer.py.md),
which the old runs did not have. In the ESM run the signed P-Delta checks take 106 of the 146 s; the next cases reuse them.

## 4. Tolerance and number of load steps

`tools/linear_solver_sensitivity.py` solves the seismic-weight gravity state and a lateral probe (10 % of the active seismic
mass × g, X) and compares displacements and element end forces with a reference of 20 steps at 1e-12 m. Errors are relative
to the largest value.

**Source mesh**

| Load steps | Tolerance (m) | Gravity: displacement / force | Lateral: displacement / force | Iterations, gravity / lateral |
|---|---|---|---|---|
| 5 | 1e-4 and 1e-6 | 1.7e-11 / 7.4e-11 | 3.2e-9 / 3.0e-9 | 10 / 10 |
| **5** | **1e-8 (default)** | 2.6e-15 / 1.3e-14 | 2.2e-15 / 3.5e-13 | 15 / 16 |
| 5 | 1e-10 | 2.6e-15 / 1.3e-14 | 1.6e-15 / 2.5e-13 | 15 / 20 |
| 1, 2, 10, 20 | 1e-8 | ≤ 2.9e-15 / 1.8e-14 | ≤ 2.8e-14 / 5.9e-13 | 3/4, 6/7, 29/30, 56/60 |

**1 m mesh**

| Load steps | Tolerance (m) | Gravity: displacement / force | Lateral: displacement / force | Iterations, gravity / lateral |
|---|---|---|---|---|
| 5 | 1e-4 | 2.2e-11 / 8.2e-11 | 4.8e-9 / 4.0e-9 | 10 / 10 |
| 5 | 1e-6 | 2.2e-11 / 8.2e-11 | 3.2e-12 / 9.3e-11 | 10 / 13 |
| **5** | **1e-8 (default)** | 1.5e-15 / 7.4e-15 | 2.7e-15 / 2.2e-13 | 15 / 18 |
| 5 | 1e-10 | 1.5e-15 / 7.4e-15 | 1.6e-15 / 2.0e-13 | 15 / 20 |
| 1, 2, 10, 20 | 1e-8 | ≤ 3.7e-15 / 2.1e-14 | ≤ 2.9e-15 / 2.4e-13 | 3/4, 6/8, 29/34, 58/62 |

**Reading.** The elastic results do not depend on the tolerance or on the number of steps: even 1e-4 m gives forces within
4e-9 of the reference. One step would be enough. Five steps are kept because they cost about 5 s more and give the solver a
smaller step to repeat if the P-Delta term is large.

## 5. How many modes the component demands need (NBC 105:2025 §7.3 asks for 90 % mass)

CQC of the first *n* modes divided by the CQC of 30 modes, source mesh, peak of each quantity:

| Modes | X storey shear | X lintel V | X brace N | X brace velocity | Y storey shear | Y lintel V | Y brace N | Y brace velocity |
|---|---|---|---|---|---|---|---|---|
| 3 | 0.918 | 0.915 | 0.960 | 0.601 | 0.861 | 0.922 | 0.902 | 0.402 |
| 6 | 0.990 | 0.990 | 0.998 | 0.914 | 0.980 | 0.993 | 0.994 | 0.871 |
| 9 | 0.998 | 0.998 | 0.999 | 0.957 | 0.995 | 0.999 | 1.000 | 0.971 |
| 12 | 0.998 | 0.998 | 0.999 | 0.957 | 0.999 | 1.000 | 1.000 | 0.980 |
| 15 | 1.000 | 1.000 | 1.000 | 1.000 | 0.999 | 1.000 | 1.000 | 0.980 |
| 18 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |

**Reading.** Forces settle with 6 to 9 modes. Damper velocity needs 15 modes in X and 18 in Y, because velocity gives more
weight to the higher modes. A mode count that passes the mass check can still understate damper velocity: with 3 modes it is
40–60 % of the full value. Keep 30 modes.

## 6. Reproduce

```sh
python tools/linear_solver_sensitivity.py Saved_Project_V156 ../sensitivity/V156_solver.csv --jobs 3
```

Scripts of the old/new comparisons and of the mode study:
`engineering/agent_edits/2026-12-22/component_transfer_scripts/`.

## 7. Limits

- Elastic models only. Tolerance and time-step sensitivity of the nonlinear time history is a separate check.
- A saved project imports the solver from its own `OpenSees_Runtime_V118` copy, so an older project keeps the old speed until
  it is rebuilt (`tools/rebuild_saved_project.py`).
- `SparseSYM` was tried and rejected: the gravity analysis stops at the first step (code -3) on this constrained model.
