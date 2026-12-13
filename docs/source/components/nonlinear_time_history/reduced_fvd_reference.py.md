# Coupled reduced-order FVD reference — research only

Source: [reduced_fvd_reference.py](../../../../components/nonlinear_time_history/reduced_fvd_reference.py). [Intake](../../../../LITERATURE/FVD/20261213_FVD_FNA_NLTHA_INTAKE.md). Wilson L197 Table 1 and Eqs. 1–3; Akcelyan L092 Eq. 10; Lin et al. L199 Section 2. This independent Galerkin/Radau implementation is **not** a reproduction of proprietary CSI FNA, does not implement the approximate separate 3DOF modal superposition of L199, and is not wired into a launcher or production path.

## Functionality and units

Supply finite symmetric positive definite mass and elastic host stiffness (verified constrained DOFs only), positive semidefinite inherent damping, work-conjugate axial extension mapping B, sampled nodal force loads P (not ground acceleration), time from zero and consistent kN-m-s units. Do not include a Maxwell spring or dashpot twice in host K/C. Device Cd is kN/(m/s)^alpha, stiffness kN/m. Only gap-free, power-law Maxwell devices with zero initial perturbation/force and 0 < alpha <= 1. No relief, contact, nonlinear host, evolving geometric stiffness, source recovery or automatic massless-DOF elimination.

Generate load-dependent Ritz vectors from actual excitation force patterns and device force patterns. The mass Gram-Schmidt process rejects exhausted rank. Solve the coupled projected equations in one system, with separate force states for every device. The Radau integrator is not the CSI FNA timestep iteration and does not establish a speedup.

Call with the existing constitutive implementation (no new production parameter card):

```python
from components.nonlinear_time_history.reduced_fvd_reference import ritz_basis, solve_reduced_fvd
from components.sections.fvd_maxwell_chalarca2022 import maxwell_force_rate
# M, K, C, B, P, t, Cd, alpha, Ks must come from independently verified inputs.
# seed columns = actual dynamic loading patterns plus B.T, not arbitrary floor-only modes
V = ritz_basis(M, K, seeds, count)
result = solve_reduced_fvd(M, K, C, B, P, t, V, Cd, alpha, Ks, maxwell_force_rate)
```

The scalar callback uses force, total extension velocity, Cd, alpha, Ks in a consistent unit system. Result includes physical displacement/velocity, force, stroke, cumulative irreversible dashpot dissipation, spring energy, input work, inherent dissipation and energy residual. No acceleration or native reaction recovery has been qualified.

## Verification

Three standalone tests run locally with NumPy/SciPy/pytest (3 passed, 1.36 s): independent linear matrix exponential solution; complete-basis nonlinear invariance including two coupled devices and passivity; invalid mass/rank rejection. Test import changed to package path in branch; full repository suite and generated registers not executed here. Exact CI readback pending. A complete-basis check is NOT validation of modal truncation, or proof of a speedup. A real truncated basis must be compared to full-order response including torsional and local damper demands. Native OpenSeesPy unavailable in local environment. Require native single device/SDOF/multistory tests, ETABS FNA comparison, constraint/massless DOF recovery, model and excitation fingerprint matching, sensitivity to number of vectors and time step, P-delta and full RC NLTHA before project acceptance. No changes to model defaults or engineering gates.

## Follow-up numerical checks (2026-12-13)

Synthetic six-coordinate reference reduced to four Ritz vectors: maximum history error divided by the corresponding full-order maximum magnitude was 0.06118% for displacement, 0.00226% for damper force, 0.00318% for stroke and 0.000994% for cumulative dashpot dissipation. Four local tests passed (2.91 s); these deliberately benign synthetic results do not establish project mode-count or speed claims. Added two native OpenSeesPy SDOF comparisons using the existing FVD wrapper and Maxwell constitutive owner, alpha=1 and 0.3, with a synthetic load; native tests not executed locally because the package is absent. Existing headless CI includes OpenSeesPy. Check actual CI evidence before crediting native verification.

## Native SDOF CI evidence

Head 1e055dbf38ab2ef5ff98201b13982f215acd8a22: GitHub Actions headless pytest job 151012447394 completed with 5331 passed, 16 skipped, 4 failures and 3097 subtests passed. Both native linear and nonlinear Maxwell SDOF comparison tests were executed and were neither failed nor skipped. The four failures were Elsevier derived lists, code map, NLTHA register coverage and function-level citation tags. This evidence is limited to the synthetic SDOF reference and is not building validation. No project parameter or gate is promoted.
