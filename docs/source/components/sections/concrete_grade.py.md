# concrete_grade.py — source documentation

**Python source:** [components/sections/concrete_grade.py](../../../../components/sections/concrete_grade.py)
**Tests:** [tests/test_concrete_grade.py](../../../../tests/test_concrete_grade.py)

## What it does
One concrete grade input (`OPENSEES_CONCRETE_GRADE=M30|M35|M40|M45`, any M20 to M60) drives every grade-dependent concrete value in the research material assignment. [REF IS 456:2000 Table 2, Cl. 6.2.3.1] [REF LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md rows C01, C03, C09, C12]
- f'c = 0.8 fck (assumed cylinder conversion, the repo's existing M30 = 24 MPa choice; override with `OPENSEES_CYLINDER_FACTOR`, accepted range 0.6 to 1.0; Ec stays on the cube grade as in ETABS) for the frame cover and core.
- Ec = 5000 sqrt(fck) (IS 456) for section torsion and the Concrete04 core.
- fctm = 0.3 f'c^(2/3) (EN 1992-1-1 Table 3.1 / fib MC2010 formula; clause text not read here) and et = ft/Ec for the ConcreteCM wall card; wall fpcc, Ec, ft, et follow the grade while shape terms (rc, xcrn, rt, xcrp) stay.
- Mander confinement (f'cc, eps_cc, eps_cu) and the Concrete01 tangent follow f'co automatically in the literature confinement modes.
- Applied by `define_building_materials` in `research_building_materials.py`, which records the grade in its report (`concrete_grade`). Unset means the previous behaviour exactly.

## Literature cross-checks
- 0.8 factor: EN 1992-1-1 classes C20/25 to C50/60 imply 0.78 to 0.83; a 30-mixture test averaged 0.80. The ratio is not constant (strength level, specimen size, concrete type), so it stays an assumption. [REF register row C15; L079, L080, L081, L082, L083]
- fctm: EN 1992-1-1 / fib formula for grades up to C50 (register row C16).
- eps_c1: fib MC2010 Table 5.1-8 (2.1, 2.3, 2.4, 2.5 per mille for C20/C30/C40/C50, March 2010 draft text) interpolated in `mc2010_eps_c1`, and EN 1992-1-1:2004 0.7 fcm^0.31 in `en1992_eps_c1`, are reported per grade but not applied (register row C01; L084).

## Limits
eps_c0 stays -0.002 (fib MC2010 strength-dependent eps_c1 not read). The ETABS-exported elastic model, hoop and bar steel, and the PEER specimen shape parameters are not changed by the grade. The cylinder conversion is an assumption; cylinder tests supersede it. The grade table (M30 to M45) is in [docs/validation/20261202_CONCRETE_PARAMETER_SENSITIVITIES.md](../../../validation/20261202_CONCRETE_PARAMETER_SENSITIVITIES.md). Not native acceptance.

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)
