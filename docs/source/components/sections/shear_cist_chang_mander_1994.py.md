# shear_cist_chang_mander_1994.py

Shear-deformation relations of Chang and Mander (1994, L060, Sec. 4.4): uncracked stiffness (Eqs. 4-115, 4-116), yield penetration length (4-112, sqrt form, 6.35 sqrt(db in) equals 32 sqrt(db mm)), elastic and plastic deflection sums (4-124, 4-125) and the Cyclic Inelastic Strut-Tie equilibrium and strain transformation (4-126 to 4-133). Comparison only.

The CIST concrete-tension term equals 2 sin^2(theta) times the MCFT term, so the two agree at 45 degrees and differ by 1 - 2 sin^2(theta) otherwise (the report quotes 50 % at 30 degrees); the module tests this and the equilibrium V = (Fc + Ft) sin(theta).
Not implemented: Park-Paulay cracked stiffness (4-118, 4-120), zone lengths (4-122), the column procedure and the validation chapters.
Data: register keys `chang_mander1994.shear.*`. Tests: `tests/test_chang_mander_shegay_mander_full_20261203.py`.
