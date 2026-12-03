# shear_cist_chang_mander_1994.py

Shear-deformation relations of Chang and Mander (1994, L060, Sec. 4.4): uncracked stiffness (Eqs. 4-115, 4-116), yield penetration length (4-112, sqrt form, 6.35 sqrt(db in) equals 32 sqrt(db mm)), elastic and plastic deflection sums (4-124, 4-125) and the Cyclic Inelastic Strut-Tie equilibrium and strain transformation (4-126 to 4-133). Comparison only.

The CIST concrete-tension term equals 2 sin^2(theta) times the MCFT term, so the two agree at 45 degrees and differ by 1 - 2 sin^2(theta) otherwise (the report quotes 50 % at 30 degrees); the module tests this and the equilibrium V = (Fc + Ft) sin(theta).
Implemented since the first pass: Park-Paulay cracked stiffness (4-118, 4-120), zone lengths (4-122, 4-123), flexure/plastic-hinge relations (4-103 to 4-125) and the CIST procedure steps (4-137 to 4-166: P-Delta shear, average strain profile, strut/tie forces, equilibrium residual, crack angle by limit analysis). Not implemented: the outer iteration loop of the column procedure (secant/regula falsi, steps a.1 to c.9), the moment-curvature sectional analysis (Sec. 4.2, 4.3) and the Sec. 4.5 validation specimens (Aycardi 1992 Specimens 2 and 4), which are comparison figures, not equations.
Data: register keys `chang_mander1994.shear.*`. Tests: `tests/test_chang_mander_shegay_mander_full_20261203.py`.
