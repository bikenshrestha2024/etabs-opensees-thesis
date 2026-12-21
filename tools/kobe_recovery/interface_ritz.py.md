# Recovering flexibility along the inverted V devices

[Source](interface_ritz.py) · [Static checks](condition_trace.py.md) · [Comparison](interface_review.py.md)

Run `python -B -m tools.kobe_recovery.interface_ritz` from the private One_Metre directory with the existing preload archive, node map, selected card, matrices and matched records. The program refuses to replace Interface_ritz.json. Preserve this evidence separately from direct OpenSees histories.

## Method

E. L. Wilson, M.-W. Yuan and J. M. Dickens (1982), [Dynamic analysis by direct superposition of Ritz vectors](https://doi.org/10.1002/eqe.4290100606), *Earthquake Engineering & Structural Dynamics* 10(6), 813–821, motivate load-dependent basis selection. See also Dassault Systèmes, [Natural Frequency Extraction, residual modes](https://docs.software.vt.edu/abaqusv2026/English/SIMACAEANLRefMap/simaanl-c-freqextraction.htm). The force patterns, vector counts and numerical tolerances below are project tests. No reference prescribes these M6 parameters.

Start with 96 mass-normalized eigenvectors from the same symmetric preload tangent. For each of 40 axial load patterns and two horizontal inertia patterns solve K v = f. Project off retained modes twice, normalize using the mass product, remove dependent components and solve the reduced generalized eigenproblem. Enrich again with K⁻¹M times the added shapes. Verify the static compliance of the balanced vertical load at 4860 against the unreduced solution. The 138- and 180-vector spaces recover that response within the study tolerance of 10⁻⁵ relative error.

Run the 40.94 s Kobe XY and YX pair at each order with two integration steps. The 12 histories hold structural stiffness fixed, use 2.5% modal damping and keep all 40 nonlinear Maxwell devices. Device coefficients and locations are unchanged. The force, roof and drift envelopes use the 10 ms output grid. Finer internal steps do not add output stations.

| Basis size | XY peak applied kN | YX peak applied kN | XY / YX maximum signed change from preceding basis, kN |
|---|---:|---:|---:|
| 96 | 204.95 | 323.32 | — |
| 138 | 125.74 | 165.05 | 116.22 / 160.91 |
| 180 | 126.46 | 162.56 | 8.56 / 6.19 |

At 180 vectors halving the step from 1.25 to 0.625 ms changed the vertical force by at most 0.00022 kN. Changing the basis still matters. Roof envelopes were 582.80 and 641.14 mm and centre drift envelopes were 0.7716% and 0.8204%. These reduced results do not capture wall cracking, changing frame stiffness or nonlinear support feedback. Do not substitute their forces for connection design or use them as completed nonlinear tower cases.
