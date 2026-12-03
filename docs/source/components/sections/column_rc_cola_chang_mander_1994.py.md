# column_rc_cola_chang_mander_1994.py

[REF L060] Chang and Mander (1994), NCEER-94-0006, Sec. 4.2 and 4.4 (RC-COLA procedure). Comparison-only module; tension positive.

## Contents
- Section fiber analysis, Eqs. 4-42 to 4-51 (read from the rendered pages; OCR had lost the 2/3 and 2/15 coefficients) with the Newton-Raphson step of Eq. 4-5.
- The solver strategy of p. 4-29 (secant with a maximum step, regula falsi once bracketed, bracketing by expanding steps, iteration counter, best solution kept) and steps a.1 to a.4 (centroidal strain for a given curvature).
- Flexure deformations, Eqs. 4-107 to 4-114; elastic shear, Eqs. 4-115 and 4-116; shear force, Eqs. 4-137 and 4-138.
- CIST: strut and tie strains (4-132, 4-133), forces (4-146 to 4-150), equilibrium (4-151), shear force (4-152), average longitudinal strain (4-140 to 4-145), transverse-strain solve (steps c.3 to c.8).

## Verified
Linear materials reproduce the closed forms for EA, EI, P and M, tangent stiffness equals a finite difference, Newton recovers (e0, phi), Eq. 4-107 gives M L^2/(3 EI) for a linear moment-curvature, the shear-correction 1 - 2 sin^2(theta) is 0 at 45 degrees. Tests: `tests/test_column_rc_cola_chang_mander_1994_20261203.py`.

## Not reproduced
Biaxial bending (Eqs. 4-53 to 4-102), crack length (Eq. 4-123), crack-angle limit analysis (Eqs. 4-155 to 4-165), form factor and A_q, the outer gamma loop and hysteretic loop bookkeeping. No comparison against the report's RC-COLA figures was made.
