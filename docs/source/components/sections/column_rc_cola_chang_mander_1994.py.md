# column_rc_cola_chang_mander_1994.py

[REF L060] Chang and Mander (1994), NCEER-94-0006, Sec. 4.2 and 4.4 (RC-COLA procedure). Comparison-only module; tension positive.

## Contents
- Section fiber analysis, Eqs. 4-42 to 4-51 (read from the rendered pages; OCR had lost the 2/3 and 2/15 coefficients) with the Newton-Raphson step of Eq. 4-5.
- The solver strategy of p. 4-29 (secant with a maximum step, regula falsi once bracketed, bracketing by expanding steps, iteration counter, best solution kept) and steps a.1 to a.4 (centroidal strain for a given curvature).
- Flexure deformations, Eqs. 4-107 to 4-114; elastic shear, Eqs. 4-115 and 4-116; shear force, Eqs. 4-137 and 4-138.
- Shear zones and deflections, Eqs. 4-122 to 4-125, 4-153, 4-154 (page 4-20/4-21 read from the rendered pages).
- Crack inclination limit analysis, Eqs. 4-155 to 4-166 (three modes, lowest tau_u governs, rocking minimum).
- Outer loops: step c.9 shear-distortion solve (`solve_shear_distortion`) and the P-Delta fixed point (`solve_p_delta`).
- Biaxial bending, Eqs. 4-53 to 4-102: strain plane, five-node parabolic interpolation (4-64 to 4-84), per-element sums (4-85 to 4-93), section totals and 3x3 tangent (4-94 to 4-63), Newton on (e0, phi_x, phi_y).
- CIST: strut and tie strains (4-132, 4-133), forces (4-146 to 4-150), equilibrium (4-151), shear force (4-152), average longitudinal strain (4-140 to 4-145), transverse-strain solve (steps c.3 to c.8).

## Verified
Linear materials reproduce the closed forms for EA, EI, P and M, tangent stiffness equals a finite difference, Newton recovers (e0, phi), Eq. 4-107 gives M L^2/(3 EI) for a linear moment-curvature, the shear-correction 1 - 2 sin^2(theta) is 0 at 45 degrees. Tests: `tests/test_column_rc_cola_chang_mander_1994_20261203.py`.

## Verified (added)
Zone lengths partition L, Eq. 4-124 sums the three zones, the three limit-analysis modes coincide at 45 degrees on the common boundary, the outer loop returns the target shear, the P-Delta loop satisfies Eq. 4-138, the interpolation coefficients reproduce Eq. 4-79 (1/12, 1/12, 1/12, 2/3, 1/12) and integrate the Eq. 4-64 family exactly, biaxial P, Mx, My match closed forms and the tangent matches a finite difference (axial terms exactly; the curvature block within 5e-3 because Eqs. 4-61 to 4-63 use second moments of the interpolated E). Tests: `tests/test_column_rc_cola_gaps_chang_mander_1994_20261203.py`.

## Not reproduced
Form factor and A_q of Eq. 4-116 (inputs), hysteretic loop bookkeeping, the UB-COLA program as a whole, and biaxial deformations (the report states the cracking/yielding interaction under biaxial load was not investigated). Assumptions not printed: L_e capped at L, L_crh clipped at zero, mode 2 skipped when rho_sv f_yv >= f_c. No comparison against the report's RC-COLA figures (Sec. 4.5, Aycardi specimens 2 and 4) was made: their material tables are not applied here.
