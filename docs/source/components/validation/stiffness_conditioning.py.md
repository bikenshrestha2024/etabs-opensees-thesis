# stiffness_conditioning.py — ill-conditioning check

[`stiffness_conditioning.py`](../../../../components/validation/stiffness_conditioning.py) checks the static
tangent stiffness matrix K of any assembled OpenSees domain. The writer is
[`stiffness_conditioning_report.py`](../../../../components/validation/stiffness_conditioning_report.py), and
[`38_STIFFNESS_CONDITIONING.py`](../../../../38_STIFFNESS_CONDITIONING.py) is the numbered launcher
([guide](../../../programs/STIFFNESS_CONDITIONING.md)). **Diagnostic only, not engineering acceptance.**

## What it reports

| Output | Meaning |
|---|---|
| Nonpositive or nonfinite diagonals | Equations whose K_ii is zero, negative or not a number: a free rotation with no stiffness, a missing restraint or a failed element. Scaling and conditioning stop here until they are fixed. |
| Diagonal contrast per DOF type | Largest / smallest K_ii, with the nodes, for UX, UY, UZ, RX, RY, RZ separately. Translations (kN/m) and rotations (kN m/rad) are never compared with each other. |
| Asymmetry | ‖K − Kᵀ‖_F / ‖K‖_F. Zero for an elastic tangent; nonzero tangents come from some nonlinear materials and elements. |
| κ raw and κ scaled | Condition number of K, and of D K D with D_ii = \|K_ii\|^−½. Scaling removes pure unit contrast; what remains is structural. |
| Digits at risk | log10 κ. A solve can lose about this many of the roughly 16 decimal digits of double precision (relative error ≲ κ × unit roundoff 2⁻⁵³). |
| Weakest / strongest direction | Nodes and DOFs with the largest share of the extreme singular vectors of D K D: where the model is nearly a mechanism, and where it is stiffest. |

No number here is a code or literature acceptance limit. Neither NBC 105:2025 nor IS 16700:2023 sets a
condition-number limit.

## Two routes

* **Dense (n ≤ 2,500 by default):** full SVD in the 2-norm. It gives exactly the same raw, scaled, scaled_min and
  scaled_max values as `condition()` in
  [`tools/kobe_recovery/joint_condition.py`](../../../../tools/kobe_recovery/joint_condition.py) (storey 13 M6 cut),
  which is left unchanged. `tests/test_stiffness_conditioning.py` checks this parity.
* **Sparse (larger systems, needs scipy):** κ₁ = ‖A‖₁ ‖A⁻¹‖₁. ‖A‖₁ is exact. ‖A⁻¹‖₁ comes from
  `scipy.sparse.linalg.onenormest` driven by a sparse LU factorization. The SciPy documentation (1.18.1) describes it as a
  lower bound and cites Higham and Tisseur (2000). The weakest direction comes from inverse iteration on
  (DKD)ᵀ(DKD), the strongest from power iteration. Both are labelled as estimates. A 40,000-equation test matrix
  took about 1.3 s.

A matrix is reported SINGULAR when its smallest singular value is at most max(m, n) × ε × σ_max, the numerical rank
tolerance of `numpy.linalg.matrix_rank`.

## Reading K from OpenSees

`tangent_from_domain(ops)` uses a separate diagnostic domain. It initializes
Transformation constraints, RCM numbering and a `GimmeMCK(0,0,1)` integrator.
The zero-increment assembly supplies the current structural K. See
[Scott (2020), GimmeMCK coefficients and zero-step example](https://openseesdigital.com/2020/05/17/gimme-all-your-damping-all-your-mass-and-stiffness-too/)
and the [OpenSeesPy printA analysis requirement](https://openseespydoc.readthedocs.io/en/latest/src/printA.html).

1. Try `UmfPack` and sparse `printA`.
2. If the build omits sparse `printA`, try the [OpenSeesPy PythonSparse solver callback](https://openseespydoc.readthedocs.io/en/latest/src/PythonSparse.html) and copy the CSR matrix passed to the solve.
3. If both sparse routes are unavailable, use FullGeneral and column-major `printA` below the existing dense size limit. For larger models use a sparse-capable build or launcher 38 with a verified saved matrix.

Check clock, displacements, velocities and accelerations against the original
committed state. Transformation can append retained equations to each floor
slave's local equation list. The diagnostic reconciles that ordering and assigns
each independent equation once to its physical DOF. Multi-point constraints
with chained or multiple retained nodes require a separate equation map.
The report records the route and assembly return code. A singular solve may
still supply a matrix for diagnosis.

Use it in any domain, including the M6 research cuts:

```python
from components.validation.stiffness_conditioning import analyse, tangent_from_domain
from components.validation.stiffness_conditioning_report import publish, save_matrix
k, owners, info = tangent_from_domain(ops)
save_matrix("K_storey13.npz", k, owners, label="M6 storey 13 cut")   # later: launcher 38 --matrix
publish(analyse(k, owners), dict(label="M6 storey 13", state="gravity", **info), "out_folder")
```

## Sources

| Source | Register | What it supports | Reading status |
|---|---|---|---|
| N. J. Higham and F. Tisseur (2000), *SIAM J. Matrix Anal. Appl.* 21(4), 1185–1201, doi:10.1137/s0895479899356080 | L288 | Block 1-norm estimator used by `onenormest` (as cited in the SciPy documentation) | Full reading pending. Used through SciPy only. |
| R. Kannan, S. Hendry, N. J. Higham and F. Tisseur (2014), *Computers & Structures* 133, 79–89, doi:10.1016/j.compstruc.2013.11.014 | L284 | Using extreme directions to tell weak connectivity from stiffness contrast, as summarized in [`nodal_sources.md`](../../../../tools/kobe_recovery/nodal_sources.md) | Full reading pending. No value is taken from it. |
| SciPy 1.18.1 documentation for `onenormest` and `splu` | — | Lower-bound estimate, LU factorization | Checked 2026-12-21 |
| OpenSees source, `OPS_printA` and `getSparseA` (commit 7c26b36, 2026-12-18) | — | Sparse and dense matrix export | Checked 2026-12-21 |

## Limits

* The static tangent at the analysed state only. It is not the transient matrix A = K + γC/(βh) + M/(βh²);
  see `joint_condition.py.md` for that comparison on the M6 cut.
* Zero-stiffness Maxwell (ViscousDamper) links add nothing to K although they carry force.
* The sparse κ₁ estimate is a lower bound in exact arithmetic. Numerical errors in the solves can affect that ordering. Iterated directions can be inexact when singular values are close.
* The fixed-free chain regression uses the sum of the shared spring flexibilities to compute each inverse entry. For the scaled matrix multiply that entry by the square roots of the two original diagonal stiffnesses. Compare both numerical methods against this independent reference using κ₁ times binary64 epsilon as the relative test scale. This affects only the synthetic test.
* See the [M6 seismic preload check](../../../../tools/kobe_recovery/condition_trace.py.md) for a full-building application. That static test leaves high-drift response open.
